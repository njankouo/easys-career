"""Éditeur visuel des mises en page de lettre (sans code), comme le studio des modèles de CV.

Une mise en page « visuelle » garde ses choix dans theme.reglages["visuel"] et son HTML
se réduit à {% include "lettres/moteur.html" %} : publication, versions, contrôle qualité,
vignettes, export et choix par l'utilisateur fonctionnent donc exactement comme pour le code.

    visuel_complet(v)       → réglages validés + classes et variables CSS prêtes pour le moteur
    appliquer(theme, v)     → met la mise en page en mode visuel avec ces réglages (sans enregistrer)
    vers_code(theme)        → remplace l'include par le code du moteur, modifiable sans limite
    GABARITS                → points de départ
"""
import re

from django.template.loader import get_template

HTML_VISUEL = '{% include "lettres/moteur.html" %}'

CHOIX = {
    "entete": [("lisere", "Liseré"), ("bandeau", "Bandeau"), ("colonne", "Colonne"), ("centre", "Centré"),
               ("carte", "Carte"), ("minimal", "Minimal")],
    "photo": [("aucune", "Sans"), ("ronde", "Ronde"), ("arrondie", "Arrondie"), ("carree", "Carrée")],
    "coord_pos": [("droite", "À droite du nom"), ("dessous", "Sous le nom")],
    "dest_pos": [("droite", "À droite"), ("gauche", "À gauche")],
    "date_pos": [("haut", "En haut"), ("sous_dest", "Sous le destinataire"), ("avant_objet", "Avant l'objet")],
    "objet_style": [("gras", "Gras"), ("majuscules", "Majuscules"), ("souligne", "Souligné"),
                    ("encadre", "Encadré"), ("pastille", "Pastille")],
    "signature_pos": [("droite", "À droite"), ("gauche", "À gauche")],
    "pied": [("aucun", "Aucun"), ("filet", "Filet et coordonnées"), ("bande", "Bande de couleur")],
    "decor": [("aucun", "Aucun"), ("coin", "Coin"), ("cercle", "Cercle"), ("vague", "Vague")],
}

BORNES = {   # clé : (min, max, pas, défaut, unité)
    "taille": (9, 12.5, .5, 10.5, "pt"),
    "interligne": (1.3, 1.9, .05, 1.55, ""),
    "espace_para": (1, 7, .5, 3.5, "mm"),
    "nom_taille": (14, 32, 1, 20, "pt"),
    "marge_haut": (8, 30, 1, 18, "mm"),
    "marge_cote": (12, 30, 1, 20, "mm"),
    "marge_bas": (8, 30, 1, 16, "mm"),
    "colonne": (50, 82, 1, 62, "mm"),
    "photo_taille": (16, 36, 1, 24, "mm"),
}

BOOLEENS = {"initiales": True, "coord_icones": True, "objet_prefixe": True, "justifier": True, "alinea": False,
            "lettrine": False, "filet_signature": False, "suivre_cv": True}

COULEURS = {"couleur": "#123F47", "couleur2": "#C08A3E", "texte_couleur": "#1E2A2D"}

DEFAUTS = {
    "entete": "lisere", "photo": "aucune", "coord_pos": "droite", "dest_pos": "droite", "date_pos": "avant_objet",
    "objet_style": "gras", "signature_pos": "droite", "pied": "aucun", "decor": "aucun",
    "titres": "Fraunces", "texte": "Inter",
    **{k: b[3] for k, b in BORNES.items()}, **BOOLEENS, **COULEURS,
}


def _couleur(x, defaut):
    return x if re.fullmatch(r"#[0-9A-Fa-f]{6}", str(x or "")) else defaut


def visuel_complet(v):
    from .lettres_themes import POLICES_LETTRE
    v = dict(v or {})
    r = {}
    for k, options in CHOIX.items():
        valeurs = [o[0] for o in options]
        r[k] = v.get(k) if v.get(k) in valeurs else DEFAUTS[k]
    for k, (mn, mx, _pas, defaut, _u) in BORNES.items():
        try:
            r[k] = min(mx, max(mn, float(v.get(k, defaut))))
        except (TypeError, ValueError):
            r[k] = defaut
    for k, defaut in BOOLEENS.items():
        r[k] = bool(v.get(k, defaut))
    for k, defaut in COULEURS.items():
        r[k] = _couleur(v.get(k), defaut)
    r["titres"] = v.get("titres") if v.get("titres") in POLICES_LETTRE else DEFAUTS["titres"]
    r["texte"] = v.get("texte") if v.get("texte") in POLICES_LETTRE else DEFAUTS["texte"]
    # Prêt à l'emploi dans le moteur
    classes = [f"e-{r['entete']}", f"ph-{r['photo']}", f"c-{r['coord_pos']}", f"d-{r['dest_pos']}",
               f"o-{r['objet_style']}", f"s-{r['signature_pos']}", f"pied-{r['pied']}", f"decor-{r['decor']}"]
    classes += [nom for nom, actif in (("just", r["justifier"]), ("alinea", r["alinea"]), ("lettrine", r["lettrine"]),
                                       ("filet-sign", r["filet_signature"]), ("icones", r["coord_icones"])) if actif]
    r["classes"] = " ".join(classes)
    r["style"] = (f"--mh:{r['marge_haut']:g}mm;--mc:{r['marge_cote']:g}mm;--mb:{r['marge_bas']:g}mm;"
                  f"--col:{r['colonne']:g}mm;--nom:{r['nom_taille']:g}pt;--ep:{r['espace_para']:g}mm;"
                  f"--il:{r['interligne']:g};--tx:{r['texte_couleur']};--ph:{r['photo_taille']:g}mm")
    return r


def reglages_depuis(v, anciens=None):
    """Réglages complets d'une mise en page visuelle (lus aussi par lettres_themes.reglages_complets)."""
    r = visuel_complet(v)
    brut = {k: r[k] for k in DEFAUTS}
    return {**(anciens or {}), "mode": "visuel", "visuel": brut, "suivre_cv": r["suivre_cv"], "couleur": r["couleur"],
            "couleur2": r["couleur2"], "titres": r["titres"], "texte": r["texte"], "taille": r["taille"]}


def est_visuel(theme):
    return (theme.reglages or {}).get("mode") == "visuel"


def appliquer(theme, v):
    theme.reglages = reglages_depuis(v, theme.reglages)
    theme.html, theme.css = HTML_VISUEL, ""
    return theme


def vers_code(theme):
    """Le code du moteur devient le HTML de la mise en page : on continue sans aucune limite."""
    source = get_template("lettres/moteur.html").template.source
    source = re.sub(r"\{% comment %\}.*?\{% endcomment %\}\s*", "", source, count=1, flags=re.S)
    theme.html, theme.css = source, theme.css or ""
    theme.reglages = {**(theme.reglages or {}), "mode": "code"}
    return theme


def teinte(hexa, force=.9):
    """Couleur très claire (fond d'encadré, cercle décoratif) calculée sans color-mix (compatible WeasyPrint)."""
    hexa = _couleur(hexa, "#123F47")
    r, g, b = (int(hexa[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02X%02X%02X" % tuple(round(c + (255 - c) * force) for c in (r, g, b))


GABARITS = [
    {"cle": "lisere", "nom": "Liseré", "pour": "Toutes les candidatures", "v": {}},
    {"cle": "bandeau", "nom": "Bandeau", "pour": "Entreprises, banques, cabinets",
     "v": {"entete": "bandeau", "photo": "ronde", "objet_style": "majuscules", "date_pos": "sous_dest"}},
    {"cle": "colonne", "nom": "Colonne", "pour": "Profils créatifs et communication",
     "v": {"entete": "colonne", "photo": "arrondie", "objet_style": "souligne", "signature_pos": "gauche",
           "date_pos": "haut", "titres": "Manrope", "texte": "DM Sans"}},
    {"cle": "classique", "nom": "Classique centré", "pour": "Administration, juridique, enseignement",
     "v": {"entete": "centre", "objet_style": "gras", "date_pos": "haut", "pied": "filet", "alinea": True,
           "titres": "Cormorant Garamond", "texte": "Source Serif 4", "nom_taille": 24, "taille": 11}},
    {"cle": "minimal", "nom": "Minimal", "pour": "Tech, startups, conseil",
     "v": {"entete": "minimal", "objet_style": "pastille", "dest_pos": "gauche", "date_pos": "haut",
           "signature_pos": "gauche", "justifier": False, "titres": "Plus Jakarta Sans", "texte": "Inter"}},
    {"cle": "carte", "nom": "Carte", "pour": "ONG, santé, éducation",
     "v": {"entete": "carte", "photo": "ronde", "objet_style": "encadre", "pied": "bande", "titres": "Lora",
           "texte": "Figtree"}},
    {"cle": "prestige", "nom": "Prestige", "pour": "Direction, postes de cadre",
     "v": {"entete": "centre", "lettrine": True, "decor": "coin", "pied": "filet", "objet_style": "majuscules",
           "titres": "Playfair Display", "texte": "Lato", "couleur": "#1B2A4A", "couleur2": "#B08D57", "suivre_cv": False}},
    {"cle": "creatif", "nom": "Créatif", "pour": "Design, marketing, événementiel",
     "v": {"entete": "bandeau", "photo": "ronde", "decor": "vague", "objet_style": "pastille", "justifier": False,
           "titres": "Montserrat", "texte": "Work Sans", "couleur": "#5B3FA8", "couleur2": "#F2A541", "suivre_cv": False}},
    {"cle": "ats", "nom": "Sobre concours", "pour": "Concours, fonction publique, envois en ligne",
     "v": {"entete": "minimal", "coord_icones": False, "coord_pos": "dessous", "objet_style": "gras",
           "dest_pos": "droite", "titres": "Lato", "texte": "Lato", "couleur": "#222222", "couleur2": "#555555",
           "suivre_cv": False}},
]


def gabarit(cle):
    return next((g for g in GABARITS if g["cle"] == cle), GABARITS[0])
