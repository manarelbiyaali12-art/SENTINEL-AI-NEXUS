# SENTINEL AI NEXUS 

Plateforme de recherche et de démonstration pour l’analyse du risque de fraude bancaire : API FastAPI, interface React/Vite et modèles de machine learning.
Ce n’est pas un système certifié pour la production.

## Fonctionnalités

- Prédiction de fraude unitaire, par lot et par fichier CSV
- Explication des décisions (SHAP), votes et arbres de la forêt aléatoire
- Gestion des alertes : assignation, notes, export CSV
- Analyse comportementale d’événements
- Tableaux de bord : synthèse, suivi (monitoring), profil des données, études
- Comparaison de modèles réentraînés, politique de seuil et coûts métier
- Authentification par comptes nominatifs avec code TOTP (MFA), rôles et journal d’audit

## Prérequis

| Usage | Outils |
|---|---|
| Lanceurs Windows | Windows x64, Python 3.13 |
| Linux / macOS | Python 3.13 |
| Connexion | Application d’authentification TOTP |
| Développement du frontend | Node.js 22 et npm |
| Conteneurs | Docker Desktop avec Docker Compose |

L’interface précompilée (`apps/web/dist`) est incluse : Node.js n’est pas nécessaire pour lancer l’application.

## Installation et lancement

### Windows

Double-cliquez sur `scripts/windows/01_LANCER.bat`. Au premier lancement, il crée `.venv_sentinel`, installe les dépendances de `windows.lock` (connexion Internet requise), propose de créer le compte administrateur puis ouvre le navigateur.

| Script (`scripts/windows/`) | Rôle |
|---|---|
| `01_LANCER.bat` | Installer et lancer |
| `02_AJOUTER_COMPTE.bat` | Ajouter un compte |
| `03_DEMO.bat` | Démonstration en console |
| `04_EVALUER.bat` | Évaluer sur `creditcard.csv` |
| `05_AUDIT_ML.bat` | Audit ML |
| `05_HTTPS_LOCAL.bat` | Lancer en HTTPS local |
| `06_TEST_CORRECTIF.bat` | Test ciblé |
| `07_DOCKER_LANCER.bat` | Migrer SQLite et lancer Docker |
| `08_DOCKER_ARRETER.bat` | Arrêter Docker |
| `09_ENTRAINER_NEURONES.bat` | Entraîner le réseau de neurones |
| `10_TEST_VALIDATION.bat` | Tests de validation |

### Linux / macOS

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m scripts.launch --banking
```

### Docker Compose (local)

Effectuez d’abord un lancement local et créez le compte administrateur, puis fermez le serveur et exécutez `scripts/windows/07_DOCKER_LANCER.bat`.
Ce script prépare les secrets (`.env.sentinel-docker`), migre la base SQLite vers PostgreSQL puis démarre les services.

- Application : http://127.0.0.1:8002/login
- pgAdmin : http://127.0.0.1:5052

`compose.production.yml` et `compose.replicas.yml` sont des modèles de déploiement non validés.

## Structure

```text
apps/api/          API FastAPI et données nécessaires à l’exécution
apps/web/          Frontend (sources et build précompilé)
ml/                Prétraitement, entraînement, évaluation, inférence
ml/datasets/       Données volumineuses (non versionnées)
models/            Modèles et empreintes SHA-256
reports/           Résultats d’évaluation utilisés par l’application et les tests
examples/          Fichiers CSV de démonstration
notebooks/         Exploration et expérimentation
scripts/           Utilitaires Python
scripts/windows/   Lanceurs Windows
infrastructure/    Dockerfile et configuration des serveurs
tests/             Tests automatisés
docs/              Liste des fichiers conservés et exclus
```

## Données

Le lancement et les prédictions ne nécessitent pas le jeu d’entraînement. Pour réentraîner ou auditer, voir [`ml/datasets/README.md`](ml/datasets/README.md).

## Tests

```bash
python -m pytest -q tests

cd apps/web
npm ci
npm test
```

## Limites connues

- `npm run build` échoue à la vérification TypeScript : variable `t` inutilisée dans `src/components/ui.tsx` (ligne 99). `npx vite build` réussit.
- Certains modèles candidats ont été enregistrés avec scikit-learn 1.8.0 alors que la version épinglée est 1.9.1 (avertissement au chargement).
- Le lancement Docker n’a pas été testé lors de la préparation de cette version.
- `scripts/restore_assets.py` dépend d’un kit privé non fourni.

## Sécurité

Ne versionnez jamais les clés (`.secret_key`, `.bank_secret_key`), les fichiers `.env` ni les bases de données. Les clés locales sont générées automatiquement.
Si vous avez déjà une base avec des comptes, conservez votre `.bank_secret_key` d’origine à la racine : sans elle, les codes MFA existants sont illisibles.

## Licence

Voir [`LICENSE`](LICENSE). Les jeux de données conservent leurs propres licences.
