"""Générateurs de données plausibles pour seed_volume.py : noms, entreprises, villes, projets, tâches.

But : que les recherches se comportent comme sur de vraies données. Des noms qui commencent tous par « Prenom »
ou des clients tous à Nancy faussent les mesures : un début de nom correspond alors à toute la table.

- Prénoms et noms : quelques noms très courants (Martin, Bernard...) et une longue traîne de noms rares.
- Entreprises : plusieurs formes (« Moreau SAS », « Atlantique Logistique », « BTX Ingénierie », « Groupe Petit »...).
- Villes : pondérées par leur poids économique (Paris en tête), avec un code postal cohérent.
- Projets : « action + objet » (« Refonte du site web », « Migration ERP »...) : beaucoup commencent pareil, comme en vrai.
- Tâches : intitulés courants et échéances (passées pour les tâches terminées, à venir pour les autres).
"""
import random
from itertools import accumulate


def poids_cumules(n, decalage):
    """Poids 1/(rang + décalage) cumulés : les premiers éléments sont plus fréquents, sans écraser les suivants."""
    return list(accumulate(1 / (rang + decalage) for rang in range(n)))


PRENOMS = """Marie Jean Pierre Michel Nathalie Isabelle Philippe Sylvie Catherine Nicolas Christophe Sophie Julien
Stéphane Céline Sébastien Thomas Laurent Valérie Frédéric Sandrine David Camille Julie Alexandre Antoine Aurélie
Émilie Léa Manon Chloé Lucas Hugo Théo Louis Gabriel Arthur Jules Inès Sarah Emma Jade Louise Alice Lina Rose Anna
Maxime Quentin Romain Clément Mathieu Benjamin Vincent Olivier François Guillaume Jérôme Éric Patrick Thierry Pascal
Hélène Françoise Monique Anne Agnès Caroline Claire Delphine Élodie Laure Mélanie Pauline Charlotte Margaux Océane
Mohamed Karim Yasmine Nadia Fatima Samir Mehdi Sofiane Amine Leïla Kevin Dylan Enzo Nathan Noah Adam Raphaël Paul
Zoé Juliette Anaïs Clara Marine Lucie Justine Gaëlle Maëlle Noémie Bastien Florian Damien Jérémy Loïc Yann Gaël""".split()

NOMS_COURANTS = """Martin Bernard Thomas Petit Robert Richard Durand Dubois Moreau Laurent Simon Michel Lefebvre Leroy Roux
David Bertrand Morel Fournier Girard Bonnet Dupont Lambert Fontaine Rousseau Vincent Muller Lefèvre Faure André
Mercier Blanc Guérin Boyer Garnier Chevalier François Legrand Gauthier Garcia Perrin Robin Clément Morin Nicolas
Henry Roussel Mathieu Gautier Masson Marchand Duval Denis Dumont Marie Lemaire Noël Meyer Dufour Meunier Brun Blanchard
Giraud Joly Rivière Lucas Brunet Gaillard Barbier Arnaud Martinez Gérard Roche Renard Schmitt Roy Leroux Colin Vidal
Caron Picard Roger Fabre Aubert Lemoine Renaud Dumas Lacroix Olivier Philippe Bourgeois Pierre Benoît Rey Leclerc
Payet Rolland Leclercq Guillaume Lecomte Lopez Jean Dupuy Guillot Hubert Berger Carpentier Sanchez Dupuis Moulin Louis
Deschamps Huet Vasseur Perez Boucher Fleury Royer Klein Jacquet Adam Paris Poirier Marty Aubry Guyot Carré Charles
Renault Charpentier Ménard Maillard Baron Bertin Bailly Hervé Schneider Fernandez Le Gall Collet Léger Bouvier Julien""".split()
# « Le Gall » a été découpé par split() : on le recolle
NOMS_COURANTS = [n for n in NOMS_COURANTS if n not in ("Le", "Gall")] + ["Le Gall"]

# Noms rares : syllabes combinées (Kerbrat, Lavallette, Montagnac...), quelques milliers de noms différents
DEBUTS = "Ker Lav Mont Ber Cour Vil Bla Gal Fon Ro Che Bou Lem Pel Gir Ver Mar Dur Rich Thi Bar Cast Mal Sau Bel".split()
MILIEUX = ["", "", "", "a", "e", "i", "o", "ou", "an", "er", "al", "in", "el"]
FINS = "ard and ier eau on et ot in oux elle ey ac at ès ourt eux ais ille ens ade ière ange ol as ier".split()

SECTEURS = [("Services numériques", 20), ("Industrie", 12), ("Conseil", 10), ("Banque et assurance", 8),
            ("Commerce et distribution", 8), ("Santé", 6), ("Transports et logistique", 6), ("Énergie", 5),
            ("Bâtiment et travaux publics", 5), ("Télécommunications", 4), ("Agroalimentaire", 4), ("Immobilier", 3),
            ("Médias et communication", 3), ("Secteur public", 3), ("Éducation et formation", 2), ("Tourisme", 1)]
MOTS_SECTEUR = ["Conseil", "Solutions", "Industrie", "Services", "Technologies", "Ingénierie", "Logistique", "Énergie",
                "Bâtiment", "Santé", "Distribution", "Transports", "Assurances", "Finance", "Immobilier", "Systèmes",
                "Digital", "Environnement", "Data", "Informatique"]
MOTS_MARQUE = ["Atlantique", "Alpes", "Provence", "Bretagne", "Normandie", "Rhône", "Loire", "Azur", "Horizon", "Avenir",
               "Vision", "Nova", "Alpha", "Delta", "Oméga", "Lumière", "Étoile", "Méridien", "Cristal", "Phénix"]
FORMES = ["SAS", "SARL", "SA", "& Associés", "& Fils", "Conseil", "Industries", "Services"]
SYLLABES_MARQUE = ["No", "Va", "Tek", "Lu", "Xi", "Zen", "Ar", "Ki", "Sol", "Vi", "Ope", "Ly", "Neo", "Qua", "Ri"]
FINS_MARQUE = ["tek", "is", "ia", "on", "ex", "ys", "ium", "ora", "ix", "ance"]

# (ville, poids économique relatif, code postal ; « 750:20 » = 75001 à 75020, arrondissement tiré au hasard)
VILLES = [("Paris", 300, "750:20"), ("Lyon", 60, "6900:9"), ("Marseille", 45, "130:16"), ("Toulouse", 40, "31000"),
          ("Nantes", 30, "44000"), ("Bordeaux", 30, "33000"), ("Lille", 30, "59000"), ("Nice", 25, "06000"),
          ("Strasbourg", 22, "67000"), ("Montpellier", 22, "34000"), ("Rennes", 20, "35000"), ("Grenoble", 15, "38000"),
          ("Boulogne-Billancourt", 15, "92100"), ("Nanterre", 15, "92000"), ("Courbevoie", 15, "92400"),
          ("Saint-Denis", 10, "93200"), ("Issy-les-Moulineaux", 10, "92130"), ("Levallois-Perret", 10, "92300"),
          ("Reims", 10, "51100"), ("Le Havre", 9, "76600"), ("Saint-Étienne", 9, "42000"), ("Toulon", 9, "83000"),
          ("Dijon", 8, "21000"), ("Angers", 8, "49000"), ("Nîmes", 7, "30000"), ("Clermont-Ferrand", 8, "63000"),
          ("Aix-en-Provence", 8, "13100"), ("Le Mans", 7, "72000"), ("Brest", 7, "29200"), ("Tours", 7, "37000"),
          ("Amiens", 6, "80000"), ("Limoges", 6, "87000"), ("Annecy", 6, "74000"), ("Metz", 6, "57000"),
          ("Besançon", 6, "25000"), ("Orléans", 6, "45000"), ("Rouen", 7, "76000"), ("Mulhouse", 5, "68100"),
          ("Caen", 5, "14000"), ("Nancy", 5, "54000"), ("Perpignan", 5, "66000"), ("Poitiers", 4, "86000"),
          ("Pau", 4, "64000"), ("La Rochelle", 4, "17000"), ("Valence", 3, "26000"), ("Troyes", 3, "10000"),
          ("Chambéry", 3, "73000"), ("Lorient", 2, "56100"), ("Quimper", 2, "29000"), ("Colmar", 2, "68000"),
          ("Épinal", 2, "88000"), ("Bayonne", 2, "64100"), ("Niort", 2, "79000"), ("Vannes", 2, "56000"),
          ("Saint-Malo", 1, "35400"), ("Arras", 1, "62000"), ("Albi", 1, "81000"), ("Gap", 1, "05000")]

ACTIONS = ["Refonte", "Migration", "Audit", "Déploiement", "Développement", "Maintenance", "Intégration",
           "Modernisation", "Mise en place", "Optimisation", "Accompagnement", "Création", "Étude", "Formation",
           "Sécurisation", "Automatisation", "Pilotage", "Support", "Conception", "Paramétrage"]
OBJETS = ["du site web", "ERP", "CRM", "de l'application mobile", "du SI RH", "de la plateforme data", "cloud AWS",
          "cloud Azure", "de l'infrastructure réseau", "du portail client", "de l'API de paiement",
          "de l'entrepôt de données", "de l'outil de reporting", "de l'intranet", "SAP", "Salesforce",
          "Active Directory", "de la chaîne CI/CD", "du site e-commerce", "de la messagerie", "du parc informatique",
          "de la GED", "du data lake", "des tableaux de bord", "de la supervision", "du SIRH", "de la paie",
          "du back-office", "de la facturation", "de la cybersécurité"]
SUFFIXES_PROJET = ["", "", "", " – phase 2", " V2", " 2025", " 2026", " (lot 1)", " (lot 2)"]

TACHES = ["Réunion de lancement", "Rédiger le cahier des charges", "Recueil des besoins", "Ateliers utilisateurs",
          "Maquettes", "Spécifications fonctionnelles", "Spécifications techniques", "Développement du module",
          "Revue de code", "Tests unitaires", "Tests d'intégration", "Recette", "Correction des anomalies",
          "Mise en production", "Documentation", "Formation des utilisateurs", "Comité de pilotage",
          "Point d'avancement", "Migration des données", "Audit de sécurité", "Plan de tests", "Bilan de fin de projet"]
INTERACTIONS = ["Échange téléphonique avec le client.", "Réunion de suivi.", "Envoi de la proposition commerciale.",
                "Relance par e-mail.", "Déjeuner avec le contact principal.", "Présentation de l'équipe projet.",
                "Point sur la facturation.", "Visite sur site."]

COMPETENCES = """Python Java JavaScript TypeScript C# C++ Go Rust PHP Ruby Kotlin Swift SQL PostgreSQL MySQL Oracle MongoDB
Redis Elasticsearch Kafka Spark Hadoop Airflow dbt Snowflake Power-BI Tableau Excel React Angular Vue.js Node.js
Django Flask Spring .NET Symfony Laravel Docker Kubernetes Terraform Ansible Jenkins GitLab-CI AWS Azure GCP Linux
Windows-Server Active-Directory Réseaux Cybersécurité Pentest ITIL Scrum Kanban SAFe Gestion-de-projet
Product-ownership UX-design UI-design Figma Analyse-fonctionnelle Recette Tests-automatisés Selenium Cypress
Machine-learning Deep-learning NLP Data-engineering Data-analyse Statistiques SAP Salesforce ServiceNow
Dynamics-365 Comptabilité Contrôle-de-gestion Achats Supply-chain RH Paie Juridique RGPD Communication
Marketing-digital SEO Rédaction Anglais Allemand Espagnol Formation Management Conduite-du-changement
Architecture-SI Urbanisation Cloud-native Microservices API-REST GraphQL Mobile iOS Android Embarqué IoT""".split()
SPECIALITES = ["", " avancé", " – architecture", " – audit", " – formation", " – certification", " – expertise",
               " – migration", " – sécurité", " – performance", " – support"]
CONTEXTES = ["", " (cloud)", " (industrie)", " (banque)", " (santé)", " (secteur public)", " (retail)"]


class Generateur:
    def __init__(self, graine=0):
        self.r = random.Random(graine)
        self.cumul_prenoms = poids_cumules(len(PRENOMS), 10)
        self.cumul_noms = poids_cumules(len(NOMS_COURANTS), 10)
        self.villes = [v for v, _, _ in VILLES]
        self.cumul_villes = list(accumulate(p for _, p, _ in VILLES))
        self.codes = {v: c for v, _, c in VILLES}
        self.secteurs = [s for s, _ in SECTEURS]
        self.cumul_secteurs = list(accumulate(p for _, p in SECTEURS))

    def prenom(self):
        return self.r.choices(PRENOMS, cum_weights=self.cumul_prenoms)[0]

    def nom(self):
        # 15 % de noms très courants (Martin ~0,5 % des gens, comme en France), le reste en longue traîne
        if self.r.random() < 0.15:
            return self.r.choices(NOMS_COURANTS, cum_weights=self.cumul_noms)[0]
        return self.r.choice(DEBUTS) + self.r.choice(MILIEUX) + self.r.choice(FINS)

    def entreprise(self):
        forme = self.r.random()
        if forme < 0.30:
            return f"{self.nom()} {self.r.choice(FORMES)}"
        if forme < 0.55:
            return f"{self.r.choice(MOTS_MARQUE)} {self.r.choice(MOTS_SECTEUR)}"
        if forme < 0.75:
            sigle = "".join(self.r.choice("ABCDEFGHIJKLMNOPRSTUVX") for _ in range(3))
            return f"{sigle} {self.r.choice(MOTS_SECTEUR)}"
        if forme < 0.90:
            return f"Groupe {self.nom()}"
        return "".join(self.r.choice(SYLLABES_MARQUE) for _ in range(2)).capitalize() + self.r.choice(FINS_MARQUE)

    def ville(self):
        """(ville, code postal)."""
        ville = self.r.choices(self.villes, cum_weights=self.cumul_villes)[0]
        code = self.codes[ville]
        if ":" in code:
            prefixe, dernier = code.split(":")
            code = prefixe + str(self.r.randint(1, int(dernier))).zfill(5 - len(prefixe))
        return ville, code

    def secteur(self):
        return self.r.choices(self.secteurs, cum_weights=self.cumul_secteurs)[0]

    def projet(self, client):
        nom = f"{self.r.choice(ACTIONS)} {self.r.choice(OBJETS)}{self.r.choice(SUFFIXES_PROJET)}"
        # Un projet sur trois porte aussi le nom du client (« Refonte du site web – Moreau SAS »)
        return f"{nom} – {client}" if self.r.random() < 1 / 3 else nom

    def tache(self):
        return self.r.choice(TACHES)

    def interaction(self):
        return self.r.choice(INTERACTIONS)


def noms_de_competences():
    """Noms de compétences uniques, du plus courant au plus spécialisé (autant qu'il en faut)."""
    for contexte in CONTEXTES:
        for specialite in SPECIALITES:
            for base in COMPETENCES:
                yield base.replace("-", " ") + specialite + contexte
    numero = 1
    while True:
        for base in COMPETENCES:
            yield f"{base.replace('-', ' ')} – spécialité {numero}"
        numero += 1
