"""Topologie simulée : compteurs, concentrateurs, transformateurs, sites critiques."""
from __future__ import annotations

import random
from dataclasses import dataclass

from shield.config import ConfigSimulation


@dataclass(frozen=True)
class Compteur:
    id: str
    zone: str
    concentrateur: str
    transformateur: str
    critique: str | None = None  # "hopital", "pompage" ou None


class Topologie:
    def __init__(self, compteurs: list[Compteur]) -> None:
        self.compteurs: tuple[Compteur, ...] = tuple(compteurs)
        self._par_id = {c.id: c for c in self.compteurs}
        self._index = {c.id: i for i, c in enumerate(self.compteurs)}
        self.zones = tuple(sorted({c.zone for c in self.compteurs}))
        self.concentrateurs = tuple(sorted({c.concentrateur for c in self.compteurs}))
        self.transformateurs = tuple(sorted({c.transformateur for c in self.compteurs}))

    def compteur(self, compteur_id: str) -> Compteur | None:
        return self._par_id.get(compteur_id)

    def indice(self, compteur_id: str) -> int:
        return self._index[compteur_id]

    def compteurs_de_transformateur(self, transformateur: str) -> list[Compteur]:
        return [c for c in self.compteurs if c.transformateur == transformateur]

    def compteurs_de_concentrateur(self, concentrateur: str) -> list[Compteur]:
        return [c for c in self.compteurs if c.concentrateur == concentrateur]

    def compteurs_de_zone(self, zone: str) -> list[Compteur]:
        return [c for c in self.compteurs if c.zone == zone]

    def sites_critiques(self) -> list[Compteur]:
        return [c for c in self.compteurs if c.critique]

    def __len__(self) -> int:
        return len(self.compteurs)


def generer_topologie(cfg: ConfigSimulation) -> Topologie:
    """Génère une topologie cohérente et déterministe (même graine, même résultat)."""
    rng = random.Random(f"topologie-{cfg.graine}")
    n, z = cfg.nb_compteurs, cfg.nb_zones
    if cfg.nb_hopitaux + cfg.nb_stations_pompage > n:
        raise ValueError("trop de sites critiques par rapport au nombre de compteurs")

    # Répartition en blocs contigus par zone (quartiers).
    taille, reste = divmod(n, z)
    compteurs: list[Compteur] = []
    indice_global = 0
    for k in range(z):
        nb_zone = taille + (1 if k < reste else 0)
        zone = f"zone-{k}"
        for j in range(nb_zone):
            conc = f"dcu-{k}-{j % cfg.concentrateurs_par_zone}"
            compteurs.append(
                Compteur(
                    id=f"cpt-{indice_global:04d}",
                    zone=zone,
                    concentrateur=conc,
                    transformateur=f"tr-{k}",
                )
            )
            indice_global += 1

    # Sites critiques : choisis de façon déterministe, dans des zones différentes si possible.
    sites = ["hopital"] * cfg.nb_hopitaux + ["pompage"] * cfg.nb_stations_pompage
    deja: set[int] = set()
    for rang, nature in enumerate(sites):
        zone_cible = f"zone-{rang % z}"
        candidats = [
            i for i, c in enumerate(compteurs) if c.zone == zone_cible and i not in deja
        ]
        i = rng.choice(candidats)
        deja.add(i)
        c = compteurs[i]
        compteurs[i] = Compteur(c.id, c.zone, c.concentrateur, c.transformateur, nature)
    return Topologie(compteurs)
