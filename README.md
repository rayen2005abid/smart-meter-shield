# Smart Meter Shield

Passerelle de défense pour le réseau électrique intelligent tunisien. Elle se place entre le
centre de contrôle et les concentrateurs, authentifie chaque ordre, bloque les rafales de
coupures et détecte la falsification des mesures. **Démonstrateur entièrement simulé** :
courbes de consommation réelles (Laâyoune, Maroc) mais réseau, foyers et attaques simulés, aucun test sur un système réel, aucun service externe.

Candidature au Critical Infrastructure Defense Challenge 2027 (SUP'COM).

## Installation

Python 3.11 ou plus récent. Sous Windows, utiliser un environnement virtuel (le numpy fourni
avec certains Python de MSYS2 est instable) :

```
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install fastapi "uvicorn[standard]" pydantic numpy scipy pandas pytest pytest-asyncio httpx
```

## Lancement

```
.\.venv\Scripts\python.exe -m api
```

L'API écoute sur `http://127.0.0.1:8000` (documentation interactive : `/docs`).
Exemple : jouer la rafale de 300 coupures (scénario S3) :

```
curl -X POST http://127.0.0.1:8000/api/scenarios/S3/lancer -H "Content-Type: application/json" -d "{\"seed\":1}"
```

Flux d'événements en direct : WebSocket `ws://127.0.0.1:8000/ws/evenements`.

## Plateforme

`.\demo.ps1` puis `http://127.0.0.1:8000`. Quatre pages :

- **Supervision** : ville 3D de 1 000 compteurs, consommation, alertes, ordres à approuver. Les exercices agissent sur le
  réseau simulé supervisé.
- **Laboratoire d'attaques** : cas connus ou attaque sur mesure, jouée sur des copies jetables du réseau
  (`api/laboratoire.py`). Trois chapitres : l'attaque (sans et avec Shield), le trajet des ordres dans le système, puis la
  suite (alerte, accord de deux personnes, journal, rapport). Les valeurs affichées sont celles de la passerelle.
  Le mode « Observer » signale tout sans rien bloquer.
- **Consommation** : origine des données, courbes de la ville, des quartiers et de chaque compteur.
- **Résultats** : gains, objectifs mesurés, limites connues et plan de déploiement.

« Sans Shield » suppose un réseau qui exécute tout ordre reçu. L'effet d'une oscillation sur la stabilité du réseau n'est
pas simulé. L'ancienne interface détaillée reste disponible à l'adresse `/technique`.

## Démonstration

Quatre vues : réseau en direct, attaque en détail, architecture, gains et résultats.
Les approbations sont signées : le serveur affiche au démarrage le code de chaque approbateur,
à saisir dans le panneau « Ordres à approuver ».

Mesures : `.\.venv\Scripts\python.exe -m bench.campagnes` (écrit `bench/resultats.json`).

## Démonstration en trois programmes

Le centre de contrôle, la passerelle et les concentrateurs tournent séparément et se parlent par
le réseau (ici sur la même machine). Un terminal PowerShell par programme :

```
.\.venv\Scripts\python.exe -m terrain
$env:SMS_TERRAIN_URL="http://127.0.0.1:8100"; .\.venv\Scripts\python.exe -m api
.\.venv\Scripts\python.exe -m control
```

Dans le troisième : `coupure cpt-0012`, `rejeu cpt-0015`, `faux cpt-0014`, `rafale 60`. Le terminal
du terrain n'affiche que les ordres réellement exécutés. Un message envoyé directement au terrain
sans la clé de la passerelle est refusé.

**Plans de travaux** : au-delà de 40 compteurs coupés sans approbation en 24 h, les coupures sont
gelées. Pour un chantier légitime, proposer un plan dans l'interface, le faire signer par deux
approbateurs, puis lancer `travaux 60`. Le seuil de rafale et les sites critiques restent protégés.

Limites : HTTP sans TLS (ordres signés mais lisibles), clés dans des fichiers locaux, protocole
réel des concentrateurs (par exemple DLMS/COSEM) à intégrer avec la STEG.

## Tests

```
.\.venv\Scripts\python.exe -m pytest -q
```

## Structure

- `sim/` : horloge virtuelle, topologie (1 000 compteurs), courbes de charge, transformateurs, réseau simulé.
- `control/` : centre de contrôle simulé et poste de l'opérateur (`python -m control`).
- `shield/` : la passerelle. `auth` (niveau 1), `mass` (niveau 2), `quorum` (2 sur 3), `stat` (niveau 3), `decision` (automate), `keys`, `gateway`.
- `attacks/` : scénarios S1 à S6.
- `audit/` : journal chaîné par hachage, rapport d'incident pour l'ANCS.
- `terrain/` : programme des concentrateurs simulés (mode réseau).
- `api/` : FastAPI, REST et WebSocket.
- `tests/` : tests unitaires, scénarios de bout en bout, test d'architecture.

La passerelle est le **seul chemin** vers le réseau simulé : un test analyse le code pour
vérifier qu'aucun autre module n'y accède.

## Principaux points d'accès

- `GET /api/etat`, `/api/topologie`, `/api/reseau`, `/api/evenements`, `/api/metriques`
- `GET /api/scenarios` et `POST /api/scenarios/{S1..S6}/lancer`
- `GET /api/approbations`, `POST /api/approbations/{id}/approuver` ou `/refuser`
- `POST /api/temps/avancer`, `POST /api/reinitialiser`
- `GET /api/journal`, `/api/journal/verifier`, `/api/rapport?format=md|html`

Les erreurs sont en français, au format `{"erreur": {"code": "...", "message": "..."}}`.

## Variables d'environnement

Voir `.env.example`. Aucun secret dans le dépôt.

- `SMS_CLE_MAITRE` : clé maître (hex). Absente : clé aléatoire à chaque lancement.
- `SMS_GRAINE`, `SMS_NB_COMPTEURS` : paramètres de la simulation.
- `SMS_PROFIL` : `laayoune` (mesures réelles, défaut) ou `synthetique` (formules).
- `SMS_CHEMIN_JOURNAL` : journal d'audit chaîné (défaut `data/journal.jsonl`).
- `SMS_CLE_JOURNAL` : clé des sceaux du journal (défaut : fichier `data/journal.jsonl.cle`, démonstration).
- `SMS_PORT` : port de l'API (défaut 8000).
- `SMS_MODE_DEMO=1` : autorise le mode « sans protection » de la démonstration comparative. **Désactivé par défaut.**

## Données de consommation

La forme de la consommation des quatre zones vient de mesures réelles à Laâyoune (Bensalah et Hair,
UCI, 2025, DOI 10.24432/C5FC8R, CC BY 4.0). La source mesure des zones, pas des foyers : la répartition
entre foyers reste simulée. Détails : `sim/donnees/SOURCE.md`.

## Journal scellé

Chaque ligne contient l'empreinte de la précédente, et un sceau HMAC fixe la longueur du journal : supprimer
les dernières lignes est détecté. Si un attaquant remplace le journal **et** son sceau par d'anciennes copies,
seul un reçu conservé ailleurs le révèle (`GET /api/journal/recu`, puis `POST /api/journal/verifier-recu`).

## Limites assumées

Architecture réelle de la STEG non publique : le démonstrateur repose sur une architecture
générique à valider. Les seuils statistiques devront être recalibrés sur des données réelles.
Le bilan d'énergie suppose une topologie transformateur et compteurs connue.
