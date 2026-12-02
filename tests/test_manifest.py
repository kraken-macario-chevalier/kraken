from pathlib import Path

from render_dag import render
from validate_manifest import validate

SHA = "0123456789abcdef0123456789abcdef01234567"
IMAGE = f"ghcr.io/kraken-macario-chevalier/job-python:{SHA}"


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "kraken.yml"
    path.write_text(text)
    return path


def test_manifeste_minimal_valide(tmp_path):
    assert validate(write(tmp_path, 'schedule: "0 6 * * *"\n')) == []


def test_schedule_obligatoire(tmp_path):
    assert validate(write(tmp_path, "retries: 2\n"))


def test_retries_doit_etre_entier(tmp_path):
    assert validate(write(tmp_path, 'schedule: "@daily"\nretries: deux\n'))


def test_champ_inconnu_refuse(tmp_path):
    assert validate(write(tmp_path, 'schedule: "@daily"\nretry: 2\n'))


def test_dag_reprend_le_manifeste():
    manifest = {
        "schedule": "0 6 * * *",
        "retries": 2,
        "timeout_minutes": 30,
        "env": {"SOURCE_URL": "data/stations.csv"},
    }
    code = render(manifest, "job-python", IMAGE, SHA)
    assert "schedule='0 6 * * *'" in code
    assert '"retries": 2' in code
    assert "timedelta(minutes=30)" in code
    assert f"commit:{SHA}" in code
    assert "'SOURCE_URL': 'data/stations.csv'" in code
    compile(code, "dag.py", "exec")


def test_cron_hors_bornes_refuse_des_la_pr(tmp_path):
    errors = validate(write(tmp_path, 'schedule: "99 6 * * *"\n'))
    assert errors and "schedule" in errors[0]


def test_pas_de_maximum_hors_sujet(tmp_path):
    manifest = 'schedule: "0 6 * * *"\nretries: 50\ntimeout_minutes: 5000\n'
    assert validate(write(tmp_path, manifest)) == []


def test_delai_nul_refuse(tmp_path):
    assert validate(write(tmp_path, 'schedule: "@daily"\nretry_delay_minutes: 0\n'))


def test_entier_flottant_refuse_comme_au_deploiement(tmp_path):
    assert validate(write(tmp_path, 'schedule: "@daily"\nretries: 2.0\n'))


def test_cle_env_non_chaine_refusee(tmp_path):
    assert validate(write(tmp_path, 'schedule: "@daily"\nenv:\n  1: "x"\n'))
