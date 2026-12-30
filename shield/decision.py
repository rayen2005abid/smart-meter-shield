"""Automate de réponse : Normal -> Surveillance -> Alerte -> Confinement.

Les transitions sont explicites : aucune transition n'est possible hors de la table.
- Escalade : immédiate, vers n'importe quel niveau supérieur.
- Retour : un seul niveau à la fois, et seulement après `duree_retour_normal_ms` sans
  signal au moins aussi fort que l'état courant (retour progressif).

En Confinement : seuls les ordres approuvés par quorum passent (`passerelle.confinement`),
et les concentrateurs suspects sont mis en quarantaine.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Callable

from shield.config import ConfigAutomate
from shield.events import Decision, Evenement, Raison, TypeEvenement
from shield.gateway import Passerelle
from shield.stat import ResultatStat


class Etat(IntEnum):
    NORMAL = 0
    SURVEILLANCE = 1
    ALERTE = 2
    CONFINEMENT = 3


LIBELLES_ETAT = {
    Etat.NORMAL: "Normal",
    Etat.SURVEILLANCE: "Surveillance",
    Etat.ALERTE: "Alerte",
    Etat.CONFINEMENT: "Confinement",
}

# Table de transitions autorisées : escalade vers tout niveau supérieur, retour d'un cran.
TRANSITIONS: dict[Etat, frozenset[Etat]] = {
    Etat.NORMAL: frozenset({Etat.SURVEILLANCE, Etat.ALERTE, Etat.CONFINEMENT}),
    Etat.SURVEILLANCE: frozenset({Etat.NORMAL, Etat.ALERTE, Etat.CONFINEMENT}),
    Etat.ALERTE: frozenset({Etat.SURVEILLANCE, Etat.CONFINEMENT}),
    Etat.CONFINEMENT: frozenset({Etat.ALERTE}),
}


class TransitionInterdite(ValueError):
    pass


@dataclass
class EtatReponse:
    etat: Etat = Etat.NORMAL
    depuis_ms: int = 0
    dernier_signal_ms: int = 0  # dernier signal au moins aussi fort que l'état courant


def etat_cible(score: float, cfg: ConfigAutomate) -> Etat:
    if score >= cfg.score_confinement:
        return Etat.CONFINEMENT
    if score >= cfg.score_alerte:
        return Etat.ALERTE
    if score >= cfg.score_surveillance:
        return Etat.SURVEILLANCE
    return Etat.NORMAL


def traiter_signal(
    e: EtatReponse, score: float, maintenant_ms: int, cfg: ConfigAutomate
) -> tuple[EtatReponse, tuple[Etat, Etat] | None]:
    """Fonction de transition : renvoie le nouvel état et la transition éventuelle (de, vers)."""
    cible = etat_cible(score, cfg)
    ancien = e.etat
    if cible >= ancien and cible > Etat.NORMAL:
        e.dernier_signal_ms = maintenant_ms  # signal au moins aussi fort que l'état courant
    nouveau = ancien
    if cible > ancien:
        nouveau = cible  # escalade immédiate
    elif ancien > Etat.NORMAL and cible < ancien:
        calme = maintenant_ms - e.dernier_signal_ms
        if calme >= cfg.duree_retour_normal_ms:
            nouveau = Etat(ancien - 1)  # retour progressif, un cran à la fois
    if nouveau == ancien:
        return e, None
    if nouveau not in TRANSITIONS[ancien]:
        raise TransitionInterdite(
            f"Transition interdite : {LIBELLES_ETAT[ancien]} -> {LIBELLES_ETAT[nouveau]}"
        )
    e.etat = nouveau
    e.depuis_ms = maintenant_ms
    if nouveau < ancien:
        e.dernier_signal_ms = maintenant_ms  # repart de zéro pour le cran suivant
    return e, (ancien, nouveau)


@dataclass
class AutomateReponse:
    """Relie la passerelle, la détection statistique et l'automate."""

    passerelle: Passerelle
    cfg: ConfigAutomate
    sur_confinement: Callable[[Evenement], None] | None = None  # ex. génération de rapport
    etat: EtatReponse = field(default_factory=EtatReponse)
    historique: list[tuple[int, Etat, Etat, str]] = field(default_factory=list)
    _rejets_auth: deque = field(default_factory=deque)

    def __post_init__(self) -> None:
        self.etat.depuis_ms = self.passerelle.horloge.maintenant()
        self.etat.dernier_signal_ms = self.etat.depuis_ms
        self.passerelle.ecouter(self._ecouter)

    # --- signaux -----------------------------------------------------------------------
    def _ecouter(self, evt: Evenement) -> None:
        if evt.raison == Raison.CHANGEMENT_ETAT:
            return
        raison = evt.raison
        if raison == Raison.OBSERVATION:  # même jugement qu'en protection, sans blocage
            raison = Raison(evt.details["raison"])
        if raison in (Raison.RAFALE_DETECTEE, Raison.LIMITE_CUMULEE):
            self.signaler(0.9, evt.horodatage_ms, "rafale d'ordres sensibles")
        elif raison in (Raison.SIGNATURE_INVALIDE, Raison.REJEU):
            self._rejets_auth.append(evt.horodatage_ms)
            while self._rejets_auth and self._rejets_auth[0] < evt.horodatage_ms - 60_000:
                self._rejets_auth.popleft()
            n = len(self._rejets_auth)
            if n >= 20:
                self.signaler(0.65, evt.horodatage_ms, "ordres falsifiés ou rejoués répétés")
            elif n >= 3:
                self.signaler(0.4, evt.horodatage_ms, "ordres falsifiés ou rejoués")
        elif raison == Raison.SITE_CRITIQUE_QUORUM:
            self.signaler(0.4, evt.horodatage_ms, "ordre sensible sur un site critique")

    def signaler(self, score: float, maintenant_ms: int, motif: str) -> Evenement | None:
        _, trans = traiter_signal(self.etat, score, maintenant_ms, self.cfg)
        if trans is None:
            return None
        return self._appliquer_transition(trans, maintenant_ms, motif, score)

    def tick(self) -> Evenement | None:
        """À appeler quand le temps simulé avance : gère le retour progressif au calme."""
        return self.signaler(0.0, self.passerelle.horloge.maintenant(), "retour au calme")

    def appliquer_stat(self, resultat: ResultatStat) -> list[Evenement]:
        """Applique un résultat de détection statistique : quarantaine + signal à l'automate."""
        evts: list[Evenement] = []
        maintenant = self.passerelle.horloge.maintenant()
        for a in resultat.concentrateurs:
            if a.concentrateur not in self.passerelle.concentrateurs_isoles:
                evts.append(
                    self.passerelle.bloquer_concentrateur(
                        a.concentrateur, Raison.CONCENTRATEUR_EN_QUARANTAINE
                    )
                )
        for a in resultat.transformateurs:
            evts.append(
                self.passerelle.emettre_evenement(
                    None, 3, Decision.GELE, Raison.BILAN_ENERGIE_ANORMAL,
                    {"ecart_moyen_rel": round(a.ecart_moyen_rel, 4),
                     "fraction_intervalles": round(a.fraction_intervalles, 3)},
                    acteur="detection_statistique", zone="global", cible=a.transformateur,
                    type_=TypeEvenement.ALERTE,
                )
            )
        for a in resultat.silences:
            evts.append(
                self.passerelle.emettre_evenement(
                    None, 3, Decision.GELE, Raison.COMPTEURS_MUETS,
                    {"nb_compteurs": len(a.compteurs), "premiers": list(a.compteurs[:5])},
                    acteur="detection_statistique", zone="global", cible=a.transformateur,
                    type_=TypeEvenement.ALERTE,
                )
            )
        if resultat.compteurs:
            evts.append(
                self.passerelle.emettre_evenement(
                    None, 3, Decision.GELE, Raison.SCORE_Z_ELEVE,
                    {"nb_compteurs": len(resultat.compteurs),
                     "premiers": [a.compteur_id for a in resultat.compteurs[:5]]},
                    acteur="detection_statistique", zone="global", cible="compteurs",
                    type_=TypeEvenement.ALERTE,
                )
            )
        evt = self.signaler(resultat.score_global, maintenant, "détection statistique")
        if evt:
            evts.append(evt)
        return evts

    # --- transitions -------------------------------------------------------------------
    def _appliquer_transition(
        self, trans: tuple[Etat, Etat], maintenant_ms: int, motif: str, score: float
    ) -> Evenement:
        ancien, nouveau = trans
        self.historique.append((maintenant_ms, ancien, nouveau, motif))
        self.passerelle.confinement = nouveau == Etat.CONFINEMENT
        evt = self.passerelle.emettre_evenement(
            None, 3, Decision.GELE if nouveau == Etat.CONFINEMENT else Decision.ACCEPTE,
            Raison.CHANGEMENT_ETAT,
            {"de": LIBELLES_ETAT[ancien], "vers": LIBELLES_ETAT[nouveau],
             "motif": motif, "score": round(score, 3)},
            acteur="automate", zone="global", cible="reponse", type_=TypeEvenement.ALERTE,
        )
        if nouveau == Etat.CONFINEMENT and self.sur_confinement:
            self.sur_confinement(evt)
        return evt

    def reinitialiser(self) -> None:
        self.etat = EtatReponse(Etat.NORMAL, self.passerelle.horloge.maintenant(),
                                self.passerelle.horloge.maintenant())
        self.passerelle.confinement = False
        self._rejets_auth.clear()
        self.historique.clear()
