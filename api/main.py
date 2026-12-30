"""API REST + WebSocket du démonstrateur Smart Meter Shield.

REST pour les commandes (lancer un scénario, approuver, réinitialiser), WebSocket pour le
flux d'événements en direct. Un seul processus, une seule boucle asyncio : pas de verrou.
Le front ne parle qu'à cette API ; l'API ne parle au réseau simulé que via la passerelle.
"""
from __future__ import annotations

import asyncio
import statistics
import struct
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from pydantic import BaseModel, Field

from api.contexte import Contexte, creer_contexte, etat_systeme, serialiser_evenement
from api.erreurs import ErreurApi, installer_gestionnaires
from attacks import SCENARIOS, lancer
from attacks.monde import construire_monde
from audit.rapport import generer_rapport_html, generer_rapport_markdown
from shield.config import Configuration
from api.laboratoire import installer_laboratoire
from api.demo import installer_demo, verifier_approbation, verifier_signature_plan
from shield.events import Ordre
from shield.terrain import LienTerrain


class CorpsScenario(BaseModel):
    seed: int = 0
    reinitialiser_avant: bool = True


class CorpsApprobation(BaseModel):
    approbateur: str = Field(min_length=1)
    signature: str = Field(min_length=64, max_length=64)


class CorpsPlan(BaseModel):
    compteurs: list[str] = Field(min_length=1, max_length=1000)
    duree_ms: int = Field(gt=0, le=86_400_000)
    operateur: str = Field("op-1", min_length=1, max_length=64)


class CorpsRecu(BaseModel):
    nb_lignes: int = Field(ge=0)
    hash: str = Field(pattern="^[0-9a-f]{64}$")
    sceau: str = Field(pattern="^[0-9a-f]{64}$")


class CorpsTemps(BaseModel):
    ms: int = Field(ge=0, le=86_400_000)


class CorpsMode(BaseModel):
    actif: bool


def _verdict(v) -> dict:
    return {"valide": v.valide, "nb_lignes": v.nb_lignes,
            "premiere_ligne_corrompue": v.premiere_ligne_corrompue, "message": v.message}


def create_app(
    cfg: Configuration | None = None,
    chemin_journal: str | None = None,
    cle_maitre: bytes | None = None,
    mode_demo: bool | None = None,
    prechauffer: bool = False,
    lien: LienTerrain | None = None,
) -> FastAPI:
    ctx = creer_contexte(cfg, chemin_journal, cle_maitre, mode_demo, lien)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        tache = None
        if prechauffer:  # prépare les données des scénarios S5/S6 sans bloquer le démarrage
            tache = asyncio.create_task(
                asyncio.to_thread(construire_monde, ctx.cfg.simulation, ctx.cfg.stat)
            )
        suivi = asyncio.create_task(surveillance.boucle()) if prechauffer else None
        yield
        if suivi:
            suivi.cancel()
        ctx.fermer()
        if tache:
            tache.cancel()

    app = FastAPI(title="Smart Meter Shield", version="0.1.0", lifespan=lifespan)
    app.state.ctx = ctx
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )
    installer_gestionnaires(app)

    def diffuser_etat() -> None:
        ctx.hub.publier({"type": "etat", "donnees": etat_systeme(ctx)})

    # --- lecture -----------------------------------------------------------------------
    @app.get("/api/sante")
    async def sante():
        return {"statut": "ok", "clients_ws": ctx.hub.nb_clients}

    @app.get("/api/etat")
    async def etat():
        return etat_systeme(ctx)

    @app.get("/api/topologie")
    async def topologie():
        topo = ctx.systeme.topologie
        return {
            "zones": list(topo.zones),
            "concentrateurs": list(topo.concentrateurs),
            "transformateurs": list(topo.transformateurs),
            "compteurs": [
                {"id": c.id, "zone": c.zone, "concentrateur": c.concentrateur,
                 "transformateur": c.transformateur, "critique": c.critique}
                for c in topo.compteurs
            ],
        }

    @app.get("/api/reseau")
    async def reseau():
        return {"compteurs_coupes": ctx.systeme.reseau.compteurs_coupes()}

    @app.get("/api/evenements")
    async def evenements(
        depuis: int = Query(0, ge=0, description="Numéro de séquence : renvoie les suivants"),
        limite: int = Query(200, ge=1, le=2000),
    ):
        evts = [e for e in ctx.systeme.passerelle.evenements if int(e.id[4:]) > depuis]
        return {"evenements": [serialiser_evenement(e) for e in evts[-limite:]],
                "total": len(evts)}

    @app.get("/api/scenarios")
    async def scenarios():
        return [{"id": k, "nom": c.nom, "attendu": c.attendu} for k, c in SCENARIOS.items()]

    @app.get("/api/approbations")
    async def approbations():
        return [d.resume() for d in ctx.systeme.passerelle.demandes_ouvertes()]

    @app.get("/api/metriques")
    async def metriques():
        lat = sorted(ctx.systeme.passerelle.latences_us)
        if not lat:
            return {"nb_ordres": 0, "latence_ms": None}
        p95 = lat[min(len(lat) - 1, int(0.95 * len(lat)))]
        return {
            "nb_ordres": len(lat),
            "latence_ms": {
                "mediane": round(statistics.median(lat) / 1000, 3),
                "p95": round(p95 / 1000, 3),
                "max": round(lat[-1] / 1000, 3),
            },
        }

    @app.get("/api/journal")
    async def journal(debut: int = Query(0, ge=0), limite: int = Query(100, ge=1, le=1000)):
        return {"total": len(ctx.journal), "entrees": ctx.journal.lire(debut, debut + limite)}

    @app.get("/api/journal/verifier")
    async def verifier_journal():
        return _verdict(ctx.journal.verifier())

    @app.get("/api/journal/recu")
    async def recu_journal():
        """Preuve signée à conserver ailleurs (par exemple auprès de l'ANCS)."""
        return JSONResponse(ctx.journal.recu(), headers={
            "Content-Disposition": 'attachment; filename="recu-journal.json"'})

    @app.post("/api/journal/verifier-recu")
    async def verifier_recu(corps: CorpsRecu):
        return _verdict(ctx.journal.verifier(corps.model_dump()))

    @app.get("/api/rapport")
    async def rapport(format: str = Query("md", pattern="^(md|html)$")):
        if format == "html":
            return HTMLResponse(generer_rapport_html(ctx.systeme))
        return PlainTextResponse(generer_rapport_markdown(ctx.systeme),
                                 media_type="text/markdown; charset=utf-8")

    # --- commandes ---------------------------------------------------------------------
    @app.post("/api/reinitialiser")
    async def reinitialiser():
        ctx.reconstruire()
        ctx.hub.publier({"type": "reinitialisation"})
        diffuser_etat()
        return etat_systeme(ctx)

    @app.post("/api/scenarios/{identifiant}/lancer")
    async def lancer_scenario(identifiant: str, corps: CorpsScenario | None = None):
        corps = corps or CorpsScenario()
        if identifiant not in SCENARIOS:
            raise ErreurApi(404, "scenario_inconnu", f"Scénario inconnu : {identifiant}")
        if corps.reinitialiser_avant:
            ctx.reconstruire()
            ctx.hub.publier({"type": "reinitialisation"})
        ctx.hub.publier({"type": "scenario_debut", "donnees": {
            "id": identifiant, "nom": SCENARIOS[identifiant].nom}})
        res = lancer(identifiant, ctx.systeme, corps.seed)
        ctx.hub.publier({"type": "scenario_fin", "donnees": res.resume()})
        diffuser_etat()
        return res.resume()

    @app.get("/api/heure")
    async def heure():
        """Heure de référence pour signer un ordre envoyé par le réseau."""
        ctx.synchroniser_temps()
        return {"horloge_ms": ctx.systeme.horloge.maintenant()}

    @app.post("/api/ordres")
    async def recevoir_ordre(ordre: Ordre):
        """Entrée réseau des ordres : c'est la signature de l'ordre qui authentifie l'émetteur."""
        ctx.synchroniser_temps()
        try:
            evt = ctx.systeme.passerelle.traiter_ordre(ordre)
        except (ValueError, struct.error) as exc:  # champ impossible à sérialiser
            raise ErreurApi(422, "ordre_invalide", "L'ordre est mal formé.") from exc
        diffuser_etat()
        return serialiser_evenement(evt)

    @app.post("/api/plans")
    async def proposer_plan(corps: CorpsPlan):
        plan = ctx.systeme.passerelle.proposer_plan(corps.operateur, corps.compteurs, corps.duree_ms)
        diffuser_etat()
        return plan.resume()

    @app.post("/api/plans/{plan_id}/approuver")
    async def approuver_plan(plan_id: str, corps: CorpsApprobation):
        verifier_signature_plan(ctx, plan_id, corps.approbateur, corps.signature)
        plan = ctx.systeme.passerelle.approuver_plan(plan_id, corps.approbateur)
        diffuser_etat()
        return plan.resume()

    @app.post("/api/approbations/{demande_id}/approuver")
    async def approuver(demande_id: str, corps: CorpsApprobation):
        verifier_approbation(ctx, demande_id, "approuver", corps.approbateur, corps.signature)
        evts = ctx.systeme.passerelle.approuver(demande_id, corps.approbateur)
        diffuser_etat()
        return {"evenements": [serialiser_evenement(e) for e in evts]}

    @app.post("/api/approbations/{demande_id}/refuser")
    async def refuser(demande_id: str, corps: CorpsApprobation):
        verifier_approbation(ctx, demande_id, "refuser", corps.approbateur, corps.signature)
        evts = ctx.systeme.passerelle.refuser(demande_id, corps.approbateur)
        diffuser_etat()
        return {"evenements": [serialiser_evenement(e) for e in evts]}

    @app.post("/api/temps/avancer")
    async def avancer_temps(corps: CorpsTemps):
        s = ctx.systeme
        s.horloge.avancer(corps.ms)
        evts = s.passerelle.avancer_temps()
        evt = s.automate.tick()
        if evt:
            evts.append(evt)
        diffuser_etat()
        return {"evenements": [serialiser_evenement(e) for e in evts]}

    @app.post("/api/mode-demo/sans-protection")
    async def sans_protection(corps: CorpsMode):
        """DÉMONSTRATION UNIQUEMENT : simule un réseau non protégé pour la comparaison."""
        if not ctx.mode_demo_autorise:
            raise ErreurApi(
                403, "mode_demo_desactive",
                "Le mode « sans protection » n'est pas autorisé (démonstration uniquement).",
            )
        ctx.systeme.passerelle.sans_protection = corps.actif
        diffuser_etat()
        return etat_systeme(ctx)

    surveillance = installer_demo(app, ctx, diffuser_etat)
    installer_laboratoire(app, ctx.cfg)

    # --- flux en direct ----------------------------------------------------------------
    @app.websocket("/ws/evenements")
    async def flux(ws: WebSocket):
        await ws.accept()
        file = ctx.hub.abonner()  # abonnement AVANT l'instantané : aucun événement perdu
        try:
            instantane = [serialiser_evenement(e) for e in ctx.systeme.passerelle.evenements[-100:]]
            await ws.send_json({"type": "reprise", "donnees": {
                "evenements": instantane, "etat": etat_systeme(ctx)}})
            while True:
                await ws.send_json(await file.get())
        except WebSocketDisconnect:
            pass
        finally:
            ctx.hub.desabonner(file)

    @app.get("/plateforme", include_in_schema=False)
    async def plateforme():
        return RedirectResponse("/")

    @app.get("/technique", include_in_schema=False)
    async def technique():
        return RedirectResponse("/technique.html")

    # Tableau de bord compilé (npm run build) : servi par la même application, un seul processus.
    dist = Path(__file__).resolve().parent.parent / "dashboard" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="tableau-de-bord")

    return app
