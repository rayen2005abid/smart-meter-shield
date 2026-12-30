"""Poste de l'opérateur : signe des ordres et les envoie à la passerelle par le réseau.

    python -m control coupure cpt-0012
    python -m control            (mode interactif)

Il ne possède que les clés de son opérateur (data/cles/op-1.json), jamais la clé maître.
"""
from __future__ import annotations

import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

from shield.auth import signer
from shield.events import Commande
from shield.keys import ClesOperateur

URL = os.environ.get("SMS_PASSERELLE_URL", "http://127.0.0.1:8000")
AIDE = """Commandes :
  lecture | coupure | retablissement <compteur>   ordre légitime signé
  rafale [nombre]                                 compte volé : coupures en masse, bien signées
  travaux [nombre]                                coupures légitimes espacées (3 s), pour un plan approuvé
  rejeu <compteur>                                le même ordre envoyé deux fois
  faux <compteur>                                 ordre signé avec une mauvaise clé
  aide, quitter"""


def appel(chemin: str, corps: dict | None = None) -> dict:
    r = urllib.request.Request(URL + chemin, json.dumps(corps).encode() if corps is not None else None,
                               {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=30) as rep:
            return json.load(rep)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(json.load(exc)["erreur"]["message"]) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"passerelle injoignable ({URL})") from exc


class Poste:
    def __init__(self) -> None:
        dossier = Path(os.environ.get("SMS_DOSSIER_CLES", "data/cles"))
        fichier = dossier / f"{os.environ.get('SMS_OPERATEUR', 'op-1')}.json"
        if not fichier.exists():
            raise RuntimeError(f"clés absentes ({fichier}) : lancer d'abord la passerelle")
        d = json.loads(fichier.read_text(encoding="utf-8"))
        self.operateur = d["operateur"]
        self.cles = ClesOperateur(self.operateur, {z: bytes.fromhex(c) for z, c in d["cles"].items()})
        self.fausses = ClesOperateur(self.operateur, {z: secrets.token_bytes(32) for z in d["cles"]})
        self.compteurs = {c["id"]: c for c in appel("/api/topologie")["compteurs"]}

    def ordre(self, compteur: str, commande: Commande, cles=None) -> dict:
        if compteur not in self.compteurs:
            raise RuntimeError(f"compteur inconnu : {compteur}")
        heure = appel("/api/heure")["horloge_ms"]
        return signer(cles or self.cles, self.operateur, self.compteurs[compteur]["zone"], compteur,
                      commande, secrets.token_hex(16), heure).model_dump(mode="json")

    def envoyer(self, ordre: dict) -> dict:
        e = appel("/api/ordres", ordre)
        print(f"  {ordre['compteur_id']} {ordre['commande']} -> {e['decision'].upper()} : {e['libelle']}")
        return e

    def executer(self, mots: list[str]) -> None:
        action, args = mots[0], mots[1:]
        if action in ("lecture", "coupure", "retablissement") and args:
            self.envoyer(self.ordre(args[0], Commande(action)))
        elif action == "rejeu" and args:
            o = self.ordre(args[0], Commande.COUPURE)
            self.envoyer(o)
            self.envoyer(o)
        elif action == "faux" and args:
            self.envoyer(self.ordre(args[0], Commande.COUPURE, self.fausses))
        elif action in ("rafale", "travaux"):
            cibles = [c["id"] for c in self.compteurs.values() if c["zone"] == "zone-0" and not c["critique"]]
            n = min(int(args[0]) if args else 100, len(cibles))
            bilan: Counter = Counter()
            for c in cibles[:n]:
                bilan[self.envoyer(self.ordre(c, Commande.COUPURE))["decision"]] += 1
                if action == "travaux":
                    time.sleep(3)
            print("  Bilan :", ", ".join(f"{v} {k}" for k, v in bilan.items()))
        else:
            print(AIDE)


def main() -> int:
    try:
        poste = Poste()
        if len(sys.argv) > 1:
            poste.executer(sys.argv[1:])
            return 0
    except (RuntimeError, ValueError) as exc:
        print("Erreur :", exc)
        return 1
    print(f"Poste de {poste.operateur}, relié à {URL}\n{AIDE}")
    while True:
        try:
            mots = input("> ").split()
        except (EOFError, KeyboardInterrupt):
            return 0
        if mots and mots[0] == "quitter":
            return 0
        if mots:
            try:
                poste.executer(mots)
            except (RuntimeError, ValueError) as exc:
                print("Erreur :", exc)


if __name__ == "__main__":
    sys.exit(main())
