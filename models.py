from extensions import db
from flask import abort, redirect, request, url_for
from flask_login import UserMixin, current_user
from flask_migrate import Migrate
from flask_admin import AdminIndexView
from flask_admin.contrib.sqla import ModelView
from datetime import datetime
from sqlalchemy import event
import unicodedata


def sans_accents(texte):
    """Minuscules sans accents (« Équipe » → « equipe »), pour des recherches insensibles à la casse et aux accents."""
    if texte is None:
        return None
    return "".join(c for c in unicodedata.normalize("NFD", texte) if not unicodedata.combining(c)).lower()


class Client(db.Model):
    __tablename__ = 'clients'

    id = db.Column(db.Integer, primary_key=True)
    company_name = db.Column(db.String(100), nullable=False)
    # index : suggestions par ordre alphabétique, sans tenir compte des accents ni des majuscules
    recherche = db.Column(db.Text, index=True)  # nom sans accents ni majuscules, pour la recherche (voir texte_de_recherche)
    contact_name = db.Column(db.String(100))
    address = db.Column(db.String(255))
    city = db.Column(db.String(100))
    ville_recherche = db.Column(db.Text)  # ville sans accents ni majuscules, pour le filtre de la liste
    zip_code = db.Column(db.String(20))
    phone = db.Column(db.String(50))
    email = db.Column(db.String(250))
    website = db.Column(db.String(100))
    activity_sector = db.Column(db.String(100))
    secteur_recherche = db.Column(db.Text)  # secteur sans accents ni majuscules, pour le filtre de la liste
    interactions = db.relationship(
        'Interaction',
        back_populates='client',
        lazy=True,
        cascade='all, delete-orphan'
    )
    
    projets = db.relationship(
        'Projet',
        back_populates='client',
        lazy=True,
        cascade='all, delete-orphan'
    )
    
    def to_dict(self):
        return {
            "ID": self.id,
            "Nom de l'entreprise": self.company_name,
            "Contact": self.contact_name,
            "Adresse": self.address,
            "Ville": self.city,
            "Code Postal": self.zip_code,
            "Téléphone": self.phone,
            "Email": self.email,
            "Site Web": self.website,
            "Secteur d'activité": self.activity_sector
        }

class User(UserMixin,db.Model):
    __tablename__ = 'user'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    password = db.Column(db.String(100), nullable=False)    
    role_id = db.Column(db.Integer, db.ForeignKey('role.id'))
    role = db.relationship("Role", back_populates="user")
    
    def has_role(self,role_slug):
       return self.role.slug == role_slug
    def get_role(self):
        return self.role.slug 

    def __repr__(self):
        return f'<User {self.name}>'

class Competence(db.Model):
    __tablename__ = 'competence' 
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    description = db.Column(db.Text, nullable=True)
    
    intervenants = db.relationship('Intervenant_Competence', back_populates='competence')

    def __repr__(self):
        return f'<Competence {self.name}>'
    
class Portfolio(db.Model):
    __tablename__ = 'portfolio'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    
    intervenants = db.relationship('Intervenant_Portfolio', back_populates='portfolio')

    def __repr__(self):
        return f'<Portfolio {self.name}>'
    
class Document(db.Model):
    __tablename__ = 'document'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    
    intervenants = db.relationship('Intervenant_Document', back_populates='document')

    def __repr__(self):
        return f'<Document {self.name}>'

class Tache(db.Model):
    __tablename__ = 'taches'
    # Colonnes du kanban : « les tâches d'un statut, échéance la plus proche d'abord » et le nombre par statut
    # Filtres du kanban sur un nom rare : « les tâches de cet intervenant / ce projet dans ce statut », déjà triées
    # (servent aussi à retrouver les tâches d'un intervenant ou d'un projet qu'on supprime)
    __table_args__ = (
        db.Index('ix_taches_status_end_date', 'status', 'end_date'),
        db.Index('ix_taches_intervenant_status_end_date', 'intervenant_id', 'status', 'end_date'),
        db.Index('ix_taches_projet_status_end_date', 'projet_id', 'status', 'end_date'),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100),nullable=False)
    description = db.Column(db.Text)
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    status = db.Column(db.String(20), default='todo') #English todo doing done
    projet_id = db.Column(db.Integer, db.ForeignKey('projets.id'))
    projet = db.relationship('Projet', foreign_keys=[projet_id], backref='taches_kanban')    
    intervenant_id = db.Column(db.Integer, db.ForeignKey('intervenants.id'))
    intervenant = db.relationship('Intervenant', foreign_keys=[intervenant_id], backref='taches_kanban')
    def __repr__(self):
        return f"La tache {self.name}"
class Projet(db.Model):
    __tablename__ = 'projets'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100),nullable=False)
    # index : suggestions par ordre alphabétique, sans tenir compte des accents ni des majuscules
    recherche = db.Column(db.Text, index=True)  # nom sans accents ni majuscules, pour la recherche (voir texte_de_recherche)
    client_id = db.Column(db.Integer, db.ForeignKey('clients.id'),nullable=False, index=True)  # projets d'un client
    description = db.Column(db.Text)
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    status = db.Column(db.String(50))
    competences_requises = db.relationship("ProjetCompetence", cascade="all, delete-orphan")

    intervenants = db.relationship('Projet_Intervenant',back_populates='projet',cascade='all, delete-orphan')
    taches = db.relationship('Projet_Tache',back_populates='projet',cascade='all, delete-orphan')
    client = db.relationship('Client', back_populates='projets')
    def __repr__(self):
        return f"Le projet {self.name}"




# Intervenants : id, name, surname, phone,  email, statut, school_year, major 
class Intervenant(db.Model):
    __tablename__ = 'intervenants'

    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(100), nullable=False)
    prenom = db.Column(db.String(100), nullable=False)
    # index : suggestions par ordre alphabétique, sans tenir compte des accents ni des majuscules
    recherche = db.Column(db.Text, index=True)  # « prénom nom » sans accents ni majuscules (voir texte_de_recherche)
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    statut = db.Column(db.String(50))
    school_year = db.Column(db.String(20))
    major = db.Column(db.String(100))
    disponibilite = db.Column(db.Integer)
    # Filtre par statut de la liste des intervenants (même expression que dans la requête, sinon l'index ne sert pas)
    __table_args__ = (db.Index('ix_intervenants_statut', db.func.upper(db.func.trim(statut))),)

    competences = db.relationship('Intervenant_Competence', back_populates='intervenant', cascade="all, delete-orphan")
    portfolios = db.relationship('Intervenant_Portfolio', back_populates='intervenant', cascade="all, delete-orphan")
    documents = db.relationship('Intervenant_Document', back_populates='intervenant', cascade="all, delete-orphan")
    projets = db.relationship('Projet_Intervenant',back_populates='intervenant',cascade="all, delete-orphan")
    taches = db.relationship('Tache_Intervenant',back_populates='intervenant',cascade="all, delete-orphan")


    def __repr__(self):
        return f"<Intervenant {self.nom}>"

class Intervenant_Competence(db.Model):
    __tablename__ = 'intervenant_competence'

    intervenant_id = db.Column(db.Integer, db.ForeignKey('intervenants.id'), primary_key=True)
    competence_id = db.Column(db.Integer, db.ForeignKey('competence.id'), primary_key=True)
    niveau_competence = db.Column(db.Integer)

    intervenant = db.relationship('Intervenant', back_populates='competences')
    competence = db.relationship('Competence', back_populates='intervenants')
    
    def __repr__(self):
        return f"<Intervenant_Competence {self.intervenant_id}, {self.competence_id}>"
    
class Intervenant_Portfolio(db.Model):
    __tablename__ = 'intervenant_portfolio'

    intervenant_id = db.Column(db.Integer, db.ForeignKey('intervenants.id'), primary_key=True)
    portfolio_id = db.Column(db.Integer, db.ForeignKey('portfolio.id'), primary_key=True)
    url = db.Column(db.String(200))

    intervenant = db.relationship('Intervenant', back_populates='portfolios')
    portfolio = db.relationship('Portfolio', back_populates='intervenants')
        
    def __repr__(self):
        return f"<Intervenant_Portfolio {self.intervenant_id}, {self.portfolio_id}>"
    
class Intervenant_Document(db.Model):
    __tablename__ = 'intervenant_document'

    intervenant_id = db.Column(db.Integer, db.ForeignKey('intervenants.id'), primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey('document.id'), primary_key=True)
    filename = db.Column(db.String(200))

    intervenant = db.relationship('Intervenant', back_populates='documents')
    document = db.relationship('Document', back_populates='intervenants')
        
    def __repr__(self):
        return f"<Intervenant_Document {self.intervenant_id}, {self.document_id}>"




class Role(db.Model):
    __tablename__ = "role"

    id = db.Column(db.Integer, primary_key = True, autoincrement = True )
    name = db.Column(db.String(36), nullable = False )
    slug = db.Column(db.String(36), nullable = False, unique = True )

    user = db.relationship("User", back_populates="role")
    def __repr__(self):
        return f'<Role {self.slug}>'


class ReserveAuxAdmins:
    """Réserve une vue Flask-Admin aux administrateurs connectés (Flask-Admin laisse tout ouvert par défaut)."""

    def is_accessible(self):
        return current_user.is_authenticated and current_user.role is not None and current_user.role.slug == 'admin'

    def inaccessible_callback(self, name, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login", next=request.url))
        abort(403)


class AccueilAdmin(ReserveAuxAdmins, AdminIndexView):
    pass


class VueAdmin(ReserveAuxAdmins, ModelView):
    pass


class UserView(VueAdmin):
    column_exclude_list = ['password']
    form_excluded_columns = ['password']

#Projets : id, name, description, start_date, end_date, status, client_id,intervenants,jalons
class Projet_Intervenant(db.Model):
    __tablename__ = 'projet_intervenant'

    projet_id = db.Column(db.Integer, db.ForeignKey('projets.id'), primary_key = True)
    # index : retrouver les projets d'un intervenant qu'on supprime (la clé primaire commence par projet_id)
    intervenant_id = db.Column(db.Integer, db.ForeignKey('intervenants.id'),primary_key=True, index=True)

    projet = db.relationship('Projet',back_populates='intervenants')
    intervenant = db.relationship('Intervenant',back_populates='projets')

    def __repr__(self):
        return f"Le projet {self.projet} a pour intervenants {self.intervenant}"

class Tache_Intervenant(db.Model):
    __tablename__ = 'tache_intervenant'

    tache_id = db.Column(db.Integer, db.ForeignKey('taches.id'), primary_key = True)
    intervenant_id = db.Column(db.Integer, db.ForeignKey('intervenants.id'),primary_key=True)

    intervenant = db.relationship('Intervenant',back_populates='taches')

    def __repr__(self):
        return f"Association Tache '{self.tache_id}' - Intervenant '{self.intervenant_id}'"

class Projet_Tache(db.Model):
    __tablename__ = 'projet_tache'

    projet_id = db.Column(db.Integer, db.ForeignKey('projets.id'), primary_key = True)
    tache_id = db.Column(db.Integer,db.ForeignKey('taches.id'),primary_key = True)

    projet = db.relationship('Projet',back_populates='taches')

    def __repr__(self):
        return f"Association Projet '{self.projet_id}' - Tache '{self.tache_id}'"
class ProjetCompetence(db.Model):
    __tablename__ = 'projet_competence'
    projet_id = db.Column(db.Integer, db.ForeignKey('projets.id'), primary_key=True)
    competence_id = db.Column(db.Integer, db.ForeignKey('competence.id'), primary_key=True)
    niveau_requis = db.Column(db.Integer, default=1) 

    # Relations
    competence = db.relationship("Competence")
    projet = db.relationship("Projet", back_populates="competences_requises")

class Interaction(db.Model):
    __tablename__ = 'interactions'

    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    date = db.Column(db.DateTime, default=datetime.now) 

    client_id = db.Column(db.Integer, db.ForeignKey('clients.id'), nullable=False, index=True)  # historique d'un client
    client = db.relationship('Client', back_populates='interactions')

    def __repr__(self):
        return f"<Interaction {self.date}>"


class Compteur(db.Model):
    """Nombre de lignes d'une table (ou de tâches par statut), tenu à jour par des déclencheurs SQL (voir app.py).

    Lire un compteur ne coûte qu'une recherche par clé, alors que COUNT(*) parcourt toute la table.
    Partagé par tous les workers, et toujours juste, même pour les insertions qui ne passent pas par Python.
    """
    __tablename__ = 'compteurs'
    nom = db.Column(db.String(50), primary_key=True)
    valeur = db.Column(db.Integer, nullable=False, default=0)


class Migration(db.Model):
    """Migrations du démarrage (voir app.py) terminées : elles ne sont refaites que si elles n'y figurent pas."""
    __tablename__ = 'migrations'
    nom = db.Column(db.String(50), primary_key=True)


# Recherche par nom : chaque modèle cherchable a une colonne « recherche » (son nom sans accents ni majuscules),
# indexée par une table FTS5 en trigrammes (créée au démarrage, voir app.py). Ici : le texte cherché de chaque modèle,
# en Python (pour l'ORM) et en SQL (pour remplir les lignes insérées sans passer par l'ORM).
TEXTE_DE_RECHERCHE = {
    Intervenant: (lambda i: f"{i.prenom} {i.nom}", "prenom || ' ' || nom"),
    Client: (lambda c: c.company_name, "company_name"),
    Projet: (lambda p: p.name, "name"),
}


def mettre_a_jour_recherche(mapper, connexion, objet):
    texte, _ = TEXTE_DE_RECHERCHE[type(objet)]
    objet.recherche = sans_accents(texte(objet))


for _modele in TEXTE_DE_RECHERCHE:
    event.listen(_modele, "before_insert", mettre_a_jour_recherche)
    event.listen(_modele, "before_update", mettre_a_jour_recherche)


@event.listens_for(Client, "before_insert")
@event.listens_for(Client, "before_update")
def mettre_a_jour_filtres_client(mapper, connexion, client):
    """Ville et secteur déjà sans accents : le filtre de la liste compare directement, sans fonction Python par ligne."""
    client.ville_recherche = sans_accents(client.city)
    client.secteur_recherche = sans_accents(client.activity_sector)
