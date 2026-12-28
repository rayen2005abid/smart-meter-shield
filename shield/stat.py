"""Niveau 3 : détection statistique des mesures falsifiées.

Trois signaux complémentaires, tous explicables et calibrés sur des données SANS attaque
puis FIGÉS (`ReferenceStat.figee`) :

1. Bilan d'énergie (physique) : mesure du transformateur comparée à la somme des compteurs
   en aval, en tenant compte des pertes techniques attendues et du bruit. Les données
   manquantes (NaN) sont ignorées : une donnée absente n'est pas une fraude.
2. Score z robuste par compteur, par créneau horaire et par type de jour
   `z = (x - médiane) / (1,4826 × MAD)`, calculé sur le rapport au compteur médian de la zone
   (ce qui annule les variations communes : heure, saison). Détecte une falsification qui ne
   touche qu'une partie des compteurs.
3. Concentrateur figé : toutes les valeurs d'un concentrateur identiques sur plusieurs
   intervalles, ou horodatages qui n'avancent pas. Traité à part d'une fraude.

CUSUM (`cusum_pas`) est fourni pour les dérives lentes ; il est désactivé par défaut.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from shield.config import ConfigSimulation, ConfigStat
from shield.events import Raison
from sim.topology import Topologie

FACTEUR_MAD = 1.4826
PLANCHER_REL_SIGMA = 0.02  # plancher de l'écart-type robuste : 2 % de la médiane


@dataclass
class ReferenceStat:
    """Référence calibrée sans attaque, puis figée."""

    mu_residu: dict[str, float]
    sigma_residu: dict[str, float]
    mediane: np.ndarray  # (n_compteurs, nb_creneaux)
    sigma: np.ndarray  # (n_compteurs, nb_creneaux)
    intervalles_par_jour: int
    figee: bool = True


@dataclass(frozen=True)
class AlerteTransformateur:
    transformateur: str
    ecart_moyen_rel: float  # écart moyen du résidu relatif par rapport à la référence
    fraction_intervalles: float
    raison: Raison = Raison.BILAN_ENERGIE_ANORMAL

    @property
    def score(self) -> float:
        return float(min(1.0, self.fraction_intervalles) * min(1.0, abs(self.ecart_moyen_rel) / 0.25))


@dataclass(frozen=True)
class AlerteCompteur:
    compteur_id: str
    z_moyen: float
    raison: Raison = Raison.SCORE_Z_ELEVE

    @property
    def score(self) -> float:
        return float(min(1.0, abs(self.z_moyen) / 3.0))


@dataclass(frozen=True)
class AlerteConcentrateur:
    concentrateur: str
    raison: Raison = Raison.CONCENTRATEUR_FIGE
    score: float = 1.0


@dataclass
class ResultatStat:
    transformateurs: list[AlerteTransformateur] = field(default_factory=list)
    compteurs: list[AlerteCompteur] = field(default_factory=list)
    concentrateurs: list[AlerteConcentrateur] = field(default_factory=list)

    @property
    def score_global(self) -> float:
        scores = (
            [a.score for a in self.transformateurs]
            + [a.score for a in self.compteurs]
            + [a.score for a in self.concentrateurs]
        )
        return max(scores, default=0.0)

    def suspects(self) -> list[dict]:
        """Liste explicable, classée par score décroissant. Jamais de décision silencieuse."""
        lignes: list[dict] = []
        for a in self.concentrateurs:
            lignes.append({"cible": a.concentrateur, "type": "concentrateur",
                           "raison": a.raison.value, "score": a.score})
        for a in self.transformateurs:
            lignes.append({"cible": a.transformateur, "type": "transformateur",
                           "raison": a.raison.value, "score": round(a.score, 3),
                           "ecart_moyen_rel": round(a.ecart_moyen_rel, 4)})
        for a in self.compteurs:
            lignes.append({"cible": a.compteur_id, "type": "compteur",
                           "raison": a.raison.value, "score": round(a.score, 3),
                           "z_moyen": round(a.z_moyen, 3)})
        return sorted(lignes, key=lambda l: -l["score"])


# ---------------------------------------------------------------------------------------
def _creneaux(nb: int, debut_intervalle: int, ipj: int) -> np.ndarray:
    k = np.arange(nb) + debut_intervalle
    weekend = ((k // ipj) % 7) >= 5
    return (k % ipj) + ipj * weekend.astype(int)


def _ratios(topo: Topologie, lectures: np.ndarray) -> np.ndarray:
    """Rapport de chaque compteur au compteur médian de sa zone, à chaque intervalle."""
    ratios = np.empty_like(lectures, dtype=np.float64)
    for zone in topo.zones:
        idx = [topo.indice(c.id) for c in topo.compteurs_de_zone(zone)]
        med = np.nanmedian(lectures[idx], axis=0)
        med = np.where(med > 1e-9, med, np.nan)
        ratios[idx] = lectures[idx] / med
    return ratios


def residu_relatif(
    topo: Topologie,
    lectures: np.ndarray,
    mesures_tr: dict[str, np.ndarray],
    cfg_sim: ConfigSimulation,
) -> dict[str, np.ndarray]:
    """Résidu relatif du bilan d'énergie par transformateur (NaN si donnée manquante)."""
    res: dict[str, np.ndarray] = {}
    for tr in topo.transformateurs:
        idx = [topo.indice(c.id) for c in topo.compteurs_de_transformateur(tr)]
        somme = lectures[idx].sum(axis=0)  # NaN propagé si un compteur manque
        attendu = somme * (1.0 + cfg_sim.pertes_techniques_rel)
        with np.errstate(divide="ignore", invalid="ignore"):
            res[tr] = (mesures_tr[tr] - attendu) / attendu
    return res


def calibrer_reference(
    topo: Topologie,
    lectures: np.ndarray,
    mesures_tr: dict[str, np.ndarray],
    cfg_sim: ConfigSimulation,
    cfg_stat: ConfigStat,
    debut_intervalle: int = 0,
) -> ReferenceStat:
    """Calibre la référence sur une période sans attaque (au moins quelques jours)."""
    ipj = 86_400_000 // cfg_sim.pas_ms
    nb = lectures.shape[1]
    if nb < ipj * 7:
        raise ValueError("la calibration demande au moins 7 jours de données sans attaque")

    residus = residu_relatif(topo, lectures, mesures_tr, cfg_sim)
    mu = {tr: float(np.nanmean(r)) for tr, r in residus.items()}
    sig = {tr: float(np.nanstd(r)) for tr, r in residus.items()}

    ratios = _ratios(topo, lectures)
    creneaux = _creneaux(nb, debut_intervalle, ipj)
    nb_cren = 2 * ipj
    n = lectures.shape[0]
    med_glob = np.nanmedian(ratios, axis=1)
    mad_glob = np.nanmedian(np.abs(ratios - med_glob[:, None]), axis=1) * FACTEUR_MAD
    mediane = np.repeat(med_glob[:, None], nb_cren, axis=1)
    sigma = np.repeat(mad_glob[:, None], nb_cren, axis=1)
    for s in range(nb_cren):
        cols = np.where(creneaux == s)[0]
        if len(cols) < 5:
            continue
        m = np.nanmedian(ratios[:, cols], axis=1)
        mad = np.nanmedian(np.abs(ratios[:, cols] - m[:, None]), axis=1) * FACTEUR_MAD
        mediane[:, s] = m
        sigma[:, s] = mad
    sigma = np.maximum(sigma, PLANCHER_REL_SIGMA * np.abs(mediane) + 1e-9)
    return ReferenceStat(mu, sig, mediane, sigma, ipj, True)


def scores_z(
    ref: ReferenceStat,
    topo: Topologie,
    lectures: np.ndarray,
    debut_intervalle: int,
) -> np.ndarray:
    """Score z robuste (n_compteurs, T) : (x - médiane) / (1,4826 × MAD)."""
    ratios = _ratios(topo, lectures)
    cren = _creneaux(lectures.shape[1], debut_intervalle, ref.intervalles_par_jour)
    return (ratios - ref.mediane[:, cren]) / ref.sigma[:, cren]


def concentrateurs_figes(
    topo: Topologie,
    lectures: np.ndarray,
    cfg_stat: ConfigStat,
    horodatages: dict[str, np.ndarray] | None = None,
) -> list[AlerteConcentrateur]:
    """Concentrateurs dont toutes les valeurs sont figées, ou dont l'horloge n'avance pas."""
    alertes: list[AlerteConcentrateur] = []
    k = cfg_stat.nb_intervalles_gel
    for conc in topo.concentrateurs:
        idx = [topo.indice(c.id) for c in topo.compteurs_de_concentrateur(conc)]
        fige = False
        if lectures.shape[1] > k:
            fin = lectures[idx, -(k + 1):]
            fige = bool(np.all(np.diff(fin, axis=1) == 0.0))
        incoherent = False
        if horodatages and conc in horodatages:
            incoherent = bool(np.any(np.diff(horodatages[conc]) <= 0))
        if fige or incoherent:
            alertes.append(AlerteConcentrateur(conc))
    return alertes


def analyser(
    ref: ReferenceStat,
    topo: Topologie,
    lectures: np.ndarray,
    mesures_tr: dict[str, np.ndarray],
    cfg_sim: ConfigSimulation,
    cfg_stat: ConfigStat,
    debut_intervalle: int = 0,
    horodatages: dict[str, np.ndarray] | None = None,
) -> ResultatStat:
    """Analyse une fenêtre de données (typiquement une journée) avec la référence figée."""
    if not ref.figee:
        raise RuntimeError("la référence doit être figée avant l'analyse")
    res = ResultatStat()

    # 1. Concentrateurs figés (traités à part, et exclus des autres signaux).
    res.concentrateurs = concentrateurs_figes(topo, lectures, cfg_stat, horodatages)
    figes = {a.concentrateur for a in res.concentrateurs}

    # 2. Bilan d'énergie par transformateur.
    residus = residu_relatif(topo, lectures, mesures_tr, cfg_sim)
    for tr, r in residus.items():
        ecart = r - ref.mu_residu[tr]
        valide = ~np.isnan(ecart)
        if valide.sum() < 4:
            continue  # trop peu de données : pas de conclusion
        seuil = max(cfg_stat.seuil_residu_sigma * ref.sigma_residu[tr], cfg_stat.seuil_residu_rel_min)
        hors = np.abs(ecart[valide]) > seuil
        fraction = float(hors.mean())
        if fraction >= 0.5:
            res.transformateurs.append(
                AlerteTransformateur(tr, float(np.mean(ecart[valide])), fraction)
            )

    # 3. Score z robuste par compteur (moyenne sur la fenêtre, sans les concentrateurs figés).
    if lectures.shape[1] >= 8:
        z = scores_z(ref, topo, lectures, debut_intervalle)
        z_moy = np.nanmean(z, axis=1)
        # Recentrage par zone : la majorité non touchée définit la normale, ce qui évite que
        # des compteurs falsifiés déplacent la médiane de zone et fassent accuser les autres.
        for zone in topo.zones:
            idx_z = [topo.indice(c.id) for c in topo.compteurs_de_zone(zone)]
            z_moy[idx_z] -= np.nanmedian(z_moy[idx_z])
        for c in topo.compteurs:
            i = topo.indice(c.id)
            if c.concentrateur in figes:
                continue
            if abs(z_moy[i]) > cfg_stat.seuil_z_moyen:
                res.compteurs.append(AlerteCompteur(c.id, float(z_moy[i])))
        res.compteurs.sort(key=lambda a: -abs(a.z_moyen))
    return res


def cusum_pas(
    s_precedent: np.ndarray, z: np.ndarray, k: float
) -> np.ndarray:
    """Un pas de CUSUM bilatéral : S_t = max(0, S_{t-1} + |z_t| - k) (vectorisé par compteur).

    Pour les dérives lentes. Désactivé par défaut (priorité basse) : le bilan d'énergie et le
    score z moyen suffisent à prouver la détection.
    """
    return np.maximum(0.0, s_precedent + np.abs(z) - k)
