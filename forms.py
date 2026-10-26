from flask_wtf import FlaskForm, Form
from wtforms import SelectMultipleField,FieldList, FormField, StringField, SubmitField, SelectField, TextAreaField, IntegerField, FloatField, DateField, DateTimeField, BooleanField
from wtforms.validators import DataRequired, Email, Length, Optional, NumberRange, ValidationError
from flask_wtf.file import FileField, FileRequired, FileAllowed
from sqlalchemy.orm import class_mapper
from sqlalchemy import Integer, String, select

from extensions import db

from models import Competence, Portfolio, Document, Client, Intervenant

class ClientForm(FlaskForm):
    company_name = StringField("Nom de l'entreprise",validators=[DataRequired()])
    contact_name = StringField("Nom de la personne à contacter",validators=[DataRequired()])
    address = StringField("Adresse",validators=[DataRequired()])
    city = StringField("Ville",validators=[DataRequired()])
    zip_code =  StringField("Code Postal",validators=[DataRequired()])
    phone = StringField('Téléphone', validators=[Length(max=20)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    website = StringField("Site de l'entreprise",validators=[DataRequired()])
    activity_sector = StringField("Domain d'activité",validators=[DataRequired()])
    submit = SubmitField("Submit")


def liste_des_competences():
    """[(id, nom)] de toutes les compétences, en colonnes seules (2 000 au ×10 : inutile d'en faire des objets).

    Sert à valider le choix et à envoyer la liste UNE fois dans la page (JSON) : le navigateur remplit les menus.
    """
    return [tuple(ligne) for ligne in db.session.execute(select(Competence.id, Competence.name).order_by(Competence.id))]


class IntervenantCompetenceForm(Form):
    competence_id = SelectField('Competence', coerce=int, validators=[DataRequired()])
    niveau_competence = IntegerField('Niveau de compétence', default= 5, validators=[NumberRange(min=0, max=10), DataRequired()])


class IntervenantPortfolioForm(Form):
    portfolio_id = SelectField('Portfolio', coerce=int, validators=[DataRequired()])
    url = StringField('URL', validators=[DataRequired()])

FICHIERS_AUTORISES = ['pdf', 'jpg']
class IntervenantDocumentForm(Form):
    document_id = SelectField('Document', coerce=int, validators=[DataRequired()])
    document = FileField(
        'Fichier à télécharger', 
        validators=[
            Optional(),
            FileAllowed(FICHIERS_AUTORISES, 'Seuls les documents et images sont autorisés.')
        ]
    )
    

class IntervenantForm(FlaskForm):
    nom = StringField('Nom', validators=[DataRequired(), Length(min=2, max=100)])
    prenom = StringField('Prénom', validators=[DataRequired(), Length(min=2, max=100)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    phone = StringField('Téléphone', validators=[Length(max=20)])
    
    statut = SelectField('Statut', choices=[('FISE', 'FISE'), ('FISA', 'FISA'), ('FISEA', 'FISEA')])
    school_year = SelectField('Année d\'étude', choices=[('1A', '1A'), ('2A', '2A'), ('3A', '3A')])
    major = StringField('Filière', validators=[Length(max=100)])
    disponibilite = IntegerField('Disponibilité', default=5, validators=[NumberRange(min=0, max=168), DataRequired()])
    
    competences = FieldList(FormField(IntervenantCompetenceForm), min_entries=0)
    portfolios = FieldList(FormField(IntervenantPortfolioForm), min_entries=0)
    documents = FieldList(FormField(IntervenantDocumentForm), min_entries=0)
    
    submit = SubmitField('Ajouter l\'intervenant')

    def __init__(self, *args, **kwargs):
        super(IntervenantForm, self).__init__(*args, **kwargs)
        
        try:
            choix_competences = liste_des_competences()
            choix_portfolios = [(p.id, p.name) for p in db.session.query(Portfolio).all()]
            choix_documents = [(d.id, d.name) for d in db.session.query(Document).all()]
        except Exception:
            choix_competences = []
            choix_portfolios = []
            choix_documents = []
            
        self.all_competences = choix_competences
        self.noms_competences = dict(choix_competences)
        self.all_portfolios = choix_portfolios
        self.all_documents = choix_documents

        for subform in self.competences:
            subform.competence_id.choices = choix_competences
        for subform in self.portfolios:
            subform.portfolio_id.choices = choix_portfolios
        for subform in self.documents:
            subform.document_id.choices = choix_documents
            

def create_form_from_model(model):
    class DynamicForm(FlaskForm):
        submit = SubmitField('Enregistrer')
        
    mapper = class_mapper(model)
    for column in mapper.columns:
        
        if column.primary_key and column.autoincrement:
            continue
        field_arg = {}
        field_name = column.name
        field_arg["label"] = column.name.replace('_', ' ').title()
        validators = []
        if column.nullable:
            validators.append(Optional())
        else:
            validators.append(DataRequired())
        field_arg["validators"] = validators
        field_type = None
        if isinstance(column.type, String):
            if hasattr(column.type, 'length'):
                if column.type.length:
                    validators.append(Length(max=column.type.length))
            field_type = StringField
        elif isinstance(column.type, Integer):
            field_type = IntegerField
        field = field_type(**field_arg)
        setattr(DynamicForm, field_name, field)
    return DynamicForm
class ProjetCompetenceForm(Form):
    competence_id = SelectField('Competence', coerce=int, validators=[DataRequired()])
    niveau_requis = IntegerField('Niveau Requis', default=5, validators=[NumberRange(min=0, max=10), DataRequired()])
class ProjetForm(FlaskForm):
    name = StringField('Nom du Projet', validators=[DataRequired(), Length(min=2, max=100)])
    # Client et intervenants sont choisis avec des champs de recherche (/suggestions), pas dans des menus listant
    # toute la table : WTForms ne connaît donc pas la liste des choix, on vérifie nous-mêmes qu'ils existent.
    client_id = SelectField('Client', coerce=int, validators=[DataRequired()], choices=[], validate_choice=False)
    start_date = DateField('Date de début', validators=[Optional()])
    end_date = DateField('Date de fin', validators=[Optional()])
    description = TextAreaField('Description', validators=[DataRequired()])
    intervenants = SelectMultipleField('Intervenants', coerce=int, validators=[Optional()], choices=[], validate_choice=False)
    status = SelectField('Statut',validators=[DataRequired(), Length(min=2, max=49)] )

    competences = FieldList(FormField(ProjetCompetenceForm), min_entries=0)

    submit = SubmitField('Créer le projet')

    def __init__(self, *args, **kwargs):
        super(ProjetForm, self).__init__(*args, **kwargs)
        self.status.choices = ["A venir","En cours","Terminé"]
        try:
            choix_competences = liste_des_competences()
        except Exception:
            choix_competences = []
        self.all_competences = choix_competences
        self.noms_competences = dict(choix_competences)
        for subform in self.competences:
            subform.competence_id.choices = choix_competences

    def validate_client_id(self, champ):
        if champ.data is not None and db.session.get(Client, champ.data) is None:
            raise ValidationError("Ce client n'existe pas.")

    def validate_intervenants(self, champ):
        ids = set(champ.data or [])
        if ids and db.session.query(Intervenant.id).filter(Intervenant.id.in_(ids)).count() != len(ids):
            raise ValidationError("Un des intervenants choisis n'existe pas.")

    def libelles_choisis(self):
        """Noms à afficher pour le client et les intervenants déjà choisis (modification, ou formulaire renvoyé avec une erreur)."""
        client = db.session.get(Client, self.client_id.data) if self.client_id.data else None
        ids = self.intervenants.data or []
        intervenants = (
            db.session.query(Intervenant.id, Intervenant.prenom + " " + Intervenant.nom)
            .filter(Intervenant.id.in_(ids)).all() if ids else []
        )
        return client.company_name if client else "", intervenants


class UploadClientForm(FlaskForm):
    file = FileField('Fichier CSV', validators=[
        FileRequired(),
        FileAllowed(['csv'], 'Veuillez importer un fichier csv !')
    ])
    submit = SubmitField('Importer')

class InteractionForm(FlaskForm):
    content = TextAreaField('Nouvelle note / Compte-rendu', validators=[DataRequired()])
    submit = SubmitField('Ajouter l\'interaction')

class UploadIntervenantForm(FlaskForm):
    file = FileField('Fichier CSV', validators=[
        FileRequired(),
        FileAllowed(['csv'], 'Veuillez importer un fichier csv !')
    ])
    submit = SubmitField('Importer')

class UploadProjetForm(FlaskForm):
    file = FileField('Fichier CSV', validators=[
        FileRequired(),
        FileAllowed(['csv'], 'Veuillez importer un fichier csv !')
    ])
    submit = SubmitField('Importer')