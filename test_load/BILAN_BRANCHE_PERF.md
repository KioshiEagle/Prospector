# Bilan de la branche `perf` par rapport à `main`

Date : 27/10/2026. But du travail : apprendre à faire monter une application en charge (méthode, outils, leviers), sur un projet Flask existant, sans le réécrire.

## En bref

La branche a surtout **changé la façon dont l'application lit ses données**. Elle ne l'a ni réécrite ni seulement nettoyée :

- environ **1 150 lignes de code** ajoutées sont des changements de fonctionnement pour la performance ;
- environ 50 lignes corrigent des bugs ou des problèmes de sécurité trouvés en passant ;
- environ 40 lignes sont de l'infrastructure.

Le projet de base a peu bougé : environ **11 % du code d'origine** de `app.py` a été modifié ou supprimé. L'essentiel du changement consiste à **ajouter** du code autour de l'existant.

Avec **environ 24 % de code en plus**, l'application tient une base **environ 400 fois plus grosse** que la base de départ, avec un débit **environ 20 fois plus élevé**. La machine et la pile technique sont les mêmes.

## Taille du changement

| | `main` | `perf` | Écart |
|---|---|---|---|
| Code de l'application (Python, gabarits, JS) | 4 110 lignes | 5 104 lignes | **+24 %** |
| Fichiers de gabarits | 21 | 28 | +7 gabarits partiels |
| `static/js/script.js` | vide | 163 lignes | nouveau |
| Outils de test (`test_load/`, 24 fichiers) | 0 | 2 311 lignes | plus gros que tout le changement de l'application |

### Comment compter honnêtement

Le diff brut de `app.py` exagère beaucoup : +1 008 / −340 lignes. Deux éléments le gonflent :

1. **Le reformatage** (guillemets, appels découpés sur plusieurs lignes) représente environ 440 lignes de diff. Après avoir reformaté `main` et `perf` de la même façon (`ruff format`, compatible black), il reste +829 / −81.
2. **Les commentaires et docstrings** ajoutent environ 200 lignes, car chaque choix a été documenté.

En ne comptant que le **code** (sans commentaires, docstrings ni lignes vides) :

| Fichier | Lignes de code sur `main` | Lignes de code sur `perf` | Ajoutées | Supprimées ou modifiées |
|---|---|---|---|---|
| `app.py` | 711 | 1 257 | +627 | −81 |
| `models.py` | 192 | 249 | +62 | −5 |
| `forms.py` | 151 | 173 | +32 | −10 |

## Répartition du code ajouté (approximative)

Hors formatage et commentaires :

| Catégorie | Code ajouté | Code supprimé | Contenu |
|---|---|---|---|
| **Changement de fonctionnement pour la performance** | **~1 150** | **~500** | Voir le détail plus bas |
| Corrections de bugs et de sécurité faites en passant | ~50 | ~15 | Statut et compétences du formulaire de projet, accès à l'administration réservé aux administrateurs, `auth_role` manquants, `print` de débogage, ancienne route de la fiche client |
| Infrastructure et outillage dans l'application | ~40 | – | Verrou de démarrage pour plusieurs workers, profilage `?profile` en mode debug, `SQL_ECHO`, table des migrations |
| Refactorisation pure (formatage, imports) | – | – | Environ 440 lignes de diff, sans effet sur le comportement |

Les ~500 lignes supprimées sont surtout :
- **l'ancien filtrage en JavaScript** des 3 pages de liste : −290 lignes de gabarits ;
- l'ancien code ORM des pages en lecture seule.

## Détail des changements de fonctionnement

### Python (~620 lignes de code)

| Bloc | Lignes | Ce qui a changé |
|---|---|---|
| Kanban côté serveur | ~150 | `colonnes_kanban` : 10 tâches par colonne et bouton « Afficher plus ». Filtres faits en SQL, avec une stratégie adaptative et un seuil calculé (`seuil_strategie.py`). Les 3 colonnes sont lues en une seule requête |
| Listes paginées, puis SQLAlchemy Core | ~300 | `/intervenant`, `/projets`, `/client`, les listes de la fiche client, les fiches intervenant et projet, les exports CSV et les listes d'administration. Pages de 50 éléments, rendu partiel en JSON, et colonnes seules au lieu d'objets ORM (`PageDeLignes`, `rattacher`) |
| Recherche | ~120 | Index plein texte FTS5 en trigrammes, sans accents. Suggestions avec stratégie adaptative (`seuil_suggestions.py`). La recherche n'est faite qu'une fois par requête (`noms_trouves`, `liste_sql`). Plus la migration correspondante |
| Compteurs | ~35 | Tenus à jour par des déclencheurs SQL. Les statistiques et les totaux de pagination ne parcourent plus les tables |
| Index et réglages SQLite | ~40 | 9 index ajoutés au fil des mesures, mode WAL, colonnes de ville et de secteur déjà normalisées |
| Formulaires | ~35 | Client et intervenants choisis par suggestions, avec une validation en base. Liste des compétences lue en colonnes seules |

### Ce que l'utilisateur voit changer

Gabarits : +450 / −414 lignes. JavaScript : +163 lignes.

1. **Les listes sont paginées** (50 par page) et **filtrées côté serveur**. Avant, toute la table était envoyée au navigateur, puis filtrée en JavaScript.
2. **Le kanban du dashboard** affiche 10 tâches par colonne avec « Afficher plus ». Les tâches sont triées par échéance, et les filtres ignorent les accents et les majuscules.
3. **Des champs de recherche avec suggestions** remplacent les menus qui listaient toute la table (clients, projets, intervenants).
4. **Les menus des compétences sont filtrables** (Tom Select), et la liste n'est envoyée qu'une fois par page, en JSON.
5. **Les suggestions sont triées par ordre alphabétique**, sans tenir compte des accents : « Émilie » se range avec les E.
6. **Sur la fiche client**, les projets et les interactions sont paginés.

Les 7 gabarits partiels (`_lignes_*`, `_pagination`, `_taches`, `_client_*`) ont surtout été **extraits** des pages existantes. C'était nécessaire pour ne renvoyer que les lignes lors d'un changement de page ou de filtre.

### Invisible pour l'utilisateur, mais l'essentiel du gain

Les index, le mode WAL, les compteurs, les stratégies adaptatives, SQLAlchemy Core et les colonnes normalisées.

## Ce qui n'a pas changé

- **La pile technique** : Flask, SQLAlchemy, Jinja, WTForms et SQLite. Aucune nouvelle dépendance côté serveur, seulement Tom Select dans le navigateur.
- **Le modèle de données** : aucune table métier n'a été ajoutée. Seulement des colonnes de recherche, deux tables techniques (`compteurs`, `migrations`) et des index.
- **Les écritures et les formulaires** utilisent toujours l'ORM.
- **`/matching`** n'a pas été modifié, car il était exclu des tests de charge.

## Résultats mesurés au fil de la branche

Débit maximal estimé (méthode d'approximation : 8 utilisateurs sans pause), 1 worker gunicorn, Mac M4 :

| Étape | Débit, 1 worker |
|---|---|
| Base réaliste de départ (500 intervenants), code d'origine | ~14 req/s |
| Profil `national` (20 000 intervenants) : avant, puis après | 12 → ~300 req/s |
| Base ×10 réaliste (200 000 intervenants, 1,5 million de tâches), après tous les changements | **~290 req/s**, coût moyen de 3,6 ms par requête |

Dernière étape, mesurée et non estimée : le passage de l'ORM à SQLAlchemy Core.
- Coût par requête : 4,4 → 3,6 ms.
- Débit : 221 à 226 → 291 à 294 req/s.
- p95 : 36 à 37 → 27 à 28 ms.
- Les 45 pages comparées (27,8 Mo de HTML et de CSV) sont identiques au caractère près.

## Ce qu'on en retient

- **Le levier principal n'a été ni le langage ni le serveur, mais la manière d'accéder aux données.** Ne plus tout charger, paginer, indexer, compter à l'avance, et lire des colonnes plutôt que des objets.
- **Mesurer avant de conclure.** Plusieurs intuitions se sont révélées fausses une fois mesurées :
  - un seuil calibré sur des données synthétiques ne valait rien sur des données réalistes ;
  - le profileur surestimait le poids du code Python qui fait beaucoup d'appels de fonctions ;
  - PyPy était plus lent ;
  - changer de version de Python ne changeait rien.
- **Les données de test comptent autant que le code.** Des noms qui commencent tous pareil, ou une seule ville pour tous les clients, faussaient les mesures d'environ 25 %.
- **Un outil rapide et non déformant** (`cout_routes.py` : une minute, le vrai scénario, le coût réel de chaque route) a été plus utile que le profileur pour choisir quoi optimiser.

## Points restants

- La `SECRET_KEY` vaut toujours `"test"` dans le code, comme sur `main`. Il faut la passer par une variable d'environnement avant toute mise en ligne.
- `/matching`, les imports et les exports n'ont pas été mesurés au ×10. À cette taille, ce sont probablement les requêtes les plus lourdes.
- Dans le scénario Locust, le login est trop fréquent : une reconnexion toutes les 2,5 minutes environ au lieu d'une par jour.
