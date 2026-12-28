"""Journal d'audit chaîné par hachage : h_n = SHA256(h_{n-1} || e_n)."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from shield.events import Evenement

HASH_INITIAL = "0" * 64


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


class Journal:
    """Journal en mémoire, avec écriture facultative dans un fichier JSONL."""

    def __init__(self, chemin: str | Path | None = None) -> None:
        self._lignes: list[str] = []
        self._dernier_hash = HASH_INITIAL
        self._chemin = Path(chemin) if chemin else None
        if self._chemin:
            self._chemin.parent.mkdir(parents=True, exist_ok=True)
            if self._chemin.exists():
                existantes = [
                    l for l in self._chemin.read_text(encoding="utf-8").splitlines() if l
                ]
                verdict = verifier_lignes(existantes)
                if not verdict.valide:
                    raise ValueError(
                        f"Le journal existant est altéré (ligne {verdict.premiere_ligne_corrompue})"
                    )
                self._lignes = existantes
                if existantes:
                    self._dernier_hash = json.loads(existantes[-1])["hash"]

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
            with self._chemin.open("a", encoding="utf-8", newline="\n") as f:
                f.write(ligne + "\n")
        return nouveau

    def verifier(self) -> ResultatVerification:
        return verifier_lignes(self._lignes)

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
