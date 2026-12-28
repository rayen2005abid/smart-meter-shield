"""S6 : concentrateur aux mesures figées et horodatages incohérents."""
from __future__ import annotations

import random

import numpy as np

from attacks.base import ResultatScenario, Scenario
from attacks.monde import JOUR_ATTAQUE, construire_monde, fenetre_jour
from shield import stat
from shield.events import Commande, Decision, Raison


class S6ConcentrateurFige(Scenario):
    id = "S6"
    nom = "Concentrateur aux mesures figées et horodatages incohérents"
    attendu = "Le concentrateur est détecté, mis en quarantaine et n'est plus atteint par les ordres."

    def _jouer(self, rng: random.Random, res: ResultatScenario) -> None:
        s = self.systeme
        monde = construire_monde(s.cfg.simulation, s.cfg.stat)
        topo = monde.topologie
        conc = rng.choice(list(topo.concentrateurs))
        ipj = monde.intervalles_par_jour
        debut_jour = JOUR_ATTAQUE * ipj
        gel_a = debut_jour + 40  # le concentrateur se fige à l'intervalle 40 de la journée

        remontees = monde.charge.copy()
        idx = [topo.indice(c.id) for c in topo.compteurs_de_concentrateur(conc)]
        remontees[np.ix_(idx, range(gel_a, debut_jour + ipj))] = remontees[
            np.ix_(idx, [gel_a - 1])
        ]
        pas = s.cfg.simulation.pas_ms
        horodatages = {c: np.arange(ipj) * pas for c in topo.concentrateurs}
        horodatages[conc] = horodatages[conc].copy()
        horodatages[conc][40:] = horodatages[conc][39]  # l'horloge du concentrateur s'arrête

        fen = fenetre_jour(monde, JOUR_ATTAQUE)
        resultat = stat.analyser(
            monde.reference, topo, remontees[:, fen],
            {k: v[fen] for k, v in monde.mesures_tr.items()},
            s.cfg.simulation, s.cfg.stat, debut_jour, horodatages,
        )
        s.horloge.avancer(86_400_000)
        evts = s.automate.appliquer_stat(resultat)

        # Un ordre non sensible vers un compteur de ce concentrateur n'est pas livré.
        victime = next(c for c in topo.compteurs_de_concentrateur(conc) if not c.critique)
        evt = self.passerelle.traiter_ordre(s.centre.emettre(victime.id, Commande.LECTURE))

        detectes = [a.concentrateur for a in resultat.concentrateurs]
        res.mesures = {
            "concentrateur_fige": conc,
            "concentrateurs_detectes": detectes,
            "isoles": sorted(self.passerelle.concentrateurs_isoles),
            "etat_reponse": s.automate.etat.etat.name,
        }
        res.verifications = {
            "concentrateur_detecte": detectes == [conc],
            "mis_en_quarantaine": any(
                e.decision == Decision.QUARANTAINE and e.cible == conc for e in evts
            ),
            "ordres_non_livres": evt.decision == Decision.REJETE
            and evt.raison == Raison.CONCENTRATEUR_ISOLE,
        }
