"""Courbes de charge synthétiques : jour/nuit, week-end, saison, bruit gaussien.

Jour 0 = lundi. Reproductible : un générateur aléatoire indépendant par compteur,
dérivé de la graine globale.
"""
from __future__ import annotations

import numpy as np

from shield.config import ConfigSimulation
from sim.topology import Topologie

MS_PAR_HEURE = 3_600_000
MS_PAR_JOUR = 86_400_000

# Puissance moyenne de base (kW) des sites critiques par rapport à un foyer.
FACTEUR_CRITIQUE = {"hopital": 40.0, "pompage": 60.0}


def _profil_journalier(heure: np.ndarray, weekend: np.ndarray) -> np.ndarray:
    base = (
        0.55
        + 0.35 * np.exp(-(((heure - 8.0) / 2.0) ** 2))
        + 0.60 * np.exp(-(((heure - 20.0) / 2.5) ** 2))
    )
    midi_weekend = 0.20 * np.exp(-(((heure - 13.0) / 3.0) ** 2))
    return base + np.where(weekend, midi_weekend, 0.0)


def generer_charge(
    topo: Topologie,
    cfg: ConfigSimulation,
    nb_intervalles: int,
    debut_intervalle: int = 0,
) -> np.ndarray:
    """Matrice (nb_compteurs, nb_intervalles) de puissance moyenne en kW."""
    if nb_intervalles <= 0:
        raise ValueError("le nombre d'intervalles doit être positif")
    t = (np.arange(nb_intervalles) + debut_intervalle) * cfg.pas_ms
    heure = (t % MS_PAR_JOUR) / MS_PAR_HEURE
    jour = t // MS_PAR_JOUR
    weekend = (jour % 7) >= 5
    saison = 1.0 + 0.25 * np.cos(2.0 * np.pi * (jour - 200.0) / 365.0)
    forme = _profil_journalier(heure, weekend) * saison

    charge = np.empty((len(topo), nb_intervalles), dtype=np.float64)
    for i, compteur in enumerate(topo.compteurs):
        rng = np.random.default_rng([cfg.graine, i])
        echelle = rng.lognormal(mean=np.log(0.45), sigma=0.35)
        echelle *= FACTEUR_CRITIQUE.get(compteur.critique or "", 1.0)
        bruit = rng.normal(1.0, 0.08, size=nb_intervalles)
        charge[i] = np.clip(echelle * forme * bruit, 0.0, None)
    return charge
