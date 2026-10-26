# Cible B : filtres du kanban

Date : 26/10/2026. Base `national_x10` (200 000 intervenants, 150 000 projets, 50 000 clients, 1,5 million de tâches). Objectif de la cible B : **~300 req/s** (voir `HYPOTHESES.md`).

## Résumé

| | Avant | Après |
|---|---|---|
| Débit, 1 worker (actions/s) | 48 – 54 | **170 – 180** (×3,3) |
| Débit, 4 workers (req/s) | non mesuré avec ce scénario | **365 – 376** ✅ cible B |
| Filtre du kanban sur une personne (CPU) | 577 ms | **6 ms** (÷ 90) |
| Pire cas de la stratégie (60 recherches, base ×100) | 4 s perdues | **0,6 ms perdues** |
| Petites bases (`ecole`, 1 worker) | 331 – 335 actions/s | **367 – 378 actions/s** (+11 %) |

Trois changements :
1. Le **seuil** qui sépare les recherches « rares » des « fréquentes » est **calculé** à partir de la taille des colonnes. Il n'est pas réglé à la main.
2. Une **stratégie adaptative** : selon ce seuil, SQLite part des noms trouvés (2 nouveaux index) ou parcourt la colonne par échéance.
3. **Les 3 colonnes en une seule requête** au lieu de 3.

En route, un bug de déploiement a aussi été corrigé : gunicorn plantait au démarrage avec plusieurs workers.

## 1. Le problème

Le profil CPU sous charge (base ×10, 1 worker) plaçait `/taches` (filtres du kanban) en tête avec **44,6 % du CPU**, dont la majorité passée dans SQLite.

Une colonne filtrée exécute la requête « tâches de ce statut, de ces intervenants, triées par échéance, les 11 premières ». SQLite peut y répondre de deux façons, et il choisit toujours la même :

| Stratégie | Comment | Coût |
|---|---|---|
| **A** : parcourir la colonne | Index `(status, end_date)` : on lit la colonne dans l'ordre et on garde les tâches qui correspondent, jusqu'à 11 | ≈ 11 × N / c lignes lues (N tâches dans la colonne, dont c correspondent) |
| **D** : partir des noms | Index `(intervenant_id, status, end_date)` : on prend directement les tâches des intervenants trouvés, puis on les trie | ≈ c tâches ramassées et triées |

A est bon quand c est grand, D quand c est petit. Pour un intervenant précis, c vaut quelques tâches : A lit alors **tout le million de tâches « terminées »** (316 ms pour une colonne, ~580 ms pour les 3).

SQLite ne peut pas choisir lui-même, car il ignore combien de noms la recherche plein texte va renvoyer. On le force donc à prendre D en écrivant `+status` au lieu de `status` : le `+` ne change pas la valeur, mais il empêche SQLite d'utiliser l'index sur cette colonne.

## 2. Point 1 : le seuil

### Mesure (`seuil_strategie.py`)

On a chronométré A et D sur 60 cas (20 recherches × 3 colonnes), d'une personne jusqu'à 1 million de tâches candidates, pour les filtres intervenant, projet et client (y compris le plus gros client). **A et D renvoient exactement les mêmes tâches dans les 60 cas.**

Extrait, colonne « done » de la base ×10 :

| Tâches candidates | A | D | Meilleure |
|---|---|---|---|
| 4 (une personne) | 314 ms | 0,8 ms | D |
| 556 | 8,2 ms | 0,9 ms | D |
| 1 066 | 5,4 ms | 3,1 ms | D |
| 5 730 | 1,8 ms | 2,8 ms | A |
| 583 669 | 69 ms | 221 ms | A |
| 1 048 628 (2 lettres) | 62 ms | 336 ms | A |

### Un seuil calculé, pas réglé à la main

Un seuil fixe (2 000 au départ) ne vaut que pour la base où il a été mesuré. Avec le modèle de coût ci-dessus, les deux stratégies coûtent autant quand :

> c × (coût d'une tâche triée par D) = 11 × N / c × (coût d'une ligne lue par A)
> donc **seuil = √(11 × N × rapport)**, avec rapport = coût d'une ligne lue / coût d'une tâche triée

N est connu sans calcul grâce à la table `compteurs`. Le rapport compare deux opérations de SQLite de même nature : il ne dépend pas de la taille de la base. Le script le mesure : **0,53 sur ×10, 0,55 sur ×100**. Sur `national`, il vaut 1,27 : il y a trop peu de cas à fort volume pour bien l'estimer, mais la racine carrée amortit l'écart (un rapport 2 fois plus grand ne multiplie le seuil que par 1,4). L'application utilise **0,5**.

Le seuil grandit donc comme la racine de la taille de la colonne. Pour la colonne « done », il vaut 784 sur `national`, ~2 400 sur ×10 et ~7 800 sur ×100.

### Validation sur 3 tailles de base (rapport imposé à 0,5 environ)

| Règle | `national` | ×10 | ×100 |
|---|---|---|---|
| Toujours A (SQLite seul, avant) | 38 erreurs / 60, pire 32 ms | 31 erreurs, pire **326 ms** | 26 erreurs, pire **4 048 ms** |
| Toujours D | 22 erreurs, pire 28 ms | 29 erreurs, pire 287 ms | 34 erreurs, pire 3 247 ms |
| Seuil fixe 2 000 | 6 erreurs, pire 2,6 ms | 6 erreurs, pire 3,1 ms | 4 erreurs, pire 15 ms |
| **Seuil calculé** | **0 erreur** | **1 erreur, 0,6 ms** | **1 erreur, 0,6 ms** |

Les erreurs restantes tombent au voisinage du seuil, là où A et D coûtent presque pareil. Une erreur ne coûte que du temps, jamais un mauvais résultat.

## 3. Point 2 : la stratégie adaptative

### Code (`app.py`, `models.py`)
- **Deux index** sur `taches` : `(intervenant_id, status, end_date)` et `(projet_id, status, end_date)`. Le filtre client passe par les projets (`ix_projets_client_id`), puis par le second index. Ces index servent aussi à retrouver les tâches d'un intervenant ou d'un projet qu'on supprime.
- **`colonnes_ou_peu_de_taches`** : une seule requête SQL compte les noms trouvés et les tâches candidates de chaque colonne. Elle **arrête de compter au seuil**, ce qui prend au plus ~2,5 ms même pour une recherche de 111 000 noms. Sans cette limite, le comptage coûtait 70 ms.
- **La décision est prise colonne par colonne**, car un intervenant peut avoir 3 tâches en cours et 2 000 terminées.
- Si plusieurs filtres sont actifs, SQLite part du filtre rare. On retire l'index des autres avec `+`.

### Vérification
Un script compare l'application à la requête de référence sur 300 cas tirés au hasard : filtres combinés, recherches rares et très larges, 2 lettres, accents, pagination « afficher plus ». Résultat : **0 écart**.

### Mesures

Débit maximal sous charge : 1 worker gunicorn (2 threads), Locust sans pause, 8 utilisateurs, 60 s, 2 répétitions.

| | Actions/s |
|---|---|
| Avant | 48 – 54 |
| Après le point 2 | **168 – 174** |

Coût CPU d'une action, hors charge :

| Action | Avant | Après le point 2 |
|---|---|---|
| Filtre sur une personne (3 colonnes) | 577 ms | 8,4 ms |
| Filtre très large (111 000 intervenants) | 226 ms | 235 ms (inchangé, c'est voulu) |

> **Correction du scénario.** Dans le navigateur, un filtre envoie une requête par colonne, mais Locust n'en envoyait qu'une : les filtres étaient sous-représentés dans les mesures précédentes. Le point de départ a donc été remesuré avec 3 requêtes, d'où ~50 actions/s au lieu des ~100 req/s annoncés plus tôt. Pour comparer des versions qui n'envoient pas le même nombre de requêtes, on compte un filtre comme **une action**.

## 4. Point 3 : les 3 colonnes en une requête

- **`/taches` sans `statut`** renvoie les 3 colonnes en JSON (`{statut: HTML}`), via une seule requête SQL : un `UNION ALL` des 3 colonnes, chacune avec sa propre stratégie et son `LIMIT 11`. Ensuite, 3 requêtes chargent les projets, les clients et les intervenants.
- **`/taches?statut=…&offset=…`** reste pour « afficher plus ».
- Le **dashboard** charge ses 3 colonnes de la même façon : 5 requêtes SQL au lieu de 12.
- Le **navigateur** (`dashboard.html`) et **Locust** n'envoient plus qu'une requête par filtre.

Une variante avec une seule lecture et `ROW_NUMBER() OVER (PARTITION BY status)` a été écartée. Elle supprime l'arrêt précoce de la stratégie A, qui est indispensable pour les recherches fréquentes.

| Action (CPU, hors charge) | Point 2 | Point 3 |
|---|---|---|
| Filtre sur une personne | 8,4 ms | 4,5 ms (6,3 ms avec le seuil calculé, qui compte colonne par colonne) |
| Dashboard | 3,1 ms | 2,1 ms |

**Sous charge, le gain ne se voit pas** (165 – 174 actions/s, dans le bruit). Ces deux actions pèsent ~28 tirages sur 150 dans le scénario et ne coûtent déjà plus que quelques ms : l'économie représente environ 3 % du CPU total. C'est moins que l'écart entre deux répétitions.

## 5. Bug corrigé : démarrage avec plusieurs workers

Avec `gunicorn -w 2` ou plus, sur une base qui n'avait pas encore les nouveaux index, chaque worker les créait en même temps. Le second recevait `index already exists` et gunicorn s'arrêtait (« Worker failed to boot »). Les migrations du démarrage (FTS5, compteurs) avaient la même fragilité.

Correctif : la préparation de la base au démarrage est entourée d'un **verrou de fichier** (`instance/demarrage.lock`, via `fcntl`). Le premier worker prépare la base. Les suivants attendent leur tour, puis trouvent tout déjà fait. Sous Windows, où gunicorn n'existe pas, il n'y a pas de verrou.

Tests de démarrage avec 4 workers :
- sur la base ×10 : aucune erreur ;
- sur une base vide : compteurs exacts, sans doublon ; index FTS5 intègre (`integrity-check`).

## 6. Petites bases : pas de surcoût

Ancien code contre nouveau, coût CPU hors charge :

| Action | demo | ecole | regional |
|---|---|---|---|
| Dashboard | 2,43 → 1,59 ms | 2,99 → 2,02 ms | 2,97 → 2,00 ms |
| Filtre sur une personne | 1,81 → 1,45 ms | 3,41 → 2,86 ms | 8,91 → 4,80 ms |
| Filtre large | 1,54 → 1,23 ms | 3,90 → 3,20 ms | 5,70 → 5,98 ms |
| « Afficher plus » | 0,48 → 0,56 ms | 1,12 → 1,22 ms | 1,12 → 1,21 ms |
| Déplacer une tâche (écriture) | — | 0,57 → 0,53 ms | 0,54 → 0,52 ms |

Sous charge, sur `ecole` : **331 – 335 actions/s avant, 367 – 378 après**.

Il y a deux petits surcoûts :
- « Afficher plus », +0,1 ms : la colonne est lue en deux temps, identifiants puis tâches ;
- le filtre large en `regional`, +0,3 ms : le comptage préalable.

Les deux nouveaux index ne ralentissent pas les écritures de façon mesurable, même sur la base ×10 (0,6 ms par déplacement de tâche).

## 7. Cible B : plusieurs workers

Base ×10, version finale, Locust (2 processus) sur la même machine :

| Workers | req/s | Mesures |
|---|---|---|
| 1 | 170 – 180 | 2 |
| 2 | 226 et 289 | 2, voir la remarque ci-dessous |
| 4 | **365 et 376** | 2 (la 1ʳᵉ avec le seuil fixe) |

**Avec 4 workers, la cible B (300 req/s) est dépassée sur ce Mac.**

**Remarque sur les 2 workers :** les deux mesures s'écartent de 25 %, ce qui est trop pour un simple bruit de mesure. Cela reste à éclaircir, avec plus de répétitions ou en mesurant le CPU de Locust pendant le test.

**Réserves :**
- Ce sont des débits maximaux (`NOWAIT`, 8 utilisateurs par worker). Ils restent à valider par un vrai test de capacité : `capacite.py`, avec ~3 000 utilisateurs et des pauses.
- Locust partage le CPU avec le serveur.
- Le M4 n'a que 4 cœurs rapides : au-delà de 4 workers, on tombe sur les cœurs lents.

## 8. Ce qui reste, pour la suite

| Piste | Constat | Idée |
|---|---|---|
| Filtre très large (« prenom1 », 2 lettres) | ~230 ms de CPU pour les 3 colonnes. La liste des 111 000 identifiants est construite une fois **par colonne** | Construire cette liste une seule fois, ou limiter les filtres à 3 lettres |
| Suggestions de 2 lettres | Parcours de la colonne `recherche` (10,6 % du CPU dans le profil d'avant) | 3 lettres minimum, ou un index « commence par » |
| `/intervenant` | Le menu des 2 000 compétences, et le comptage du filtre par statut (10 % du CPU) | Champ de recherche pour les compétences |
| Données de test | 99,9 % des tâches générées n'ont pas d'échéance (`end_date` NULL). Le tri par échéance revient donc à un tri par identifiant | Générer des échéances dans `seed_volume.py`, puis remesurer |
| Profil CPU | Le profil sous charge date d'avant ces changements | Le refaire pour trouver le prochain bottleneck |

## 9. Reproduire

```bash
# Le seuil : chronos A / D, rapport de coût, erreurs de chaque règle (base inchangée : transaction annulée)
python test_load/seuil_strategie.py instance/database.db
python test_load/seuil_strategie.py instance/database.db --rapport 0.5   # vérifier la valeur de app.py

# Débit maximal sur une copie de la base ×10 (serveur sur un autre port que celui de développement)
gunicorn -w 1 --threads 2 -b 127.0.0.1:5130 app:app &
NOWAIT=1 locust -f test_load/locustfile.py --headless --processes 2 -H http://127.0.0.1:5130 \
       -u 8 -r 8 -t 60s --reset-stats --only-summary
```

Le premier démarrage sur une base existante crée les deux nouveaux index : environ 2,5 s pour 1,5 million de tâches.
