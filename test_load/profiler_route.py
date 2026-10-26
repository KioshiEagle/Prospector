"""Profile UNE route avec cProfile : quelles fonctions prennent le temps pendant cette requête.

Usage, depuis la racine du projet :
    python test_load/profiler_route.py GET /intervenant
    python test_load/profiler_route.py POST /login
    python test_load/profiler_route.py POST /login --suivre     # suit la redirection, comme Locust

Options :
    -n N       nombre de requêtes profilées (défaut 5)
    --suivre   suivre les redirections (Locust le fait : son temps inclut la page d'arrivée)
    --top N    nombre de fonctions affichées (défaut 25)

Le profil complet est enregistré dans test_load/resultats/profil_<route>.prof,
à ouvrir avec :  snakeviz test_load/resultats/profil_<route>.prof
"""
import argparse
import cProfile
import os
import pstats
import sys
import time

DOSSIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(DOSSIER))

from app import app

IDENTIFIANTS = {"LoginName": "loadtest0@test.fr", "LoginPassword": "password123"}

parser = argparse.ArgumentParser()
parser.add_argument("methode", choices=["GET", "POST"])
parser.add_argument("route")
parser.add_argument("-n", type=int, default=5)
parser.add_argument("--suivre", action="store_true")
parser.add_argument("--top", type=int, default=25)
args = parser.parse_args()

client = app.test_client()
if args.route == "/login":
    donnees = IDENTIFIANTS
else:
    # Connexion faite AVANT le profilage pour ne mesurer que la route demandée
    client.post("/login", data=IDENTIFIANTS)
    donnees = None


def requete():
    return client.open(args.route, method=args.methode, data=donnees, follow_redirects=args.suivre)


requete()  # échauffement : premier chargement des templates, connexions SQL...

profil = cProfile.Profile()
durees = []
for _ in range(args.n):
    t = time.perf_counter()
    profil.enable()
    r = requete()
    profil.disable()
    durees.append(time.perf_counter() - t)

print(f"{args.methode} {args.route} → {r.status_code}   "
      f"{args.n} requêtes, moyenne {sum(durees) / len(durees) * 1000:.0f} ms (avec le surcoût du profileur)\n")

os.makedirs(os.path.join(DOSSIER, "resultats"), exist_ok=True)
fichier = os.path.join(DOSSIER, "resultats", f"profil_{args.route.strip('/').replace('/', '_') or 'accueil'}.prof")
profil.dump_stats(fichier)

stats = pstats.Stats(profil).strip_dirs()  # noms de fichiers courts : app.py, auth.py, scrypt...
stats.sort_stats("cumulative").print_stats(args.top)
print(f"Profil complet : snakeviz {os.path.relpath(fichier)}")
