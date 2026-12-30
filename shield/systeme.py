"""Assemblage du système complet (simulateur + passerelle + centre de contrôle)."""
from __future__ import annotations

from dataclasses import dataclass

from audit.journal import Journal
from control.centre import CentreControle
from shield.auth import EtatAuth
from shield.config import Configuration
from shield.decision import AutomateReponse
from shield.gateway import Passerelle, construire_passerelle
from shield.keys import GestionnaireCles
from sim.clock import HorlogeVirtuelle
from sim.reseau import ReseauSimule
from sim.topology import Topologie, generer_topologie


@dataclass
class Systeme:
    cfg: Configuration
    topologie: Topologie
    horloge: HorlogeVirtuelle
    reseau: ReseauSimule
    cles: GestionnaireCles
    passerelle: Passerelle
    centre: CentreControle
    journal: Journal | None
    automate: AutomateReponse


def construire_systeme(
    cfg: Configuration | None = None,
    cle_maitre: bytes | None = None,
    journal: Journal | None = None,
    debut_ms: int = 1_000_000,
    seq_initiale: int = 0,
    etat_auth: EtatAuth | None = None,
) -> Systeme:
    cfg = cfg or Configuration()
    topo = generer_topologie(cfg.simulation)
    horloge = HorlogeVirtuelle(debut_ms)
    reseau = ReseauSimule(topo)
    cles = GestionnaireCles(cle_maitre) if cle_maitre else GestionnaireCles.depuis_environnement()
    passerelle = construire_passerelle(cfg, cles, reseau, horloge, journal, seq_initiale,
                                        etat_auth)
    centre = CentreControle(cles, horloge, topo, cfg.simulation.graine)
    automate = AutomateReponse(passerelle, cfg.automate)
    return Systeme(cfg, topo, horloge, reseau, cles, passerelle, centre, journal, automate)


def preparer_systeme(
    systeme: Systeme,
    nb_ordres: int = 120,
    cadence_ms: int = 5000,
    part_sensible: float = 0.5,
) -> Systeme:
    """Calibre le disjoncteur de masse sur un trafic normal SANS attaque, puis fige λ.

    Les ordres du calibrage passent par la passerelle comme tous les autres. À la fin, le
    réseau simulé est remis sous tension (état initial de la démonstration).
    """
    from shield.events import Decision

    observes = []
    debut = systeme.horloge.maintenant()
    for ordre in systeme.centre.trafic_legitime(nb_ordres, cadence_ms, part_sensible):
        evt = systeme.passerelle.traiter_ordre(ordre)
        if evt.decision != Decision.ACCEPTE:
            raise RuntimeError(f"Le trafic de calibrage doit être accepté : {evt.raison.value}")
        if ordre.sensible:
            observes.append(((ordre.operateur, ordre.zone), ordre.horodatage_ms))
    systeme.passerelle.calibrer_masse(observes, systeme.horloge.maintenant() - debut)
    systeme.reseau.reinitialiser()
    return systeme
