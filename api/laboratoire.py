"""Laboratoire d'attaques : chaque essai se joue sur une copie jetable du réseau.

Aucune fonction de ce module ne reçoit le système supervisé : un essai crée ses propres systèmes
(un sans Shield, un avec), leurs propres clés et leur propre horloge, puis les oublie.
"""
from __future__ import annotations

import asyncio
import random
from functools import lru_cache
from typing import Literal

import numpy as np
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from api.erreurs import ErreurApi
from audit.journal import Journal
from audit.rapport import generer_rapport_markdown
from attacks.monde import construire_monde, fenetre_jour
from shield import auth, stat
from shield.config import Configuration
from shield.decision import LIBELLES_ETAT, Etat, etat_cible
from shield.events import Commande, Decision, Raison
from shield.keys import GestionnaireCles
from shield.quorum import identites_approbateurs
from sim.load import profils_laayoune
from shield.systeme import Systeme, construire_systeme, preparer_systeme

JOUR = 36  # hors calibrage (jours 0 à 29) ; un mardi des données de Laâyoune
DATE_JOUR = "2022-10-25"  # premier jour des données : lundi 19/09/2022
CLE_COPIE = b"laboratoire-copie-isolee-32-oct!"
CLE_PIRATE = b"cle-inventee-par-le-pirate-00000"
MAX_ORDRES = 600
OPERATEUR = "op-1"

TypeAttaque = Literal["faux", "rejeu", "compte_vole", "oscillation", "mesures"]


class Attaque(BaseModel):
    type: TypeAttaque
    cible: str = Field("zone-0", min_length=1, max_length=32)  # zone-N, reseau, hopital, pompage ou compteur
    nb: int = Field(200, ge=1, le=300)
    duree_s: int = Field(10, ge=1, le=86_400)
    part_pct: int = Field(50, ge=1, le=90)  # part cachée de la consommation (« mesures »)
    heure: int = Field(20, ge=0, le=23)
    mode: Literal["observer", "proteger"] = "proteger"


# --- données du réseau simulé -----------------------------------------------------------
def _watts(v: np.ndarray) -> list:
    return [None if np.isnan(x) else round(float(x) * 1000) for x in v]


@lru_cache(maxsize=2)
def donnees(cfg: Configuration) -> dict:
    """Une journée des 1 000 compteurs (W, pas de 15 min) et d'où elle vient."""
    m = construire_monde(cfg.simulation, cfg.stat)
    f = fenetre_jour(m, JOUR)
    topo = m.topologie
    zones = []
    formes = profils_laayoune()[f] if cfg.simulation.profil == "laayoune" else None
    for k, (z, tr) in enumerate(zip(topo.zones, topo.transformateurs)):
        idx = [topo.indice(c.id) for c in topo.compteurs_de_zone(z)]
        zones.append({"id": z, "nb": len(idx),
                      "forme_reelle": None if formes is None else formes[:, k % formes.shape[1]].tolist(), "transformateur_w": _watts(m.mesures_tr[tr][f]),
                      "somme_w": _watts(m.charge[idx][:, f].sum(axis=0))})
    return {
        "date": DATE_JOUR, "profil": cfg.simulation.profil, "pas_min": cfg.simulation.pas_ms // 60_000,
        "pertes_pct": 100 * cfg.simulation.pertes_techniques_rel,
        "compteurs": [{"id": c.id, "zone": c.zone, "concentrateur": c.concentrateur, "critique": c.critique}
                      for c in topo.compteurs],
        "charge_w": np.rint(m.charge[:, f] * 1000).astype(int).tolist(),
        "zones": zones,
    }


# --- attaques par ordres ----------------------------------------------------------------
def _copie(cfg: Configuration, mode: str) -> Systeme:
    s = preparer_systeme(construire_systeme(cfg, cle_maitre=CLE_COPIE, journal=Journal(None)))  # journal en mémoire
    s.passerelle.sans_protection = mode == "sans"
    s.passerelle.observation = mode == "observer"
    return s


def _cibles(topo, cible: str, rng: random.Random) -> list[str]:
    if cible in ("hopital", "pompage"):
        ids = [c.id for c in topo.compteurs if c.critique == cible]
    elif cible == "reseau" or cible in topo.zones:
        ids = [c.id for c in topo.compteurs if not c.critique and cible in ("reseau", c.zone)]
        rng.shuffle(ids)
    else:
        ids = [cible] if topo.compteur(cible) else []
    if not ids:
        raise ErreurApi(404, "cible_inconnue", f"Cible inconnue : {cible}")
    return ids


def _plan_ordres(a: Attaque, ids: list[str]) -> list[tuple[str, Commande]]:
    C, R = Commande.COUPURE, Commande.RETABLISSEMENT
    if a.type == "rejeu":
        return [(ids[0], C)] * a.nb
    if a.type == "oscillation":
        vises = ids[: min(a.nb, 100)]
        cycles = max(1, min(6, MAX_ORDRES // (2 * len(vises))))
        return [(c, cmd) for _ in range(cycles) for cmd in (C, R) for c in vises]
    if a.type == "faux":
        return [(ids[k % len(ids)], C) for k in range(a.nb)]
    return [(c, C) for c in ids[: a.nb]]


def _avancer(s: Systeme, ms: int) -> None:
    """Avance par pas d'une minute au plus, pour que le retour au calme se fasse comme en vrai."""
    while ms > 0:
        pas = min(ms, 60_000)
        s.horloge.avancer(pas)
        s.passerelle.avancer_temps()
        s.automate.tick()
        ms -= pas


# Contrôles dans l'ordre où la passerelle les fait ; 5 = tout est passé.
ETAPES = ("signature", "heure", "numero", "site", "rythme")
_ETAPE = {Raison.SIGNATURE_INVALIDE: 0, Raison.HORODATAGE_HORS_FENETRE: 1, Raison.REJEU: 2,
          Raison.SITE_CRITIQUE_QUORUM: 3, Raison.RAFALE_DETECTEE: 4, Raison.LIMITE_CUMULEE: 4,
          Raison.CONFINEMENT_QUORUM_REQUIS: 4, Raison.ORDRE_VALIDE: 5}


def _trace(s: Systeme, e: dict) -> dict:
    """Ce que chaque contrôle a comparé pour un ordre, jusqu'à celui qui l'a arrêté."""
    o, d, stop = e["ordre"], e["details"], e["etape"]
    c = s.topologie.compteur(o.compteur_id)
    attendue = auth.signer(s.cles, o.operateur, o.zone, o.compteur_id, o.commande, o.nonce, o.horodatage_ms).etiquette
    age = (e["recu"] - o.horodatage_ms) / 1000
    if "n_cumul" in d:
        rythme = f"{d['n_cumul']} {d['portee']}, maximum {d['maximum']}"
    elif e["raison"] == Raison.CONFINEMENT_QUORUM_REQUIS.value:
        rythme = "Réseau en confinement : deux accords exigés"
    else:
        rythme = f"Ordre n° {d.get('n_fenetre', 1)} en 10 s, maximum {d.get('seuil', 0):.0f}"
    valeurs = (
        f"Reçue {o.etiquette[:6]}…, calculée {attendue[:6]}…",
        f"Envoyé il y a {age:.0f} s, maximum {s.cfg.auth.fenetre_validite_ms // 1000} s",
        f"{o.nonce[:6]}… " + ("déjà utilisé" if stop == 2 else "jamais vu"),
        {"hopital": "Hôpital : deux accords exigés", "pompage": "Station de pompage : deux accords exigés"}.get(
            c.critique or "", "Foyer ordinaire"),
        rythme,
    )
    return {
        "compteur": o.compteur_id, "coupe": o.commande == Commande.COUPURE, "operateur": o.operateur,
        "numero": o.nonce, "signature": o.etiquette, "t": e["t"], "etape": stop, "decision": e["decision"],
        "passe": e["passe"], "libelle": _libelle(e["raison"]), "valeurs": [v for k, v in enumerate(valeurs) if k <= stop],
    }


def _exemples(cfg: Configuration, s: Systeme, a: Attaque, evts: list[dict]) -> dict:
    """Trois ordres à suivre pas à pas : un ordre habituel, le premier arrêté, le dernier passé avant lui."""
    temoin = _copie(cfg, a.mode)
    ordinaire = next(c for c in _cibles(temoin.topologie, "zone-0", random.Random("temoin")))
    normal = _jouer(temoin, Attaque(type="compte_vole", nb=1), [(ordinaire, Commande.COUPURE)])[0]
    k = next((i for i, e in enumerate(evts) if e["decision"] != "accepte"), None)
    avant = evts[-1] if k is None else evts[k - 1] if k else None
    return {"normal": _trace(temoin, normal), "arrete": None if k is None else _trace(s, evts[k]),
            "passe": avant and _trace(s, avant)}


def _jouer(s: Systeme, a: Attaque, ordres: list[tuple[str, Commande]], jusqu_a: int | None = None) -> list[dict]:
    rng = random.Random("laboratoire")
    cles = GestionnaireCles(CLE_PIRATE) if a.type == "faux" else s.cles

    def forger(cid: str, commande: Commande):
        return auth.signer(cles, OPERATEUR, s.topologie.compteur(cid).zone, cid, commande,
                           f"{rng.getrandbits(128):032x}", s.horloge.maintenant())

    capture = None
    if a.type == "rejeu":  # un vrai ordre, copié par le pirate, puis annulé par l'opérateur
        capture = forger(ordres[0][0], Commande.COUPURE)
        s.passerelle.traiter_ordre(capture)
        _avancer(s, 2_000)
        s.passerelle.traiter_ordre(forger(ordres[0][0], Commande.RETABLISSEMENT))
        _avancer(s, 2_000)
    debut, total, res = s.horloge.maintenant(), a.duree_s * 1000, []
    for k, (cid, commande) in enumerate(ordres[:jusqu_a]):
        _avancer(s, debut + total * k // len(ordres) - s.horloge.maintenant())
        ordre = capture or forger(cid, commande)
        evt = s.passerelle.traiter_ordre(ordre)
        raison = evt.details.get("raison", evt.raison.value)
        res.append({"t": evt.horodatage_ms - debut, "c": cid, "coupe": commande == Commande.COUPURE,
                    "passe": evt.decision == Decision.ACCEPTE,
                    "decision": evt.details.get("aurait", evt.decision.value),
                    "raison": raison, "niveau": evt.niveau, "details": evt.details,
                    "etape": _ETAPE.get(Raison(raison), 5), "ordre": ordre, "recu": evt.horodatage_ms})
    return res


def _kw(cfg: Configuration, ids, heure: int) -> float:
    m = construire_monde(cfg.simulation, cfg.stat)
    d = JOUR * m.intervalles_par_jour + heure * m.intervalles_par_jour // 24
    idx = [m.topologie.indice(c) for c in ids]
    return round(float(m.charge[idx, d: d + m.intervalles_par_jour // 24].mean(axis=1).sum()), 1) if idx else 0.0


def _bilan(cfg: Configuration, s: Systeme, a: Attaque, evts: list[dict], vises: set[str]) -> dict:
    coupes = s.reseau.compteurs_coupes()
    alimente, touches, bascules = {c: True for c in vises}, set(), 0
    for e in evts:
        if e["passe"] and alimente[e["c"]] == e["coupe"]:
            alimente[e["c"]] = not e["coupe"]
            bascules += 1
            touches.add(e["c"])
    return {"ordres_passes": sum(e["passe"] for e in evts), "bascules": bascules, "touches": len(touches),
            "coupes": coupes, "kw_perdus": _kw(cfg, coupes, a.heure), "kw_bascules": _kw(cfg, touches, a.heure),
            "critiques_coupes": [s.topologie.compteur(c).critique for c in s.reseau.sites_critiques_coupes()]}


def _pluriel(n: int, un: str, plusieurs: str) -> str:
    return f"{n} {un if n < 2 else plusieurs}"


def _enseignement(a: Attaque, evts: list[dict]) -> dict:
    """Ce que l'essai apprend, y compris quand le Shield laisse passer quelque chose."""
    n = len(evts)
    refuses = sum(e["decision"] != "accepte" for e in evts)
    passes = n - refuses
    if a.mode == "observer":
        return {"ton": "observe", "texte": f"Le Shield observe seulement : il aurait arrêté {refuses} ordres sur {n}. "
                "Rien n'a été bloqué, c'est voulu."}
    if passes == 0:
        return {"ton": "bon", "texte": "Aucun ordre du pirate n'a atteint un compteur."}
    if refuses == 0:
        return {"ton": "faible", "texte": f"Point faible : {_pluriel(passes, 'ordre est passé', 'ordres sont passés')}. "
                "Avec un vrai compte volé et un rythme normal, le Shield ne voit pas de différence."}
    return {"ton": "limite", "texte": f"{_pluriel(passes, 'ordre est passé', 'ordres sont passés')} avant le gel. "
            "Le compte volé paraissait normal jusqu'à ce seuil."}


def _suite(cfg: Configuration, a: Attaque, ordres: list, evts: list[dict], s: Systeme) -> dict:
    """Après le blocage : la décision humaine (rejouée sur trois copies), le rapport et le retour au calme."""
    k = next((i for i, e in enumerate(evts) if e["decision"] == "gele"), None)
    accord = None
    if a.mode == "proteger" and k is not None:
        cid, deux, issues = evts[k]["c"], identites_approbateurs(cfg.masse)[:2], {}
        for choix in ("refuser", "accorder", "attendre"):
            c = _copie(cfg, a.mode)
            _jouer(c, a, ordres, k + 1)
            d = next(x for x in reversed(c.passerelle.demandes_ouvertes()) if x.ordre.compteur_id == cid)
            avant = cid not in c.reseau.compteurs_coupes()
            for qui in deux if choix != "attendre" else ():
                getattr(c.passerelle, "refuser" if choix == "refuser" else "approuver")(d.id, qui)
            _avancer(c, cfg.masse.expiration_demande_ms if choix == "attendre" else cfg.masse.delai_retractation_ms)
            issues[choix] = {"statut": d.statut.value, "change": (cid not in c.reseau.compteurs_coupes()) != avant}
        accord = {"compteur": cid, "critique": s.topologie.compteur(cid).critique, "issues": issues,
                  "geles": sum(e["decision"] == "gele" for e in evts),
                  "expiration_s": cfg.masse.expiration_demande_ms // 1000}
    rapport = generer_rapport_markdown(s)
    etat, retour = s.automate.etat.etat, 0
    while s.automate.etat.etat != Etat.NORMAL and retour < 60:
        _avancer(s, 60_000)
        retour += 1
    return {"etat": LIBELLES_ETAT[etat], "accord": accord, "rapport": rapport, "retour_min": retour}


def _attaque_ordres(cfg: Configuration, a: Attaque) -> dict:
    sans, avec = _copie(cfg, "sans"), _copie(cfg, a.mode)
    ordres = _plan_ordres(a, _cibles(sans.topologie, a.cible, random.Random(f"cibles-{a.cible}")))
    lignes = len(avec.journal)
    es, ea = _jouer(sans, a, ordres), _jouer(avec, a, ordres)
    debut = ea[0]["recu"] - ea[0]["t"]
    vises = {c for c, _ in ordres}
    arret = next((e for e in ea if e["decision"] != "accepte"), None)
    res = {
        "genre": "ordres", "attaque": a.model_dump(), "nb_ordres": len(ordres), "nb_vises": len(vises),
        "sans": _bilan(cfg, sans, a, es, vises), "avec": _bilan(cfg, avec, a, ea, vises),
        "evenements": [{"t": x["t"], "c": x["c"], "coupe": x["coupe"], "sans": x["passe"], "avec": y["passe"],
                        "decision": y["decision"], "niveau": y["niveau"], "etape": y["etape"]} for x, y in zip(es, ea)],
        "arret": arret and {k: arret[k] for k in ("t", "niveau", "decision", "raison", "details")}
        | {"libelle": _libelle(arret["raison"])},
        "exemples": _exemples(cfg, avec, a, ea),
        "etats": [{"t": max(0, h[0] - debut), "libelle": LIBELLES_ETAT[h[2]]} for h in avec.automate.historique],
        "journal": {"lignes": len(avec.journal) - lignes, "empreinte": avec.journal.dernier_hash,
                    "intact": avec.journal.verifier().valide},
        "nb_refuses": sum(e["decision"] != "accepte" for e in ea),
        "reponse": LIBELLES_ETAT[max((h[2] for h in avec.automate.historique), default=avec.automate.etat.etat)],
        "enseignement": _enseignement(a, ea),
    }
    return res | {"suite": _suite(cfg, a, ordres, ea, avec)}  # en dernier : fait avancer le temps de la copie


def _libelle(raison: str) -> str:
    from shield.events import LIBELLES_RAISON
    return LIBELLES_RAISON[Raison(raison)]


# --- compteurs menteurs -----------------------------------------------------------------
def _attaque_mesures(cfg: Configuration, a: Attaque) -> dict:
    m = construire_monde(cfg.simulation, cfg.stat)
    topo, f = m.topologie, fenetre_jour(m, JOUR)
    menteurs = _cibles(topo, a.cible, random.Random(f"cibles-{a.cible}"))[: a.nb]
    idx = [topo.indice(c) for c in menteurs]
    vrai = m.charge[:, f]
    lectures = vrai.copy()
    lectures[idx] *= 1 - a.part_pct / 100
    mesures = {k: v[f] for k, v in m.mesures_tr.items()}
    r = stat.analyser(m.reference, topo, lectures, mesures, cfg.simulation, cfg.stat, f.start)
    caches = (vrai - lectures).sum(axis=0)
    zone = max(topo.zones, key=lambda z: sum(topo.compteur(c).zone == z for c in menteurs))
    iz = [topo.indice(c.id) for c in topo.compteurs_de_zone(zone)]
    tr = topo.compteur(topo.compteurs_de_zone(zone)[0].id).transformateur
    ecart = next((t.ecart_moyen_rel for t in r.transformateurs if t.transformateur == tr), None)
    if ecart is None:
        ecart = float(np.nanmean(stat.residu_relatif(topo, lectures, mesures, cfg.simulation)[tr]
                                 - m.reference.mu_residu[tr]))
    designes = {c.compteur_id for c in r.compteurs}
    vrais = len(designes & set(menteurs))
    bilan, detecte = bool(r.transformateurs), bool(r.transformateurs) or vrais > 0
    if not detecte:
        ens = {"ton": "faible", "texte": "Point faible : ce mensonge est trop petit pour se distinguer des variations "
               "normales. Il n'est pas détecté."}
    elif bilan and len(designes) - vrais > vrais:
        ens = {"ton": "faible", "texte": f"La fraude est vue dans le quartier. Point faible : trop de voisins mentent "
               f"ensemble, et le Shield désigne {_pluriel(len(designes) - vrais, 'compteur honnête', 'compteurs honnêtes')}. "
               "Il faut contrôler sur place."}
    elif bilan and vrais < len(menteurs) / 2:
        ens = {"ton": "limite", "texte": f"La fraude est vue dans le quartier, mais seuls {vrais} des {len(menteurs)} "
               "compteurs menteurs sont désignés : une visite sur place reste nécessaire."}
    elif bilan:
        ens = {"ton": "bon", "texte": f"La fraude est vue dans le quartier. Compteurs menteurs désignés : {vrais} sur {len(menteurs)}."}
    else:
        ens = {"ton": "limite" if vrais < len(menteurs) else "bon",
               "texte": "Trop peu de compteurs pour changer le bilan du quartier. Le Shield en désigne pourtant "
               f"{vrais} sur {len(menteurs)}, car {'il sort de ses' if vrais < 2 else 'ils sortent de leurs'} habitudes."}
    return {
        "genre": "mesures", "attaque": a.model_dump(), "nb_vises": len(menteurs), "menteurs": menteurs,
        "detecte": detecte, "par_bilan": bilan, "designes": sorted(designes), "nb_vrais": vrais,
        "nb_faux": len(designes) - vrais, "ecart_pct": round(100 * ecart, 1),
        "seuil_pct": round(100 * max(cfg.stat.seuil_residu_sigma * m.reference.sigma_residu[tr],
                                     cfg.stat.seuil_residu_rel_min), 1),
        "kwh_caches": round(float(caches.sum()) * cfg.simulation.pas_ms / 3_600_000, 1),
        "zone": zone, "fourni_w": _watts(mesures[tr]),
        "attendu_w": _watts(lectures[iz].sum(axis=0) * (1 + cfg.simulation.pertes_techniques_rel)),
        "reponse": LIBELLES_ETAT[etat_cible(r.score_global, cfg.automate)],
        "enseignement": ens,
    }


def essayer(cfg: Configuration, a: Attaque) -> dict:
    return _attaque_mesures(cfg, a) if a.type == "mesures" else _attaque_ordres(cfg, a)


def installer_laboratoire(app: FastAPI, cfg: Configuration) -> None:
    """Ne reçoit que la configuration : le laboratoire ne peut pas toucher au réseau supervisé."""

    @app.get("/api/plateforme/donnees")
    async def donnees_plateforme():
        return JSONResponse(await asyncio.to_thread(donnees, cfg))

    @app.post("/api/laboratoire/essais")
    async def essai(a: Attaque):
        return await asyncio.to_thread(essayer, cfg, a)
