"""Structure libre des modèles de CV.

Un modèle est décrit par une « structure » (dictionnaire JSON rangé dans ModeleCV.options["structure"]) :

    page       marges, taille du texte, interligne, espacements, arrondis, traits, dates, puces
    couleurs   principale, accent, texte, doux, pale, filet, fond de page, teinte
    polices    titres, texte
    echelle    tailles du nom, du titre professionnel, des titres de section (h2) et d'élément (h3)
    identite   alignement, photo (position, forme, taille), coordonnées, icônes, casse du nom
    lignes     liste de lignes ; chaque ligne a 1 à 3 colonnes ; chaque colonne a une liste de blocs
               (« identite » ou un type de section)
    defaut_section   style appliqué à toutes les sections
    sections   styles propres à certaines sections (remplacent ceux de defaut_section)
    css        CSS libre, ajouté à la fin (équipe seulement)

Plan :
    1. Choix et bornes
    2. Structure par défaut et normalisation
    3. Conversion des anciens modèles (options) vers une structure
    4. Composition : placer les sections d'un CV dans les zones
    5. Variables CSS et contexte de rendu
    6. Contrôle ATS
    7. Miniature
    8. Gabarits de départ
"""
import copy
import json
import re
from types import SimpleNamespace as N
from urllib.parse import quote_plus

from .modeles_cv import (GABARITS, LARGEURS_LATERALE_MM, MARGES_MM, POLICES_ATS, POLICES_GOOGLE, SECOURS,
                         contraste, _luminance, options_de)

# =============================================================================
# 1. CHOIX ET BORNES
# =============================================================================
TYPES_SECTIONS = [
    ("a_propos", "Profil"), ("experiences", "Expérience professionnelle"), ("formations", "Formation"),
    ("projets", "Projets"), ("competences", "Compétences"), ("langues", "Langues"),
    ("certifications", "Certifications"), ("distinctions", "Distinctions"), ("publications", "Publications"),
    ("benevolats", "Bénévolat"), ("centres_interet", "Centres d'intérêt"), ("references", "Références"),
    ("personnalisee", "Sections personnalisées"),
]
LIBELLES_BLOCS = {"identite": "Identité", **dict(TYPES_SECTIONS)}
BLOCS = list(LIBELLES_BLOCS)
TYPES_ELEMENTS = {"experiences", "formations", "projets", "certifications", "distinctions",
                  "publications", "benevolats", "personnalisee"}
TYPES_NIVEAUX = {"competences", "langues"}
COLONNE_LATERALE = {"competences", "langues", "certifications", "distinctions", "centres_interet"}

CHOIX = {
    "titre": [("trait", "Souligné"), ("court", "Petit trait"), ("barre", "Barre à gauche"), ("fond", "Fond teinté"),
              ("pastille", "Pastille"), ("double", "Entre deux filets"), ("marge", "Dans la marge"), ("simple", "Texte seul")],
    "casse": [("normale", "Normale"), ("majuscules", "Majuscules")],
    "alignement": [("gauche", "À gauche"), ("centre", "Centré")],
    "affichage": [("classique", "Dates à droite"), ("dates_gauche", "Colonne de dates"), ("frise", "Frise"),
                  ("compacte", "Compacte"), ("cartes", "Cartes")],
    "niveaux": [("barres", "Barres"), ("points", "Points"), ("texte", "Texte"), ("etiquettes", "Étiquettes"),
                ("liste", "Liste par catégorie")],
    "fond_section": [("aucun", "Aucun"), ("teinte", "Teinté"), ("cadre", "Cadre"), ("accent", "Filet d'accent")],
    "fond_zone": [("aucun", "Aucun"), ("teinte", "Teinte"), ("principale", "Principale"), ("accent", "Accent"),
                  ("sombre", "Sombre")],
    "bordure": [("aucune", "Aucune"), ("principale", "Principale"), ("accent", "Accent"), ("filet", "Filet gris")],
    "photo": [("gauche", "À gauche"), ("droite", "À droite"), ("dessus", "Au-dessus"), ("aucune", "Aucune")],
    "photo_forme": [("rond", "Ronde"), ("arrondi", "Arrondie"), ("carre", "Carrée")],
    "align_identite": [("gauche", "À gauche"), ("centre", "Centrée"), ("scinde", "Scindée")],
    "coordonnees": [("ligne", "En ligne"), ("colonne", "En colonne")],
    "format_dates": [("mois", "janv. 2024"), ("numerique", "01/2024"), ("annee", "2024")],
    "puces": [("rond", "•"), ("tiret", "–"), ("carre", "▪"), ("fleche", "›")],
}
VALEURS = {cle: {v for v, _ in liste} for cle, liste in CHOIX.items()}

# (minimum, maximum, défaut)
BORNES = {
    "page.marge_g": (6, 30, 15), "page.marge_d": (6, 30, 15), "page.marge_h": (6, 25, 10), "page.marge_b": (6, 25, 10),
    "page.taille": (8.5, 13, 10.5), "page.interligne": (1.15, 1.8, 1.45),
    "page.espace_sections": (2, 12, 5.5), "page.espace_elements": (1, 8, 3.4),
    "page.ecart_colonnes": (4, 16, 8), "page.rayon": (0, 6, 1.5), "page.trait": (0.2, 1.5, 0.5),
    "page.largeur_titre_marge": (20, 45, 30),
    "echelle.nom": (16, 40, 24), "echelle.titre_pro": (9, 18, 12), "echelle.h2": (9, 18, 12.4), "echelle.h3": (8.5, 14, 10.5),
    "identite.photo_taille": (18, 45, 27),
    "ligne.padding_v": (0, 22, 8),
    "colonne.largeur": (35, 120, 62),
    "section.colonnes": (1, 3, 1),
}
HEXA = re.compile(r"^#[0-9a-fA-F]{6}$")
COULEURS_DEFAUT = {"principale": "#123F47", "accent": "#B45309", "texte": "#1B2325", "doux": "#3A4547",
                   "pale": "#66716F", "filet": "#E1E4E3", "fond_page": "#FFFFFF", "teinte": ""}
CLES_STYLE_SECTION = ["titre", "casse", "alignement", "icone", "affichage", "niveaux", "colonnes", "fond", "separateur"]


# =============================================================================
# 2. STRUCTURE PAR DÉFAUT ET NORMALISATION
# =============================================================================
def structure_vide():
    return {
        "version": 2,
        "page": {"marge_g": 15, "marge_d": 15, "marge_h": 10, "marge_b": 10, "taille": 10.5, "interligne": 1.45,
                 "espace_sections": 5.5, "espace_elements": 3.4, "ecart_colonnes": 8, "rayon": 1.5, "trait": 0.5,
                 "largeur_titre_marge": 30, "format_dates": "mois", "puces": "rond"},
        "couleurs": dict(COULEURS_DEFAUT),
        "polices": {"titres": "Source Serif 4", "texte": "Inter"},
        "echelle": {"nom": 24, "titre_pro": 12, "h2": 12.4, "h3": 10.5},
        "identite": {"alignement": "gauche", "photo": "aucune", "photo_forme": "rond", "photo_taille": 27,
                     "coordonnees": "ligne", "icones": False, "nom_majuscules": False, "initiales": False},
        "lignes": [
            {"fond": "aucun", "padding_v": 10, "bordure": "principale", "etirer": False,
             "colonnes": [{"largeur": 0, "fond": "aucun", "defaut": False, "blocs": ["identite"]}]},
            {"fond": "aucun", "padding_v": 7, "bordure": "aucune", "etirer": True,
             "colonnes": [{"largeur": 0, "fond": "aucun", "defaut": True,
                           "blocs": [t for t, _ in TYPES_SECTIONS]}]},
        ],
        "defaut_section": {"titre": "trait", "casse": "normale", "alignement": "gauche", "icone": False,
                           "affichage": "classique", "niveaux": "texte", "colonnes": 1, "fond": "aucun",
                           "separateur": False},
        "sections": {},
        "css": "",
    }


def _nombre(valeur, cle):
    mini, maxi, defaut = BORNES[cle]
    try:
        x = float(valeur)
    except (TypeError, ValueError):
        return defaut
    x = min(maxi, max(mini, x))
    return int(x) if x == int(x) else round(x, 2)


def _choix(valeur, cle, defaut):
    return valeur if valeur in VALEURS[cle] else defaut


def _hexa(valeur, defaut):
    return valeur.upper() if isinstance(valeur, str) and HEXA.match(valeur) else defaut


def _style_section(brut, base):
    """Fusionne un style de section (partiel) avec le style de base, en validant chaque clé."""
    brut = brut if isinstance(brut, dict) else {}
    s = {}
    s["titre"] = _choix(brut.get("titre", base["titre"]), "titre", base["titre"])
    s["casse"] = _choix(brut.get("casse", base["casse"]), "casse", base["casse"])
    s["alignement"] = _choix(brut.get("alignement", base["alignement"]), "alignement", base["alignement"])
    s["affichage"] = _choix(brut.get("affichage", base["affichage"]), "affichage", base["affichage"])
    s["niveaux"] = _choix(brut.get("niveaux", base["niveaux"]), "niveaux", base["niveaux"])
    s["fond"] = _choix(brut.get("fond", base["fond"]), "fond_section", base["fond"])
    s["icone"] = bool(brut.get("icone", base["icone"]))
    s["separateur"] = bool(brut.get("separateur", base["separateur"]))
    s["colonnes"] = int(_nombre(brut.get("colonnes", base["colonnes"]), "section.colonnes"))
    return s


def normaliser(brute):
    """Structure complète et sûre, quelle que soit l'entrée (JSON du studio, ancienne version, valeurs fausses)."""
    if isinstance(brute, str):
        try:
            brute = json.loads(brute)
        except ValueError:
            brute = {}
    brute = brute if isinstance(brute, dict) else {}
    st = structure_vide()

    for groupe in ("page", "echelle"):
        source = brute.get(groupe) if isinstance(brute.get(groupe), dict) else {}
        for cle in st[groupe]:
            chemin = f"{groupe}.{cle}"
            if chemin in BORNES:
                st[groupe][cle] = _nombre(source.get(cle, st[groupe][cle]), chemin)
    page = brute.get("page") if isinstance(brute.get("page"), dict) else {}
    st["page"]["format_dates"] = _choix(page.get("format_dates"), "format_dates", "mois")
    st["page"]["puces"] = _choix(page.get("puces"), "puces", "rond")

    couleurs = brute.get("couleurs") if isinstance(brute.get("couleurs"), dict) else {}
    for cle, defaut in COULEURS_DEFAUT.items():
        st["couleurs"][cle] = _hexa(couleurs.get(cle), defaut)

    polices = brute.get("polices") if isinstance(brute.get("polices"), dict) else {}
    for cle in ("titres", "texte"):
        nom = polices.get(cle)
        if isinstance(nom, str) and nom in SECOURS:
            st["polices"][cle] = nom

    ident = brute.get("identite") if isinstance(brute.get("identite"), dict) else {}
    i = st["identite"]
    i["alignement"] = _choix(ident.get("alignement"), "align_identite", i["alignement"])
    i["photo"] = _choix(ident.get("photo"), "photo", i["photo"])
    i["photo_forme"] = _choix(ident.get("photo_forme"), "photo_forme", i["photo_forme"])
    i["photo_taille"] = _nombre(ident.get("photo_taille", i["photo_taille"]), "identite.photo_taille")
    i["coordonnees"] = _choix(ident.get("coordonnees"), "coordonnees", i["coordonnees"])
    for cle in ("icones", "nom_majuscules", "initiales"):
        i[cle] = bool(ident.get(cle, i[cle]))

    # Lignes et colonnes
    lignes = brute.get("lignes")
    if isinstance(lignes, list) and lignes:
        st["lignes"] = []
        deja = set()
        for ligne in lignes[:8]:
            if not isinstance(ligne, dict):
                continue
            cols = []
            for col in (ligne.get("colonnes") or [])[:3]:
                if not isinstance(col, dict):
                    continue
                blocs = []
                for b in col.get("blocs") or []:
                    if b in LIBELLES_BLOCS and b not in deja:
                        blocs.append(b)
                        deja.add(b)
                largeur = col.get("largeur") or 0
                cols.append({
                    "largeur": 0 if not largeur else _nombre(largeur, "colonne.largeur"),
                    "fond": _choix(col.get("fond"), "fond_zone", "aucun"),
                    "defaut": bool(col.get("defaut")),
                    "blocs": blocs,
                })
            if not cols:
                cols = [{"largeur": 0, "fond": "aucun", "defaut": False, "blocs": []}]
            if all(c["largeur"] for c in cols):        # au moins une colonne prend la place restante
                cols[-1 if len(cols) == 1 else 0]["largeur"] = 0
            st["lignes"].append({
                "fond": _choix(ligne.get("fond"), "fond_zone", "aucun"),
                "padding_v": _nombre(ligne.get("padding_v", 8), "ligne.padding_v"),
                "bordure": _choix(ligne.get("bordure"), "bordure", "aucune"),
                "etirer": bool(ligne.get("etirer")),
                "colonnes": cols,
            })
        if not st["lignes"]:
            st["lignes"] = structure_vide()["lignes"]

    # Une seule colonne « par défaut » : elle reçoit les sections non placées
    toutes = [c for l in st["lignes"] for c in l["colonnes"]]
    defauts = [c for c in toutes if c["defaut"]]
    for c in toutes:
        c["defaut"] = False
    choisie = defauts[0] if defauts else max(toutes, key=lambda c: len([b for b in c["blocs"] if b != "identite"]))
    choisie["defaut"] = True

    # Styles de section
    st["defaut_section"] = _style_section(brute.get("defaut_section"), structure_vide()["defaut_section"])
    sections = brute.get("sections") if isinstance(brute.get("sections"), dict) else {}
    st["sections"] = {}
    for t, _ in TYPES_SECTIONS:
        brut = sections.get(t)
        if isinstance(brut, dict) and brut:
            propre = {k: v for k, v in _style_section(brut, st["defaut_section"]).items()
                      if k in brut and v != st["defaut_section"][k]}
            if propre:
                st["sections"][t] = propre

    css = brute.get("css") if isinstance(brute.get("css"), str) else ""
    st["css"] = css.replace("</", "<\\/")[:20000]          # jamais de fermeture de balise <style>
    return st


def style_de(st, type_section):
    """Style final d'une section : celui par défaut, remplacé par ses réglages propres."""
    return {**st["defaut_section"], **st["sections"].get(type_section, {})}


# =============================================================================
# 3. CONVERSION DES ANCIENS MODÈLES (options du studio v1) VERS UNE STRUCTURE
# =============================================================================
def structure_depuis_options(modele):
    o = options_de(modele)
    une = modele.disposition == "une_colonne"
    st = structure_vide()
    marge = MARGES_MM[o["marge"]]
    st["page"].update(marge_g=marge, marge_d=marge, taille=float(o["taille_base"]), interligne=float(o["interligne"]),
                      format_dates=o["format_dates"], puces=o["puces"])
    st["couleurs"].update(principale=modele.couleur_defaut or "#123F47", accent=modele.couleur_secondaire_defaut or "#B45309")
    st["polices"].update(titres=modele.police_titres_defaut or "Inter", texte=modele.police_texte_defaut or "Inter")

    entete = o["entete"] if not (o["entete"] == "lateral" and une) else "sobre"
    i = st["identite"]
    i["alignement"] = {"centre": "centre", "scinde": "scinde"}.get(entete, "gauche")
    i["photo"] = "gauche" if modele.photo_possible else "aucune"
    i["initiales"] = entete == "initiale"
    if entete == "initiale" and not modele.photo_possible:
        i["photo"] = "gauche"
    i["photo_forme"] = o["photo_forme"]
    i["icones"] = o["icones_contact"]
    if entete == "lateral":
        i.update(photo="dessus" if modele.photo_possible else "aucune", coordonnees="colonne")
        st["echelle"]["nom"] = 20

    principale_types = [t for t, _ in TYPES_SECTIONS if t not in COLONNE_LATERALE]
    laterale_types = [t for t, _ in TYPES_SECTIONS if t in COLONNE_LATERALE]
    lignes = []
    if entete != "lateral":
        lignes.append({
            "fond": "principale" if entete == "bandeau" else "aucun",
            "padding_v": 10, "etirer": False,
            "bordure": {"sobre": "principale", "scinde": "principale", "centre": "filet", "initiale": "accent"}.get(entete, "aucune"),
            "colonnes": [{"largeur": 0, "fond": "aucun", "defaut": False, "blocs": ["identite"]}],
        })
    if une:
        lignes.append({"fond": "aucun", "padding_v": 7, "bordure": "aucune", "etirer": True,
                       "colonnes": [{"largeur": 0, "fond": "aucun", "defaut": True,
                                     "blocs": [t for t, _ in TYPES_SECTIONS]}]})
    else:
        barre = modele.disposition == "barre_laterale"
        fond_lat = ("principale" if o["lateral_colore"] else "teinte") if barre else "aucun"
        lat = {"largeur": LARGEURS_LATERALE_MM[o["largeur_laterale"]], "fond": fond_lat, "defaut": False,
               "blocs": (["identite"] if entete == "lateral" else []) + laterale_types}
        pri = {"largeur": 0, "fond": "aucun", "defaut": True, "blocs": principale_types}
        cols = [lat, pri] if o["cote_laterale"] == "gauche" else [pri, lat]
        lignes.append({"fond": "aucun", "padding_v": 8, "bordure": "aucune", "etirer": True, "colonnes": cols})
    st["lignes"] = lignes

    st["defaut_section"].update(titre=o["titres"], casse=o["casse_titres"], affichage=o["experiences"],
                                niveaux=o["niveaux"], separateur=o["separateurs"])
    if o["resume_encadre"]:
        st["sections"]["a_propos"] = {"fond": "accent"}
    if une and o["niveaux"] in ("barres", "points", "texte"):
        st["sections"]["competences"] = {"colonnes": 2}
        st["sections"]["langues"] = {"colonnes": 2}
    if o["experiences"] in ("dates_gauche", "frise"):
        for t in COLONNE_LATERALE:          # trop étroit pour une colonne de dates
            if not une:
                st["sections"].setdefault(t, {})["affichage"] = "classique"
    return normaliser(st)


def structure_de(modele):
    """Structure d'un ModeleCV : la sienne si elle existe, sinon convertie depuis ses anciennes options."""
    options = getattr(modele, "options", None) or {}
    if isinstance(options, dict) and options.get("structure"):
        return normaliser(options["structure"])
    return structure_depuis_options(modele)


def champs_depuis_structure(st):
    """Valeurs des champs simples du ModeleCV, déduites de la structure (listes, filtres, éditeur)."""
    lignes_a_sections = [l for l in st["lignes"]
                         if sum(1 for c in l["colonnes"] if any(b != "identite" for b in c["blocs"]) or c["defaut"]) > 1]
    if not lignes_a_sections:
        disposition = "une_colonne"
    elif any(c["fond"] != "aucun" for l in lignes_a_sections for c in l["colonnes"]):
        disposition = "barre_laterale"
    else:
        disposition = "deux_colonnes"
    return {
        "couleur_defaut": st["couleurs"]["principale"], "couleur_secondaire_defaut": st["couleurs"]["accent"],
        "police_titres_defaut": st["polices"]["titres"], "police_texte_defaut": st["polices"]["texte"],
        "photo_possible": st["identite"]["photo"] != "aucune", "disposition": disposition,
    }


# =============================================================================
# 4. COMPOSITION
# =============================================================================
def _couleur_zone(fond, c):
    return {"teinte": c["teinte"] or f"color-mix(in srgb, {c['principale']} 8%, #fff)",
            "principale": c["principale"], "accent": c["accent"], "sombre": c["texte"]}.get(fond)


def _hexa_zone(fond, c):
    """Couleur réelle (hexa) d'un fond de zone, pour décider du texte clair et du contraste."""
    return {"principale": c["principale"], "accent": c["accent"], "sombre": c["texte"]}.get(fond)


def zone_claire(fond, c):
    h = _hexa_zone(fond, c)
    return bool(h) and _luminance(h) < 0.32


def composer(st, sections_visibles, ordre_structure=False):
    """Place les sections visibles d'un CV dans les lignes et colonnes de la structure.

    sections_visibles : objets avec .type (SectionCV ou CV d'exemple), dans l'ordre choisi par l'utilisateur.
    ordre_structure   : True dans le studio, pour suivre l'ordre des blocs posés par le concepteur.
    Renvoie une liste de lignes prêtes pour le template (classes, styles, colonnes dans l'ordre de lecture).
    """
    c, p = st["couleurs"], st["page"]
    place = {}
    colonne_defaut = None
    for li, ligne in enumerate(st["lignes"]):
        for ci, col in enumerate(ligne["colonnes"]):
            for rang, b in enumerate(col["blocs"]):
                place[b] = (li, ci, rang)
            if col["defaut"]:
                colonne_defaut = (li, ci)

    contenu = {}           # (li, ci) -> [blocs]
    sections = list(sections_visibles)
    if ordre_structure:
        sections.sort(key=lambda s: place.get(s.type, (99, 99, 99))[2] if s.type in place else 99)
    for s in sections:
        li, ci = place.get(s.type, (*colonne_defaut, 0))[:2]
        st_s = style_de(st, s.type)
        classes = ["sec", f"t-{st_s['titre']}", f"a-{st_s['alignement']}", f"v-{st_s['affichage']}",
                   f"n-{st_s['niveaux']}", f"f-{st_s['fond']}"]
        if st_s["separateur"]:
            classes.append("sep")
        if st_s["casse"] == "majuscules":
            classes.append("maj")
        contenu.setdefault((li, ci), []).append(
            {"genre": "section", "s": s, "type": s.type, "st": st_s,
             "classes": " ".join(classes), "style": f"--cols:{st_s['colonnes']}"})

    lignes = []
    for li, ligne in enumerate(st["lignes"]):
        cols = ligne["colonnes"]
        n = len(cols)
        gabarit = " ".join("minmax(0,1fr)" if not col["largeur"] else f"{col['largeur']}mm" for col in cols)
        fond_ligne = _couleur_zone(ligne["fond"], c)
        styles_ligne = [f"grid-template-columns:{gabarit}"]
        if fond_ligne:
            styles_ligne.append(f"background:{fond_ligne}")
        if ligne["bordure"] != "aucune":
            couleur_b = {"principale": c["principale"], "accent": c["accent"], "filet": c["filet"]}[ligne["bordure"]]
            epaisseur = 0.3 if ligne["bordure"] == "filet" else max(p["trait"] + 0.1, 0.5)
            styles_ligne += [f"--bb-c:{couleur_b}", f"--bb-e:{epaisseur}mm",
                             f"--bb-g:{0 if fond_ligne else p['marge_g']}mm", f"--bb-d:{0 if fond_ligne else p['marge_d']}mm"]
        classes_ligne = ["ligne"]
        if ligne["etirer"]:
            classes_ligne.append("etirer")
        if ligne["bordure"] != "aucune":
            classes_ligne.append("bb")
        if zone_claire(ligne["fond"], c):
            classes_ligne.append("clair")

        colonnes = []
        for ci, col in enumerate(cols):
            gap = p["ecart_colonnes"] / 2
            pg = p["marge_g"] if ci == 0 else gap
            pd = p["marge_d"] if ci == n - 1 else gap
            if col["fond"] != "aucun":
                pd += 3 if ci < n - 1 else 0
                pg += 3 if ci > 0 else 0
            v = ligne["padding_v"]
            styles = [f"grid-column:{ci + 1}", "grid-row:1", f"padding:{v}mm {pd}mm {v}mm {pg}mm"]
            fond_col = _couleur_zone(col["fond"], c)
            if fond_col:
                styles.append(f"background:{fond_col}")
            blocs = contenu.get((li, ci), [])
            if "identite" in col["blocs"]:
                blocs = [{"genre": "identite"}] + blocs
            classes = ["col"]
            if zone_claire(col["fond"], c) or (col["fond"] == "aucun" and zone_claire(ligne["fond"], c)):
                classes.append("clair")
            colonnes.append({"classes": " ".join(classes), "style": ";".join(styles), "blocs": blocs,
                             "identite": "identite" in col["blocs"], "defaut": col["defaut"], "rang": ci})
        # Ordre de lecture (ATS) : la colonne de l'identité, puis la colonne principale, puis les autres
        colonnes.sort(key=lambda k: (not k["identite"], not k["defaut"], k["rang"]))
        lignes.append({"classes": " ".join(classes_ligne), "style": ";".join(styles_ligne), "colonnes": colonnes})
    return lignes


# =============================================================================
# 5. VARIABLES CSS ET CONTEXTE DE RENDU
# =============================================================================
FORMATS_DATE = {"mois": "M Y", "numerique": "m/Y", "annee": "Y"}
PUCES_CSS = {"rond": "disc", "carre": "square", "tiret": '"–  "', "fleche": '"›  "'}


def variables_css(st, cv=None):
    """Bloc :root { … } : couleurs, polices, tailles et espacements (les choix du CV passent avant ceux du modèle)."""
    c, p, e = st["couleurs"], st["page"], st["echelle"]
    principale = getattr(cv, "couleur_principale", "") or c["principale"]
    accent = getattr(cv, "couleur_secondaire", "") or c["accent"]
    titres = getattr(cv, "police_titres", "") or st["polices"]["titres"]
    texte = getattr(cv, "police_texte", "") or st["polices"]["texte"]
    # 10,5 pt est la valeur par défaut d'un CV : on la traite comme « pas de choix », la taille du modèle s'applique
    taille_cv = getattr(cv, "taille_texte", None)
    taille = float(taille_cv) if taille_cv and float(taille_cv) != 10.5 else p["taille"]
    rapport = taille / p["taille"]                  # le curseur de taille du CV agrandit tout le texte
    densite = {"aeree": 1.3, "compacte": .72}.get(getattr(cv, "densite", ""), 1)
    teinte = c["teinte"] or f"color-mix(in srgb, {principale} 8%, #fff)"
    lignes = {
        "--c1": principale, "--c2": accent, "--encre": c["texte"], "--doux": c["doux"], "--pale": c["pale"],
        "--filet": c["filet"], "--fond-page": c["fond_page"], "--fond-doux": teinte,
        "--titre-c": principale, "--accent": accent,
        "--titres": f'"{titres}", {SECOURS.get(titres, "Arial, sans-serif")}',
        "--texte": f'"{texte}", {SECOURS.get(texte, "Arial, sans-serif")}',
        "--taille": f"{taille}pt", "--interligne": p["interligne"],
        "--t-nom": f"{round(e['nom'] * rapport, 2)}pt", "--t-titre-pro": f"{round(e['titre_pro'] * rapport, 2)}pt",
        "--t-h2": f"{round(e['h2'] * rapport, 2)}pt", "--t-h3": f"{round(e['h3'] * rapport, 2)}pt",
        "--esp-sec": f"{round(p['espace_sections'] * densite, 2)}mm",
        "--esp-el": f"{round(p['espace_elements'] * densite, 2)}mm",
        "--rayon": f"{p['rayon']}mm", "--trait": f"{p['trait']}mm",
        "--mg": f"{p['marge_g']}mm", "--md": f"{p['marge_d']}mm",
        "--titre-marge": f"{p['largeur_titre_marge']}mm",
        "--photo": f"{st['identite']['photo_taille']}mm",
        "--puces": PUCES_CSS[p["puces"]],
    }
    return ":root{" + ";".join(f"{k}:{v}" for k, v in lignes.items()) + "}"


def url_polices(*noms):
    a_charger = [n for n in dict.fromkeys(noms) if n in POLICES_GOOGLE]
    if not a_charger:
        return ""
    familles = "&".join(f"family={quote_plus(n)}:ital,wght@0,400;0,500;0,600;0,700;1,400" for n in a_charger)
    return f"https://fonts.googleapis.com/css2?{familles}&display=swap"


def contexte_rendu(modele, cv=None, ordre_structure=False):
    """Tout ce dont cv/modeles/flexible.html a besoin pour dessiner le CV."""
    st = structure_de(modele)
    titres = getattr(cv, "police_titres", "") or st["polices"]["titres"]
    texte = getattr(cv, "police_texte", "") or st["polices"]["texte"]
    sections = cv.sections_visibles() if callable(getattr(cv, "sections_visibles", None)) else getattr(cv, "sections_visibles", [])
    return {
        "st": st,
        "zones": composer(st, sections, ordre_structure),
        "css_variables": variables_css(st, cv),
        "url_polices": url_polices(titres, texte),
        "photo_prevue": st["identite"]["photo"] != "aucune",
        # Compatibilité avec _element.html et les anciens gabarits
        "o": {"fmt_date": FORMATS_DATE[st["page"]["format_dates"]], "puces": st["page"]["puces"]},
    }


# =============================================================================
# 6. CONTRÔLE ATS
# =============================================================================
def evaluer_structure(st, style=""):
    points = []

    def point(titre, poids, etat, detail):
        points.append({"titre": titre, "poids": poids, "etat": etat, "detail": detail,
                       "obtenu": poids if etat == "ok" else (poids / 2 if etat == "attention" else 0)})

    def nb(x):
        return str(x).replace(".", ",")

    c, p, e, ident = st["couleurs"], st["page"], st["echelle"], st["identite"]
    point("Texte réel, sélectionnable", 8, "ok", "Tout le CV est du texte HTML : le logiciel le lit comme un document Word.")

    # Colonnes
    multi = [l for l in st["lignes"] if sum(1 for col in l["colonnes"] if col["defaut"] or any(b != "identite" for b in col["blocs"])) > 1]
    if not multi:
        point("Une seule colonne de contenu", 12, "ok", "La disposition la plus sûre pour tous les logiciels de tri.")
    else:
        maxi = max(len(l["colonnes"]) for l in multi)
        point(f"{maxi} colonnes de contenu", 12, "attention" if maxi == 2 else "bloquant",
              "Lisible : la colonne principale est lue en premier. Pour les offres passées par un logiciel strict, préférez une colonne."
              if maxi == 2 else "Trois colonnes de contenu mélangent souvent l'ordre de lecture. Gardez-en deux au plus.")

    # Identité en tête du document
    premiere = st["lignes"][0]
    if any("identite" in col["blocs"] for col in premiere["colonnes"]):
        point("Nom en tête du document", 6, "ok", "Le logiciel trouve le nom et les coordonnées en premier.")
    elif any("identite" in col["blocs"] for l in st["lignes"] for col in l["colonnes"]):
        point("Nom placé plus bas", 6, "attention", "Placez le bloc Identité dans la première ligne.")
    else:
        point("Bloc Identité absent", 6, "bloquant", "Sans nom ni coordonnées, le CV ne peut pas être traité.")

    # Polices
    if st["polices"]["texte"] in POLICES_ATS:
        point("Police du texte standard", 12, "ok", f"{st['polices']['texte']} est reconnue partout.")
    else:
        point("Police du texte décorative", 12, "bloquant",
              f"{st['polices']['texte']} peut être mal lue. Choisissez Inter, Lato, Roboto, Arial ou Georgia.")
    if st["polices"]["titres"] in POLICES_ATS:
        point("Police des titres standard", 4, "ok", "Les titres de section sont bien reconnus.")
    else:
        point("Police des titres décorative", 4, "attention", "Acceptable pour les titres, mais une police standard est plus sûre.")

    # Tailles
    t = p["taille"]
    point("Taille du texte" + (" confortable" if t >= 10.5 else " limite" if t >= 10 else " trop petite"), 9,
          "ok" if t >= 10.5 else "attention" if t >= 10 else "bloquant",
          f"{nb(t)} pt" + (" : lisible à l'écran et à l'impression." if t >= 10.5 else " : 10,5 pt est conseillé, 10 pt au minimum."))
    if e["h2"] < t or e["h3"] < t * .95:
        point("Titres plus petits que le texte", 4, "attention", "Les titres doivent être au moins aussi grands que le texte courant.")
    else:
        point("Hiérarchie des tailles", 4, "ok", "Nom, titres et texte se distinguent nettement.")

    # Contrastes
    cp = contraste(c["principale"], c["fond_page"])
    point("Couleur principale lisible", 8, "ok" if cp >= 4.5 else "attention" if cp >= 3 else "bloquant",
          f"Contraste de {nb(cp)} sur le fond de page (4,5 minimum).")
    ct = contraste(c["texte"], c["fond_page"])
    if ct < 7:
        point("Texte un peu pâle", 4, "attention" if ct >= 4.5 else "bloquant", f"Contraste du texte : {nb(ct)}. Visez 7 ou plus.")
    else:
        point("Texte bien contrasté", 4, "ok", f"Contraste du texte : {nb(ct)}.")
    mauvais = []
    for l in st["lignes"]:
        for col in l["colonnes"]:
            fond = col["fond"] if col["fond"] != "aucun" else l["fond"]
            h = _hexa_zone(fond, c)
            if h:
                clair = _luminance(h) < 0.32
                ratio = contraste("#FFFFFF" if clair else c["texte"], h)
                if ratio < 4.5:
                    mauvais.append(ratio)
    if mauvais:
        point("Texte peu lisible sur un fond coloré", 5, "bloquant" if min(mauvais) < 3 else "attention",
              f"Contraste de {nb(round(min(mauvais), 2))} sur une zone colorée. Foncez ou éclaircissez ce fond.")
    else:
        point("Zones colorées lisibles", 5, "ok", "Le texte reste lisible sur chaque fond.")

    # Photo
    if ident["photo"] != "aucune":
        etat = "bloquant" if style == "ats" else "attention"
        point("Photo prévue", 6, etat, "Un modèle « Compatible ATS » ne doit pas prévoir de photo." if etat == "bloquant"
              else "Courante en Afrique francophone, mais ignorée par les logiciels de tri et refusée par certaines ONG.")
    else:
        point("Sans photo", 6, "ok", "Aucun risque de rejet ou de mauvaise lecture.")

    point("Icônes de contact" if ident["icones"] else "Coordonnées en toutes lettres", 4,
          "attention" if ident["icones"] else "ok",
          "Les logiciels ne lisent pas les icônes : le texte est écrit à côté." if ident["icones"] else "Téléphone, e-mail et ville en clair.")

    # Niveaux dessinés
    dessines = [LIBELLES_BLOCS[t] for t in TYPES_NIVEAUX if style_de(st, t)["niveaux"] in ("barres", "points")]
    point("Niveaux dessinés" if dessines else "Compétences en texte", 5, "attention" if dessines else "ok",
          f"{', '.join(dessines)} : le logiciel lit les mots, pas les jauges." if dessines
          else "Chaque compétence est un mot que le logiciel peut retrouver.")

    # Marges
    mini = min(p["marge_g"], p["marge_d"], p["marge_h"], p["marge_b"])
    point("Marges suffisantes" if mini >= 10 else "Marges étroites", 4, "ok" if mini >= 10 else "attention",
          f"Plus petite marge : {nb(mini)} mm" + (". Rien n'est coupé à l'impression." if mini >= 10 else ". 10 mm sont conseillés."))

    # CSS libre
    if st["css"].strip():
        risque = re.search(r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0|opacity\s*:\s*0(?![.\d])", st["css"])
        point("CSS personnalisé", 5, "attention" if risque else "ok",
              "Le CSS masque peut-être du texte : un recruteur ou un logiciel pourrait le trouver suspect." if risque
              else "Aucune règle ne masque de texte.")

    total = sum(x["poids"] for x in points)
    score = round(sum(x["obtenu"] for x in points) / total * 100)
    return {"score": score, "bloquant": any(x["etat"] == "bloquant" for x in points), "points": points}


def evaluer_modele(modele):
    return evaluer_structure(structure_de(modele), getattr(modele, "style", ""))


# =============================================================================
# 7. MINIATURE  (dessin simplifié de la structure, pour les listes et la galerie)
# =============================================================================
def miniature(st):
    c = st["couleurs"]
    lignes = []
    for l in st["lignes"]:
        total_mm = 210 - sum(col["largeur"] for col in l["colonnes"] if col["largeur"])
        auto = max(1, sum(1 for col in l["colonnes"] if not col["largeur"]))
        cols = []
        for col in l["colonnes"]:
            largeur = col["largeur"] or total_mm / auto
            sections = len([b for b in col["blocs"] if b != "identite"]) + (4 if col["defaut"] else 0)
            fond = _couleur_zone(col["fond"], c) or ""
            cols.append({"pct": round(largeur / 210 * 100, 1), "fond": fond, "identite": "identite" in col["blocs"],
                         "lignes": min(9, max(0, sections)), "clair": zone_claire(col["fond"], c) or
                         (col["fond"] == "aucun" and zone_claire(l["fond"], c)),
                         "photo": st["identite"]["photo"] != "aucune" or st["identite"]["initiales"]})
        seul_identite = all(col["identite"] and not col["lignes"] for col in cols)
        lignes.append({"fond": _couleur_zone(l["fond"], c) or "", "etirer": l["etirer"], "cols": cols,
                       "haut": seul_identite, "bordure": {"principale": c["principale"], "accent": c["accent"],
                                                          "filet": c["filet"]}.get(l["bordure"], "")})
    return {"lignes": lignes, "c1": c["principale"], "c2": c["accent"],
            "centre": st["identite"]["alignement"] == "centre"}


# =============================================================================
# 8. GABARITS DE DÉPART
#    Les 13 gabarits historiques (convertis) et des gabarits qui profitent de la structure libre.
# =============================================================================
def _modele_fictif(valeurs):
    champs = {k: v for k, v in valeurs.items() if not k.startswith("o_")}
    return N(options={k[2:]: v for k, v in valeurs.items() if k.startswith("o_")}, **champs)


def _gabarits_natifs():
    natifs = {}

    st = structure_vide()
    st["couleurs"].update(principale="#1D3557", accent="#E07A5F")
    st["polices"].update(titres="Merriweather", texte="Source Sans 3")
    st["echelle"].update(nom=30, h2=11.5)
    st["identite"].update(alignement="gauche", photo="aucune", coordonnees="colonne")
    st["lignes"] = [
        {"fond": "aucun", "padding_v": 12, "bordure": "principale", "etirer": False,
         "colonnes": [{"largeur": 0, "fond": "aucun", "defaut": False, "blocs": ["identite"]},
                      {"largeur": 92, "fond": "aucun", "defaut": False, "blocs": ["a_propos"]}]},
        {"fond": "aucun", "padding_v": 8, "bordure": "aucune", "etirer": True,
         "colonnes": [{"largeur": 0, "fond": "aucun", "defaut": True,
                       "blocs": ["experiences", "projets", "formations", "publications", "benevolats", "personnalisee", "references"]},
                      {"largeur": 62, "fond": "aucun", "defaut": False,
                       "blocs": ["competences", "langues", "certifications", "distinctions", "centres_interet"]}]},
    ]
    st["defaut_section"].update(titre="court", casse="majuscules", niveaux="etiquettes")
    st["sections"] = {"a_propos": {"titre": "simple"}}
    natifs["magazine"] = {"nom": "Magazine", "description": "Nom et profil côte à côte en ouverture, comme une une de journal.",
                          "pour": "Communication, journalisme, conseil", "style": "moderne", "structure": normaliser(st)}

    st = structure_vide()
    st["couleurs"].update(principale="#2D3A8C", accent="#3FA796", teinte="#F2F4FB")
    st["polices"].update(titres="Work Sans", texte="Inter")
    st["page"].update(rayon=3, espace_sections=4.5)
    st["identite"].update(photo="gauche", photo_forme="arrondi", icones=True)
    st["lignes"] = [
        {"fond": "teinte", "padding_v": 11, "bordure": "aucune", "etirer": False,
         "colonnes": [{"largeur": 0, "fond": "aucun", "defaut": False, "blocs": ["identite"]}]},
        {"fond": "aucun", "padding_v": 7, "bordure": "aucune", "etirer": True,
         "colonnes": [{"largeur": 0, "fond": "aucun", "defaut": True, "blocs": [t for t, _ in TYPES_SECTIONS]}]},
    ]
    st["defaut_section"].update(titre="pastille", affichage="cartes", niveaux="etiquettes")
    st["sections"] = {"competences": {"colonnes": 1}, "langues": {"niveaux": "texte", "colonnes": 2},
                      "certifications": {"colonnes": 2}, "references": {"affichage": "classique"}}
    natifs["cartes"] = {"nom": "Cartes", "description": "Chaque expérience dans une carte arrondie, très lisible à l'écran.",
                        "pour": "Startups, numérique, profils créatifs", "style": "creatif", "structure": normaliser(st)}

    st = structure_vide()
    st["couleurs"].update(principale="#0B3C49", accent="#C59849")
    st["polices"].update(titres="Lora", texte="Lato")
    st["echelle"].update(nom=22)
    st["identite"].update(alignement="gauche", photo="dessus", photo_forme="rond", photo_taille=32, coordonnees="colonne")
    st["lignes"] = [
        {"fond": "aucun", "padding_v": 0, "bordure": "aucune", "etirer": True,
         "colonnes": [{"largeur": 0, "fond": "aucun", "defaut": True,
                       "blocs": ["a_propos", "experiences", "projets", "formations", "publications", "benevolats", "personnalisee", "references"]},
                      {"largeur": 68, "fond": "principale", "defaut": False,
                       "blocs": ["identite", "competences", "langues", "certifications", "distinctions", "centres_interet"]}]},
    ]
    st["lignes"][0]["padding_v"] = 12
    st["defaut_section"].update(titre="trait", niveaux="points", icone=True)
    natifs["colonne-droite"] = {"nom": "Colonne à droite", "description": "Identité, photo et compétences dans une colonne foncée à droite.",
                                "pour": "Profils commerciaux, gestion, ressources humaines", "style": "moderne",
                                "structure": normaliser(st)}
    return natifs


def gabarits():
    """{clé: {nom, description, pour, style, structure, mini}} : historiques convertis puis nouveaux."""
    resultat = {}
    for cle, g in GABARITS.items():
        modele = _modele_fictif(g["valeurs"])
        st = structure_depuis_options(modele)
        resultat[cle] = {"nom": g["nom"], "description": g["description"], "pour": g["pour"],
                         "style": g["valeurs"].get("style", "moderne"), "structure": st}
    resultat.update(_gabarits_natifs())
    for g in resultat.values():
        g["mini"] = miniature(g["structure"])
        g["ats"] = evaluer_structure(g["structure"], g["style"])["score"]
    return resultat


def structure_json(st):
    return json.dumps(st, ensure_ascii=False)


def copie(st):
    return copy.deepcopy(st)
