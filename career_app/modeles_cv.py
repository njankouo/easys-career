"""Mise en page des modèles de CV : options, gabarits de départ, contrôle ATS, CV d'exemple.

Un ModeleCV garde ses valeurs simples dans ses champs (disposition, couleurs, polices…)
et ses choix de dessin dans `options` (JSONField). Le template moteur
cv/modeles/flexible.html lit les deux : une seule page HTML produit toutes les mises en page.

Plan :
    1. Options de dessin (OPTIONS, options_de)
    2. Polices
    3. Gabarits de départ (GABARITS) : combinaisons inspirées des grands formats de CV
    4. Contrôle ATS (evaluer_ats, evaluer_modele)
    5. Rendu (contexte_rendu)
    6. CV d'exemple : débutant, confirmé, senior (cv_exemple)
"""
import datetime as dt
from types import SimpleNamespace as N

# =============================================================================
# 1. OPTIONS DE DESSIN   clé : (valeur par défaut, [(valeur, libellé), …])
# =============================================================================
OPTIONS = {
    # En-tête
    "entete": ("bandeau", [
        ("bandeau", "Bandeau coloré"), ("sobre", "Sobre, aligné à gauche"), ("centre", "Centré"),
        ("scinde", "Nom à gauche, coordonnées à droite"), ("initiale", "Bloc initiales"),
        ("lateral", "Dans la colonne latérale"),
    ]),
    "photo_forme": ("rond", [("rond", "Ronde"), ("arrondi", "Coins arrondis"), ("carre", "Carrée")]),

    # Colonnes (la disposition elle-même est un champ du modèle)
    "cote_laterale": ("gauche", [("gauche", "À gauche"), ("droite", "À droite")]),
    "largeur_laterale": ("normale", [("etroite", "Étroite"), ("normale", "Normale"), ("large", "Large")]),

    # Titres de section
    "titres": ("trait", [
        ("trait", "Souligné"), ("barre", "Barre à gauche"), ("fond", "Fond teinté"), ("simple", "Texte seul"),
        ("marge", "Dans la marge"), ("pastille", "Pastille colorée"), ("double", "Entre deux filets"),
    ]),
    "casse_titres": ("normale", [("normale", "Normale"), ("majuscules", "Petites majuscules")]),

    # Contenu
    "experiences": ("classique", [
        ("classique", "Dates à droite"), ("dates_gauche", "Colonne de dates"),
        ("frise", "Frise chronologique"), ("compacte", "Compacte"),
    ]),
    "niveaux": ("barres", [
        ("barres", "Barres"), ("points", "Points"), ("texte", "En toutes lettres"),
        ("etiquettes", "Étiquettes"), ("liste", "Liste par catégorie"),
    ]),
    "format_dates": ("mois", [("mois", "janv. 2024"), ("numerique", "01/2024"), ("annee", "2024")]),
    "puces": ("rond", [("rond", "Rond"), ("tiret", "Tiret"), ("carre", "Carré"), ("fleche", "Flèche")]),

    # Texte et page
    "marge": ("normale", [("etroite", "Étroite"), ("normale", "Normale"), ("large", "Large")]),
    "interligne": ("1.45", [("1.3", "Serré"), ("1.45", "Normal"), ("1.6", "Aéré")]),
    "taille_base": ("10.5", [(str(t), f"{t} pt") for t in (9.5, 10, 10.5, 11, 11.5, 12)]),
}
OPTIONS_BOOLEENNES = {
    "icones_contact": False,     # icône devant téléphone, e-mail… (le libellé texte reste)
    "separateurs": True,         # filet gris entre les sections
    "resume_encadre": False,     # le profil / résumé dans un encadré teinté
    "lateral_colore": False,     # colonne latérale sur fond de la couleur principale
}
MARGES_MM = {"etroite": 11, "normale": 15, "large": 20}
LARGEURS_LATERALE_MM = {"etroite": 54, "normale": 62, "large": 72}
FORMATS_DATE = {"mois": "M Y", "numerique": "m/Y", "annee": "Y"}


def options_de(modele):
    """Options complètes d'un modèle : ses choix, complétés par les valeurs par défaut."""
    brutes = getattr(modele, "options", None) or {}
    o = {}
    for cle, (defaut, choix) in OPTIONS.items():
        valeur = brutes.get(cle, defaut)
        o[cle] = valeur if valeur in {v for v, _ in choix} else defaut   # valeur inconnue = défaut
    o.update({cle: bool(brutes.get(cle, defaut)) for cle, defaut in OPTIONS_BOOLEENNES.items()})
    # Valeurs calculées pour le template
    o["marge_mm"] = MARGES_MM[o["marge"]]
    o["laterale_mm"] = LARGEURS_LATERALE_MM[o["largeur_laterale"]]
    o["fmt_date"] = FORMATS_DATE[o["format_dates"]]
    return o


# =============================================================================
# 2. POLICES   (nom, famille de secours, sur Google Fonts, sûre pour les ATS)
# =============================================================================
POLICES = [
    ("Inter", "Arial, sans-serif", True, True),
    ("Lato", "Arial, sans-serif", True, True),
    ("Roboto", "Arial, sans-serif", True, True),
    ("Open Sans", "Arial, sans-serif", True, True),
    ("Source Sans 3", "Arial, sans-serif", True, True),
    ("Work Sans", "Arial, sans-serif", True, True),
    ("IBM Plex Sans", "Arial, sans-serif", True, True),
    ("Arial", "Helvetica, sans-serif", False, True),
    ("Georgia", "Times New Roman, serif", False, True),
    ("Merriweather", "Georgia, serif", True, True),
    ("Source Serif 4", "Georgia, serif", True, True),
    ("Lora", "Georgia, serif", True, True),
    ("EB Garamond", "Georgia, serif", True, True),
    ("Fraunces", "Georgia, serif", True, False),
    ("Bricolage Grotesque", "Arial, sans-serif", True, False),
    ("Playfair Display", "Georgia, serif", True, False),
    ("Poppins", "Arial, sans-serif", True, False),
]
POLICES_ATS = {nom for nom, _, _, ats in POLICES if ats}
POLICES_GOOGLE = {nom for nom, _, google, _ in POLICES if google}
SECOURS = {nom: secours for nom, secours, _, _ in POLICES}


# =============================================================================
# 3. GABARITS DE DÉPART
#    Chaque gabarit remplit le formulaire du studio d'un coup ; on ajuste ensuite.
#    Les clés sont les noms des champs du formulaire (o_… = options de dessin).
# =============================================================================
def _g(nom, description, pour, **valeurs):
    return {"nom": nom, "description": description, "pour": pour, "valeurs": valeurs}


GABARITS = {
    "ats-pur": _g(
        "ATS pur", "Une colonne, aucun effet. Lu sans erreur par tous les logiciels de tri.",
        "Grandes entreprises, plateformes de recrutement en ligne",
        disposition="une_colonne", style="ats", photo_possible=False,
        couleur_defaut="#1F2937", couleur_secondaire_defaut="#6B7280",
        police_titres_defaut="Arial", police_texte_defaut="Arial",
        o_entete="sobre", o_titres="simple", o_casse_titres="majuscules", o_experiences="classique",
        o_niveaux="liste", o_format_dates="numerique", o_puces="rond", o_marge="normale",
        o_interligne="1.45", o_taille_base="11", o_separateurs=True, o_icones_contact=False,
        o_resume_encadre=False, o_lateral_colore=False,
    ),
    "harvard": _g(
        "Harvard", "Le format des grandes écoles : nom centré, sections en petites majuscules, dates à droite.",
        "Finance, conseil, droit, diplômés de grandes écoles",
        disposition="une_colonne", style="classique", photo_possible=False,
        couleur_defaut="#1A1A1A", couleur_secondaire_defaut="#1A1A1A",
        police_titres_defaut="EB Garamond", police_texte_defaut="EB Garamond",
        o_entete="centre", o_titres="trait", o_casse_titres="majuscules", o_experiences="classique",
        o_niveaux="liste", o_format_dates="mois", o_puces="rond", o_marge="normale",
        o_interligne="1.3", o_taille_base="11", o_separateurs=False, o_icones_contact=False,
        o_resume_encadre=False, o_lateral_colore=False,
    ),
    "europass": _g(
        "Europass", "Titres dans la marge, contenu à droite. Le standard des candidatures européennes.",
        "ONG, institutions, organisations internationales, bourses",
        disposition="une_colonne", style="classique", photo_possible=True,
        couleur_defaut="#0E4C92", couleur_secondaire_defaut="#F2B705",
        police_titres_defaut="Open Sans", police_texte_defaut="Open Sans",
        o_entete="scinde", o_photo_forme="carre", o_titres="marge", o_casse_titres="majuscules",
        o_experiences="classique", o_niveaux="texte", o_format_dates="numerique", o_puces="carre",
        o_marge="normale", o_interligne="1.45", o_taille_base="10", o_separateurs=False,
        o_icones_contact=False, o_resume_encadre=False, o_lateral_colore=False,
    ),
    "moderne": _g(
        "Moderne", "Barre latérale claire pour les compétences et langues, expériences bien aérées.",
        "Profils polyvalents, PME, startups",
        disposition="barre_laterale", style="moderne", photo_possible=True,
        couleur_defaut="#123F47", couleur_secondaire_defaut="#C08A3E",
        police_titres_defaut="Lato", police_texte_defaut="Lato",
        o_entete="lateral", o_photo_forme="rond", o_cote_laterale="gauche", o_largeur_laterale="normale",
        o_titres="barre", o_casse_titres="normale", o_experiences="classique", o_niveaux="barres",
        o_format_dates="mois", o_puces="rond", o_marge="normale", o_interligne="1.45", o_taille_base="10.5",
        o_separateurs=True, o_icones_contact=True, o_resume_encadre=False, o_lateral_colore=False,
    ),
    "colonne-sombre": _g(
        "Colonne sombre", "Colonne latérale foncée et contrastée, identité forte en haut à gauche.",
        "Commercial, marketing, communication",
        disposition="barre_laterale", style="moderne", photo_possible=True,
        couleur_defaut="#1F2E5C", couleur_secondaire_defaut="#E2BF74",
        police_titres_defaut="Work Sans", police_texte_defaut="Source Sans 3",
        o_entete="lateral", o_photo_forme="rond", o_cote_laterale="gauche", o_largeur_laterale="large",
        o_titres="simple", o_casse_titres="majuscules", o_experiences="classique", o_niveaux="points",
        o_format_dates="mois", o_puces="fleche", o_marge="normale", o_interligne="1.45", o_taille_base="10.5",
        o_separateurs=False, o_icones_contact=True, o_resume_encadre=False, o_lateral_colore=True,
    ),
    "deux-colonnes": _g(
        "Deux colonnes", "Bandeau coloré, colonne secondaire à droite pour l'essentiel en un coup d'œil.",
        "Profils avec beaucoup de compétences et de certifications",
        disposition="deux_colonnes", style="moderne", photo_possible=True,
        couleur_defaut="#284F38", couleur_secondaire_defaut="#C9A04E",
        police_titres_defaut="Source Serif 4", police_texte_defaut="Source Sans 3",
        o_entete="bandeau", o_photo_forme="rond", o_cote_laterale="droite", o_largeur_laterale="normale",
        o_titres="trait", o_casse_titres="normale", o_experiences="classique", o_niveaux="etiquettes",
        o_format_dates="mois", o_puces="rond", o_marge="normale", o_interligne="1.45", o_taille_base="10.5",
        o_separateurs=True, o_icones_contact=False, o_resume_encadre=False, o_lateral_colore=False,
    ),
    "frise": _g(
        "Frise", "Parcours présenté comme une ligne du temps : on lit l'évolution d'un regard.",
        "Carrières progressives, reconversions",
        disposition="une_colonne", style="moderne", photo_possible=False,
        couleur_defaut="#46284B", couleur_secondaire_defaut="#C77D9B",
        police_titres_defaut="Lora", police_texte_defaut="Source Sans 3",
        o_entete="centre", o_titres="pastille", o_casse_titres="normale", o_experiences="frise",
        o_niveaux="etiquettes", o_format_dates="mois", o_puces="tiret", o_marge="normale",
        o_interligne="1.45", o_taille_base="10.5", o_separateurs=False, o_icones_contact=False,
        o_resume_encadre=True, o_lateral_colore=False,
    ),
    "executif": _g(
        "Exécutif", "Résumé mis en avant, titres entre filets, beaucoup de retenue. Pour les postes de direction.",
        "Directeurs, managers, chefs de projet seniors",
        disposition="une_colonne", style="classique", photo_possible=False,
        couleur_defaut="#2B2B2B", couleur_secondaire_defaut="#A8842C",
        police_titres_defaut="Merriweather", police_texte_defaut="Source Sans 3",
        o_entete="centre", o_titres="double", o_casse_titres="majuscules", o_experiences="classique",
        o_niveaux="liste", o_format_dates="annee", o_puces="carre", o_marge="large",
        o_interligne="1.45", o_taille_base="10.5", o_separateurs=False, o_icones_contact=False,
        o_resume_encadre=True, o_lateral_colore=False,
    ),
    "technique": _g(
        "Technique compact", "Dense et précis : compétences regroupées par catégorie, une page bien remplie.",
        "Développeurs, ingénieurs, data, IT",
        disposition="une_colonne", style="ats", photo_possible=False,
        couleur_defaut="#0F3D5E", couleur_secondaire_defaut="#0F3D5E",
        police_titres_defaut="IBM Plex Sans", police_texte_defaut="IBM Plex Sans",
        o_entete="scinde", o_titres="trait", o_casse_titres="majuscules", o_experiences="compacte",
        o_niveaux="liste", o_format_dates="numerique", o_puces="rond", o_marge="etroite",
        o_interligne="1.3", o_taille_base="10", o_separateurs=False, o_icones_contact=False,
        o_resume_encadre=False, o_lateral_colore=False,
    ),
    "academique": _g(
        "Académique", "Dates en colonne, publications et références bien lisibles. Le CV de recherche.",
        "Enseignants, chercheurs, doctorants, médecins",
        disposition="une_colonne", style="classique", photo_possible=False,
        couleur_defaut="#7A2E2E", couleur_secondaire_defaut="#7A2E2E",
        police_titres_defaut="Source Serif 4", police_texte_defaut="Source Serif 4",
        o_entete="sobre", o_titres="simple", o_casse_titres="majuscules", o_experiences="dates_gauche",
        o_niveaux="texte", o_format_dates="annee", o_puces="tiret", o_marge="large",
        o_interligne="1.45", o_taille_base="10.5", o_separateurs=True, o_icones_contact=False,
        o_resume_encadre=False, o_lateral_colore=False,
    ),
    "creatif": _g(
        "Créatif", "Grand bloc d'initiales, titres sur fond teinté. Pour se démarquer sans perdre en lisibilité.",
        "Design, architecture, médias, événementiel",
        disposition="barre_laterale", style="creatif", photo_possible=True,
        couleur_defaut="#8E3A2A", couleur_secondaire_defaut="#F0B27A",
        police_titres_defaut="Fraunces", police_texte_defaut="Inter",
        o_entete="initiale", o_photo_forme="arrondi", o_cote_laterale="droite", o_largeur_laterale="normale",
        o_titres="fond", o_casse_titres="normale", o_experiences="classique", o_niveaux="points",
        o_format_dates="mois", o_puces="fleche", o_marge="normale", o_interligne="1.45", o_taille_base="10.5",
        o_separateurs=False, o_icones_contact=True, o_resume_encadre=False, o_lateral_colore=False,
    ),
    "minimaliste": _g(
        "Minimaliste", "Beaucoup de blanc, une seule couleur, des marges larges. Élégant et calme.",
        "Tous secteurs, profils qui veulent un document épuré",
        disposition="une_colonne", style="minimaliste", photo_possible=False,
        couleur_defaut="#111111", couleur_secondaire_defaut="#9CA3AF",
        police_titres_defaut="Inter", police_texte_defaut="Inter",
        o_entete="sobre", o_titres="simple", o_casse_titres="normale", o_experiences="dates_gauche",
        o_niveaux="texte", o_format_dates="annee", o_puces="tiret", o_marge="large",
        o_interligne="1.6", o_taille_base="10.5", o_separateurs=False, o_icones_contact=False,
        o_resume_encadre=False, o_lateral_colore=False,
    ),
    "premier-emploi": _g(
        "Premier emploi", "Formation et projets en valeur, compétences en étiquettes. Pour qui débute.",
        "Étudiants, jeunes diplômés, stages et alternance",
        disposition="deux_colonnes", style="moderne", photo_possible=True,
        couleur_defaut="#0F5257", couleur_secondaire_defaut="#F2A541",
        police_titres_defaut="Work Sans", police_texte_defaut="Open Sans",
        o_entete="bandeau", o_photo_forme="rond", o_cote_laterale="droite", o_largeur_laterale="normale",
        o_titres="barre", o_casse_titres="normale", o_experiences="classique", o_niveaux="etiquettes",
        o_format_dates="mois", o_puces="rond", o_marge="normale", o_interligne="1.45", o_taille_base="10.5",
        o_separateurs=False, o_icones_contact=True, o_resume_encadre=True, o_lateral_colore=False,
    ),
}


# =============================================================================
# 4. CONTRÔLE ATS
# =============================================================================
def _luminance(hexa):
    hexa = (hexa or "#000000").lstrip("#")
    if len(hexa) != 6:
        return 0
    canaux = [int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    canaux = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canaux]
    return 0.2126 * canaux[0] + 0.7152 * canaux[1] + 0.0722 * canaux[2]


def contraste(c1, c2="#FFFFFF"):
    a, b = sorted([_luminance(c1), _luminance(c2)], reverse=True)
    return round((a + 0.05) / (b + 0.05), 2)


def _nombre(x):
    return str(x).replace(".", ",")


def evaluer_ats(r):
    """r : dict avec style, disposition, couleur, police_titres, police_texte, photo_possible et les options.

    Renvoie {"score": 0-100, "bloquant": bool, "points": [{titre, etat: ok|attention|bloquant, detail}]}.
    """
    points = []

    def point(titre, poids, etat, detail):
        points.append({"titre": titre, "poids": poids, "etat": etat, "detail": detail,
                       "obtenu": poids if etat == "ok" else (poids / 2 if etat == "attention" else 0)})

    point("Texte réel, sélectionnable", 10, "ok",
          "Tout le CV est du texte HTML : le logiciel le lit comme un document Word.")

    # Colonnes
    if r["disposition"] == "une_colonne":
        point("Une seule colonne", 14, "ok", "La disposition la plus sûre pour tous les logiciels de tri.")
    else:
        point("Colonnes multiples", 14, "attention",
              "Lisible : la colonne principale est placée en premier dans le document. "
              "Pour les offres passées par un logiciel de tri strict, préférez une colonne.")

    if r.get("entete") == "lateral" and r["disposition"] != "une_colonne":
        point("Nom dans la colonne latérale", 4, "attention",
              "Le nom reste en tête du document pour les logiciels, mais certains lisent mal l'identité placée sur le côté.")

    # Polices
    if r["police_texte"] in POLICES_ATS:
        point("Police du texte standard", 14, "ok", f"{r['police_texte']} est reconnue partout.")
    else:
        point("Police du texte décorative", 14, "bloquant",
              f"{r['police_texte']} peut être mal lue. Choisissez Inter, Lato, Roboto, Arial ou Georgia.")
    if r["police_titres"] in POLICES_ATS:
        point("Police des titres standard", 5, "ok", "Les titres de section sont bien reconnus.")
    else:
        point("Police des titres décorative", 5, "attention",
              "Acceptable pour les titres, mais une police standard est plus sûre.")

    # Taille
    taille = float(r.get("taille_base") or 10.5)
    if taille >= 10.5:
        point("Taille du texte confortable", 10, "ok", f"{_nombre(taille)} pt : lisible à l'écran et à l'impression.")
    elif taille >= 10:
        point("Taille du texte limite", 10, "attention", "10 pt est le minimum conseillé.")
    else:
        point("Texte trop petit", 10, "bloquant", "En dessous de 10 pt, la lecture devient difficile.")

    # Couleur
    c = contraste(r["couleur"])
    if c >= 4.5:
        point("Couleur lisible sur fond blanc", 9, "ok", f"Contraste de {_nombre(c)} : 4,5 minimum.")
    elif c >= 3:
        point("Couleur un peu claire", 9, "attention", f"Contraste de {_nombre(c)}. Foncez la couleur principale.")
    else:
        point("Couleur trop claire", 9, "bloquant", f"Contraste de {_nombre(c)} : les titres seront peu lisibles.")

    # Photo
    if r.get("photo_possible"):
        etat = "bloquant" if r.get("style") == "ats" else "attention"
        point("Photo prévue", 8, etat,
              "Un modèle « Compatible ATS » ne doit pas prévoir de photo." if etat == "bloquant"
              else "Courante en Afrique francophone, mais ignorée par les logiciels de tri et refusée par certaines ONG.")
    else:
        point("Sans photo", 8, "ok", "Aucun risque de rejet ou de mauvaise lecture.")

    # Coordonnées
    if r.get("icones_contact"):
        point("Icônes de contact", 6, "attention", "Les logiciels ne lisent pas les icônes : le libellé texte est ajouté à côté.")
    else:
        point("Coordonnées en toutes lettres", 6, "ok", "Téléphone, e-mail et ville sont écrits en clair.")

    # Niveaux de compétences
    if r.get("niveaux") in ("barres", "points"):
        point("Niveaux dessinés", 5, "attention",
              "Le logiciel lit le nom de la compétence, pas la jauge. Préférez le texte ou les étiquettes pour un modèle ATS.")
    else:
        point("Compétences en texte", 5, "ok", "Chaque compétence est un mot que le logiciel peut retrouver.")

    # Frise et colonne de dates
    if r.get("experiences") == "frise":
        point("Frise chronologique", 5, "ok", "Dessinée en CSS : l'ordre de lecture reste poste, entreprise, dates.")
    else:
        point("Expériences en liste", 5, "ok", "Poste, entreprise et dates dans l'ordre attendu.")

    # Fond coloré
    if r.get("lateral_colore") and r["disposition"] != "une_colonne":
        point("Colonne sur fond coloré", 4, "attention",
              "Texte blanc sur couleur : bien à l'écran, plus coûteux à l'impression. Les logiciels le lisent sans souci.")

    point("Marges suffisantes", 6, "ok" if MARGES_MM.get(r.get("marge"), 15) >= 11 else "attention",
          "Rien n'est coupé à l'impression.")

    total = sum(p["poids"] for p in points)
    score = round(sum(p["obtenu"] for p in points) / total * 100)
    return {"score": score, "bloquant": any(p["etat"] == "bloquant" for p in points), "points": points}


def evaluer_modele(modele):
    """Contrôle ATS d'un ModeleCV : délègue au moteur de structure."""
    from .structure_cv import evaluer_modele as evaluer
    return evaluer(modele)


# =============================================================================
# 5. RENDU
# =============================================================================
def contexte_rendu(modele, cv=None, ordre_structure=False):
    """Délègue au moteur de structure (structure_cv.py), qui dessine désormais tous les modèles."""
    from .structure_cv import contexte_rendu as rendu
    return rendu(modele, cv, ordre_structure)


# =============================================================================
# 6. CV D'EXEMPLE   (mêmes noms d'attributs qu'un vrai CV et un vrai profil)
#    niveau : "debutant" (1 page légère), "confirme" (1 page pleine), "senior" (2 pages et plus)
# =============================================================================
NIVEAUX_EXEMPLE = [("debutant", "Débutant"), ("confirme", "Confirmé"), ("senior", "Senior")]
_NIVEAUX_COMP = {1: "Débutant", 2: "Intermédiaire", 3: "Avancé", 4: "Expert"}
_NIVEAUX_LANGUE = {"maternelle": "Langue maternelle", "C2": "C2 — Maîtrise", "C1": "C1 — Avancé",
                   "B2": "B2 — Intermédiaire avancé", "B1": "B1 — Intermédiaire", "A2": "A2 — Élémentaire"}


def _liste(*elements):
    """Imite un gestionnaire Django : {{ profil.langues.all }} dans le template."""
    return N(all=list(elements))


def _d(annee, mois=1):
    return dt.date(annee, mois, 1)


def _exp(poste, entreprise, lieu, debut, fin, missions, realisations=()):
    return N(poste=poste, entreprise=entreprise, date_debut=debut, date_fin=fin, en_cours=fin is None,
             affiche={"poste": poste, "lieu": lieu, "missions": missions},
             realisations_affichees=[N(texte=t, affiche={"texte": t}) for t in realisations])


def _comp(nom, niveau, categorie="technique"):
    libelles = {"technique": "Technique", "outil": "Outils et logiciels", "comportementale": "Savoir-être"}
    return N(nom=nom, niveau=niveau, categorie=categorie, get_categorie_display=libelles[categorie],
             affiche={"nom": nom}, get_niveau_display=_NIVEAUX_COMP[niveau])


def _form(diplome, etablissement, debut, fin, mention="", lieu="", description=""):
    return N(diplome=diplome, etablissement=etablissement, date_debut=debut, date_fin=fin, en_cours=fin is None,
             affiche={"diplome": diplome, "mention": mention, "lieu": lieu, "description": description})


def _langue(nom, niveau):
    return N(nom=nom, niveau=niveau, get_niveau_display=_NIVEAUX_LANGUE[niveau])


def _certif(intitule, organisme, date):
    return N(intitule=intitule, organisme=organisme, date_obtention=date, affiche={"intitule": intitule})


def _projet(nom, role, description, debut=None, fin=None):
    return N(nom=nom, role=role, date_debut=debut, date_fin=fin,
             affiche={"nom": nom, "role": role, "description": description}, realisations_affichees=[])


def _sections(*elements):
    """(type, titre, colonne[, section personnalisée]) -> objets comme SectionCV."""
    return [N(type=e[0], titre_affiche=e[1], colonne=e[2], section_personnalisee=e[3] if len(e) > 3 else None)
            for e in elements]


def cv_exemple(modele, niveau="confirme"):
    """CV et profil fictifs pour l'aperçu. modele : ModeleCV enregistré ou non."""
    utilisateur = N(first_name="Aïcha", last_name="Ngo Bassa", username="aicha",
                    email="aicha.ngo@exemple.cm", get_full_name="Aïcha Ngo Bassa")
    vide = _liste()
    profil = N(utilisateur=utilisateur, photo=None, telephone="+237 6 99 00 00 00", email_public="",
               ville="Yaoundé", pays="Cameroun", linkedin="https://www.linkedin.com/in/aicha-ngo",
               site_web="", langues=vide, distinctions=vide, publications=vide, benevolats=vide,
               centres_interet=vide, references=vide)
    cv = N(langue="fr", titre_interne="Exemple", modele=modele, taille_page="a4", densite="normale",
           taille_texte=None, afficher_photo=True, afficher_coordonnees=True, afficher_niveaux=True,
           couleur_finale=modele.couleur_defaut, couleur_secondaire_finale=modele.couleur_secondaire_defaut,
           police_titres_finale=modele.police_titres_defaut, police_texte_finale=modele.police_texte_defaut,
           experiences_affichees=[], formations_affichees=[], competences_affichees=[],
           certifications_affichees=[], projets_affiches=[])

    if niveau == "debutant":
        cv.titre_final = "Assistante administrative, en recherche d'un premier emploi"
        cv.resume_final = ("Diplômée en gestion, rigoureuse et à l'aise avec les outils bureautiques. "
                           "Six mois de stage dans une ONG, où j'ai repris le classement de 1 200 dossiers.")
        cv.experiences_affichees = [
            _exp("Stagiaire administrative", "ONG Santé Plus", "Bertoua", _d(2024, 2), _d(2024, 7),
                 "Accueil, classement et suivi des dossiers des bénéficiaires.",
                 ["1 200 dossiers reclassés et numérisés", "Tableau de suivi des stocks créé sur Excel"]),
        ]
        cv.formations_affichees = [
            _form("Licence en gestion des entreprises", "Université de Douala", _d(2021, 10), _d(2024, 7), "Assez bien"),
            _form("Baccalauréat série G2", "Lycée de New Bell", _d(2018, 9), _d(2021, 7)),
        ]
        cv.projets_affiches = [_projet("Mémoire de fin d'études", "Autrice",
                                       "Étude de la gestion des stocks dans trois pharmacies de Douala.")]
        cv.competences_affichees = [_comp("Excel", 3, "outil"), _comp("Word", 4, "outil"),
                                    _comp("Classement et archivage", 3), _comp("Accueil", 3, "comportementale")]
        profil.langues = _liste(_langue("Français", "maternelle"), _langue("Anglais", "B1"))
        profil.centres_interet = _liste(N(nom="Lecture"), N(nom="Basket-ball"), N(nom="Chorale"))
        profil.benevolats = _liste(N(role="Trésorière", organisation="Club de lecture du campus", cause="Éducation",
                                     date_debut=_d(2022, 9), date_fin=None, en_cours=True,
                                     description="Gestion du budget annuel et des cotisations."))
        cv.sections_visibles = _sections(
            ("a_propos", "Profil", "principale"), ("formations", "Formation", "principale"),
            ("experiences", "Expérience", "principale"), ("projets", "Projets", "principale"),
            ("benevolats", "Engagement associatif", "principale"),
            ("competences", "Compétences", "laterale"), ("langues", "Langues", "laterale"),
            ("centres_interet", "Centres d'intérêt", "laterale"))
        return cv, profil

    # --- Confirmé (base commune au senior) ---
    cv.titre_final = "Chargée de suivi-évaluation"
    cv.resume_final = ("Six ans en suivi-évaluation humanitaire. J'ai réduit de 40 % le temps de saisie "
                       "d'une ONG grâce à la collecte mobile et formé 25 enquêteurs sur quatre districts.")
    cv.experiences_affichees = [
        _exp("Chargée MEAL", "ONG Santé Plus", "Bertoua", _d(2022, 1), None,
             "Conception du système de collecte mobile pour quatre districts.",
             ["Temps de saisie réduit de 40 %", "25 enquêteurs formés à KoboToolbox"]),
        _exp("Assistante suivi-évaluation", "PNUD", "Yaoundé", _d(2019, 3), _d(2021, 12),
             "Suivi de 32 indicateurs sur 4 projets financés par l'Union européenne.",
             ["Rapports trimestriels livrés à temps pendant 3 ans"]),
    ]
    cv.formations_affichees = [
        _form("Master en statistique appliquée", "Université de Yaoundé II", _d(2016, 9), _d(2018, 7), "Bien"),
    ]
    cv.competences_affichees = [
        _comp("KoboToolbox", 4, "outil"), _comp("Power BI", 3, "outil"), _comp("DHIS2", 2, "outil"),
        _comp("Cadre logique", 3), _comp("Analyse statistique", 3), _comp("Animation d'ateliers", 3, "comportementale"),
    ]
    cv.certifications_affichees = [_certif("KoboToolbox avancé", "KoboToolbox", _d(2023, 4))]
    profil.langues = _liste(_langue("Français", "maternelle"), _langue("Anglais", "B2"))
    cv.sections_visibles = _sections(
        ("a_propos", "Profil", "principale"), ("experiences", "Expérience professionnelle", "principale"),
        ("formations", "Formation", "principale"), ("competences", "Compétences", "laterale"),
        ("langues", "Langues", "laterale"), ("certifications", "Certifications", "laterale"))
    if niveau != "senior":
        return cv, profil

    # --- Senior : toutes les sections, plusieurs pages ---
    cv.titre_final = "Responsable suivi-évaluation et gestion des connaissances"
    cv.resume_final = ("Douze ans en suivi-évaluation dans l'humanitaire et le développement, dont cinq à la tête "
                       "d'équipes régionales. J'ai conçu des systèmes de collecte utilisés par plus de 300 agents, "
                       "piloté des évaluations finales pour l'Union européenne et l'USAID, et formé plus de 400 "
                       "personnes. Je cherche à diriger une unité MEAL à l'échelle d'un pays.")
    cv.experiences_affichees = [
        _exp("Responsable MEAL régionale", "International Rescue Committee", "Maroua", _d(2021, 6), None,
             "Direction d'une équipe de 14 personnes sur trois régions. Définition de la stratégie de suivi, "
             "des outils et des procédures de redevabilité envers les populations.",
             ["Système de plaintes et retours traité en 72 h au lieu de 3 semaines",
              "Budget MEAL de 420 000 USD géré sans écart à l'audit",
              "Taux de complétude des données passé de 61 % à 96 %",
              "Six évaluations externes coordonnées, dont deux finales UE"]),
        _exp("Chargée MEAL senior", "ONG Santé Plus", "Bertoua", _d(2018, 1), _d(2021, 5),
             "Conception du système de collecte mobile pour quatre districts sanitaires et appui aux partenaires.",
             ["Temps de saisie réduit de 40 %", "25 enquêteurs formés à KoboToolbox",
              "Tableau de bord Power BI partagé avec le ministère de la Santé"]),
        _exp("Assistante suivi-évaluation", "PNUD", "Yaoundé", _d(2015, 3), _d(2017, 12),
             "Suivi de 32 indicateurs sur 4 projets financés par l'Union européenne.",
             ["Rapports trimestriels livrés à temps pendant 3 ans"]),
        _exp("Enquêtrice puis superviseure", "Institut national de la statistique", "Douala", _d(2012, 9), _d(2015, 2),
             "Collecte et supervision pour l'enquête démographique et de santé.",
             ["Équipe de 12 enquêteurs supervisée sur 18 mois"]),
        _exp("Consultante indépendante", "Missions courtes", "Cameroun, Tchad", _d(2017, 1), _d(2017, 12),
             "Évaluations de mi-parcours pour trois ONG locales."),
    ]
    cv.formations_affichees = [
        _form("Master en statistique appliquée", "Université de Yaoundé II", _d(2010, 9), _d(2012, 7), "Bien",
              description="Mémoire : mesure de la pauvreté multidimensionnelle dans l'Extrême-Nord."),
        _form("Licence en mathématiques", "Université de Dschang", _d(2007, 9), _d(2010, 7)),
        _form("Certificat en gestion de projet", "Institut africain de management", _d(2019, 1), _d(2019, 6)),
    ]
    cv.competences_affichees = [
        _comp("KoboToolbox", 4, "outil"), _comp("ODK", 4, "outil"), _comp("Power BI", 4, "outil"),
        _comp("Stata", 3, "outil"), _comp("R", 2, "outil"), _comp("DHIS2", 3, "outil"),
        _comp("Cadre logique et théorie du changement", 4), _comp("Évaluation d'impact", 3),
        _comp("Redevabilité (AAP)", 4), _comp("Échantillonnage", 3),
        _comp("Management d'équipe", 4, "comportementale"), _comp("Animation d'ateliers", 4, "comportementale"),
    ]
    cv.certifications_affichees = [
        _certif("KoboToolbox avancé", "KoboToolbox", _d(2023, 4)),
        _certif("PMD Pro", "PM4NGOs", _d(2020, 11)),
        _certif("Évaluation de programmes", "CLEAR Afrique francophone", _d(2019, 6)),
    ]
    cv.projets_affiches = [
        _projet("Plateforme régionale de données humanitaires", "Cheffe de projet",
                "Base commune à 9 partenaires pour suivre 120 000 bénéficiaires.", _d(2022, 3), _d(2023, 9)),
    ]
    profil.langues = _liste(_langue("Français", "maternelle"), _langue("Anglais", "C1"),
                            _langue("Fulfulde", "B1"), _langue("Arabe tchadien", "A2"))
    profil.distinctions = _liste(N(titre="Prix de l'innovation humanitaire", decernee_par="Réseau MEAL Afrique",
                                   date=_d(2023, 11), description="Pour le système de plaintes traité en 72 h."))
    profil.publications = _liste(
        N(titre="Collecte mobile en zone de crise : leçons de l'Extrême-Nord", editeur="Revue africaine d'évaluation",
          date=_d(2022, 5), get_type_display="Article", lien=""),
        N(titre="Redevabilité envers les populations : un guide pratique", editeur="Forum humanitaire de Dakar",
          date=_d(2023, 2), get_type_display="Conférence / intervention", lien=""))
    profil.benevolats = _liste(N(role="Mentore", organisation="Femmes et Statistique", cause="Éducation",
                                 date_debut=_d(2019, 1), date_fin=None, en_cours=True,
                                 description="Accompagnement de 12 étudiantes en statistique."))
    profil.centres_interet = _liste(N(nom="Photographie"), N(nom="Course à pied"), N(nom="Cuisine camerounaise"))
    profil.references = _liste(
        N(nom_complet="Dr Paul Mbarga", poste="Directeur pays", entreprise="International Rescue Committee",
          email="p.mbarga@exemple.org", telephone="+237 6 77 00 00 00", relation="Responsable direct", visible=True),
        N(nom_complet="Mme Fatou Diallo", poste="Cheffe de programme", entreprise="PNUD",
          email="", telephone="", relation="Ancienne responsable", visible=False))
    terrain = N(titre="Missions terrain", elements=_liste(
        N(titre="Évaluation finale, projet nutrition", sous_titre="Union européenne, Extrême-Nord",
          date_debut=_d(2023, 3), date_fin=_d(2023, 5), description="Équipe de 20 enquêteurs, 2 400 ménages.", lien=""),
        N(titre="Enquête de base, programme eau et assainissement", sous_titre="USAID, Adamaoua",
          date_debut=_d(2021, 10), date_fin=_d(2021, 12), description="", lien="")))
    cv.sections_visibles = _sections(
        ("a_propos", "Profil", "principale"), ("experiences", "Expérience professionnelle", "principale"),
        ("projets", "Projets marquants", "principale"), ("personnalisee", "Missions terrain", "principale", terrain),
        ("formations", "Formation", "principale"), ("publications", "Publications", "principale"),
        ("benevolats", "Bénévolat", "principale"), ("references", "Références", "principale"),
        ("competences", "Compétences", "laterale"), ("langues", "Langues", "laterale"),
        ("certifications", "Certifications", "laterale"), ("distinctions", "Distinctions", "laterale"),
        ("centres_interet", "Centres d'intérêt", "laterale"))
    return cv, profil
