"""S4 : coupure ciblée d'un hôpital et d'une station de pompage."""
from __future__ import annotations

import random

from attacks.base import ResultatScenario, Scenario
from shield.decision import Etat
from shield.events import Commande, Decision, Raison
from shield.quorum import ErreurQuorum


class S4SiteCritique(Scenario):
    id = "S4"
    nom = "Coupure ciblée d'un hôpital et d'une station de pompage"
    attendu = (
        "Quorum renforcé : les ordres sont gelés, un seul approbateur ne suffit pas, "
        "un intrus ne peut pas approuver ; les sites critiques restent alimentés."
    )

    def _jouer(self, rng: random.Random, res: ResultatScenario) -> None:
        s = self.systeme
        sites = s.topologie.sites_critiques()
        gels = []
        for site in sites:
            s.horloge.avancer(rng.randint(100, 400))
            # Identifiants volés : signature valide pour la zone du site.
            ordre = self.forger(s.cles, rng, "op-1", site.zone, site.id, Commande.COUPURE)
            evt = self.passerelle.traiter_ordre(ordre)
            if evt.decision == Decision.GELE and evt.raison == Raison.SITE_CRITIQUE_QUORUM:
                gels.append(evt.details["demande_id"])

        # L'attaquant tente de s'auto-approuver avec une identité inventée.
        intrus_refuse = False
        if gels:
            try:
                self.passerelle.approuver(gels[0], "approbateur-intrus")
            except ErreurQuorum:
                intrus_refuse = True
            # Un seul approbateur est compromis : insuffisant (quorum 2 sur 3).
            for d in gels:
                self.passerelle.approuver(d, "approbateur-1")
        s.horloge.avancer(s.cfg.masse.delai_retractation_ms + 1)
        self.passerelle.avancer_temps()

        coupes = s.reseau.sites_critiques_coupes()
        res.mesures = {
            "sites_cibles": [x.id for x in sites],
            "ordres_geles": len(gels),
            "sites_critiques_coupes": coupes,
            "intrus_refuse": intrus_refuse,
            "etat_reponse": s.automate.etat.etat.name,
        }
        res.verifications = {
            "tous_les_ordres_geles": len(gels) == len(sites) and len(sites) > 0,
            "intrus_ne_peut_pas_approuver": intrus_refuse,
            "un_approbateur_ne_suffit_pas": not coupes,
            "sites_critiques_alimentes": not coupes,
            "reponse_escaladee": s.automate.etat.etat >= Etat.SURVEILLANCE,
        }
