# Origine des données de consommation

`laayoune_15min.csv.gz` est dérivé de :

M. Bensalah, A. Hair, *High-Resolution Load Dataset from Smart Meters Across Various Cities in Morocco*,
UCI Machine Learning Repository, 2025. DOI : https://doi.org/10.24432/C5FC8R. Licence : CC BY 4.0.

- **Ce qui est réel** : la forme de la consommation de quatre zones de Laâyoune (jour, nuit, semaine, saison),
  mesurée toutes les 10 minutes en ampères, du 19/09/2022 au 17/09/2023.
- **Modifications** : passage à 15 minutes, valeurs invraisemblables (moins de 20 % ou plus de 300 % de la
  médiane) interpolées, chaque zone ramenée à une moyenne de 1. Script : `scripts/preparer_donnees.py`.
- **Ce qui reste simulé** : la répartition entre foyers, leur bruit individuel, les pertes, la topologie,
  les ordres et les attaques. La source mesure des zones, pas des foyers.
