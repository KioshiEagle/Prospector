import os
from flask import Flask, render_template, abort, redirect, url_for, flash, request, Blueprint, make_response, jsonify
from jinja2 import TemplateNotFound
from extensions import db, admin, google_blueprint
from forms import *
from wtforms import FieldList
from flask_login import LoginManager, login_required, current_user
from flask_migrate import Migrate
from decorateurs import auth_role
from flask_admin.contrib.sqla import ModelView
from io import TextIOWrapper
from datetime import datetime
import io 
import csv  
from models import *
from auth import auth 
from main import main as main_blueprint 
app = Flask(__name__)

app.register_blueprint(google_blueprint, url_prefix="/login")
app.register_blueprint(auth, url_prefix="/")

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SECRET_KEY'] = 'test'
app.config['UPLOAD_FOLDER'] = 'static/uploads'


os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"
db.init_app(app)
admin.init_app(app)
migrate = Migrate(app, db)

admin.add_view(UserView(User, db.session))
admin.add_view(ModelView(Role,db.session))
#Config FLask-Login
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.init_app(app)

#Chargement Utilisateurs 

@login_manager.user_loader 
def load_user(user_id):
    return User.query.get(int(user_id))
#Enregistrement blueprints



app.register_blueprint(main_blueprint)

# Dictionnaire pour mapper les noms de modèles à leurs classes
MODELES_DISPONIBLES = {
    'competence': Competence, 
    'portfolio': Portfolio,
    'document': Document,
}

with app.app_context():
    db.create_all()
    sql_filename = "init_bdd.sql"
    try:
        with open(sql_filename, 'r', encoding='utf-8') as file:
            sql_script = file.read()
        with app.app_context():
            connection = db.engine.raw_connection()
            try:
                cursor = connection.cursor()
                cursor.executescript(sql_script)
                connection.commit()
                print(f"Succès : Le fichier '{sql_filename}' a été importé.")
            except Exception as e:
                connection.rollback()
                raise e
            finally:
                connection.close()
    except Exception as e:
            pass
    

@app.route('/')
@auth_role("member")
def home():
    if current_user.is_authenticated:
        projets = Projet.query.all()
        intervenants = Intervenant.query.all()
        todos = Tache.query.filter_by(status='todo').all()
        doings = Tache.query.filter_by(status='doing').all()
        dones = Tache.query.filter_by(status='done').all()
        clients = Client.query.all()
        stats = {
            'clients' : Client.query.count(),
            'projets' : len(projets),
            'intervenants' : len(intervenants),
            'taches_doing' : len(doings)
        }
        return render_template("dashboard.html",stats=stats,projets=projets,intervenants=intervenants,todos=todos,doings=doings,dones=dones,clients=clients)
    return render_template("login.html")

@app.route('/task/update', methods=['POST'])
@auth_role("member")
def update_task():
    data = request.json
    task_id = data.get('task_id')
    new_status = data.get('status')
    
    tache = Tache.query.get(task_id)
    if tache:
        tache.status = new_status
        db.session.commit()
        return jsonify("Succès")
    return jsonify("Erreur"), 400
@app.route('/task/add', methods=['POST'])
@auth_role("member")
def add_task():
    name = request.form.get('name')
    description = request.form.get('description')
    projet_id = request.form.get('projet_id')
    intervenant_id = request.form.get('intervenant_id')
    end_date_str = request.form.get('end_date')
    #Pas le bon format de date par défaut
    end_date = None
    if end_date_str:
        try:
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        except:
            pass
    if intervenant_id == "":
        intervenant_id = None
    nouvelle_tache = Tache(
        name=name,
        description=description,
        status='todo',
        projet_id=projet_id,
        intervenant_id=intervenant_id,
        end_date=end_date
    )
    db.session.add(nouvelle_tache)
    db.session.commit()
    return redirect(url_for('home'))

@app.route('/task/edit', methods=['POST'])
@auth_role("member")
def edit_task():
    task_id = request.form.get('task_id')
    tache = Tache.query.get(task_id)
    if tache:
        tache.name = request.form.get('name')
        tache.description = request.form.get('description')
        
        intervenant_id = request.form.get('intervenant_id')
        if intervenant_id == "":
            tache.intervenant_id = None
        else:
            tache.intervenant_id = intervenant_id

        date_str = request.form.get('end_date')
        if date_str:
            try:
                tache.end_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            except:
                pass 
        else:
            tache.end_date = None 

        db.session.commit()
    
    return redirect(url_for('home'))
@app.route('/task/delete', methods=['POST'])
@auth_role("member")
def delete_task():
    task_id = request.form.get('task_id')
    tache = Tache.query.get(task_id)
    if tache:
        db.session.delete(tache)
        db.session.commit()
    return redirect(url_for('home'))
@app.route("/profile")
@auth_role("member")
def profile():
    return render_template("profile.html", name=current_user.name)









@app.route("/rgpd", methods=["GET"])
@auth_role("member")
def rgpd():
    return render_template("rgpd.html")


@app.route('/intervenant')
@auth_role("member")
def read_intervenants():
    intervenants = Intervenant.query.all()
    toutes_competences = Competence.query.all()
    return render_template(
        'intervenants.html',
        intervenants=intervenants,
        liste_competences=toutes_competences
    )

@app.route('/intervenant/<int:intervenant_id>')
def intervenant_profile(intervenant_id):
    intervenant = Intervenant.query.get_or_404(intervenant_id)
    return render_template('intervenant_profile.html', intervenant=intervenant)


@app.route('/intervenant/add', methods=['GET', 'POST'])
@auth_role("member")
def create_intervenant():
    form = IntervenantForm()
    if form.validate_on_submit():    
        intervenant = Intervenant(
            nom=form.nom.data,
            prenom=form.prenom.data,
            email=form.email.data,
            phone=form.phone.data,
            statut=form.statut.data,
            school_year=form.school_year.data,
            major=form.major.data,
            disponibilite=form.disponibilite.data
        )
        db.session.add(intervenant)
        db.session.flush()

        for entry in form.competences.entries:
            comp = Intervenant_Competence(
                competence_id=entry.form.competence_id.data,
                niveau_competence=entry.form.niveau_competence.data
            )
            intervenant.competences.append(comp)
            
        for entry in form.portfolios.entries:
            port = Intervenant_Portfolio(                
                portfolio_id=entry.form.portfolio_id.data,
                url=entry.form.url.data
            )
            intervenant.portfolios.append(port)

        for entry in form.documents.entries:
            f = entry.form.document.data
            filename = None
            if f:
                filename = f.filename
                f.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            
            doc = Intervenant_Document(
                document_id=entry.form.document_id.data,
                filename=filename
            )
            intervenant.documents.append(doc)
        db.session.commit()
        flash('Intervenant ajouté avec succès!', 'success')
        return redirect(url_for('read_intervenants'))
    return render_template('edit_intervenant.html', form=form, title="Ajouter un Intervenant")

@app.route('/intervenant/edit/<int:intervenant_id>', methods=['GET', 'POST'])
@auth_role("member")
def edit_intervenant(intervenant_id):
    intervenant = Intervenant.query.get_or_404(intervenant_id)
    form = IntervenantForm(obj=intervenant)

    if form.validate_on_submit():
        try:
            intervenant.nom = form.nom.data
            intervenant.prenom = form.prenom.data
            intervenant.email = form.email.data
            intervenant.phone = form.phone.data
            intervenant.statut = form.statut.data
            intervenant.school_year = form.school_year.data
            intervenant.major = form.major.data
            intervenant.disponibilite = form.disponibilite.data
            intervenant.competences.clear()
            intervenant.portfolios.clear()
            intervenant.documents.clear()
            db.session.flush()
            for entry in form.competences.entries:
                comp = Intervenant_Competence(                    
                    competence_id=entry.form.competence_id.data,
                    niveau_competence=entry.form.niveau_competence.data
                )
                intervenant.competences.append(comp)
                
            for entry in form.portfolios.entries:
                port = Intervenant_Portfolio(                    
                    portfolio_id=entry.form.portfolio_id.data,
                    url=entry.form.url.data
                )
                intervenant.portfolios.append(port)

            for entry in form.documents.entries:
                f = entry.form.document.data
                filename = None
                if f:
                    filename = f.filename
                    f.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))  
                doc = Intervenant_Document(
                    document_id=entry.form.document_id.data,
                    filename=filename
                )
                intervenant.documents.append(doc)
            
            db.session.commit()
            flash('Intervenant mis à jour avec succès!', 'success')
            return redirect(url_for('read_intervenants'))
        except Exception as e:
            db.session.rollback()
            flash(f'Erreur lors de la mise à jour : {e}', 'danger')
    return render_template('edit_intervenant.html', form=form, title=f"Modifier {intervenant.prenom} {intervenant.nom}")

@app.route('/intervenant/delete/<int:intervenant_id>', methods=['POST'])
@auth_role("member")
def delete_intervenant(intervenant_id):
    intervenant = Intervenant.query.get_or_404(intervenant_id)
    try:
        db.session.delete(intervenant)
        db.session.commit()
        flash('Intervenant supprimé avec succès!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la suppression de l\'intervenant : {e}', 'danger')
    return redirect(url_for('read_intervenants'))

# /admin/competence
@app.route('/admin/<string:nom_modele>')
@auth_role("admin")
def lister_elements(nom_modele):
    Modele = MODELES_DISPONIBLES.get(nom_modele)
    if not Modele:
        abort(404)
    elements = Modele.query.all()
    titre = f"Gestion des {nom_modele.capitalize()}s"
    return render_template('list_items.html', elements=elements, nom_modele=nom_modele, titre=titre)

@app.route('/admin/<string:nom_modele>/add', methods=['GET', 'POST'])
@auth_role("admin")
def ajouter_element(nom_modele):
    Modele = MODELES_DISPONIBLES.get(nom_modele)
    if not Modele:
        abort(404)
    Formulaire = create_form_from_model(Modele)
    form = Formulaire()
    if form.validate_on_submit():
        element = Modele()
        form.populate_obj(element)
        try:
            db.session.add(element)
            db.session.commit()
            flash(f'{nom_modele.capitalize()} ajouté avec succès!', 'success')
            return redirect(url_for('lister_elements', nom_modele=nom_modele))
        except Exception as e:
            db.session.rollback()
            flash(f'Erreur lors de l\'ajout : {e}', 'danger')

    titre = f"Ajouter un(e) {nom_modele.capitalize()}"
    return render_template('edit_item.html', form=form, titre=titre)


@app.route("/intervenant/import", methods=["POST"])
@auth_role("member")
def import_intervenant():
    form = UploadIntervenantForm(meta={'csrf': False})
    if form.validate_on_submit():
        file = form.file.data 
        csv_file = TextIOWrapper(file, encoding='utf-8-sig')
        csv_reader = csv.DictReader(csv_file, delimiter=';')
        
        for row in csv_reader:
            try:
                exists = Intervenant.query.filter_by(email=row.get('email')).first()
                if not exists:
                    intervenant = Intervenant(
                        nom=row.get('nom'),
                        prenom=row.get('prenom'),
                        email=row.get('email'),
                        phone=row.get('phone'),
                        statut=row.get('statut'),
                        school_year=row.get('school_year'),
                        major=row.get('major'),
                        disponibilite=int(row.get('disponibilite', 0))
                    )
                    db.session.add(intervenant)
            except Exception as e:
                print(f"Erreur ligne {row}: {e}")
                
        db.session.commit()
        flash("Import des intervenants terminé !", "success")
    else: 
        flash("Erreur lors de l'import (Fichier manquant ou invalide)", "danger")
    return redirect(url_for("read_intervenants"))

@app.route("/intervenant/export")
@auth_role("member")
def export_intervenant():
    intervenants = Intervenant.query.all()
    output = io.StringIO()
    output.write("\ufeff") 
    ecriture = csv.writer(output, delimiter=";")
    categories = ['nom', 'prenom', 'email', 'phone', 'statut', 'school_year', 'major', 'disponibilite']
    ecriture.writerow(categories)
    
    for i in intervenants: 
        ecriture.writerow([
            i.nom, i.prenom, i.email, i.phone, 
            i.statut, i.school_year, i.major, i.disponibilite
        ])
        
    output.seek(0)
    reponse = make_response(output.getvalue())
    reponse.headers["Content-Disposition"] = "attachment; filename=export_intervenants.csv"
    reponse.headers["Content-type"] = "text/csv"
    return reponse




@app.route('/admin/<string:nom_modele>/edit/<int:element_id>', methods=['GET', 'POST'])
@auth_role("admin")
def modifier_element(nom_modele, element_id):
    Modele = MODELES_DISPONIBLES.get(nom_modele)
    if not Modele:
        abort(404)
    
    element = Modele.query.get_or_404(element_id)
    Formulaire = create_form_from_model(Modele)
    form = Formulaire(obj=element)
    if form.validate_on_submit():
        form.populate_obj(element)
        try:
            db.session.commit()
            flash(f'{nom_modele.capitalize()} mis à jour avec succès!', 'success')
            return redirect(url_for('lister_elements', nom_modele=nom_modele))
        except Exception as e:
            db.session.rollback()
            flash(f'Erreur lors de la mise à jour : {e}', 'danger')
    titre = f"Modifier un(e) {nom_modele.capitalize()}"
    return render_template('edit_item.html', form=form, titre=titre)

@app.route('/admin/<string:nom_modele>/delete/<int:element_id>', methods=['POST'])
@auth_role("admin")
def supprimer_element(nom_modele, element_id):
    Modele = MODELES_DISPONIBLES.get(nom_modele)
    if not Modele:
        abort(404)
        
    element = Modele.query.get_or_404(element_id)
    try:
        db.session.delete(element)
        db.session.commit()
        flash(f'{nom_modele.capitalize()} supprimé avec succès!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la suppression : {e}', 'danger')
    return redirect(url_for('lister_elements', nom_modele=nom_modele))

@app.route('/client')
@auth_role("member")
def read_client():
    client = Client.query.all()
    return render_template('client.html', clients=client)

@app.route('/client/<int:client_id>')
def client_profile(client_id):
    client = Client.query.get_or_404(client_id)
    return render_template('client_profile.html', client=client)

@app.route('/client/add', methods=['GET', 'POST'])
@auth_role("member")
def create_client():
    form = ClientForm()
    if form.validate_on_submit():    
        client = Client(
            company_name=form.company_name.data,
            contact_name=form.contact_name.data,
            email=form.email.data,
            phone=form.phone.data,
            address=form.address.data,
            zip_code=form.zip_code.data,
            website=form.website.data,
            activity_sector = form.activity_sector.data,
            city = form.city.data 
        )
        db.session.add(client)
        db.session.flush()

        db.session.commit()
        flash('Client ajouté avec succès!', 'success')
        return redirect(url_for('read_client'))
    return render_template('edit_client.html', form=form, title="Ajouter un Intervenant")

@app.route('/client/edit/<int:client_id>', methods=['GET', 'POST'])
@auth_role("member")
def edit_client(client_id):
    client = Client.query.get_or_404(client_id)
    form = ClientForm(obj=client)

    if form.validate_on_submit():
        try:
            client.company_name=form.company_name.data
            client.contact_name=form.contact_name.data
            client.email=form.email.data
            client.phone=form.phone.data
            client.address=form.address.data
            client.zip_code=form.zip_code.data
            client.website=form.website.data
            client.activity_sector = form.activity_sector.data
            client.city = form.city.data 

            db.session.flush()
            
            db.session.commit()
            flash('Client mis à jour avec succès!', 'success')
            return redirect(url_for('read_client'))
        except Exception as e:
            db.session.rollback()
            flash(f'Erreur lors de la mise à jour : {e}', 'danger')
    return render_template('edit_client.html', form=form, title=f"Modifier {client.company_name}")

@app.route('/client/delete/<int:client_id>', methods=['POST'])
@auth_role("member")
def delete_client(client_id):
    client = Client.query.get_or_404(client_id)
    try:
        db.session.delete(client)
        db.session.commit()
        flash('Client supprimé avec succès!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la suppression du client : {e}', 'danger')
    return redirect(url_for('read_client'))


@app.route("/client/import", methods=["POST"])
@auth_role("member")
def import_client():
    form = UploadClientForm(meta={'csrf': False})
    if form.validate_on_submit():
        file = form.file.data 
        csv_file = TextIOWrapper(file, encoding='utf-8')
        csv_reader = csv.DictReader(csv_file, delimiter=';')
        for row in csv_reader:
                client = Client(
                    company_name=row.get('company_name'),
                    contact_name=row.get('contact_name'),
                    email=row.get('email'),
                    phone=row.get('phone'),
                    address=row.get('address'),
                    city=row.get('city'),
                    zip_code=row.get('zip_code'),
                    activity_sector=row.get('activity_sector'),
                    website=row.get('website')
                )
                db.session.add(client)
        db.session.commit()
    else: 
        flash("Pas de fichier", "danger")
    return redirect(url_for("read_client"))


@app.route("/client/export")
@auth_role("member")
def export_client():
    client = Client.query.all()
    output = io.StringIO()
    output.write("\ufeff")
    ecriture = csv.writer(output,delimiter = ";")
    categories = ['company_name', 'contact_name', 'email', 'phone', 'address', 'city', 'zip_code', 'activity_sector', 'website']
    ecriture.writerow(categories)
    for client in client: 
        ecriture.writerow([
            client.company_name,
            client.contact_name,
            client.email,
            client.phone,
            client.address,
            client.city,
            client.zip_code,
            client.activity_sector,
            client.website
        ])
    output.seek(0)
    reponse = make_response(output.getvalue())
    reponse.headers["Content-Disposition"] = "attachment; filename=export_clients.csv"
    reponse.headers["Content-type"] = "text/csv"
    return reponse 
@app.route('/client/profile/<int:id>',methods=['GET', 'POST'])
@auth_role("member")
def profile_client(id):
    client = Client.query.get_or_404(id)
    projets_client = Projet.query.filter_by(client_id=client.id).all()
    form = InteractionForm()
    
    if form.validate_on_submit():
        nouvelle_interaction = Interaction(
            content=form.content.data,
            client_id=client.id,
            date=datetime.now()
        )
        db.session.add(nouvelle_interaction)
        db.session.commit()
        flash('Interaction ajoutée avec succès.', 'success')
        return redirect(url_for('profile_client', id=client.id))
    return render_template('client_profile.html', client=client, projets=projets_client,form=form)
#Projets:
@app.route('/projets')
@auth_role("member")
def read_projets():
    projets = Projet.query.all()
    intervenants = Intervenant.query.all()
    return render_template('projets.html', projets=projets,intervenants=intervenants)

@app.route('/projets/add', methods=['GET', 'POST'])
@auth_role("member")
def create_projet():
    
    form = ProjetForm()
    if form.validate_on_submit():    
        projet = Projet(
            name=form.name.data,
            client_id = form.client_id.data,
            description = form.description.data,
            start_date = form.start_date.data,
            end_date = form.end_date.data,
            status = form.status.data
        )
        db.session.add(projet)
        db.session.flush()
        for entry in form.competences.entries:
            comp = ProjetCompetence(
                competence_id=entry.form.competence_id.data,
                niveau_requis=entry.form.niveau_requis.data
            )
            projet.competences_requises.append(comp)
        for intervenant_id in form.intervenants.data:
            liaison = Projet_Intervenant(projet_id=projet.id, intervenant_id=intervenant_id)
            db.session.add(liaison)
        db.session.commit()
        flash('Projet ajouté avec succès!', 'success')
        return redirect(url_for('read_projets'))
    return render_template('edit_projet.html', form=form, title="Ajouter un Projet")

@app.route('/projets/edit/<int:projet_id>', methods=['GET', 'POST'])
@auth_role("member")
def edit_projet(projet_id):
    projet = Projet.query.get_or_404(projet_id)
    form = ProjetForm(obj=projet)

    if request.method == 'GET':
        form.intervenants.data = [liaison.intervenant_id for liaison in projet.intervenants]
    
    if form.validate_on_submit():
        try:
            projet.name=form.name.data
            projet.client_id = form.client_id.data
            projet.description = form.description.data
            projet.start_date = form.start_date.data
            projet.end_date = form.end_date.data
            form.status = form.status.data
            Projet_Intervenant.query.filter_by(projet_id=projet.id).delete()
            projet.competences_requises = [] 
            for entry in form.competences.entries:
                nouvelle_comp = ProjetCompetence(
                    competence_id=entry.form.competence_id.data,
                    niveau_requis=entry.form.niveau_requis.data
                )
                projet.competences_requises.append(nouvelle_comp)
            for intervenant_id in form.intervenants.data:
                nouvelle_liaison = Projet_Intervenant(
                    projet_id=projet.id, 
                    intervenant_id=intervenant_id
                )
                db.session.add(nouvelle_liaison)
            
            db.session.commit()
            flash('Projet mis à jour avec succès!', 'success')
            print("test")
            return redirect(url_for('read_projets'))
        except Exception as e:
            db.session.rollback()
            print(e)
            flash(f'Erreur lors de la mise à jour : {e}', 'danger')
    return render_template('edit_projet.html', form=form, title=f"Modifier {projet.name}")

@app.route('/projets/delete/<int:projet_id>', methods=['POST'])
@auth_role("member")
def delete_projet(projet_id):
    projet = Projet.query.get_or_404(projet_id)
    try:
        db.session.delete(projet)
        db.session.commit()
        flash('Projet supprimé avec succès!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Erreur lors de la suppression du projet : {e}', 'danger')
    return redirect(url_for('read_projets'))

@app.route('/projet/profile/<int:id>')
@auth_role("member")
def profile_projet(id):
    projet = Projet.query.get_or_404(id)
    return render_template('projet_profile.html', projet=projet)

@app.after_request
def disable_cache(response):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response
from algo import gale_shapley
def calculer_score_matching(projet, intervenant):
    score = 0
    besoins = {b.competence_id: b.niveau_requis for b in projet.competences_requises}
    
    if not besoins:
        return 0

    for comp_int in intervenant.competences:
        c_id = comp_int.competence_id
        if c_id in besoins:
            score += 10
            delta = comp_int.niveau_competence - besoins[c_id]
            score += delta

    return score

@app.route('/matching')
@auth_role("member")
def matching_page():
    projets = Projet.query.all()
    intervenants = Intervenant.query.all()
    
    prefs_intervenants = {}
    prefs_projets = {}
    
    for p in projets:
        classement = []
        for i in intervenants:
            s = calculer_score_matching(p, i)
            classement.append((i.id, s))
        
        classement.sort(key=lambda x: x[1], reverse=True)
        prefs_projets[p.id] = [c[0] for c in classement] 
        
    for i in intervenants:
        classement = []
        for p in projets:
            s = calculer_score_matching(p, i)
            classement.append((p.id, s))
            
        classement.sort(key=lambda x: x[1], reverse=True)
        prefs_intervenants[i.id] = [c[0] for c in classement]

    couples_ids = gale_shapley(prefs_intervenants, prefs_projets)
    
    resultats_affichage = []
    ids_projets_assignes = []
    
    for p_id, i_id in couples_ids.items():
        projet = Projet.query.get(p_id)
        intervenant = Intervenant.query.get(i_id)
        if projet and intervenant:
            score = calculer_score_matching(projet, intervenant)
            resultats_affichage.append({
                'projet': projet,
                'intervenant': intervenant,
                'score': score
            })
            ids_projets_assignes.append(p_id)
            
    projets_orphelins = [p for p in projets if p.id not in ids_projets_assignes]

    return render_template('matching.html', results=resultats_affichage, orphelins=projets_orphelins)


@app.route("/projets/import", methods=["POST"])
@auth_role("member")
def import_projet():
    form = UploadProjetForm(meta={'csrf': False})
    if form.validate_on_submit():
        file = form.file.data 
        csv_file = TextIOWrapper(file, encoding='utf-8-sig')
        csv_reader = csv.DictReader(csv_file, delimiter=';')
        
        for row in csv_reader:
            try:
                d_start = datetime.strptime(row.get('start_date'), '%Y-%m-%d').date() if row.get('start_date') else None
                d_end = datetime.strptime(row.get('end_date'), '%Y-%m-%d').date() if row.get('end_date') else None
                
                projet = Projet(
                    name=row.get('name'),
                    description=row.get('description'),
                    status=row.get('status'),
                    client_id=int(row.get('client_id')), 
                    start_date=d_start,
                    end_date=d_end
                )
                db.session.add(projet)
            except Exception as e:
                print(f"Erreur sur le projet {row.get('name')}: {e}")

        db.session.commit()
        flash("Import des projets terminé !", "success")
    else: 
        flash("Erreur fichier", "danger")
    return redirect(url_for("read_projets"))

@app.route("/projets/export")
@auth_role("member")
def export_projet():
    projets = Projet.query.all()
    output = io.StringIO()
    output.write("\ufeff")
    ecriture = csv.writer(output, delimiter=";")
    
    categories = ['name', 'client_id', 'description', 'start_date', 'end_date', 'status']
    ecriture.writerow(categories)
    
    for p in projets: 
        ecriture.writerow([
            p.name, 
            p.client_id, 
            p.description, 
            p.start_date, 
            p.end_date, 
            p.status
        ])
        
    output.seek(0)
    reponse = make_response(output.getvalue())
    reponse.headers["Content-Disposition"] = "attachment; filename=export_projets.csv"
    reponse.headers["Content-type"] = "text/csv"
    return reponse






@app.route('/<string:page_name>')
@auth_role("member")
def show_page(page_name):
    try:
        return render_template(f"{page_name}.html")
    except TemplateNotFound:
        abort(404)



if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0')

