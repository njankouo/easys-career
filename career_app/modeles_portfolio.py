"""Catalogue des modèles de portfolio, par secteur d'activité.

Une FAMILLE est une structure de page (ce qui passe en premier, comment les projets s'affichent,
où se trouvent l'identité et le contact). Un MODÈLE est une famille adaptée à un métier :
palette, polices, ordre des sections, vocabulaire (« Chantiers réalisés », « Dossiers traités »…)
et exemples d'accroche.

Le modèle choisi est gardé dans Portfolio.options["modele"] ; ses couleurs et polices sont
recopiées dans les champs du portfolio, que l'utilisateur peut ensuite retoucher.
"""

# ---------------------------------------------------------------------------
# Familles : structure, fond, encre, polices par défaut
# ---------------------------------------------------------------------------
FAMILLES = {
    "dossier": {
        "nom": "Dossier", "idee": "Identité fixe à gauche, études de cas détaillées à droite.",
        "pour": "Conseil, ONG, gestion de projet",
        "fond": "#F2F4F3", "surface": "#FFFFFF", "encre": "#15262B", "doux": "#56666B", "trait": "#DCE2E0",
        "titres": "Source Serif 4", "texte": "IBM Plex Sans",
        "ordre": ["a_propos", "projets", "experiences", "competences", "temoignages", "services", "formations",
                  "certifications", "publications", "langues", "distinctions", "benevolats", "references", "contact"],
    },
    "vitrine": {
        "nom": "Vitrine", "idee": "Les images d'abord : mosaïque plein écran, texte réduit au nécessaire.",
        "pour": "Design, photo, architecture, mode",
        "fond": "#FFFFFF", "surface": "#F1F0EE", "encre": "#161514", "doux": "#6B6864", "trait": "#E6E4E0",
        "titres": "Bricolage Grotesque", "texte": "Figtree",
        "ordre": ["projets", "a_propos", "services", "temoignages", "experiences", "competences", "distinctions",
                  "formations", "contact"],
    },
    "code": {
        "nom": "Code", "idee": "Projets présentés comme des dépôts, pile technique et années de pratique.",
        "pour": "Développement, data, cybersécurité",
        "fond": "#F6F7F9", "surface": "#FFFFFF", "encre": "#1B2333", "doux": "#5D6678", "trait": "#DFE3EA",
        "titres": "Manrope", "texte": "Manrope", "mono": "JetBrains Mono",
        "ordre": ["a_propos", "competences", "projets", "experiences", "certifications", "formations",
                  "publications", "temoignages", "langues", "contact"],
    },
    "academique": {
        "nom": "Académique", "idee": "Texte long et lisible, publications et enseignements en avant.",
        "pour": "Enseignement, recherche, journalisme",
        "fond": "#FFFFFF", "surface": "#F5F6F8", "encre": "#1F2430", "doux": "#5E6472", "trait": "#E2E4E9",
        "titres": "Newsreader", "texte": "Source Sans 3",
        "ordre": ["a_propos", "publications", "experiences", "formations", "projets", "distinctions",
                  "certifications", "competences", "langues", "references", "contact"],
    },
    "atelier": {
        "nom": "Atelier", "idee": "Photos des réalisations, services et tarifs, WhatsApp toujours à portée.",
        "pour": "Artisanat, BTP, beauté, mécanique",
        "fond": "#ECECE8", "surface": "#FFFFFF", "encre": "#1E1E1C", "doux": "#5C5C57", "trait": "#D6D6D0",
        "titres": "Barlow Condensed", "texte": "Barlow",
        "ordre": ["projets", "services", "temoignages", "a_propos", "experiences", "certifications",
                  "competences", "formations", "contact"],
    },
    "cabinet": {
        "nom": "Cabinet", "idee": "La confiance d'abord : titres, années, références, ton sobre.",
        "pour": "Juridique, finance, RH, administration",
        "fond": "#FFFFFF", "surface": "#F4F5F7", "encre": "#13202F", "doux": "#5A6575", "trait": "#E1E4E9",
        "titres": "Libre Caslon Text", "texte": "Public Sans",
        "ordre": ["a_propos", "services", "experiences", "projets", "certifications", "formations",
                  "competences", "temoignages", "publications", "langues", "references", "contact"],
    },
    "scene": {
        "nom": "Scène", "idee": "Typographie d'affiche, vidéo et grands formats.",
        "pour": "Musique, spectacle, événementiel, sport",
        "fond": "#FFFFFF", "surface": "#F2F2F2", "encre": "#141414", "doux": "#5E5E5E", "trait": "#E3E3E3",
        "titres": "Anton", "texte": "DM Sans",
        "ordre": ["projets", "a_propos", "distinctions", "services", "temoignages", "experiences",
                  "competences", "formations", "contact"],
    },
    "impact": {
        "nom": "Impact", "idee": "Les chiffres d'abord : résultats, clients, avis.",
        "pour": "Vente, marketing, entrepreneuriat",
        "fond": "#FFFFFF", "surface": "#F3F5F8", "encre": "#121826", "doux": "#586174", "trait": "#E2E6EE",
        "titres": "Sora", "texte": "Sora",
        "ordre": ["experiences", "projets", "temoignages", "competences", "services", "a_propos", "formations",
                  "certifications", "langues", "contact"],
    },
    "soin": {
        "nom": "Soin", "idee": "Chaleureux et humain : valeurs, engagement, relation.",
        "pour": "Santé, social, éducation, premier emploi",
        "fond": "#F4F8F6", "surface": "#FFFFFF", "encre": "#1C2B27", "doux": "#58685F", "trait": "#DCE7E1",
        "titres": "Lexend", "texte": "Lexend",
        "ordre": ["a_propos", "experiences", "benevolats", "competences", "formations", "certifications",
                  "projets", "temoignages", "langues", "centres_interet", "contact"],
    },
    "terrain": {
        "nom": "Terrain", "idee": "Missions sur le terrain, lieux, sécurité et certifications.",
        "pour": "Agriculture, environnement, logistique, industrie",
        "fond": "#F0F0EA", "surface": "#FFFFFF", "encre": "#22261E", "doux": "#5D6356", "trait": "#DADBD1",
        "titres": "Roboto Slab", "texte": "Roboto",
        "ordre": ["a_propos", "experiences", "projets", "certifications", "competences", "formations",
                  "temoignages", "langues", "contact"],
    },
}

SOMBRE = {"fond": "#121619", "surface": "#1B2125", "encre": "#ECEFF1", "doux": "#A3ADB3", "trait": "#2C343A"}


def _m(slug, nom, secteur, famille, p, s, accroche, libelles=None, titres=None, texte=None, mode="clair",
       ordre=None, conseil=""):
    return {"slug": slug, "nom": nom, "secteur": secteur, "famille": famille, "principale": p, "secondaire": s,
            "accroche": accroche, "libelles": libelles or {}, "titres": titres, "texte": texte, "mode": mode,
            "ordre": ordre, "conseil": conseil}


# ---------------------------------------------------------------------------
# Modèles par secteur
# ---------------------------------------------------------------------------
MODELES = [
    # Développement, ONG, conseil
    _m("mission", "Mission", "ONG et développement", "dossier", "#1E4D5C", "#D9A441",
       "Je conçois et pilote des projets qui améliorent l'accès aux services de base.",
       {"projets": "Projets menés", "experiences": "Parcours", "competences": "Savoir-faire"},
       conseil="Mettez en avant les bailleurs, les bénéficiaires touchés et les zones d'intervention."),
    _m("indicateur", "Indicateur", "Suivi-évaluation et données", "dossier", "#24305E", "#E07A5F",
       "Je transforme des données de terrain en décisions, à temps pour corriger le tir.",
       {"projets": "Études de cas", "competences": "Méthodes et outils"},
       conseil="Chaque étude de cas gagne à montrer un indicateur avant / après."),
    _m("strategie", "Stratège", "Conseil et management", "dossier", "#1F3B2D", "#B8A36A",
       "J'aide les organisations à clarifier leur stratégie et à la mettre en œuvre.",
       {"projets": "Missions de conseil", "services": "Offres d'accompagnement"},
       titres="Libre Caslon Text", texte="Public Sans"),
    _m("jalon", "Jalon", "Gestion de projet", "dossier", "#3A2F5B", "#E9B44C",
       "Je livre des projets complexes dans les délais, avec des équipes qui restent motivées.",
       {"projets": "Projets livrés", "certifications": "Certifications (PMP, Prince2…)"}),

    # Créatifs
    _m("galerie", "Galerie", "Design graphique et illustration", "vitrine", "#E4572E", "#2E2B26",
       "Identités visuelles, affiches et éditions pour des marques qui veulent être reconnues.",
       {"projets": "Travaux", "a_propos": "Studio"}),
    _m("chambre-noire", "Chambre noire", "Photographie et vidéo", "vitrine", "#E8E2D0", "#C49A55",
       "Photographe : reportages, portraits et événements, du Cameroun au reste du continent.",
       {"projets": "Séries", "services": "Prestations"}, mode="sombre",
       titres="Fraunces", texte="Inter"),
    _m("plan", "Plan", "Architecture et décoration", "vitrine", "#2F3B45", "#C7A27C",
       "Des espaces pensés pour le climat, le budget et la façon dont on y vit.",
       {"projets": "Réalisations", "services": "Missions"}, titres="Space Grotesk", texte="Work Sans"),
    _m("podium", "Podium", "Mode et stylisme", "vitrine", "#8C1C3A", "#E3B5A4",
       "Créatrice de mode : des collections qui mêlent tissus africains et coupes contemporaines.",
       {"projets": "Collections", "services": "Sur mesure"}, titres="Playfair Display", texte="Outfit"),
    _m("saveurs", "Saveurs", "Hôtellerie et restauration", "vitrine", "#6A040F", "#FFBA08",
       "Chef cuisinier : une cuisine du terroir camerounais, servie avec précision.",
       {"projets": "Réalisations", "services": "Prestations traiteur", "experiences": "Maisons"}),

    # Numérique
    _m("commit", "Commit", "Développement web et mobile", "code", "#2563EB", "#F59E0B",
       "Je développe des applications web et mobiles rapides, même sur une connexion 3G.",
       {"projets": "Projets", "competences": "Pile technique"}),
    _m("requete", "Requête", "Data et intelligence artificielle", "code", "#0E7490", "#9333EA",
       "Je construis des modèles et des tableaux de bord qui répondent à de vraies questions.",
       {"projets": "Analyses et modèles", "competences": "Outils et méthodes"}),
    _m("pare-feu", "Pare-feu", "Cybersécurité et réseaux", "code", "#38BDF8", "#F43F5E",
       "Je sécurise les systèmes d'information des banques, opérateurs et administrations.",
       {"projets": "Missions", "certifications": "Certifications"}, mode="sombre"),

    # Savoir
    _m("tableau", "Tableau", "Enseignement et formation", "academique", "#1D4E89", "#F2A541",
       "Formateur : j'aide adultes et jeunes à apprendre des compétences qui servent tout de suite.",
       {"projets": "Programmes et cours", "experiences": "Enseignements"}),
    _m("these", "Thèse", "Recherche et université", "academique", "#2B2D42", "#8D99AE",
       "Chercheuse en santé publique : épidémiologie des maladies infectieuses en Afrique centrale.",
       {"projets": "Projets de recherche", "publications": "Publications", "distinctions": "Prix et bourses"}),
    _m("une", "La une", "Journalisme et rédaction", "academique", "#22223B", "#C9184A",
       "Journaliste : enquêtes, reportages et portraits qui donnent la parole au terrain.",
       {"projets": "Articles et reportages", "publications": "Publications"}, titres="Playfair Display"),

    # Métiers manuels
    _m("chantier", "Chantier", "BTP et bâtiment", "atelier", "#1E1E1C", "#F2B705",
       "Maçonnerie, béton armé et finitions : des ouvrages solides, livrés à la date promise.",
       {"projets": "Chantiers réalisés", "services": "Travaux proposés", "temoignages": "Avis de clients"}),
    _m("fil-dor", "Fil d'or", "Couture et confection", "atelier", "#5B2A86", "#E9C46A",
       "Couturière : tenues de cérémonie et prêt-à-porter sur mesure, finitions soignées.",
       {"projets": "Mes créations", "services": "Tarifs", "temoignages": "Elles m'ont fait confiance"},
       titres="Playfair Display", texte="Barlow"),
    _m("salon", "Salon", "Beauté et coiffure", "atelier", "#9D4B6E", "#F1C6B3",
       "Coiffure, tresses et soins : à domicile ou au salon, sur rendez-vous.",
       {"projets": "Réalisations", "services": "Prestations et tarifs", "temoignages": "Avis"}),
    _m("etabli", "Établi", "Mécanique, électricité et froid", "atelier", "#1F4E79", "#F28C28",
       "Électricien bâtiment et froid : installation, dépannage et maintenance, intervention rapide.",
       {"projets": "Interventions", "services": "Services", "certifications": "Habilitations"}),
    _m("copeau", "Copeau", "Menuiserie et ébénisterie", "atelier", "#5C3D2E", "#D9A066",
       "Menuisier ébéniste : meubles et agencements sur mesure en bois massif local.",
       {"projets": "Ouvrages", "services": "Sur commande"}),

    # Confiance
    _m("barreau", "Barreau", "Juridique", "cabinet", "#1C2A39", "#9A7B4F",
       "Juriste en droit des affaires OHADA : contrats, conformité et contentieux.",
       {"projets": "Dossiers traités", "services": "Domaines d'intervention"},
       conseil="Anonymisez les dossiers : décrivez le type d'affaire et l'issue, jamais les parties."),
    _m("bilan", "Bilan", "Finance, comptabilité et audit", "cabinet", "#0F3D3E", "#C9A227",
       "Expert-comptable : des comptes fiables et des conseils qui aident à décider.",
       {"projets": "Missions", "services": "Prestations", "competences": "Référentiels et outils"}),
    _m("patrimoine", "Patrimoine", "Banque et assurance", "cabinet", "#14213D", "#FCA311",
       "Chargé de clientèle : j'accompagne PME et particuliers dans leurs projets de financement.",
       {"projets": "Réalisations", "experiences": "Parcours"}),
    _m("talents", "Talents", "Ressources humaines", "cabinet", "#3D405B", "#81B29A",
       "Je recrute et je fidélise les talents dont les organisations ont besoin.",
       {"projets": "Projets RH", "services": "Accompagnements"}, titres="Lora", texte="Nunito Sans"),
    _m("bureau", "Bureau", "Administration et assistanat", "cabinet", "#2E4057", "#66A182",
       "Assistante de direction : organisation, rigueur et discrétion au service des dirigeants.",
       {"projets": "Réalisations", "competences": "Compétences et logiciels"}),

    # Scène
    _m("concert", "Concert", "Musique et arts du spectacle", "scene", "#7B2CBF", "#FFD60A",
       "Chanteuse et autrice-compositrice : afro-soul, scènes et festivals.",
       {"projets": "Œuvres et spectacles", "distinctions": "Prix et festivals", "services": "Booking"},
       mode="sombre"),
    _m("affiche", "Affiche", "Événementiel et communication", "scene", "#E63946", "#1D3557",
       "J'organise des événements dont on parle encore le lendemain.",
       {"projets": "Événements", "services": "Prestations"}, titres="Unbounded", texte="DM Sans"),
    _m("arene", "Arène", "Sport et coaching", "scene", "#0B6E4F", "#F4D35E",
       "Coach sportif : programmes de remise en forme et préparation physique d'athlètes.",
       {"projets": "Programmes", "distinctions": "Palmarès", "services": "Coaching"}),

    # Résultats
    _m("objectif", "Objectif", "Commercial et vente", "impact", "#1E40AF", "#10B981",
       "J'ouvre de nouveaux marchés et je dépasse mes objectifs, trimestre après trimestre.",
       {"experiences": "Résultats par poste", "projets": "Succès commerciaux"}),
    _m("campagne", "Campagne", "Marketing digital", "impact", "#C2185B", "#FFB300",
       "Des campagnes digitales qui transforment l'audience en clients.",
       {"projets": "Campagnes", "competences": "Leviers et outils"}),
    _m("lancement", "Lancement", "Entrepreneuriat et startups", "impact", "#0F4C5C", "#E36414",
       "Fondatrice : je crée des produits utiles et les équipes pour les porter.",
       {"projets": "Entreprises et produits", "experiences": "Parcours"}),

    # Humain
    _m("clinique", "Clinique", "Santé et soins", "soin", "#0F766E", "#F59E0B",
       "Infirmière diplômée d'État : soins de qualité et accompagnement attentif des patients.",
       {"experiences": "Expériences de soin", "certifications": "Diplômes et habilitations"}),
    _m("solidaire", "Solidaire", "Social et humanitaire", "soin", "#B23A48", "#F2C14E",
       "Travailleuse sociale : j'accompagne les familles vulnérables vers l'autonomie.",
       {"benevolats": "Engagements", "projets": "Actions menées"}),
    _m("eveil", "Éveil", "Petite enfance et éducation", "soin", "#3A86FF", "#FFBE0B",
       "Éducatrice : des activités qui font grandir les enfants en confiance.",
       {"projets": "Activités et projets", "experiences": "Structures"}),
    _m("envol", "Envol", "Étudiant et premier emploi", "soin", "#4361EE", "#F72585",
       "Jeune diplômé motivé, prêt à apprendre vite et à apporter de l'énergie à votre équipe.",
       {"projets": "Projets d'études et stages", "benevolats": "Engagements associatifs"},
       ordre=["a_propos", "projets", "formations", "experiences", "benevolats", "competences", "langues",
              "certifications", "centres_interet", "temoignages", "contact"],
       conseil="Pas d'expérience ? Montrez vos projets d'études, stages, mémoire et engagements associatifs."),

    # Terrain
    _m("recolte", "Récolte", "Agriculture et agroalimentaire", "terrain", "#386641", "#BC4749",
       "Ingénieur agronome : des rendements meilleurs et des filières qui profitent aux producteurs.",
       {"projets": "Projets agricoles", "experiences": "Missions"}),
    _m("canopee", "Canopée", "Environnement et énergie", "terrain", "#1B4332", "#52B788",
       "Je développe des projets d'énergie solaire et de préservation des forêts.",
       {"projets": "Projets", "certifications": "Certifications et normes"}),
    _m("itineraire", "Itinéraire", "Logistique et transport", "terrain", "#264653", "#E9C46A",
       "Responsable logistique : des chaînes d'approvisionnement fiables, du port au dernier kilomètre.",
       {"projets": "Réalisations", "certifications": "Permis et certifications"}),
    _m("gisement", "Gisement", "Mines, pétrole et industrie", "terrain", "#2B2D42", "#EF8354",
       "Ingénieur HSE : zéro accident est un objectif, pas un slogan.",
       {"projets": "Projets industriels", "certifications": "Certifications HSE"}),
]

PAR_SLUG = {m["slug"]: m for m in MODELES}
SECTEURS = sorted({m["secteur"] for m in MODELES})
DEFAUT = "mission"

# Correspondance avec l'ancien champ « thème » (portfolios créés avant le catalogue)
DEPUIS_THEME = {"clair": "mission", "sombre": "pare-feu", "editorial": "these", "minimal": "bureau",
                "audacieux": "objectif"}

POLICES = sorted({f for fam in FAMILLES.values() for f in (fam["titres"], fam["texte"], fam.get("mono", ""))
                  if f} | {m["titres"] for m in MODELES if m["titres"]} | {m["texte"] for m in MODELES if m["texte"]}
                 | {"Inter", "Fraunces", "DM Sans", "Poppins", "Montserrat", "Lora", "Nunito Sans", "Outfit"})


def modele_de(portfolio, essai=None):
    """Le modèle actif (ou celui qu'on essaie), complété des réglages de sa famille."""
    opts = getattr(portfolio, "options", None) or {}
    slug = essai if essai in PAR_SLUG else opts.get("modele") or DEPUIS_THEME.get(portfolio.theme, DEFAUT)
    m = dict(PAR_SLUG.get(slug, PAR_SLUG[DEFAUT]))
    fam = FAMILLES[m["famille"]]
    mode = opts.get("mode") if not essai and opts.get("mode") in ("clair", "sombre") else m["mode"]
    jetons = {k: fam[k] for k in ("fond", "surface", "encre", "doux", "trait")}
    if mode == "sombre":
        jetons = dict(SOMBRE)
    m.update(jetons=jetons, mode_actif=mode, famille_info=fam, mono=fam.get("mono", ""),
             titres=m["titres"] or fam["titres"], texte=m["texte"] or fam["texte"],
             ordre=m["ordre"] or fam["ordre"])
    if essai:                                           # l'essai montre les couleurs du modèle
        m["essai"] = True
    return m


def catalogue():
    """Pour la galerie de la page de gestion."""
    sortie = []
    for m in MODELES:
        fam = FAMILLES[m["famille"]]
        jetons = SOMBRE if m["mode"] == "sombre" else fam
        sortie.append({**m, "famille_nom": fam["nom"], "idee": fam["idee"], "fond": jetons["fond"],
                       "encre": jetons["encre"], "surface": jetons["surface"],
                       "police_titres": m["titres"] or fam["titres"], "police_texte": m["texte"] or fam["texte"]})
    return sortie
