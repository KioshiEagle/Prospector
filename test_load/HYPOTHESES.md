# Hypothèses des tests de charge

L'application n'a pas de données de production. Les volumes ci-dessous sont donc des **estimations**, posées pour pouvoir les discuter et les corriger. Le but est de trouver les bottlenecks à des échelles croissantes, jusqu'à celle d'une entreprise nationale.

## Objectifs de performance

Une configuration **réussit** si, au nombre d'utilisateurs ciblé et pendant toute la durée du test :

| Indicateur | Objectif |
|---|---|
| p95 des pages et fiches | < 500 ms |
| p95 du login | < 1 s |
| p95 de `/matching` | < 3 s |
| Erreurs | < 0,1 % |
| Débit (req/s) | Suit le nombre d'utilisateurs, sans plafonner |

Une page qui respecte déjà son objectif n'a pas besoin d'être optimisée.

## Profils de données (`seed_volume.py`)

| Profil | Intervenants | Projets | Clients | Compétences | Tâches générées | Contexte imaginé |
|---|---|---|---|---|---|---|
| `demo` | 20 | 3 | 20 | 10 | 8 | Données de `init_bdd.sql` |
| `ecole` | 500 | 200 | 300 | 30 | ~2 000 | Junior-entreprise d'une école, quelques années d'historique |
| `regional` | 5 000 | 2 000 | 1 500 | 100 | ~20 000 | Cabinet régional, 3 ans d'historique |
| `national` | 20 000 | 15 000 | 5 000 | 200 | ~150 000 | Entreprise nationale, ~5 000 projets/an sur 3 ans |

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

## Utilisateurs simultanés (loi de Little)

> simultanés = arrivées par seconde × durée d'une session

Exemple pour le profil `national` :
- **Comptes staff :** 2 000 (`seed_users.py 2000`).
- **Actifs par jour :** environ 1 000. On suppose que 30 % d'entre eux se connectent pendant l'heure de pointe, soit environ 300 sessions par heure.
- **Durée d'une session :** 20 min.
- **Simultanés en moyenne pendant l'heure de pointe :** 300 / 3 600 × 1 200 ≈ **100**.
- **Cible de test, avec une marge ×3 :** **300 utilisateurs simultanés**.

| Profil | Comptes | Cible d'utilisateurs simultanés |
|---|---|---|
| `ecole` | 50 | 10 |
| `regional` | 500 | 75 |
| `national` | 2 000 | 300 |

## Comportement (`locustfile.py`)

- **Temps de réflexion :** 5 à 15 s entre deux clics. Réglable avec `WAIT_MIN` et `WAIT_MAX` ; `NOWAIT=1` supprime la pause pour mesurer le débit maximal.
- **Mélange des pages :** une journée type d'un membre du staff, sur un total de 20 tirages :

  | Action | Poids |
  |---|---|
  | Dashboard | 4 |
  | Fiche intervenant | 4 |
  | Fiche client | 2 |
  | Fiche projet | 2 |
  | Liste des intervenants | 2 |
  | Liste des projets | 2 |
  | Mise à jour d'une tâche | 2 |
  | Liste des clients | 1 |

- **Matching :** lancé uniquement par 2 « responsables » (`N_RESPONSABLES`), chacun toutes les 1 à 5 min. C'est une action rare et coûteuse, qui ne doit pas grossir avec le nombre d'utilisateurs. Pour stresser le matching seul, on peut augmenter `N_RESPONSABLES`.
- **Connexion :** une seule par utilisateur virtuel, au démarrage.
- **Identifiants :** les fiches et les tâches sont tirées parmi **tous** les identifiants de la base, pour éviter de concentrer la charge sur quelques lignes.

## Limites connues de l'environnement de test

- Le serveur et Locust tournent sur la même machine (Mac M4, 10 cœurs). Ils se partagent le CPU et il n'y a pas de latence réseau.
- Locust ne télécharge pas les fichiers statiques (CSS, JS, images), contrairement à un vrai navigateur.
- SQLite est stocké sur un disque local. Une base en production serait sur une autre machine.
- Les tests durent quelques minutes. Il n'y a pas de test d'endurance.
