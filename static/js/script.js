// Menu déroulant filtrable dans le navigateur (Tom Select), pour les listes de référence de taille moyenne
// (ex. ~200 compétences) : toutes les options restent dans la page, on tape pour filtrer, sans requête au serveur.
// Ne jamais l'appliquer à un élément qui sera ensuite cloné : on clone le modèle intact, puis on l'active.
function menuFiltrable(select) {
    if (!select || select.tomselect || typeof TomSelect === 'undefined') return;
    new TomSelect(select, { maxOptions: null, placeholder: 'Tapez pour filtrer…' });
}

// Remplit un <select> avec la liste [[id, nom], ...] envoyée UNE fois dans la page (balise JSON), au lieu que le
// serveur répète toutes les options dans chaque menu. Les options sans valeur (« Choisir... ») et le choix courant restent.
function remplirOptions(select, liste) {
    const choisie = select.value;
    select.querySelectorAll('option:not([value=""])').forEach(o => o.remove());
    const options = document.createDocumentFragment();
    for (const [id, nom] of liste) options.appendChild(new Option(nom, id));
    select.appendChild(options);
    if (choisie) select.value = choisie;
}

// Liste lue dans une balise <script type="application/json" id="...">
function listeDeLaPage(id) {
    return JSON.parse(document.getElementById(id).textContent);
}

// À appeler après avoir activé / désactivé des <option> du <select> d'origine : Tom Select ne relit pas
// les options qu'il connaît déjà (même avec sync()), il faut les mettre à jour une par une.
function synchroniserOptions(select) {
    const ts = select.tomselect;
    if (!ts) return;
    select.querySelectorAll('option').forEach(o => {
        if (o.value) ts.updateOption(o.value, { value: o.value, text: o.textContent, disabled: o.disabled });
    });
    ts.refreshOptions(false);
}

// Champ de recherche avec suggestions, à la place d'un <select> qui listerait toute la table.
// texte : le champ visible, avec data-suggestions="/suggestions/<modele>" ; cache : le champ caché envoyé
// avec le formulaire (l'identifiant choisi). Si le champ visible est « required », il faut choisir une suggestion.
// quandChoisi (facultatif) : appelée après le choix d'une suggestion (ex. relancer un filtre).
function champSuggestions(texte, cache, quandChoisi) {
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
        if (quandChoisi) quandChoisi();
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

// Choix multiple par recherche : chaque suggestion choisie devient un badge contenant un champ caché
// <input name="nomChamp" value="id">, comme les options cochées d'un <select multiple>.
function champSuggestionsMultiple(texte, temporaire, conteneur, nomChamp) {
    champSuggestions(texte, temporaire, function() {
        const id = temporaire.value;
        if (!conteneur.querySelector(`input[name="${nomChamp}"][value="${id}"]`)) {  // pas de doublon
            const badge = document.createElement('span');
            badge.className = 'badge bg-secondary d-inline-flex align-items-center gap-1';
            badge.append(texte.value);  // texte, jamais interprété comme du HTML
            const cache = document.createElement('input');
            cache.type = 'hidden';
            cache.name = nomChamp;
            cache.value = id;
            const retirer = document.createElement('button');
            retirer.type = 'button';
            retirer.className = 'btn-close btn-close-white js-retirer';
            retirer.setAttribute('aria-label', 'Retirer');
            badge.append(cache, retirer);
            conteneur.appendChild(badge);
        }
        texte.value = '';
        temporaire.value = '';
    });
    conteneur.addEventListener('click', function(e) {
        if (e.target.classList.contains('js-retirer')) e.target.closest('.badge').remove();
    });
}

// Listes paginées côté serveur (intervenants, projets, clients).
// construireFiltres() renvoie les filtres actifs (URLSearchParams) ; on recharge alors uniquement les lignes
// (#lignes) et la pagination (#pagination). Renvoie la fonction à appeler quand un filtre change.
// options (pour plusieurs listes sur une même page, ex. la fiche client) : identifiants des blocs « lignes » et
// « pagination », nom du paramètre de numéro de page, et valeur de « partiel » qui désigne la liste au serveur.
function listePaginee(construireFiltres, options) {
    const o = Object.assign({ lignes: 'lignes', pagination: 'pagination', page: 'page', partiel: '1' }, options);
    const lignes = document.getElementById(o.lignes);
    const pagination = document.getElementById(o.pagination);
    let attente;
    let derniereDemande = 0;

    function charger(page) {
        const params = construireFiltres();
        params.set(o.page, page);
        params.set('partiel', o.partiel);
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
