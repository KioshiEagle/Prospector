"""Remplir un formulaire HTML comme le ferait un navigateur (jeton CSRF compris)."""
from html.parser import HTMLParser


class _LecteurFormulaires(HTMLParser):
    """Relève les champs de chaque <form> de la page avec leurs valeurs actuelles."""

    def __init__(self):
        super().__init__()
        self.formulaires = []
        self.courant = None
        self.select = None
        self.textarea = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            self.courant = {}
            return
        if self.courant is None:
            return
        nom = a.get("name")
        if tag == "input" and nom and a.get("type", "text") not in ("submit", "button", "file", "reset"):
            if a.get("type") in ("checkbox", "radio") and "checked" not in a:
                return
            self.courant.setdefault(nom, []).append(a.get("value") or "")
        elif tag == "select" and nom:
            self.select = {"nom": nom, "multiple": "multiple" in a, "options": []}
        elif tag == "option" and self.select is not None:
            self.select["options"].append((a.get("value", ""), "selected" in a))
        elif tag == "textarea" and nom:
            self.textarea = nom
            self.courant[nom] = [""]

    def handle_data(self, data):
        if self.textarea:
            self.courant[self.textarea][0] += data

    def handle_endtag(self, tag):
        if tag == "textarea":
            self.textarea = None
        elif tag == "select" and self.select is not None:
            choisis = [v for v, selectionne in self.select["options"] if selectionne]
            # Sans option sélectionnée, un navigateur envoie la première (sauf pour une liste multiple)
            if not choisis and not self.select["multiple"] and self.select["options"]:
                choisis = [self.select["options"][0][0]]
            self.courant[self.select["nom"]] = choisis
            self.select = None
        elif tag == "form" and self.courant is not None:
            self.formulaires.append(self.courant)
            self.courant = None


def champs_formulaire(html, modifications=None):
    """Champs du formulaire WTForms de la page (celui qui porte le jeton CSRF), avec les modifications demandées."""
    lecteur = _LecteurFormulaires()
    lecteur.feed(html)
    formulaire = next((f for f in lecteur.formulaires if "csrf_token" in f), None)
    if formulaire is None:
        return None
    for nom, valeur in (modifications or {}).items():
        formulaire[nom] = [valeur]
    return formulaire
