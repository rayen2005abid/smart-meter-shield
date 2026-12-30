"""Journal d'audit chaîné par hachage, h_n = SHA256(h_{n-1} || e_n), et scellé par HMAC."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from shield.events import Evenement

HASH_INITIAL = "0" * 64
TAILLE_SCEAU = 220


def _canonique(donnees: dict) -> str:
    return json.dumps(donnees, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def calculer_hash(hash_precedent: str, evenement_canonique: str) -> str:
    return hashlib.sha256(
        hash_precedent.encode("ascii") + evenement_canonique.encode("utf-8")
    ).hexdigest()


@dataclass(frozen=True)
class ResultatVerification:
    valide: bool
    nb_lignes: int
    premiere_ligne_corrompue: int | None = None  # indice à partir de 0
    message: str = "Journal intègre"


def verifier_lignes(lignes: list[str]) -> ResultatVerification:
    precedent = HASH_INITIAL
    for i, ligne in enumerate(lignes):
        try:
            entree = json.loads(ligne)
            evenement_canonique = _canonique(entree["evenement"])
            attendu = calculer_hash(precedent, evenement_canonique)
            coherent = (
                entree["i"] == i
                and entree["prec"] == precedent
                and entree["hash"] == attendu
            )
        except (json.JSONDecodeError, KeyError, TypeError):
            coherent = False
        if not coherent:
            return ResultatVerification(
                False, len(lignes), i, f"Journal altéré à partir de la ligne {i}"
            )
        precedent = entree["hash"]
    return ResultatVerification(True, len(lignes))


def _cle_du_journal(chemin: Path | None) -> tuple[bytes, bool]:
    """Clé des sceaux : SMS_CLE_JOURNAL, sinon un fichier local (démonstration). (clé, nouvelle)."""
    hexa = os.environ.get("SMS_CLE_JOURNAL", "").strip()
    if hexa:
        try:
            cle = bytes.fromhex(hexa)
        except ValueError as exc:
            raise ValueError("SMS_CLE_JOURNAL doit être une chaîne hexadécimale valide") from exc
        if len(cle) < 16:
            raise ValueError("SMS_CLE_JOURNAL doit faire au moins 16 octets")
        return cle, False
    if chemin is None:
        return secrets.token_bytes(32), True
    fichier = chemin.with_name(chemin.name + ".cle")
    if fichier.exists():
        return bytes.fromhex(fichier.read_text(encoding="ascii").strip()), False
    cle = secrets.token_bytes(32)
    fichier.write_text(cle.hex(), encoding="ascii")
    return cle, True


class Journal:
    """Journal en mémoire, avec écriture facultative dans un fichier JSONL.

    La chaîne de hachage seule ne voit pas la suppression des dernières lignes. Un sceau
    HMAC (nombre de lignes, dernière empreinte) est donc réécrit après chaque ajout, à côté du
    journal. Limite : qui remplace à la fois le journal et le sceau par d'anciennes copies n'est
    démasqué que par un reçu (`recu`) conservé ailleurs, par exemple par l'ANCS.
    """

    def __init__(self, chemin: str | Path | None = None) -> None:
        self._lignes: list[str] = []
        self._dernier_hash = HASH_INITIAL
        self._chemin = Path(chemin) if chemin else None
        self._chemin_sceau = None
        if self._chemin:
            self._chemin.parent.mkdir(parents=True, exist_ok=True)
            self._chemin_sceau = self._chemin.with_name(self._chemin.name + ".sceau")
        self._flux = self._flux_sceau = None  # gardés ouverts : rouvrir à chaque ordre est lent
        self._cle, nouvelle = _cle_du_journal(self._chemin)
        if self._chemin:
            existantes = self._lire_fichier()
            verdict = verifier_lignes(existantes)
            # Journal créé avant l'ajout des sceaux : ni clé ni sceau, il est scellé maintenant.
            if verdict.valide and not (nouvelle and not self._chemin_sceau.exists()):
                verdict = self._verifier_sceau(existantes)
            if not verdict.valide:
                raise ValueError(
                    f"Le journal existant est altéré (ligne {verdict.premiere_ligne_corrompue}) : "
                    f"{verdict.message}"
                )
            self._lignes = existantes
            if existantes:
                self._dernier_hash = json.loads(existantes[-1])["hash"]
                self._sceller()

    # --- sceau -------------------------------------------------------------------------
    def _signer(self, nb_lignes: int, empreinte: str) -> str:
        message = f"sms-journal-v1|{nb_lignes}|{empreinte}".encode("ascii")
        return hmac.new(self._cle, message, hashlib.sha256).hexdigest()

    def recu(self) -> dict:
        """Preuve à conserver hors de la passerelle : fixe la longueur et le contenu du journal."""
        n = len(self._lignes)
        return {"nb_lignes": n, "hash": self._dernier_hash, "sceau": self._signer(n, self._dernier_hash)}

    def _sceller(self) -> None:
        if self._chemin_sceau:
            # Longueur fixe : le fichier est réécrit sur place, sans jamais être vidé.
            octets = json.dumps(self.recu()).ljust(TAILLE_SCEAU).encode("ascii")
            if self._flux_sceau is None:
                self._flux_sceau = self._chemin_sceau.open("r+b" if self._chemin_sceau.exists() else "wb")
            self._flux_sceau.seek(0)
            self._flux_sceau.write(octets)
            self._flux_sceau.flush()

    def fermer(self) -> None:
        for flux in (self._flux, self._flux_sceau):
            if flux:
                flux.close()
        self._flux = self._flux_sceau = None

    def _lire_fichier(self) -> list[str]:
        if not self._chemin.exists():
            return []
        return [l for l in self._chemin.read_text(encoding="utf-8").splitlines() if l]

    def _verifier_sceau(self, lignes: list[str]) -> ResultatVerification:
        n = len(lignes)
        try:
            recu = json.loads(self._chemin_sceau.read_text(encoding="ascii"))
        except FileNotFoundError:
            if not lignes:
                return ResultatVerification(True, 0)
            return ResultatVerification(False, n, 0, "Sceau du journal absent")
        except ValueError:
            return ResultatVerification(False, n, 0, "Sceau du journal illisible")
        verdict = self._comparer(recu, lignes)
        # Une seule ligne peut manquer au sceau : arrêt brutal entre les deux écritures.
        if verdict.valide and n > recu["nb_lignes"] + 1:
            return ResultatVerification(False, n, recu["nb_lignes"], "Lignes ajoutées sans sceau")
        return verdict

    def _comparer(self, recu: dict, lignes: list[str]) -> ResultatVerification:
        total = len(lignes)
        try:
            n, empreinte, sceau = recu["nb_lignes"], recu["hash"], recu["sceau"]
            authentique = isinstance(n, int) and n >= 0 and hmac.compare_digest(
                self._signer(n, empreinte).encode(), sceau.encode())
        except (KeyError, TypeError, AttributeError, UnicodeEncodeError):
            authentique = False
        if not authentique:
            return ResultatVerification(False, total, 0, "Sceau invalide : reçu falsifié ou autre clé")
        if n > total:
            return ResultatVerification(
                False, total, total, f"Journal raccourci : {n - total} ligne(s) supprimée(s) à la fin")
        if n and json.loads(lignes[n - 1])["hash"] != empreinte:
            return ResultatVerification(False, total, n - 1, "Journal réécrit : empreinte différente du sceau")
        return ResultatVerification(True, total)

    # --- écriture et vérification ------------------------------------------------------
    def ajouter(self, evenement: Evenement) -> str:
        donnees = json.loads(evenement.model_dump_json())
        canonique = _canonique(donnees)
        nouveau = calculer_hash(self._dernier_hash, canonique)
        entree = {
            "i": len(self._lignes),
            "prec": self._dernier_hash,
            "evenement": donnees,
            "hash": nouveau,
        }
        ligne = _canonique(entree)
        self._lignes.append(ligne)
        self._dernier_hash = nouveau
        if self._chemin:
            if self._flux is None:
                self._flux = self._chemin.open("a", encoding="utf-8", newline="\n")
            self._flux.write(ligne + "\n")
            self._flux.flush()
            self._sceller()
        return nouveau

    def verifier(self, recu: dict | None = None) -> ResultatVerification:
        """Vérifie la chaîne et la longueur, dans le fichier s'il existe ; puis un reçu externe."""
        lignes = self._lire_fichier() if self._chemin else self._lignes
        verdict = verifier_lignes(lignes)
        if verdict.valide:
            verdict = self._comparer(self.recu(), lignes)  # état connu du processus en cours
        if verdict.valide and self._chemin:
            verdict = self._verifier_sceau(lignes)
        if verdict.valide and recu is not None:
            verdict = self._comparer(recu, lignes)
        return verdict

    def __len__(self) -> int:
        return len(self._lignes)

    def lire(self, debut: int = 0, fin: int | None = None) -> list[dict]:
        return [json.loads(l) for l in self._lignes[debut:fin]]

    def evenements(self) -> Iterator[Evenement]:
        for l in self._lignes:
            yield Evenement.model_validate(json.loads(l)["evenement"])

    def lignes_brutes(self) -> list[str]:
        return list(self._lignes)

    @property
    def dernier_hash(self) -> str:
        return self._dernier_hash
