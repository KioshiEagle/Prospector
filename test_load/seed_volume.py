"""Remplit la base selon un profil d'entreprise (voir HYPOTHESES.md).

Usage, depuis la racine du projet, sur une base de démo fraîche :
    python test_load/seed_volume.py ecole|regional|national

Les répartitions sont volontairement inégales (quelques gros clients, des compétences
très demandées, beaucoup d'intervenants avec peu de compétences...) comme dans la réalité.
"""
import os
import random
import sys
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import func, insert
from app import app
from extensions import db
from models import (Client, Competence, Interaction, Intervenant, Intervenant_Competence, Projet,
                    Projet_Intervenant, ProjetCompetence, Tache)

PROFILS = {
    #             intervenants  projets  clients  compétences
    "ecole":     (500,          200,     300,     30),
    "regional":  (5_000,        2_000,   1_500,   100),
    "national":  (20_000,       15_000,  5_000,   200),
}

profil = sys.argv[1] if len(sys.argv) > 1 else ""
if profil not in PROFILS:
    sys.exit(f"Usage : python test_load/seed_volume.py {'|'.join(PROFILS)}")
ni, np_, nc, ncomp = PROFILS[profil]
random.seed(0)


def max_id(model):
    return db.session.query(func.max(model.id)).scalar() or 0


def bulk(model, rows):
    if rows:
        db.session.execute(insert(model), rows)


def longue_traine(n_max, alpha=1.5):
    """Entier entre 1 et n_max, petit la plupart du temps, parfois grand (loi de Pareto)."""
    return min(n_max, int(random.paretovariate(alpha)))


with app.app_context():
    # Compétences : les premières sont beaucoup plus demandées que les dernières
    d = max_id(Competence)
    bulk(Competence, [{"id": d + k + 1, "name": f"Compétence {d + k + 1}"}
                      for k in range(ncomp - Competence.query.count())])
    comps = [c.id for c in Competence.query.all()]
    poids_comps = [1 / (rang + 1) for rang in range(len(comps))]

    def tirer_competences(n):
        return set(random.choices(comps, weights=poids_comps, k=n))

    # Clients et leurs interactions (quelques clients concentrent la plupart des échanges)
    d = max_id(Client)
    nouveaux_clients = list(range(d + 1, d + 1 + nc - Client.query.count()))
    bulk(Client, [{"id": i, "company_name": f"Client {i}", "city": "Nancy"} for i in nouveaux_clients])
    client_ids = [c.id for c in Client.query.all()]
    bulk(Interaction, [{"client_id": i, "content": "Échange téléphonique avec le client.",
                        "date": datetime.now() - timedelta(days=random.randint(0, 1000))}
                       for i in nouveaux_clients for _ in range(longue_traine(200, 0.8))])

    # Intervenants et leurs compétences (de 1 à 15, la plupart en ont peu)
    d = max_id(Intervenant)
    nouveaux_int = list(range(d + 1, d + 1 + ni - Intervenant.query.count()))
    bulk(Intervenant, [{"id": i, "nom": f"Nom{i}", "prenom": f"Prenom{i}", "email": f"i{i}@x.fr",
                        "disponibilite": 1} for i in nouveaux_int])
    bulk(Intervenant_Competence, [{"intervenant_id": i, "competence_id": c, "niveau_competence": random.randint(1, 5)}
                                  for i in nouveaux_int for c in tirer_competences(longue_traine(15, 1.2))])
    int_ids = [i.id for i in Intervenant.query.all()]

    # Projets : compétences requises, intervenants affectés et tâches du kanban
    d = max_id(Projet)
    nouveaux_proj = list(range(d + 1, d + 1 + np_ - Projet.query.count()))
    bulk(Projet, [{"id": p, "name": f"Projet {p}", "description": "Mission de conseil.",
                   "client_id": random.choices(client_ids, weights=[1 / (r + 1) for r in range(len(client_ids))])[0],
                   "status": random.choice(["En cours", "Terminé", "En attente"]),
                   "start_date": date(2023, 1, 1) + timedelta(days=random.randint(0, 1000))} for p in nouveaux_proj])
    bulk(ProjetCompetence, [{"projet_id": p, "competence_id": c, "niveau_requis": random.randint(1, 5)}
                            for p in nouveaux_proj for c in tirer_competences(random.randint(2, 6))])
    bulk(Projet_Intervenant, [{"projet_id": p, "intervenant_id": i}
                              for p in nouveaux_proj for i in set(random.choices(int_ids, k=random.randint(1, 5)))])
    bulk(Tache, [{"name": f"Tâche {k}", "description": "À faire.", "projet_id": p,
                  "intervenant_id": random.choice(int_ids),
                  "status": random.choices(["todo", "doing", "done"], weights=[2, 1, 7])[0]}
                 for p in nouveaux_proj for k in range(random.randint(0, 20))])

    db.session.commit()
    for m in (Competence, Client, Interaction, Intervenant, Intervenant_Competence, Projet, Tache):
        print(f"{m.__tablename__:24s} {m.query.count():>8}")
