"""Horloge virtuelle : le temps simulé est séparé du temps réel.

Unité unique : millisecondes depuis l'origine simulée. Aucun appel à l'heure réelle ici.
"""
from __future__ import annotations

import heapq
import itertools
from typing import Any, Callable


class HorlogeVirtuelle:
    def __init__(self, debut_ms: int = 0) -> None:
        if debut_ms < 0:
            raise ValueError("l'origine du temps simulé ne peut pas être négative")
        self._maintenant = debut_ms

    def maintenant(self) -> int:
        return self._maintenant

    def avancer(self, delta_ms: int) -> int:
        if delta_ms < 0:
            raise ValueError("le temps simulé ne peut pas reculer")
        self._maintenant += delta_ms
        return self._maintenant

    def aller_a(self, instant_ms: int) -> int:
        if instant_ms < self._maintenant:
            raise ValueError("le temps simulé ne peut pas reculer")
        self._maintenant = instant_ms
        return self._maintenant


class Planificateur:
    """File d'événements ordonnée de façon déterministe.

    Les égalités d'instant sont départagées par un numéro de séquence (ordre d'insertion).
    """

    def __init__(self, horloge: HorlogeVirtuelle) -> None:
        self.horloge = horloge
        self._tas: list[tuple[int, int, Callable[[], Any]]] = []
        self._seq = itertools.count()

    def planifier(self, instant_ms: int, action: Callable[[], Any]) -> None:
        if instant_ms < self.horloge.maintenant():
            raise ValueError("impossible de planifier dans le passé simulé")
        heapq.heappush(self._tas, (instant_ms, next(self._seq), action))

    def vide(self) -> bool:
        return not self._tas

    def executer_jusqua(self, instant_ms: int) -> int:
        """Exécute toutes les actions dues jusqu'à `instant_ms` inclus. Renvoie leur nombre."""
        n = 0
        while self._tas and self._tas[0][0] <= instant_ms:
            instant, _, action = heapq.heappop(self._tas)
            self.horloge.aller_a(max(instant, self.horloge.maintenant()))
            action()
            n += 1
        self.horloge.aller_a(max(instant_ms, self.horloge.maintenant()))
        return n
