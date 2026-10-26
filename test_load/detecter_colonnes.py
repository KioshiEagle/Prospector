"""Repère les pages où l'on pourrait charger seulement des colonnes (tuples) au lieu d'objets ORM complets.

Pour chaque page GET, on observe pendant la requête :
  - combien d'objets de chaque modèle SQLAlchemy sont créés (événement « load ») ;
  - quels attributs de ces objets les templates lisent (on intercepte Environment.getattr de Jinja) ;
  - si ces attributs sont de simples colonnes ou des relations ;
  - si un objet est modifié (session « dirty / new / deleted »).

Un modèle est candidat s'il est chargé en nombre, jamais modifié, et que le template n'en lit que des colonnes.
Le code Python des vues n'est PAS observé (seuls les templates le sont) : vérifier la vue avant de modifier.

Usage, depuis la racine du projet (après seed_users.py --admins) :  python test_load/detecter_colonnes.py [seuil]
"""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import event, inspect
from app import app
from extensions import db

SEUIL = int(sys.argv[1]) if len(sys.argv) > 1 else 50  # en dessous de N objets, le gain est négligeable

objets_charges = collections.Counter()           # modèle → nombre d'objets créés
attributs_lus = collections.defaultdict(set)     # modèle → attributs lus par les templates
modifies = set()                                 # modèles dont un objet a été modifié


@event.listens_for(db.Model, "load", propagate=True)
def compter_chargement(objet, _contexte):
    objets_charges[type(objet).__name__] += 1


getattr_jinja = app.jinja_env.getattr


def getattr_espion(objet, attribut):
    if isinstance(objet, db.Model):
        attributs_lus[type(objet).__name__].add(attribut)
    return getattr_jinja(objet, attribut)


app.jinja_env.getattr = getattr_espion  # les templates compilés appellent environment.getattr(objet, "nom")


@app.after_request
def noter_modifications(reponse):
    for objet in list(db.session.dirty) + list(db.session.new) + list(db.session.deleted):
        modifies.add(type(objet).__name__)
    return reponse


def nature(modele, attribut):
    mapper = inspect(next(m for m in db.Model.registry.mappers if m.class_.__name__ == modele))
    if attribut in mapper.relationships:
        return "relation"
    if attribut in mapper.columns:
        return "colonne"
    return "méthode/propriété"


pages = ["/", "/taches?statut=done", "/intervenant", "/intervenant/1", "/client", "/client/profile/1",
         "/projets", "/projet/profile/1", "/matching", "/profile"]

client_http = app.test_client()
client_http.post("/login", data={"LoginName": "loadtest0@test.fr", "LoginPassword": "password123"})
for url in pages:
    objets_charges.clear(), attributs_lus.clear(), modifies.clear()
    with app.app_context():
        client_http.get(url)
    print(f"\n{url}")
    for modele, nombre in objets_charges.most_common():
        lus = attributs_lus.get(modele, set())
        relations = sorted(a for a in lus if nature(modele, a) == "relation")
        autres = sorted(a for a in lus if nature(modele, a) == "méthode/propriété")
        colonnes = sorted(a for a in lus if nature(modele, a) == "colonne")
        if modele in modifies:
            verdict = "modifié pendant la requête : garder l'ORM"
        elif relations or autres:
            verdict = f"relations/méthodes lues ({', '.join(relations + autres)}) : garder l'ORM ou écrire une jointure"
        elif not lus:
            verdict = "lu seulement par le code Python : vérifier la vue"
        elif nombre < SEUIL:
            verdict = "peu d'objets : gain négligeable"
        else:
            verdict = f"✅ CANDIDAT : select({', '.join(colonnes)})"
        print(f"  {nombre:5d} × {modele:24} {verdict}")
