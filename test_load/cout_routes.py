"""Part de chaque route dans le travail du serveur, avec le vrai scénario, sans profileur (environ 1 minute).

Principe : un seul utilisateur Locust, sans pause, contre un serveur qui ne traite qu'une requête à la fois
(gunicorn, 1 worker, 1 thread). Aucune requête n'attend une autre : le temps de réponse d'une requête est son coût.
Coût total d'une route = nombre d'appels × temps moyen ; sa part = ce coût / la somme de tous les coûts.

Contrairement à cProfile, rien n'est ralenti ni déformé : c'est la mesure à utiliser pour choisir quoi optimiser.
Ensuite, une mesure de débit (plusieurs utilisateurs, voir RAPPORT.md) confirme le gain.

Usage, depuis la racine du projet, serveur lancé avec UN SEUL thread :
    gunicorn -w 1 -b 127.0.0.1:5150 app:app &
    python test_load/cout_routes.py --host http://127.0.0.1:5150 [--duree 60]
"""
import argparse
import csv
import os
import subprocess
import sys
import tempfile

DOSSIER = os.path.dirname(os.path.abspath(__file__))

parser = argparse.ArgumentParser()
parser.add_argument("--host", default="http://127.0.0.1:5150")
parser.add_argument("--duree", type=int, default=60, help="durée de la mesure (s)")
parser.add_argument("--lignes", type=int, default=25, help="nombre de routes affichées")
args = parser.parse_args()

with tempfile.TemporaryDirectory() as dossier:
    prefixe = os.path.join(dossier, "cout")
    # Seulement des utilisateurs « membre du staff » (les profils rares à effectif fixe sont désactivés)
    env = {**os.environ, "NOWAIT": "1", "N_RESPONSABLES": "0", "N_ADMINS": "0", "N_VISITEURS": "0"}
    # locust installé à côté du Python qui lance ce script (venv), sinon celui du PATH
    locust = os.path.join(os.path.dirname(sys.executable), "locust")
    subprocess.run(
        [locust if os.path.exists(locust) else "locust", "-f", os.path.join(DOSSIER, "locustfile.py"), "--headless", "-H", args.host, "-u", "1", "-r", "1",
         "-t", f"{args.duree + 2}s", "--reset-stats", "--csv", prefixe, "--only-summary"],
        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    with open(f"{prefixe}_stats.csv") as f:
        lignes = [l for l in csv.DictReader(f) if l["Name"] != "Aggregated"]
if not lignes:
    sys.exit("Aucune requête mesurée : le serveur tourne-t-il ?")

routes = []
for l in lignes:
    appels, moyenne = int(l["Request Count"]), float(l["Average Response Time"])
    routes.append((appels * moyenne, appels, moyenne, l["Name"] if l["Name"].startswith(l["Type"]) or l["Type"] == "GET" else f"{l['Type']} {l['Name']}"))
total = sum(r[0] for r in routes)
appels_total = sum(r[1] for r in routes)
echecs = sum(int(l["Failure Count"]) for l in lignes)

print(f"{appels_total} requêtes en {args.duree} s, {echecs} échec(s). Coût moyen d'une requête : "
      f"{total / appels_total:.1f} ms, soit ~{1000 * appels_total / total:.0f} req/s pour un thread qui ne ferait que ça.\n")
print(f"{'part':>6}  {'cumul':>6}  {'appels':>6}  {'moyenne':>9}  route")
cumul = 0
for cout, appels, moyenne, nom in sorted(routes, reverse=True)[:args.lignes]:
    cumul += cout
    print(f"{cout / total * 100:5.1f} %  {cumul / total * 100:5.1f} %  {appels:>6}  {moyenne:7.1f} ms  {nom}")
