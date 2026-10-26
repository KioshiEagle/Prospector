"""Mesure le seuil de la stratégie adaptative des filtres du kanban (`colonnes_kanban` dans app.py).

Pour une colonne du kanban filtrée sur un intervenant, un projet ou un client, deux façons de répondre :

  A. parcourir la colonne par ordre d'échéance (index (status, end_date)) et garder les 11 premières tâches
     qui correspondent : rapide si beaucoup de tâches correspondent, lent si elles sont rares ;
  D. partir des intervenants / projets trouvés (index (intervenant_id | projet_id, status, end_date)),
     ramasser toutes leurs tâches de la colonne et les trier : rapide si elles sont rares, lent sinon.

Le script chronomètre A et D pour des recherches de plus en plus larges et vérifie qu'elles renvoient
exactement les mêmes tâches. Il mesure ensuite le coût d'une ligne lue par A et d'une tâche triée par D :
leur rapport donne le seuil √(11 × N × rapport), N étant le nombre de tâches de la colonne. Enfin, il compte
les mauvais choix de chaque règle (seuil calculé, seuil fixe, toujours A, toujours D) et le temps qu'ils coûtent.

Les index manquants sont créés dans une transaction annulée à la fin : la base n'est pas modifiée.

    python test_load/seuil_strategie.py instance/database.db               # rapport mesuré sur cette base
    python test_load/seuil_strategie.py instance/database.db --rapport 1   # vérifier la valeur de app.py
"""

import math
import sqlite3
import statistics
import sys
import time

FTS = "SELECT rowid FROM recherche_{table} WHERE recherche_{table} MATCH '\"{texte}\"'"
LIKE = "SELECT id FROM {table} WHERE recherche LIKE '%{texte}%'"

# (filtre, libellé, sous-requête des identifiants) : du plus rare au plus fréquent
RECHERCHES = [
    ("intervenant", "1 personne", FTS.format(table="intervenants", texte="prenom12345 nom12345")),
    ("intervenant", "~11", FTS.format(table="intervenants", texte="prenom12345")),
    ("intervenant", "~20", FTS.format(table="intervenants", texte="1234 nom")),
    ("intervenant", "~111", FTS.format(table="intervenants", texte="prenom1234")),
    ("intervenant", "~200", FTS.format(table="intervenants", texte="234 nom")),
    ("intervenant", "~1 111", FTS.format(table="intervenants", texte="prenom123")),
    ("intervenant", "~2 000", FTS.format(table="intervenants", texte="34 nom")),
    ("intervenant", "~11 111", FTS.format(table="intervenants", texte="prenom12")),
    ("intervenant", "~20 000", FTS.format(table="intervenants", texte="4 nom")),
    ("intervenant", "~111 000", FTS.format(table="intervenants", texte="prenom1")),
    ("intervenant", "2 lettres (LIKE)", LIKE.format(table="intervenants", texte="pr")),
    ("projet", "1 projet", FTS.format(table="projets", texte="projet 123456")),
    ("projet", "~11", FTS.format(table="projets", texte="projet 12345")),
    ("projet", "~111", FTS.format(table="projets", texte="projet 1234")),
    ("projet", "~1 111", FTS.format(table="projets", texte="projet 123")),
    ("projet", "~11 111", FTS.format(table="projets", texte="projet 12")),
    ("client", "1 petit client", FTS.format(table="clients", texte="client 12345")),
    ("client", "~111 clients", FTS.format(table="clients", texte="client 123")),
    ("client", "le plus gros client", "SELECT 1"),
    ("client", "~11 111 clients", FTS.format(table="clients", texte="client 1")),
]

COLONNE = {"intervenant": "intervenant_id", "projet": "projet_id", "client": "projet_id"}
INDEX = {
    "ix_taches_intervenant_status_end_date": "taches(intervenant_id, status, end_date)",
    "ix_taches_projet_status_end_date": "taches(projet_id, status, end_date)",
}
ORDRE = "ORDER BY end_date ASC NULLS LAST, id ASC LIMIT 11"


def condition(filtre, ids):
    if filtre == "client":
        ids = f"SELECT id FROM projets WHERE client_id IN ({ids})"
    return f"{COLONNE[filtre]} IN ({ids})"


def chrono(cx, sql, repetitions=3):
    """Temps médian en ms (après une exécution de chauffe) et résultat."""
    resultat = cx.execute(sql).fetchall()
    temps = []
    for _ in range(repetitions):
        debut = time.perf_counter()
        cx.execute(sql).fetchall()
        temps.append((time.perf_counter() - debut) * 1000)
    return statistics.median(temps), resultat


def main(chemin, rapport_impose):
    cx = sqlite3.connect(chemin, isolation_level=None)
    cx.execute("BEGIN")
    existants = {nom for (nom,) in cx.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
    for nom, cible in INDEX.items():
        if nom not in existants:
            print(f"(création temporaire de {nom}…)")
            cx.execute(f"CREATE INDEX {nom} ON {cible}")
    taille = dict(cx.execute("SELECT status, count(*) FROM taches GROUP BY status"))

    print(f"{'filtre':12} {'recherche':20} {'statut':6} {'noms':>7} {'candidates':>10} {'A (ms)':>8} {'D (ms)':>8}  meilleure")
    points = []
    for filtre, libelle, ids in RECHERCHES:
        noms = cx.execute(f"SELECT count(*) FROM ({ids})").fetchone()[0]
        for statut in ("todo", "doing", "done"):
            filtre_sql = condition(filtre, ids)
            candidates = cx.execute(f"SELECT count(*) FROM taches WHERE +status = '{statut}' AND {filtre_sql}").fetchone()[0]
            temps_a, res_a = chrono(cx, f"SELECT id FROM taches WHERE status = '{statut}' AND {filtre_sql} {ORDRE}")
            temps_d, res_d = chrono(cx, f"SELECT id FROM taches WHERE +status = '{statut}' AND {filtre_sql} {ORDRE}")
            assert res_a == res_d, f"résultats différents pour {filtre} {libelle} {statut}"
            points.append((taille.get(statut, 0), noms, candidates, temps_a, temps_d))
            print(f"{filtre:12} {libelle:20} {statut:6} {noms:>7} {candidates:>10} {temps_a:>8.2f} {temps_d:>8.2f}  {'D' if temps_d < temps_a else 'A'}")
    print(f"\nRésultats identiques entre A et D : oui ({len(points)} cas)")

    # Modèle de coût (voir colonnes_kanban dans app.py) :
    #   A lit environ 11 × N / c lignes de la colonne (N tâches, dont c candidates réparties au hasard) ;
    #   D ramasse puis trie les c candidates.
    # Coût par ligne lue (A) : cas où A est dominé par la lecture (peu de candidates).
    # Coût par candidate (D) : cas où D est dominé par le tri (beaucoup de candidates).
    par_ligne_lue = statistics.median(a / min(n, 11 * n / c) for n, _, c, a, _ in points if 0 < c <= 200 and n)
    par_candidate = statistics.median(d / c for _, _, c, _, d in points if c >= 10_000)
    rapport = par_ligne_lue / par_candidate
    print(f"Coût d'une ligne lue par A : {par_ligne_lue * 1000:.2f} µs ; d'une candidate ramassée et triée par D : "
          f"{par_candidate * 1000:.2f} µs ; rapport mesuré sur cette base : {rapport:.2f}")
    if rapport_impose is not None:
        rapport = rapport_impose
        print(f"Règle évaluée avec le rapport imposé : {rapport:.2f}")
    for statut in ("todo", "doing", "done"):
        print(f"  seuil calculé, colonne {statut:5} ({taille.get(statut, 0):>9} tâches) : "
              f"{math.sqrt(11 * taille.get(statut, 0) * rapport):.0f} candidates")

    # Chaque règle choisit A ou D ; on compte ses erreurs et le temps qu'elles font perdre
    regles = {
        "seuil calculé  √(11 × N × rapport)": lambda n: math.sqrt(11 * n * rapport),
        "seuil fixe 2 000 (mesuré sur le ×10)": lambda n: 2000,
        "toujours A (SQLite seul, avant)": lambda n: -1,
        "toujours D": lambda n: float("inf"),
    }
    print(f"\n{'règle':40} {'erreurs':>8} {'temps perdu total':>18} {'pire cas':>10}")
    for nom, seuil in regles.items():
        erreurs, perdu, pire = 0, 0.0, 0.0
        for n, noms, c, a, d in points:
            choisi = d if max(noms, c) <= seuil(n) else a
            if choisi > min(a, d):
                erreurs += 1
                perdu += choisi - min(a, d)
                pire = max(pire, choisi - min(a, d))
        print(f"{nom:40} {erreurs:>5}/{len(points)} {perdu:>15.1f} ms {pire:>7.1f} ms")
    cx.execute("ROLLBACK")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("base", nargs="?", default="instance/database.db")
    parser.add_argument("--rapport", type=float, help="évaluer la règle avec ce rapport (celui de app.py) au lieu du rapport mesuré")
    arguments = parser.parse_args()
    main(arguments.base, arguments.rapport)
