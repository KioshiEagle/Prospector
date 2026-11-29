# Prospector

Plateforme web de gestion qui relie trois entités : les **clients** (entreprises), les **projets** (missions) et les **intervenants** (étudiants). Elle propose un algorithme de **matching Gale-Shapley** pour affecter les intervenants aux missions.

Projet de groupe réalisé dans le cadre du module **PPII** à TELECOM Nancy (octobre 2025 à janvier 2026). Après le rendu, j'ai poursuivi seul un travail de **montée en charge** : l'application tient une base environ 400 fois plus grosse avec un débit environ 20 fois plus élevé (voir [plus bas](#après-le-projet--montée-en-charge-travail-personnel)).

La version rendue à la fin du projet, sans ce travail, est conservée sous le tag [`v1.0-rendu`](../../tree/v1.0-rendu).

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
| Serveur | granian (WSGI) |
| Frontend | Jinja2, Bootstrap |
| Tests | pytest (tests unitaires de l'algorithme et tests fonctionnels de l'app), Locust (tests de charge) |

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

Mesures et explications : [test_load/JOURNAL.md](test_load/JOURNAL.md), étape 14.

Au premier lancement, la base SQLite est créée et remplie avec le jeu de données fictif de [init_bdd.sql](init_bdd.sql). Pour vous connecter, créez un compte depuis la page de connexion.

### Tests

```bash
pip install pytest
pytest
```

---

## Après le projet : montée en charge (travail personnel)

Travail réalisé **seul, après le rendu**, pour apprendre la méthode de montée en charge sur une application existante sans la réécrire : mesurer, trouver le goulot, corriger, remesurer.

| | Code rendu | Après le travail de performance |
|---|---|---|
| Base de test | 500 intervenants | 200 000 intervenants, 1,5 million de tâches |
| Débit maximal (1 worker, Mac M4) | ~14 req/s | **~290 req/s** |
| Coût moyen d'une requête | | 3,6 ms (p95 ≈ 27 ms) |
| Code de l'application | 4 110 lignes | 5 104 lignes (+24 %) |

Principaux leviers :
- **Serveur de production** (gunicorn puis granian) à la place du serveur de développement de Flask, mode debug désactivé.
- **Accès aux données** : pagination et filtres faits en SQL plutôt qu'en JavaScript, index choisis à partir des requêtes réelles, suppression des requêtes N+1 (`selectinload`), compteurs précalculés, passage des pages en lecture seule de l'ORM à **SQLAlchemy Core**. Les 45 pages comparées sont identiques au caractère près avant et après.
- **Outillage de mesure** maison dans [test_load/](test_load/) : scénario Locust, génération de données réalistes, coût par route (`cout_routes.py`), détection des N+1 et des index manquants.

À lire :
- [test_load/BILAN_BRANCHE_PERF.md](test_load/BILAN_BRANCHE_PERF.md) : bilan chiffré et répartition du code ajouté.
- [test_load/JOURNAL.md](test_load/JOURNAL.md) : journal de l'apprentissage, impasses comprises (PyPy plus lent, seuils faussés par des données synthétiques, etc.).

---

## Limites connues (audit de sécurité a posteriori)

J'ai relu le code ensuite avec un regard sécurité. Les failles de l'application rendue sont documentées ci-dessous **volontairement**, pour garder le travail étudiant d'origine lisible. Deux points critiques ont été corrigés pendant le travail de performance ; les autres restent ouverts. **Ne pas déployer cette application en l'état.**

| Gravité | Problème | Emplacement | Statut / correction attendue |
|---|---|---|---|
| Critique | **Interface Flask-Admin sans contrôle d'accès** : dans la version rendue, `/admin/user/` et `/admin/role/` étaient accessibles sans être connecté, ce qui permettait de modifier les rôles et de devenir admin | [models.py:245-260](models.py#L245-L260), [app.py:70](app.py#L70) | ✅ **Corrigé** : vues réservées aux admins connectés (`ReserveAuxAdmins`) |
| Critique | **Mode debug exposé sur le réseau** (`debug=True`, `host='0.0.0.0'`) : la console Werkzeug permettait l'exécution de code à distance | [app.py:1524](app.py#L1524) | ✅ **Corrigé** : debug piloté par `FLASK_DEBUG`, écoute sur `127.0.0.1`, granian en production |
| Élevée | **`SECRET_KEY` codée en dur et triviale** : les cookies de session peuvent être forgés | [app.py:42](app.py#L42) | Ouvert : clé aléatoire lue dans l'environnement, refus de démarrer sans elle |
| Élevée | **Upload sans `secure_filename`** : path traversal via le nom de fichier, aucune liste blanche d'extensions | [app.py:786](app.py#L786), [app.py:838](app.py#L838) | Ouvert : `werkzeug.utils.secure_filename`, extensions autorisées, nom généré, stockage hors de `static/` |
| Moyenne | **Inscription ouverte avec le rôle `member` par défaut**, alors que ce rôle a le CRUD complet sur toutes les données | [auth.py:84-112](auth.py#L84-L112) | Ouvert : inscription sur invitation ou validation par un admin, rôles plus fins |
| Moyenne | **CSRF désactivé** sur les imports CSV | [app.py:915](app.py#L915), [1123](app.py#L1123), [1449](app.py#L1449) | Ouvert : retirer `meta={"csrf": False}` et inclure le token dans les formulaires |
| Moyenne | **`OAUTHLIB_INSECURE_TRANSPORT` forcé** : OAuth accepté en HTTP clair | [app.py:48](app.py#L48), [auth.py:13](auth.py#L13) | Ouvert : à n'activer qu'en développement local |
| Faible | Mot de passe des comptes Google généré avec `random`, qui n'est pas cryptographique | [auth.py:36](auth.py#L36) | Ouvert : `secrets.token_urlsafe()` |
| Faible | Comptes de démonstration (admin compris) partageant le même hash de mot de passe | [init_bdd.sql:53-57](init_bdd.sql#L53-L57) | Ouvert : créer l'admin au premier lancement avec un mot de passe aléatoire affiché une fois |
| Faible | Route générique `/<page_name>` qui rend n'importe quel template, `KeyError` (500) si un rôle est inconnu | [app.py:1512-1518](app.py#L1512-L1518), [decorateurs.py:14-15](decorateurs.py#L14-L15) | Ouvert : routes explicites, gestion des rôles inconnus (le `print` de debug du décorateur est déjà retiré) |

Autres pistes d'amélioration relevées dans le [post-mortem](docs/PostMortem-2-1.pdf) : tests écrits plus tôt (TDD), branche `main` protégée et pull requests, notifications par e-mail, passage à PostgreSQL si la charge augmente.
