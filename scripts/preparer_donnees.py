"""Prépare les profils réels de Laâyoune (Maroc) utilisés par la simulation.

Source : M. Bensalah, A. Hair, « High-Resolution Load Dataset from Smart Meters Across Various
Cities in Morocco », UCI Machine Learning Repository, 2025, DOI 10.24432/C5FC8R, CC BY 4.0.

Usage : python scripts/preparer_donnees.py laayoune.csv
(feuille « Laayoune » du fichier « Data Morocco.xlsx », exportée en CSV : DateTime, zone1..zone5)

Traitement : 4 premières zones, 52 semaines à partir du lundi 19/09/2022, pas de 15 minutes.
Les valeurs invraisemblables (moins de 20 % ou plus de 300 % de la médiane : pannes, erreurs)
sont remplacées par interpolation. Chaque zone est ramenée à une moyenne de 1.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

SORTIE = Path(__file__).resolve().parent.parent / "sim" / "donnees" / "laayoune_15min.csv.gz"
ZONES = ["zone1", "zone2", "zone3", "zone4"]
DEBUT, SEMAINES = "2022-09-19", 52


def main(source: str) -> None:
    d = pd.read_csv(source, parse_dates=["DateTime"]).drop_duplicates("DateTime").set_index("DateTime")
    z = d.sort_index()[ZONES].astype(float)
    fin = pd.Timestamp(DEBUT) + pd.Timedelta(weeks=SEMAINES)
    z = z[(z.index >= pd.Timestamp(DEBUT) - pd.Timedelta(hours=1)) & (z.index <= fin + pd.Timedelta(hours=1))]
    med = z.median()
    invalides = (z < 0.2 * med) | (z > 3.0 * med)
    print(f"Valeurs remplacées : {100 * invalides.to_numpy().mean():.2f} %")
    grille = pd.date_range(DEBUT, fin, freq="15min", inclusive="left")
    z = z.mask(invalides)
    z = z.reindex(z.index.union(grille)).interpolate("time").reindex(grille)
    assert not z.isna().any().any()
    (z / z.mean()).round(4).to_csv(SORTIE, index=False, lineterminator="\n",
                                   compression={"method": "gzip", "mtime": 0})
    print(f"{len(z)} intervalles écrits dans {SORTIE.name}")


if __name__ == "__main__":
    main(sys.argv[1])
