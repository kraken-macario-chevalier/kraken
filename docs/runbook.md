# Runbook Kraken

Les opérations courantes, pas à pas.

## Lancer Airflow

Sur la machine qui fait tourner Airflow (Docker Desktop lancé) :

```bash
cd kraken/airflow
docker compose up -d --build
```

- Interface : http://localhost:8080 (pas de mot de passe en local).
- Les DAGs apparaissent environ 1 minute après le démarrage : git-sync doit d'abord récupérer `deployments`.
- Un DAG arrive en pause : on l'active dans l'interface, puis on peut le lancer à la main (bouton *Trigger*).

Pour arrêter sans perdre l'historique des runs :

```bash
docker compose stop
```

> Ne pas utiliser `docker compose down` : il supprime le conteneur Airflow, et avec lui l'historique des runs.

## Déployer un changement

Exemple : changer l'heure d'un job.

1. Dans le dépôt du job, partir de `main` à jour et créer une branche :
   ```bash
   git switch main && git pull
   git switch -c changement-horaire
   ```
2. Modifier `kraken.yml` (par exemple `schedule: "30 6 * * *"`), puis committer et pousser :
   ```bash
   git commit -am "kraken.yml : job à 6h30"
   git push -u origin changement-horaire
   ```
3. Ouvrir la pull request. La CI tourne : `detect`, `lint-test`, `build-push` doivent être verts.
4. L'autre membre relit et approuve, puis on fusionne.
5. Sur `main`, la CI publie l'image et pousse le nouveau DAG dans `deployments` (commit `deploy <job> <sha>` de `kraken-bot`).
6. Environ 1 minute plus tard, Airflow affiche le nouveau planning et le nouveau tag `commit:<sha>`.

Rien d'autre à faire : aucune commande sur Airflow, aucune modification de `deployments`.

## Revenir en arrière (rollback)

On revient en arrière **dans le dépôt du job**, avec `git revert`, par une pull request.

1. Trouver le commit à annuler :
   ```bash
   git switch main && git pull
   git log --oneline -5
   ```
   Si la PR a été fusionnée par un commit de merge, prendre le commit du changement lui-même, pas le merge.
2. Créer une branche et annuler ce commit :
   ```bash
   git switch -c rollback-horaire
   git revert --no-edit <sha du commit>
   git push -u origin rollback-horaire
   ```
3. Ouvrir la PR, la faire approuver, la fusionner.
4. La CI reconstruit l'image (nouveau SHA) et redéploie le DAG avec l'ancienne configuration.
5. Vérifier dans `deployments` le nouveau commit `deploy …`, puis dans Airflow que le planning est revenu.

> Un `git revert` fait directement dans `deployments` ne sert à rien : il serait écrasé au prochain déploiement, car le DAG est regénéré à partir du `kraken.yml` du job.

## Ajouter un nouveau job

1. **Créer le dépôt** dans l'organisation `kraken-macario-chevalier`, en public.
2. **Ajouter le code du job**, avec les fichiers d'un des trois types (voir [architecture](architecture.md#détection-du-type)). Les dépendances de test vont dans `requirements-dev.txt`.
3. **Ajouter `.github/workflows/ci.yml`**, copié d'un dépôt existant (par exemple `kraken-sample-python`).
4. **Ajouter `kraken.yml`** à la racine pour que le job soit planifié. Sans lui, la CI teste et construit, mais ne déploie pas.
5. **Donner au job la clé de déploiement :**
   ```bash
   ssh-keygen -t ed25519 -N "" -C kraken-deploy-<job> -f ~/kraken-deploy-<job>
   ```
   - Dans `deployments` : *Settings → Deploy keys → Add deploy key*, coller `~/kraken-deploy-<job>.pub`, cocher **Allow write access**.
   - Dans le dépôt du job : *Settings → Secrets and variables → Actions*, créer le secret `KRAKEN_DEPLOY_KEY` avec le contenu complet de `~/kraken-deploy-<job>` (lignes `BEGIN` et `END` comprises).
   - Supprimer la clé locale : `rm ~/kraken-deploy-<job> ~/kraken-deploy-<job>.pub`.
6. **Protéger `main`** : *Settings → Rules → Rulesets*, même règle que les autres dépôts (`protection-main` : PR, 1 approbation, checks `kraken / detect`, `kraken / lint-test`, `kraken / build-push`, aucune exception).
7. **Pousser sur `main`** (le premier commit, avant la protection, ou par PR ensuite). Le DAG `<job>` apparaît dans `deployments`, puis dans Airflow.
8. **Rendre l'image publique** au premier push : sur GitHub, *Packages → <job> → Package settings → Change visibility → Public*. Sinon Airflow ne peut pas la télécharger sans `docker login`.

## Que faire si…

| Message | Cause | Solution |
|---|---|---|
| `kraken: 2 types détectés (…)` | Le dépôt correspond à plusieurs types | Garder les fichiers d'un seul type à la racine |
| `kraken: aucun type détecté` | Aucun fichier attendu à la racine | Ajouter `dbt_project.yml`, `main.ipynb` ou `requirements.txt` + `app/main.py` |
| `kraken: manifeste invalide` | `kraken.yml` ne respecte pas le schéma | Corriger les champs listés dans le message |
| `lint-test` rouge | Lint ou tests en échec | Ouvrir l'artefact `test-report-<type>` du run, corriger, repousser |
| `le Dockerfile doit commencer par FROM …` | Le `Dockerfile` du job ne part pas de l'image de base Kraken | Commencer par `FROM ghcr.io/kraken-macario-chevalier/kraken-<type>` |
| `Permission denied (publickey)` dans `deploy` | Secret `KRAKEN_DEPLOY_KEY` absent ou mal copié | Refaire l'étape 5 de « Ajouter un nouveau job » |
| `Échec du push vers deployments après 3 essais` | Beaucoup de déploiements en même temps | Relancer le dernier run de `main` |
| Le DAG n'apparaît pas dans Airflow | git-sync arrêté, ou DAG en erreur d'import | `docker compose ps`, puis `docker compose logs git-sync` ; voir aussi l'onglet *Import errors* d'Airflow |
| Le run échoue : `no matching manifest` | Image construite avec une attestation | Vérifier `provenance: false` dans `build-push` |
