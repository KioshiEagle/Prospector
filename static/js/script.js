// Champ de recherche avec suggestions, à la place d'un <select> qui listerait toute la table.
// texte : le champ visible, avec data-suggestions="/suggestions/<modele>" ; cache : le champ caché envoyé
// avec le formulaire (l'identifiant choisi). Si le champ visible est « required », il faut choisir une suggestion.
function champSuggestions(texte, cache) {
    const liste = document.createElement('div');
    liste.className = 'list-group position-absolute w-100 shadow-sm';
    liste.style.zIndex = 1060;  // au-dessus des modales Bootstrap
    texte.parentElement.style.position = 'relative';
    texte.after(liste);
    let attente;
    let derniereDemande = 0;

    function verifier() {
        texte.setCustomValidity(texte.required && !cache.value ? 'Choisissez une proposition de la liste' : '');
    }

    function choisir(id, nom) {
        cache.value = id;
        texte.value = nom;
        liste.innerHTML = '';
        verifier();
    }

    texte.addEventListener('input', function() {
        cache.value = '';  // le texte a changé : l'ancien choix ne vaut plus
        verifier();
        clearTimeout(attente);
        const recherche = texte.value.trim();
        if (recherche.length < 2) { liste.innerHTML = ''; return; }
        // On attend que la saisie se calme (pas une requête par touche)
        attente = setTimeout(() => {
            const numero = ++derniereDemande;
            fetch(texte.dataset.suggestions + '?q=' + encodeURIComponent(recherche))
                .then(r => r.json())
                .then(resultats => {
                    if (numero !== derniereDemande) return;  // réponse d'une recherche dépassée
                    liste.innerHTML = '';
                    resultats.forEach(r => {
                        const option = document.createElement('button');
                        option.type = 'button';
                        option.className = 'list-group-item list-group-item-action';
                        option.textContent = r.nom;  // textContent : le nom n'est jamais interprété comme du HTML
                        option.addEventListener('mousedown', e => { e.preventDefault(); choisir(r.id, r.nom); });
                        liste.appendChild(option);
                    });
                    if (!resultats.length) {
                        liste.innerHTML = '<div class="list-group-item text-muted">Aucun résultat</div>';
                    }
                });
        }, 200);
    });
    texte.addEventListener('blur', () => { liste.innerHTML = ''; });
    verifier();
    return { choisir: choisir };
}

// Listes paginées côté serveur (intervenants, projets, clients).
// construireFiltres() renvoie les filtres actifs (URLSearchParams) ; on recharge alors uniquement les lignes
// (#lignes) et la pagination (#pagination). Renvoie la fonction à appeler quand un filtre change.
function listePaginee(construireFiltres) {
    const lignes = document.getElementById('lignes');
    const pagination = document.getElementById('pagination');
    let attente;
    let derniereDemande = 0;

    function charger(page) {
        const params = construireFiltres();
        params.set('page', page);
        params.set('partiel', '1');
        const numero = ++derniereDemande;
        fetch(window.location.pathname + '?' + params)
            .then(r => r.json())
            .then(donnees => {
                // Les réponses peuvent arriver dans le désordre : on ignore celles d'une recherche dépassée
                if (numero !== derniereDemande) return;
                lignes.innerHTML = donnees.lignes;
                pagination.innerHTML = donnees.pagination;
            })
            .catch(err => console.error('Erreur de chargement de la liste', err));
    }

    // Changement de page sans perdre les filtres
    pagination.addEventListener('click', function(e) {
        const lien = e.target.closest('[data-page]');
        if (!lien) return;
        e.preventDefault();
        charger(lien.dataset.page);
    });

    // On attend que la saisie se calme avant d'interroger le serveur (pas une requête par touche)
    return function filtrer() {
        clearTimeout(attente);
        attente = setTimeout(() => charger(1), 300);
    };
}
