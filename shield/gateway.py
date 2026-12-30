"""Passerelle de défense : le SEUL chemin des ordres vers le réseau simulé.

Pipeline : auth (niveau 1) -> disjoncteur de masse (niveau 2) -> livraison.
Le niveau 3 (statistique) et l'automate de réponse s'y branchent via `confinement` et
`bloquer_concentrateur`.

Mode dégradé : si la passerelle est indisponible, aucun ordre sensible n'est transmis et
il n'existe AUCUN contournement automatique.
"""
from __future__ import annotations

import time
from typing import Callable

from audit.journal import Journal
from shield import auth, mass, plans, quorum
from shield.config import Configuration
from shield.events import (
    Commande,
    Decision,
    Evenement,
    Ordre,
    Raison,
    TypeEvenement,
)
from shield.keys import GestionnaireCles
from sim.clock import HorlogeVirtuelle
from sim.reseau import LiaisonPasserelle, TerrainInjoignable
from sim.topology import Topologie

Ecouteur = Callable[[Evenement], None]


class Passerelle:
    def __init__(
        self,
        cfg: Configuration,
        cles: GestionnaireCles,
        liaison: LiaisonPasserelle,
        topo: Topologie,
        horloge: HorlogeVirtuelle,
        journal: Journal | None = None,
        seq_initiale: int = 0,
        etat_auth: auth.EtatAuth | None = None,
    ) -> None:
        self.cfg = cfg
        self._cles = cles
        self._liaison = liaison
        self.topologie = topo
        self.horloge = horloge
        self.journal = journal
        self.etat_auth = etat_auth if etat_auth is not None else auth.EtatAuth()
        self.etat_plans = plans.EtatPlans()
        self.etat_masse = mass.EtatMasse()
        self.etat_quorum = quorum.EtatQuorum()
        self.indisponible = False  # mode dégradé
        self.confinement = False  # positionné par l'automate de réponse
        self.concentrateurs_isoles: set[str] = set()
        self._ecouteurs: list[Ecouteur] = []
        self._seq = seq_initiale
        # DÉMONSTRATION UNIQUEMENT : simule un réseau sans passerelle pour la comparaison
        # « sans Shield / avec Shield ». Désactivé par défaut, jamais utilisé par les tests de sécurité.
        self.sans_protection = False
        # Première étape d'un déploiement : tout vérifier et tout signaler, sans rien bloquer.
        self.observation = False
        self.latences_us: list[float] = []
        self.evenements: list[Evenement] = []
        self.conserver_evenements = True

    @property
    def sequence(self) -> int:
        return self._seq

    # --- observation -------------------------------------------------------------------
    def ecouter(self, ecouteur: Ecouteur) -> None:
        self._ecouteurs.append(ecouteur)

    def _emettre(
        self,
        ordre: Ordre | None,
        niveau: int,
        decision: Decision,
        raison: Raison,
        details: dict | None = None,
        *,
        acteur: str | None = None,
        zone: str | None = None,
        cible: str | None = None,
        type_: TypeEvenement = TypeEvenement.DECISION,
    ) -> Evenement:
        self._seq += 1
        evt = Evenement(
            id=f"evt-{self._seq:06d}",
            horodatage_ms=self.horloge.maintenant(),
            acteur=acteur or (ordre.operateur if ordre else "passerelle"),
            zone=zone or (ordre.zone if ordre else "global"),
            type=type_,
            cible=cible or (ordre.compteur_id if ordre else "reseau"),
            niveau=niveau,
            decision=decision,
            raison=raison,
            details=details or {},
        )
        if self.journal is not None:
            self.journal.ajouter(evt)
        if self.conserver_evenements:
            self.evenements.append(evt)
        for ecouteur in self._ecouteurs:
            ecouteur(evt)
        return evt

    def retirer_ecouteur(self, ecouteur: Ecouteur) -> None:
        if ecouteur in self._ecouteurs:
            self._ecouteurs.remove(ecouteur)

    # --- calibrage ---------------------------------------------------------------------
    def calibrer_masse(
        self, ordres_sensibles: list[tuple[tuple[str, str], int]], duree_ms: int
    ) -> None:
        mass.calibrer(self.etat_masse, ordres_sensibles, duree_ms, self.cfg.masse)

    # --- traitement d'un ordre ---------------------------------------------------------
    def traiter_ordre(self, ordre: Ordre) -> Evenement:
        debut = time.perf_counter_ns()
        try:
            return self._traiter(ordre)
        finally:
            self.latences_us.append((time.perf_counter_ns() - debut) / 1000.0)

    def _traiter(self, ordre: Ordre) -> Evenement:
        maintenant = self.horloge.maintenant()

        # Démonstration « sans Shield » : aucune vérification (réseau historique non protégé).
        if self.sans_protection:
            if self.topologie.compteur(ordre.compteur_id) is None:
                return self._emettre(ordre, 0, Decision.REJETE, Raison.COMPTEUR_INCONNU)
            return self._livrer(
                ordre, 0, Raison.PROTECTION_DESACTIVEE, {"protection": "desactivee"}
            )

        # Mode dégradé : aucun ordre sensible n'est transmis, pas de contournement.
        if self.indisponible and ordre.sensible:
            return self._emettre(ordre, 0, Decision.REJETE, Raison.MODE_DEGRADE)

        niveau, decision, raison, details, plan = self._juger(ordre, maintenant)
        if decision != Decision.ACCEPTE:
            if self.observation and self.topologie.compteur(ordre.compteur_id) is not None:
                # Observation : l'ordre passe comme avant l'installation du Shield, mais on
                # consigne ce qui aurait été décidé.
                return self._livrer(ordre, niveau, Raison.OBSERVATION,
                                    {**(details or {}), "aurait": decision.value, "raison": raison.value})
            if decision == Decision.GELE:
                return self._geler(ordre, raison, details)
            return self._emettre(ordre, niveau, decision, raison, details)
        if plan is None:
            return self._livrer(ordre, 2, raison, details, sans_approbation=True)
        evt = self._livrer(ordre, 2, raison, {**(details or {}), "plan_id": plan.id})
        if evt.decision == Decision.ACCEPTE:
            plan.faits.add(ordre.compteur_id)
        return evt

    def _juger(self, ordre: Ordre, maintenant: int):
        """Décide sans agir sur le réseau : (niveau, décision, raison, détails, plan de travaux)."""
        # Niveau 1 : authenticité et fraîcheur.
        _, v = auth.verifier(ordre, self.etat_auth, self._cles, self.cfg.auth, maintenant)
        if not v.ok:
            return 1, Decision.REJETE, v.raison, v.details, None

        compteur = self.topologie.compteur(ordre.compteur_id)
        if compteur is None:
            return 1, Decision.REJETE, Raison.COMPTEUR_INCONNU, None, None
        if compteur.zone != ordre.zone:
            return 1, Decision.REJETE, Raison.ZONE_INCOHERENTE, None, None

        # Niveau 2 : disjoncteur de masse et sites critiques.
        plan = None
        if ordre.commande == Commande.COUPURE and compteur.critique is None and not self.confinement:
            plan = self.etat_plans.couvre(ordre.operateur, ordre.compteur_id, maintenant)
        _, vm = mass.evaluer(
            ordre,
            self.etat_masse,
            self.cfg.masse,
            maintenant,
            site_critique=compteur.critique is not None,
            planifie=plan is not None,
        )
        if not vm.passe:
            return 2, Decision.GELE, vm.raison, vm.details, None

        # Confinement : seuls les ordres approuvés par quorum passent.
        if self.confinement and ordre.sensible:
            return 2, Decision.GELE, Raison.CONFINEMENT_QUORUM_REQUIS, vm.details, None
        return 2, Decision.ACCEPTE, Raison.ORDRE_VALIDE, vm.details, plan

    def _geler(self, ordre: Ordre, raison: Raison, details: dict | None) -> Evenement:
        _, demande = quorum.creer_demande(
            self.etat_quorum, ordre, raison, self.cfg.masse, self.horloge.maintenant()
        )
        det = dict(details or {})
        det["demande_id"] = demande.id
        return self._emettre(ordre, 2, Decision.GELE, raison, det)

    def _livrer(
        self, ordre: Ordre, niveau: int, raison: Raison, details: dict | None = None,
        sans_approbation: bool = False,
    ) -> Evenement:
        try:
            ok = self._liaison.appliquer(ordre.compteur_id, ordre.commande)
        except TerrainInjoignable:
            return self._emettre(ordre, niveau, Decision.REJETE, Raison.TERRAIN_INJOIGNABLE, details)
        if not ok:
            return self._emettre(
                ordre, niveau, Decision.REJETE, Raison.CONCENTRATEUR_ISOLE, details
            )
        if not self.sans_protection:
            mass.enregistrer_execution(
                self.etat_masse, ordre, self.horloge.maintenant(), sans_approbation
            )
        return self._emettre(ordre, niveau, Decision.ACCEPTE, raison, details)

    # --- plans de travaux --------------------------------------------------------------
    def proposer_plan(self, operateur: str, compteurs: list[str], duree_ms: int) -> plans.Plan:
        for cid in compteurs:
            c = self.topologie.compteur(cid)
            if c is None:
                raise quorum.ErreurQuorum(f"Compteur inconnu : {cid}")
            if c.critique:
                raise quorum.ErreurQuorum("Un site critique ne peut pas figurer dans un plan de travaux.")
        plan = plans.proposer(self.etat_plans, operateur, compteurs, duree_ms, self.cfg.masse,
                              self.horloge.maintenant())
        self._emettre(None, 2, Decision.GELE, Raison.PLAN_PROPOSE,
                      {"nb_compteurs": len(plan.compteurs), "empreinte": plan.empreinte},
                      acteur=operateur, cible=plan.id, type_=TypeEvenement.ORDRE)
        return plan

    def approuver_plan(self, plan_id: str, approbateur: str) -> plans.Plan:
        plan = plans.approuver(self.etat_plans, plan_id, approbateur, self.cfg.masse,
                               self.horloge.maintenant())
        self._emettre(None, 2, Decision.ACCEPTE if plan.actif else Decision.GELE, Raison.PLAN_SIGNE,
                      {"approbations": len(plan.approbations), "actif": plan.actif},
                      acteur=approbateur, cible=plan.id, type_=TypeEvenement.ORDRE)
        return plan

    # --- quorum ------------------------------------------------------------------------
    def approuver(self, demande_id: str, approbateur: str) -> list[Evenement]:
        maintenant = self.horloge.maintenant()
        _, d = quorum.approuver(
            self.etat_quorum, demande_id, approbateur, self.cfg.masse, maintenant
        )
        evt = self._emettre(
            d.ordre,
            2,
            Decision.GELE,
            Raison.APPROBATION_ENREGISTREE,
            {
                "demande_id": d.id,
                "approbateur": approbateur,
                "approbations": len(d.approbations),
                "requises": self.cfg.masse.quorum_requis,
                "statut": d.statut.value,
            },
            acteur=approbateur,
        )
        return [evt] + self.avancer_temps()

    def refuser(self, demande_id: str, approbateur: str) -> list[Evenement]:
        maintenant = self.horloge.maintenant()
        _, d = quorum.refuser(
            self.etat_quorum, demande_id, approbateur, self.cfg.masse, maintenant
        )
        if d.statut == quorum.StatutDemande.REFUSEE:
            return [
                self._emettre(
                    d.ordre,
                    2,
                    Decision.REJETE,
                    Raison.QUORUM_REFUSE,
                    {"demande_id": d.id, "refus": len(d.refus)},
                    acteur=approbateur,
                )
            ]
        return [
            self._emettre(
                d.ordre,
                2,
                Decision.GELE,
                Raison.APPROBATION_ENREGISTREE,
                {
                    "demande_id": d.id,
                    "approbateur": approbateur,
                    "approbations": len(d.approbations),
                    "requises": self.cfg.masse.quorum_requis,
                    "statut": d.statut.value,
                    "refus": len(d.refus),
                },
                acteur=approbateur,
            )
        ]

    def avancer_temps(self) -> list[Evenement]:
        """Libère les ordres dont le délai de rétractation est écoulé, expire les autres."""
        _, autorisees, expirees = quorum.avancer(
            self.etat_quorum, self.cfg.masse, self.horloge.maintenant()
        )
        evts: list[Evenement] = []
        for d in autorisees:
            if self.indisponible:
                evts.append(self._emettre(d.ordre, 0, Decision.REJETE, Raison.MODE_DEGRADE))
            else:
                evts.append(
                    self._livrer(
                        d.ordre, 2, Raison.QUORUM_ATTEINT, {"demande_id": d.id}
                    )
                )
        for d in expirees:
            evts.append(
                self._emettre(
                    d.ordre, 2, Decision.REJETE, Raison.QUORUM_EXPIRE, {"demande_id": d.id}
                )
            )
        return evts

    def demandes_ouvertes(self) -> list[quorum.Demande]:
        return quorum.demandes_ouvertes(self.etat_quorum)

    # --- hooks pour le niveau 3 / l'automate -------------------------------------------
    def bloquer_concentrateur(self, concentrateur_id: str, raison: Raison) -> Evenement:
        if self.observation:
            return self._emettre(None, 3, Decision.ACCEPTE, Raison.OBSERVATION,
                                 {"concentrateur": concentrateur_id, "aurait": Decision.QUARANTAINE.value,
                                  "raison": raison.value}, cible=concentrateur_id)
        self._liaison.isoler_concentrateur(concentrateur_id)
        self.concentrateurs_isoles.add(concentrateur_id)
        return self._emettre(
            None,
            3,
            Decision.QUARANTAINE,
            raison,
            {"concentrateur": concentrateur_id},
            cible=concentrateur_id,
        )

    def liberer_concentrateur(self, concentrateur_id: str) -> None:
        self._liaison.liberer_concentrateur(concentrateur_id)
        self.concentrateurs_isoles.discard(concentrateur_id)

    def emettre_evenement(self, *args, **kwargs) -> Evenement:
        """Point d'entrée pour les autres composants du bouclier (niveau 3, automate)."""
        return self._emettre(*args, **kwargs)


def construire_passerelle(
    cfg: Configuration,
    cles: GestionnaireCles,
    reseau,
    horloge: HorlogeVirtuelle,
    journal: Journal | None = None,
    seq_initiale: int = 0,
    etat_auth: auth.EtatAuth | None = None,
) -> Passerelle:
    """Seule fabrique autorisée à prendre la liaison du réseau."""
    return Passerelle(
        cfg, cles, reseau.recuperer_liaison(), reseau.topologie, horloge, journal, seq_initiale,
        etat_auth
    )
