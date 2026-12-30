"""Lien réseau entre la passerelle et le programme « terrain » (concentrateurs simulés).

Chaque message est signé (HMAC-SHA256) et porte la session du terrain et un numéro croissant :
un message copié est donc inutile, même après un redémarrage d'un des deux programmes.
"""
from __future__ import annotations

import hashlib
import hmac
import http.client
import json
import os
import secrets
import time
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

from shield.events import Commande
from sim.reseau import TerrainInjoignable


def cle_du_lien(dossier: str | Path) -> bytes:
    """Clé partagée passerelle/terrain : SMS_CLE_TERRAIN, sinon un fichier local (démonstration)."""
    hexa = os.environ.get("SMS_CLE_TERRAIN", "").strip()
    if not hexa:
        fichier = Path(dossier) / "terrain.cle"
        fichier.parent.mkdir(parents=True, exist_ok=True)
        try:
            with fichier.open("x", encoding="ascii") as f:  # le premier programme lancé la crée
                f.write(secrets.token_hex(32))
        except FileExistsError:
            pass
        hexa = fichier.read_text(encoding="ascii").strip()
    cle = bytes.fromhex(hexa)
    if len(cle) < 16:
        raise ValueError("la clé du terrain doit faire au moins 16 octets")
    return cle


def signer_message(cle: bytes, session: str, numero: int, action: str, charge: dict) -> str:
    texte = json.dumps(["sms-terrain-v1", session, numero, action, charge], sort_keys=True,
                       separators=(",", ":"), ensure_ascii=True)
    return hmac.new(cle, texte.encode("ascii"), hashlib.sha256).hexdigest()


class LienTerrain:
    DELAI_S = 1.0
    PAUSE_S = 3.0  # après un échec, on refuse tout de suite au lieu de bloquer chaque ordre

    def __init__(self, url: str, cle: bytes) -> None:
        self.url, self._cle = url, cle
        u = urlsplit(url)
        if u.scheme != "http" or not u.hostname:
            raise ValueError("SMS_TERRAIN_URL doit être de la forme http://hôte:port")
        self._cnx = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=self.DELAI_S)
        self._session: str | None = None
        self._numero = 0
        self._pause_jusqua = 0.0
        self.coupes: Callable[[], list[str]] = list  # état à rétablir si le terrain redémarre

    @property
    def relie(self) -> bool:
        return self._session is not None

    def _requete(self, methode: str, chemin: str, corps: dict | None = None) -> tuple[int, dict]:
        try:
            self._cnx.request(methode, chemin, json.dumps(corps) if corps is not None else None,
                              {"Content-Type": "application/json"})
            r = self._cnx.getresponse()
            return r.status, json.loads(r.read())
        except (OSError, http.client.HTTPException, ValueError):
            self._cnx.close()
            raise

    def _message(self, action: str, charge: dict) -> dict:
        self._numero += 1
        corps = {"session": self._session, "numero": self._numero, "action": action, "charge": charge}
        corps["etiquette"] = signer_message(self._cle, self._session, self._numero, action, charge)
        for essai in (1, 2):  # même numéro : le terrain n'exécute jamais deux fois
            try:
                statut, reponse = self._requete("POST", "/messages", corps)
                break
            except (OSError, http.client.HTTPException, ValueError):
                if essai == 2:
                    raise
        if statut != 200:
            raise ConnectionError(f"terrain : réponse {statut}")
        return reponse

    def _ouvrir(self) -> None:
        _, r = self._requete("GET", "/session")
        self._session, self._numero = str(r["session"]), 0
        self._message("synchroniser", {"coupes": self.coupes()})

    def _tenter(self, action: str, charge: dict) -> dict:
        if time.monotonic() < self._pause_jusqua:
            raise TerrainInjoignable("terrain injoignable")
        for essai in (1, 2):
            try:
                if self._session is None:
                    self._ouvrir()
                return self._message(action, charge)
            except (OSError, http.client.HTTPException, ValueError, KeyError) as exc:
                self._session = None  # terrain redémarré : on rouvre une session une fois
                if essai == 2 or isinstance(exc, (TimeoutError, ConnectionRefusedError)):
                    self._pause_jusqua = time.monotonic() + self.PAUSE_S
                    raise TerrainInjoignable("terrain injoignable") from exc
        raise TerrainInjoignable("terrain injoignable")

    def envoyer(self, compteur_id: str, commande: Commande) -> None:
        self._tenter("commande", {"compteur": compteur_id, "commande": commande.value})

    def synchroniser(self) -> bool:
        """Aligne le terrain sur l'état connu de la passerelle. Faux s'il est injoignable."""
        try:
            self._tenter("synchroniser", {"coupes": self.coupes()})
            return True
        except TerrainInjoignable:
            return False
