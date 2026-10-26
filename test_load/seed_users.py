"""Crée N comptes membres loadtest<i>@test.fr et A comptes admins loadadmin<i>@test.fr (mot de passe password123).

Usage, depuis la racine du projet :  python test_load/seed_users.py [N] [--admins A]
(défaut : 200 membres, 2 admins)

Les comptes partagent le même hash de mot de passe : seul le temps de création est réduit,
le coût de vérification au login reste identique à un vrai compte.
Insertion en masse : les comptes déjà présents sont repérés en une seule requête.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import insert, select
from werkzeug.security import generate_password_hash
from app import app
from extensions import db
from models import User, Role

parser = argparse.ArgumentParser()
parser.add_argument("membres", type=int, nargs="?", default=200)
parser.add_argument("--admins", type=int, default=2)
args = parser.parse_args()

with app.app_context():
    pwd = generate_password_hash("password123")
    existants = {email for (email,) in db.session.execute(select(User.email))}
    for prefixe, nombre, slug in (("loadtest", args.membres, "member"), ("loadadmin", args.admins, "admin")):
        role = Role.query.filter_by(slug=slug).first()
        nouveaux = [{"email": f"{prefixe}{i}@test.fr", "username": f"{prefixe}{i}", "name": f"{prefixe} {i}",
                     "password": pwd, "role_id": role.id}
                    for i in range(nombre) if f"{prefixe}{i}@test.fr" not in existants]
        if nouveaux:
            db.session.execute(insert(User), nouveaux)
    db.session.commit()
    print("users:", User.query.count())
