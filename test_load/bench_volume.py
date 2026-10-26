"""Temps de réponse côté serveur de chaque page (1 seul utilisateur) + nombre de requêtes SQL.

Usage, depuis la racine du projet (après seed_users.py) :  python test_load/bench_volume.py
"""
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import event
from app import app
from extensions import db

n_sql = 0


def compter(*args):
    global n_sql
    n_sql += 1


with app.app_context():
    event.listen(db.engine, "before_cursor_execute", compter)

c = app.test_client()
c.post("/login", data={"LoginName": "loadtest0@test.fr", "LoginPassword": "password123"})
for url in ["/", "/intervenant", "/projets", "/client", "/matching"]:
    ts = []
    for _ in range(3):
        n_sql = 0
        t = time.perf_counter()
        r = c.get(url)
        ts.append(time.perf_counter() - t)
    print(f"  {url:14s} {r.status_code}  {statistics.median(ts) * 1000:9.0f} ms   "
          f"{n_sql:6d} requêtes SQL   {len(r.data) // 1024:6d} Ko")
