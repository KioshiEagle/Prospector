"""Crée N comptes de test loadtest<i>@test.fr / password123 (200 par défaut).

Les comptes partagent le même hash de mot de passe : seul le temps de création est réduit,
le coût de vérification au login reste identique à un vrai compte.

Usage, depuis la racine du projet :  python test_load/seed_users.py [N]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from werkzeug.security import generate_password_hash
from app import app
from extensions import db
from models import User, Role

n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
with app.app_context():
    role = Role.query.filter_by(slug="member").first()
    pwd = generate_password_hash("password123")
    for i in range(n):
        email = f"loadtest{i}@test.fr"
        if not User.query.filter_by(email=email).first():
            db.session.add(User(email=email, username=f"loadtest{i}", name=f"Load {i}", password=pwd, role=role))
    db.session.commit()
    print("users:", User.query.count())
