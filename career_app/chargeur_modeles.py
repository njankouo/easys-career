"""Chargeur de gabarits rangés en base : « db:cv/<slug> » = code libre d'un modèle de CV.

Un modèle de CV en code libre a ModeleCV.template = "db:cv/<slug>" et son code dans
ModeleCV.options["code"] = {"html": "...", "css": "..."}. Tous les rendus existants
(aperçu, PDF, lien public, vignettes) passent par select_template et le trouvent ici,
sans autre modification. Si le code est vide, Django passe au gabarit suivant (classique).

Réglage (settings.py, TEMPLATES[0]) : voir A_MODIFIER_settings.txt
"""
from django.template import Origin, TemplateDoesNotExist
from django.template.loaders.base import Loader as BaseLoader


def injecter_css(html, css):
    if not css or not css.strip():
        return html
    bloc = f'<style id="style-code-libre">\n{css}\n</style>'
    return html.replace("</head>", bloc + "\n</head>", 1) if "</head>" in html else bloc + html


class Chargeur(BaseLoader):
    def get_template_sources(self, template_name):
        if template_name.startswith("db:"):
            yield Origin(name=template_name, template_name=template_name, loader=self)

    def get_contents(self, origin):
        genre, _, slug = origin.name[3:].partition("/")
        if genre == "cv":
            from .models import ModeleCV
            modele = ModeleCV.objects.filter(slug=slug).only("options").first()
            code = (modele.options or {}).get("code") if modele else None
            if code and (code.get("html") or "").strip():
                return injecter_css(code["html"], code.get("css", ""))
        raise TemplateDoesNotExist(origin)
