"""Centre de contrôle simulé : émet des ordres légitimes signés.

Le centre ne reçoit PAS le réseau : il ne peut parler qu'à la passerelle.
"""
from __future__ import annotations

import random
from typing import Iterator

from shield.auth import signer
from shield.events import Commande, Ordre
from shield.keys import GestionnaireCles
from sim.clock import HorlogeVirtuelle
from sim.topology import Topologie


class CentreControle:
    def __init__(
        self,
        cles: GestionnaireCles,
        horloge: HorlogeVirtuelle,
        topo: Topologie,
        graine: int,
        operateur: str = "op-1",
    ) -> None:
        self._cles = cles
        self._horloge = horloge
        self._topo = topo
        self._rng = random.Random(f"centre-{graine}")
        self.operateur = operateur

    def nonce(self) -> str:
        return f"{self._rng.getrandbits(128):032x}"

    def emettre(
        self,
        compteur_id: str,
        commande: Commande,
        operateur: str | None = None,
        horodatage_ms: int | None = None,
    ) -> Ordre:
        compteur = self._topo.compteur(compteur_id)
        if compteur is None:
            raise KeyError(f"compteur inconnu : {compteur_id}")
        return signer(
            self._cles,
            operateur or self.operateur,
            compteur.zone,
            compteur_id,
            commande,
            self.nonce(),
            self._horloge.maintenant() if horodatage_ms is None else horodatage_ms,
        )

    def trafic_legitime(
        self,
        nb_ordres: int,
        cadence_ms: int,
        part_sensible: float = 0.2,
    ) -> Iterator[Ordre]:
        """Génère un trafic normal : des lectures, quelques coupures/rétablissements isolés.

        Fait avancer l'horloge virtuelle de `cadence_ms` entre deux ordres.
        Évite les sites critiques pour les ordres sensibles (ils exigent le quorum).
        """
        ordinaires = [c for c in self._topo.compteurs if not c.critique]
        for _ in range(nb_ordres):
            self._horloge.avancer(cadence_ms)
            c = self._rng.choice(ordinaires)
            if self._rng.random() < part_sensible:
                cmd = self._rng.choice([Commande.COUPURE, Commande.RETABLISSEMENT])
            else:
                cmd = Commande.LECTURE
            yield self.emettre(c.id, cmd)
