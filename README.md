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

## Démonstration

Quatre vues : réseau en direct, attaque en détail, architecture, gains et résultats.
Les approbations sont signées : le serveur affiche au démarrage le code de chaque approbateur,
à saisir dans le panneau « Ordres à approuver ».

Mesures : `.\.venv\Scripts\python.exe -m bench.campagnes` (écrit `bench/resultats.json`).

## Tests

```
.\.venv\Scripts\python.exe -m pytest -q
```

## Structure

- `sim/` : horloge virtuelle, topologie (1 000 compteurs), courbes de charge, transformateurs, réseau simulé.
- `control/` : centre de contrôle simulé, ordres légitimes signés.
- `shield/` : la passerelle. `auth` (niveau 1), `mass` (niveau 2), `quorum` (2 sur 3), `stat` (niveau 3), `decision` (automate), `keys`, `gateway`.
- `attacks/` : scénarios S1 à S6.
- `audit/` : journal chaîné par hachage, rapport d'incident pour l'ANCS.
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
