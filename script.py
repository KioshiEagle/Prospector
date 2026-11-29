# init_data.py

from extensions import db
from models import Role # Importe ta classe Role

def create_initial_roles(app):
    # Assure-toi que l'application est dans le contexte pour accéder à la BDD
    with app.app_context():
        # Définis les rôles à ajouter
        roles_data = [
            {'name': 'Administrateur', 'slug': 'admin'},
            {'name': 'Membre', 'slug': 'member'},
            {'name': 'Intervenant', 'slug': 'intervenant'},
        ]
        
        for role_info in roles_data:
            # Vérifie si le rôle existe déjà pour éviter les doublons
            if not Role.query.filter_by(slug=role_info['slug']).first():
                new_role = Role(name=role_info['name'], slug=role_info['slug'])
                db.session.add(new_role)
        
        db.session.commit()
        print("Rôles initiaux créés/vérifiés.")


# Pour l'exécuter, tu l'appelles depuis ton app.py ou une console
# Exemple :
# from init_data import create_initial_roles
# create_initial_roles(app) # à appeler une fois après la création de la BDD