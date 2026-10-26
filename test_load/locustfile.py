"""Scénario Locust : un membre du staff se connecte puis navigue dans l'application.

Lancer depuis la racine du projet, serveur démarré :
    locust -f test_load/locustfile.py -H http://127.0.0.1:5000

Variables d'environnement :
    WAIT_MIN / WAIT_MAX  temps de réflexion entre deux clics, en secondes (défaut 5 / 15)
    NOWAIT=1             aucune pause (mesure du débit maximal)
    DB_PATH              base SQLite où lire les identifiants (défaut instance/database.db)
    N_RESPONSABLES       nombre d'utilisateurs qui lancent le matching (défaut 2), inclus dans le total -u
"""
import os
import random
import sqlite3
from locust import HttpUser, task, between, constant

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.getenv("DB_PATH", os.path.join(RACINE, "instance", "database.db"))

# On lit les identifiants qui existent vraiment, pour répartir les requêtes sur toute la base
# (viser toujours les mêmes lignes fausse le test : cache trop efficace ou contention artificielle).
with sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True) as cx:
    def ids(table):
        return [r[0] for r in cx.execute(f"SELECT id FROM {table}")]
    INTERVENANTS, CLIENTS, PROJETS, TACHES = ids("intervenants"), ids("clients"), ids("projets"), ids("taches")
    COMPTES = [r[0] for r in cx.execute("SELECT email FROM user WHERE email LIKE 'loadtest%'")]
if not COMPTES:
    raise SystemExit("Aucun compte de test : lancer d'abord python test_load/seed_users.py")


class Connecte(HttpUser):
    abstract = True

    def on_start(self):
        with self.client.post("/login", data={"LoginName": random.choice(COMPTES), "LoginPassword": "password123"},
                              name="POST /login", catch_response=True) as r:
            if "/login" in r.url:
                r.failure("login échoué")


class Responsable(Connecte):
    """Lance le matching de temps en temps (toutes les 1 à 5 min), quel que soit le nombre d'utilisateurs."""
    fixed_count = int(os.getenv("N_RESPONSABLES", 2))
    wait_time = between(60, 300)

    @task
    def matching(self):
        self.client.get("/matching")


class Utilisateur(Connecte):
    wait_time = constant(0) if os.getenv("NOWAIT") else between(float(os.getenv("WAIT_MIN", 5)),
                                                                  float(os.getenv("WAIT_MAX", 15)))

    # Poids = journée type d'un membre du staff : on consulte surtout des fiches,
    # on parcourt les listes de temps en temps.
    @task(4)
    def dashboard(self):
        self.client.get("/", name="/ (dashboard)")

    @task(4)
    def fiche_intervenant(self):
        self.client.get(f"/intervenant/{random.choice(INTERVENANTS)}", name="/intervenant/[id]")

    @task(2)
    def fiche_client(self):
        self.client.get(f"/client/profile/{random.choice(CLIENTS)}", name="/client/profile/[id]")

    @task(2)
    def fiche_projet(self):
        self.client.get(f"/projet/profile/{random.choice(PROJETS)}", name="/projet/profile/[id]")

    @task(2)
    def intervenants(self):
        self.client.get("/intervenant")

    @task(2)
    def projets(self):
        self.client.get("/projets")

    @task(1)
    def clients(self):
        self.client.get("/client")

    @task(2)
    def maj_tache(self):
        self.client.post("/task/update", json={"task_id": random.choice(TACHES),
                                               "status": random.choice(["todo", "doing", "done"])})
