"""Critères de réussite du test de charge (voir HYPOTHESES.md).

- Interface web : http://localhost:8089/criteres affiche chaque route en vert ou rouge,
  mise à jour toutes les 2 s. Les chiffres portent sur la période depuis le dernier « Reset Stats ».
- Mode --headless : le code de sortie de Locust vaut 1 si un critère n'est pas respecté.
"""
import logging
from locust import events

# Seuils par défaut, appliqués à chaque route et au total
CRITERES = {"p95": 500, "p99": 1000, "erreurs": 0.01}

# Routes dont le coût est attendu plus élevé (on les mesure à part au lieu de les noyer dans le rouge)
EXCEPTIONS = {
    "/matching": {"p95": 3000, "p99": 5000},     # calcul lancé rarement, par quelques responsables
}


def evaluer(stats):
    """Une ligne par route + le total : valeurs mesurées, seuils et respect de chaque critère."""
    lignes = []
    for entree in sorted(stats.entries.values(), key=lambda e: e.name) + [stats.total]:
        if not entree.num_requests:
            continue
        seuils = CRITERES | EXCEPTIONS.get(entree.name, {})
        valeurs = {"p95": entree.get_response_time_percentile(0.95),
                   "p99": entree.get_response_time_percentile(0.99),
                   "erreurs": entree.fail_ratio}
        lignes.append({
            "nom": f"{entree.method or ''} {entree.name}".strip(),
            "requetes": entree.num_requests,
            "valeurs": valeurs,
            "seuils": seuils,
            "ok": {k: valeurs[k] <= seuils[k] for k in CRITERES},
        })
    return lignes


PAGE = """<!doctype html><meta charset="utf-8"><title>Critères</title>
<style>
  body { font-family: system-ui, sans-serif; margin: 24px; background: #111; color: #eee; }
  table { border-collapse: collapse; } td, th { padding: 6px 14px; border-bottom: 1px solid #333; text-align: right; }
  td:first-child, th:first-child { text-align: left; }
  .ok { color: #4ade80; } .ko { color: #f87171; font-weight: bold; } small { color: #888; }
</style>
<h2>Critères <span id="bilan"></span></h2>
<p><small>Depuis le dernier « Reset Stats » · mis à jour toutes les 2 s · seuil entre parenthèses</small></p>
<table><thead><tr><th>Route</th><th>Requêtes</th><th>p95 (ms)</th><th>p99 (ms)</th><th>Erreurs</th></tr></thead>
<tbody id="lignes"></tbody></table>
<script>
const cellule = (l, k, fmt) =>
  `<td class="${l.ok[k] ? "ok" : "ko"}">${fmt(l.valeurs[k])} <small>(${fmt(l.seuils[k])})</small></td>`;
const ms = v => Math.round(v), pct = v => (v * 100).toFixed(2) + " %";
async function maj() {
  const lignes = await (await fetch("criteres/data")).json();
  document.getElementById("lignes").innerHTML = lignes.map(l =>
    `<tr><td>${l.nom}</td><td>${l.requetes}</td>${cellule(l, "p95", ms)}${cellule(l, "p99", ms)}${cellule(l, "erreurs", pct)}</tr>`
  ).join("");
  const echecs = lignes.filter(l => !Object.values(l.ok).every(Boolean)).length;
  document.getElementById("bilan").innerHTML = lignes.length === 0 ? "" :
    echecs ? `<span class="ko">✗ ${echecs} route(s) hors critères</span>` : `<span class="ok">✓ tout est respecté</span>`;
}
maj(); setInterval(maj, 2000);
</script>"""


@events.init.add_listener
def ajouter_page(environment, **kwargs):
    if environment.web_ui:
        app = environment.web_ui.app

        @app.route("/criteres")
        @environment.web_ui.auth_required_if_enabled
        def page_criteres():
            return PAGE

        @app.route("/criteres/data")
        @environment.web_ui.auth_required_if_enabled
        def donnees_criteres():
            return evaluer(environment.stats)


@events.quitting.add_listener
def verifier_criteres(environment, **kwargs):
    echecs = [l for l in evaluer(environment.stats) if not all(l["ok"].values())]
    for l in echecs:
        rates = [k for k, ok in l["ok"].items() if not ok]
        logging.error("Critère non respecté pour %s : %s", l["nom"],
                      ", ".join(f"{k}={l['valeurs'][k]:.3g} (seuil {l['seuils'][k]})" for k in rates))
    if echecs:
        environment.process_exit_code = 1
