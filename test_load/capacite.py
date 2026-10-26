"""Cherche le nombre maximal d'utilisateurs simultanés qui respecte les critères (p95, p99, erreurs).

Le serveur doit déjà tourner. Pour chaque palier, on lance Locust, on attend que tous les utilisateurs
soient arrivés (les statistiques sont alors remises à zéro), puis on mesure pendant MESURE secondes.
On double le nombre d'utilisateurs tant que les critères sont respectés, puis on affine par dichotomie.

Usage, depuis la racine du projet :
    python test_load/capacite.py --host http://127.0.0.1:5000 [--depart 250] [--precision 0.1]
"""
import argparse
import csv
import os
import subprocess
import sys

DOSSIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DOSSIER)
from criteres import CRITERES  # mêmes seuils que la page /criteres

parser = argparse.ArgumentParser()
parser.add_argument("--host", default="http://127.0.0.1:5000")
parser.add_argument("--depart", type=int, default=250)
parser.add_argument("--precision", type=float, default=0.1, help="écart relatif visé entre le dernier palier réussi et le premier raté")
parser.add_argument("--arrivee", type=int, default=20, help="nouveaux utilisateurs par seconde pendant la montée")
parser.add_argument("--mesure", type=int, default=60, help="durée de la mesure, une fois tout le monde arrivé (s)")
parser.add_argument("--nom", default="capacite", help="préfixe des fichiers de résultats")
args = parser.parse_args()


def palier(utilisateurs):
    """Lance un test à ce nombre d'utilisateurs et renvoie (réussi, résumé)."""
    csv_prefixe = os.path.join(DOSSIER, "resultats", f"{args.nom}_{utilisateurs}")
    duree = utilisateurs // args.arrivee + args.mesure + 5
    subprocess.run(
        ["locust", "-f", os.path.join(DOSSIER, "locustfile.py"), "--headless", "-H", args.host,
         "-u", str(utilisateurs), "-r", str(args.arrivee), "-t", f"{duree}s", "--reset-stats",
         "--csv", csv_prefixe, "--only-summary"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    with open(f"{csv_prefixe}_stats.csv") as f:
        total = next(ligne for ligne in csv.DictReader(f) if ligne["Name"] == "Aggregated")
    requetes = int(total["Request Count"]) or 1
    mesures = {"p95": float(total["95%"]), "p99": float(total["99%"]), "erreurs": int(total["Failure Count"]) / requetes}
    reussi = all(mesures[k] <= CRITERES[k] for k in CRITERES)
    resume = (f"{utilisateurs:6d} utilisateurs : {float(total['Requests/s']):6.1f} req/s  médiane {total['Median Response Time']:>5} ms  "
              f"p95 {mesures['p95']:6.0f} ms  p99 {mesures['p99']:6.0f} ms  erreurs {100 * mesures['erreurs']:.2f} %  "
              f"{'✅' if reussi else '❌'}")
    print(resume, flush=True)
    return reussi


reussi_max, rate_min = 0, None
n = args.depart
while rate_min is None:                      # 1. on double jusqu'au premier échec
    if palier(n):
        reussi_max, n = n, n * 2
    else:
        rate_min = n
while reussi_max and (rate_min - reussi_max) / reussi_max > args.precision:   # 2. dichotomie
    milieu = (reussi_max + rate_min) // 2
    if palier(milieu):
        reussi_max = milieu
    else:
        rate_min = milieu

print(f"\nCapacité : environ {reussi_max} utilisateurs simultanés (échec à {rate_min})" if reussi_max
      else f"\nMême {rate_min} utilisateurs ne respectent pas les critères : baisser --depart")
