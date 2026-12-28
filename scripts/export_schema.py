"""Exporte le schéma JSON des événements (source des types TypeScript du tableau de bord)."""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from shield.events import Evenement, Mesure, Ordre  # noqa: E402

schema = Evenement.model_json_schema()
schema.setdefault("$defs", {})
for modele in (Ordre, Mesure):
    sous = modele.model_json_schema()
    schema["$defs"].update(sous.pop("$defs", {}))  # les références restent résolubles à la racine
    schema["$defs"][modele.__name__] = sous
chemin = pathlib.Path(__file__).resolve().parent.parent / "docs" / "schema-evenement.json"
chemin.write_text(json.dumps(schema, indent=2, ensure_ascii=False), encoding="utf-8")
print("Schéma écrit :", chemin)
