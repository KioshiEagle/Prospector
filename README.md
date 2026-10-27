# Prospector

Plateforme web de gestion qui relie trois entités : les **clients** (entreprises), les **projets** (missions) et les **intervenants** (étudiants). Elle propose un algorithme de **matching Gale-Shapley** pour affecter les intervenants aux missions.

Projet de groupe réalisé dans le cadre du module **PPII** à TELECOM Nancy (octobre 2025 à janvier 2026).

![Python](https://img.shields.io/badge/Python-3.12-blue) ![Flask](https://img.shields.io/badge/Flask-3.1-lightgrey) ![SQLite](https://img.shields.io/badge/SQLite-SQLAlchemy-003B57)

![Tableau de bord : Kanban des missions et compteurs](docs/captures/dashboard.png)

---

## Fonctionnalités

- **Clients** : CRM simplifié (fiche entreprise, contact, coordonnées GPS, historique des interactions), import et export CSV.
- **Projets & missions** : cycle de vie des missions (en attente, en cours, terminée), découpage en tâches assignables, Kanban, tableau de bord avec filtres, import et export CSV.
- **Intervenants** : profils (compétences avec niveau, portfolios, documents), import et export CSV.
- **Matching** : appariement stable intervenants ↔ projets par l'algorithme de Gale-Shapley ([algo.py](algo.py)), à partir des compétences requises et des compétences déclarées.
- **Recherche & filtres** transverses (compétence, statut, date).
- **Authentification** : e-mail et mot de passe (hash scrypt) ou Google OAuth, rôles `admin` / `member`.

### Aperçu

| Matching Gale-Shapley | Fiche projet |
|---|---|
| ![Résultat du matching intervenants ↔ projets](docs/captures/matching.png) | ![Fiche projet avec tâches et intervenants](docs/captures/projet.png) |

*Captures réalisées avec le jeu de données fictif fourni.*

## Stack

| Couche | Choix |
|---|---|
| Backend | Python, Flask, Flask-Login, Flask-WTF, Flask-Dance (Google OAuth) |
| Données | SQLite via Flask-SQLAlchemy, Flask-Migrate |
| Admin | Flask-Admin |
| Frontend | Jinja2, Bootstrap |
| Tests | pytest (tests unitaires de l'algorithme et tests fonctionnels de l'app) |

## Équipe

Organisation en pôles verticaux : chaque membre porte une fonctionnalité de la base de données à l'interface.

| Membre | Pôle |
|---|---|
| Samuel Berthoule | Socle commun, authentification Google OAuth, pôle Clients |
| **Jean-Charles Vente** | **Pôle Projets & Missions** : CRUD projets, tâches, jalons & Kanban, tableau de bord |
| Roman Radice | Pôle Intervenants & algorithme de matching |
| Marius Trioux | Fonctionnalités transverses : recherche et filtres |

La gestion de projet (comptes-rendus de réunion, Gantt, SWOT, Trello, rapport final, post-mortem) est dans [docs/](docs/).

---

## Installation

Prérequis : Python 3.12 (version testée) et pip.

```bash
git clone https://github.com/KioshiEagle/Prospector.git
cd Prospector
python3 -m venv venv
source venv/bin/activate          # Windows : venv\Scripts\activate
pip install -r requirements.txt
```

### Connexion Google (optionnel)

Les identifiants OAuth sont lus dans l'environnement. Sans eux, seule la connexion par e-mail et mot de passe fonctionne.

```bash
export GOOGLE_OAUTH_CLIENT_ID="votre-client-id.apps.googleusercontent.com"
export GOOGLE_OAUTH_CLIENT_SECRET="votre-client-secret"
```

### Lancement

```bash
python3 app.py
```

L'application est servie sur <http://localhost:5000>.

Cette commande lance le serveur de développement de Flask, à réserver au développement. Pour servir l'application sous charge, utilisez **granian** (installé avec `requirements.txt`) :

```bash
granian --interface wsgi --workers 1 --blocking-threads 2 --runtime-mode st --host 127.0.0.1 --port 5000 app:app
```

* `--interface wsgi` : Flask est une application WSGI ; l'enveloppe ASGI coûte 7 à 26 % de débit.
* `--workers` : un processus par cœur disponible (chacun a son propre GIL).
* `--blocking-threads 2` : 2 threads Python par processus ; davantage dégrade la latence (contention sur le GIL).
* `--runtime-mode st` : le réseau est géré par un runtime Rust à un seul thread, sans synchronisation entre threads. En WSGI, le mode `auto` choisirait `mt`, il faut donc le préciser.

Mesures et explications : `test_load/JOURNAL.md`, étape 14.

Au premier lancement, la base SQLite est créée et remplie avec le jeu de données fictif de [init_bdd.sql](init_bdd.sql). Pour vous connecter, créez un compte depuis la page de connexion.

### Tests

```bash
pip install pytest
pytest
```

---

## Limites connues (audit de sécurité a posteriori)

Le code est publié **tel qu'il a été rendu** à la fin du projet. Je l'ai relu ensuite avec un regard sécurité. Les points ci-dessous sont connus et documentés volontairement : ils ne sont pas corrigés pour garder le travail étudiant d'origine. **Ne pas déployer cette application en l'état.**

> **Sur la branche `perf`** (travail personnel postérieur au projet), les numéros de ligne ci-dessous renvoient à `main`. Sont déjà corrigés sur `perf` : l'accès à Flask-Admin (réservé aux admins connectés, voir `ReserveAuxAdmins` dans `models.py`), le mode debug (piloté par `FLASK_DEBUG`, écoute sur `127.0.0.1`) et le `print` de debug du décorateur. Les autres points restent ouverts.

| Gravité | Problème | Emplacement | Correction attendue |
|---|---|---|---|
| Critique | **Interface Flask-Admin sans contrôle d'accès** : `/admin/user/` et `/admin/role/` sont accessibles sans être connecté, ce qui permet de modifier les rôles et de devenir admin | [app.py:30-34](app.py#L30-L34), [models.py:214](models.py#L214) | `is_accessible()` / `inaccessible_callback()` sur les vues, `AdminIndexView` protégé |
| Critique | **Mode debug exposé sur le réseau** (`debug=True`, `host='0.0.0.0'`) : la console Werkzeug permet l'exécution de code à distance | [app.py:855](app.py#L855) | Debug piloté par variable d'environnement, écoute sur `127.0.0.1`, serveur WSGI (gunicorn) en production |
| Élevée | **`SECRET_KEY` codée en dur et triviale** : les cookies de session peuvent être forgés | [app.py:24](app.py#L24) | Clé aléatoire lue dans l'environnement, refus de démarrer sans elle |
| Élevée | **Upload sans `secure_filename`** : path traversal via le nom de fichier, aucune liste blanche d'extensions | [app.py:250](app.py#L250), [app.py:301](app.py#L301) | `werkzeug.utils.secure_filename`, extensions autorisées, nom généré, stockage hors de `static/` |
| Moyenne | **Inscription ouverte avec le rôle `member` par défaut**, alors que ce rôle a le CRUD complet sur toutes les données | [auth.py:85-112](auth.py#L85-L112) | Inscription sur invitation ou validation par un admin, rôles plus fins |
| Moyenne | **CSRF désactivé** sur les imports CSV | [app.py:367](app.py#L367), [541](app.py#L541), [783](app.py#L783) | Retirer `meta={'csrf': False}` et inclure le token dans les formulaires |
| Moyenne | **`OAUTHLIB_INSECURE_TRANSPORT` forcé** : OAuth accepté en HTTP clair | [app.py:28](app.py#L28), [auth.py:13](auth.py#L13) | À n'activer qu'en développement local |
| Faible | Mot de passe des comptes Google généré avec `random`, qui n'est pas cryptographique | [auth.py:36](auth.py#L36) | `secrets.token_urlsafe()` |
| Faible | Comptes de démonstration (admin compris) partageant le même hash de mot de passe | [init_bdd.sql:53-57](init_bdd.sql#L53-L57) | Créer l'admin au premier lancement avec un mot de passe aléatoire affiché une fois |
| Faible | Route générique `/<page_name>` qui rend n'importe quel template, `print` de debug dans le décorateur de rôle, `KeyError` (500) si un rôle est inconnu | [app.py:844-850](app.py#L844-L850), [decorateurs.py:14](decorateurs.py#L14) | Routes explicites, logging, gestion des rôles inconnus |

Autres pistes d'amélioration relevées dans le [post-mortem](docs/PostMortem-2-1.pdf) : tests écrits plus tôt (TDD), branche `main` protégée et pull requests, notifications par e-mail, passage à PostgreSQL si la charge augmente.
