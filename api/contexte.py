"""Contexte de l'API : système simulé, diffusion des événements, sérialisation."""
from __future__ import annotations

import asyncio
import os
import secrets
import time
from dataclasses import dataclass, field

from audit.journal import Journal
from shield.auth import EtatAuth
from shield.config import Configuration
from shield.decision import LIBELLES_ETAT
from shield.events import Evenement
from shield.terrain import LienTerrain
from shield.systeme import Systeme, construire_systeme, preparer_systeme


def serialiser_evenement(evt: Evenement) -> dict:
    return {**evt.model_dump(mode="json"), "libelle": evt.libelle}


class Hub:
    """Diffuse les messages à tous les clients WebSocket (même boucle asyncio, sans verrou)."""

    def __init__(self, taille_file: int = 20_000) -> None:
        self._files: set[asyncio.Queue] = set()
        self._taille = taille_file

    def abonner(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=self._taille)
        self._files.add(q)
        return q

    def desabonner(self, q: asyncio.Queue) -> None:
        self._files.discard(q)

    def publier(self, message: dict) -> None:
        for q in list(self._files):
            try:
                q.put_nowait(message)
            except asyncio.QueueFull:
                self._files.discard(q)  # client trop lent : on le déconnecte

    @property
    def nb_clients(self) -> int:
        return len(self._files)


@dataclass
class Contexte:
    cfg: Configuration
    cle_maitre: bytes
    journal: Journal
    mode_demo_autorise: bool
    hub: Hub = field(default_factory=Hub)
    systeme: Systeme | None = None
    etat_auth: EtatAuth = field(default_factory=EtatAuth)  # conservé d'une réinitialisation à l'autre
    lien: LienTerrain | None = None  # programme « terrain » relié par le réseau, facultatif
    _reel: float = 0.0

    def synchroniser_temps(self) -> None:
        """Mode réseau : le temps simulé avance du temps réel écoulé depuis le dernier appel."""
        maintenant = time.monotonic()
        ecoule, self._reel = int((maintenant - self._reel) * 1000), maintenant
        self.systeme.horloge.avancer(max(0, ecoule))
        self.systeme.passerelle.avancer_temps()
        self.systeme.automate.tick()

    def fermer(self) -> None:
        self.journal.fermer()
        self.etat_auth.fermer()

    def reconstruire(self) -> Systeme:
        """(Re)crée un système propre. Le journal d'audit, lui, est conservé et continue."""
        ancien = self.systeme
        s = construire_systeme(
            self.cfg,
            cle_maitre=self.cle_maitre,
            journal=self.journal,
            # Le temps ne recule jamais, même après un redémarrage : sinon un vieil ordre
            # retrouverait un horodatage valable.
            debut_ms=ancien.horloge.maintenant() if ancien else max(
                (e.horodatage_ms for e in self.journal.evenements()), default=1_000_000),
            seq_initiale=ancien.passerelle.sequence if ancien else len(self.journal),
            etat_auth=self.etat_auth,
        )
        preparer_systeme(s)
        s.passerelle.evenements.clear()  # la liste affichée ne montre pas le calibrage
        s.passerelle.latences_us.clear()
        s.passerelle.ecouter(
            lambda evt: self.hub.publier(
                {"type": "evenement", "donnees": serialiser_evenement(evt)}
            )
        )
        self.systeme = s
        self._reel = time.monotonic()
        if self.lien is not None:
            self.lien.coupes = s.reseau.compteurs_coupes
            s.reseau.brancher_terrain(self.lien)
            self.lien.synchroniser()
        return s


def creer_contexte(
    cfg: Configuration | None = None,
    chemin_journal: str | None = None,
    cle_maitre: bytes | None = None,
    mode_demo: bool | None = None,
    lien: LienTerrain | None = None,
) -> Contexte:
    cfg = cfg or Configuration()
    if cle_maitre is None:
        hexa = os.environ.get("SMS_CLE_MAITRE", "").strip()
        cle_maitre = bytes.fromhex(hexa) if hexa else secrets.token_bytes(32)
    if mode_demo is None:
        mode_demo = os.environ.get("SMS_MODE_DEMO", "") == "1"
    ctx = Contexte(cfg, cle_maitre, Journal(chemin_journal), mode_demo, lien=lien,
                   etat_auth=EtatAuth(f"{chemin_journal}.nonces" if chemin_journal else None))
    ctx.reconstruire()
    return ctx


def etat_systeme(ctx: Contexte) -> dict:
    s = ctx.systeme
    assert s is not None
    topo = s.topologie
    auto = s.automate.etat
    return {
        "horloge_ms": s.horloge.maintenant(),
        "reponse": {
            "etat": auto.etat.name,
            "libelle": LIBELLES_ETAT[auto.etat],
            "niveau": int(auto.etat),
            "depuis_ms": auto.depuis_ms,
        },
        "confinement": s.passerelle.confinement,
        "mode_degrade": s.passerelle.indisponible,
        "sans_protection": s.passerelle.sans_protection,
        "mode_demo_autorise": ctx.mode_demo_autorise,
        "concentrateurs_isoles": sorted(s.passerelle.concentrateurs_isoles),
        "compteurs_total": len(topo),
        "compteurs_coupes": s.reseau.nb_coupes(),
        "coupes_par_zone": {z: s.reseau.nb_coupes(z) for z in topo.zones},
        "sites_critiques": [
            {"id": c.id, "nature": c.critique, "zone": c.zone,
             "alimente": s.reseau.est_alimente(c.id)}
            for c in topo.sites_critiques()
        ],
        "approbations_ouvertes": [d.resume() for d in s.passerelle.demandes_ouvertes()],
        "plans": [p.resume() for p in s.passerelle.etat_plans.plans.values()
                  if p.expire_ms > s.horloge.maintenant()],
        "terrain": None if ctx.lien is None else {"relie": ctx.lien.relie, "url": ctx.lien.url},
        "approbateurs": [f"approbateur-{i + 1}" for i in range(ctx.cfg.masse.nb_approbateurs)],
        "quorum_requis": ctx.cfg.masse.quorum_requis,
        "nb_evenements": len(s.passerelle.evenements),
        "journal": {"nb_lignes": len(ctx.journal), "dernier_hash": ctx.journal.dernier_hash},
    }
