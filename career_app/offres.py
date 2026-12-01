"""
Adapter un CV à une offre d'emploi.

    analyser(candidature, cv)   score d'adéquation, mots-clés présents ou absents, exigences couvertes, conseils
    adapter(analyse)            nouvelle version du CV, réordonnée et réécrite pour cette offre
    traduire(cv)                version anglaise du CV (termes métier conservés)
    recruteur(analyse)          ce qu'un recruteur retient en 7 secondes
    entretien(analyse)          questions probables et réponses au format STAR

Tout marche sans IA (règles et vocabulaire métier). Avec ANTHROPIC_API_KEY, Claude affine
l'analyse et rédige les textes ; il n'invente jamais d'employeur, de diplôme ni de chiffre.
"""
import json
import logging
import re
import unicodedata
from datetime import date

from django.conf import settings
from django.db import transaction

journal = logging.getLogger(__name__)


class IAIndisponible(Exception):
    """L'action demande l'assistant IA (clé absente ou service injoignable)."""


# ---------------------------------------------------------------------------
# Outils texte
# ---------------------------------------------------------------------------
def plat(texte):
    texte = unicodedata.normalize("NFD", texte or "").encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", texte.lower()).strip()


def _contient(texte_plat, terme):
    t = plat(terme)
    if not t:
        return False
    return re.search(r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])", texte_plat) is not None


# Vocabulaire métier courant des offres en Afrique francophone (ONG, administration, entreprises)
VOCABULAIRE = [
    # Suivi-évaluation, humanitaire, développement
    "suivi-évaluation", "suivi et évaluation", "M&E", "MEAL", "redevabilité", "cadre logique", "logframe", "théorie du changement",
    "indicateurs", "baseline", "enquête de base", "évaluation finale", "évaluation à mi-parcours", "collecte de données",
    "KoboToolbox", "Kobo", "ODK", "SurveyCTO", "CommCare", "DHIS2", "ActivityInfo", "gestion de l'information",
    "WASH", "eau hygiène assainissement", "sécurité alimentaire", "nutrition", "protection", "VBG", "santé communautaire",
    "cash transfer", "transferts monétaires", "AGR", "résilience", "relèvement précoce", "humanitaire", "développement",
    "redevabilité envers les populations", "mécanisme de plaintes", "PSEA", "safeguarding", "genre", "inclusion",
    # Données et outils
    "Excel", "Excel avancé", "tableaux croisés dynamiques", "Power BI", "Tableau", "SPSS", "Stata", "R", "Python", "SQL",
    "SIG", "QGIS", "ArcGIS", "Access", "Word", "PowerPoint", "Google Workspace", "Microsoft 365", "analyse de données",
    "visualisation", "base de données",
    # Gestion
    "gestion de projet", "gestion de projets", "planification", "budget", "suivi budgétaire", "reporting", "rapports",
    "rédaction de rapports", "gestion d'équipe", "encadrement", "coordination", "partenariats", "plaidoyer",
    "mobilisation de ressources", "rédaction de propositions", "gestion des subventions", "conformité", "audit",
    # Finance, administration, RH, logistique
    "comptabilité", "SYSCOHADA", "OHADA", "fiscalité", "trésorerie", "contrôle de gestion", "SAGE", "SAP", "Odoo",
    "ressources humaines", "paie", "recrutement", "administration", "logistique", "achats", "approvisionnement",
    "gestion des stocks", "chaîne d'approvisionnement", "passation de marchés", "parc automobile",
    # Communication, commercial, télécoms, banque
    "communication", "réseaux sociaux", "marketing", "relation client", "vente", "négociation", "prospection",
    "service client", "crédit", "microfinance", "analyse financière", "risques", "conformité bancaire", "KYC",
    # Technique
    "développement web", "Django", "JavaScript", "React", "Linux", "réseaux", "maintenance", "génie civil", "AutoCAD",
    # Savoir-être et exigences
    "anglais", "français", "bilingue", "permis de conduire", "travail en équipe", "autonomie", "rigueur",
    "sens de l'organisation", "leadership", "communication écrite", "communication orale", "gestion du stress",
    "terrain", "déplacements",
]

MOTS_EXIGENCE = ("maitrise", "maîtrise", "experience", "expérience", "diplome", "diplôme", "connaissance", "capacite",
                 "capacité", "requis", "exige", "exigé", "souhaite", "souhaité", "minimum", "au moins", "aptitude",
                 "compétence", "competence", "niveau", "bac", "licence", "master", "years", "degree", "knowledge",
                 "ability", "required", "proficiency", "fluent", "maitriser", "maîtriser", "avoir", "etre", "être")
MOTS_VIDES = set(plat("""le la les un une des de du d l et ou en au aux a à pour par sur dans avec sans ce cette ces
son sa ses leur leurs est sont être avoir plus moins tres très bonne bon bonnes bons tout toute tous toutes
the and or of to in for with a an on as be at by is are this that""").split())


# ---------------------------------------------------------------------------
# Le CV en texte (ce que lit un logiciel de tri)
# ---------------------------------------------------------------------------
def texte_cv(cv):
    p = cv.profil
    morceaux = [cv.titre_affiche or getattr(p, "titre", ""), cv.resume_affiche or getattr(p, "resume", "")]
    liens = {l.experience_id: l for l in cv.liens_experiences.all()}
    exps = [l.experience for l in cv.liens_experiences.select_related("experience")] or list(p.experiences.all())
    for e in exps:
        l = liens.get(e.pk)
        morceaux += [(l and l.poste) or e.poste, e.entreprise, (l and l.missions) or e.missions]
        morceaux += [r.texte for r in e.realisations.all()]
    for nom in ("competences", "formations", "certifications"):
        choisis = list(getattr(cv, nom).all()) or list(getattr(p, nom).all())
        for o in choisis:
            morceaux += [getattr(o, "nom", ""), getattr(o, "diplome", ""), getattr(o, "domaine", ""),
                         getattr(o, "intitule", ""), getattr(o, "etablissement", "")]
    morceaux += [f"{l.nom} {l.niveau}" for l in p.langues.all()]
    return "\n".join(m for m in morceaux if m)


def annees_experience(profil):
    premiere = profil.experiences.order_by("date_debut").first()
    return max(0, date.today().year - premiere.date_debut.year) if premiere and premiere.date_debut else 0


# ---------------------------------------------------------------------------
# 1. Analyse d'adéquation
# ---------------------------------------------------------------------------
def deviner_poste_entreprise(texte):
    lignes = [l.strip(" :-•*\t") for l in texte.splitlines() if l.strip()]
    poste, entreprise = "", ""
    for l in lignes[:12]:
        m = re.match(r"(?i)(?:poste|intitulé du poste|titre du poste|position|job title)\s*[:\-]\s*(.+)", l)
        if m:
            poste = m.group(1)
        m = re.match(r"(?i)(?:organisation|organisme|entreprise|employeur|structure|société|company|organization)\s*[:\-]\s*(.+)", l)
        if m:
            entreprise = m.group(1)
    if not poste and lignes and len(lignes[0]) <= 90:
        poste = lignes[0]
    if not entreprise:
        m = re.search(r"(?i)\b(?:chez|at|recrute|recrutement)\s*:?\s*([A-Z][\w&'’ .-]{2,60})", texte)
        if m:
            entreprise = m.group(1).strip(" .")
    return poste[:150], entreprise[:150]


def _exigences(texte):
    lignes = []
    for brute in re.split(r"[\n;•]+", texte):
        l = brute.strip(" -*–\t.")
        if 12 <= len(l) <= 260 and any(m in plat(l) for m in map(plat, MOTS_EXIGENCE)):
            lignes.append(l)
    vus, resultat = set(), []
    for l in lignes:
        if plat(l) not in vus:
            vus.add(plat(l))
            resultat.append(l)
    return resultat[:14]


NIVEAUX_DIPLOME = [(5, r"doctorat|phd|doctorate"), (4, r"master|maitrise|mba|bac\s*\+\s*5|ingenieur|dess|dea|msc"),
                   (3, r"licence|bachelor|bac\s*\+\s*3|bsc"), (2, r"bts|dut|hnd|bac\s*\+\s*2"), (1, r"baccalaureat|\bbac\b|gce")]


def _niveau_diplome(texte_plat):
    for niveau, motif in NIVEAUX_DIPLOME:
        if re.search(motif, texte_plat):
            return niveau
    return 0


def analyse_regles(texte_offre, cv):
    offre, contenu = plat(texte_offre), plat(texte_cv(cv))
    profil = cv.profil
    termes = {plat(t): t for t in VOCABULAIRE + [c.nom for c in profil.competences.all()]}
    sigles = set(re.findall(r"\b[A-Z][A-Z0-9&]{1,6}\b", texte_offre)) - {"CV", "NB", "OK", "ET", "OU", "LE", "LA", "DE"}
    trouves = {}
    for cle, terme in termes.items():
        if _contient(offre, terme):
            trouves.setdefault(cle, terme)
    for s in sigles:
        trouves.setdefault(plat(s), s)
    # Un terme inclus dans un plus long déjà trouvé (« Excel » dans « Excel avancé ») ne compte qu'une fois
    cles = sorted(trouves, key=len, reverse=True)
    garder = [c for i, c in enumerate(cles) if not any(c != d and _contient(d, c) for d in cles[:i])]
    mots_cles = [{"terme": trouves[c], "present": _contient(contenu, trouves[c])} for c in sorted(garder)]

    exigences = []
    for e in _exigences(texte_offre):
        mots = [m for m in re.findall(r"[a-z0-9+#]{3,}", plat(e)) if m not in MOTS_VIDES]
        cles_ligne = [m["terme"] for m in mots_cles if _contient(plat(e), m["terme"])]
        presents = [m for m in mots if m in contenu]
        couvert = bool(cles_ligne) and all(_contient(contenu, c) for c in cles_ligne) or (mots and len(presents) / len(mots) >= .6)
        preuve = ", ".join(c for c in cles_ligne if _contient(contenu, c))
        niveau_demande = _niveau_diplome(plat(e))
        if niveau_demande:
            meilleur = max(profil.formations.all(), key=lambda f: _niveau_diplome(plat(f.diplome)), default=None)
            if meilleur and _niveau_diplome(plat(meilleur.diplome)) >= niveau_demande:
                couvert, preuve = True, meilleur.diplome
        m_ans = re.search(r"(\d+)\s*(?:ans|années|years)", plat(e))
        if m_ans:
            demande, a = int(m_ans.group(1)), annees_experience(profil)
            couvert, preuve = a >= demande, f"{a} an{'s' if a > 1 else ''} d'expérience dans votre parcours"
        exigences.append({"texte": e, "couvert": bool(couvert), "preuve": preuve})

    conseils = []
    competences_profil = {plat(c.nom): c.nom for c in profil.competences.all()}
    for m in mots_cles:
        if m["present"]:
            continue
        if plat(m["terme"]) in competences_profil:
            conseils.append(f"« {m['terme']} » est dans votre profil mais pas dans ce CV : cochez-le dans l'éditeur.")
        elif len(conseils) < 8:
            conseils.append(f"Si vous maîtrisez « {m['terme']} », citez-le dans une mission ou vos compétences.")
    if any(not e["couvert"] and re.search(r"\d+\s*(ans|years)", plat(e["texte"])) for e in exigences):
        conseils.append("L'offre demande plus d'années d'expérience : mettez en avant stages, bénévolat et missions de terrain.")
    if _contient(offre, "anglais") or _contient(offre, "english"):
        if not profil.langues.filter(nom__icontains="ngl").exists():
            conseils.append("L'anglais est demandé : ajoutez votre niveau dans Langues, et pensez à la version anglaise du CV.")
    return {"mots_cles": mots_cles, "exigences": exigences, "conseils": conseils[:10], "source": "regles"}


def calculer_score(resultat):
    mk, ex = resultat.get("mots_cles", []), resultat.get("exigences", [])
    part_mk = sum(m["present"] for m in mk) / len(mk) if mk else None
    part_ex = sum(e["couvert"] for e in ex) / len(ex) if ex else None
    if part_mk is None and part_ex is None:
        return 0
    if part_mk is None:
        return round(part_ex * 100)
    if part_ex is None:
        return round(part_mk * 100)
    return round((part_mk * .55 + part_ex * .45) * 100)


def analyser(texte_offre, cv):
    resultat = analyse_regles(texte_offre, cv)
    poste, entreprise = deviner_poste_entreprise(texte_offre)
    if ia_disponible():
        try:
            ia = demander_json(
                "Analyse l'adéquation entre cette offre et ce CV. Réponds avec un objet JSON : "
                '{"poste": "", "entreprise": "", "mots_cles": [{"terme": "", "present": true}], '
                '"exigences": [{"texte": "", "couvert": true, "preuve": ""}], "conseils": [""]}. '
                "mots_cles : 8 à 20 compétences, outils ou qualifications demandés par l'offre ; present = le CV les mentionne. "
                "exigences : les conditions principales de l'offre ; preuve = l'élément du CV qui la couvre, sinon vide. "
                "conseils : 3 à 8 actions concrètes, en commençant par les plus utiles. N'invente rien sur le candidat.",
                f"OFFRE :\n{texte_offre[:6000]}\n\nCV :\n{texte_cv(cv)[:6000]}")
            if ia.get("mots_cles") and ia.get("exigences"):
                resultat = {"mots_cles": ia["mots_cles"][:24], "exigences": ia["exigences"][:16],
                            "conseils": [c for c in ia.get("conseils", []) if c][:10], "source": "ia"}
                poste, entreprise = ia.get("poste") or poste, ia.get("entreprise") or entreprise
        except IAIndisponible:
            pass
    resultat["poste"], resultat["entreprise"] = poste, entreprise
    return calculer_score(resultat), resultat


# ---------------------------------------------------------------------------
# 2. Version adaptée du CV
# ---------------------------------------------------------------------------
def dupliquer_cv(cv, titre):
    """Copie complète d'un CV (réglages, sections, expériences retenues et leurs textes adaptés)."""
    from .models import CV
    m2m = {f.name: list(getattr(cv, f.name).all()) for f in CV._meta.many_to_many if f.remote_field.through._meta.auto_created}
    sections = list(cv.sections.all())
    liens = [(l, list(l.realisations_retenues.all())) for l in cv.liens_experiences.all()]
    liens_projets = [(l, list(l.realisations_retenues.all())) for l in cv.liens_projets.all()] if hasattr(cv, "liens_projets") else []
    copie = CV.objects.get(pk=cv.pk)
    copie.pk = copie.id = None
    copie.titre_interne = titre[:150]
    copie.est_principal = False
    if hasattr(copie, "lien_public"):
        copie.lien_public, copie.est_public = None if CV._meta.get_field("lien_public").null else "", False
    if hasattr(copie, "fichier_pdf"):
        copie.fichier_pdf = ""
    copie.save()
    for nom, objets in m2m.items():
        getattr(copie, nom).set(objets)
    for s in sections:
        s.pk = s.id = None
        s.cv = copie
        s.save()
    for lien, reals in liens + liens_projets:
        lien.pk = lien.id = None
        lien.cv = copie
        lien.save()
        lien.realisations_retenues.set(reals)
    return copie


@transaction.atomic
def adapter(analyse):
    """Crée la version adaptée : expériences pertinentes d'abord, compétences demandées cochées,
    titre et résumé (et missions principales avec l'IA) réécrits pour l'offre."""
    cand, source, res = analyse.candidature, analyse.cv_source, analyse.resultat
    titre = " – ".join(x for x in (cand.poste, cand.entreprise) if x) or "Version adaptée"
    cv = dupliquer_cv(source, titre)
    termes = [m["terme"] for m in res.get("mots_cles", [])]

    # Expériences : les plus proches de l'offre en premier
    liens = list(cv.liens_experiences.select_related("experience"))
    if not liens:
        for i, e in enumerate(cv.profil.experiences.order_by("ordre", "-date_debut")):
            liens.append(cv.liens_experiences.create(experience=e, ordre=i))

    def proximite(lien):
        e = lien.experience
        t = plat(" ".join([lien.poste or e.poste, lien.missions or e.missions or ""] + [r.texte for r in e.realisations.all()]))
        return sum(_contient(t, x) for x in termes)
    for i, lien in enumerate(sorted(liens, key=lambda l: (-proximite(l), l.ordre))):
        lien.ordre = i
        lien.save(update_fields=["ordre"])

    # Compétences demandées et présentes dans le profil : cochées
    if cv.competences.exists():
        for c in cv.profil.competences.all():
            if any(_contient(plat(c.nom), t) or _contient(plat(t), c.nom) for t in termes):
                cv.competences.add(c)

    cv.titre_affiche = cand.poste[:150] if cand.poste else cv.titre_affiche
    if ia_disponible():
        try:
            principaux = sorted(liens, key=lambda l: (-proximite(l), l.ordre))[:3]
            ia = demander_json(
                "Adapte ce CV à l'offre. Réponds avec un objet JSON : "
                '{"titre": "", "resume": "", "missions": [{"id": 0, "texte": ""}]}. '
                "titre : intitulé du CV aligné sur le poste (8 mots max). resume : 350 à 550 caractères, première personne, "
                "reprend les mots-clés de l'offre que le candidat possède vraiment. missions : pour chaque expérience donnée, "
                "3 à 5 lignes séparées par des retours à la ligne, verbes d'action, mots de l'offre quand ils sont vrais. "
                "N'invente ni employeur, ni chiffre : mets [chiffre] à compléter si besoin.",
                f"OFFRE :\n{cand.texte_offre[:5000]}\n\nCV :\n{texte_cv(source)[:5000]}\n\nEXPÉRIENCES À RÉÉCRIRE :\n"
                + "\n".join(f"id={l.pk} : {l.poste or l.experience.poste}, {l.experience.entreprise} : "
                            f"{(l.missions or l.experience.missions or '')[:600]}" for l in principaux))
            cv.titre_affiche = (ia.get("titre") or cv.titre_affiche)[:150]
            cv.resume_affiche = ia.get("resume") or cv.resume_affiche
            textes = {int(m["id"]): m["texte"] for m in ia.get("missions", []) if str(m.get("id", "")).isdigit()}
            for l in principaux:
                if textes.get(l.pk):
                    l.missions = textes[l.pk]
                    l.save(update_fields=["missions"])
        except IAIndisponible:
            pass
    cv.save()
    cand.cv = cv
    cand.save(update_fields=["cv"])
    return cv


# ---------------------------------------------------------------------------
# 3. Version anglaise
# ---------------------------------------------------------------------------
@transaction.atomic
def traduire(cv):
    if not ia_disponible():
        raise IAIndisponible("La version anglaise demande l'assistant IA.")
    p = cv.profil
    liens = list(cv.liens_experiences.select_related("experience"))
    elements = {"titre": cv.titre_affiche or getattr(p, "titre", ""), "resume": cv.resume_affiche or getattr(p, "resume", "")}
    for l in liens:
        elements[f"poste_{l.pk}"] = l.poste or l.experience.poste
        elements[f"missions_{l.pk}"] = l.missions or l.experience.missions or ""
    for s in cv.sections.all():
        if getattr(s, "titre_personnalise", ""):
            elements[f"section_{s.pk}"] = s.titre_personnalise
    ia = demander_json(
        "Traduis ces textes de CV du français vers l'anglais professionnel (anglais international, usage des ONG "
        "et organisations internationales). Garde tels quels les sigles et termes métier (M&E, MEAL, WASH, logframe, "
        "KoboToolbox, DHIS2…), les noms d'organisations et les chiffres. Réponds avec un objet JSON ayant exactement "
        "les mêmes clés que celui reçu.",
        json.dumps({k: v for k, v in elements.items() if v}, ensure_ascii=False))
    copie = dupliquer_cv(cv, f"{cv.titre_interne} (English)")
    copie.langue = "en"
    copie.titre_affiche = (ia.get("titre") or copie.titre_affiche)[:150]
    copie.resume_affiche = ia.get("resume") or copie.resume_affiche
    copie.save()
    nouveaux = {l.experience_id: l for l in copie.liens_experiences.all()}
    for l in liens:
        n = nouveaux.get(l.experience_id)
        if n:
            n.poste = (ia.get(f"poste_{l.pk}") or n.poste)[:150]
            n.missions = ia.get(f"missions_{l.pk}") or n.missions
            n.save(update_fields=["poste", "missions"])
    anciennes = {s.pk: s for s in cv.sections.all()}
    for s_neuve, s_vieille in zip(copie.sections.order_by("ordre", "pk"), cv.sections.order_by("ordre", "pk")):
        t = ia.get(f"section_{s_vieille.pk}")
        if t:
            s_neuve.titre_personnalise = t[:100]
            s_neuve.save(update_fields=["titre_personnalise"])
    return copie


# ---------------------------------------------------------------------------
# 4. Relecture « recruteur en 7 secondes »
# ---------------------------------------------------------------------------
def recruteur(analyse):
    cv, res = analyse.candidature.cv or analyse.cv_source, analyse.resultat
    texte = texte_cv(cv)
    if ia_disponible():
        try:
            ia = demander_json(
                "Tu es un recruteur expérimenté qui lit ce CV en 7 secondes pour cette offre. Réponds avec un objet JSON : "
                '{"impression": "", "retenu": ["", "", ""], "freins": ["", ""], "verdict": "entretien|a_revoir|ecarte", '
                '"conseil": ""}. impression : une phrase. retenu : ce qui saute aux yeux en premier. freins : ce qui ferait '
                "hésiter. conseil : l'action la plus rentable avant d'envoyer. Sois franc et bienveillant.",
                f"OFFRE :\n{analyse.candidature.texte_offre[:4000]}\n\nCV :\n{texte[:5000]}")
            if ia.get("impression"):
                ia["source"] = "ia"
                return ia
        except IAIndisponible:
            pass
    # Sans IA : ce que l'œil attrape vraiment (titre, chiffres, mots-clés, longueur)
    retenu, freins = [], []
    titre = cv.titre_affiche or getattr(cv.profil, "titre", "")
    (retenu if titre else freins).append(f"Titre : « {titre} »" if titre else "Pas de titre clair en haut du CV.")
    chiffres = len(re.findall(r"\d+\s*(%|personnes|enquêteurs|districts|ménages|fcfa|usd|€|k)", plat(texte)))
    (retenu if chiffres >= 2 else freins).append(
        f"{chiffres} résultats chiffrés repérés." if chiffres >= 2 else "Peu de résultats chiffrés : le recruteur ne voit pas d'impact.")
    presents = [m["terme"] for m in res.get("mots_cles", []) if m["present"]][:5]
    manquants = [m["terme"] for m in res.get("mots_cles", []) if not m["present"]][:4]
    if presents:
        retenu.append("Mots de l'offre visibles : " + ", ".join(presents) + ".")
    if manquants:
        freins.append("Absents du CV : " + ", ".join(manquants) + ".")
    resume = cv.resume_affiche or getattr(cv.profil, "resume", "")
    if len(resume) < 120:
        freins.append("Résumé trop court ou absent : c'est la première chose lue après le titre.")
    score = analyse.score
    verdict = "entretien" if score >= 75 else "a_revoir" if score >= 50 else "ecarte"
    return {"impression": {"entretien": "Profil aligné : ce CV donne envie d'appeler.",
                           "a_revoir": "Profil intéressant, mais le lien avec le poste n'est pas assez évident.",
                           "ecarte": "En 7 secondes, le lien avec ce poste n'apparaît pas."}[verdict],
            "retenu": retenu[:3], "freins": freins[:3], "verdict": verdict,
            "conseil": (res.get("conseils") or ["Mettez le titre du poste visé en haut du CV."])[0], "source": "regles"}


# ---------------------------------------------------------------------------
# 5. Préparation à l'entretien (STAR : situation, tâche, action, résultat)
# ---------------------------------------------------------------------------
def entretien(analyse):
    cv, cand, res = analyse.candidature.cv or analyse.cv_source, analyse.candidature, analyse.resultat
    if ia_disponible():
        try:
            ia = demander_json(
                "Prépare ce candidat à l'entretien pour cette offre. Réponds avec un objet JSON : "
                '{"questions": [{"question": "", "pourquoi": "", "star": {"situation": "", "tache": "", "action": "", '
                '"resultat": ""}}], "a_demander": ["", ""]}. 6 à 8 questions probables (motivation, compétences '
                "techniques de l'offre, mise en situation, faiblesse). Pour chaque question, une piste de réponse STAR "
                "construite UNIQUEMENT avec les expériences et réalisations du CV ; [à compléter] si une information manque. "
                "a_demander : 2 ou 3 questions pertinentes à poser au recruteur.",
                f"OFFRE :\n{cand.texte_offre[:4000]}\n\nCV :\n{texte_cv(cv)[:5000]}")
            if ia.get("questions"):
                ia["source"] = "ia"
                return ia
        except IAIndisponible:
            pass
    reals = [(r.texte, r.experience) for e in cv.profil.experiences.order_by("-date_debut")[:4] for r in e.realisations.all()[:2]]
    exps = list(cv.profil.experiences.order_by("-date_debut")[:3])

    def star(i):
        if i < len(reals):
            texte, e = reals[i]
            return {"situation": f"{e.poste} chez {e.entreprise}.", "tache": "[Quel était l'enjeu ou l'objectif ?]",
                    "action": "[Ce que vous avez fait, vous personnellement, étape par étape.]", "resultat": texte}
        e = exps[i % len(exps)] if exps else None
        return {"situation": f"{e.poste} chez {e.entreprise}." if e else "[Une situation professionnelle précise]",
                "tache": "[L'objectif]", "action": "[Vos actions]", "resultat": "[Un résultat chiffré]"}
    questions = [{"question": f"Pourquoi ce poste{' chez ' + cand.entreprise if cand.entreprise else ''} ?",
                  "pourquoi": "Toujours posée : le recruteur vérifie votre motivation et ce que vous savez de la structure.",
                  "star": {"situation": "[Ce qui vous attire dans la mission de la structure]", "tache": "[Le lien avec votre parcours]",
                           "action": "[Ce que vous apporterez dès les premiers mois]", "resultat": "[L'impact visé]"}}]
    pratiques = [x for x in res.get("exigences", [])
                 if not _niveau_diplome(plat(x["texte"])) and not re.search(r"\d+\s*(ans|annees|years)", plat(x["texte"]))]
    for i, e in enumerate([x for x in pratiques if x["couvert"]][:4]):
        questions.append({"question": f"Donnez un exemple concret : {e['texte'][:140]}",
                          "pourquoi": "Exigence de l'offre : on attend une preuve vécue.", "star": star(i)})
    for e in [x for x in pratiques if not x["couvert"]][:2]:
        questions.append({"question": f"Comment comptez-vous répondre à cette exigence : {e['texte'][:140]} ?",
                          "pourquoi": "Point faible probable : préparez une réponse honnête et un plan pour progresser.",
                          "star": {"situation": "[Une expérience proche]", "tache": "[Ce que vous avez appris]",
                                   "action": "[Votre plan : formation, pratique]", "resultat": "[Délai réaliste]"}})
    return {"questions": questions, "a_demander": ["Quels seront les objectifs des trois premiers mois ?",
                                                   "Comment l'équipe est-elle organisée sur le terrain ?"], "source": "regles"}


# ---------------------------------------------------------------------------
# Appel à Claude
# ---------------------------------------------------------------------------
CONSIGNES = ("Tu aides des candidats d'Afrique francophone (ONG, organisations internationales, administration, "
             "entreprises). Écris en français sauf demande contraire, simplement et précisément. Tu n'inventes jamais "
             "d'information sur le candidat. Réponds uniquement avec un objet JSON valide, sans texte autour.")


def ia_disponible():
    return bool(getattr(settings, "ANTHROPIC_API_KEY", ""))


def demander_json(demande, contenu, max_tokens=3000):
    if not ia_disponible():
        raise IAIndisponible("Assistant IA non configuré.")
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
        reponse = client.messages.create(
            model=getattr(settings, "ASSISTANT_IA_MODELE", "claude-haiku-5-5"), max_tokens=max_tokens,
            system=CONSIGNES, messages=[{"role": "user", "content": f"{demande}\n\n{contenu}"}])
        brut = "".join(b.text for b in reponse.content if getattr(b, "type", "") == "text")
        trouve = re.search(r"\{.*\}", brut, re.S)
        return json.loads(trouve.group(0)) if trouve else {}
    except Exception as erreur:
        journal.exception("Assistant IA indisponible")
        raise IAIndisponible(str(erreur))
