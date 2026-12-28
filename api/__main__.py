"""Lancement : python -m api   (variables : SMS_PORT, SMS_CHEMIN_JOURNAL, SMS_MODE_DEMO)."""
import os

import uvicorn

from api.main import create_app
from shield.config import charger_configuration

if __name__ == "__main__":
    cfg = charger_configuration()
    app = create_app(cfg, chemin_journal=os.environ.get("SMS_CHEMIN_JOURNAL", "data/journal.jsonl"),
                     prechauffer=True)
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("SMS_PORT", "8000")))
