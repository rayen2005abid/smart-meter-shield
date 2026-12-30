"""Quorum 2 sur 3 : approbation par des approbateurs simulés distincts.

Un ordre gelé passe après `quorum_requis` approbations d'identités DISTINCTES, puis après
un délai de rétractation pendant lequel un refus peut encore l'annuler.
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from enum import Enum

from shield.config import ConfigMasse
from shield.events import Ordre, Raison


class StatutDemande(str, Enum):
    EN_ATTENTE = "en_attente"
    APPROUVEE_RETRACTATION = "approuvee_retractation"
    AUTORISEE = "autorisee"
    REFUSEE = "refusee"
    EXPIREE = "expiree"


class ErreurQuorum(ValueError):
    pass


class DemandeInconnue(ErreurQuorum):
    pass


class ApprobateurInconnu(ErreurQuorum):
    pass


class DemandeCloturee(ErreurQuorum):
    pass


def identites_approbateurs(cfg: ConfigMasse) -> tuple[str, ...]:
    return tuple(f"approbateur-{i + 1}" for i in range(cfg.nb_approbateurs))


@dataclass
class Demande:
    id: str
    ordre: Ordre
    raison_gel: Raison
    creee_ms: int
    expire_ms: int
    approbations: set[str] = field(default_factory=set)
    refus: set[str] = field(default_factory=set)
    statut: StatutDemande = StatutDemande.EN_ATTENTE
    quorum_atteint_ms: int | None = None

    def resume(self) -> dict:
        return {
            "id": self.id,
            "compteur_id": self.ordre.compteur_id,
            "commande": self.ordre.commande.value,
            "zone": self.ordre.zone,
            "raison_gel": self.raison_gel.value,
            "approbations": sorted(self.approbations),
            "refus": sorted(self.refus),
            "statut": self.statut.value,
            "creee_ms": self.creee_ms,
            "expire_ms": self.expire_ms,
        }


@dataclass
class EtatQuorum:
    demandes: dict[str, Demande] = field(default_factory=dict)
    compteur_id: int = 0


def creer_demande(
    etat: EtatQuorum, ordre: Ordre, raison: Raison, cfg: ConfigMasse, maintenant_ms: int
) -> tuple[EtatQuorum, Demande]:
    etat.compteur_id += 1
    d = Demande(
        # Suffixe aléatoire : une approbation signée ne vaut que pour cette demande, même après
        # une réinitialisation ou un redémarrage.
        id=f"dem-{etat.compteur_id:05d}-{secrets.token_hex(4)}",
        ordre=ordre,
        raison_gel=raison,
        creee_ms=maintenant_ms,
        expire_ms=maintenant_ms + cfg.expiration_demande_ms,
    )
    etat.demandes[d.id] = d
    return etat, d


def _demande_ouverte(etat: EtatQuorum, demande_id: str, maintenant_ms: int) -> Demande:
    d = etat.demandes.get(demande_id)
    if d is None:
        raise DemandeInconnue(f"Demande d'approbation inconnue : {demande_id}")
    if d.statut == StatutDemande.EN_ATTENTE and maintenant_ms >= d.expire_ms:
        d.statut = StatutDemande.EXPIREE
    if d.statut not in (StatutDemande.EN_ATTENTE, StatutDemande.APPROUVEE_RETRACTATION):
        raise DemandeCloturee(f"La demande {demande_id} n'est plus ouverte ({d.statut.value})")
    return d


def approuver(
    etat: EtatQuorum,
    demande_id: str,
    approbateur: str,
    cfg: ConfigMasse,
    maintenant_ms: int,
) -> tuple[EtatQuorum, Demande]:
    if approbateur not in identites_approbateurs(cfg):
        raise ApprobateurInconnu(f"Approbateur inconnu : {approbateur}")
    d = _demande_ouverte(etat, demande_id, maintenant_ms)
    if d.statut == StatutDemande.APPROUVEE_RETRACTATION:
        return etat, d  # déjà approuvée, en attente du délai de rétractation
    d.refus.discard(approbateur)
    d.approbations.add(approbateur)  # une même identité ne compte qu'une fois
    if len(d.approbations) >= cfg.quorum_requis:
        d.statut = StatutDemande.APPROUVEE_RETRACTATION
        d.quorum_atteint_ms = maintenant_ms
    return etat, d


def refuser(
    etat: EtatQuorum,
    demande_id: str,
    approbateur: str,
    cfg: ConfigMasse,
    maintenant_ms: int,
) -> tuple[EtatQuorum, Demande]:
    if approbateur not in identites_approbateurs(cfg):
        raise ApprobateurInconnu(f"Approbateur inconnu : {approbateur}")
    d = _demande_ouverte(etat, demande_id, maintenant_ms)
    d.approbations.discard(approbateur)
    d.refus.add(approbateur)
    # Le quorum ne peut plus être atteint : trop de refus.
    if cfg.nb_approbateurs - len(d.refus) < cfg.quorum_requis:
        d.statut = StatutDemande.REFUSEE
    elif d.statut == StatutDemande.APPROUVEE_RETRACTATION and (
        len(d.approbations) < cfg.quorum_requis
    ):
        # Rétractation : un approbateur revient sur sa décision pendant le délai.
        d.statut = StatutDemande.EN_ATTENTE
        d.quorum_atteint_ms = None
    return etat, d


def avancer(
    etat: EtatQuorum, cfg: ConfigMasse, maintenant_ms: int
) -> tuple[EtatQuorum, list[Demande], list[Demande]]:
    """Fait avancer le temps : renvoie (demandes autorisées, demandes expirées)."""
    autorisees: list[Demande] = []
    expirees: list[Demande] = []
    for d in etat.demandes.values():
        if d.statut == StatutDemande.APPROUVEE_RETRACTATION:
            if maintenant_ms >= (d.quorum_atteint_ms or 0) + cfg.delai_retractation_ms:
                d.statut = StatutDemande.AUTORISEE
                autorisees.append(d)
        elif d.statut == StatutDemande.EN_ATTENTE and maintenant_ms >= d.expire_ms:
            d.statut = StatutDemande.EXPIREE
            expirees.append(d)
    return etat, autorisees, expirees


def demandes_ouvertes(etat: EtatQuorum) -> list[Demande]:
    return [
        d
        for d in etat.demandes.values()
        if d.statut in (StatutDemande.EN_ATTENTE, StatutDemande.APPROUVEE_RETRACTATION)
    ]
