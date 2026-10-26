import csv
import io
import json
import math
import os
from contextlib import contextmanager
from datetime import date, datetime
from io import TextIOWrapper

from flask import (
    Flask,
    abort,
    flash,
    g,
    jsonify,
    make_response,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import LoginManager, current_user
from flask_migrate import Migrate
from jinja2 import TemplateNotFound
from sqlalchemy import bindparam, column, event, func, literal_column, select, text, union_all
from sqlalchemy.orm import selectinload
from flask_sqlalchemy.pagination import Pagination

from auth import auth
from decorateurs import auth_role
from extensions import admin, db, google_blueprint
from forms import *
from main import main as main_blueprint
from models import *

app = Flask(__name__)

app.register_blueprint(google_blueprint, url_prefix="/login")
app.register_blueprint(auth, url_prefix="/")

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///database.db"
app.config["SECRET_KEY"] = "test"
app.config["UPLOAD_FOLDER"] = "static/uploads"
# Affiche chaque requête SQL dans la console : SQL_ECHO=1 python3 app.py
app.config["SQLALCHEMY_ECHO"] = os.getenv("SQL_ECHO") == "1"


os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"


# Profilage d'une requête avec pyinstrument (mode debug uniquement) : ajouter ?profile à l'URL
@app.before_request
def demarrer_profilage():
    if app.debug and "profile" in request.args:
        from pyinstrument import Profiler

        g.profiler = Profiler()
        g.profiler.start()


@app.after_request
def afficher_profilage(response):
    if "profiler" not in g:
        return response
    g.profiler.stop()
    return make_response(g.profiler.output_html())


db.init_app(app)
admin.init_app(app, index_view=AccueilAdmin())
migrate = Migrate(app, db)


# Réglages de chaque connexion SQLite (sans_accents vient de models.py)
with app.app_context():

    @event.listens_for(db.engine, "connect")
    def configurer_sqlite(connexion, _):
        # SQLite ne sait pas ignorer les accents : on lui ajoute la fonction sans_accents() utilisable dans les requêtes
        connexion.create_function("sans_accents", 1, sans_accents, deterministic=True)
        # Mode WAL : les lectures ne sont plus bloquées par les écritures (indispensable avec plusieurs workers)
        connexion.execute("PRAGMA journal_mode=WAL")
        # FULL : chaque écriture validée est forcée sur le disque, comme avant le passage en WAL
        # (NORMAL serait plus rapide mais pourrait perdre les dernières écritures en cas de coupure de courant)
        connexion.execute("PRAGMA synchronous=FULL")


admin.add_view(UserView(User, db.session))
admin.add_view(VueAdmin(Role, db.session))
# Config FLask-Login
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.init_app(app)

# Chargement Utilisateurs


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# Enregistrement blueprints


app.register_blueprint(main_blueprint)

# Dictionnaire pour mapper les noms de modèles à leurs classes
MODELES_DISPONIBLES = {
    "competence": Competence,
    "portfolio": Portfolio,
    "document": Document,
}

try:
    import fcntl
except ImportError:  # Windows : pas de gunicorn, un seul processus démarre
    fcntl = None


@contextmanager
def un_seul_processus_a_la_fois():
    """Verrou pour la préparation de la base au démarrage.

    gunicorn lance ses workers en même temps : sans verrou, ils créent les mêmes index ou rejouent les mêmes
    migrations ensemble, et l'un d'eux plante (« index already exists »). Avec, le premier prépare la base
    et les suivants, en attendant leur tour, trouvent tout déjà fait.
    """
    if fcntl is None:
        yield
        return
    os.makedirs(app.instance_path, exist_ok=True)
    with open(os.path.join(app.instance_path, "demarrage.lock"), "w") as verrou:
        fcntl.flock(verrou, fcntl.LOCK_EX)  # libéré à la fermeture du fichier
        yield


with un_seul_processus_a_la_fois(), app.app_context():
    db.create_all()
    # create_all() ne crée les index qu'avec les nouvelles tables : on ajoute ceux qui manquent aux tables existantes.
    # On compare les noms nous-mêmes : checkfirst=True ne reconnaît pas les index sur une expression (upper(trim(...)))
    # et tenterait de les recréer à chaque démarrage.
    with db.engine.connect() as cx:
        index_existants = {nom for (nom,) in cx.exec_driver_sql("SELECT name FROM sqlite_master WHERE type = 'index'")}
    for table in db.metadata.tables.values():
        for index in table.indexes:
            if index.name not in index_existants:
                index.create(db.engine)
    sql_filename = "init_bdd.sql"
    try:
        with open(sql_filename, "r", encoding="utf-8") as file:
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
    except Exception:
        pass

    # Migrations du démarrage. Chacune n'est faite qu'une fois : elle est notée dans la table « migrations »
    # en DERNIÈRE instruction. Interrompue, elle est refaite entièrement au démarrage suivant (toutes ses
    # étapes peuvent être rejouées sans risque). Un démarrage normal ne parcourt donc aucune table.
    with db.engine.begin() as cx:

        def migration_a_faire(nom):
            return cx.exec_driver_sql("SELECT 1 FROM migrations WHERE nom = ?", (nom,)).first() is None

        def migration_terminee(nom):
            cx.exec_driver_sql("INSERT OR IGNORE INTO migrations (nom) VALUES (?)", (nom,))

        # Recherche par nom : colonne « recherche » + index plein texte FTS5 en trigrammes, tenu à jour par des déclencheurs
        for modele, (_, expression) in TEXTE_DE_RECHERCHE.items():
            table = modele.__tablename__
            fts = f"recherche_{table}"
            if not migration_a_faire(fts):
                continue
            if "recherche" not in [c[1] for c in cx.exec_driver_sql(f"PRAGMA table_info({table})")]:
                cx.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN recherche TEXT")  # base antérieure à la colonne
            # Ordre important : déclencheurs retirés pendant qu'on remplit la colonne, puis index reconstruit en entier.
            # Sinon, l'UPDATE ferait retirer de l'index des lignes qui n'y sont pas, ce que FTS5 signale comme une corruption.
            for suffixe in ("insertion", "suppression", "modification"):
                cx.exec_driver_sql(f"DROP TRIGGER IF EXISTS {fts}_{suffixe}")
            cx.exec_driver_sql(f"UPDATE {table} SET recherche = sans_accents({expression}) WHERE recherche IS NULL")
            cx.exec_driver_sql(
                f"CREATE VIRTUAL TABLE IF NOT EXISTS {fts} "
                f"USING fts5(recherche, content='{table}', content_rowid='id', tokenize='trigram')"
            )
            cx.exec_driver_sql(f"INSERT INTO {fts}({fts}) VALUES ('rebuild')")
            cx.exec_driver_sql(f"""CREATE TRIGGER {fts}_insertion AFTER INSERT ON {table} BEGIN
                INSERT INTO {fts}(rowid, recherche) VALUES (new.id, new.recherche); END""")
            cx.exec_driver_sql(f"""CREATE TRIGGER {fts}_suppression AFTER DELETE ON {table} BEGIN
                INSERT INTO {fts}({fts}, rowid, recherche) VALUES ('delete', old.id, old.recherche); END""")
            cx.exec_driver_sql(f"""CREATE TRIGGER {fts}_modification AFTER UPDATE OF recherche ON {table} BEGIN
                INSERT INTO {fts}({fts}, rowid, recherche) VALUES ('delete', old.id, old.recherche);
                INSERT INTO {fts}(rowid, recherche) VALUES (new.id, new.recherche); END""")
            migration_terminee(fts)

        # Index des noms affichés, remplacés par l'index sur « recherche » (suggestions triées sans tenir compte des accents)
        if migration_a_faire("suppression_index_noms_affiches"):
            for index in ("ix_intervenants_nom_affiche", "ix_projets_name", "ix_clients_company_name"):
                cx.exec_driver_sql(f"DROP INDEX IF EXISTS {index}")
            migration_terminee("suppression_index_noms_affiches")

        # Filtres ville et secteur de la liste des clients : colonnes sans accents (tenues à jour par models.py)
        if migration_a_faire("clients_filtres"):
            colonnes = [c[1] for c in cx.exec_driver_sql("PRAGMA table_info(clients)")]
            for colonne in ("ville_recherche", "secteur_recherche"):
                if colonne not in colonnes:
                    cx.exec_driver_sql(f"ALTER TABLE clients ADD COLUMN {colonne} TEXT")
            cx.exec_driver_sql(
                "UPDATE clients SET ville_recherche = sans_accents(city), secteur_recherche = sans_accents(activity_sector)"
            )
            migration_terminee("clients_filtres")

        # Compteurs (table « compteurs ») : +1 / -1 à chaque insertion / suppression, par des déclencheurs SQL
        if migration_a_faire("compteurs"):
            for table in ("clients", "projets", "intervenants"):
                cx.exec_driver_sql(f"""CREATE TRIGGER IF NOT EXISTS compteur_{table}_insertion AFTER INSERT ON {table} BEGIN
                    UPDATE compteurs SET valeur = valeur + 1 WHERE nom = '{table}'; END""")
                cx.exec_driver_sql(f"""CREATE TRIGGER IF NOT EXISTS compteur_{table}_suppression AFTER DELETE ON {table} BEGIN
                    UPDATE compteurs SET valeur = valeur - 1 WHERE nom = '{table}'; END""")
            # Tâches : un compteur par statut (« taches:todo »...), qui suit aussi les changements de statut
            cx.exec_driver_sql("""CREATE TRIGGER IF NOT EXISTS compteur_taches_insertion AFTER INSERT ON taches BEGIN
                UPDATE compteurs SET valeur = valeur + 1 WHERE nom = 'taches:' || new.status; END""")
            cx.exec_driver_sql("""CREATE TRIGGER IF NOT EXISTS compteur_taches_suppression AFTER DELETE ON taches BEGIN
                UPDATE compteurs SET valeur = valeur - 1 WHERE nom = 'taches:' || old.status; END""")
            cx.exec_driver_sql("""CREATE TRIGGER IF NOT EXISTS compteur_taches_statut AFTER UPDATE OF status ON taches
                WHEN old.status IS NOT new.status BEGIN
                UPDATE compteurs SET valeur = valeur - 1 WHERE nom = 'taches:' || old.status;
                UPDATE compteurs SET valeur = valeur + 1 WHERE nom = 'taches:' || new.status; END""")
            # Valeurs de départ comptées une seule fois (APRÈS les déclencheurs : rien ne peut leur échapper)
            cx.exec_driver_sql("DELETE FROM compteurs")
            for table in ("clients", "projets", "intervenants"):
                cx.exec_driver_sql(f"INSERT INTO compteurs (nom, valeur) SELECT '{table}', count(*) FROM {table}")
            for statut in ("todo", "doing", "done"):
                cx.exec_driver_sql(
                    "INSERT INTO compteurs (nom, valeur) SELECT ?, count(*) FROM taches WHERE status = ?",
                    (f"taches:{statut}", statut),
                )
            migration_terminee("compteurs")


def compteurs(*noms):
    """Plusieurs compteurs en une seule requête : {nom: valeur}."""
    valeurs = dict(db.session.execute(select(Compteur.nom, Compteur.valeur).where(Compteur.nom.in_(noms))).all())
    return {nom: valeurs.get(nom, 0) for nom in noms}


def compteur(nom):
    """Valeur d'un compteur de la table « compteurs » (nombre de clients, de tâches « doing »...), sans rien compter."""
    return db.session.execute(select(Compteur.valeur).where(Compteur.nom == nom)).scalar() or 0


def ids_par_nom(modele, texte):
    """Sous-requête des identifiants de ce modèle dont le nom contient le texte (sans tenir compte des accents ni de la casse).

    3 caractères ou plus : index FTS5 en trigrammes, qui va directement aux lignes concernées.
    Moins de 3 caractères (impossible en trigrammes) : la colonne « recherche » est parcourue avec LIKE.
    """
    texte = sans_accents(texte.strip())
    if len(texte) >= 3:
        fts = f"recherche_{modele.__tablename__}"
        phrase = '"' + texte.replace('"', '""') + '"'  # une seule « phrase » : le texte doit apparaître tel quel
        return text(f"SELECT rowid FROM {fts} WHERE {fts} MATCH :phrase").bindparams(
            bindparam("phrase", phrase, unique=True)  # plusieurs filtres dans la même requête : noms distincts
        ).columns(column("rowid"))
    return select(modele.id).where(modele.recherche.contains(texte, autoescape=True))


def noms_trouves(modele, texte, limite):
    """Identifiants des noms qui contiennent le texte : la liste s'il y en a au plus `limite`, sinon None.

    Sur de vrais noms, la recherche plein texte coûte jusqu'à ~15 ms (une longue phrase croise beaucoup de trigrammes
    courants : « ion », « de »...). On ne la lance donc qu'une fois par requête, et on réutilise la liste ensuite.
    """
    ids = db.session.scalars(select(ids_par_nom(modele, texte).subquery()).limit(limite + 1)).all()
    return ids if len(ids) <= limite else None


def liste_sql(ids):
    """Liste d'identifiants utilisable dans une requête (IN), passée en un seul paramètre JSON quelle que soit sa taille."""
    return text("SELECT value FROM json_each(:ids)").bindparams(
        bindparam("ids", json.dumps(ids), unique=True)
    ).columns(column("value"))


TACHES_PAR_COLONNE = 10

# Filtres du kanban : modèle cherché par son nom, colonne de la tâche filtrée, passage des identifiants trouvés à cette colonne
FILTRES_TACHES = {
    "client": (Client, Tache.projet_id, lambda ids: select(Projet.id).where(Projet.client_id.in_(ids))),
    "projet": (Projet, Tache.projet_id, lambda ids: ids),
    "intervenant": (Intervenant, Tache.intervenant_id, lambda ids: ids),
}
# Coût d'une ligne lue en parcourant une colonne, divisé par celui d'une tâche ramassée puis triée en partant des noms.
# Mesuré par test_load/seuil_strategie.py : 0,53 sur la base ×10. Il ne dépend pas de la taille de la base, et
# la règle qui en découle ne s'est jamais trompée de plus de 0,6 ms sur les bases national, ×10 et ×100.
RAPPORT_DE_COUT_KANBAN = 0.5


def seuil_strategie(taille, lignes_voulues, rapport):
    """Nombre de résultats au-delà duquel parcourir dans l'ordre devient plus rapide que trouver puis trier.

    Trouver puis trier coûte c (les c résultats, ramassés puis triés). Parcourir N lignes dans l'ordre jusqu'à en
    trouver k lit environ k × N / c lignes. Les deux coûts s'égalisent pour c = √(k × N × rapport) : le seuil
    grandit avec la racine de la taille de la table.
    """
    return int(math.sqrt(lignes_voulues * taille * rapport))


def sans_index(colonne):
    """La colonne précédée d'un + : même valeur, mais SQLite ne peut plus utiliser d'index sur elle."""
    colonne = colonne.expression  # Tache.status -> taches.status
    return literal_column(f"+{colonne.table.name}.{colonne.name}")


def seuil_peu_de_taches(taille_colonne):
    """Seuil des filtres du kanban (~2 400 pour le million de tâches « done » du ×10)."""
    return seuil_strategie(taille_colonne, TACHES_PAR_COLONNE + 1, RAPPORT_DE_COUT_KANBAN)


def colonnes_ou_peu_de_taches(seuils, ids, colonne, vers_colonne, nombre_de_noms):
    """Colonnes où ce filtre trouve peu de noms et de tâches (au plus le seuil de la colonne).

    On arrête de compter au-delà du seuil : quelques millisecondes au plus, même pour une recherche très large.
    """
    if nombre_de_noms is None:  # trop de noms pour toutes les colonnes : pas la peine de compter leurs tâches
        return set()
    statuts = [statut for statut, seuil in seuils.items() if nombre_de_noms <= seuil]
    if not statuts:
        return set()
    nombres = db.session.execute(select(*[
        select(func.count()).select_from(
            select(Tache.id)
            .where(sans_index(Tache.status) == statut, colonne.in_(vers_colonne(ids)))
            .limit(seuils[statut] + 1)
            .subquery()
        ).scalar_subquery()
        for statut in statuts
    ])).one()
    return {statut for statut, nombre in zip(statuts, nombres) if nombre <= seuils[statut]}


STATUTS = ("todo", "doing", "done")


def colonnes_kanban(statuts=STATUTS, client="", projet="", intervenant="", offset=0):
    """Colonnes du kanban, filtrées en SQL, par paquets de TACHES_PAR_COLONNE : {statut: (taches, plus)}.

    plus vaut True s'il reste des tâches après ce paquet. Toutes les colonnes demandées sont lues en une requête
    (puis 3 pour les projets, clients et intervenants des cartes), au lieu d'une série de requêtes par colonne.
    """
    tailles = dict(db.session.execute(
        select(Compteur.nom, Compteur.valeur).where(Compteur.nom.in_([f"taches:{s}" for s in statuts]))
    ).all())
    seuils = {statut: seuil_peu_de_taches(tailles.get(f"taches:{statut}", 0)) for statut in statuts}
    # Recherche insensible à la casse et aux accents : on trouve d'abord les clients / projets / intervenants
    # correspondants (index de recherche), une seule fois, puis leurs tâches
    filtres = []
    for nom, texte in (("client", client), ("projet", projet), ("intervenant", intervenant)):
        if texte.strip():
            modele, colonne, vers_colonne = FILTRES_TACHES[nom]
            ids = noms_trouves(modele, texte, max(seuils.values()))
            if ids is None:
                # Beaucoup de noms : la recherche est refaite dans la requête des colonnes, mais une seule fois pour
                # toutes (WITH : SQLite garde son résultat, utilisé par chaque colonne)
                filtres.append((select(ids_par_nom(modele, texte).cte()), colonne, vers_colonne, None))
            else:
                filtres.append((liste_sql(ids), colonne, vers_colonne, len(ids)))
    # SQLite ne sait pas combien de tâches un nom va retenir, et choisit toujours de parcourir la colonne par échéance :
    # très lent pour un nom rare (tout le million de tâches terminées est lu). On compte donc d'abord :
    # - peu de tâches : on part du nom rare (index intervenant / projet), puis on trie ces quelques tâches ;
    # - beaucoup : on parcourt la colonne par échéance, les 11 premières sont vite trouvées.
    # Décision prise colonne par colonne : un intervenant peut avoir 3 tâches « en cours » et 2 000 « terminées ».
    peu_de_taches = [colonnes_ou_peu_de_taches(seuils, *filtre) for filtre in filtres]
    colonnes = []
    for statut in statuts:
        rare = next((filtre for filtre, peu in zip(filtres, peu_de_taches) if statut in peu), None)
        colonne_sql = select(Tache.id).where((sans_index(Tache.status) if rare else Tache.status) == statut)
        for filtre in filtres:
            ids, colonne, vers_colonne, _ = filtre
            if rare and filtre is not rare:
                colonne = sans_index(colonne)  # SQLite doit partir du filtre rare, pas d'un autre
            colonne_sql = colonne_sql.where(colonne.in_(vers_colonne(ids)))
        # Une tâche de plus que nécessaire pour savoir s'il faut afficher le bouton « Afficher plus »
        colonnes.append(select(
            colonne_sql.order_by(Tache.end_date.asc().nulls_last(), Tache.id.asc())
            .offset(offset)
            .limit(TACHES_PAR_COLONNE + 1)
            .subquery()
        ))
    ids_taches = db.session.scalars(union_all(*colonnes) if len(colonnes) > 1 else colonnes[0]).all()
    # Cartes en colonnes seules (une requête, pas d'objets ORM) : la tâche, le nom de son projet et son intervenant.
    # _taches.html lit t.projet.name ou t.intervenant.prenom de la même façon sur un dict que sur un objet.
    lignes = db.session.execute(
        select(
            Tache.id, Tache.name, Tache.description, Tache.end_date, Tache.status, Tache.projet_id, Tache.intervenant_id,
            Projet.id.label("projet_trouve"), Projet.name.label("projet_nom"),
            Intervenant.id.label("intervenant_trouve"), Intervenant.prenom, Intervenant.nom,
        )
        .outerjoin(Projet, Tache.projet_id == Projet.id)
        .outerjoin(Intervenant, Tache.intervenant_id == Intervenant.id)
        .where(Tache.id.in_(ids_taches))
    ).mappings()
    taches = [
        {
            "id": l["id"], "name": l["name"], "description": l["description"], "end_date": l["end_date"],
            "status": l["status"], "projet_id": l["projet_id"], "intervenant_id": l["intervenant_id"],
            "projet": {"name": l["projet_nom"]} if l["projet_trouve"] is not None else None,
            "intervenant": {"prenom": l["prenom"], "nom": l["nom"]} if l["intervenant_trouve"] is not None else None,
        }
        for l in lignes
    ]
    # Échéance la plus proche en premier, tâches sans échéance à la fin (même ordre que dans chaque colonne SQL)
    taches.sort(key=lambda t: (t["end_date"] is None, t["end_date"] or date.min, t["id"]))
    par_statut = {statut: [] for statut in statuts}
    for tache in taches:
        par_statut[tache["status"]].append(tache)
    return {
        statut: (liste[:TACHES_PAR_COLONNE], len(liste) > TACHES_PAR_COLONNE)
        for statut, liste in par_statut.items()
    }


@app.route("/")
@auth_role("member")
def home():
    if current_user.is_authenticated:
        # Plus de listes complètes : les champs projet / intervenant des modales interrogent /suggestions
        # Compteurs tenus à jour par la base : aucun parcours de table, même avec des millions de lignes
        valeurs = compteurs("clients", "projets", "intervenants", "taches:doing")
        stats = {
            "clients": valeurs["clients"],
            "projets": valeurs["projets"],
            "intervenants": valeurs["intervenants"],
            "taches_doing": valeurs["taches:doing"],
        }
        return render_template(
            "dashboard.html",
            stats=stats,
            taches_par_statut=colonnes_kanban(),
        )
    return render_template("login.html")


SUGGESTIONS = {
    # nom dans l'URL : (modèle, texte affiché)
    "projets": (Projet, Projet.name),
    "clients": (Client, Client.company_name),
    "intervenants": (Intervenant, Intervenant.prenom + " " + Intervenant.nom),
}
SUGGESTIONS_PAR_REPONSE = 10
# Mesuré par test_load/seuil_suggestions.py, décision comprise (lecture des noms trouvés jusqu'au seuil)
RAPPORT_DE_COUT_SUGGESTIONS = 1.0


@app.route("/suggestions/<modele>")
@auth_role("member")
def suggestions(modele):
    """Suggestions des champs de recherche : 10 résultats au plus, seulement l'identifiant et le nom."""
    if modele not in SUGGESTIONS:
        abort(404)
    texte = request.args.get("q", "").strip()
    if len(texte) < 2:
        return jsonify([])
    classe, nom = SUGGESTIONS[modele]
    # Même dilemme que le kanban : trier tous les noms trouvés est rapide s'ils sont peu nombreux, mais un début de nom
    # courant (« Mar », « Projet ») en trouve des dizaines de milliers. On compte d'abord, en s'arrêtant au seuil :
    # - peu de noms : on les prend dans l'index de recherche, puis on les trie ;
    # - beaucoup : on parcourt les noms dans l'ordre alphabétique (index sur « recherche »), les 10 premiers arrivent vite.
    seuil = seuil_strategie(compteur(classe.__tablename__), SUGGESTIONS_PAR_REPONSE, RAPPORT_DE_COUT_SUGGESTIONS)
    trouves = noms_trouves(classe, texte, seuil)  # la recherche plein texte n'est faite qu'une fois
    if trouves is not None:
        condition = classe.id.in_(liste_sql(trouves))
    else:
        condition = classe.recherche.contains(sans_accents(texte), autoescape=True)
    # Colonnes seules (pas d'objets ORM) : on n'affiche que l'identifiant et le nom
    lignes = db.session.execute(
        select(classe.id, nom).where(condition)
        # Ordre alphabétique sans accents ni majuscules (« Émilie » avec les E, pas après « Zoé »).
        # Homonymes : départagés par id, même ordre quelle que soit la stratégie (l'index range aussi par id)
        .order_by(classe.recherche, classe.id)
        .limit(SUGGESTIONS_PAR_REPONSE)
    ).all()
    return jsonify([{"id": id_, "nom": texte_affiche} for id_, texte_affiche in lignes])


@app.route("/taches")
@auth_role("member")
def lister_taches():
    """Colonnes du kanban filtrées : les 3 d'un coup pour les filtres (JSON {statut: HTML}),
    ou une seule avec ?statut= pour le bouton « Afficher plus » (fragment HTML)."""
    filtres = {nom: request.args.get(nom, "") for nom in FILTRES_TACHES}
    statut = request.args.get("statut")
    if statut:
        offset = request.args.get("offset", 0, type=int)
        taches, plus = colonnes_kanban([statut], offset=offset, **filtres)[statut]
        return render_template("_taches.html", taches=taches, plus=plus, offset=offset)
    return jsonify({
        statut: render_template("_taches.html", taches=taches, plus=plus, offset=0)
        for statut, (taches, plus) in colonnes_kanban(**filtres).items()
    })


@app.route("/task/update", methods=["POST"])
@auth_role("member")
def update_task():
    data = request.json
    task_id = data.get("task_id")
    new_status = data.get("status")

    tache = Tache.query.get(task_id)
    if tache:
        tache.status = new_status
        db.session.commit()
        return jsonify("Succès")
    return jsonify("Erreur"), 400


@app.route("/task/add", methods=["POST"])
@auth_role("member")
def add_task():
    name = request.form.get("name")
    description = request.form.get("description")
    projet_id = request.form.get("projet_id")
    intervenant_id = request.form.get("intervenant_id")
    end_date_str = request.form.get("end_date")
    # Pas le bon format de date par défaut
    end_date = None
    if end_date_str:
        try:
            end_date = datetime.strptime(end_date_str, "%Y-%m-%d").date()
        except:
            pass
    if intervenant_id == "":
        intervenant_id = None
    nouvelle_tache = Tache(
        name=name,
        description=description,
        status="todo",
        projet_id=projet_id,
        intervenant_id=intervenant_id,
        end_date=end_date,
    )
    db.session.add(nouvelle_tache)
    db.session.commit()
    return redirect(url_for("home"))


@app.route("/task/edit", methods=["POST"])
@auth_role("member")
def edit_task():
    task_id = request.form.get("task_id")
    tache = Tache.query.get(task_id)
    if tache:
        tache.name = request.form.get("name")
        tache.description = request.form.get("description")

        intervenant_id = request.form.get("intervenant_id")
        if intervenant_id == "":
            tache.intervenant_id = None
        else:
            tache.intervenant_id = intervenant_id

        date_str = request.form.get("end_date")
        if date_str:
            try:
                tache.end_date = datetime.strptime(date_str, "%Y-%m-%d").date()
            except:
                pass
        else:
            tache.end_date = None

        db.session.commit()

    return redirect(url_for("home"))


@app.route("/task/delete", methods=["POST"])
@auth_role("member")
def delete_task():
    task_id = request.form.get("task_id")
    tache = Tache.query.get(task_id)
    if tache:
        db.session.delete(tache)
        db.session.commit()
    return redirect(url_for("home"))


@app.route("/profile")
@auth_role("member")
def profile():
    return render_template("profile.html", name=current_user.name)


@app.route("/rgpd", methods=["GET"])
@auth_role("member")
def rgpd():
    return render_template("rgpd.html")


ELEMENTS_PAR_PAGE = 50


class PageDeLignes(Pagination):
    """Pagination de Flask-SQLAlchemy (mêmes numéros de page, même iter_pages) pour une requête en colonnes seules.

    Chaque élément est un dict : pas d'objets ORM, dont la création coûtait l'essentiel du temps des listes
    (×4,5 mesuré sur /intervenant). Les gabarits lisent p.nom ou p.client.nom de la même façon sur un dict.
    completer(lignes) ajoute aux lignes de la page ce qui vient d'autres tables (compétences, intervenants...).
    """

    def _query_items(self):
        requete = self._query_args["requete"].limit(self.per_page).offset(self._query_offset)
        lignes = [dict(ligne) for ligne in db.session.execute(requete).mappings()]
        completer = self._query_args.get("completer")
        if completer and lignes:
            completer(lignes)
        return lignes

    def _query_count(self):
        return db.session.scalar(select(func.count()).select_from(self._query_args["requete"].order_by(None).subquery()))


def paginer(requete, page, total=None, completer=None):
    """Une page de la requête. Si le total est déjà connu (compteur), on évite le COUNT(*) qui parcourt toute la table."""
    pagination = PageDeLignes(page=page, per_page=ELEMENTS_PAR_PAGE, error_out=False, count=total is None,
                              requete=requete, completer=completer)
    if total is not None:
        pagination.total = total
    return pagination


def rattacher(lignes, nom, requete, element):
    """Ajoute à chaque ligne la liste `nom` de ses éléments liés : requete donne (id de la ligne, colonnes...)."""
    par_id = {ligne["id"]: ligne for ligne in lignes}
    for ligne in lignes:
        ligne[nom] = []
    for id_ligne, *colonnes in db.session.execute(requete.where(requete.selected_columns[0].in_(par_id))):
        par_id[id_ligne][nom].append(element(*colonnes))


def liste_paginee(requete, gabarit, gabarit_lignes, total_sans_filtre=None, completer=None, **contexte):
    """Une page d'une liste : la page complète, ou seulement ses lignes et sa pagination (JSON)
    quand le JavaScript la demande avec ?partiel=1 (filtres, changement de page).

    total_sans_filtre : nombre total d'éléments (compteur), utilisé quand aucun filtre n'est actif.
    Avec un filtre, on compte les seuls résultats (rapide grâce aux index de recherche).
    """
    contexte["filtre_actif"] = any(cle not in ("page", "partiel") for cle in request.args)
    total = None if contexte["filtre_actif"] else total_sans_filtre
    contexte["pagination"] = paginer(requete, request.args.get("page", 1, type=int), total, completer)
    if request.args.get("partiel"):
        return jsonify(
            lignes=render_template(gabarit_lignes, **contexte),
            pagination=render_template("_pagination.html", **contexte),
        )
    return render_template(gabarit, **contexte)


def filtre_texte(query, colonne, valeur):
    """Garde les lignes dont la colonne contient la valeur, sans tenir compte de la casse ni des accents."""
    valeur = valeur.strip()
    return query.filter(func.sans_accents(colonne).contains(sans_accents(valeur))) if valeur else query


@app.route("/intervenant")
@auth_role("member")
def read_intervenants():
    # Colonnes seules ; compétences et documents ajoutés ensuite pour les seuls intervenants de la page
    query = select(
        Intervenant.id, Intervenant.nom, Intervenant.prenom, Intervenant.email, Intervenant.statut
    ).order_by(Intervenant.id)
    # Filtre statut : liste des statuts cochés (vide = aucun intervenant)
    statuts = request.args.get("statuts")
    if statuts is not None:
        # Même expression que l'index ix_intervenants_statut (models.py), sinon SQLite ne peut pas l'utiliser
        autorises = [s.strip().upper() for s in statuts.split(",") if s.strip()]
        query = query.filter(func.upper(func.trim(Intervenant.statut)).in_(autorises))
    # Filtre compétences : chaque critère « id:niveau » doit être rempli (compétence au moins à ce niveau)
    for critere in request.args.getlist("comp"):
        id_competence, _, niveau = critere.partition(":")
        if not id_competence.isdigit():
            continue
        query = query.filter(
            Intervenant.competences.any(
                (Intervenant_Competence.competence_id == int(id_competence))
                & (Intervenant_Competence.niveau_competence >= (int(niveau) if niveau.isdigit() else 0))
            )
        )
    # Menu du filtre par compétence : seulement pour la page complète (une requête partielle ne renvoie que les lignes),
    # et en colonnes seules (identifiant, nom) : inutile de créer un objet par compétence (2 000 au ×10)
    competences = [] if request.args.get("partiel") else [
        # même ordre qu'avant (sinon : celui de l'index sur le nom) ; listes [id, nom] envoyées en JSON dans la page
        [id_, nom] for id_, nom in db.session.execute(select(Competence.id, Competence.name).order_by(Competence.id))
    ]
    return liste_paginee(
        query, "intervenants.html", "_lignes_intervenants.html",
        total_sans_filtre=compteur("intervenants"), completer=completer_intervenants, liste_competences=competences,
    )


def completer_intervenants(lignes):
    """Compétences (nom, niveau) et documents des intervenants d'une page de la liste, en une requête chacun."""
    rattacher(lignes, "competences", select(
        Intervenant_Competence.intervenant_id, Competence.name, Intervenant_Competence.niveau_competence
    ).join(Competence, Competence.id == Intervenant_Competence.competence_id)
     .order_by(Intervenant_Competence.intervenant_id, Intervenant_Competence.competence_id),
        lambda nom, niveau: {"competence": {"name": nom}, "niveau_competence": niveau})
    rattacher(lignes, "documents", select(Intervenant_Document.intervenant_id, Intervenant_Document.document_id),
              lambda document_id: document_id)


@app.route("/intervenant/<int:intervenant_id>")
@auth_role("member")
def intervenant_profile(intervenant_id):
    # Colonnes seules : la fiche, puis ses compétences, portfolios et documents (une requête chacun)
    ligne = db.session.execute(select(
        Intervenant.id, Intervenant.nom, Intervenant.prenom, Intervenant.email, Intervenant.phone, Intervenant.statut,
        Intervenant.school_year, Intervenant.major, Intervenant.disponibilite,
    ).where(Intervenant.id == intervenant_id)).mappings().first()
    if ligne is None:
        abort(404)
    intervenant = dict(ligne)
    rattacher([intervenant], "competences", select(
        Intervenant_Competence.intervenant_id, Competence.name, Intervenant_Competence.niveau_competence
    ).join(Competence, Competence.id == Intervenant_Competence.competence_id)
     .order_by(Intervenant_Competence.competence_id),
        lambda nom, niveau: {"competence": {"name": nom}, "niveau_competence": niveau})
    rattacher([intervenant], "portfolios", select(
        Intervenant_Portfolio.intervenant_id, Portfolio.name, Intervenant_Portfolio.url
    ).join(Portfolio, Portfolio.id == Intervenant_Portfolio.portfolio_id)
     .order_by(Intervenant_Portfolio.portfolio_id),
        lambda nom, url: {"portfolio": {"name": nom}, "url": url})
    rattacher([intervenant], "documents", select(
        Intervenant_Document.intervenant_id, Document.name, Intervenant_Document.filename
    ).join(Document, Document.id == Intervenant_Document.document_id)
     .order_by(Intervenant_Document.document_id),
        lambda nom, fichier: {"document": {"name": nom}, "filename": fichier})
    return render_template("intervenant_profile.html", intervenant=intervenant)


@app.route("/intervenant/add", methods=["GET", "POST"])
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
            disponibilite=form.disponibilite.data,
        )
        db.session.add(intervenant)
        db.session.flush()

        for entry in form.competences.entries:
            comp = Intervenant_Competence(
                competence_id=entry.form.competence_id.data,
                niveau_competence=entry.form.niveau_competence.data,
            )
            intervenant.competences.append(comp)

        for entry in form.portfolios.entries:
            port = Intervenant_Portfolio(
                portfolio_id=entry.form.portfolio_id.data, url=entry.form.url.data
            )
            intervenant.portfolios.append(port)

        for entry in form.documents.entries:
            f = entry.form.document.data
            filename = None
            if f:
                filename = f.filename
                f.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))

            doc = Intervenant_Document(
                document_id=entry.form.document_id.data, filename=filename
            )
            intervenant.documents.append(doc)
        db.session.commit()
        flash("Intervenant ajouté avec succès!", "success")
        return redirect(url_for("read_intervenants"))
    return render_template(
        "edit_intervenant.html", form=form, title="Ajouter un Intervenant"
    )


@app.route("/intervenant/edit/<int:intervenant_id>", methods=["GET", "POST"])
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
                    niveau_competence=entry.form.niveau_competence.data,
                )
                intervenant.competences.append(comp)

            for entry in form.portfolios.entries:
                port = Intervenant_Portfolio(
                    portfolio_id=entry.form.portfolio_id.data, url=entry.form.url.data
                )
                intervenant.portfolios.append(port)

            for entry in form.documents.entries:
                f = entry.form.document.data
                filename = None
                if f:
                    filename = f.filename
                    f.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
                doc = Intervenant_Document(
                    document_id=entry.form.document_id.data, filename=filename
                )
                intervenant.documents.append(doc)

            db.session.commit()
            flash("Intervenant mis à jour avec succès!", "success")
            return redirect(url_for("read_intervenants"))
        except Exception as e:
            db.session.rollback()
            flash(f"Erreur lors de la mise à jour : {e}", "danger")
    return render_template(
        "edit_intervenant.html",
        form=form,
        title=f"Modifier {intervenant.prenom} {intervenant.nom}",
    )


@app.route("/intervenant/delete/<int:intervenant_id>", methods=["POST"])
@auth_role("member")
def delete_intervenant(intervenant_id):
    intervenant = Intervenant.query.get_or_404(intervenant_id)
    try:
        db.session.delete(intervenant)
        db.session.commit()
        flash("Intervenant supprimé avec succès!", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Erreur lors de la suppression de l'intervenant : {e}", "danger")
    return redirect(url_for("read_intervenants"))


# /admin/competence
@app.route("/admin/<string:nom_modele>")
@auth_role("admin")
def lister_elements(nom_modele):
    Modele = MODELES_DISPONIBLES.get(nom_modele)
    if not Modele:
        abort(404)
    # Colonnes seules (2 000 compétences au ×10), dans l'ordre des identifiants comme avant
    # (sans ORDER BY, SQLite lirait l'index unique sur le nom : ordre alphabétique)
    elements = db.session.execute(select(Modele.id, Modele.name).order_by(Modele.id)).mappings().all()
    titre = f"Gestion des {nom_modele.capitalize()}s"
    return render_template(
        "list_items.html", elements=elements, nom_modele=nom_modele, titre=titre
    )


@app.route("/admin/<string:nom_modele>/add", methods=["GET", "POST"])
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
            flash(f"{nom_modele.capitalize()} ajouté avec succès!", "success")
            return redirect(url_for("lister_elements", nom_modele=nom_modele))
        except Exception as e:
            db.session.rollback()
            flash(f"Erreur lors de l'ajout : {e}", "danger")

    titre = f"Ajouter un(e) {nom_modele.capitalize()}"
    return render_template("edit_item.html", form=form, titre=titre)


@app.route("/intervenant/import", methods=["POST"])
@auth_role("member")
def import_intervenant():
    form = UploadIntervenantForm(meta={"csrf": False})
    if form.validate_on_submit():
        file = form.file.data
        csv_file = TextIOWrapper(file, encoding="utf-8-sig")
        csv_reader = csv.DictReader(csv_file, delimiter=";")

        for row in csv_reader:
            try:
                exists = Intervenant.query.filter_by(email=row.get("email")).first()
                if not exists:
                    intervenant = Intervenant(
                        nom=row.get("nom"),
                        prenom=row.get("prenom"),
                        email=row.get("email"),
                        phone=row.get("phone"),
                        statut=row.get("statut"),
                        school_year=row.get("school_year"),
                        major=row.get("major"),
                        disponibilite=int(row.get("disponibilite", 0)),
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
    output = io.StringIO()
    output.write("\ufeff")
    ecriture = csv.writer(output, delimiter=";")
    categories = [
        "nom",
        "prenom",
        "email",
        "phone",
        "statut",
        "school_year",
        "major",
        "disponibilite",
    ]
    ecriture.writerow(categories)

    # Colonnes seules, dans l'ordre de la table : pas un objet ORM par ligne (200 000 au ×10)
    ecriture.writerows(db.session.execute(select(*(getattr(Intervenant, c) for c in categories))))

    output.seek(0)
    reponse = make_response(output.getvalue())
    reponse.headers["Content-Disposition"] = (
        "attachment; filename=export_intervenants.csv"
    )
    reponse.headers["Content-type"] = "text/csv"
    return reponse


@app.route("/admin/<string:nom_modele>/edit/<int:element_id>", methods=["GET", "POST"])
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
            flash(f"{nom_modele.capitalize()} mis à jour avec succès!", "success")
            return redirect(url_for("lister_elements", nom_modele=nom_modele))
        except Exception as e:
            db.session.rollback()
            flash(f"Erreur lors de la mise à jour : {e}", "danger")
    titre = f"Modifier un(e) {nom_modele.capitalize()}"
    return render_template("edit_item.html", form=form, titre=titre)


@app.route("/admin/<string:nom_modele>/delete/<int:element_id>", methods=["POST"])
@auth_role("admin")
def supprimer_element(nom_modele, element_id):
    Modele = MODELES_DISPONIBLES.get(nom_modele)
    if not Modele:
        abort(404)

    element = Modele.query.get_or_404(element_id)
    try:
        db.session.delete(element)
        db.session.commit()
        flash(f"{nom_modele.capitalize()} supprimé avec succès!", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Erreur lors de la suppression : {e}", "danger")
    return redirect(url_for("lister_elements", nom_modele=nom_modele))


@app.route("/client")
@auth_role("member")
def read_client():
    query = select(
        Client.id, Client.company_name, Client.contact_name, Client.email, Client.phone, Client.address,
        Client.city, Client.zip_code, Client.activity_sector, Client.website,
    ).order_by(Client.id)
    nom = request.args.get("NomEntreprise", "").strip()
    if nom:
        query = query.filter(Client.id.in_(ids_par_nom(Client, nom)))
    # Ville, secteur : colonnes déjà sans accents ni majuscules (models.py), comparées directement par SQLite.
    # Appeler sans_accents() sur chaque ligne coûtait 32 ms au ×10 : 50 000 appels d'une fonction Python.
    # Code postal : pas d'accents, et LIKE ignore déjà la casse.
    for parametre, colonne in (
        ("Ville", Client.ville_recherche),
        ("CodePostal", Client.zip_code),
        ("Secteur", Client.secteur_recherche),
    ):
        valeur = sans_accents(request.args.get(parametre, "").strip())
        if valeur:
            query = query.filter(colonne.contains(valeur, autoescape=True))
    return liste_paginee(query, "client.html", "_lignes_clients.html", total_sans_filtre=compteur("clients"))


@app.route("/client/<int:client_id>")
@auth_role("member")
def client_profile(client_id):
    # Ancienne adresse de la fiche client (le template attend un formulaire que cette vue ne fournissait pas)
    return redirect(url_for("profile_client", id=client_id), code=301)


@app.route("/client/add", methods=["GET", "POST"])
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
            activity_sector=form.activity_sector.data,
            city=form.city.data,
        )
        db.session.add(client)
        db.session.flush()

        db.session.commit()
        flash("Client ajouté avec succès!", "success")
        return redirect(url_for("read_client"))
    return render_template(
        "edit_client.html", form=form, title="Ajouter un Intervenant"
    )


@app.route("/client/edit/<int:client_id>", methods=["GET", "POST"])
@auth_role("member")
def edit_client(client_id):
    client = Client.query.get_or_404(client_id)
    form = ClientForm(obj=client)

    if form.validate_on_submit():
        try:
            client.company_name = form.company_name.data
            client.contact_name = form.contact_name.data
            client.email = form.email.data
            client.phone = form.phone.data
            client.address = form.address.data
            client.zip_code = form.zip_code.data
            client.website = form.website.data
            client.activity_sector = form.activity_sector.data
            client.city = form.city.data

            db.session.flush()

            db.session.commit()
            flash("Client mis à jour avec succès!", "success")
            return redirect(url_for("read_client"))
        except Exception as e:
            db.session.rollback()
            flash(f"Erreur lors de la mise à jour : {e}", "danger")
    return render_template(
        "edit_client.html", form=form, title=f"Modifier {client.company_name}"
    )


@app.route("/client/delete/<int:client_id>", methods=["POST"])
@auth_role("member")
def delete_client(client_id):
    client = Client.query.get_or_404(client_id)
    try:
        db.session.delete(client)
        db.session.commit()
        flash("Client supprimé avec succès!", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Erreur lors de la suppression du client : {e}", "danger")
    return redirect(url_for("read_client"))


@app.route("/client/import", methods=["POST"])
@auth_role("member")
def import_client():
    form = UploadClientForm(meta={"csrf": False})
    if form.validate_on_submit():
        file = form.file.data
        csv_file = TextIOWrapper(file, encoding="utf-8")
        csv_reader = csv.DictReader(csv_file, delimiter=";")
        for row in csv_reader:
            client = Client(
                company_name=row.get("company_name"),
                contact_name=row.get("contact_name"),
                email=row.get("email"),
                phone=row.get("phone"),
                address=row.get("address"),
                city=row.get("city"),
                zip_code=row.get("zip_code"),
                activity_sector=row.get("activity_sector"),
                website=row.get("website"),
            )
            db.session.add(client)
        db.session.commit()
    else:
        flash("Pas de fichier", "danger")
    return redirect(url_for("read_client"))


@app.route("/client/export")
@auth_role("member")
def export_client():
    output = io.StringIO()
    output.write("\ufeff")
    ecriture = csv.writer(output, delimiter=";")
    categories = [
        "company_name",
        "contact_name",
        "email",
        "phone",
        "address",
        "city",
        "zip_code",
        "activity_sector",
        "website",
    ]
    ecriture.writerow(categories)
    # Colonnes seules, dans l'ordre de la table : pas un objet ORM par ligne
    ecriture.writerows(db.session.execute(select(*(getattr(Client, c) for c in categories))))
    output.seek(0)
    reponse = make_response(output.getvalue())
    reponse.headers["Content-Disposition"] = "attachment; filename=export_clients.csv"
    reponse.headers["Content-type"] = "text/csv"
    return reponse


@app.route("/client/profile/<int:id>", methods=["GET", "POST"])
@auth_role("member")
def profile_client(id):
    client = Client.query.get_or_404(id)
    form = InteractionForm()

    if form.validate_on_submit():
        nouvelle_interaction = Interaction(
            content=form.content.data, client_id=client.id, date=datetime.now()
        )
        db.session.add(nouvelle_interaction)
        db.session.commit()
        flash("Interaction ajoutée avec succès.", "success")
        return redirect(url_for("profile_client", id=client.id))
    # Projets et historique paginés comme les autres listes, chacun avec son propre numéro de page
    # (un gros client peut avoir des milliers de projets et d'interactions)
    listes = {
        "projets": lambda: paginer(
            select(Projet.id, Projet.name, Projet.description, Projet.status)
            .where(Projet.client_id == client.id).order_by(Projet.id),
            request.args.get("page_projets", 1, type=int),
        ),
        "interactions": lambda: paginer(
            select(Interaction.id, Interaction.content, Interaction.date)
            .where(Interaction.client_id == client.id).order_by(Interaction.id),
            request.args.get("page_interactions", 1, type=int),
        ),
    }
    partiel = request.args.get("partiel")
    if partiel in listes:  # le JavaScript ne demande qu'une des deux listes
        pagination = listes[partiel]()
        return jsonify(
            lignes=render_template(f"_client_{partiel}.html", pagination=pagination),
            pagination=render_template("_pagination.html", pagination=pagination, parametre_page=f"page_{partiel}"),
        )
    return render_template(
        "client_profile.html", client=client, form=form, projets=listes["projets"](), interactions=listes["interactions"]()
    )


# Projets:
@app.route("/projets")
@auth_role("member")
def read_projets():
    # Colonnes seules, avec le nom du client ; intervenants ajoutés ensuite pour les seuls projets de la page
    query = select(
        Projet.id, Projet.name, Projet.description, Projet.status, Client.company_name.label("client_nom")
    ).join(Client, Client.id == Projet.client_id).order_by(Projet.id)
    nom = request.args.get("nom", "").strip()
    if nom:
        query = query.filter(Projet.id.in_(ids_par_nom(Projet, nom)))
    query = filtre_texte(query, Projet.status, request.args.get("statut", ""))
    client = request.args.get("client", "").strip()
    if client:
        query = query.filter(Projet.client_id.in_(ids_par_nom(Client, client)))
    intervenant = request.args.get("intervenant", type=int)
    if intervenant:
        query = query.filter(Projet.intervenants.any(Projet_Intervenant.intervenant_id == intervenant))
    return liste_paginee(query, "projets.html", "_lignes_projets.html", total_sans_filtre=compteur("projets"),
                         completer=completer_projets)


def completer_projets(lignes):
    """Client (son nom) et intervenants des projets d'une page de la liste."""
    for ligne in lignes:
        ligne["client"] = {"company_name": ligne.pop("client_nom")}
    rattacher(lignes, "intervenants", select(
        Projet_Intervenant.projet_id, Intervenant.prenom, Intervenant.nom
    ).join(Intervenant, Intervenant.id == Projet_Intervenant.intervenant_id)
     .order_by(Projet_Intervenant.projet_id, Projet_Intervenant.intervenant_id),
        lambda prenom, nom: {"intervenant": {"prenom": prenom, "nom": nom}})


@app.route("/projets/add", methods=["GET", "POST"])
@auth_role("member")
def create_projet():

    form = ProjetForm()
    if form.validate_on_submit():
        projet = Projet(
            name=form.name.data,
            client_id=form.client_id.data,
            description=form.description.data,
            start_date=form.start_date.data,
            end_date=form.end_date.data,
            status=form.status.data,
        )
        db.session.add(projet)
        db.session.flush()
        for entry in form.competences.entries:
            comp = ProjetCompetence(
                competence_id=entry.form.competence_id.data,
                niveau_requis=entry.form.niveau_requis.data,
            )
            projet.competences_requises.append(comp)
        for intervenant_id in form.intervenants.data:
            liaison = Projet_Intervenant(
                projet_id=projet.id, intervenant_id=intervenant_id
            )
            db.session.add(liaison)
        db.session.commit()
        flash("Projet ajouté avec succès!", "success")
        return redirect(url_for("read_projets"))
    return render_template("edit_projet.html", form=form, title="Ajouter un Projet")


@app.route("/projets/edit/<int:projet_id>", methods=["GET", "POST"])
@auth_role("member")
def edit_projet(projet_id):
    projet = Projet.query.get_or_404(projet_id)
    form = ProjetForm(obj=projet)

    if request.method == "GET":
        form.intervenants.data = [
            liaison.intervenant_id for liaison in projet.intervenants
        ]
        # Le champ du formulaire s'appelle « competences » et la relation « competences_requises » : obj=projet ne
        # les remplit donc pas. Sans ces lignes, le formulaire arrivait vide et l'enregistrer effaçait les compétences.
        for exigence in projet.competences_requises:
            form.competences.append_entry({"competence_id": exigence.competence_id, "niveau_requis": exigence.niveau_requis})
            form.competences[-1].competence_id.choices = form.all_competences

    if form.validate_on_submit():
        try:
            projet.name = form.name.data
            projet.client_id = form.client_id.data
            projet.description = form.description.data
            projet.start_date = form.start_date.data
            projet.end_date = form.end_date.data
            projet.status = form.status.data
            Projet_Intervenant.query.filter_by(projet_id=projet.id).delete()
            projet.competences_requises = []
            db.session.flush()  # anciennes lignes supprimées avant d'insérer les nouvelles (même clé si on garde une compétence)
            for entry in form.competences.entries:
                nouvelle_comp = ProjetCompetence(
                    competence_id=entry.form.competence_id.data,
                    niveau_requis=entry.form.niveau_requis.data,
                )
                projet.competences_requises.append(nouvelle_comp)
            for intervenant_id in form.intervenants.data:
                nouvelle_liaison = Projet_Intervenant(
                    projet_id=projet.id, intervenant_id=intervenant_id
                )
                db.session.add(nouvelle_liaison)

            db.session.commit()
            flash("Projet mis à jour avec succès!", "success")
            return redirect(url_for("read_projets"))
        except Exception as e:
            db.session.rollback()
            print(e)
            flash(f"Erreur lors de la mise à jour : {e}", "danger")
    return render_template(
        "edit_projet.html", form=form, title=f"Modifier {projet.name}"
    )


@app.route("/projets/delete/<int:projet_id>", methods=["POST"])
@auth_role("member")
def delete_projet(projet_id):
    projet = Projet.query.get_or_404(projet_id)
    try:
        db.session.delete(projet)
        db.session.commit()
        flash("Projet supprimé avec succès!", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Erreur lors de la suppression du projet : {e}", "danger")
    return redirect(url_for("read_projets"))


@app.route("/projet/profile/<int:id>")
@auth_role("member")
def profile_projet(id):
    # Colonnes seules : le projet et son client (une requête), puis ses intervenants
    ligne = db.session.execute(select(
        Projet.id, Projet.name, Projet.description, Projet.status, Projet.start_date, Projet.end_date,
        Client.id.label("client_id"), Client.company_name, Client.contact_name,
    ).outerjoin(Client, Client.id == Projet.client_id).where(Projet.id == id)).mappings().first()
    if ligne is None:
        abort(404)
    projet = {cle: ligne[cle] for cle in ("id", "name", "description", "status", "start_date", "end_date")}
    projet["client"] = (
        {"id": ligne["client_id"], "company_name": ligne["company_name"], "contact_name": ligne["contact_name"]}
        if ligne["client_id"] is not None else None
    )
    rattacher([projet], "intervenants", select(
        Projet_Intervenant.projet_id, Intervenant.id, Intervenant.prenom, Intervenant.nom, Intervenant.major
    ).join(Intervenant, Intervenant.id == Projet_Intervenant.intervenant_id)
     .order_by(Projet_Intervenant.intervenant_id),
        lambda id_, prenom, nom, major: {"intervenant": {"id": id_, "prenom": prenom, "nom": nom, "major": major}})
    return render_template("projet_profile.html", projet=projet)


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


@app.route("/matching")
@auth_role("member")
def matching_page():
    # Les scores lisent les compétences de chaque projet et de chaque intervenant : on les charge d'un coup
    projets = Projet.query.options(selectinload(Projet.competences_requises), selectinload(Projet.client)).all()
    intervenants = Intervenant.query.options(selectinload(Intervenant.competences)).all()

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
            resultats_affichage.append(
                {"projet": projet, "intervenant": intervenant, "score": score}
            )
            ids_projets_assignes.append(p_id)

    projets_orphelins = [p for p in projets if p.id not in ids_projets_assignes]

    return render_template(
        "matching.html", results=resultats_affichage, orphelins=projets_orphelins
    )


@app.route("/projets/import", methods=["POST"])
@auth_role("member")
def import_projet():
    form = UploadProjetForm(meta={"csrf": False})
    if form.validate_on_submit():
        file = form.file.data
        csv_file = TextIOWrapper(file, encoding="utf-8-sig")
        csv_reader = csv.DictReader(csv_file, delimiter=";")

        for row in csv_reader:
            try:
                d_start = (
                    datetime.strptime(row.get("start_date"), "%Y-%m-%d").date()
                    if row.get("start_date")
                    else None
                )
                d_end = (
                    datetime.strptime(row.get("end_date"), "%Y-%m-%d").date()
                    if row.get("end_date")
                    else None
                )

                projet = Projet(
                    name=row.get("name"),
                    description=row.get("description"),
                    status=row.get("status"),
                    client_id=int(row.get("client_id")),
                    start_date=d_start,
                    end_date=d_end,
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
    output = io.StringIO()
    output.write("\ufeff")
    ecriture = csv.writer(output, delimiter=";")

    categories = [
        "name",
        "client_id",
        "description",
        "start_date",
        "end_date",
        "status",
    ]
    ecriture.writerow(categories)

    # Colonnes seules, dans l'ordre de la table : pas un objet ORM par ligne
    ecriture.writerows(db.session.execute(select(*(getattr(Projet, c) for c in categories))))

    output.seek(0)
    reponse = make_response(output.getvalue())
    reponse.headers["Content-Disposition"] = "attachment; filename=export_projets.csv"
    reponse.headers["Content-type"] = "text/csv"
    return reponse


@app.route("/<string:page_name>")
@auth_role("member")
def show_page(page_name):
    try:
        return render_template(f"{page_name}.html")
    except TemplateNotFound:
        abort(404)


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG") == "1", host="127.0.0.1")
