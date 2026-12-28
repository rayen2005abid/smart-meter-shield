"""S5 : biais de ± 30 % injecté sur les mesures remontées d'un quartier."""
from __future__ import annotations

import random

from attacks.base import ResultatScenario, Scenario
from attacks.monde import JOUR_ATTAQUE, construire_monde, fenetre_jour
from shield import stat
from shield.events import Raison


class S5BiaisMesures(Scenario):
    id = "S5"
    nom = "Biais de ± 30 % sur les mesures d'un quartier"
    attendu = (
        "Détection par le bilan d'énergie au transformateur du quartier ; "
        "la réponse passe au moins en Alerte."
    )
    BIAIS = 0.30

    def _jouer(self, rng: random.Random, res: ResultatScenario) -> None:
        s = self.systeme
        monde = construire_monde(s.cfg.simulation, s.cfg.stat)
        topo = monde.topologie
        zone = rng.choice(topo.zones)
        signe = rng.choice([-1.0, 1.0])
        facteur = 1.0 + signe * self.BIAIS
        tr_vise = f"tr-{zone.split('-')[1]}"

        # Mesures remontées par les concentrateurs : falsifiées pour cette zone seulement.
        remontees = monde.charge.copy()
        for c in topo.compteurs_de_zone(zone):
            remontees[topo.indice(c.id)] *= facteur
        fen = fenetre_jour(monde, JOUR_ATTAQUE)
        resultat = stat.analyser(
            monde.reference, topo, remontees[:, fen],
            {k: v[fen] for k, v in monde.mesures_tr.items()},
            s.cfg.simulation, s.cfg.stat, JOUR_ATTAQUE * monde.intervalles_par_jour,
        )
        s.horloge.avancer(86_400_000)
        s.automate.appliquer_stat(resultat)

        detectes = [a.transformateur for a in resultat.transformateurs]
        res.mesures = {
            "zone_visee": zone,
            "biais_applique": round(signe * self.BIAIS, 2),
            "transformateurs_alertes": detectes,
            "ecart_moyen_rel": (
                round(resultat.transformateurs[0].ecart_moyen_rel, 3)
                if resultat.transformateurs else None
            ),
            "score_global": round(resultat.score_global, 3),
            "etat_reponse": s.automate.etat.etat.name,
        }
        res.verifications = {
            "bilan_energie_detecte_le_bon_quartier": detectes == [tr_vise],
            "raison_explicable": any(
                e.raison == Raison.BILAN_ENERGIE_ANORMAL for e in self.passerelle.evenements[-10:]
            ),
            "reponse_escaladee": s.automate.etat.etat.value >= 2,
        }
