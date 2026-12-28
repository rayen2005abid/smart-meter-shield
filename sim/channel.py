"""Canal de commande simulé : file asynchrone entre le centre de contrôle et la passerelle."""
from __future__ import annotations

import asyncio
from typing import Awaitable, Callable

from shield.events import Ordre


class CanalCommande:
    def __init__(self, taille_max: int = 0) -> None:
        self._file: asyncio.Queue[Ordre | None] = asyncio.Queue(maxsize=taille_max)

    async def envoyer(self, ordre: Ordre) -> None:
        await self._file.put(ordre)

    def envoyer_sans_attendre(self, ordre: Ordre) -> None:
        self._file.put_nowait(ordre)

    async def fermer(self) -> None:
        await self._file.put(None)

    async def pomper(self, traitement: Callable[[Ordre], Awaitable[None] | None]) -> int:
        """Traite les ordres dans l'ordre d'arrivée jusqu'à la fermeture. Renvoie leur nombre."""
        n = 0
        while True:
            ordre = await self._file.get()
            if ordre is None:
                return n
            resultat = traitement(ordre)
            if asyncio.iscoroutine(resultat):
                await resultat
            n += 1
