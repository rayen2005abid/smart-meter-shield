"""Approbations signées, inspecteur d'ordres, surveillance continue et résultats mesurés."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import random
from pathlib import Path

import numpy as np
from fastapi import FastAPI

from api.erreurs import ErreurApi
from attacks.monde import construire_monde
from shield import auth, stat
from shield.events import Commande
from shield.systeme import construire_systeme, preparer_systeme

RESULTATS = Path(__file__).resolve().parent.parent / "bench" / "resultats.json"


# --- approbations signées ---------------------------------------------------------------
def code_approbateur(cle_maitre: bytes, approbateur: str) -> str:
    """Code personnel d'un approbateur (démonstration : affiché au démarrage)."""
    return hmac.new(cle_maitre, f"sms-code|{approbateur}".encode(), hashlib.sha256).hexdigest()[:12]


def signer_approbation(code: str, demande_id: str, action: str, compteur: str, commande: str) -> str:
    message = f"{demande_id}|{action}|{compteur}|{commande}".encode()
    return hmac.new(code.encode(), message, hashlib.sha256).hexdigest()


def signer_plan(code: str, plan_id: str, empreinte: str) -> str:
    return hmac.new(code.encode(), f"{plan_id}|plan|{empreinte}".encode(), hashlib.sha256).hexdigest()


def _refuser_si_differente(attendue: str, signature: str) -> None:
    if not hmac.compare_digest(attendue.encode(), signature.encode()):
        raise ErreurApi(403, "signature_approbation_invalide",
                        "Signature d'approbation invalide : code de l'approbateur incorrect.")


def verifier_signature_plan(ctx, plan_id: str, approbateur: str, signature: str) -> None:
    plan = ctx.systeme.passerelle.etat_plans.plans.get(plan_id)
    if plan is not None:  # sinon la passerelle renvoie l'erreur adaptée
        code = code_approbateur(ctx.cle_maitre, approbateur)
        _refuser_si_differente(signer_plan(code, plan_id, plan.empreinte), signature)


def verifier_approbation(ctx, demande_id: str, action: str, approbateur: str, signature: str) -> None:
    demandes = {d.id: d for d in ctx.systeme.passerelle.demandes_ouvertes()}
    d = demandes.get(demande_id)
    identites = [f"approbateur-{i + 1}" for i in range(ctx.cfg.masse.nb_approbateurs)]
    if d is None or approbateur not in identites:
        return  # la passerelle renvoie l'erreur adaptée
    attendue = signer_approbation(code_approbateur(ctx.cle_maitre, approbateur), demande_id, action,
                                  d.ordre.compteur_id, d.ordre.commande.value)
    _refuser_si_differente(attendue, signature)


# --- inspecteur : un ordre réel, rejoué sur un système isolé ----------------------------
CAS = ("legitime", "mauvaise_cle", "rejeu", "perime", "rafale", "lente", "site_critique")


def inspecter(cfg, cas: str) -> dict:
    s = preparer_systeme(construire_systeme(cfg, cle_maitre=b"inspecteur-demo-cle-32-octets!!!"))
    rng = random.Random(cas)
    compteurs = [c for c in s.topologie.compteurs_de_zone("zone-0")]
    ordinaires = [c.id for c in compteurs if not c.critique]

    def ordre(compteur, cles=None, age_ms=0):
        return auth.signer(cles or s.cles, "op-1", "zone-0", compteur, Commande.COUPURE,
                           f"{rng.getrandbits(128):032x}", s.horloge.maintenant() - age_ms)

    envoyes = 1
    if cas == "mauvaise_cle":
        from shield.keys import GestionnaireCles
        o = ordre(ordinaires[0], GestionnaireCles(b"cle-volee-incorrecte-0000000000"))
    elif cas == "perime":
        o = ordre(ordinaires[0], age_ms=120_000)
    elif cas == "site_critique":
        critiques = [c.id for c in s.topologie.sites_critiques()]
        c = s.topologie.compteur(critiques[0])
        o = auth.signer(s.cles, "op-1", c.zone, c.id, Commande.COUPURE, f"{rng.getrandbits(128):032x}",
                        s.horloge.maintenant())
    elif cas in ("rafale", "lente"):
        pas, envoyes = (33, 40) if cas == "rafale" else (15_000, 41)
        for cid in ordinaires[: envoyes - 1]:
            s.horloge.avancer(pas)
            s.passerelle.traiter_ordre(ordre(cid))
        s.horloge.avancer(pas)
        o = ordre(ordinaires[envoyes - 1])
    else:
        o = ordre(ordinaires[0])
        if cas == "rejeu":
            s.passerelle.traiter_ordre(o)
            s.horloge.avancer(500)
            envoyes = 2
    evt = s.passerelle.traiter_ordre(o)
    octets = auth.serialiser_canonique(o.operateur, o.zone, o.compteur_id, o.commande.value,
                                       o.nonce, o.horodatage_ms)
    return {"cas": cas, "ordre": o.model_dump(mode="json"), "octets_signes": octets.hex(),
            "decision": evt.decision.value, "raison": evt.raison.value, "libelle": evt.libelle,
            "niveau": evt.niveau, "details": evt.details, "ordres_envoyes": envoyes,
            "compteurs_coupes": s.reseau.nb_coupes()}


# --- niveau 3 en continu ----------------------------------------------------------------
class Surveillance:
    """Lit les mesures simulées heure par heure et analyse les 24 dernières heures."""

    def __init__(self, ctx, diffuser_etat) -> None:
        self.ctx, self.diffuser_etat = ctx, diffuser_etat
        self.injection: str | None = None
        self.position = 0
        self.historique: list[dict] = []
        self._signature: tuple = ()

    def avancer(self) -> None:
        s = self.ctx.systeme
        m = construire_monde(s.cfg.simulation, s.cfg.stat)
        ipj = m.intervalles_par_jour
        debut, fin_max = 31 * ipj, m.charge.shape[1]
        self.position = debut if not self.position or self.position + 4 > fin_max else self.position + 4
        fen = slice(self.position - ipj, self.position)
        lectures = m.charge[:, fen].copy()
        if self.injection in ("biais", "muet"):
            for c in m.topologie.compteurs_de_zone("zone-1"):
                lectures[m.topologie.indice(c.id)] *= 0.7
            if self.injection == "muet":  # dix compteurs se taisent pour masquer la fraude
                for c in m.topologie.compteurs_de_zone("zone-1")[:10]:
                    lectures[m.topologie.indice(c.id)] = np.nan
        elif self.injection == "fige":
            conc = m.topologie.concentrateurs[0]
            for c in m.topologie.compteurs_de_concentrateur(conc):
                i = m.topologie.indice(c.id)
                lectures[i, -12:] = lectures[i, -12]
        mesures = {k: v[fen] for k, v in m.mesures_tr.items()}
        r = stat.analyser(m.reference, m.topologie, lectures, mesures, s.cfg.simulation, s.cfg.stat,
                          self.position - ipj)
        residus = stat.residu_relatif(m.topologie, lectures[:, -4:], {k: v[-4:] for k, v in mesures.items()},
                                      s.cfg.simulation, m.reference.poids, s.cfg.stat.part_estimee_max)
        ecarts = {}
        for tr, v in residus.items():
            v = v[~np.isnan(v)]
            ecarts[tr] = round(float(v.mean() - m.reference.mu_residu[tr]), 4) if v.size else None
        self.historique = (self.historique + [ecarts])[-48:]
        # On ne prévient l'automate que lorsque la situation change.
        signature = (tuple(a.transformateur for a in r.transformateurs),
                     tuple(a.concentrateur for a in r.concentrateurs),
                     tuple(a.transformateur for a in r.silences))
        if signature != self._signature:
            self._signature = signature
            if any(signature):
                s.automate.appliquer_stat(r)
                self.diffuser_etat()

    async def boucle(self) -> None:
        await asyncio.to_thread(construire_monde, self.ctx.cfg.simulation, self.ctx.cfg.stat)
        while True:
            self.avancer()
            await asyncio.sleep(1.5)

    def etat(self) -> dict:
        return {"injection": self.injection, "historique": self.historique}


def installer_demo(app: FastAPI, ctx, diffuser_etat) -> Surveillance:
    surv = Surveillance(ctx, diffuser_etat)

    for i in range(ctx.cfg.masse.nb_approbateurs):
        nom = f"approbateur-{i + 1}"
        print(f"Code de {nom} : {code_approbateur(ctx.cle_maitre, nom)}", flush=True)

    @app.get("/api/inspecteur/{cas}")
    async def inspecteur(cas: str):
        if cas not in CAS:
            raise ErreurApi(404, "cas_inconnu", f"Cas inconnu : {cas}")
        return inspecter(ctx.cfg, cas)

    @app.get("/api/surveillance")
    async def surveillance():
        return surv.etat()

    @app.post("/api/surveillance/injecter/{type_}")
    async def injecter(type_: str):
        if type_ not in ("aucune", "biais", "muet", "fige"):
            raise ErreurApi(404, "injection_inconnue", f"Injection inconnue : {type_}")
        surv.injection = None if type_ == "aucune" else type_
        return surv.etat()

    @app.get("/api/resultats")
    async def resultats():
        return json.loads(RESULTATS.read_text(encoding="utf-8")) if RESULTATS.exists() else None

    return surv
