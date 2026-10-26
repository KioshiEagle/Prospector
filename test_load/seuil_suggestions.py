"""Mesure le seuil de la stratégie adaptative des suggestions (route /suggestions dans app.py).

Les 10 premiers noms, par ordre alphabétique sans accents (colonne « recherche »), qui contiennent le texte tapé.
L'application lit d'abord les noms trouvés par l'index plein texte, en s'arrêtant au seuil, puis :

  D. s'il y en a au plus « seuil » : elle les trie (IN sur la liste) ;
  A. sinon : elle parcourt l'index sur « recherche » dans l'ordre, et garde les 10 premiers qui contiennent le texte.

Le coût d'une règle comprend donc la lecture jusqu'au seuil (plus le seuil est haut, plus elle coûte quand on finit
par choisir A) et la stratégie choisie. Le script chronomètre ces morceaux pour des textes tirés de la base (débuts
de noms de longueur variable, comme locustfile.py), vérifie que A et D renvoient les mêmes noms, puis donne pour
chaque règle le coût total et la perte par rapport au meilleur choix possible (qui connaîtrait le nombre de noms
sans avoir à les lire).

Les index manquants sont créés dans une transaction annulée à la fin : la base n'est pas modifiée.

    python test_load/seuil_suggestions.py instance/database.db
"""
import argparse
import json
import math
import os
import random
import sqlite3
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from models import sans_accents  # noqa: E402

TABLES = {"intervenants": "prenom || ' ' || nom", "projets": "name", "clients": "company_name"}
REGLES = {f"√(10 × N × {r:g})": (lambda n, r=r: int(math.sqrt(10 * n * r))) for r in (0.25, 0.5, 1, 2, 4, 16)}
REGLES.update({f"N / {d}": (lambda n, d=d: n // d) for d in (40, 20, 10)})


def chrono(cx, sql, parametres, repetitions=3):
    """Temps médian en ms (après une exécution de chauffe) et résultat."""
    resultat = cx.execute(sql, parametres).fetchall()
    temps = []
    for _ in range(repetitions):
        debut = time.perf_counter()
        cx.execute(sql, parametres).fetchall()
        temps.append((time.perf_counter() - debut) * 1000)
    return statistics.median(temps), resultat


def lecture(cx, table, texte, limite, repetitions=3):
    """Temps médian (ms) pour lire au plus `limite` noms trouvés et préparer leur liste JSON, comme noms_trouves()."""
    if len(texte) >= 3:
        sql = f"SELECT rowid FROM recherche_{table} WHERE recherche_{table} MATCH ? LIMIT ?"
        parametres = ('"' + texte.replace('"', '""') + '"', limite)
    else:
        sql, parametres = f"SELECT id FROM {table} WHERE recherche LIKE ? LIMIT ?", (f"%{texte}%", limite)
    temps = []
    for _ in range(repetitions + 1):
        debut = time.perf_counter()
        ids = [i for (i,) in cx.execute(sql, parametres)]
        json.dumps(ids)
        temps.append((time.perf_counter() - debut) * 1000)
    return statistics.median(temps[1:] or temps), ids


def main(chemin, textes_par_table):
    random.seed(1)
    cx = sqlite3.connect(chemin, isolation_level=None)
    cx.execute("BEGIN")
    existants = {nom for (nom,) in cx.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
    cas = []  # (lignes, noms trouvés, temps de A, temps de D, {seuil: temps de lecture jusqu'au seuil})
    for table, nom in TABLES.items():
        if f"ix_{table}_recherche" not in existants:
            cx.execute(f"CREATE INDEX ix_{table}_recherche ON {table}(recherche)")
        lignes = cx.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        seuils = sorted({regle(lignes) for regle in REGLES.values()})
        noms = [v for (v,) in cx.execute(f"SELECT {nom} FROM {table} ORDER BY random() LIMIT {textes_par_table}")]
        print(f"-- {table} ({lignes} lignes ; seuils testés : {', '.join(map(str, seuils))})")
        for complet in noms:
            texte = sans_accents(complet[:random.randint(2, len(complet))].strip())
            if len(texte) < 2:
                continue
            _, ids = lecture(cx, table, texte, 10 ** 9, repetitions=0)
            lectures = {s: lecture(cx, table, texte, s + 1)[0] for s in seuils}
            temps_d, res_d = chrono(cx, f"SELECT id, {nom} FROM {table} WHERE id IN (SELECT value FROM json_each(?)) "
                                        f"ORDER BY recherche, id LIMIT 10", (json.dumps(ids),))
            temps_a, res_a = chrono(cx, f"SELECT id, {nom} FROM {table} WHERE recherche LIKE ? ORDER BY recherche, id LIMIT 10",
                                    (f"%{texte}%",))
            assert res_a == res_d, f"résultats différents pour {table} {texte}"
            cas.append((lignes, len(ids), temps_a, temps_d, lectures, lecture(cx, table, texte, len(ids) + 1)[0]))
            print(f"   {texte:28} {len(ids):>7} noms   A {temps_a:7.2f} ms   D {temps_d:7.2f} ms (+ lecture des noms "
                  f"{cas[-1][5]:6.2f} ms)")
    print(f"\nRésultats identiques entre A et D : oui ({len(cas)} cas)")

    def cout(regle, lignes, trouves, temps_a, temps_d, lectures):
        seuil = regle(lignes)
        return lectures[seuil] + (temps_d if trouves <= seuil else temps_a)

    # Meilleur choix possible : A sans rien lire, ou lire tous les noms trouvés puis D
    meilleurs = [min(a, lecture_tout + d) for _, _, a, d, _, lecture_tout in cas]
    print(f"\n{'règle':16} {'coût total':>11} {'perte totale':>13} {'pire perte':>11}")
    for nom_regle, regle in REGLES.items():
        couts = [cout(regle, n, c, a, d, lectures) for n, c, a, d, lectures, _ in cas]
        pertes = [x - m for x, m in zip(couts, meilleurs)]
        print(f"{nom_regle:16} {sum(couts):>8.1f} ms {sum(pertes):>10.1f} ms {max(pertes):>8.1f} ms")
    for nom_regle, couts in (("toujours A", [a for _, _, a, _, _, _ in cas]),
                             ("toujours D", [lt + d for _, _, _, d, _, lt in cas])):
        pertes = [x - m for x, m in zip(couts, meilleurs)]
        print(f"{nom_regle:16} {sum(couts):>8.1f} ms {sum(pertes):>10.1f} ms {max(pertes):>8.1f} ms")
    cx.execute("ROLLBACK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base", nargs="?", default="instance/database.db")
    parser.add_argument("--textes", type=int, default=40, help="textes tapés par table")
    arguments = parser.parse_args()
    main(arguments.base, arguments.textes)
