"""Repère les requêtes SQL qui lisent une grosse table en entier faute d'index.

Pour chaque page, on capture les requêtes SQL exécutées, leur durée, puis on demande à SQLite comment il
les exécute (EXPLAIN QUERY PLAN) :
  SCAN table                     → il lit toute la table, ligne par ligne
  SEARCH table USING INDEX ...   → il va directement aux lignes utiles grâce à un index
  USE TEMP B-TREE FOR ORDER BY   → il trie tout le résultat lui-même (pas d'index dans le bon ordre)

Usage, depuis la racine du projet (après preparer_base.sh) :  python test_load/detecter_index.py [lignes_min]
"""
import collections
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import event
from app import app
from extensions import db

LIGNES_MIN = int(sys.argv[1]) if len(sys.argv) > 1 else 1000  # une table plus petite se lit vite, même en entier

requetes = {}  # texte SQL → [paramètres d'un exemple, nombre d'exécutions, durée totale]
debut = {}


def avant(conn, cursor, statement, parameters, context, executemany):
    debut[id(cursor)] = time.perf_counter()


def apres(conn, cursor, statement, parameters, context, executemany):
    if statement.lstrip().upper().startswith(("SELECT", "UPDATE", "DELETE")):
        r = requetes.setdefault(statement, [parameters, 0, 0.0])
        r[1] += 1
        r[2] += time.perf_counter() - debut.pop(id(cursor), time.perf_counter())


with app.app_context():
    event.listen(db.engine, "before_cursor_execute", avant)
    event.listen(db.engine, "after_cursor_execute", apres)


pages = ["/", "/taches?statut=todo", "/taches?statut=done&client=client 1", "/intervenant", "/intervenant/1",
         "/client", "/client/profile/1", "/projets", "/projets?client=client 1&partiel=1", "/projet/profile/1",
         "/intervenant/export"]

client_http = app.test_client()
client_http.post("/login", data={"LoginName": "loadtest0@test.fr", "LoginPassword": "password123"})
for url in pages:
    client_http.get(url)

with app.app_context():
    connexion = db.engine.raw_connection()
    taille = {nom: connexion.execute(f'SELECT count(*) FROM "{nom}"').fetchone()[0]
              for (nom,) in connexion.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    problemes = []
    for sql, (params, nombre, duree) in requetes.items():
        plan = [ligne[-1] for ligne in connexion.execute("EXPLAIN QUERY PLAN " + sql, params or ())]
        scans = [p for p in plan if p.startswith("SCAN ") and "USING" not in p
                 and taille.get(p.split()[1], 0) >= LIGNES_MIN]
        tri = [p for p in plan if "TEMP B-TREE" in p]
        if scans or tri:
            # On rejoue la requête en lisant TOUS ses résultats : avec SQLite, execute() rend la main dès la
            # première ligne trouvée, le reste du parcours se fait pendant la lecture (fetchall)
            t = time.perf_counter()
            for _ in range(3):
                connexion.execute(sql, params or ()).fetchall()
            cout = (time.perf_counter() - t) / 3
            problemes.append((cout * nombre, nombre, sql, plan, scans))

print(f"Tables : " + ", ".join(f"{n} {t}" for n, t in sorted(taille.items(), key=lambda x: -x[1]) if t >= LIGNES_MIN))
print(f"\n{len(problemes)} requête(s) qui lisent une grosse table en entier, de la plus coûteuse à la moins coûteuse :")
for duree, nombre, sql, plan, scans in sorted(problemes, key=lambda p: -p[0]):
    resume = " ".join(sql.split())
    print(f"\n  {1000 * duree / nombre:7.1f} ms × {nombre}  {resume[:150]}{'…' if len(resume) > 150 else ''}")
    for ligne in plan:
        print(f"      {'⚠ ' if ligne in scans or 'TEMP B-TREE' in ligne else '  '}{ligne}")
