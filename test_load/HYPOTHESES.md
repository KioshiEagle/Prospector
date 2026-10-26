# Hypothèses des tests de charge

L'application n'a pas de données de production. Les volumes ci-dessous sont donc des **estimations**, appuyées sur des chiffres publics, et posées pour pouvoir les discuter et les corriger.

## Les deux cibles

| | **Cible A** | **Cible B** |
|---|---|---|
| Ce qu'elle représente | Toutes les Junior-Entreprises de France (CNJE) réunies sur une seule plateforme | Une grande entreprise de services numériques, à l'échelle de Capgemini |
| Profil de données | `national` | `national_x10` |
| Statut | ✅ Atteinte (voir plus bas) | 🎯 En cours |

Repères réels (ordres de grandeur, 2015 à 2025) : la CNJE compte environ 200 Junior-Entreprises, 15 000 à 19 000 étudiants consultants, 2 500 à 2 800 administrateurs et 2 900 à 3 500 missions par an. Capgemini compte environ 35 000 collaborateurs en France et 355 000 dans le monde.

## Objectifs de performance

Une configuration **réussit** si, au nombre d'utilisateurs ciblé et pendant toute la durée du test (seuils de `criteres.py`) :

| Indicateur | Objectif |
|---|---|
| p95, toutes routes | < 500 ms |
| p99, toutes routes | < 1 s |
| Erreurs | < 1 % |
| Débit (req/s) | Suit le nombre d'utilisateurs, sans plafonner |

Seule exception : `/matching`, avec p95 < 3 s et p99 < 5 s. Une page qui respecte déjà son objectif n'a pas besoin d'être optimisée.

## Profils de données (`seed_volume.py`)

| Profil | Intervenants | Projets | Clients | Compétences | Tâches générées | Contexte imaginé |
|---|---|---|---|---|---|---|
| `demo` | 20 | 3 | 20 | 10 | 8 | Données de `init_bdd.sql` |
| `ecole` | 500 | 200 | 300 | 30 | ~2 000 | Junior-entreprise d'une école, quelques années d'historique |
| `regional` | 5 000 | 2 000 | 1 500 | 100 | ~20 000 | Cabinet régional, 3 ans d'historique |
| `national` | 20 000 | 15 000 | 5 000 | 200 | ~150 000 | **Cible A** : tout le mouvement CNJE, 4 à 5 ans d'historique |
| `national_x10` | 200 000 | 150 000 | 50 000 | 2 000 | ~1,5 million | **Cible B** : grande ESN |
| `national_x100` | 2 000 000 | 1 500 000 | 500 000 | 20 000 | ~15 millions | Test de résistance (échelle d'une plateforme mondiale comme Upwork), pas une cible |

Création : `bash test_load/preparer_base.sh <profil>`, serveur arrêté (environ 4 s pour `national`, 28 s pour ×10, 5 min pour ×100).

Les répartitions sont volontairement inégales, comme dans la réalité. Ce sont souvent ces cas extrêmes qui révèlent les lenteurs :

| Élément | Répartition |
|---|---|
| Compétences par intervenant | 1 à 15, la plupart en ont 1 à 3 |
| Compétences requises par projet | 2 à 6 |
| Popularité des compétences | Quelques compétences très demandées, beaucoup de rares |
| Projets par client | Quelques gros clients concentrent la plupart des projets |
| Interactions par client | 0 à 200, moyenne ≈ 10, médiane 2 |
| Intervenants par projet | 1 à 5 |
| Tâches par projet | 0 à 20, 70 % terminées |
| Échéances des tâches | Passées si terminées, proches si en cours, à venir sinon ; 10 % sans échéance |
| Noms des intervenants | Prénoms et noms français : quelques noms très courants (Martin ≈ 0,5 %, comme en France) et une longue traîne de noms rares ; il y a donc des homonymes |
| Noms des clients | Plusieurs formes : « Moreau SAS », « Atlantique Logistique », « BTX Ingénierie », « Groupe Petit »… |
| Villes des clients | 58 villes pondérées par leur poids économique (Paris ≈ 33 %, Lyon ≈ 7 %…), avec code postal et secteur d'activité |
| Noms des projets | « action + objet » (« Refonte du site web », « Migration ERP »…), un sur trois suivi du nom du client : beaucoup commencent pareil |

Les noms sont générés par `donnees_realistes.py`. Avant le 26/10/2026, ils étaient synthétiques (« Prenom123 Nom123 », « Client 45 », tous les clients à Nancy) : un début de nom correspondait alors à toute la table, ce qui faussait le coût des recherches. Les mesures faites avant cette date ne sont pas directement comparables.

## Utilisateurs

Seul le **staff** a un compte : les intervenants sont des fiches, ils ne se connectent pas.

| Étape | Cible A (`national`) | Cible B (×10) | Hypothèse |
|---|---|---|---|
| **Comptes** | ~3 000 | ~25 000 | A : les ~2 800 administrateurs de JE, plus quelques responsables. B : 10 à 15 % des effectifs (commerciaux, chefs de projet, RH, managers) |
| **Actifs par jour** | ~1 000 | ~12 500 | A : étudiants à temps partiel, environ 1/3 par jour. B : professionnels à plein temps, environ 1/2 par jour |
| **Sessions à l'heure de pointe** | ~250 | ~3 125 | 25 % des actifs du jour se connectent pendant cette heure |
| **Simultanés au pic** | ~85 | ~1 050 | Loi de Little : sessions par heure × durée d'une session (20 min) |
| **Objectif de test (marge ×3)** | **~250 simultanés** | **~3 000 simultanés** | |
| **req/s à tenir** | **~25** | **~300** | Une action toutes les 10 s environ (voir « Comportement ») |
| dont écritures | ~4 par seconde | ~45 par seconde | Environ 15 % des actions |

> Loi de Little : simultanés = arrivées par seconde × durée d'une session

**Hypothèse la plus sensible :** le temps entre deux actions. Un vrai utilisateur lit et tape, souvent 20 à 30 s plutôt que 10. Avec 30 s, les req/s à tenir sont divisés par 3 : 10 s est donc un choix **prudent**.

**Non inclus :** le pic du matin (tout le monde se connecte vers 9 h). Pour la cible B, ce serait plusieurs dizaines de logins par seconde, et le login est coûteux (scrypt).

Comptes de test à créer (`preparer_base.sh` le fait) : 2 000 pour `national`, 20 000 pour ×10.

### Où en est-on (gunicorn, 2 threads par processus, Mac M4)

| | Débit maximal mesuré | Objectif | |
|---|---|---|---|
| Cible A | ~300 req/s (1 processus) | 25 req/s | ✅ Environ 12 fois l'objectif |
| Cible B | 170 à 180 req/s (1 processus), 365 à 376 req/s (4 processus) | 300 req/s | ✅ Avec 4 processus (voir `RAPPORT_CIBLE_B.md`) |

Ces débits maximaux sont des estimations rapides (8 utilisateurs sans pause par processus), à valider par des tests réels avec `capacite.py`.

## Comportement (`locustfile.py`)

- **Temps de réflexion :** 5 à 15 s entre deux clics. Réglable avec `WAIT_MIN` et `WAIT_MAX` ; `NOWAIT=1` supprime la pause pour mesurer le débit maximal.
- **Quatre profils d'utilisateurs**, qui couvrent toutes les routes accessibles (la liste des exclusions, avec leur raison, est en tête du `locustfile.py`) :

  | Profil | Nombre | Fréquence | Ce qu'il fait |
  |---|---|---|---|
  | Utilisateur | Tout le reste de `-u` | Toutes les 5 à 15 s | Consultation, filtres du kanban, création, modification et suppression de ses propres éléments |
  | Responsable | 2 (`N_RESPONSABLES`) | Toutes les 1 à 5 min | Matching, exports CSV, imports CSV de 2 lignes |
  | Admin | 1 (`N_ADMINS`) | Toutes les 30 s à 2 min | Référentiels (compétences…), listes des comptes et des rôles |
  | Visiteur | 1 (`N_VISITEURS`) | Toutes les 1 à 5 min | Création de compte |

- **Mélange des actions d'un utilisateur** (poids, sur un total d'environ 150 tirages) :

  | Catégorie | Actions et poids |
  |---|---|
  | Pages principales | Dashboard 20, fiche intervenant 20, fiches client 10 + 2, fiche projet 10, listes intervenants 10, projets 10, clients 5, page suivante ou filtre dans une liste 6 |
  | Kanban | Filtrer 8, afficher plus 4, déplacer une tâche 10, ajouter 3, modifier 2, supprimer 2 |
  | Écritures rares | Interaction client 3. Ajouter, modifier ou supprimer un client, un projet ou un intervenant : 1 chacun |
  | Divers | Profil 2, RGPD 1, déconnexion puis reconnexion 1 |

- **Écritures sans dérive des données :** chaque utilisateur ne modifie et ne supprime que ce qu'il a créé lui-même. Les éléments créés portent un nom en `LT-…`. Seuls les éléments importés par CSV restent en base. Il faut donc repartir d'une base fraîche avant chaque série de mesures.
- **Formulaires :** Locust ouvre la page du formulaire et renvoie ses champs, jeton CSRF compris, comme un navigateur (`formulaires.py`). Un formulaire refusé par l'application est compté comme un échec.
- **Identifiants :** les fiches et les tâches sont tirées parmi **tous** les identifiants de la base, pour éviter de concentrer la charge sur quelques lignes. L'identifiant d'un élément qu'on vient de créer est lu directement dans la base SQLite, car l'application ne le renvoie pas.

## Limites connues de l'environnement de test

- Le serveur et Locust tournent sur la même machine (Mac M4, 10 cœurs). Ils se partagent le CPU et il n'y a pas de latence réseau.
- Locust ne télécharge pas les fichiers statiques (CSS, JS, images), contrairement à un vrai navigateur.
- SQLite est stocké sur un disque local. Une base en production serait sur une autre machine.
- Les tests durent quelques minutes. Il n'y a pas de test d'endurance.
