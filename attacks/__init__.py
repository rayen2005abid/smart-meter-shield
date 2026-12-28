"""Scénarios d'attaque S1 à S6 (simulés, contre notre propre simulateur uniquement)."""
from __future__ import annotations

from attacks.base import ResultatScenario, Scenario
from attacks.s1_mauvaise_cle import S1MauvaiseCle
from attacks.s2_rejeu import S2Rejeu
from attacks.s3_rafale import S3Rafale
from attacks.s4_site_critique import S4SiteCritique
from attacks.s5_biais_mesures import S5BiaisMesures
from attacks.s6_concentrateur_fige import S6ConcentrateurFige

SCENARIOS: dict[str, type[Scenario]] = {
    "S1": S1MauvaiseCle,
    "S2": S2Rejeu,
    "S3": S3Rafale,
    "S4": S4SiteCritique,
    "S5": S5BiaisMesures,
    "S6": S6ConcentrateurFige,
}


def lancer(identifiant: str, systeme, seed: int = 0) -> ResultatScenario:
    if identifiant not in SCENARIOS:
        raise KeyError(f"Scénario inconnu : {identifiant}")
    return SCENARIOS[identifiant](systeme).run(seed)


__all__ = ["SCENARIOS", "Scenario", "ResultatScenario", "lancer"]
