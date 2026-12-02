"""Valide le kraken.yml d'un dépôt de job contre schema/kraken.schema.json.

Usage : python validate_manifest.py <kraken.yml> [schema]
Code 0 si valide, code 1 avec la liste des erreurs sinon (gate bloquant en CI).
"""

import json
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from render_dag import _check_schedule

DEFAULT_SCHEMA = Path(__file__).resolve().parents[1] / "schema" / "kraken.schema.json"


def validate(manifest_path: Path, schema_path: Path = DEFAULT_SCHEMA) -> list[str]:
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    try:
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as err:
        return [f"YAML illisible : {err}"]
    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(manifest), key=lambda e: list(e.path))
    messages = [f"{'.'.join(map(str, e.path)) or '(racine)'} : {e.message}" for e in errors]
    # Le schéma ne vérifie que la forme du cron : on contrôle aussi les valeurs (minute 0-59…)
    # dès la PR, avec la même fonction que render_dag, pour ne rien découvrir au déploiement.
    if not messages and isinstance(manifest, dict):
        try:
            _check_schedule(manifest["schedule"])
        except ValueError as err:
            messages.append(f"schedule : {err}")
    return messages


def main() -> None:
    manifest_path = Path(sys.argv[1])
    schema_path = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_SCHEMA
    errors = validate(manifest_path, schema_path)
    if errors:
        print(f"kraken: manifeste invalide ({manifest_path})", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        sys.exit(1)
    print(f"kraken: manifeste valide ({manifest_path})")


if __name__ == "__main__":
    main()
