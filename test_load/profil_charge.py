"""Configuration gunicorn qui profile le worker pendant tout un test de charge (cProfile).

Usage, depuis la racine du projet :
    gunicorn -w 1 -b 127.0.0.1:5000 -c test_load/profil_charge.py app:app
    # ... lancer le test Locust, puis arrêter gunicorn (Ctrl+C) : le profil est écrit à l'arrêt
    python test_load/analyser_profil.py

Le worker est synchrone (1 seul thread) : cProfile ne voit que le thread où il est activé, il voit donc tout.
Les temps sont gonflés par le profileur ; ce sont les proportions qui comptent.
"""
import cProfile
import os

FICHIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resultats", "charge.prof")


def post_fork(server, worker):
    worker.profil = cProfile.Profile()
    worker.profil.enable()


def worker_exit(server, worker):
    worker.profil.disable()
    os.makedirs(os.path.dirname(FICHIER), exist_ok=True)
    worker.profil.dump_stats(FICHIER)
