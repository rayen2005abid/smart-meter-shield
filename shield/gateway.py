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
from shield import auth, mass, quorum
from shield.config import Configuration
from shield.events import (
    Decision,
    Evenement,
    Ordre,
    Raison,
    TypeEvenement,
)
from shield.keys import GestionnaireCles
from sim.clock import HorlogeVirtuelle
from sim.reseau import LiaisonPasserelle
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
    ) -> None:
        self.cfg = cfg
        self._cles = cles
        self._liaison = liaison
        self.topologie = topo
        self.horloge = horloge
        self.journal = journal
        self.etat_auth = auth.EtatAuth()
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

        # Niveau 1 : authenticité et fraîcheur.
        _, v = auth.verifier(ordre, self.etat_auth, self._cles, self.cfg.auth, maintenant)
        if not v.ok:
            return self._emettre(ordre, 1, Decision.REJETE, v.raison, v.details)

        compteur = self.topologie.compteur(ordre.compteur_id)
        if compteur is None:
            return self._emettre(ordre, 1, Decision.REJETE, Raison.COMPTEUR_INCONNU)
        if compteur.zone != ordre.zone:
            return self._emettre(ordre, 1, Decision.REJETE, Raison.ZONE_INCOHERENTE)

        # Niveau 2 : disjoncteur de masse et sites critiques.
        _, vm = mass.evaluer(
            ordre,
            self.etat_masse,
            self.cfg.masse,
            maintenant,
            site_critique=compteur.critique is not None,
        )
        if not vm.passe:
            return self._geler(ordre, vm.raison, vm.details)

        # Confinement : seuls les ordres approuvés par quorum passent.
        if self.confinement and ordre.sensible:
            return self._geler(ordre, Raison.CONFINEMENT_QUORUM_REQUIS, vm.details)

        return self._livrer(ordre, 2, Raison.ORDRE_VALIDE, vm.details)

    def _geler(self, ordre: Ordre, raison: Raison, details: dict | None) -> Evenement:
        _, demande = quorum.creer_demande(
            self.etat_quorum, ordre, raison, self.cfg.masse, self.horloge.maintenant()
        )
        det = dict(details or {})
        det["demande_id"] = demande.id
        return self._emettre(ordre, 2, Decision.GELE, raison, det)

    def _livrer(
        self, ordre: Ordre, niveau: int, raison: Raison, details: dict | None = None
    ) -> Evenement:
        ok = self._liaison.appliquer(ordre.compteur_id, ordre.commande)
        if not ok:
            return self._emettre(
                ordre, niveau, Decision.REJETE, Raison.CONCENTRATEUR_ISOLE, details
            )
        return self._emettre(ordre, niveau, Decision.ACCEPTE, raison, details)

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
) -> Passerelle:
    """Seule fabrique autorisée à prendre la liaison du réseau."""
    return Passerelle(
        cfg, cles, reseau.recuperer_liaison(), reseau.topologie, horloge, journal, seq_initiale
    )
