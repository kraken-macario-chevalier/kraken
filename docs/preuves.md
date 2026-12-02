# Preuves d'exécution

Chaque run de CI publie ses rapports de tests en artefact, même quand les tests échouent.
Pour les voir : ouvrir le run, puis la section **Artifacts** en bas de la page.

## Jobs qui passent (CI verte, image publiée, DAG déployé)

| Dépôt | Run | Artefact | Contenu |
|---|---|---|---|
| `kraken-sample-python` | [run](https://github.com/kraken-macario-chevalier/kraken-sample-python/actions/runs/46896759095) | `test-report-python` | rapport JUnit XML de `pytest` |
| `kraken-sample-dbt` | [run](https://github.com/kraken-macario-chevalier/kraken-sample-dbt/actions/runs/46896778444) | `test-report-dbt` | `run_results.json` et `manifest.json` de `dbt build` |
| `kraken-sample-notebook` | [run](https://github.com/kraken-macario-chevalier/kraken-sample-notebook/actions/runs/46896796373) | `test-report-notebook` | notebook exécuté par `papermill` |

Les DAGs générés sont dans le dépôt [`deployments`](https://github.com/kraken-macario-chevalier/deployments/tree/main/dags).

## Variantes cassées (le pipeline s'arrête)

| Dépôt | Run | Étape en échec | Message |
|---|---|---|---|
| `kraken-sample-python-broken-test` | [run](https://github.com/kraken-macario-chevalier/kraken-sample-python-broken-test/actions/runs/46896814148) | `lint-test` | `1 failed, 4 passed` (rapport JUnit dans `test-report-python`) |
| `kraken-sample-python-broken-manifest` | [run](https://github.com/kraken-macario-chevalier/kraken-sample-python-broken-manifest/actions/runs/46896832306) | `detect` | `retries : 'deux' is not of type 'integer'` |
| `kraken-sample-two-types` | [run](https://github.com/kraken-macario-chevalier/kraken-sample-two-types/actions/runs/46896851575) | `detect` | `kraken: 2 types détectés (dbt, python)` |

Dans ces trois cas, `build-push` et `deploy` ne tournent pas : aucune image publiée, aucun DAG déployé.

Sur une pull request, ces mêmes échecs bloquent la fusion : les checks `kraken / detect`, `kraken / lint-test` et `kraken / build-push` sont obligatoires dans le ruleset `protection-main` de chaque dépôt.

## Plateforme `kraken`

| Run | Artefact | Contenu |
|---|---|---|
| [run](https://github.com/kraken-macario-chevalier/kraken/actions/runs/46895918725) | `test-report-kraken` | rapport JUnit des tests de `detect.py` et du manifeste |

> Les artefacts GitHub sont gardés 90 jours.
