"""Niveau 1 : authenticité et fraîcheur des ordres (HMAC-SHA256, nonce, fenêtre de validité).

Sérialisation canonique à octets fixes (jamais du JSON libre) :

    version(1 octet = 0x01)
    ‖ L(opérateur)(2 octets BE) ‖ opérateur
    ‖ L(zone)(2) ‖ zone
    ‖ L(compteur)(2) ‖ compteur
    ‖ L(commande)(2) ‖ commande
    ‖ nonce (16 octets)
    ‖ horodatage (8 octets BE, millisecondes simulées)

Forme fonctionnelle : `etat, verdict = verifier(ordre, etat, ...)`. L'état est passé
explicitement (aucun état global) ; il est mis à jour sur place par souci de performance.
"""
from __future__ import annotations

import hashlib
import hmac
import struct
from collections import deque
from dataclasses import dataclass, field

from shield.config import ConfigAuth
from shield.events import Commande, Ordre, Raison
from shield.keys import GestionnaireCles

VERSION_FORMAT = 1


def serialiser_canonique(
    operateur: str,
    zone: str,
    compteur_id: str,
    commande: str,
    nonce_hex: str,
    horodatage_ms: int,
) -> bytes:
    def champ(texte: str) -> bytes:
        brut = texte.encode("utf-8")
        if len(brut) > 0xFFFF:
            raise ValueError("champ trop long")
        return struct.pack(">H", len(brut)) + brut

    return (
        bytes([VERSION_FORMAT])
        + champ(operateur)
        + champ(zone)
        + champ(compteur_id)
        + champ(commande)
        + bytes.fromhex(nonce_hex)
        + struct.pack(">Q", horodatage_ms)
    )


def _etiquette(cle: bytes, message: bytes) -> str:
    return hmac.new(cle, message, hashlib.sha256).hexdigest()


def signer(
    cles: GestionnaireCles,
    operateur: str,
    zone: str,
    compteur_id: str,
    commande: Commande,
    nonce_hex: str,
    horodatage_ms: int,
) -> Ordre:
    """Construit un ordre signé (côté centre de contrôle)."""
    message = serialiser_canonique(
        operateur, zone, compteur_id, commande.value, nonce_hex, horodatage_ms
    )
    etiquette = _etiquette(cles.cle_pour(operateur, zone), message)
    return Ordre(
        compteur_id=compteur_id,
        commande=commande,
        nonce=nonce_hex,
        horodatage_ms=horodatage_ms,
        operateur=operateur,
        zone=zone,
        etiquette=etiquette,
    )


@dataclass
class EtatAuth:
    """Nonces déjà vus, bornés en taille et purgés à expiration."""

    expirations: dict[tuple[str, str], int] = field(default_factory=dict)
    file: deque[tuple[int, tuple[str, str]]] = field(default_factory=deque)

    def purger(self, maintenant_ms: int) -> None:
        while self.file and self.file[0][0] < maintenant_ms:
            _, cle = self.file.popleft()
            # n'efface que si l'expiration enregistrée est bien celle de l'entrée de file
            if self.expirations.get(cle, -1) < maintenant_ms:
                self.expirations.pop(cle, None)

    def __len__(self) -> int:
        return len(self.expirations)


@dataclass(frozen=True)
class Verdict:
    ok: bool
    raison: Raison
    details: dict | None = None


def verifier(
    ordre: Ordre,
    etat: EtatAuth,
    cles: GestionnaireCles,
    cfg: ConfigAuth,
    maintenant_ms: int,
) -> tuple[EtatAuth, Verdict]:
    # 1. Signature (temps constant). Vérifiée en premier : on ne révèle rien sur la fraîcheur
    #    ni sur les nonces à un émetteur qui ne possède pas la clé.
    message = serialiser_canonique(
        ordre.operateur,
        ordre.zone,
        ordre.compteur_id,
        ordre.commande.value,
        ordre.nonce,
        ordre.horodatage_ms,
    )
    attendue = _etiquette(cles.cle_pour(ordre.operateur, ordre.zone), message)
    if not hmac.compare_digest(attendue, ordre.etiquette):
        return etat, Verdict(False, Raison.SIGNATURE_INVALIDE)

    # 2. Fraîcheur : fenêtre de validité autour du temps simulé courant.
    ecart = abs(maintenant_ms - ordre.horodatage_ms)
    if ecart > cfg.fenetre_validite_ms:
        return etat, Verdict(
            False, Raison.HORODATAGE_HORS_FENETRE, {"ecart_ms": ecart}
        )

    # 3. Anti-rejeu : un nonce n'est accepté qu'une fois par (opérateur, zone).
    etat.purger(maintenant_ms)
    cle_nonce = (ordre.operateur + "|" + ordre.zone, ordre.nonce)
    if cle_nonce in etat.expirations:
        return etat, Verdict(False, Raison.REJEU)
    if len(etat) >= cfg.max_nonces:
        return etat, Verdict(False, Raison.STOCK_NONCES_SATURE)
    expiration = ordre.horodatage_ms + cfg.fenetre_validite_ms
    etat.expirations[cle_nonce] = expiration
    etat.file.append((expiration, cle_nonce))
    return etat, Verdict(True, Raison.ORDRE_VALIDE)
