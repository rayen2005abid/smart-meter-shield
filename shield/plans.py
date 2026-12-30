"""Plans de travaux : coupures légitimes nombreuses, approuvées à l'avance par le quorum.

Un plan fixe un opérateur, une liste de compteurs et une durée. Une fois signé par 2 approbateurs
sur 3, les coupures de cette liste ne comptent plus dans la limite cumulée. Les autres défenses
restent actives : signature, rafale, sites critiques (jamais dans un plan) et confinement.
"""
from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass, field

from shield.config import ConfigMasse
from shield.quorum import ApprobateurInconnu, DemandeCloturee, DemandeInconnue, ErreurQuorum, identites_approbateurs


@dataclass
class Plan:
    id: str
    operateur: str
    compteurs: frozenset[str]
    duree_ms: int
    expire_ms: int  # fin du délai d'approbation, puis fin de validité une fois approuvé
    approbations: set[str] = field(default_factory=set)
    actif: bool = False
    faits: set[str] = field(default_factory=set)

    @property
    def empreinte(self) -> str:
        """Contenu exact signé par les approbateurs."""
        texte = "|".join([self.id, self.operateur, str(self.duree_ms), *sorted(self.compteurs)])
        return hashlib.sha256(texte.encode("utf-8")).hexdigest()

    def resume(self) -> dict:
        return {"id": self.id, "operateur": self.operateur, "nb_compteurs": len(self.compteurs),
                "duree_ms": self.duree_ms, "expire_ms": self.expire_ms, "actif": self.actif,
                "approbations": sorted(self.approbations), "nb_faits": len(self.faits),
                "empreinte": self.empreinte}


@dataclass
class EtatPlans:
    plans: dict[str, Plan] = field(default_factory=dict)

    def purger(self, maintenant_ms: int) -> None:
        for p in [p for p in self.plans.values() if maintenant_ms >= p.expire_ms]:
            del self.plans[p.id]

    def couvre(self, operateur: str, compteur_id: str, maintenant_ms: int) -> Plan | None:
        """Plan approuvé et en cours qui autorise encore la coupure de ce compteur."""
        self.purger(maintenant_ms)
        for p in self.plans.values():
            if p.actif and p.operateur == operateur and compteur_id in p.compteurs - p.faits:
                return p
        return None


def proposer(etat: EtatPlans, operateur: str, compteurs: list[str], duree_ms: int,
             cfg: ConfigMasse, maintenant_ms: int) -> Plan:
    etat.purger(maintenant_ms)
    if not compteurs or len(set(compteurs)) > cfg.max_compteurs_plan:
        raise ErreurQuorum(f"Un plan contient de 1 à {cfg.max_compteurs_plan} compteurs.")
    if not 0 < duree_ms <= cfg.duree_max_plan_ms:
        raise ErreurQuorum("La durée du plan est invalide (24 heures au plus).")
    if len(etat.plans) >= cfg.max_plans:
        raise ErreurQuorum("Trop de plans de travaux ouverts.")
    plan = Plan(f"plan-{secrets.token_hex(6)}", operateur, frozenset(compteurs), duree_ms,
                maintenant_ms + cfg.expiration_plan_ms)
    etat.plans[plan.id] = plan
    return plan


def approuver(etat: EtatPlans, plan_id: str, approbateur: str, cfg: ConfigMasse, maintenant_ms: int) -> Plan:
    if approbateur not in identites_approbateurs(cfg):
        raise ApprobateurInconnu(f"Approbateur inconnu : {approbateur}")
    etat.purger(maintenant_ms)
    plan = etat.plans.get(plan_id)
    if plan is None:
        raise DemandeInconnue(f"Plan de travaux inconnu ou expiré : {plan_id}")
    if plan.actif:
        raise DemandeCloturee("Ce plan de travaux est déjà approuvé.")
    plan.approbations.add(approbateur)
    if len(plan.approbations) >= cfg.quorum_requis:
        plan.actif = True
        plan.expire_ms = maintenant_ms + plan.duree_ms
    return plan
