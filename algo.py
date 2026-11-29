

def gale_shapley(preferences_intervenant, preferences_projet):
    projets_rangs = {}
    for projet, pref in preferences_projet.items():
        projets_rangs[projet] = {intervenant: rang for rang, intervenant in enumerate(pref)}
    
    intervenants_libres = list(preferences_intervenant.keys())
    projet_intervenant = {}
    prochain_choix_intervenant = {intervenant: 0 for intervenant in intervenants_libres}
    
    while intervenants_libres:
        intervenant = intervenants_libres[0]
        pref = preferences_intervenant[intervenant]
        
        if prochain_choix_intervenant[intervenant] >= len(pref):
             intervenants_libres.pop(0)
             continue
        
        index_choix = prochain_choix_intervenant[intervenant]
        projet_choix = pref[index_choix]
        
        if projet_choix not in projet_intervenant:
            projet_intervenant[projet_choix] = intervenant
            intervenants_libres.pop(0)
        else:
            projet_actuel = projet_intervenant[projet_choix]
            
            rang_nouveau = projets_rangs[projet_choix][intervenant]
            rang_actuel = projets_rangs[projet_choix][projet_actuel]
            if rang_nouveau < rang_actuel:
                projet_intervenant[projet_choix] = intervenant
                intervenants_libres.pop(0)
                intervenants_libres.append(projet_actuel)
            else:
                pass
            
        prochain_choix_intervenant[intervenant] += 1
    return projet_intervenant
        

preferences_intervenant = {
    'idIntervenant1': ['idProjet1', 'idProjet2', 'idProjet3'],
    'idIntervenant2': ['idProjet2', 'idProjet1', 'idProjet3'],
    'idIntervenant3': ['idProjet3', 'idProjet1', 'idProjet2'],
}

preferences_projet = {
    'idProjet1': ['idIntervenant1', 'idIntervenant2', 'idIntervenant3'],
    'idProjet2': ['idIntervenant2', 'idIntervenant1', 'idIntervenant3'],    
    'idProjet3': ['idIntervenant3', 'idIntervenant1', 'idIntervenant2'],

}