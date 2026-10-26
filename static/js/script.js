// Listes paginées côté serveur (intervenants, projets, clients).
// construireFiltres() renvoie les filtres actifs (URLSearchParams) ; on recharge alors uniquement les lignes
// (#lignes) et la pagination (#pagination). Renvoie la fonction à appeler quand un filtre change.
function listePaginee(construireFiltres) {
    const lignes = document.getElementById('lignes');
    const pagination = document.getElementById('pagination');
    let attente;

    function charger(page) {
        const params = construireFiltres();
        params.set('page', page);
        params.set('partiel', '1');
        fetch(window.location.pathname + '?' + params)
            .then(r => r.json())
            .then(donnees => {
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
