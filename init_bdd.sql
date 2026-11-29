BEGIN TRANSACTION;

-- RÔLES
INSERT INTO role (id, name, slug) VALUES (1, 'Administrateur', 'admin');
INSERT INTO role (id, name, slug) VALUES (2, 'Membre', 'member');

-- COMPÉTENCES
INSERT INTO competence (id, name, description) VALUES (1, 'Java', 'Développement backend et applications d''entreprise');
INSERT INTO competence (id, name, description) VALUES (2, 'Python', 'Data Science, IA et scripting');
INSERT INTO competence (id, name, description) VALUES (3, 'JavaScript', 'Développement web front-end');
INSERT INTO competence (id, name, description) VALUES (4, 'React', 'Librairie UI par Facebook');
INSERT INTO competence (id, name, description) VALUES (5, 'Angular', 'Framework complet par Google');
INSERT INTO competence (id, name, description) VALUES (6, 'SQL', 'Gestion et interrogation de bases de données');
INSERT INTO competence (id, name, description) VALUES (7, 'Docker', 'Conteneurisation et déploiement');
INSERT INTO competence (id, name, description) VALUES (8, 'Gestion de projet', 'Méthodes Agiles, Scrum, Kanban');
INSERT INTO competence (id, name, description) VALUES (9, 'UX/UI Design', 'Conception d''interfaces et expérience utilisateur');
INSERT INTO competence (id, name, description) VALUES (10, 'Cybersécurité', 'Sécurité des réseaux et des applications');

-- PORTFOLIO
INSERT INTO portfolio (id, name) VALUES (1, 'Github');
INSERT INTO portfolio (id, name) VALUES (2, 'LinkedIn');
INSERT INTO portfolio (id, name) VALUES (3, 'Site Perso');

-- DOCUMENTS
INSERT INTO document (id, name) VALUES (1, 'CV');
INSERT INTO document (id, name) VALUES (2, 'Carte d''identité');
INSERT INTO document (id, name) VALUES (3, 'Diplôme');


-- INTERVENANTS
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (1, 'Martin', 'Lucas', '0612345678', 'lucas.martin@email.com', 'FISE', '2A', 'Informatique', 5);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (2, 'Bernard', 'Léa', '0623456789', 'lea.bernard@email.com', 'FISEA', '3A', 'Design Numérique', 8);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (3, 'Thomas', 'Gabriel', '0634567890', 'gabriel.thomas@email.com', 'FISE', '3A', 'Réseaux et Télécoms', 4);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (4, 'Petit', 'Chloé', '0645678901', 'chloe.petit@email.com', 'FISA', '2A', 'Data Science', 6);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (5, 'Robert', 'Léo', '0656789012', 'leo.robert@email.com', 'FISE', '1A', 'Cybersécurité', 5);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (6, 'Richard', 'Manon', '0667890123', 'manon.richard@email.com', 'FISE', '2A', 'Marketing Digital', 10);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (7, 'Durand', 'Louis', '0678901234', 'louis.durand@email.com', 'FISE', '2A', 'Informatique', 3);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (8, 'Dubois', 'Camille', '0689012345', 'camille.dubois@email.com', 'FISEA', '2A', 'Développement Web', 7);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (9, 'Moreau', 'Hugo', '0690123456', 'hugo.moreau@email.com', 'FISA', '3A', 'Systèmes Embarqués', 5);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (10, 'Laurent', 'Emma', '0601234567', 'emma.laurent@email.com', 'FISE', '2A', 'IA et Big Data', 4);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (11, 'Simon', 'Arthur', '0611223344', 'arthur.simon@email.com', 'FISE', '1A', 'Informatique', 5);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (12, 'Michel', 'Jade', '0622334455', 'jade.michel@email.com', 'FISEA', '2A', 'UX Design', 6);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (13, 'Lefebvre', 'Jules', '0633445566', 'jules.lefebvre@email.com', 'FISA', '2A', 'Réseaux', 5);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (14, 'Leroy', 'Louise', '0644556677', 'louise.leroy@email.com', 'FISE', '3A', 'Communication', 4);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (15, 'Roux', 'Maël', '0655667788', 'mael.roux@email.com', 'FISE', '1A', 'Gestion de Projet', 8);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (16, 'David', 'Alice', '0666778899', 'alice.david@email.com', 'FISE', '2A', 'Informatique', 5);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (17, 'Bertrand', 'Paul', '0677889900', 'paul.bertrand@email.com', 'FISEA', '2A', 'Développement Mobile', 7);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (18, 'Morel', 'Lina', '0688990011', 'lina.morel@email.com', 'FISA', '2A', 'Business Intelligence', 5);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (19, 'Fournier', 'Nathan', '0699001122', 'nathan.fournier@email.com', 'FISE', '1A', 'Cybersécurité', 4);
INSERT INTO intervenants (id, nom, prenom, phone, email, statut, school_year, major, disponibilite) VALUES (20, 'Girard', 'Zoé', '0600112233', 'zoe.girard@email.com', 'FISE', '2A', 'Design Numérique', 5);

-- UTILISATEURS 
INSERT INTO user (id, username, name, email, password, role_id) VALUES (1, 'lmartin', 'Lucas Martin', 'lucas.martin@email.com', 'scrypt:32768:8:1$tpa4unV9aown43N5$8574b5f8bacc9e00438c720d6c1423cdd4972d76ca5c9922a9757f5c1d9bf5c8b4d0bf695b519ab6b345a2337302676cbbbad4465469b839562cd82f56a77f6e', 2);
INSERT INTO user (id, username, name, email, password, role_id) VALUES (2, 'lbernard', 'Léa Bernard', 'lea.bernard@email.com', 'scrypt:32768:8:1$tpa4unV9aown43N5$8574b5f8bacc9e00438c720d6c1423cdd4972d76ca5c9922a9757f5c1d9bf5c8b4d0bf695b519ab6b345a2337302676cbbbad4465469b839562cd82f56a77f6e', 2);
INSERT INTO user (id, username, name, email, password, role_id) VALUES (3, 'gthomas', 'Gabriel Thomas', 'gabriel.thomas@email.com', 'scrypt:32768:8:1$tpa4unV9aown43N5$8574b5f8bacc9e00438c720d6c1423cdd4972d76ca5c9922a9757f5c1d9bf5c8b4d0bf695b519ab6b345a2337302676cbbbad4465469b839562cd82f56a77f6e', 2);
INSERT INTO user (id, username, name, email, password, role_id) VALUES (4, 'cpetit', 'Chloé Petit', 'chloe.petit@email.com', 'scrypt:32768:8:1$tpa4unV9aown43N5$8574b5f8bacc9e00438c720d6c1423cdd4972d76ca5c9922a9757f5c1d9bf5c8b4d0bf695b519ab6b345a2337302676cbbbad4465469b839562cd82f56a77f6e', 2);
INSERT INTO user (id, username, name, email, password, role_id) VALUES (100, 'admin', 'Administrateur', 'admin@ecole.com', 'scrypt:32768:8:1$tpa4unV9aown43N5$8574b5f8bacc9e00438c720d6c1423cdd4972d76ca5c9922a9757f5c1d9bf5c8b4d0bf695b519ab6b345a2337302676cbbbad4465469b839562cd82f56a77f6e', 1);

-- INTERVENANTS - COMPÉTENCES 
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (1, 1, 4);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (1, 6, 3);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (1, 7, 3);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (2, 9, 5);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (2, 8, 4);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (2, 4, 3);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (3, 7, 5);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (3, 2, 3);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (3, 10, 2);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (4, 2, 5);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (4, 6, 4);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (4, 1, 2);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (5, 10, 4);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (5, 2, 3);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (5, 7, 4);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (6, 8, 5);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (6, 9, 3);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (7, 1, 3);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (7, 3, 4);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (7, 5, 3);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (8, 4, 5);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (8, 5, 4);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (8, 3, 5);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (8, 9, 4);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (9, 1, 4);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (9, 2, 4);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (9, 7, 3);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (10, 2, 5);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (10, 6, 4);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (10, 7, 2);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (11, 1, 3);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (11, 6, 3);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (12, 9, 5);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (12, 8, 3);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (13, 10, 3);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (13, 7, 4);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (13, 2, 2);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (14, 8, 4);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (14, 9, 2);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (15, 8, 5);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (15, 6, 3);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (16, 4, 4);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (16, 3, 4);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (16, 1, 3);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (17, 1, 4);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (17, 4, 3);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (17, 3, 4);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (18, 6, 5);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (18, 2, 3);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (18, 8, 3);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (19, 10, 5);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (19, 2, 4);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (19, 7, 4);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (19, 6, 3);

INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (20, 9, 5);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (20, 3, 3);
INSERT INTO intervenant_competence (intervenant_id, competence_id, niveau_competence) VALUES (20, 4, 2);


--  CLIENTS 
INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (1, 'TechWave Solutions', 'Jean Dupont', '12 Avenue des Champs-Élysées', 'Paris', '75008', '0145678910', 'contact@techwave.fr', 'https://techwave.fr', 'Informatique');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (2, 'GreenLeaf Energy', 'Sophie Martin', '45 Rue de la République', 'Lyon', '69002', '0478901234', 'info@greenleaf.com', 'https://greenleaf.com', 'Énergie');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (3, 'Azur Consulting', 'Pierre Durand', '8 Quai du Port', 'Marseille', '13002', '0491234567', 'contact@azurconsulting.fr', 'https://azurconsulting.fr', 'Conseil');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (4, 'Vin & Terroir', 'Claire Lefebvre', '20 Cours de l''Intendance', 'Bordeaux', '33000', '0556789012', 'claire@vin-terroir.fr', 'https://vin-terroir.fr', 'Agroalimentaire');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (5, 'Nordic Logistics', 'Marc Leroy', '15 Place du Général de Gaulle', 'Lille', '59000', '0320123456', 'logistics@nordic.com', 'https://nordic-logistics.com', 'Transport');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (6, 'AeroSpace Lab', 'Julie Moreau', '10 Rue de l''Industrie', 'Toulouse', '31000', '0561234567', 'contact@aerospace.lab', 'https://aerospace-lab.com', 'Aéronautique');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (7, 'West Coast Digital', 'Antoine Petit', '5 Rue Crébillon', 'Nantes', '44000', '0240123456', 'antoine@westcoast.fr', 'https://westcoast-digital.fr', 'Numérique');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (8, 'Alsace Banques', 'Émilie Roux', '3 Place Kléber', 'Strasbourg', '67000', '0388123456', 'contact@alsace-banques.fr', 'https://alsace-banques.fr', 'Banque');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (9, 'Sunny Side Agency', 'Théo Bernard', '8 Place de la Comédie', 'Montpellier', '34000', '0467123456', 'hello@sunnyside.com', 'https://sunnyside.com', 'Marketing');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (10, 'Bretagne Immo', 'Sarah Dubois', '12 Rue Le Bastard', 'Rennes', '35000', '0299123456', 'contact@bretagne-immo.fr', 'https://bretagne-immo.fr', 'Immobilier');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (11, 'Nice Pharma', 'David Laurent', '25 Promenade des Anglais', 'Nice', '06000', '0493123456', 'd.laurent@nicepharma.com', 'https://nicepharma.com', 'Santé');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (12, 'Alpes Sports', 'Laura Michel', '5 Rue de la Poste', 'Grenoble', '38000', '0476123456', 'contact@alpes-sports.fr', 'https://alpes-sports.fr', 'Commerce');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (13, 'Bourgogne Vins', 'Kevin Simon', '10 Rue de la Liberté', 'Dijon', '21000', '0380123456', 'kevin@bourgogne-vins.com', 'https://bourgogne-vins.com', 'Vins et Spiritueux');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (14, 'Normandie Assur', 'Céline Robert', '8 Rue Saint-Lô', 'Rouen', '76000', '0235123456', 'contact@normandie-assur.fr', 'https://normandie-assur.fr', 'Assurance');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (15, 'Toulon Naval', 'Alexandre Richard', '2 Avenue de la République', 'Toulon', '83000', '0494123456', 'alex@toulon-naval.fr', 'https://toulon-naval.fr', 'Défense');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (16, 'Loire Valley Tech', 'Marie Thomas', '14 Rue Nationale', 'Tours', '37000', '0247123456', 'marie@loiretech.com', 'https://loiretech.com', 'Informatique');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (17, 'Auvergne Bio', 'Florian Girard', '6 Place de Jaude', 'Clermont-Ferrand', '63000', '0473123456', 'florian@auvergne-bio.fr', 'https://auvergne-bio.fr', 'Agriculture');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (18, 'Lorraine Industries', 'Camille Bertrand', '9 Rue des Clercs', 'Metz', '57000', '0387123456', 'contact@lorraine-ind.com', 'https://lorraine-ind.com', 'Industrie');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (19, 'Picardie Services', 'Guillaume David', '11 Rue des Trois Cailloux', 'Amiens', '80000', '0322123456', 'guillaume@picardie-services.fr', 'https://picardie-services.fr', 'Services');

INSERT INTO clients (id, company_name, contact_name, address, city, zip_code, phone, email, website, activity_sector) 
VALUES (20, 'Limousin Arts', 'Manon Fournier', '4 Rue du Clocher', 'Limoges', '87000', '0555123456', 'manon@limousin-arts.com', 'https://limousin-arts.com', 'Art et Culture');

INSERT INTO projets (id, name, description, start_date, end_date, status, client_id) VALUES (1, 'Refonte Site E-commerce', 'Migration vers une nouvelle stack React/Python', '2025-01-10', '2025-06-30', 'En cours', 16);
INSERT INTO projets (id, name, description, start_date, end_date, status, client_id) VALUES (2, 'Application Mobile Traçabilité', 'Appli pour scanner les produits bio', '2025-02-01', '2025-05-15', 'Nouveau', 17);
INSERT INTO projets (id, name, description, start_date, end_date, status, client_id) VALUES (3, 'Audit Sécurité Interne', 'Pentest et audit des serveurs de l usine', '2024-12-01', '2025-01-20', 'Terminé', 18);

INSERT INTO projet_competence (projet_id, competence_id, niveau_requis) VALUES (1, 4, 4);
INSERT INTO projet_competence (projet_id, competence_id, niveau_requis) VALUES (1, 2, 3);
INSERT INTO projet_competence (projet_id, competence_id, niveau_requis) VALUES (3, 10, 5);

INSERT INTO projet_intervenant (projet_id, intervenant_id) VALUES (1, 1);
INSERT INTO projet_intervenant (projet_id, intervenant_id) VALUES (1, 2);
INSERT INTO projet_intervenant (projet_id, intervenant_id) VALUES (2, 2);
INSERT INTO projet_intervenant (projet_id, intervenant_id) VALUES (3, 3);

INSERT INTO taches (name, description, start_date, end_date, status, projet_id, intervenant_id) VALUES ('Maquettes UX/UI', 'Valider les maquettes figma avec le client', '2025-01-10', '2025-01-15', 'done', 1, 1);
INSERT INTO taches (name, description, start_date, end_date, status, projet_id, intervenant_id) VALUES ('Configuration Serveur', 'Mise en place Docker et CI/CD', '2025-01-16', '2025-01-20', 'done', 1, 2);
INSERT INTO taches (name, description, start_date, end_date, status, projet_id, intervenant_id) VALUES ('Développement API User', 'Routes login/register et JWT', '2025-01-21', '2025-01-30', 'doing', 1, 2);
INSERT INTO taches (name, description, start_date, end_date, status, projet_id, intervenant_id) VALUES ('Intégration Page Accueil', 'HTML/CSS responsive', '2025-01-25', '2025-02-05', 'todo', 1, 1);
INSERT INTO taches (name, description, start_date, end_date, status, projet_id, intervenant_id) VALUES ('Choix Techno Mobile', 'Flutter vs React Native ?', '2025-02-01', '2025-02-03', 'todo', 2, 2);
INSERT INTO taches (name, description, start_date, end_date, status, projet_id, intervenant_id) VALUES ('Base de données Produits', 'Modélisation SQL', '2025-02-05', '2025-02-10', 'todo', 2, NULL);
INSERT INTO taches (name, description, start_date, end_date, status, projet_id, intervenant_id) VALUES ('Scan Vulnérabilité', 'Utilisation de Nessus sur le réseau', '2024-12-05', '2024-12-10', 'done', 3, 3);
INSERT INTO taches (name, description, start_date, end_date, status, projet_id, intervenant_id) VALUES ('Rapport Final', 'Rédaction et présentation au Comex', '2025-01-15', '2025-01-20', 'doing', 3, 3);

INSERT INTO interactions (content, date, client_id) VALUES ('Premier contact téléphonique : Intéressé par une refonte web.', '2024-11-10 10:00:00', 1);
INSERT INTO interactions (content, date, client_id) VALUES ('Email reçu : Demande de devis pour audit énergétique.', '2024-11-12 14:30:00', 2);
INSERT INTO interactions (content, date, client_id) VALUES ('Déjeuner d''affaires : Discussion sur la stratégie digitale 2025.', '2024-11-15 12:15:00', 3);
INSERT INTO interactions (content, date, client_id) VALUES ('Appel sortant : Relance concernant la proposition commerciale.', '2024-11-18 09:45:00', 4);
INSERT INTO interactions (content, date, client_id) VALUES ('Réunion : Présentation des solutions logistiques.', '2024-11-20 16:00:00', 5);
INSERT INTO interactions (content, date, client_id) VALUES ('Email envoyé : Envoi de la plaquette commerciale.', '2024-11-22 11:20:00', 6);
INSERT INTO interactions (content, date, client_id) VALUES ('Rencontre salon : Échange de cartes de visite au salon Tech.', '2024-11-25 15:00:00', 7);
INSERT INTO interactions (content, date, client_id) VALUES ('Appel entrant : Question sur la sécurité des transactions.', '2024-11-28 10:10:00', 8);
INSERT INTO interactions (content, date, client_id) VALUES ('Atelier : Workshop sur l''image de marque.', '2024-12-01 14:00:00', 9);
INSERT INTO interactions (content, date, client_id) VALUES ('Visite terrain : Prise de photos pour le site immo.', '2024-12-03 09:30:00', 10);
INSERT INTO interactions (content, date, client_id) VALUES ('Conférence call : Validation du cahier des charges.', '2024-12-05 11:00:00', 11);
INSERT INTO interactions (content, date, client_id) VALUES ('Email reçu : Confirmation de commande pour la saison hiver.', '2024-12-08 17:45:00', 12);
INSERT INTO interactions (content, date, client_id) VALUES ('Dégustation : Présentation de la nouvelle gamme.', '2024-12-10 18:30:00', 13);
INSERT INTO interactions (content, date, client_id) VALUES ('Rendez-vous annuel : Renégociation du contrat.', '2024-12-12 10:30:00', 14);
INSERT INTO interactions (content, date, client_id) VALUES ('Appel urgent : Problème technique sur le serveur.', '2024-12-15 08:15:00', 15);

INSERT INTO interactions (content, date, client_id) VALUES ('Réunion de lancement PROJET E-COMMERCE : Validation de la stack React/Python.', '2025-01-05 09:30:00', 16);
INSERT INTO interactions (content, date, client_id) VALUES ('Email : Validation des maquettes UX/UI.', '2025-01-12 11:00:00', 16);

INSERT INTO interactions (content, date, client_id) VALUES ('Déjeuner client : Lancement du PROJET APP MOBILE.', '2025-01-20 12:30:00', 17);
INSERT INTO interactions (content, date, client_id) VALUES ('Compte-rendu : Focus sur la fonctionnalité scan QR code.', '2025-01-25 16:00:00', 17);

INSERT INTO interactions (content, date, client_id) VALUES ('Alerte : Faille critique détectée lors de l''AUDIT SÉCURITÉ.', '2024-12-05 10:45:00', 18);
INSERT INTO interactions (content, date, client_id) VALUES ('Présentation finale : Remise du rapport d''audit.', '2025-01-15 15:30:00', 18);

INSERT INTO interactions (content, date, client_id) VALUES ('Prospection : Premier contact via LinkedIn.', '2025-01-02 14:20:00', 19);
INSERT INTO interactions (content, date, client_id) VALUES ('Vernissage : Rencontre informelle avec la directrice.', '2025-01-10 19:00:00', 20);





COMMIT;