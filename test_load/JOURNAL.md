# Journal de montée en charge : Prospector

Ce journal retrace l'apprentissage de la montée en charge sur ce projet : ce qui a été essayé, mesuré et compris, impasses comprises. La première partie est chronologique, la seconde résume la méthode.

Les notes brutes, au fil de l'eau, sont dans `notes.md`. Les chiffres détaillés de la branche sont dans `BILAN_BRANCHE_PERF.md`.

---

## Avant de lire les chiffres

Les chiffres d'une étape ne se comparent qu'avec ceux de la **même ligne de conditions**. Au fil du projet, quatre choses ont changé :

| Élément | Valeurs prises au fil du projet |
|---|---|
| **Données** | `ecole` (500 intervenants), `regional`, `national` (20 000), ×10 (200 000), ×100. D'abord **synthétiques** (« Prenom123 », tous les clients à Nancy), puis **réalistes** à partir de l'étape 10 |
| **Serveur** | `python app.py`, puis gunicorn avec 8 threads, puis gunicorn avec 1 worker et 2 threads (la référence ensuite), puis plusieurs workers |
| **Scénario Locust** | Un filtre du kanban vaut 1 requête, puis 3 (comme le navigateur), puis 1 regroupée. Le login reste trop fréquent : une reconnexion toutes les ~2,5 minutes |
| **Méthode de mesure** | **Paliers** : vrais utilisateurs avec des pauses, on cherche où ça casse. **Approximation** : débit maximal avec 8 utilisateurs sans pause. **Coût par requête** : `cout_routes.py`, 1 utilisateur contre 1 thread, temps réel de chaque route |

Critères de réussite, depuis le début : p95 < 500 ms, p99 < 1 s, moins de 1 % d'erreurs.

---

## Partie 1 : journal

### 1. Le serveur

*Conditions : `ecole`, synthétique, paliers.*

| Changement | Capacité | Ce qu'on a compris |
|---|---|---|
| Point de départ : `python app.py` (serveur de développement) | ~125 utilisateurs, ~10 req/s | Le login (scrypt) et le matching dépassent 500 ms. Au-delà, tout s'emballe |
| Mode debug désactivé | ~150 utilisateurs, ~13 req/s | On retire un peu de travail inutile, le goulot reste le même |
| gunicorn, 8 threads | ~220 utilisateurs, ~20 req/s | Un vrai serveur divise par 2 le CPU par utilisateur. Mais vers ~225 utilisateurs, le CPU saute de 60 % à 200 % |
| granian, 8 threads (pour comparer) | ~215 utilisateurs | Équivalent : le serveur n'était pas la cause |
| gunicorn, **2 threads** | **~375 utilisateurs, ~40 req/s (×1,67)** | Le saut de CPU était du **temps système** passé à arbitrer le GIL entre 8 threads (`cpu.sh` sépare le CPU utilisateur du CPU système). Avec moins de threads, il y a moins de contention |

**Une hypothèse corrigée en route.** On a d'abord cru que le login créait les bouchons. En fait, le login seul coûte ~45 ms et libère le GIL pendant le hachage. Ce qui pesait, c'était le dashboard vers lequel il redirige.

**Formule utile :** threads ≈ cœurs × (1 + temps d'attente / temps de calcul). Une application qui calcule beaucoup et attend peu n'a besoin que de 1 ou 2 threads par processus. Une application qui attend des API externes peut en utiliser des dizaines.

### 2. Le coût CPU de chaque route

*Conditions : `ecole`, gunicorn avec 1 processus et 2 threads, paliers.*

| Changement | Effet | Capacité |
|---|---|---|
| Dashboard : 10 tâches par colonne et « Afficher plus », filtres en SQL, nouvelle route `/taches`, `count()` au lieu de `len()` | Dashboard seul : 47 → 19 ms, 4 Mo → 168 Ko | ~375–450 → ~500 utilisateurs, ~50 req/s |
| `selectinload` sur `/intervenant` (une ligne de code) | Page ÷4 : on supprime le « N+1 » (une requête SQL par intervenant) | ~700 utilisateurs, ~70 req/s |
| `selectinload` sur les autres pages | | ~850 utilisateurs |

### 3. Un premier essai avec plusieurs cœurs

*Conditions : `ecole`, plusieurs workers, paliers.*

2 000 utilisateurs, 156 req/s, mais un **p95 de 9,8 s**, avec un CPU à ~37 % par worker. Le CPU n'est pas plein, la latence est énorme : **les workers attendent**. En mode de journal classique, SQLite bloque les lectures pendant une écriture.

→ **Mode WAL** : les lectures ne sont plus bloquées par les écritures. On garde `synchronous=FULL`, plus sûr que `NORMAL`, pour un coût faible.

### 4. Ne plus tout charger

*Conditions : `ecole`, 1 processus, paliers.*

Pagination à 50 lignes par page sur toutes les listes, et filtres faits par SQL au lieu de JavaScript : **850 → ~1 100 utilisateurs, ~90 req/s**.

Le CPU passe alors surtout dans SQLAlchemy et Jinja. La chaîne coûteuse est **ligne SQL → objet Python → HTML**.

### 5. Faire grossir la base

*Conditions : 1 processus et 2 threads. Passage à l'**approximation** (débit maximal, puis la loi de Little pour estimer les utilisateurs) : les vrais paliers devenaient trop longs.*

**Ce qu'on voit tout de suite :** ~1 100 utilisateurs en `ecole`, ~370 en `regional`, **~50 en `national`**. Le code dépend de la taille de la base. Le **matching** (Gale-Shapley sur projets × intervenants) devient inutilisable : il est exclu des tests (`SANS_MATCHING`).

**L'outil clé de cette étape :** comparer le coût de chaque route entre une petite et une grande base. Une route dont le coût est multiplié par 20 à 50 lit toute une table.

| Changement | `ecole` | `regional` | `national` |
|---|---|---|---|
| Départ (menus déroulants listant toute la table) | 211 req/s | 51 | 12 |
| Dashboard : champs de recherche avec suggestions à la place des menus | 302 | 121 | 38 |
| Suggestions partout, plus des index | 333 | 191 | 69 |

Une recherche texte sur une valeur rare reste lente (~166 ms) : un index classique ne sait pas chercher au milieu d'un texte. → **FTS5 en trigrammes** :

| | `ecole` | `regional` | `national` |
|---|---|---|---|
| Avant FTS5 | 344 req/s | 251 | 94 |
| Après FTS5 | 358 | 338 | **268 (×2,8)** |

Attention : le point de départ de ce tableau (94 req/s au `national`) ne correspond pas à la fin du précédent (69). D'autres changements ont eu lieu entre les deux mesures, et les notes ne disent pas lesquels.

### 6. Les très grosses bases

*Conditions : 1 processus et 2 threads, approximation, données synthétiques.*

| Profil | Lignes | Avant | Après compteurs et index |
|---|---|---|---|
| `national` | 0,3 million | 260 req/s | 302 |
| ×10 | 2,9 millions | 62 | 78 à 90 |
| ×100 | 29 millions | 4,4 | 0,8 à 11 (très instable) |

Même un `COUNT(*)` coûte cher quand il parcourt des millions de lignes. On crée une table `compteurs`, **tenue à jour par des déclencheurs SQL** : c'est de la dénormalisation, pas un cache. Les valeurs sont toujours exactes, et il n'y a rien à invalider.

### 7. Se donner des repères

Deux tailles de référence, en ordre de grandeur, d'après des chiffres publics (détails dans `HYPOTHESES.md`) :
- **le mouvement des Junior-Entreprises en France** : profil `national`, ~250 utilisateurs simultanés, ~25 req/s avec une marge ×3 ;
- **une grande ESN** : profil ×10, ~3 000 utilisateurs simultanés, ~300 req/s.

Ces repères servent à choisir ce qu'on mesure. Ce ne sont pas des objectifs en soi.

### 8. Le profil ×10 : le kanban

*Conditions : ×10 synthétique, 1 worker et 2 threads, approximation.*

**Le scénario était faux.** Dans le navigateur, un filtre du kanban envoie 3 requêtes, une par colonne, alors que Locust n'en envoyait qu'une. Avec le scénario corrigé, le vrai point de départ est **48–54 actions/s**, et non ~100 req/s.

**Le problème.** Pour une colonne filtrée, SQLite peut :
- **(A)** parcourir la colonne dans l'ordre des échéances : rapide si beaucoup de tâches correspondent ;
- **(D)** partir des noms trouvés et trier leurs tâches : rapide s'il y en a peu.

Il choisit toujours A, car il ne sait pas combien de noms la recherche va trouver. Pour une seule personne, il lit alors tout le million de tâches terminées : **577 ms** par filtre.

**La solution.** Compter d'abord les noms trouvés (en s'arrêtant au seuil), puis forcer la bonne stratégie (`+status` empêche SQLite d'utiliser un index). Le seuil est **calculé** et non réglé à la main : √(11 × N × rapport), où N est la taille de la colonne. Validé sur 3 tailles de base.

| Étape | Résultat |
|---|---|
| Stratégie adaptative + 2 index | 48–54 → **168–174 actions/s** ; filtre sur une personne : 577 → 8 ms |
| Les 3 colonnes en 1 requête | Gain réel, mais petit : non visible sous charge |
| Seuil calculé au lieu de fixe | 1 mauvais choix sur 60, contre 6 avec le seuil fixe (et jusqu'à 4 s perdues avec SQLite seul) |
| Plusieurs workers | 1 → ~175, 2 → 226–289, 4 → **365–376 req/s** |

**Un bug trouvé en route.** Avec plusieurs workers, chacun créait les nouveaux index en même temps, et gunicorn plantait au démarrage. → Un verrou de fichier autour de la préparation de la base.

### 9. Mieux profiler

*Conditions : ×10 synthétique, 1 worker.*

**Le profil sous charge avec 2 threads était faux** : les temps d'attente de chaque thread (GIL, attente de requêtes) se mélangeaient au temps de calcul. → On profile avec **1 seul thread**.

| Correctif | Débit | Leçon |
|---|---|---|
| Menu des 2 000 compétences : seulement sur la page complète, et en colonnes seules | 173–176 req/s, pas de gain visible | **cProfile gonfle le code Python à nombreux appels.** Le gain réel n'était que de ~3 % |
| Suggestions adaptatives (même idée que le kanban) | 183–199 | p95 des suggestions de ~200 à ~45 ms |
| Ville et secteur normalisés (plus de fonction Python appelée sur chaque ligne) | **203–224** | p95 de `/client` de ~285 à ~30 ms |

### 10. Des données réalistes

*Conditions : ×10 **réaliste** (vrais prénoms et noms, 58 villes, noms de projets qui se ressemblent, échéances), 1 worker et 2 threads.*

**La même version perd ~25 % : 160–167 req/s au lieu de 203–224.** Les données synthétiques flattaient le code :
- sur de vrais noms, la recherche plein texte coûte jusqu'à ~15 ms, et le code la lançait ~7 fois par requête ;
- tous les « Valérie… » sont regroupés vers la fin de l'alphabet. Le seuil des suggestions, calibré sur « Prenom… » (tout en tête de l'alphabet), se trompait.

| Correctif | Débit |
|---|---|
| Recherche plein texte lancée **une seule fois** par requête (identifiants passés en un seul paramètre JSON) | 184–193 req/s |
| Suggestions triées **sans tenir compte des accents**, avec un index sur `recherche` | 199–203 |
| Nouveau seuil des suggestions (N / 20) | 189–206 : **pas de gain, annulé** |

Pourquoi N / 20 a échoué : le banc de calibrage ne chronométrait pas le **coût de la décision** (lire les noms jusqu'au seuil). Une fois ce coût compté, l'ancienne règle √(10 × N) restait la meilleure.

### 11. Un outil rapide, puis de petits correctifs ciblés

*Conditions : ×10 réaliste.*

`cout_routes.py` : 1 utilisateur sans pause contre 1 thread. Chaque requête est traitée seule, donc **son temps de réponse est son coût réel**. On obtient la part de chaque route dans la charge en 1 minute, sans profileur et sans déformation.

| Correctif | Coût moyen d'une requête | Débit (1 worker, 2 threads) |
|---|---|---|
| Avant | 5,2 ms | ~200 req/s |
| Index `projet_intervenant(intervenant_id)` (la suppression lisait toute la table) + liste des compétences envoyée une seule fois en JSON au lieu de ~12 000 `<option>` | **4,4 ms** | **236 req/s** (une seule mesure) |

Un bug trouvé en testant : **modifier un projet effaçait ses compétences requises.** Le formulaire ne les pré-remplissait pas. C'est corrigé.

### 12. Essais négatifs : versions de Python et PyPy

*Conditions : ×10 réaliste, coût par requête, même code et même base.*

- **CPython 3.10 à 3.16 : 3,6 à 4,3 ms par requête.** Les écarts restent dans le bruit, et le classement change d'une série à l'autre. **Changer de version de Python n'apporte rien.**
- **PyPy 3.11 : 5,6 ms (plus lent), mémoire ×2,6.** En plus, des écritures SQLite échouent : sans comptage de références, PyPy libère trop tard les lectures terminées, et SQLite refuse la suite. → **À écarter.**

### 13. De l'ORM à SQLAlchemy Core

*Conditions : ×10 réaliste, chaque mesure faite 2 fois.*

Mesuré sur `/intervenant` : lire 50 intervenants et leurs compétences prend **1,86 ms avec l'ORM, 0,41 ms avec Core** en colonnes seules, et 0,20 ms en SQL écrit à la main. On convertit toutes les pages en lecture seule. L'ORM reste pour les formulaires et les écritures.

| | ORM | Core |
|---|---|---|
| Coût moyen d'une requête | 4,4 ms | **3,6 ms** |
| Débit (1 worker, 2 threads) | 221–226 req/s | **291–294 req/s (+30 %)** |
| p95 | 36–37 ms | 27–28 ms |

Vérification : **45 pages identiques au caractère près**, soit 27,8 Mo de HTML et de CSV. Les gabarits n'ont pas changé : Jinja lit `p.client.nom` aussi bien sur un dictionnaire que sur un objet.

### 14. Le serveur, à nouveau : granian en WSGI

*Conditions : ×10 réaliste, approximation (20 s par mesure, 8 utilisateurs sans pause par worker), chaque configuration mesurée 2 ou 3 fois. Déclencheur : la présentation « 10 000 req/s avec Django et SQLite sur une VM à 20 € ».*

**1 worker :**

| Serveur | Mesures (req/s) | Moyenne | p95 |
|---|---|---|---|
| gunicorn sync | 166 / 177 | ~172 | 130 ms |
| gunicorn gevent | 238 | | 43 ms |
| gunicorn gthread, 2 threads (la référence jusqu'ici) | 263 / 262 / 274 | ~266 | 30 ms |
| gunicorn gthread, 4 ou 8 threads | 251–254 | | 50 ms |
| granian ASGI (Flask enveloppé par asgiref), avec ou sans uvloop | 247–250 | | 35 ms |
| granian WSGI, 8 threads | 307 / 242 / 289 | ~279, instable | 39–55 ms |
| granian WSGI, 2 threads | 267 / 322 / 338 | ~309 (+16 %) | 25 ms |
| **granian WSGI, 2 threads, `--runtime-mode st`** | 318 / 318 / 299 | **~311 (+17 %)** | 26–29 ms |

**3 workers :** gunicorn sync 241, gunicorn gthread ~414 (403 / 423 / 415), granian ASGI 356, granian WSGI ~444 (479 / 462 / 391, +7 %). À cette charge, Locust et le serveur se disputent le même Mac (p95 de 170 ms pour les deux) : ces chiffres sont peu fiables. Il faudrait lancer Locust depuis une autre machine.

**Ce qu'on a compris :**
- **Pourquoi granian ne gagnait rien à l'étape 1.** Granian fait le travail HTTP (lecture de la requête, sockets, keep-alive) en Rust, hors du GIL. gunicorn le fait en Python, sous le GIL. Le gain vaut environ 0,6 ms par requête (1/266 contre 1/311). Sur une requête de 50 ms (étape 1), c'est ~1 % : invisible. Sur une requête de 3,6 ms, c'est ~17 %. **Plus l'application devient efficace, plus la part du serveur devient visible : le goulot s'est déplacé.** Le test de l'étape 1 était en plus fait avec 8 threads, la pire configuration pour les deux serveurs.
- **Le WSGI → ASGI → WSGI de la présentation.** On reproduit sa séquence en miniature : gunicorn sync 166 → granian ASGI ~250 (×1,5) → granian WSGI ~311 (×1,25). Le premier gain vient de la sortie de gunicorn *sync* (une requête à la fois par worker, pas de keep-alive), pas de l'ASGI. Une fois ce goulot supprimé, le CPU Python devient le goulot, et le relais ASGI → thread qu'exige une application synchrone devient un coût visible. D'où le retour en WSGI.
- **gevent n'aide pas** : les appels à SQLite (en C) bloquent sa boucle.
- **Plus de 2 threads n'aide pas**, quel que soit le serveur (voir l'étape 1).

**Les modes du runtime de granian.** Chaque worker est un processus avec son interpréteur Python. Il contient :
- un runtime Rust (tokio) qui gère le réseau : `--runtime-threads`, 1 par défaut ;
- des threads Python qui exécutent l'application : `--blocking-threads`.

| Mode | Fonctionnement | Quand l'utiliser |
|---|---|---|
| `mt` (multi-thread) | Un seul runtime tokio partagé par les threads réseau. Une tâche peut passer d'un thread à l'autre (vol de travail), ce qui demande de la synchronisation, même avec un seul thread réseau | Plusieurs threads réseau, HTTP/2, ou ASGI avec beaucoup de connexions lentes |
| `st` (single-thread) | Un runtime tokio indépendant par thread réseau, sans partage ni vol de travail, donc sans synchronisation entre threads | Un seul thread réseau par worker et le parallélisme obtenu par les workers : notre cas |
| `auto` (défaut) | `st` seulement en RSGI (l'interface native de granian), avec 1 thread réseau et en HTTP/1. **En WSGI, il choisit `mt`** | |

Chez nous, `st` et `mt` sont à égalité sur le débit, à l'intérieur du bruit. `st` est retenu parce qu'il fait moins de travail pour le même résultat et que c'est le mode prévu pour 1 thread réseau par worker. Le gain ne vient pas de là : il vient de granian lui-même.

**Et les threads réseau ?** Mesuré avec 1 worker, 2 threads Python, 2 mesures chacun : 1 thread réseau en `st` → 322 / 322 req/s ; 2 en `st` → 308 / 302 ; 2 en `mt` → 321 / 293 ; 4 en `mt` → 325 / 332. Tout est dans le bruit. Le réseau ne coûte presque rien : c'est le code Python, sous le GIL, qui limite. Ajouter des threads réseau, c'est élargir une route qui n'est pas bouchée.

**RSGI**, l'interface native de granian (asynchrone, pensée pour Rust), n'est pas pour nous. Flask ne la parle pas, et elle demanderait de réécrire l'application en asynchrone, pour un gain qui ne porterait que sur la part du serveur : ~0,6 ms sur 3,6.

**Les autres serveurs WSGI** (1 worker, 2 threads Python, 2 mesures) : granian ~307 req/s (291 / 322), **Pyruvate** (Rust) ~313 (322 / 304), **uWSGI** (C, en `http11-socket`) ~175 (198 / 152), avec un CPU qui ne se remplit pas. Pyruvate fait jeu égal, ce qui confirme le plafond : il ne reste presque rien à gagner côté serveur. Mais il ne respecte pas la norme WSGI (`CONTENT_LENGTH` passé en entier, Werkzeug plante sur chaque POST sans enveloppe correctrice), et il gère moins de choses que granian. uWSGI est fait pour fonctionner derrière nginx (`uwsgi_pass`), pas pour servir le HTTP lui-même. bjoern n'a pas été testé (il demande libev). Granian reste le choix.

→ **Commande retenue** (voir le README) : `granian --interface wsgi --workers <cœurs> --blocking-threads 2 --runtime-mode st app:app`.

### Où on en est

Sur la base ×10 réaliste, **3,6 ms par requête, ~290 req/s avec un seul worker gunicorn, et ~310 avec granian**. Au départ, c'était ~10 req/s sur une base 400 fois plus petite. La pile n'a pas changé (Flask, SQLAlchemy, SQLite), et le code n'a grossi que de ~24 %.

---

## Partie 2 : méthode

### Le principe

On part de l'extérieur et on rétrécit progressivement : **système → ressource → route → fonction → ligne**. On ne devine jamais : chaque étape repose sur une mesure. **Un seul changement à la fois**, puis on relance le même test, sur les mêmes données.

### A. Le système sature-t-il, et à partir de quand ?

On augmente la charge par paliers et on regarde les req/s et la latence. Quand les req/s plafonnent et que la latence s'envole, une ressource est pleine : **ce plafond est la capacité.**

Pour aller plus vite, on peut utiliser l'**approximation** : mesurer le débit maximal sans pause, puis estimer les utilisateurs avec la loi de Little.

> utilisateurs ≈ débit × (temps de réflexion + temps de réponse)

C'est utile pour comparer deux versions, mais il faut la confirmer de temps en temps par de vrais paliers.

### B. Quelle ressource est pleine ?

| On observe | Cela veut dire |
|---|---|
| Un cœur à ~100 % | Limité par le CPU (en Python, par le GIL dans chaque processus) |
| CPU bas, latence haute | On attend quelque chose : un verrou, la base, le disque, le réseau |
| Beaucoup de CPU *système* | De la contention, par exemple trop de threads qui se battent pour le GIL |
| La mémoire grimpe sans arrêt | Trop de données chargées, ou une fuite |
| Des erreurs de connexion | Plus assez de place pour accepter les clients |

Vérifier aussi que **Locust lui-même** n'est pas saturé.

### C. Quelle route coûte le plus ?

- **Une route lente avec un seul utilisateur** : le problème est dans son code.
- **Une route rapide seule mais lente sous charge** : c'est de la contention, ou une file d'attente.
- **Pondérer par la fréquence** : une route moyenne appelée souvent peut coûter plus au total qu'une route lente rare.
- **Le meilleur outil ici : `cout_routes.py`**. Le vrai scénario, en 1 minute, sans déformation.
- **Comparer petite et grande base** : une route dont le coût grandit avec la base lit trop de lignes.

### D. Où dans le code ?

- **Profileur par échantillonnage** (py-spy, `sample` sur macOS) : sans modifier le code, en conditions réelles.
- **Profileur déterministe** (cProfile, pyinstrument avec `?profile`) : précis, mais il **gonfle** le code qui fait beaucoup d'appels de fonctions. À lancer avec **1 seul thread**.
- **Côté base** : compter les requêtes SQL (`SQL_ECHO=1`, `detecter_n1.py`) et lire les plans d'exécution (`EXPLAIN QUERY PLAN`, `detecter_index.py`).

### E. Hypothèse → un seul changement → nouvelle mesure

Le bottleneck se déplace après chaque correctif : on recommence en A. Garder les **impasses** dans le journal, elles comptent autant que les réussites.

### F. Vérifier la mesure elle-même

C'est la leçon la plus souvent rencontrée dans ce projet :

| Piège | Ce qui s'est passé |
|---|---|
| Le **scénario** ne reflète pas l'usage | Locust envoyait 1 requête par filtre au lieu de 3, et se reconnecte bien trop souvent |
| Les **données** ne sont pas réalistes | Des noms identiques au début, une seule ville : −25 % une fois les données corrigées, et un seuil faux |
| Le **profileur** déforme | Le profil avec 2 threads mélangeait les attentes, et cProfile surestimait le poids de l'ORM |
| Le **banc** oublie une partie du coût | Le calibrage des suggestions ne comptait pas le coût de la décision |
| **Une seule mesure** | Des écarts de 5 à 10 % entre deux mesures identiques : il faut répéter avant de conclure |
| L'**outil de mesure** casse en silence | `locust` introuvable dans le PATH : les valeurs étaient vides, et pas fausses par chance |
| Un **ancien serveur** répond à la place du nouveau | uWSGI prend SIGTERM pour un ordre de redémarrage : il a survécu à son arrêt et a répondu à tous les tests suivants, granian compris. Vérifier que le port est libre avant chaque mesure |

### G. Les leviers, dans l'ordre où ils ont servi

1. **Le serveur et le nombre de threads** : un vrai serveur, le mode debug désactivé, des threads adaptés à la charge.
2. **Le nombre de requêtes SQL** : supprimer les N+1 avec `selectinload`.
3. **Ne pas tout charger** : pagination, filtres en SQL, suggestions au lieu de menus listant toute la table.
4. **Laisser la base travailler** : index, recherche plein texte, mode WAL.
5. **Ne pas recalculer** : compteurs dénormalisés, tenus par des déclencheurs SQL.
6. **Choisir la stratégie selon les données** quand l'optimiseur ne peut pas savoir : compter, puis forcer le plan.
7. **Moins d'objets Python** : SQLAlchemy Core en colonnes seules sur les pages en lecture.
8. **Le serveur, à nouveau** : granian en WSGI, une fois les requêtes devenues assez légères pour que le coût du serveur HTTP se voie.
9. **Plus de processus** (workers), puis des machines plus grosses ou plus nombreuses.

Ce qui **n'a pas** aidé : changer de version de Python, passer à PyPy, l'ASGI, gevent, ou plus de 2 threads. Changer de serveur (granian) n'aidait pas au début, quand une requête coûtait 50 ms ; il aide de ~16 % quand elle en coûte 3,6. Ce qui n'aiderait que peu ici : FastAPI ou l'async, car nos requêtes calculent au lieu d'attendre.

### Formules utiles

| Formule | Sert à |
|---|---|
| threads ≈ cœurs × (1 + attente / calcul) | Régler le nombre de threads |
| utilisateurs ≈ débit × (réflexion + réponse) | La loi de Little : passer des req/s aux utilisateurs |
| seuil ≈ √(k × N × rapport) | Choisir entre « parcourir dans l'ordre » et « trouver puis trier », quand les résultats sont éparpillés |
| capacité ≈ cœurs × 1 000 / coût d'une requête en ms × ~0,75 | Estimer ce que tiendra une machine à partir de `cout_routes.py` |

### Les outils de `test_load/`

| Outil | Usage |
|---|---|
| `locustfile.py`, `criteres.py` | Le scénario de charge et les critères (page `/criteres` dans Locust) |
| `capacite.py`, `paliers.sh` | Trouver la capacité par paliers |
| `cout_routes.py` | Le coût réel de chaque route, en 1 minute |
| `bench_volume.py`, `profiler_route.py` | Le coût d'une page seule, et son profil |
| `profil_charge.py`, `analyser_profil.py` | Profiler sous charge (avec 1 seul thread) |
| `detecter_n1.py`, `detecter_index.py`, `detecter_colonnes.py` | Trouver les N+1, les index manquants, et les lectures qui pourraient se faire en colonnes seules |
| `seuil_strategie.py`, `seuil_suggestions.py` | Calibrer et valider les stratégies adaptatives |
| `seed_volume.py`, `donnees_realistes.py`, `preparer_base.sh` | Générer des bases réalistes de toutes tailles |
| `cpu.sh` | Séparer le CPU utilisateur du CPU système |
