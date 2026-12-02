from pathlib import Path

import pytest

from detect import detect


def make(root: Path, *files: str) -> Path:
    for name in files:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("")
    return root


def test_python(tmp_path):
    assert detect(make(tmp_path, "requirements.txt", "app/main.py")) == "python"


def test_dbt(tmp_path):
    assert detect(make(tmp_path, "dbt_project.yml", "requirements.txt")) == "dbt"


def test_notebook(tmp_path):
    assert detect(make(tmp_path, "main.ipynb")) == "notebook"


def test_requirements_seul_ne_suffit_pas(tmp_path):
    with pytest.raises(ValueError, match="aucun type"):
        detect(make(tmp_path, "requirements.txt"))


def test_deux_types_message_explicite(tmp_path):
    root = make(tmp_path, "dbt_project.yml", "requirements.txt", "app/main.py")
    with pytest.raises(ValueError, match=r"2 types détectés \(dbt, python\)"):
        detect(root)
