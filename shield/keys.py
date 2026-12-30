"""Gestion des clés : une clé distincte par couple (opérateur, zone), dérivée par HKDF.

Cette classe est la frontière que l'on remplacerait par un HSM en déploiement réel :
seul `cle_pour` est exposé, la clé maître n'est lue par aucun autre module.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from typing import Mapping


def hkdf_sha256(cle_maitre: bytes, info: bytes, longueur: int = 32, sel: bytes = b"") -> bytes:
    """HKDF (RFC 5869) avec SHA-256."""
    if longueur > 255 * 32:
        raise ValueError("longueur HKDF trop grande")
    prk = hmac.new(sel or b"\x00" * 32, cle_maitre, hashlib.sha256).digest()
    sortie, bloc, i = b"", b"", 1
    while len(sortie) < longueur:
        bloc = hmac.new(prk, bloc + info + bytes([i]), hashlib.sha256).digest()
        sortie += bloc
        i += 1
    return sortie[:longueur]


class ClesOperateur:
    """Clés d'un seul opérateur, une par zone : ce que possède son poste, sans la clé maître."""

    def __init__(self, operateur: str, cles: Mapping[str, bytes]) -> None:
        self.operateur, self.__cles = operateur, dict(cles)

    def cle_pour(self, operateur: str, zone: str) -> bytes:
        if operateur != self.operateur or zone not in self.__cles:
            raise ValueError(f"aucune clé pour {operateur} dans {zone}")
        return self.__cles[zone]


class GestionnaireCles:
    def __init__(self, cle_maitre: bytes) -> None:
        if len(cle_maitre) < 16:
            raise ValueError("la clé maître doit faire au moins 16 octets")
        self.__cle_maitre = cle_maitre

    def cle_pour(self, operateur: str, zone: str) -> bytes:
        info = b"sms-ordre-v1|" + operateur.encode("utf-8") + b"|" + zone.encode("utf-8")
        return hkdf_sha256(self.__cle_maitre, info)

    @classmethod
    def depuis_environnement(cls, env: Mapping[str, str] | None = None) -> "GestionnaireCles":
        env = os.environ if env is None else env
        valeur = env.get("SMS_CLE_MAITRE", "").strip()
        if valeur:
            try:
                return cls(bytes.fromhex(valeur))
            except ValueError as exc:
                raise ValueError(
                    "SMS_CLE_MAITRE doit être une chaîne hexadécimale valide"
                ) from exc
        # Démo uniquement : clé éphémère, différente à chaque lancement.
        return cls(secrets.token_bytes(32))
