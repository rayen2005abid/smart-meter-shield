"""Données des graphiques du PDF, calculées par le code réel : python -m docs.donnees_figures"""
import json
import math
import random
from pathlib import Path

import numpy as np

from attacks.monde import construire_monde, fenetre_jour
from bench.campagnes import neuf, ordre
from shield import stat
from shield.config import Configuration

JOUR, ZONE, TR = 35, "zone-0", "tr-0"


def rafale(cfg, protege: bool) -> dict:
    """S3 : 300 coupures signées en 10 s depuis un compte volé. Compteurs coupés à chaque instant."""
    s, rng = neuf(cfg), random.Random(1)
    s.passerelle.sans_protection = not protege
    # Un compteur ordinaire différent par ordre, dans deux zones.
    cibles = [c for c in s.topologie.compteurs if not c.critique and c.zone in ("zone-0", "zone-1")][:300]
    courbe, gel = [0], None
    for k, c in enumerate(cibles):
        s.horloge.avancer(33)
        e = s.passerelle.traiter_ordre(ordre(s, rng, "op-1", c.zone, c.id))
        if gel is None and e.decision.value == "gele":
            gel = {"instant_ms": 33 * (k + 1), "raison": e.raison.value, **e.details}
            gel.pop("demande_id", None)
        courbe.append(s.reseau.nb_coupes())
    return {"courbe": courbe[::5], "final": courbe[-1], "premier_gel": gel}


def main() -> None:
    cfg = Configuration()
    m = construire_monde(cfg.simulation, cfg.stat)
    topo, f = m.topologie, fenetre_jour(m, JOUR)
    mu, sigma = m.reference.mu_residu[TR], m.reference.sigma_residu[TR]
    idx = [topo.indice(c.id) for c in topo.compteurs_de_zone(ZONE)]
    mesures = {k: v[f] for k, v in m.mesures_tr.items()}
    bilans = {}
    for nom, facteur in (("normal", 1.0), ("moins_5", 0.95), ("plus_5", 1.05), ("moins_10", 0.9), ("moins_30", 0.7)):
        l = m.charge[:, f].copy()
        l[idx] *= facteur
        r = stat.analyser(m.reference, topo, l, mesures, cfg.simulation, cfg.stat, JOUR * m.intervalles_par_jour)
        a = next((a for a in r.transformateurs if a.transformateur == TR), None)
        res = stat.residu_relatif(topo, l, mesures, cfg.simulation)[TR] - mu
        bilans[nom] = {"residu_pct": np.round(100 * res, 2).tolist(), "somme_kw": round(float(l[idx].sum(axis=0).mean()), 2),
                       "transfo_kw": round(float(mesures[TR].mean()), 2), "alerte": a is not None,
                       "ecart_pct": round(100 * float(res.mean()), 2), "score": round(a.score, 3) if a else 0.0}
    lam = max(neuf(cfg).passerelle.etat_masse.lambdas.values())
    donnees = {
        "mu_pct": round(100 * mu, 3), "sigma_pct": round(100 * sigma, 3),
        "seuil_pct": round(100 * max(cfg.stat.seuil_residu_sigma * sigma, cfg.stat.seuil_residu_rel_min), 3),
        "bilans": bilans, "lambda_max": round(lam, 3), "seuil_lambda": round(lam + 3 * math.sqrt(lam), 3),
        "poisson_plus_de_5": 1 - sum(math.exp(-lam) * lam**k / math.factorial(k) for k in range(6)),
        "rafale_sans": rafale(cfg, False), "rafale_avec": rafale(cfg, True),
    }
    Path(__file__).with_name("figures.json").write_text(json.dumps(donnees, indent=1), encoding="utf-8", newline="\n")
    print({k: v for k, v in donnees.items() if k != "bilans"})
    for k, v in bilans.items():
        print(k, {a: b for a, b in v.items() if a != "residu_pct"}, min(v["residu_pct"]), max(v["residu_pct"]))


if __name__ == "__main__":
    main()
