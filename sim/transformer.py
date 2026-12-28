"""Mesure de référence au transformateur et défauts de mesure réalistes.

Mesure du transformateur = somme des compteurs en aval + pertes techniques + bruit.
Cette cohérence est indispensable au bilan d'énergie du niveau 3.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from shield.config import ConfigSimulation
from sim.topology import Topologie


@dataclass(frozen=True)
class DefautsMesure:
    """Défauts réalistes appliqués aux mesures remontées (tous nuls par défaut)."""

    prob_manquante: float = 0.0
    prob_decalage: float = 0.0  # mesure décalée d'un intervalle


def pertes_attendues(somme_kw: np.ndarray | float, cfg: ConfigSimulation):
    """Pertes techniques attendues pour une charge aval donnée."""
    return somme_kw * cfg.pertes_techniques_rel


def somme_aval(topo: Topologie, charge: np.ndarray, transformateur: str) -> np.ndarray:
    idx = [topo.indice(c.id) for c in topo.compteurs_de_transformateur(transformateur)]
    return charge[idx].sum(axis=0)


def mesures_transformateurs(
    topo: Topologie,
    charge: np.ndarray,
    cfg: ConfigSimulation,
    defauts: DefautsMesure | None = None,
) -> dict[str, np.ndarray]:
    """Mesure par transformateur (kW), avec NaN pour les données manquantes."""
    defauts = defauts or DefautsMesure()
    resultat: dict[str, np.ndarray] = {}
    for k, tr in enumerate(topo.transformateurs):
        rng = np.random.default_rng([cfg.graine, 10_000 + k])
        somme = somme_aval(topo, charge, tr)
        mesure = somme * (1.0 + cfg.pertes_techniques_rel)
        mesure = mesure * rng.normal(1.0, cfg.bruit_transformateur_rel, size=mesure.shape)
        if defauts.prob_decalage > 0:
            decale = rng.random(mesure.shape) < defauts.prob_decalage
            mesure = np.where(decale, np.roll(mesure, 1), mesure)
        if defauts.prob_manquante > 0:
            manquante = rng.random(mesure.shape) < defauts.prob_manquante
            mesure = np.where(manquante, np.nan, mesure)
        resultat[tr] = mesure
    return resultat
