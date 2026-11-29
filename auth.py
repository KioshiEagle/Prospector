from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required
from werkzeug.security import generate_password_hash, check_password_hash
from models import User, Role
from extensions import db, google_blueprint
from flask_dance.contrib.google import google, make_google_blueprint
from flask_dance.consumer import oauth_authorized, oauth_error
import random
import string 
import os
auth = Blueprint("auth", __name__)

os.environ['OAUTHLIB_INSECURE_TRANSPORT'] = '1'

@oauth_authorized.connect_via(google_blueprint)
def google_logged_in(blueprint, token):
    if not google.authorized:
        flash("Erreur d'authentification Google.", "erreur")
        return redirect(url_for("auth.login"))
    resp = google.get("/oauth2/v2/userinfo")

    
    if not resp.ok:
        flash("Impossible de récupérer vos informations Google.", "erreur")
        return redirect(url_for("auth.login"))

    google_info = resp.json()
    email = google_info["email"]
    
    name = google_info.get("name", email.split('@')[0]) 

    user = User.query.filter_by(email=email).first()

    if not user:
        alphabet = string.ascii_letters + string.digits
        random_password = ''.join(random.choice(alphabet) for i in range(12))
        base_username = email.split('@')[0]
        username = base_username
        compteur = 1
        while User.query.filter_by(username=username).first():
            username = f"{base_username}{compteur}"
            compteur += 1

        new_user = User(
            email=email,
            name=name,
            username=username,
            password=generate_password_hash(random_password),
        )
        role_defaut = Role.query.filter_by(slug='member').first()
        new_user.role = role_defaut
        
        db.session.add(new_user)
        db.session.commit()
        
        user = new_user
        flash("Compte créé via Google avec succès !")
    login_user(user)
    
    return redirect(url_for("home"))




@auth.route("/login")
def login():
    return render_template("login.html")


@auth.route("/login", methods = ["POST"])
def login_post():
    email = request.form.get("LoginName")
    password = request.form.get("LoginPassword")
    remember = True if request.form.get("LoginRemember") else False 
    
    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password, password):
        flash("Faites attention il y a une erreur")
        return redirect(url_for("auth.login"))
    
    login_user(user, remember=remember)
    return redirect(url_for("home"))

@auth.route("/signup", methods=["POST"])
def register_post():
    username = request.form.get("RegisterUsername")
    name = request.form.get("RegisterName")
    email = request.form.get("RegisterEmail")
    password = request.form.get("RegisterPassword")
    repeat_password = request.form.get("RegisterRepPassword")
    if password != repeat_password:
        flash("Les mots de passe ne correspondent pas")
        return redirect("login")
    agreed = True if request.form.get("RegisterAgreed") else False 
    if not agreed:
        flash("Veuillez accepter les termes")
        return redirect(url_for("auth.login"))
    

    user_email = User.query.filter_by(email = email).first()
    if user_email:
        flash("Cette adresse email est déjà utilisée.", "erreur")
        return redirect(url_for("auth.login"))
    user_username = User.query.filter_by(username=username).first()
    if user_username:
        flash("Ce nom d'utilisateur est déjà pris.", "erreur")
        return redirect(url_for("auth.login"))
    
    new_user = User(email=email, username=username, name=name,password=generate_password_hash(password))
    db.session.add(new_user)
    role_defaut = Role.query.filter_by(slug='member').first()
    new_user.role = role_defaut
    db.session.commit()
    flash("Compte crée avec succès, veuillez vous connecter")


    return redirect(url_for('auth.login'))
@auth.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))




