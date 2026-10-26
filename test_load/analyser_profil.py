"""Répartit le CPU d'un profil enregistré sous charge (profil_charge.py) par route et par composant.

Usage, depuis la racine du projet :  python test_load/analyser_profil.py [fichier.prof]
"""
import collections
import os
import pstats
import sys

DOSSIER = os.path.dirname(os.path.abspath(__file__))
FICHIER = sys.argv[1] if len(sys.argv) > 1 else os.path.join(DOSSIER, "resultats", "charge.prof")
FICHIERS_DU_PROJET = ("/app.py", "/auth.py", "/main.py", "/models.py", "/decorateurs.py", "/algo.py")

stats = pstats.Stats(FICHIER).stats


def du_projet(fichier):
    return fichier.endswith(FICHIERS_DU_PROJET) and "site-packages" not in fichier


def composant(cle, profondeur=0):
    fichier, _, fonction = cle
    if fonction == "<built-in method select.select>" or "gunicorn" in fichier:
        return None  # le worker attend la requête suivante : ce n'est pas du CPU consommé
    if "scrypt" in fonction or "_hashlib" in fonction:
        return "Hachage du mot de passe (scrypt, C)"
    if "sqlite3" in fonction or "sqlite3" in fichier:
        return "SQLite (moteur C)"
    if fichier == "~" and profondeur < 3:
        # Fonction intégrée de Python (getattr, join...) : on la rattache à son plus gros appelant
        appelants = stats[cle][4]
        if appelants:
            return composant(max(appelants.items(), key=lambda a: a[1][2])[0], profondeur + 1)
    if "sqlalchemy" in fichier:
        return "SQLAlchemy (ORM : lignes → objets)"
    if "jinja2" in fichier or "markupsafe" in fichier or fichier.endswith(".html"):
        return "Jinja (templates → HTML)"
    if "wtforms" in fichier or "flask_wtf" in fichier:
        return "WTForms (formulaires)"
    if any(x in fichier for x in ("flask", "werkzeug", "itsdangerous")):
        return "Flask / Werkzeug / sessions"
    if du_projet(fichier):
        return "Code du projet"
    return "Python (bibliothèque standard)"


composants = collections.Counter()
for cle, (_, _, temps_propre, _, _) in stats.items():
    nom = composant(cle)
    if nom:
        composants[nom] += temps_propre
total = sum(composants.values())

# Une route = une fonction de vue du projet appelée par Flask (dispatch_request)
routes = []
for (fichier, _, fonction), (_, appels, _, temps_cumule, appelants) in stats.items():
    est_une_vue = fichier.endswith(("/app.py", "/auth.py", "/main.py")) and du_projet(fichier)
    if est_une_vue and any(a[2] in ("dispatch_request", "decorateur_function") for a in appelants):
        if fonction != "decorateur_function":
            routes.append((temps_cumule, appels, fonction))

print(f"CPU consommé pendant le test : {total:.1f} s (sous profileur)\n")
print("== Par route")
for temps, appels, fonction in sorted(routes, reverse=True):
    if temps / total >= 0.002:
        print(f"  {100 * temps / total:5.1f} %  {appels:6d} appels  {1000 * temps / appels:7.1f} ms/appel  {fonction}")
print("\n== Par composant")
for nom, temps in composants.most_common():
    print(f"  {100 * temps / total:5.1f} %  {nom}")
