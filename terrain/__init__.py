"""Programme « terrain » : les 12 concentrateurs et leurs 1 000 compteurs simulés.

Il tourne à part, ne connaît que la clé du lien avec la passerelle et n'obéit qu'à elle.
"""
from __future__ import annotations

import hmac
import secrets

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from shield.config import ConfigSimulation
from shield.terrain import signer_message
from sim.topology import generer_topologie


class Message(BaseModel):
    session: str = Field(max_length=64)
    numero: int = Field(ge=1)
    action: str = Field(max_length=32)
    charge: dict
    etiquette: str = Field(max_length=64)


def creer_terrain(cle: bytes, cfg: ConfigSimulation | None = None, afficher=lambda _: None) -> FastAPI:
    topo = generer_topologie(cfg or ConfigSimulation())
    alimente = {c.id: True for c in topo.compteurs}
    session = secrets.token_hex(16)
    dernier: dict = {"numero": 0, "etiquette": "", "reponse": {}}
    app = FastAPI(title="Terrain simulé", docs_url=None, redoc_url=None, openapi_url=None)

    def refus(statut: int, code: str, message: str) -> JSONResponse:
        afficher(f"REFUSÉ : {message}")
        return JSONResponse({"erreur": {"code": code, "message": message}}, statut)

    @app.get("/session")
    async def lire_session():
        return {"session": session}

    @app.get("/etat")
    async def etat():
        coupes = [c for c, ok in alimente.items() if not ok]
        return {"compteurs": len(alimente), "coupes": coupes, "nb_coupes": len(coupes)}

    @app.post("/messages")
    async def recevoir(m: Message):
        attendue = signer_message(cle, m.session, m.numero, m.action, m.charge)
        if not hmac.compare_digest(attendue.encode(), m.etiquette.encode()):
            return refus(403, "signature_invalide", "message non signé par la passerelle")
        if m.session != session:
            return refus(409, "session_inconnue", "message d'une ancienne session")
        if m.numero == dernier["numero"] and m.etiquette == dernier["etiquette"]:
            return dernier["reponse"]  # réponse perdue : renvoyée sans réexécuter
        if m.numero <= dernier["numero"]:
            return refus(409, "message_deja_vu", "message déjà reçu")
        if m.action == "synchroniser":
            coupes = set(m.charge.get("coupes", []))
            for cid in alimente:
                alimente[cid] = cid not in coupes
            afficher(f"Relié à la passerelle : {len(alimente) - len(coupes)} compteurs alimentés")
        elif m.action == "commande":
            compteur, commande = topo.compteur(m.charge.get("compteur", "")), m.charge.get("commande")
            if compteur is None:
                return refus(404, "compteur_inconnu", "compteur inconnu")
            if commande in ("coupure", "retablissement"):
                alimente[compteur.id] = commande == "retablissement"
            afficher(f"{compteur.concentrateur} -> {compteur.id} : {commande}")
        else:
            return refus(400, "action_inconnue", "action inconnue")
        dernier.update(numero=m.numero, etiquette=m.etiquette, reponse={"ok": True})
        return dernier["reponse"]

    return app
