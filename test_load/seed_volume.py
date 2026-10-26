"""Remplit la base selon un profil d'entreprise (voir HYPOTHESES.md).

Usage, depuis la racine du projet, sur une base de démo fraîche :
    python test_load/seed_volume.py ecole|regional|national|national_x10|national_x100

Les répartitions sont volontairement inégales (quelques gros clients, des compétences
très demandées, beaucoup d'intervenants avec peu de compétences...) comme dans la réalité.
Noms, entreprises, villes, projets et tâches sont plausibles (donnees_realistes.py) : les recherches
se comportent comme sur de vraies données.
Génération par paquets : la mémoire reste bornée, même pour des dizaines de millions de lignes.
"""
import os
import random
import sys
from datetime import date, datetime, timedelta
from itertools import accumulate, islice

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import func, insert, select
from app import app
from extensions import db
from models import (Client, Competence, Interaction, Intervenant, Intervenant_Competence, Projet,
                    Projet_Intervenant, ProjetCompetence, Tache, sans_accents)
from donnees_realistes import Generateur, noms_de_competences

PROFILS = {
    #                  intervenants  projets    clients  compétences
    "ecole":          (500,          200,       300,     30),
    "regional":       (5_000,        2_000,     1_500,   100),
    "national":       (20_000,       15_000,    5_000,   200),
    "national_x10":   (200_000,      150_000,   50_000,  2_000),
    "national_x100":  (2_000_000,    1_500_000, 500_000, 20_000),
}
PAQUET = 20_000  # éléments « parents » insérés (avec leurs lignes liées) avant chaque commit

profil = sys.argv[1] if len(sys.argv) > 1 else ""
if profil not in PROFILS:
    sys.exit(f"Usage : python test_load/seed_volume.py {'|'.join(PROFILS)}")
ni, np_, nc, ncomp = PROFILS[profil]
random.seed(0)
gen = Generateur(0)


def max_id(model):
    return db.session.query(func.max(model.id)).scalar() or 0


def identifiants(model):
    return [i for (i,) in db.session.execute(select(model.id))]


def bulk(model, rows):
    if rows:
        db.session.execute(insert(model), rows)


def par_paquets(ids):
    for debut in range(0, len(ids), PAQUET):
        yield ids[debut:debut + PAQUET]


def poids_decroissants(n):
    """Poids cumulés 1, 1/2, 1/3... : les premiers éléments sont bien plus souvent tirés (calculés une seule fois)."""
    return list(accumulate(1 / (rang + 1) for rang in range(n)))


def echeance(statut):
    """Échéance d'une tâche : passée si elle est terminée, proche si elle est en cours, à venir sinon ; 10 % sans échéance."""
    if random.random() < 0.1:
        return None
    jours = {"done": (-400, -1), "doing": (-10, 30), "todo": (0, 120)}[statut]
    return date.today() + timedelta(days=random.randint(*jours))


def longue_traine(n_max, alpha=1.5):
    """Entier entre 1 et n_max, petit la plupart du temps, parfois grand (loi de Pareto)."""
    return min(n_max, int(random.paretovariate(alpha)))


with app.app_context():
    # Compétences : les premières sont beaucoup plus demandées que les dernières
    d = max_id(Competence)
    existantes = {nom for (nom,) in db.session.execute(select(Competence.name))}
    nouvelles = islice((n for n in noms_de_competences() if n not in existantes), max(0, ncomp - len(existantes)))
    bulk(Competence, [{"id": d + k + 1, "name": nom} for k, nom in enumerate(nouvelles)])
    comps = identifiants(Competence)
    cumul_comps = poids_decroissants(len(comps))

    def tirer_competences(n):
        return set(random.choices(comps, cum_weights=cumul_comps, k=n))

    # Clients et leurs interactions (quelques clients concentrent la plupart des échanges)
    d = max_id(Client)
    for paquet in par_paquets(range(d + 1, d + 1 + nc - Client.query.count())):
        lignes = []
        for i in paquet:
            nom, (ville, code_postal), secteur = gen.entreprise(), gen.ville(), gen.secteur()
            lignes.append({"id": i, "company_name": nom, "recherche": sans_accents(nom), "city": ville,
                           "ville_recherche": sans_accents(ville), "zip_code": code_postal, "activity_sector": secteur,
                           "secteur_recherche": sans_accents(secteur)})
        bulk(Client, lignes)
        bulk(Interaction, [{"client_id": i, "content": gen.interaction(),
                            "date": datetime.now() - timedelta(days=random.randint(0, 1000))}
                           for i in paquet for _ in range(longue_traine(200, 0.8))])
        db.session.commit()
    client_ids = identifiants(Client)
    noms_clients = dict(db.session.execute(select(Client.id, Client.company_name)).all())
    cumul_clients = poids_decroissants(len(client_ids))

    # Intervenants et leurs compétences (de 1 à 15, la plupart en ont peu)
    d = max_id(Intervenant)
    for paquet in par_paquets(range(d + 1, d + 1 + ni - Intervenant.query.count())):
        lignes = []
        for i in paquet:
            prenom, nom = gen.prenom(), gen.nom()
            lignes.append({"id": i, "nom": nom, "prenom": prenom, "recherche": sans_accents(f"{prenom} {nom}"),
                           "email": f"{sans_accents(prenom)}.{sans_accents(nom).replace(' ', '')}{i}@exemple.fr",
                           "statut": random.choices(["FISE", "FISA", "FISEA"], weights=[6, 3, 1])[0], "disponibilite": 1})
        bulk(Intervenant, lignes)
        bulk(Intervenant_Competence, [{"intervenant_id": i, "competence_id": c, "niveau_competence": random.randint(1, 5)}
                                      for i in paquet for c in tirer_competences(longue_traine(15, 1.2))])
        db.session.commit()
    int_ids = identifiants(Intervenant)

    # Projets : compétences requises, intervenants affectés et tâches du kanban
    d = max_id(Projet)
    for paquet in par_paquets(range(d + 1, d + 1 + np_ - Projet.query.count())):
        clients_tires = random.choices(client_ids, cum_weights=cumul_clients, k=len(paquet))
        noms = [gen.projet(noms_clients[client])[:100] for client in clients_tires]
        bulk(Projet, [{"id": p, "name": nom, "recherche": sans_accents(nom),
                       "description": "Mission de conseil.", "client_id": client,
                       "status": random.choice(["En cours", "Terminé", "En attente"]),
                       "start_date": date(2023, 1, 1) + timedelta(days=random.randint(0, 1000))}
                      for p, client, nom in zip(paquet, clients_tires, noms)])
        bulk(ProjetCompetence, [{"projet_id": p, "competence_id": c, "niveau_requis": random.randint(1, 5)}
                                for p in paquet for c in tirer_competences(random.randint(2, 6))])
        bulk(Projet_Intervenant, [{"projet_id": p, "intervenant_id": i}
                                  for p in paquet for i in set(random.choices(int_ids, k=random.randint(1, 5)))])
        taches = []
        for p in paquet:
            for _ in range(random.randint(0, 20)):
                statut = random.choices(["todo", "doing", "done"], weights=[2, 1, 7])[0]
                taches.append({"name": gen.tache(), "description": "À faire.", "projet_id": p,
                               "intervenant_id": random.choice(int_ids), "status": statut,
                               "end_date": echeance(statut)})
        bulk(Tache, taches)
        db.session.commit()

    for m in (Competence, Client, Interaction, Intervenant, Intervenant_Competence, Projet, Tache):
        print(f"{m.__tablename__:24s} {m.query.count():>10}")
