"""Détecte les N+1 : appelle chaque page GET et compte ses requêtes SQL par table.

Une table interrogée de nombreuses fois pour une seule page est le signe d'une relation lue
dans une boucle sans chargement préalable (selectinload).

Usage, depuis la racine du projet (après seed_users.py --admins) :  python test_load/detecter_n1.py [seuil]
"""
import collections
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import event, func
from app import app
from extensions import db
from models import Client, Intervenant, Intervenant_Competence, Interaction, Projet, Projet_Intervenant

SEUIL = int(sys.argv[1]) if len(sys.argv) > 1 else 5  # au-delà de N requêtes sur une même table : suspect

requetes = collections.Counter()


def compter(conn, cursor, statement, *args):
    table = re.search(r"\bFROM\s+(\w+)", statement)
    requetes[table.group(1) if table else statement.split()[0]] += 1


def le_plus_lie(colonne):
    """L'élément qui a le plus de lignes liées : c'est sur lui qu'un N+1 se voit le mieux."""
    return db.session.query(colonne).group_by(colonne).order_by(func.count().desc()).limit(1).scalar()


with app.app_context():
    event.listen(db.engine, "before_cursor_execute", compter)
    client = le_plus_lie(Projet.client_id) or Client.query.first().id
    client_bavard = le_plus_lie(Interaction.client_id) or client
    projet = le_plus_lie(Projet_Intervenant.projet_id) or Projet.query.first().id
    intervenant = le_plus_lie(Intervenant_Competence.intervenant_id) or Intervenant.query.first().id

pages_membre = [
    "/", "/taches?statut=done", "/profile", "/rgpd",
    "/intervenant", f"/intervenant/{intervenant}", "/intervenant/add", f"/intervenant/edit/{intervenant}",
    "/client", f"/client/profile/{client}", f"/client/profile/{client_bavard}", "/client/add", f"/client/edit/{client}",
    "/projets", f"/projet/profile/{projet}", "/projets/add", f"/projets/edit/{projet}",
    "/matching", "/client/export", "/intervenant/export", "/projets/export",
]
pages_admin = ["/admin/", "/admin/user/", "/admin/role/", "/admin/competence", "/admin/portfolio", "/admin/document",
               "/admin/competence/add"]

for compte, pages in (("loadtest0@test.fr", pages_membre), ("loadadmin0@test.fr", pages_admin)):
    client_http = app.test_client()
    client_http.post("/login", data={"LoginName": compte, "LoginPassword": "password123"})
    for url in pages:
        client_http.get(url)  # premier appel : on laisse les caches se remplir
        requetes.clear()
        r = client_http.get(url)
        total = sum(requetes.values())
        suspects = {t: n for t, n in requetes.items() if n >= SEUIL}
        alerte = "  ⚠ N+1 : " + ", ".join(f"{t} ×{n}" for t, n in sorted(suspects.items(), key=lambda x: -x[1])) if suspects else ""
        print(f"{r.status_code}  {total:5d} requêtes  {url}{alerte}")
