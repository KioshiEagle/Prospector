import pytest

from algo import gale_shapley

def est_stable(resultat, prefs_intervenant, prefs_projet):
    for projet_actuel, intervenant in resultat.items():
        pref_liste = prefs_intervenant[intervenant]
        for projet_better in pref_liste:
            if projet_better == projet_actuel:
                break
            if projet_better in resultat:
                occupant_actuel = resultat[projet_better]
                liste_projet = prefs_projet[projet_better]
                try:
                    rang_intervenant = liste_projet.index(intervenant)
                    rang_occupant = liste_projet.index(occupant_actuel)
                    if rang_intervenant < rang_occupant:
                        return False
                except ValueError:
                    continue 
    return True

def test_gale_shalpley_simple():
    prefs_intervenant = {
        'idIntervenant1': ['idProjet1', 'idProjet2', 'idProjet3'],
        'idIntervenant2': ['idProjet2', 'idProjet1', 'idProjet3'],
        'idIntervenant3': ['idProjet3', 'idProjet1', 'idProjet2'],
    }
    prefs_projet = {
        'idProjet1': ['idIntervenant1', 'idIntervenant2', 'idIntervenant3'],
        'idProjet2': ['idIntervenant2', 'idIntervenant1', 'idIntervenant3'],    
        'idProjet3': ['idIntervenant3', 'idIntervenant1', 'idIntervenant2'],
    }
    
    res = gale_shapley(prefs_intervenant, prefs_projet)
    
    res_attendu = {
        'idProjet1': 'idIntervenant1',
        'idProjet2': 'idIntervenant2',
        'idProjet3': 'idIntervenant3'
    }
    
    assert res == res_attendu
    assert est_stable(res, prefs_intervenant, prefs_projet) is True
    
def test_gale_shapley_complexe():
    prefs_intervenant = {
        'I1': ['P1', 'P2'],
        'I2': ['P1', 'P2']
    }
    prefs_projet = {
        'P1': ['I2', 'I1'],
        'P2': ['I1', 'I2']
    }
    res = gale_shapley(prefs_intervenant, prefs_projet)
    
    assert res['P1'] == 'I2'
    assert res['P2'] == 'I1'
    assert est_stable(res, prefs_intervenant, prefs_projet) is True
    
def test_gale_shapley_fini():
    prefs_intervenant = {'I1': ['P1', 'P2'], 'I2': ['P2', 'P1']}
    prefs_projet = {'P1': ['I2', 'I1'], 'P2': ['I1', 'I2']}
    
    res = gale_shapley(prefs_intervenant, prefs_projet)
    
    assert res == {'P1': 'I1', 'P2': 'I2'}
    assert est_stable(res, prefs_intervenant, prefs_projet) is True