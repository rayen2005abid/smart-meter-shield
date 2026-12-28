"""Données synthétiques pour les scénarios statistiques (S5, S6).

Construit, de façon déterministe, 45 jours de charge et de mesures de transformateur, puis
calibre la référence statistique sur les 30 premiers jours SANS attaque. Mise en cache.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from shield import stat
from shield.config import ConfigSimulation, ConfigStat
from sim.load import generer_charge
from sim.topology import Topologie, generer_topologie
from sim.transformer import DefautsMesure, mesures_transformateurs

JOURS_CALIBRAGE = 30
JOURS_TOTAL = 45
JOUR_ATTAQUE = 40


@dataclass(frozen=True)
class MondeStat:
    topologie: Topologie
    charge: np.ndarray  # (n_compteurs, T), vérité terrain
    mesures_tr: dict[str, np.ndarray]  # mesures physiques des transformateurs
    reference: stat.ReferenceStat
    intervalles_par_jour: int


@lru_cache(maxsize=4)
def construire_monde(cfg_sim: ConfigSimulation, cfg_stat: ConfigStat) -> MondeStat:
    topo = generer_topologie(cfg_sim)
    ipj = 86_400_000 // cfg_sim.pas_ms
    charge = generer_charge(topo, cfg_sim, ipj * JOURS_TOTAL)
    mesures = mesures_transformateurs(
        topo, charge, cfg_sim, DefautsMesure(prob_manquante=0.01, prob_decalage=0.01)
    )
    cal = ipj * JOURS_CALIBRAGE
    ref = stat.calibrer_reference(
        topo, charge[:, :cal], {k: v[:cal] for k, v in mesures.items()}, cfg_sim, cfg_stat
    )
    return MondeStat(topo, charge, mesures, ref, ipj)


def fenetre_jour(monde: MondeStat, jour: int) -> slice:
    return slice(jour * monde.intervalles_par_jour, (jour + 1) * monde.intervalles_par_jour)
