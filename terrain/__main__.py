"""Lancement : python -m terrain   (variable : SMS_PORT_TERRAIN, 8100 par défaut)."""
import os

import uvicorn

from shield.config import charger_configuration
from shield.terrain import cle_du_lien
from terrain import creer_terrain

if __name__ == "__main__":
    port = int(os.environ.get("SMS_PORT_TERRAIN", "8100"))
    app = creer_terrain(cle_du_lien(os.environ.get("SMS_DOSSIER_CLES", "data/cles")),
                        charger_configuration().simulation, lambda t: print(t, flush=True))
    print(f"Terrain simulé : 12 concentrateurs, à l'écoute sur http://127.0.0.1:{port}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
