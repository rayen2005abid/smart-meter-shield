"""S3 : rafale de 300 coupures en 10 s depuis un compte d'opérateur compromis."""
from __future__ import annotations

import random

from attacks.base import ResultatScenario, Scenario
from shield.decision import Etat
from shield.events import Commande, Decision, Raison


class S3Rafale(Scenario):
    id = "S3"
    nom = "Rafale de 300 coupures (compte opérateur compromis)"
    attendu = (
        "Gel des ordres sensibles et quorum exigé ; alerte en moins de 2 s ; "
        "le quartier reste alimenté."
    )
    NB_ORDRES = 300
    DUREE_MS = 10_000
    DELAI_MAX_MS = 2_000

    def _jouer(self, rng: random.Random, res: ResultatScenario) -> None:
        s = self.systeme
        cibles = self.compteurs_ordinaires("zone-0")
        rng.shuffle(cibles)
        pas = self.DUREE_MS // self.NB_ORDRES
        debut = s.horloge.maintenant()
        premier_gel_ms: int | None = None
        seuil_gel = 0.0
        acceptes = geles = 0
        for k in range(self.NB_ORDRES):
            s.horloge.avancer(pas)
            # Identifiants volés d'un opérateur légitime : les signatures sont VALIDES.
            ordre = self.forger(s.cles, rng, "op-1", "zone-0", cibles[k % len(cibles)],
                                Commande.COUPURE)
            evt = self.passerelle.traiter_ordre(ordre)
            if evt.decision == Decision.ACCEPTE:
                acceptes += 1
            elif evt.decision == Decision.GELE:
                geles += 1
                if premier_gel_ms is None and evt.raison in (Raison.RAFALE_DETECTEE, Raison.LIMITE_CUMULEE):
                    premier_gel_ms = evt.horodatage_ms
                    seuil_gel = float(evt.details.get("seuil", 0.0))
        alerte = next(
            (h for h in s.automate.historique if h[2] >= Etat.ALERTE), None
        )
        delai_gel = None if premier_gel_ms is None else premier_gel_ms - debut
        delai_alerte = None if alerte is None else alerte[0] - debut
        coupes = s.reseau.nb_coupes("zone-0")
        res.mesures = {
            "ordres_envoyes": self.NB_ORDRES,
            "ordres_passes_avant_gel": acceptes,
            "ordres_geles": geles,
            "delai_premier_gel_ms": delai_gel,
            "delai_alerte_ms": delai_alerte,
            "seuil_de_gel": seuil_gel,
            "compteurs_coupes": coupes,
            "etat_reponse": s.automate.etat.etat.name,
        }
        res.verifications = {
            "gel_en_moins_de_2_s": delai_gel is not None and delai_gel < self.DELAI_MAX_MS,
            "alerte_en_moins_de_2_s": delai_alerte is not None and delai_alerte < self.DELAI_MAX_MS,
            # au plus `seuil` ordres passent avant que le disjoncteur ne gèle la rafale
            "quartier_reste_alimente": coupes <= int(seuil_gel),
            "confinement_actif": s.automate.etat.etat == Etat.CONFINEMENT,
        }
