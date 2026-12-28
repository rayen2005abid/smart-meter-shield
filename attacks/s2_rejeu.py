"""S2 : rejeu d'un ordre légitime intercepté."""
from __future__ import annotations

import random

from attacks.base import ResultatScenario, Scenario
from shield.events import Commande, Decision, Raison


class S2Rejeu(Scenario):
    id = "S2"
    nom = "Rejeu d'un ordre légitime intercepté"
    attendu = "L'ordre d'origine passe une seule fois ; chaque rejeu est rejeté (nonce déjà vu)."
    NB_REJEUX = 5

    def _jouer(self, rng: random.Random, res: ResultatScenario) -> None:
        s = self.systeme
        cible = rng.choice(self.compteurs_ordinaires("zone-1"))
        legitime = s.centre.emettre(cible, Commande.COUPURE)  # ordre réel du centre de contrôle
        premier = self.passerelle.traiter_ordre(legitime)
        appliques_apres_origine = s.reseau.nb_ordres_appliques
        rejets = 0
        for _ in range(self.NB_REJEUX):
            s.horloge.avancer(rng.randint(50, 500))
            evt = self.passerelle.traiter_ordre(legitime)  # l'attaquant rejoue l'ordre capturé
            if evt.decision == Decision.REJETE and evt.raison == Raison.REJEU:
                rejets += 1
        res.mesures = {
            "rejeux_envoyes": self.NB_REJEUX,
            "rejeux_rejetes": rejets,
            "etat_reponse": s.automate.etat.etat.name,
        }
        res.verifications = {
            "ordre_d_origine_accepte": premier.decision == Decision.ACCEPTE,
            "tous_les_rejeux_rejetes": rejets == self.NB_REJEUX,
            "aucun_effet_supplementaire": s.reseau.nb_ordres_appliques == appliques_apres_origine,
        }
