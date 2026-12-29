"""Niveau 2 : disjoncteur de masse.

Compte les ordres sensibles (coupure, rétablissement) sur une fenêtre glissante, par
(opérateur, zone). Seuil : N > λ + 3√λ, où λ est le nombre attendu d'ordres sensibles
pendant une fenêtre de même durée, pour le même couple, calibré sur des données SANS
attaque puis FIGÉ : aucun apprentissage pendant une activité suspecte.

Un plancher `seuil_min_ordres` évite les fausses alertes quand λ est très petit (avec
λ = 0,25, deux ordres dans la même fenêtre ne sont pas une attaque).

Tout ordre sensible visant un site critique exige le quorum, quel que soit le compteur.
"""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field

from shield.config import ConfigMasse
from shield.events import Commande, Ordre, Raison

Cle = tuple[str, str]  # (opérateur, zone)


@dataclass
class EtatMasse:
    historique: dict[Cle, deque[int]] = field(default_factory=dict)
    lambdas: dict[Cle, float] = field(default_factory=dict)
    figee: bool = False
    coupures_recentes: deque[int] = field(default_factory=deque)
    compteurs_coupes: set[str] = field(default_factory=set)

@dataclass(frozen=True)
class VerdictMasse:
    passe: bool
    raison: Raison | None = None
    details: dict | None = None


def seuil(lam: float, k_sigma: float) -> float:
    return lam + k_sigma * math.sqrt(lam)


def calibrer(
    etat: EtatMasse,
    ordres_sensibles: list[tuple[Cle, int]],
    duree_ms: int,
    cfg: ConfigMasse,
) -> EtatMasse:
    """Estime λ par couple à partir d'une période sans attaque, puis fige la référence.

    `ordres_sensibles` : liste de (couple, horodatage_ms) observés sans attaque.
    λ = nombre moyen d'ordres par fenêtre de `cfg.fenetre_ms`. Un second appel est refusé.
    """
    if etat.figee:
        raise RuntimeError("La référence est figée : recalibrage refusé")
    if duree_ms <= 0:
        raise ValueError("la durée de calibrage doit être positive")
    comptes: dict[Cle, int] = {}
    for cle, _ in ordres_sensibles:
        comptes[cle] = comptes.get(cle, 0) + 1
    nb_fenetres = duree_ms / cfg.fenetre_ms
    for cle, n in comptes.items():
        etat.lambdas[cle] = max(n / nb_fenetres, 0.1)
    etat.figee = True
    # Le trafic de calibrage ne compte pas dans les limites cumulées.
    etat.historique.clear()
    etat.coupures_recentes.clear()
    etat.compteurs_coupes.clear()
    return etat


def evaluer(
    ordre: Ordre,
    etat: EtatMasse,
    cfg: ConfigMasse,
    maintenant_ms: int,
    site_critique: bool,
) -> tuple[EtatMasse, VerdictMasse]:
    """Décide si un ordre peut passer. Ne modifie jamais λ (référence figée)."""
    if not ordre.sensible:
        return etat, VerdictMasse(True)

    cle: Cle = (ordre.operateur, ordre.zone)
    hist = etat.historique.setdefault(cle, deque())
    debut = maintenant_ms - cfg.fenetre_ms
    while hist and hist[0] <= debut:
        hist.popleft()
    hist.append(maintenant_ms)  # les tentatives comptent, même gelées
    n = len(hist)

    lam = etat.lambdas.get(cle, cfg.lambda_defaut)
    limite = max(seuil(lam, cfg.k_sigma), float(cfg.seuil_min_ordres))
    details = {"n_fenetre": n, "lambda": round(lam, 3), "seuil": round(limite, 3)}

    if site_critique:
        return etat, VerdictMasse(False, Raison.SITE_CRITIQUE_QUORUM, details)
    if n > limite:
        return etat, VerdictMasse(False, Raison.RAFALE_DETECTEE, details)
    # Limites cumulées : arrêtent l'attaque lente ou répartie entre zones et opérateurs.
    if ordre.commande == Commande.COUPURE:
        recentes = etat.coupures_recentes
        while recentes and recentes[0] <= debut:
            recentes.popleft()
        recentes.append(maintenant_ms)
        total = len(etat.compteurs_coupes | {ordre.compteur_id})
        for portee, compte, maximum in (
            ("coupures sur le réseau en 10 s", len(recentes), cfg.max_coupures_fenetre),
            ("compteurs coupés sans quorum", total, cfg.max_compteurs_coupes),
        ):
            if compte > maximum:
                return etat, VerdictMasse(
                    False, Raison.LIMITE_CUMULEE,
                    {**details, "portee": portee, "n_cumul": compte, "maximum": maximum},
                )
        etat.compteurs_coupes.add(ordre.compteur_id)
    else:
        etat.compteurs_coupes.discard(ordre.compteur_id)
    return etat, VerdictMasse(True, None, details)
