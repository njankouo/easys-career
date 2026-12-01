"""
Atelier du CV : thèmes, lecture par les logiciels de tri, contrôles avant envoi.

    THEMES                         couples couleurs + polices accordés, applicables à tout modèle
    analyse_robot(texte, cv)       ce que lit un logiciel de tri, et ce qu'il risque de rater
    contraste(c1, c2)              rapport de contraste WCAG entre deux couleurs
"""
import re

# Chaque thème : couleur principale, accent, police des titres, police du texte.
# Les couples de polices sont choisis pour rester lisibles à 9-11 pt et compatibles avec les logiciels de tri.
THEMES = [
    {"cle": "petrole", "nom": "Pétrole", "humeur": "Sobre, ONG et conseil", "c1": "#123F47", "c2": "#B7791F", "titres": "Work Sans", "texte": "Inter"},
    {"cle": "encre", "nom": "Encre", "humeur": "Classique, banque et droit", "c1": "#1F2A44", "c2": "#8C6D3F", "titres": "Source Serif 4", "texte": "Source Sans 3"},
    {"cle": "baobab", "nom": "Baobab", "humeur": "Chaleureux, terrain et développement", "c1": "#7A3E1D", "c2": "#C9A227", "titres": "Lora", "texte": "Lato"},
    {"cle": "savane", "nom": "Savane", "humeur": "Calme, santé et éducation", "c1": "#2F5D3A", "c2": "#B08D57", "titres": "Merriweather", "texte": "Open Sans"},
    {"cle": "lagune", "nom": "Lagune", "humeur": "Moderne, tech et télécoms", "c1": "#0F4C81", "c2": "#E0A030", "titres": "IBM Plex Sans", "texte": "IBM Plex Sans"},
    {"cle": "indigo", "nom": "Indigo", "humeur": "Institutionnel, ONU et administration", "c1": "#1F2E5C", "c2": "#4A90C2", "titres": "Inter", "texte": "Inter"},
    {"cle": "bissap", "nom": "Bissap", "humeur": "Affirmé, communication et vente", "c1": "#7B1E3A", "c2": "#D98E04", "titres": "Poppins", "texte": "Open Sans"},
    {"cle": "ardoise", "nom": "Ardoise", "humeur": "Neutre, ingénierie et finance", "c1": "#2E3A45", "c2": "#5B8A72", "titres": "Roboto", "texte": "Roboto"},
    {"cle": "kente", "nom": "Kente", "humeur": "Créatif, design et culture", "c1": "#1E5631", "c2": "#E3A21A", "titres": "Fraunces", "texte": "Work Sans"},
    {"cle": "academie", "nom": "Académie", "humeur": "Universitaire, recherche", "c1": "#3B2F2F", "c2": "#8B5E3C", "titres": "EB Garamond", "texte": "Source Serif 4"},
    {"cle": "nuit", "nom": "Nuit", "humeur": "Élégant, direction", "c1": "#1B1B2F", "c2": "#C5A35A", "titres": "Playfair Display", "texte": "Lato"},
    {"cle": "noir", "nom": "Impression", "humeur": "Noir et blanc, idéal à imprimer", "c1": "#1A1A1A", "c2": "#6B6B6B", "titres": "Arial", "texte": "Arial"},
]


def _rvb(hexa):
    h = (hexa or "#000000").lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return (0, 0, 0)


def _luminance(hexa):
    def canal(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, v, b = (canal(c) for c in _rvb(hexa))
    return 0.2126 * r + 0.7152 * v + 0.0722 * b


def contraste(c1, c2="#FFFFFF"):
    a, b = sorted((_luminance(c1), _luminance(c2)), reverse=True)
    return round((a + 0.05) / (b + 0.05), 2)


# ---------------------------------------------------------------------------
# Lecture par les logiciels de tri
# ---------------------------------------------------------------------------
TITRES_ATTENDUS = {
    "Expérience": r"exp[ée]rience|parcours professionnel|experience",
    "Formation": r"formation|[ée]tudes|education|dipl[ôo]me",
    "Compétences": r"comp[ée]tences|skills|savoir-faire",
    "Langues": r"langues|languages",
}


def analyse_robot(texte, cv, pages):
    """Liste de constats (gravité, message) sur le texte extrait du PDF."""
    u, p = cv.profil.utilisateur, cv.profil
    bas = (texte or "").lower()
    constats = []

    def ajout(gravite, message):
        constats.append({"gravite": gravite, "message": message})

    nom = (u.get_full_name() or "").strip()
    debut = bas[:400]
    if nom and nom.lower().split()[0] not in debut:
        ajout("haute", "Votre nom n'apparaît pas au début du texte lu : le logiciel risque de ne pas l'identifier.")
    email = p.email_public or u.email
    if cv.afficher_coordonnees and email and email.lower() not in bas.replace(" ", ""):
        ajout("haute", "Votre e-mail n'est pas lu tel quel : vérifiez qu'il est écrit en texte, et non dans une image.")
    if cv.afficher_coordonnees and p.telephone:
        chiffres = re.sub(r"\D", "", p.telephone)[-8:]
        if chiffres and chiffres not in re.sub(r"\D", "", texte or ""):
            ajout("moyenne", "Votre téléphone n'est pas lu en entier.")
    for libelle, motif in TITRES_ATTENDUS.items():
        if not re.search(motif, bas):
            ajout("moyenne", f"Aucun titre « {libelle} » reconnu : les logiciels classent le contenu grâce à ces titres.")
    if len(texte or "") < 600:
        ajout("haute", "Très peu de texte lisible : le CV est peut-être composé d'images.")
    if re.search(r"[-]", texte or ""):
        ajout("basse", "Des icônes sont lues comme des caractères inconnus. Sans gravité si le texte reste à côté.")
    if pages > 2:
        ajout("moyenne", f"{pages} pages : au-delà de deux, beaucoup de recruteurs ne lisent pas la suite.")
    mots = len(re.findall(r"\w+", texte or ""))
    return {"pages": pages, "mots": mots, "constats": constats,
            "note": max(0, 100 - sum({"haute": 25, "moyenne": 10, "basse": 3}[c["gravite"]] for c in constats))}
