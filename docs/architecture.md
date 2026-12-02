# Architecture de Kraken

## Schéma

```mermaid
flowchart LR
    A[Dépôt de job<br/>push sur main] --> B[CI Kraken<br/>workflow réutilisable]
    B --> C[detect<br/>type + manifeste]
    C --> D[lint-test]
    D --> E[build-push]
    E --> F[(GHCR<br/>image :sha)]
    E --> G[deploy<br/>render_dag.py]
    G -->|deploy key| H[(dépôt deployments<br/>dags/)]
    H -->|git-sync, 30 s| I[Airflow]
    F -->|docker pull| I
    I --> J[Conteneur du job<br/>DockerOperator]
```

En une ligne : `push sur main → CI → image dans GHCR → DAG dans deployments → git-sync → Airflow lance l'image`.

La CI ne se connecte jamais à Airflow : c'est Airflow qui vient chercher les DAGs (mode pull, GitOps).

## Les dépôts

| Dépôt | Contenu | Qui écrit sur `main` |
|---|---|---|
| `kraken` | La plateforme : images, workflow réutilisable, scripts, Airflow, docs | Les membres, par PR relue |
| `deployments` | Uniquement les DAGs générés (`dags/<job>.py`) | Seulement la CI (deploy key) |
| `kraken-sample-*`, `job-*` | Un job data chacun, avec son `ci.yml` et son `kraken.yml` | Les membres, par PR relue |

Contenu de `kraken` :

```
images/<type>/Dockerfile.standalone   image d'un job sans Dockerfile
images/<type>/Dockerfile.base         image de base (ONBUILD), publiée sur GHCR
.github/workflows/kraken.yml          workflow réutilisable appelé par les jobs
.github/workflows/images.yml          CI de kraken : tests des scripts + images de base
scripts/detect.py                     détection du type de job
scripts/validate_manifest.py          validation de kraken.yml avec le schéma
scripts/render_dag.py                 kraken.yml → DAG Airflow
schema/kraken.schema.json             schéma JSON du manifeste
airflow/docker-compose.yml            Airflow + git-sync du dépôt deployments
```

## Détection du type

`scripts/detect.py` regarde la racine du dépôt de job :

| Type | Règle | Exécution |
|---|---|---|
| `dbt` | `dbt_project.yml` | `dbt build` (DuckDB) |
| `notebook` | `main.ipynb` | `papermill`, le notebook exécuté est gardé |
| `python` | `requirements.txt` **et** `app/main.py` | `python -m app.main` |

Il faut exactement un type. Sinon le pipeline s'arrête dès l'étape `detect`, avec un message qui liste ce qui a été trouvé, par exemple :

```
kraken: 2 types détectés (dbt, python) — un dépôt doit correspondre à exactement un type.
```

## Étapes du pipeline

Le workflow `kraken.yml` enchaîne 4 jobs. Si un job échoue, les suivants ne tournent pas : pas d'image publiée, pas de déploiement.

| Job | Ce qu'il fait |
|---|---|
| `detect` | Détecte le type. Valide `kraken.yml` avec `schema/kraken.schema.json` (s'il existe). |
| `lint-test` | Lint et tests selon le type (tableau ci-dessous). Publie les rapports en artefact `test-report-<type>`, même en cas d'échec. |
| `build-push` | Construit l'image : avec le `Dockerfile` du job s'il en a un (il doit partir de `ghcr.io/kraken-macario-chevalier/kraken-<type>`), sinon avec `images/<type>/Dockerfile.standalone`. Sur `main`, pousse l'image sur GHCR. |
| `deploy` | Sur `main` seulement, et seulement si le job a un `kraken.yml` : génère le DAG et le pousse dans `deployments`. |

Lint et tests par type :

| Type | Lint | Tests | Artefact |
|---|---|---|---|
| python | `ruff check .` | `pytest` | `junit.xml` |
| dbt | `sqlfluff lint` | `dbt build` (run + test) | `run_results.json`, `manifest.json` |
| notebook | `nbqa ruff main.ipynb` | exécution `papermill` | `main.executed.ipynb` |

Image publiée :
- Nom : `ghcr.io/kraken-macario-chevalier/<dépôt-job>:<sha du commit>`.
- Labels OCI : `org.opencontainers.image.revision` (le commit) et `org.opencontainers.image.source` (le dépôt).
- Jamais de tag `latest` pour un job.

## Déclencheurs

Chaque dépôt de job appelle la CI avec un `ci.yml` minimal :

```yaml
name: kraken
on:
  push:
    branches: [main]
  pull_request:
permissions:
  contents: read
  packages: write
jobs:
  kraken:
    uses: kraken-macario-chevalier/kraken/.github/workflows/kraken.yml@main
    secrets:
      KRAKEN_DEPLOY_KEY: ${{ secrets.KRAKEN_DEPLOY_KEY }}
```

| Événement | detect | lint-test | build | push GHCR | deploy |
|---|---|---|---|---|---|
| Pull request | oui | oui | oui | non | non |
| Push sur `main` | oui | oui | oui | oui | oui, si `kraken.yml` existe |

Sur `kraken` lui-même, `images.yml` tourne à chaque PR et à chaque push sur `main` : il teste les scripts, puis construit les images de base. Sur `main`, il les publie (`ghcr.io/kraken-macario-chevalier/kraken-python`, `kraken-dbt`, `kraken-notebook`).

## Le manifeste `kraken.yml`

Placé à la racine du dépôt de job, il dit quand et comment lancer le job.

```yaml
schedule: "0 6 * * *"     # obligatoire : cron à 5 champs ou preset (@daily…)
retries: 2                # optionnel, défaut 0
retry_delay_minutes: 5    # optionnel, défaut 5
timeout_minutes: 30       # optionnel, défaut 60
env:                      # optionnel, valeurs NON secrètes
  SOURCE_URL: "https://…"
```

| Champ | Type | Défaut | Dans le DAG |
|---|---|---|---|
| `schedule` | texte (cron) | obligatoire | `schedule` |
| `retries` | entier ≥ 0 | 0 | `retries` |
| `retry_delay_minutes` | entier > 0 | 5 | `retry_delay` |
| `timeout_minutes` | entier > 0 | 60 | `execution_timeout` |
| `env` | dictionnaire texte → texte | `{}` | `environment` du conteneur |

Un champ inconnu ou une valeur invalide fait échouer `detect`, donc la PR ne peut pas être fusionnée.
Les secrets ne vont jamais dans le manifeste : ils vont dans les Connections ou Variables d'Airflow.

## Le DAG généré

`render_dag.py` écrit `deployments/dags/<dépôt-job>.py`, avec une seule tâche `DockerOperator` :

- l'image est épinglée par le SHA du commit (`…/<dépôt-job>:<sha>`) ;
- le commit source est dans les tags du DAG (`commit:<sha>`), visible dans Airflow ;
- `catchup=False` : Airflow ne rattrape pas les exécutions passées.

## Airflow

`airflow/docker-compose.yml` lance deux conteneurs :

- **git-sync** récupère le dépôt `deployments` toutes les 30 secondes ;
- **airflow** (mode standalone) lit les DAGs dans ce dossier, en lecture seule, et lance les jobs avec le socket Docker de la machine (`/var/run/docker.sock`).

L'image d'Airflow ajoute le provider `apache-airflow-providers-docker`, qui apporte le `DockerOperator`.
