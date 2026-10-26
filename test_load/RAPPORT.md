# Rapport de tests de montée en charge

Date : 26/10/2026 · Outil : [Locust](https://locust.io) 2.46.6

## Résumé

| Situation | Utilisateurs simultanés supportés* |
|---|---|
| Base de démo (20 intervenants, 3 projets), 1 processus serveur | ~200 |
| Base réaliste (500 intervenants, 200 projets, 300 clients), 1 processus | **~25** |
| Base réaliste, 4 processus gunicorn | ~50 à 100 |

\* Utilisateurs qui naviguent avec 1 à 3 s de pause entre deux clics. On considère qu'une configuration tient la charge tant que 95 % des requêtes répondent en moins de ~1 s, sans erreurs en nombre.

L'application tient bien la charge avec peu de données. En revanche, **ses performances s'effondrent quand la base grossit**. La cause principale vient du code (requêtes SQL en N+1, algorithme de matching recalculé à chaque affichage, absence de pagination), pas du serveur.

## 1. Environnement et méthode

- **Machine :** MacBook Apple M4 (10 cœurs), Python 3.12. Le serveur et Locust tournent sur la même machine.
- **Base :** la base SQLite est initialisée par `init_bdd.sql`, plus 200 comptes de test (`seed_users.py`).
- **Scénario (`locustfile.py`) :** chaque utilisateur virtuel se connecte, puis enchaîne des pages avec les poids suivants :

  | Page | Poids |
  |---|---|
  | Dashboard `/` | 5 |
  | `/intervenant` | 3 |
  | `/projets` | 3 |
  | `/client` | 2 |
  | `/matching` | 1 |
  | Fiche intervenant | 1 |
  | Mise à jour d'une tâche (`POST /task/update`) | 1 |

- **Paliers :** chaque palier dure 45 s (`paliers.sh`).
- **Serveurs comparés :**
  - Le serveur de développement Flask, tel que lancé dans le README (`app.run`).
  - gunicorn avec 1 processus et 8 threads.
  - gunicorn avec 4 processus.
- **Test de volume :** la base est gonflée avec `seed_volume.py`. On mesure ensuite chaque page avec un seul utilisateur (`bench_volume.py`), en comptant les requêtes SQL exécutées.

Lecture des colonnes : **médiane** = temps typique ; **p95** = 95 % des requêtes ont répondu plus vite que cette valeur.

## 2. Charge avec la base de démo

### Avec pause entre les clics (gunicorn, 1 processus)

| Utilisateurs | Req/s | Médiane | p95 | p99 | Erreurs |
|---|---|---|---|---|---|
| 25 | 12,8 | 10 ms | 36 ms | 98 ms | 1 / 567 |
| 50 | 25,1 | 10 ms | 44 ms | 130 ms | 0 / 1 106 |
| 100 | 50,7 | 8 ms | 92 ms | 250 ms | 2 / 2 236 |
| 200 | 100,5 | 6 ms | 230 ms | 480 ms | 2 / 4 434 |
| 400 | 192,4 | 6 ms | 1 000 ms | 1 800 ms | 6 / 8 473 |

À 400 utilisateurs, c'est le **login** qui coûte le plus : 1,2 s en médiane. Le hachage du mot de passe (scrypt) demande environ 0,6 s de calcul par connexion. Les erreurs observées sont des connexions coupées par le serveur saturé (`ConnectionResetError`).

### Débit maximal (aucune pause)

| Serveur | 20 utilisateurs | 50 utilisateurs |
|---|---|---|
| Flask dev (README) | 246 req/s, p95 140 ms | 245 req/s, p95 320 ms |
| gunicorn, 1 processus | 263 req/s, p95 110 ms | 264 req/s, p95 230 ms |
| gunicorn, 4 processus | **564 req/s**, p95 130 ms | 364 req/s, p95 610 ms, **6 erreurs 500** |

Avec 4 processus, le débit double. Mais SQLite n'autorise qu'une écriture à la fois : sous forte concurrence, des requêtes échouent avec `sqlite3.OperationalError: database is locked`.

## 3. Impact du volume de données (1 utilisateur)

Chaque case donne le temps de réponse, puis le nombre de requêtes SQL exécutées.

| Page | 20 int. / 3 proj. | 200 / 50 | 500 / 200 | 1000 / 500 | 2000 / 1000 |
|---|---|---|---|---|---|
| `/` (dashboard) | 2 ms · 9 | 3 ms · 9 | 9 ms · 9 | 15 ms · 9 | 27 ms · 9 |
| `/intervenant` | 5 ms · 44 | 36 ms · 404 | 93 ms · 1 004 | 186 ms · 2 004 | 386 ms · **4 004** |
| `/projets` | 1 ms · 10 | – | 31 ms · 355 | – | 142 ms · 1 637 |
| `/client` | 1 ms · 3 | 2 ms · 3 | 5 ms · 3 | 7 ms · 3 | 14 ms · 3 |
| `/matching` | 3 ms · 30 | 44 ms · 296 | 282 ms · 855 | 1 167 ms · 1 821 | **4 453 ms** · 3 637 |

Taille du HTML renvoyé avec 2000 intervenants :
- `/intervenant` : 4,2 Mo.
- `/projets` : 1,5 Mo.
- `/matching` : 1,5 Mo.
- `/client` : 1 Mo.

Les cases « – » pour `/projets` correspondent à des mesures où la page plantait, à cause du bug décrit en section 5.

## 4. Charge avec une base réaliste (500 intervenants, 200 projets, 300 clients)

| Serveur | Utilisateurs | Req/s | Médiane | p95 | Erreurs |
|---|---|---|---|---|---|
| gunicorn, 1 processus | 10 | 4,9 | 39 ms | 310 ms | 0 |
| | 25 | 11,9 | 81 ms | 690 ms | 2 |
| | 50 | 13,2 | **1,8 s** | 2,9 s | 0 |
| | 100 | 13,8 | **5,2 s** | 7 s | 1 |
| gunicorn, 4 processus | 25 | 12,5 | 32 ms | 290 ms | 1 |
| | 50 | 25,1 | 30 ms | 300 ms | 0 |
| | 100 | 46,8 | 95 ms | 760 ms | 7 |

Avec un seul processus, le serveur plafonne à **environ 14 requêtes/s**. Au-delà d'environ 25 utilisateurs, les requêtes s'accumulent dans une file d'attente et les temps de réponse explosent.

## 5. Problèmes identifiés

### Performance, par ordre d'impact

1. **Requêtes N+1.** `/intervenant` exécute 2 requêtes SQL par intervenant : les compétences et les autres relations sont chargées une par une dans le template. Même problème sur `/projets` et `/matching`.
   - Correctif : charger les relations en une fois, par exemple `Intervenant.query.options(selectinload(Intervenant.competences)...)`.
2. **`/matching`.** Les scores sont recalculés pour chaque couple projet × intervenant, deux fois, à chaque affichage. Ensuite `Projet.query.get` et `Intervenant.query.get` sont appelés dans une boucle. La page met 4,4 s avec 2000 × 1000 lignes.
   - Correctif : précharger les relations, calculer chaque score une seule fois, garder le résultat en cache ou ne lancer le calcul que sur un bouton.
3. **Pas de pagination.** Toutes les listes renvoient toutes les lignes, ce qui produit plusieurs Mo de HTML. Le dashboard charge lui aussi tous les projets, intervenants et clients.
4. **SQLite** n'accepte qu'une écriture à la fois, d'où les erreurs « database is locked » avec plusieurs processus.
   - Correctif : activer le mode WAL (`PRAGMA journal_mode=WAL`) ou passer à PostgreSQL en production.
5. **Serveur de développement.** `app.run(debug=True)` n'est pas prévu pour la production. gunicorn avec plusieurs processus double le débit.
6. **Coût du login.** Le hachage scrypt prend environ 0,6 s de CPU par connexion. C'est normal pour la sécurité, mais il faut en tenir compte quand beaucoup d'utilisateurs se connectent en même temps.

### Bugs et points divers relevés pendant les tests

- **`/projets` plante (erreur 500) dès qu'un projet n'a pas de description.**
  - Cause : `p.description[:50]` dans `templates/projets.html` (ligne 135).
  - Comment ça arrive : le formulaire impose la description, mais l'import CSV `/projets/import` accepte un fichier sans cette colonne. La page plante alors pour tous les utilisateurs.
  - Correctif : `(p.description or '')[:50]`.
- **Debug oublié :** un `print(user_level)` dans `decorateurs.py` s'exécute à chaque requête.
- **Sécurité :** le `client_secret` Google OAuth et la `SECRET_KEY` (`'test'`) sont écrits en clair dans le code (`extensions.py`, `app.py`) et commités dans git. Il faut régénérer le secret Google et passer ces valeurs par des variables d'environnement.

## 6. Reproduire les tests

> Note : les résultats ci-dessus datent de la première version des scripts. Elle utilisait des répartitions uniformes, 1 à 3 s de pause et des fiches limitées aux 20 premiers intervenants. Les scripts actuels suivent les hypothèses de `HYPOTHESES.md`, donc les nouveaux chiffres ne seront pas directement comparables.

> ⚠️ Les scripts `seed_*.py` écrivent dans la vraie base (`instance/database.db`). Faites une copie du projet, ou sauvegardez la base avant de les lancer.
>
> ⚠️ La base est en mode WAL : elle est accompagnée de `database.db-wal` et `database.db-shm`. Pour restaurer une sauvegarde, **arrêtez d'abord le serveur**, puis supprimez ces deux fichiers en même temps que vous remplacez `database.db`. Un ancien fichier `-wal` appliqué à une autre base peut la corrompre.
> ```bash
> rm -f instance/database.db-wal instance/database.db-shm && cp instance/database.db.bak instance/database.db
> ```

Toutes les commandes se lancent depuis la racine du projet.

```bash
pip install -r requirements.txt -r test_load/requirements.txt

# 1. Comptes de test (200) et, si on veut, plus de données
python test_load/seed_users.py 200 --admins 2
python test_load/seed_volume.py ecole           # ou regional / national (voir HYPOTHESES.md)

# 2. Temps de chaque page avec un seul utilisateur
python test_load/bench_volume.py

# 3. Test de charge en paliers
gunicorn -w 1 --threads 8 -b 127.0.0.1:5055 app:app &
bash test_load/paliers.sh monlabel 5055 25 50 100 200
NOWAIT=1 bash test_load/paliers.sh max 5055 20 50   # débit maximal, sans pause

# Ou bien avec l'interface web de Locust (graphiques en direct sur http://localhost:8089)
locust -f test_load/locustfile.py -H http://127.0.0.1:5055
```

Les résultats bruts de Locust (`*_stats.csv`, `*_failures.csv`) sont rangés dans `test_load/resultats/`. Le nom de chaque fichier suit le format `<configuration>_<nb utilisateurs>` :

| Préfixe | Base | Serveur | Pause entre clics |
|---|---|---|---|
| `gunicorn1w8t_*` | démo | gunicorn, 1 processus, 8 threads | oui |
| `sat_*` | démo | selon le préfixe (`flaskdev`, `gunicorn1w`, `gunicorn4w`) | non |
| `vol500_1w_*` | 500 / 200 / 300 | gunicorn, 1 processus | oui |
| `vol500_4w_*` | 500 / 200 / 300 | gunicorn, 4 processus | oui |
