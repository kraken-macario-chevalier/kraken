# Stratégie CI/CD de Kraken

Kraken prend un dépôt de job data (python, dbt ou notebook), le teste, construit son image et le planifie dans Airflow.
Le but : aucun geste manuel entre un commit sur `main` et l'exécution planifiée du job.

Ce document explique nos deux choix d'outils (la CI et l'orchestrateur) et notre façon de travailler à deux.

## Critères de comparaison

On compare les outils sur deux critères principaux, plus le coût :

- **Efficacité** : temps pour mettre l'outil en route, durée d'un pipeline, nombre d'étapes manuelles restantes.
- **Maintenabilité** : est-ce qu'on corrige un problème à un seul endroit ? La configuration est-elle lisible et versionnée dans Git ? Faut-il maintenir un serveur ?
- **Coût** : gratuit ou non pour des dépôts publics.

## Outil de CI : GitHub Actions

| | GitHub Actions (choisi) | GitLab CI | Jenkins |
|---|---|---|---|
| Mise en route | Rien à installer : les dépôts sont déjà sur GitHub | Il faudrait migrer tous les dépôts sur GitLab | Un serveur à installer, sécuriser et mettre à jour |
| Une CI pour tous les jobs | Oui : workflow réutilisable (`workflow_call`), un seul fichier dans `kraken` | Oui : `include` de templates | Oui, avec des « shared libraries » en Groovy |
| Registre d'images | GHCR intégré, connexion avec le `GITHUB_TOKEN` | Registre GitLab intégré | Registre externe à brancher |
| Protection de `main` | Rulesets : PR, relecture, checks obligatoires | Branches protégées, équivalent | Dépend de l'hébergeur Git |
| Coût | Gratuit pour des dépôts publics | Offre gratuite, minutes limitées | Gratuit, mais il faut payer et gérer la machine |

**Efficacité.** Un pipeline complet (détection, lint, tests, build, push, déploiement) dure environ 2 min 30 sur nos dépôts d'exemple, en dessous de l'objectif de 3 min. Le cache pip et le cache Docker (`type=gha`) évitent de tout réinstaller à chaque run.

**Maintenabilité.** Toute la logique est dans `kraken/.github/workflows/kraken.yml`. Un dépôt de job ne contient qu'un appel de 10 lignes (`ci.yml`). Quand on corrige la CI, tous les jobs en profitent au run suivant, sans toucher à leurs dépôts.

**Pourquoi pas les autres ?** GitLab CI ferait aussi bien le travail, mais il faudrait tout migrer, sans gain réel. Jenkins demande un serveur à maintenir, ce qui va contre notre objectif de réduire le travail manuel.

## Orchestrateur : Apache Airflow

| | Airflow (choisi) | Dagster | cron sur une machine |
|---|---|---|---|
| Lancer une image Docker | `DockerOperator` (provider officiel) | Possible, avec une intégration à configurer | Script maison `docker run` |
| Retries, timeout | Natifs : `retries`, `retry_delay`, `execution_timeout` | Natifs | À coder soi-même |
| Interface, historique | Oui : runs, logs, état de chaque tâche | Oui, très complète | Non |
| Déploiement GitOps | Les DAGs sont des fichiers Python : git-sync suffit | Possible, mais pensé autour du code Python du projet | Fichier crontab à copier à la main |
| Connaissance de l'équipe | Vu en cours (Lab 3), très répandu | Nouveau modèle à apprendre (« assets ») | Connu, mais trop limité |

**Efficacité.** Un DAG Kraken est un petit fichier Python généré par `render_dag.py` à partir du `kraken.yml`. Airflow le relit tout seul grâce à git-sync, en moins d'une minute. Aucune connexion de la CI vers Airflow n'est nécessaire (mode pull).

**Maintenabilité.** Tous les DAGs ont la même forme : une seule tâche `DockerOperator`. Les paramètres du manifeste (`schedule`, `retries`, `retry_delay_minutes`, `timeout_minutes`, `env`) correspondent directement à des options d'Airflow, sans code spécifique.

**Pourquoi pas les autres ?** Dagster est un bon outil, mais son modèle centré sur les « assets » n'apporte rien pour lancer une image à heure fixe, et il aurait fallu l'apprendre. cron n'a ni retries, ni timeout, ni historique.

## Modèle de collaboration

Le projet est fait en binôme, dans l'organisation GitHub `kraken-macario-chevalier`.

**Rôles**
- **Jean** : plateforme `kraken` (détection, images, workflow réutilisable, rendu des DAGs, Airflow) et dépôts de jobs.
- **Pierre** : protections des dépôts, documentation (`docs/`), relecture des PR.
- Chacun relit les PR de l'autre.

**Flux de travail**
1. On part de `main` à jour (`git pull`) et on crée une branche.
2. On pousse la branche et on ouvre une pull request.
3. La CI tourne sur la PR : détection, validation du manifeste, lint, tests et build (sans push ni déploiement).
4. L'autre membre relit et approuve. GitHub interdit d'approuver sa propre PR.
5. La fusion n'est possible que si la CI est verte et la PR approuvée.
6. Sur `main`, la CI publie l'image et déploie le DAG dans `deployments`.

**Règles communes**
- `main` est protégée sur tous les dépôts : PR obligatoire, 1 approbation, CI verte, pas de force-push, aucune exception pour les administrateurs.
- `deployments` n'est jamais modifié à la main. Seule la clé de déploiement de la CI peut y pousser.
- Un retour en arrière se fait par `git revert` dans le dépôt du job, par PR (voir le [runbook](runbook.md)).

## Sources

- Documentation GitHub Actions, workflows réutilisables : https://docs.github.com/actions/using-workflows/reusing-workflows
- Documentation GitHub, rulesets : https://docs.github.com/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets
- Documentation GitLab CI/CD : https://docs.gitlab.com/ci/
- Documentation Jenkins, pipelines : https://www.jenkins.io/doc/book/pipeline/
- Documentation Apache Airflow, DockerOperator : https://airflow.apache.org/docs/apache-airflow-providers-docker/stable/
- Documentation Dagster : https://docs.dagster.io/
- git-sync : https://github.com/kubernetes/git-sync
