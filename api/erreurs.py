"""Erreurs de l'API : format uniforme et messages en français."""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from shield.quorum import (
    ApprobateurInconnu,
    DemandeCloturee,
    DemandeInconnue,
    ErreurQuorum,
)


class ErreurApi(Exception):
    def __init__(self, statut: int, code: str, message: str) -> None:
        super().__init__(message)
        self.statut, self.code, self.message = statut, code, message


def _reponse(statut: int, code: str, message: str, details=None) -> JSONResponse:
    corps = {"erreur": {"code": code, "message": message}}
    if details:
        corps["erreur"]["details"] = details
    return JSONResponse(status_code=statut, content=corps)


def installer_gestionnaires(app: FastAPI) -> None:
    @app.exception_handler(ErreurApi)
    async def _api(_: Request, exc: ErreurApi):
        return _reponse(exc.statut, exc.code, exc.message)

    @app.exception_handler(DemandeInconnue)
    async def _demande_inconnue(_: Request, exc: DemandeInconnue):
        return _reponse(404, "demande_inconnue", str(exc))

    @app.exception_handler(ApprobateurInconnu)
    async def _approbateur(_: Request, exc: ApprobateurInconnu):
        return _reponse(403, "approbateur_inconnu", str(exc))

    @app.exception_handler(DemandeCloturee)
    async def _cloturee(_: Request, exc: DemandeCloturee):
        return _reponse(409, "demande_cloturee", str(exc))

    @app.exception_handler(ErreurQuorum)
    async def _quorum(_: Request, exc: ErreurQuorum):
        return _reponse(400, "quorum_invalide", str(exc))

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        champs = [
            {"champ": ".".join(str(p) for p in e["loc"] if p != "body"), "message": e["msg"]}
            for e in exc.errors()
        ]
        return _reponse(422, "requete_invalide", "La requête est invalide.", champs)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        messages = {404: "Ressource introuvable.", 405: "Méthode non autorisée."}
        return _reponse(exc.status_code, "http_" + str(exc.status_code),
                        messages.get(exc.status_code, "Erreur de requête."))

    @app.exception_handler(Exception)
    async def _interne(_: Request, exc: Exception):
        return _reponse(500, "erreur_interne", "Une erreur interne est survenue.")
