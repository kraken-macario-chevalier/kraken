"""Détecte le type d'un dépôt de job Kraken à partir des fichiers à sa racine.

Usage : python detect.py [dossier]   (affiche le type, code 0)
Si aucun type ou plusieurs types correspondent : message explicite sur stderr, code 1.
"""

import sys
from pathlib import Path

# Une règle par type, évaluée à la racine du dépôt (voir le sujet, page « Détection »).
RULES = {
    "dbt": lambda root: (root / "dbt_project.yml").is_file(),
    "notebook": lambda root: (root / "main.ipynb").is_file(),
    "python": lambda root: (root / "requirements.txt").is_file()
    and (root / "app" / "main.py").is_file(),
}


def detect(root: Path) -> str:
    found = [name for name, rule in RULES.items() if rule(root)]
    if len(found) == 1:
        return found[0]
    if not found:
        raise ValueError(
            "kraken: aucun type détecté — attendu : dbt_project.yml (dbt), "
            "main.ipynb (notebook) ou requirements.txt + app/main.py (python)."
        )
    raise ValueError(
        f"kraken: {len(found)} types détectés ({', '.join(sorted(found))}) — "
        "un dépôt doit correspondre à exactement un type."
    )


def main() -> None:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    try:
        print(detect(root))
    except ValueError as err:
        print(err, file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
