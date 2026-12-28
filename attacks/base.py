"""Interface commune des scénarios d'attaque.

IMPORTANT : tous les scénarios sont SIMULÉS et ne visent que notre propre simulateur isolé.
Ils ne contiennent aucun outil réutilisable contre un système réel : ils fabriquent des
ordres pour la passerelle simulée et lisent l'état du réseau simulé en lecture seule.
Ils n'ont aucun accès direct au réseau : seule la passerelle le commande.
"""
from __future__ import annotations

import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from shield import auth
from shield.events import Commande, Evenement, Ordre
from shield.keys import GestionnaireCles
from shield.systeme import Systeme


@dataclass
class ResultatScenario:
    id: str
    nom: str
    attendu: str  # résultat attendu, en français
    evenements: list[Evenement] = field(default_factory=list)
    verifications: dict[str, bool] = field(default_factory=dict)
    mesures: dict[str, Any] = field(default_factory=dict)

    @property
    def succes(self) -> bool:
        """Vrai si le bouclier a produit le résultat attendu."""
        return bool(self.verifications) and all(self.verifications.values())

    def resume(self) -> dict:
        return {
            "id": self.id,
            "nom": self.nom,
            "attendu": self.attendu,
            "succes": self.succes,
            "verifications": self.verifications,
            "mesures": self.mesures,
            "nb_evenements": len(self.evenements),
        }


class Scenario(ABC):
    id: str = ""
    nom: str = ""
    attendu: str = ""

    def __init__(self, systeme: Systeme) -> None:
        self.systeme = systeme
        self.passerelle = systeme.passerelle

    @abstractmethod
    def _jouer(self, rng: random.Random, res: ResultatScenario) -> None:
        """Joue l'attaque contre la passerelle et remplit `res.verifications` / `res.mesures`."""

    def run(self, seed: int = 0) -> ResultatScenario:
        res = ResultatScenario(self.id, self.nom, self.attendu)
        rng = random.Random(f"attaque-{self.id}-{seed}")
        captures: list[Evenement] = []
        self.passerelle.ecouter(captures.append)
        try:
            self._jouer(rng, res)
        finally:
            self.passerelle.retirer_ecouteur(captures.append)
        res.evenements = captures
        return res

    # --- outils pour l'attaquant simulé ------------------------------------------------
    def forger(
        self,
        cles: GestionnaireCles,
        rng: random.Random,
        operateur: str,
        zone: str,
        compteur_id: str,
        commande: Commande,
        horodatage_ms: int | None = None,
    ) -> Ordre:
        return auth.signer(
            cles,
            operateur,
            zone,
            compteur_id,
            commande,
            f"{rng.getrandbits(128):032x}",
            self.systeme.horloge.maintenant() if horodatage_ms is None else horodatage_ms,
        )

    def compteurs_ordinaires(self, zone: str) -> list[str]:
        return [c.id for c in self.systeme.topologie.compteurs_de_zone(zone) if not c.critique]
