"""Campagnes de mesure reproductibles : `python -m bench.campagnes` écrit bench/resultats.json."""
from __future__ import annotations

import json
import random
import statistics
from pathlib import Path

from api.demo import inspecter
from attacks import lancer
from attacks.monde import construire_monde, fenetre_jour
from shield import auth, stat
from shield.config import Configuration
from shield.events import Commande, Decision
from shield.keys import GestionnaireCles
from shield.systeme import construire_systeme, preparer_systeme

CLE = b"campagne-de-mesure-cle-32-octets"


def neuf(cfg):
    return preparer_systeme(construire_systeme(cfg, cle_maitre=CLE))


def ordre(s, rng, op, zone, compteur, cles=None):
    return auth.signer(cles or s.cles, op, zone, compteur, Commande.COUPURE,
                       f"{rng.getrandbits(128):032x}", s.horloge.maintenant())


def attaque(cfg, lente: bool) -> int:
    """Nombre de compteurs coupés par une attaque lente (15 s) ou répartie (300 en 10 s)."""
    s, rng = neuf(cfg), random.Random(1)
    zones = list(s.topologie.zones)
    cibles = {z: [c.id for c in s.topologie.compteurs_de_zone(z) if not c.critique] for z in zones}
    if lente:
        plan = [("op-1", "zone-0", c) for c in cibles["zone-0"]]
    else:
        plan = [(f"op-{(k // 4) % 3 + 1}", zones[k % 4], cibles[zones[k % 4]][k // 4]) for k in range(300)]
    for op, zone, c in plan:
        s.horloge.avancer(15_000 if lente else 33)
        s.passerelle.traiter_ordre(ordre(s, rng, op, zone, c))
    return s.reseau.nb_coupes()


def main() -> None:
    cfg = Configuration()
    rng = random.Random(7)

    s = neuf(cfg)
    ids = [c.id for c in s.topologie.compteurs_de_zone("zone-0") if not c.critique]
    mauvaise = GestionnaireCles(b"mauvaise-cle-000000000000000000")
    bloques = 0
    for k in range(1000):
        s.horloge.avancer(100)
        cible = ids[k % len(ids)]
        genre = k % 3
        if genre == 0:      # mauvaise clé
            o = ordre(s, rng, "op-1", "zone-0", cible, mauvaise)
        elif genre == 1:    # rejeu d'un ordre légitime (lecture seule du canal)
            o = ordre(s, rng, "op-1", "zone-0", cible)
            s.passerelle.traiter_ordre(o)
        else:               # ordre périmé
            o = ordre(s, rng, "op-1", "zone-0", cible)
            s.horloge.avancer(120_000)
        bloques += s.passerelle.traiter_ordre(o).decision == Decision.REJETE

    s = neuf(cfg)
    for k in range(10_000):
        s.horloge.avancer(5_000)
        s.passerelle.traiter_ordre(ordre(s, rng, "op-1", "zone-0", ids[k % len(ids)]))
    lat = sorted(s.passerelle.latences_us)

    delais = []
    for graine in range(50):
        delais.append(lancer("S3", neuf(cfg), graine).mesures["delai_premier_gel_ms"])

    m = construire_monde(cfg.simulation, cfg.stat)
    topo = m.topologie

    def analyser(jour, zone=None, facteur=1.0):
        lectures = m.charge.copy()
        if zone:
            for c in topo.compteurs_de_zone(zone):
                lectures[topo.indice(c.id)] *= facteur
        f = fenetre_jour(m, jour)
        return stat.analyser(m.reference, topo, lectures[:, f], {k: v[f] for k, v in m.mesures_tr.items()},
                             cfg.simulation, cfg.stat, jour * m.intervalles_par_jour)

    jours = range(30, 45)
    detection = {}
    for biais in (0.05, 0.10, 0.20, 0.30):
        essais = [(j, z, f) for j in jours for z in topo.zones for f in (1 - biais, 1 + biais)]
        ok = sum(f"tr-{z.split('-')[1]}" in [a.transformateur for a in analyser(j, z, f).transformateurs] for j, z, f in essais)
        detection[f"{int(biais * 100)} %"] = round(100 * ok / len(essais), 1)
    additif = []
    for j in jours:
        for z in topo.zones:
            for signe in (-1, 1):
                lectures = m.charge.copy()
                idx = [topo.indice(c.id) for c in topo.compteurs_de_zone(z)]
                lectures[idx] = (lectures[idx] + signe * 0.10 * lectures[idx].mean()).clip(min=0)
                f = fenetre_jour(m, j)
                r = stat.analyser(m.reference, topo, lectures[:, f], {k: v[f] for k, v in m.mesures_tr.items()},
                                  cfg.simulation, cfg.stat, j * m.intervalles_par_jour)
                additif.append(f"tr-{z.split('-')[1]}" in [a.transformateur for a in r.transformateurs])
    muets = []  # biais de 10 % pendant que 25 compteurs sur 250 se taisent
    for j in jours:
        for z in topo.zones:
            for facteur in (0.9, 1.1):
                f = fenetre_jour(m, j)
                lectures = m.charge[:, f].copy()
                idx = [topo.indice(c.id) for c in topo.compteurs_de_zone(z)]
                lectures[idx] *= facteur
                lectures[rng.sample(idx, 25)] = float("nan")
                r = stat.analyser(m.reference, topo, lectures, {k: v[f] for k, v in m.mesures_tr.items()},
                                  cfg.simulation, cfg.stat, j * m.intervalles_par_jour)
                muets.append(f"tr-{z.split('-')[1]}" in [a.transformateur for a in r.transformateurs])
    isoles = []
    for _ in range(200):
        j, c = rng.choice(list(jours)), rng.choice(topo.compteurs)
        lectures = m.charge.copy()
        lectures[topo.indice(c.id)] *= 0.7
        f = fenetre_jour(m, j)
        r = stat.analyser(m.reference, topo, lectures[:, f], {k: v[f] for k, v in m.mesures_tr.items()},
                          cfg.simulation, cfg.stat, j * m.intervalles_par_jour)
        isoles.append(c.id in [a.compteur_id for a in r.compteurs])
    fausses = 0
    for j in jours:
        r = analyser(j)
        fausses += len(r.compteurs)
    res = {
        "forges_bloques_pct": round(bloques / 10, 1),
        "latence_ms": {"mediane": round(statistics.median(lat) / 1000, 3), "p95": round(lat[int(.95 * len(lat))] / 1000, 3)},
        "gel_rafale_ms_max": max(delais),
        "detection_pct": detection,
        "detection_additive_10_pct": round(100 * sum(additif) / len(additif), 1),
        "detection_10_pct_avec_25_muets": round(100 * sum(muets) / len(muets), 1),
        "detection_compteur_isole_30_pct": round(100 * sum(isoles) / len(isoles), 1),
        "fausses_alertes_pct": round(100 * fausses / (len(jours) * len(topo)), 2),
        # « avant » : mesuré sur la version sans limites cumulées.
        "lente": {"sans_shield": 249, "avant": 249, "apres": attaque(cfg, True)},
        "repartie": {"sans_shield": 300, "avant": 48, "apres": attaque(cfg, False)},
        "protocole": "simulation isolée sur courbes réelles de Laâyoune, 15 jours hors calibrage, 1 000 compteurs",
    }
    Path(__file__).with_name("resultats.json").write_text(json.dumps(res, indent=2), encoding="utf-8", newline="\n")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
