"""Lancement : python -m api   (variables : voir .env.example)."""
import json
import os
import secrets
from pathlib import Path

import uvicorn

from api.main import create_app
from shield.config import charger_configuration
from shield.keys import GestionnaireCles
from shield.terrain import LienTerrain, cle_du_lien


def ecrire_cles_operateur(cles: GestionnaireCles, zones, dossier: Path, operateur: str = "op-1") -> None:
    """Remet au poste de l'opérateur ses seules clés (démonstration : par un fichier local)."""
    dossier.mkdir(parents=True, exist_ok=True)
    contenu = {"operateur": operateur, "cles": {z: cles.cle_pour(operateur, z).hex() for z in zones}}
    (dossier / f"{operateur}.json").write_text(json.dumps(contenu), encoding="utf-8")


if __name__ == "__main__":
    cfg = charger_configuration()
    dossier = Path(os.environ.get("SMS_DOSSIER_CLES", "data/cles"))
    hexa = os.environ.get("SMS_CLE_MAITRE", "").strip()
    cle_maitre = bytes.fromhex(hexa) if hexa else secrets.token_bytes(32)
    url = os.environ.get("SMS_TERRAIN_URL", "").strip()
    app = create_app(cfg, chemin_journal=os.environ.get("SMS_CHEMIN_JOURNAL", "data/journal.jsonl"),
                     cle_maitre=cle_maitre, prechauffer=True,
                     lien=LienTerrain(url, cle_du_lien(dossier)) if url else None)
    ecrire_cles_operateur(GestionnaireCles(cle_maitre), app.state.ctx.systeme.topologie.zones, dossier)
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("SMS_PORT", "8000")))
