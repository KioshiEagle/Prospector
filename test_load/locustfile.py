"""Scénario Locust : les utilisateurs de l'application et tout ce qu'ils peuvent y faire.

Lancer depuis la racine du projet, serveur démarré :
    locust -f test_load/locustfile.py -H http://127.0.0.1:5000

Profils d'utilisateurs (le total -u les inclut tous) :
    Utilisateur  membre du staff : consulte, filtre, crée/modifie/supprime ses tâches, clients, projets...
    Responsable  lance le matching, les exports et les imports CSV (rare et coûteux)
    Admin        gère les référentiels (compétences, portfolios, documents) et consulte les comptes
    Visiteur     crée un compte depuis la page de connexion

Routes volontairement absentes, et pourquoi :
    /login/google, /login/google/authorized   connexion Google : service externe, on ne le teste pas en charge
    /static/...                               fichiers mis en cache par le navigateur (servis par nginx en production)
    /admin/user|role/new|edit|delete|action|ajax|export|details, /admin/static
                                              internes de Flask-Admin : modifier comptes et rôles pendant le test
                                              casserait les comptes de test ; seules les listes sont consultées
    /<page_name>                              page « attrape-tout » : le menu ne l'utilise que pour /client,
                                              /projets et /matching, déjà couvertes par leurs vraies routes

Variables d'environnement :
    WAIT_MIN / WAIT_MAX   temps de réflexion entre deux clics, en secondes (défaut 5 / 15)
    NOWAIT=1              aucune pause (mesure du débit maximal)
    DB_PATH               base SQLite où lire les identifiants (défaut instance/database.db)
    N_RESPONSABLES        nombre de responsables (défaut 2)
    N_ADMINS              nombre d'administrateurs (défaut 1, nécessite seed_users.py --admins)
    N_VISITEURS           nombre de visiteurs qui créent un compte (défaut 1)
    SANS_MATCHING=1       les responsables ne lancent plus le matching (exports et imports seulement)
"""
import os
import random
import sqlite3
import uuid
from locust import HttpUser, task, between, constant

import criteres  # noqa: F401  page http://localhost:8089/criteres + échec du test si critères non respectés
from formulaires import champs_formulaire

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.getenv("DB_PATH", os.path.join(RACINE, "instance", "database.db"))


def base():
    return sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=5)


# On lit les identifiants qui existent vraiment, pour répartir les requêtes sur toute la base
# (viser toujours les mêmes lignes fausse le test : cache trop efficace ou contention artificielle).
ECHANTILLON = 20_000  # noms à taper dans les recherches : au plus 20 000, tirés au hasard dans toute la table

with base() as cx:
    def colonne(requete):
        return [r[0] for r in cx.execute(requete)]

    def identifiants(table):
        """Toute la plage d'identifiants de la table : chaque requête peut viser n'importe quelle ligne de la base.
        Un range ne prend pas de mémoire, même pour 15 millions de lignes (random.choice y tire directement)."""
        mini, maxi = cx.execute(f"SELECT min(id), max(id) FROM {table}").fetchone()
        return range(mini, maxi + 1)

    def echantillon(table, expression):
        """Valeurs d'au plus ECHANTILLON lignes de la table, tirées au hasard parmi toutes ses lignes."""
        mini, maxi, nombre = cx.execute(f"SELECT min(id), max(id), count(*) FROM {table}").fetchone()
        if nombre <= ECHANTILLON:
            return colonne(f"SELECT {expression} FROM {table}")
        tires = random.sample(range(mini, maxi + 1), ECHANTILLON)
        valeurs = []
        for debut in range(0, len(tires), 5_000):
            paquet = tires[debut:debut + 5_000]
            valeurs += colonne(f"SELECT {expression} FROM {table} WHERE id IN ({','.join(map(str, paquet))})")
        return valeurs

    INTERVENANTS = identifiants("intervenants")
    CLIENTS = identifiants("clients")
    PROJETS = identifiants("projets")
    TACHES = identifiants("taches")
    # Textes tapés dans les filtres du dashboard
    NOMS_FILTRES = {
        "client": echantillon("clients", "company_name"),
        "projet": echantillon("projets", "name"),
        "intervenant": echantillon("intervenants", "prenom || ' ' || nom"),
    }
    # Villes tapées dans le filtre de la liste des clients : tirées parmi les clients, donc selon leur fréquence
    VILLES = [v for v in echantillon("clients", "city") if v] or ["Nancy"]
    COMPTES = colonne("SELECT email FROM user WHERE email LIKE 'loadtest%'")
    ADMINS = colonne("SELECT email FROM user WHERE email LIKE 'loadadmin%'")
if not COMPTES:
    raise SystemExit("Aucun compte de test : lancer d'abord python test_load/seed_users.py")


def trouver_id(table, colonne_nom, valeur):
    """Identifiant d'un élément qu'on vient de créer (l'application ne le renvoie pas)."""
    with base() as cx:
        ligne = cx.execute(f"SELECT id FROM {table} WHERE {colonne_nom} = ?", (valeur,)).fetchone()
    return ligne[0] if ligne else None


def unique(prefixe):
    return f"LT-{prefixe}-{uuid.uuid4().hex[:8]}"


class Connecte(HttpUser):
    abstract = True
    comptes = COMPTES

    def on_start(self):
        self.connexion()

    def connexion(self):
        with self.client.post("/login", data={"LoginName": random.choice(self.comptes), "LoginPassword": "password123"},
                              name="POST /login", catch_response=True) as r:
            if "/login" in r.url:
                r.failure("login échoué")

    def envoyer_formulaire(self, url_page, url_envoi, nom, modifications=None):
        """Ouvre la page du formulaire puis l'envoie, comme un navigateur. Échec si l'application le refuse."""
        page = self.client.get(url_page, name=f"{nom} (formulaire)")
        champs = champs_formulaire(page.text, modifications)
        with self.client.post(url_envoi, data=champs, name=nom, catch_response=True) as r:
            # Formulaire accepté = redirection ; refusé = la page du formulaire revient avec les erreurs
            if champs is None or not r.history:
                r.failure("formulaire refusé ou introuvable")

    def creer_puis_trouver(self, url, nom, table, colonne_nom, modifications):
        self.envoyer_formulaire(url, url, nom, modifications)
        return trouver_id(table, colonne_nom, modifications[colonne_nom])


class Utilisateur(Connecte):
    """Membre du staff. Poids = journée type : surtout de la consultation, quelques modifications."""
    wait_time = constant(0) if os.getenv("NOWAIT") else between(float(os.getenv("WAIT_MIN", 5)),
                                                                  float(os.getenv("WAIT_MAX", 15)))

    def on_start(self):
        super().on_start()
        # Ce que cet utilisateur a créé : il ne supprime que ses propres éléments
        self.crees = {"tache": [], "client": [], "projet": [], "intervenant": []}

    # --- Consultation ---
    @task(20)
    def dashboard(self):
        self.client.get("/", name="/ (dashboard)")

    @task(8)
    def filtrer_taches(self):
        filtre = random.choice(list(NOMS_FILTRES))
        texte = random.choice(NOMS_FILTRES[filtre])
        # Comme le navigateur : une requête renvoie les 3 colonnes filtrées
        self.client.get("/taches", params={filtre: texte}, name="/taches (filtre)")

    @task(4)
    def afficher_plus_taches(self):
        self.client.get("/taches", params={"statut": random.choice(["todo", "doing", "done"]), "offset": 10},
                        name="/taches (afficher plus)")

    @task(20)
    def fiche_intervenant(self):
        self.client.get(f"/intervenant/{random.choice(INTERVENANTS)}", name="/intervenant/[id]")

    @task(10)
    def fiche_client(self):
        self.client.get(f"/client/profile/{random.choice(CLIENTS)}", name="/client/profile/[id]")

    @task(2)
    def fiche_client_simple(self):
        self.client.get(f"/client/{random.choice(CLIENTS)}", name="/client/[id]")

    @task(10)
    def fiche_projet(self):
        self.client.get(f"/projet/profile/{random.choice(PROJETS)}", name="/projet/profile/[id]")

    @task(10)
    def intervenants(self):
        self.client.get("/intervenant")

    @task(10)
    def projets(self):
        self.client.get("/projets")

    @task(5)
    def clients(self):
        self.client.get("/client")

    @task(6)
    def parcourir_liste(self):
        # Page suivante ou filtre dans une liste paginée (requête partielle envoyée par le JavaScript)
        liste, filtres = random.choice([
            ("/intervenant", {"statuts": random.choice(["FISE", "FISA,FISEA", "FISE,FISA,FISEA"])}),
            ("/projets", {"client": random.choice(NOMS_FILTRES["client"])}),
            ("/client", {"Ville": random.choice(VILLES)}),
        ])
        params = {"partiel": 1, "page": random.randint(2, 4)} if random.random() < 0.5 else {"partiel": 1, "page": 1, **filtres}
        self.client.get(liste, params=params, name=f"{liste} (page ou filtre)")

    @task(2)
    def profil(self):
        self.client.get("/profile")

    @task(1)
    def rgpd(self):
        self.client.get("/rgpd")

    # --- Kanban ---
    @task(10)
    def deplacer_tache(self):
        self.client.post("/task/update", json={"task_id": random.choice(TACHES),
                                               "status": random.choice(["todo", "doing", "done"])})

    def chercher(self, modele, noms):
        # Ce qu'envoie le champ de recherche quand on tape le début d'un nom (une requête par pause de frappe)
        nom = random.choice(noms)
        self.client.get(f"/suggestions/{modele}", params={"q": nom[:random.randint(4, len(nom))]},
                        name=f"/suggestions/{modele}")

    @task(3)
    def ajouter_tache(self):
        self.chercher("projets", NOMS_FILTRES["projet"])
        self.chercher("intervenants", NOMS_FILTRES["intervenant"])
        nom = unique("tache")
        self.client.post("/task/add", data={"name": nom, "description": "Créée par le test de charge",
                                            "projet_id": random.choice(PROJETS),
                                            "intervenant_id": random.choice(INTERVENANTS), "end_date": "2027-01-15"})
        if (id_tache := trouver_id("taches", "name", nom)):
            self.crees["tache"].append(id_tache)

    @task(2)
    def modifier_tache(self):
        if self.crees["tache"]:
            self.chercher("intervenants", NOMS_FILTRES["intervenant"])
            self.client.post("/task/edit", data={"task_id": random.choice(self.crees["tache"]), "name": unique("tache"),
                                                 "description": "Modifiée", "intervenant_id": "", "end_date": ""})

    @task(2)
    def supprimer_tache(self):
        if self.crees["tache"]:
            self.client.post("/task/delete", data={"task_id": self.crees["tache"].pop()})

    # --- Clients ---
    @task(3)
    def ajouter_interaction(self):
        url = f"/client/profile/{random.choice(CLIENTS)}"
        self.envoyer_formulaire(url, url, "/client/profile/[id] (interaction)",
                                {"content": "Appel de suivi (test de charge)"})

    @task(1)
    def ajouter_client(self):
        id_client = self.creer_puis_trouver("/client/add", "/client/add", "clients", "company_name", {
            "company_name": unique("client"), "contact_name": "Test", "address": "1 rue du Test", "city": "Nancy", "zip_code": "54000",
            "email": "test@example.com", "website": "https://example.com", "activity_sector": "Test"})
        if id_client:
            self.crees["client"].append(id_client)

    @task(1)
    def modifier_client(self):
        if self.crees["client"]:
            url = f"/client/edit/{random.choice(self.crees['client'])}"
            self.envoyer_formulaire(url, url, "/client/edit/[id]", {"city": "Metz"})

    @task(1)
    def supprimer_client(self):
        if self.crees["client"]:
            self.client.post(f"/client/delete/{self.crees['client'].pop()}", name="/client/delete/[id]")

    # --- Projets ---
    @task(1)
    def ajouter_projet(self):
        # Le client se choisit par recherche : on tape son nom, puis on envoie l'identifiant de la suggestion
        self.chercher("clients", NOMS_FILTRES["client"])
        id_projet = self.creer_puis_trouver("/projets/add", "/projets/add", "projets", "name", {
            "name": unique("projet"), "description": "Projet créé par le test de charge",
            "client_id": str(random.choice(CLIENTS))})
        if id_projet:
            self.crees["projet"].append(id_projet)

    @task(1)
    def modifier_projet(self):
        if self.crees["projet"]:
            url = f"/projets/edit/{random.choice(self.crees['projet'])}"
            self.envoyer_formulaire(url, url, "/projets/edit/[id]", {"description": "Description modifiée"})

    @task(1)
    def supprimer_projet(self):
        if self.crees["projet"]:
            self.client.post(f"/projets/delete/{self.crees['projet'].pop()}", name="/projets/delete/[id]")

    # --- Intervenants ---
    @task(1)
    def ajouter_intervenant(self):
        email = f"{unique('intervenant')}@test.fr"
        id_intervenant = self.creer_puis_trouver("/intervenant/add", "/intervenant/add", "intervenants", "email", {
            "nom": "Test", "prenom": "Charge", "email": email})
        if id_intervenant:
            self.crees["intervenant"].append(id_intervenant)

    @task(1)
    def modifier_intervenant(self):
        if self.crees["intervenant"]:
            url = f"/intervenant/edit/{random.choice(self.crees['intervenant'])}"
            self.envoyer_formulaire(url, url, "/intervenant/edit/[id]", {"major": "Informatique"})

    @task(1)
    def supprimer_intervenant(self):
        if self.crees["intervenant"]:
            self.client.post(f"/intervenant/delete/{self.crees['intervenant'].pop()}", name="/intervenant/delete/[id]")

    # --- Fin de session ---
    @task(1)
    def se_deconnecter(self):
        self.client.get("/logout")
        self.connexion()


class Responsable(Connecte):
    """Opérations rares et coûteuses (toutes les 1 à 5 min), quel que soit le nombre d'utilisateurs."""
    fixed_count = int(os.getenv("N_RESPONSABLES", 2))
    abstract = fixed_count == 0  # pour Locust, fixed_count = 0 veut dire « pas de nombre fixe », pas « aucun »
    wait_time = between(60, 300)

    # SANS_MATCHING=1 : au profil national, un seul matching occupe un thread pendant des dizaines de minutes
    @task(0 if os.getenv("SANS_MATCHING") else 4)
    def matching(self):
        self.client.get("/matching")

    @task(1)
    def exports(self):
        for url in ("/client/export", "/intervenant/export", "/projets/export"):
            self.client.get(url)

    @task(1)
    def imports(self):
        # Petits fichiers CSV de 2 lignes, au format attendu par chaque import
        csv = {
            "/client/import": "company_name;contact_name;email;phone;address;city;zip_code;activity_sector;website\n"
                              + "".join(f"{unique('client')};Test;t@test.fr;;1 rue;Nancy;54000;Test;https://e.com\n"
                                        for _ in range(2)),
            "/intervenant/import": "nom;prenom;email;phone;statut;school_year;major;disponibilite\n"
                                   + "".join(f"Test;Import;{unique('intervenant')}@test.fr;;FISE;1A;Info;5\n"
                                             for _ in range(2)),
            "/projets/import": "name;description;status;client_id;start_date;end_date\n"
                               + "".join(f"{unique('projet')};Import;En cours;{random.choice(CLIENTS)};2026-01-01;\n"
                                         for _ in range(2)),
        }
        for url, contenu in csv.items():
            self.client.post(url, files={"file": ("import.csv", contenu.encode(), "text/csv")})


class Admin(Connecte):
    """Administrateur : gère les référentiels et consulte les comptes, de temps en temps."""
    fixed_count = int(os.getenv("N_ADMINS", 1))
    abstract = not ADMINS or fixed_count == 0   # sans compte admin (seed_users.py --admins), ou N_ADMINS=0 : désactivé
    comptes = ADMINS
    wait_time = between(30, 120)

    def on_start(self):
        super().on_start()
        self.competences = []

    @task(2)
    def referentiels(self):
        self.client.get(f"/admin/{random.choice(['competence', 'portfolio', 'document'])}", name="/admin/[modele]")

    @task(1)
    def comptes_et_roles(self):
        for url in ("/admin/", "/admin/user/", "/admin/role/"):
            self.client.get(url)

    @task(1)
    def ajouter_competence(self):
        nom = unique("competence")
        self.envoyer_formulaire("/admin/competence/add", "/admin/competence/add", "/admin/[modele]/add",
                                {"name": nom, "description": "Test de charge"})
        if (id_comp := trouver_id("competence", "name", nom)):
            self.competences.append(id_comp)

    @task(1)
    def modifier_competence(self):
        if self.competences:
            url = f"/admin/competence/edit/{random.choice(self.competences)}"
            self.envoyer_formulaire(url, url, "/admin/[modele]/edit/[id]", {"description": "Modifiée"})

    @task(1)
    def supprimer_competence(self):
        if self.competences:
            self.client.post(f"/admin/competence/delete/{self.competences.pop()}", name="/admin/[modele]/delete/[id]")


class Visiteur(HttpUser):
    """Quelqu'un qui découvre l'application et crée son compte."""
    fixed_count = int(os.getenv("N_VISITEURS", 1))
    abstract = fixed_count == 0
    wait_time = between(60, 300)

    @task
    def creer_compte(self):
        self.client.get("/login")
        nom = unique("compte")
        self.client.post("/signup", data={"RegisterUsername": nom, "RegisterName": "Test", "RegisterEmail": f"{nom}@test.fr",
                                          "RegisterPassword": "password123", "RegisterRepPassword": "password123",
                                          "RegisterAgreed": "on"})
