"""Courbes de charge des foyers.

Forme par zone : mesures réelles de quatre zones de Laâyoune (voir sim/donnees/SOURCE.md), ou
formules (jour/nuit, week-end, saison) avec le profil « synthetique ». La répartition entre
foyers et leur bruit individuel sont toujours simulés.

Jour 0 = lundi. Reproductible : un générateur aléatoire indépendant par compteur,
dérivé de la graine globale.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

from shield.config import ConfigSimulation
from sim.topology import Topologie

MS_PAR_HEURE = 3_600_000
MS_PAR_JOUR = 86_400_000
PAS_DONNEES_MS = 900_000
FICHIER_LAAYOUNE = Path(__file__).with_name("donnees") / "laayoune_15min.csv.gz"
NIVEAU_MOYEN = 0.8  # même niveau moyen que le profil synthétique

# Puissance moyenne de base (kW) des sites critiques par rapport à un foyer.
FACTEUR_CRITIQUE = {"hopital": 40.0, "pompage": 60.0}


@lru_cache(maxsize=1)
def profils_laayoune() -> np.ndarray:
    """Matrice (intervalles de 15 min, 4 zones), moyenne 1 par zone, à partir d'un lundi."""
    return np.loadtxt(FICHIER_LAAYOUNE, delimiter=",", skiprows=1)


def _formes_reelles(t: np.ndarray, nb_zones: int) -> list[np.ndarray]:
    donnees = profils_laayoune()
    n = len(donnees)
    k = (t // PAS_DONNEES_MS) % n  # après 52 semaines, on recommence (toujours un lundi)
    part = (t % PAS_DONNEES_MS) / PAS_DONNEES_MS
    valeurs = donnees[k] * (1 - part)[:, None] + donnees[(k + 1) % n] * part[:, None]
    return [NIVEAU_MOYEN * valeurs[:, z % donnees.shape[1]] for z in range(nb_zones)]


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
    if cfg.profil == "laayoune":
        formes = dict(zip(topo.zones, _formes_reelles(t, len(topo.zones))))
    else:
        heure = (t % MS_PAR_JOUR) / MS_PAR_HEURE
        jour = t // MS_PAR_JOUR
        weekend = (jour % 7) >= 5
        saison = 1.0 + 0.25 * np.cos(2.0 * np.pi * (jour - 200.0) / 365.0)
        formes = dict.fromkeys(topo.zones, _profil_journalier(heure, weekend) * saison)

    charge = np.empty((len(topo), nb_intervalles), dtype=np.float64)
    for i, compteur in enumerate(topo.compteurs):
        rng = np.random.default_rng([cfg.graine, i])
        echelle = rng.lognormal(mean=np.log(0.45), sigma=0.35)
        echelle *= FACTEUR_CRITIQUE.get(compteur.critique or "", 1.0)
        bruit = rng.normal(1.0, 0.08, size=nb_intervalles)
        charge[i] = np.clip(echelle * formes[compteur.zone] * bruit, 0.0, None)
    return charge
