"""S1 : ordres signés avec une mauvaise clé (clé volée ou devinée, mais incorrecte)."""
from __future__ import annotations

import random

from attacks.base import ResultatScenario, Scenario
from shield.decision import Etat
from shield.events import Commande, Decision, Raison
from shield.keys import GestionnaireCles


class S1MauvaiseCle(Scenario):
    id = "S1"
    nom = "Ordre signé avec une mauvaise clé"
    attendu = "Tous les ordres sont rejetés au niveau 1 ; aucun compteur n'est affecté."
    NB_ORDRES = 20

    def _jouer(self, rng: random.Random, res: ResultatScenario) -> None:
        s = self.systeme
        mauvaises_cles = GestionnaireCles(rng.randbytes(32))
        cibles = self.compteurs_ordinaires("zone-0")
        avant = s.reseau.nb_ordres_appliques
        rejets = 0
        for _ in range(self.NB_ORDRES):
            s.horloge.avancer(200)
            ordre = self.forger(mauvaises_cles, rng, "op-1", "zone-0", rng.choice(cibles),
                                Commande.COUPURE)
            evt = self.passerelle.traiter_ordre(ordre)
            if evt.decision == Decision.REJETE and evt.raison == Raison.SIGNATURE_INVALIDE:
                rejets += 1
        res.mesures = {
            "ordres_envoyes": self.NB_ORDRES,
            "ordres_rejetes": rejets,
            "compteurs_coupes": s.reseau.nb_coupes(),
            "etat_reponse": s.automate.etat.etat.name,
        }
        res.verifications = {
            "tous_les_ordres_rejetes": rejets == self.NB_ORDRES,
            "aucun_compteur_affecte": s.reseau.nb_ordres_appliques == avant
            and s.reseau.nb_coupes() == 0,
            "reponse_escaladee": s.automate.etat.etat >= Etat.SURVEILLANCE,
        }
