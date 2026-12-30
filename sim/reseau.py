"""Réseau simulé : état des compteurs et concentrateurs.

Le réseau n'accepte d'ordres que par la `LiaisonPasserelle`, qui ne peut être récupérée
qu'UNE seule fois (par la passerelle). Aucune autre méthode publique ne modifie l'état.
"""
from __future__ import annotations

from shield.events import Commande
from sim.topology import Topologie


class LiaisonDejaPrise(RuntimeError):
    """La liaison réservée à la passerelle a déjà été remise."""


class TerrainInjoignable(RuntimeError):
    """Le programme « terrain » n'a pas confirmé l'exécution."""


class LiaisonPasserelle:
    """Capacité d'écriture sur le réseau, remise une seule fois à la passerelle."""

    def __init__(self, reseau: "ReseauSimule") -> None:
        self.__reseau = reseau

    def appliquer(self, compteur_id: str, commande: Commande) -> bool:
        """Applique l'ordre. Renvoie False si le concentrateur est isolé."""
        return self.__reseau._appliquer(compteur_id, commande)

    def isoler_concentrateur(self, concentrateur_id: str) -> None:
        self.__reseau._isoler(concentrateur_id)

    def liberer_concentrateur(self, concentrateur_id: str) -> None:
        self.__reseau._liberer(concentrateur_id)


class ReseauSimule:
    def __init__(self, topo: Topologie) -> None:
        self.topologie = topo
        self._alimente: dict[str, bool] = {c.id: True for c in topo.compteurs}
        self._isoles: set[str] = set()
        self._liaison_remise = False
        self.nb_ordres_appliques = 0
        self._terrain = None  # lien réseau facultatif vers le programme « terrain »

    def brancher_terrain(self, lien) -> None:
        self._terrain = lien

    # --- accès réservé à la passerelle -------------------------------------------------
    def recuperer_liaison(self) -> LiaisonPasserelle:
        if self._liaison_remise:
            raise LiaisonDejaPrise(
                "La liaison vers le réseau a déjà été remise à la passerelle"
            )
        self._liaison_remise = True
        return LiaisonPasserelle(self)

    def _appliquer(self, compteur_id: str, commande: Commande) -> bool:
        compteur = self.topologie.compteur(compteur_id)
        if compteur is None:
            raise KeyError(f"compteur inconnu : {compteur_id}")
        if compteur.concentrateur in self._isoles:
            return False
        if self._terrain is not None:
            self._terrain.envoyer(compteur_id, commande)  # lève TerrainInjoignable si non confirmé
        if commande == Commande.COUPURE:
            self._alimente[compteur_id] = False
        elif commande == Commande.RETABLISSEMENT:
            self._alimente[compteur_id] = True
        self.nb_ordres_appliques += 1
        return True

    def _isoler(self, concentrateur_id: str) -> None:
        self._isoles.add(concentrateur_id)

    def _liberer(self, concentrateur_id: str) -> None:
        self._isoles.discard(concentrateur_id)

    # --- lecture seule -----------------------------------------------------------------
    def est_alimente(self, compteur_id: str) -> bool:
        return self._alimente[compteur_id]

    def concentrateurs_isoles(self) -> frozenset[str]:
        return frozenset(self._isoles)

    def nb_coupes(self, zone: str | None = None) -> int:
        return sum(
            1
            for c in self.topologie.compteurs
            if not self._alimente[c.id] and (zone is None or c.zone == zone)
        )

    def compteurs_coupes(self) -> list[str]:
        return [c.id for c in self.topologie.compteurs if not self._alimente[c.id]]

    def sites_critiques_coupes(self) -> list[str]:
        return [
            c.id
            for c in self.topologie.compteurs
            if c.critique and not self._alimente[c.id]
        ]

    def reinitialiser(self) -> None:
        for k in self._alimente:
            self._alimente[k] = True
        self._isoles.clear()
        self.nb_ordres_appliques = 0
