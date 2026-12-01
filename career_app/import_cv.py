"""
Import et correction de CV.

    lire_cv(fichier, texte)          PDF, Word, image (photo, scan) ou texte collé
    texte_de_cv(cv)                  un CV EasyCareer, à faire relire
    analyser(lu)                     audit complet + corrections + données extraites
    importer(imp, choix)             parcours rempli à partir du CV importé (+ CV corrigé)
    corriger_cv(imp, cv, indices)    applique les corrections acceptées à un CV EasyCareer

L'audit vient de Claude quand la clé est configurée ; sinon des règles donnent un audit
plus simple et une extraction partielle (coordonnées, compétences, langues).
"""
import re
import unicodedata
from datetime import date

from django.db import transaction

from . import candidature_ia, offres

CRITERES = [  # (clé, libellé, poids)
    ("contenu", "Contenu et pertinence", 22), ("impact", "Résultats et preuves", 18), ("langue", "Orthographe et style", 16),
    ("structure", "Structure et lisibilité", 14), ("ats", "Lecture par les logiciels de tri", 14),
    ("coordonnees", "Coordonnées et identité", 8), ("marche", "Usages du marché visé", 8),
]
TYPES_CORRECTION = {"orthographe": "Orthographe", "grammaire": "Grammaire", "typographie": "Typographie",
                    "formulation": "Formulation", "impact": "Impact", "coherence": "Cohérence", "mise_en_forme": "Mise en forme"}
NIVEAUX_LANGUE = ["A1", "A2", "B1", "B2", "C1", "C2", "maternelle"]


class CVIllisible(Exception):
    pass


# ---------------------------------------------------------------------------
# 1. Lecture
# ---------------------------------------------------------------------------
def lire_cv(fichier=None, texte=""):
    texte = (texte or "").strip()
    if not fichier:
        if len(texte) < 120:
            raise CVIllisible("Déposez votre CV (PDF, Word ou photo), ou collez son texte complet.")
        return {"texte": texte, "piece": None, "nom": ""}
    if fichier.name.lower().endswith(".doc"):
        raise CVIllisible("Les anciens fichiers Word (.doc) ne sont pas lus. Ouvrez-le et enregistrez-le en .docx ou en PDF.")
    try:
        lu = candidature_ia.lire_offre(fichier, texte)
    except candidature_ia.OffreIllisible as e:
        message = str(e).replace("l'offre", "le CV").replace("l'annonce", "du CV").replace("annonce", "CV")
        raise CVIllisible(message)
    if not lu["piece"] and len(lu["texte"]) < 120:
        raise CVIllisible("Ce fichier ne contient presque pas de texte. Déposez un PDF ou une photo nette du CV.")
    return lu


def texte_de_cv(cv):
    p, u = cv.profil, cv.profil.utilisateur
    tete = [u.get_full_name() or u.username, p.telephone, p.email_public or u.email, getattr(getattr(p, "ville", None), "name", "") or "", p.linkedin]
    return "\n".join(x for x in tete if x) + "\n\n" + offres.texte_cv(cv)


# ---------------------------------------------------------------------------
# 2. Audit
# ---------------------------------------------------------------------------
_T = {"type": "string"}
_L = {"type": "array", "items": {"type": "string"}}
_MOIS = {"type": "string", "description": "AAAA-MM, ou AAAA si le mois est inconnu, vide si absent"}
SCHEMA_AUDIT = {
    "type": "object",
    "properties": {
        "texte": {"type": "string", "description": "Transcription fidèle et complète du CV"},
        "langue_cv": {"type": "string", "enum": ["fr", "en", "autre"]},
        "metier": {"type": "string", "description": "Métier ou poste visé, déduit du CV"},
        "niveau": {"type": "string", "enum": ["etudiant", "debutant", "confirme", "senior", "direction"]},
        "criteres": {"type": "object", "properties": {k: {"type": "object", "properties": {
            "score": {"type": "integer", "minimum": 0, "maximum": 100}, "commentaire": _T}, "required": ["score", "commentaire"]}
            for k, _, _ in CRITERES}, "required": [k for k, _, _ in CRITERES]},
        "points_forts": _L,
        "priorites": {"type": "array", "items": _T, "description": "Les 3 à 5 changements qui feront le plus progresser ce CV, dans l'ordre"},
        "corrections": {"type": "array", "items": {"type": "object", "properties": {
            "section": _T,
            "original": {"type": "string", "description": "Passage EXACT tel qu'il figure dans le CV (copié à l'identique)"},
            "correction": {"type": "string", "description": "Texte de remplacement prêt à l'emploi"},
            "explication": _T,
            "type": {"type": "string", "enum": list(TYPES_CORRECTION)},
            "gravite": {"type": "string", "enum": ["haute", "moyenne", "basse"]}},
            "required": ["section", "original", "correction", "explication", "type", "gravite"]}},
        "sections_manquantes": {"type": "array", "items": {"type": "object", "properties": {"section": _T, "pourquoi": _T}, "required": ["section", "pourquoi"]}},
        "conseils_marche": {"type": "array", "items": _T, "description": "Usages : photo, âge, état civil, longueur, pièces, selon le secteur visé (ONG, ONU, public, privé)"},
        "extraction": {"type": "object", "properties": {
            "identite": {"type": "object", "properties": {"nom": _T, "titre": _T, "email": _T, "telephone": _T, "ville": _T, "pays": _T,
                                                          "linkedin": _T, "site": _T}},
            "resume": _T,
            "experiences": {"type": "array", "items": {"type": "object", "properties": {
                "poste": _T, "organisation": _T, "lieu": _T, "debut": _MOIS, "fin": _MOIS, "en_cours": {"type": "boolean"},
                "contrat": {"type": "string", "enum": ["cdi", "cdd", "freelance", "stage", "alternance", "autre", ""]},
                "missions": _L, "realisations": _L}, "required": ["poste", "organisation"]}},
            "formations": {"type": "array", "items": {"type": "object", "properties": {
                "diplome": _T, "domaine": _T, "etablissement": _T, "lieu": _T, "debut": _MOIS, "fin": _MOIS, "mention": _T},
                "required": ["diplome", "etablissement"]}},
            "competences": {"type": "array", "items": {"type": "object", "properties": {
                "nom": _T, "categorie": {"type": "string", "enum": ["technique", "outil", "comportementale"]}}, "required": ["nom"]}},
            "langues": {"type": "array", "items": {"type": "object", "properties": {
                "nom": _T, "niveau": {"type": "string", "enum": NIVEAUX_LANGUE}}, "required": ["nom"]}},
            "certifications": {"type": "array", "items": {"type": "object", "properties": {
                "intitule": _T, "organisme": _T, "date": _MOIS}, "required": ["intitule"]}},
            "projets": {"type": "array", "items": {"type": "object", "properties": {"nom": _T, "role": _T, "description": _T}, "required": ["nom"]}},
            "benevolat": {"type": "array", "items": {"type": "object", "properties": {
                "organisation": _T, "role": _T, "description": _T, "debut": _MOIS, "fin": _MOIS}, "required": ["organisation", "role"]}},
            "centres_interet": _L,
        }},
        "verdict": _T,
    },
    "required": ["criteres", "points_forts", "priorites", "corrections", "sections_manquantes", "conseils_marche", "extraction", "verdict"],
}


def score_global(criteres):
    total = sum(p for _, _, p in CRITERES)
    return round(sum(int((criteres.get(k) or {}).get("score", 0)) * p for k, _, p in CRITERES) / total)


def analyser(lu, extraire=True):
    """Renvoie (score, resultat). extraire=False pour un CV EasyCareer (les données sont déjà dans le parcours)."""
    if candidature_ia.ia_disponible():
        contenu = []
        if lu.get("piece"):
            p = lu["piece"]
            contenu.append({"type": p["type"], "source": {"type": "base64", "media_type": p["media_type"], "data": p["data"]}})
        contenu.append({"type": "text", "text":
            "Voici un CV. Fais-en l'audit complet comme un recruteur expérimenté d'Afrique francophone (ONG, Nations unies, "
            "administration, banques, télécoms, PME), puis :\n"
            "1. Note chaque critère de 0 à 100, honnêtement, avec une phrase de justification.\n"
            "2. Relève TOUTES les fautes d'orthographe, de grammaire et de typographie, une par une, puis les formulations faibles "
            "(« chargé de », « participation à », listes de tâches sans résultat) : pour chacune, l'extrait EXACT du CV et sa correction "
            "prête à l'emploi. N'invente aucun fait : un chiffre inconnu s'écrit [chiffre].\n"
            "3. Liste les sections manquantes utiles et les usages du marché (photo, âge, état civil, longueur, références).\n"
            + ("4. Extrais toutes les données du CV, fidèlement, pour remplir le profil du candidat (dates au format AAAA-MM).\n" if extraire else
               "4. Laisse « extraction » vide : ces données sont déjà dans le profil.\n")
            + f"\nAujourd'hui : {date.today():%Y-%m-%d}.\n\nTEXTE EXTRAIT (peut être incomplet si une pièce est jointe) :\n{lu.get('texte', '')[:15000]}"})
        try:
            r = candidature_ia.appeler_outil("audit_cv", "Audit, corrections et extraction du CV.", SCHEMA_AUDIT, contenu, max_tokens=12000)
            r["source"] = "ia"
            r["texte"] = (r.get("texte") or lu.get("texte", "")).strip()
            r["corrections"] = [c for c in r.get("corrections", []) if c.get("original") and c.get("correction") and c["original"] != c["correction"]]
            return score_global(r.get("criteres", {})), r
        except offres.IAIndisponible:
            pass
    return _audit_regles(lu.get("texte", ""), extraire)


# ---------------------------------------------------------------------------
# Sans IA : règles
# ---------------------------------------------------------------------------
TITRES = {
    "experiences": r"exp[ée]riences?( professionnelles?)?|parcours professionnel|work experience|experience|employment",
    "formations": r"formations?|[ée]tudes|dipl[ôo]mes?|education|cursus",
    "competences": r"comp[ée]tences|savoir[- ]faire|skills|aptitudes|outils|informatique",
    "langues": r"langues|languages",
    "resume": r"profil|r[ée]sum[ée]|[àa] propos|objectif|summary|profile",
    "interets": r"centres? d'int[ée]r[êe]ts?|loisirs|hobbies|interests",
    "certifications": r"certifications?|certificats?",
}
LANGUES_CONNUES = ["français", "anglais", "espagnol", "allemand", "arabe", "portugais", "italien", "chinois", "swahili", "wolof",
                   "lingala", "bambara", "haoussa", "fulfulde", "peul", "ewondo", "duala", "bassa", "fon", "yoruba", "kinyarwanda",
                   "kirundi", "sango", "malgache", "english", "french", "spanish", "arabic", "portuguese"]
VERBES_FAIBLES = r"\b(charg[ée]e? de|responsable de|participation [àa]|participer [àa]|aide [àa]|assister)\b"


def _plat(t):
    return unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode()


def _sections(texte):
    """Découpe le CV par titres reconnus : {cle: [lignes]}."""
    res, courant = {}, None
    for ligne in texte.splitlines():
        l = ligne.strip()
        if not l:
            continue
        nu = re.sub(r"[^\w\s'’-]", "", l).strip()
        trouve = next((k for k, motif in TITRES.items() if len(nu) <= 40 and re.fullmatch(rf"\s*({motif})\s*", nu, re.I)), None)
        if trouve:
            courant = trouve
            res.setdefault(courant, [])
        elif courant:
            res[courant].append(l)
    return res


def _audit_regles(texte, extraire=True):
    t = texte or ""
    bas = t.lower()
    mots = len(re.findall(r"\w+", t))
    secs = _sections(t)
    email = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", t)
    tel = re.search(r"(\+?\d[\d .()-]{7,}\d)", t)
    linkedin = re.search(r"(https?://)?([a-z]{2,3}\.)?linkedin\.com/in/[\w-]+/?", t, re.I)
    chiffres = len(re.findall(r"\b\d+\s?(%|fcfa|xaf|xof|personnes|agents|ménages|bénéficiaires|projets|millions?|k€|€|\$)", bas))
    faibles = re.findall(VERBES_FAIBLES, bas)
    perso = re.findall(r"\b(n[ée]e? le|[âa]ge\s*:|\d{2}\s?ans\b|mari[ée]e?|c[ée]libataire|nationalit[ée])", bas)
    criteres = {
        "contenu": {"score": 75 if "experiences" in secs else 45, "commentaire": "Expériences repérées." if "experiences" in secs else "Aucune section Expérience reconnue."},
        "impact": {"score": min(90, 35 + chiffres * 12), "commentaire": f"{chiffres} résultat(s) chiffré(s) trouvé(s). Visez au moins un par expérience."},
        "langue": {"score": 65, "commentaire": "La relecture orthographique complète demande l'assistant IA."},
        "structure": {"score": min(90, 40 + 10 * len(secs)), "commentaire": f"{len(secs)} section(s) reconnue(s) : " + ", ".join(secs) if secs else "Titres de section non reconnus."},
        "ats": {"score": 80 if len(t) > 400 else 40, "commentaire": "Texte bien lisible." if len(t) > 400 else "Peu de texte lisible : le CV est peut-être une image."},
        "coordonnees": {"score": 40 + 30 * bool(email) + 20 * bool(tel) + 10 * bool(linkedin),
                        "commentaire": "Coordonnées complètes." if email and tel else "Ajoutez " + " et ".join(x for x, ok in (("un e-mail", email), ("un téléphone", tel)) if not ok) + "."},
        "marche": {"score": 70 if not perso else 60, "commentaire": "Informations personnelles mesurées." if not perso else "Âge, état civil ou nationalité : utiles pour certains employeurs locaux, à retirer pour les organisations internationales."},
    }
    corrections = []
    for m in re.finditer(r"([A-Za-zÀ-ÿ]) ?(:)(?!//)(?=\s)", t):
        if m.group(0).endswith(":") and " :" not in m.group(0):
            corrections.append({"section": "Typographie", "original": m.group(0), "correction": m.group(1) + " :",
                                "explication": "En français, les deux-points sont précédés d'une espace.", "type": "typographie", "gravite": "basse"})
        if len(corrections) >= 8:
            break
    priorites = []
    if chiffres < 3:
        priorites.append("Chiffrez vos résultats : budgets, nombre de bénéficiaires, pourcentages, délais.")
    if faibles:
        priorites.append("Remplacez « chargé de », « participation à » par des verbes d'action : conçu, piloté, réduit, formé.")
    if mots > 900:
        priorites.append("Resserrez le CV sur deux pages au plus.")
    if not linkedin:
        priorites.append("Ajoutez l'adresse de votre profil LinkedIn.")
    manquantes = [{"section": lib, "pourquoi": pq} for k, lib, pq in (
        ("resume", "Profil", "Trois lignes en tête de CV qui disent qui vous êtes et ce que vous apportez."),
        ("competences", "Compétences", "Les logiciels de tri cherchent d'abord des mots-clés de compétences."),
        ("langues", "Langues", "Indispensable en Afrique francophone, surtout l'anglais."),
    ) if k not in secs]
    extraction = {}
    if extraire:
        lignes = [l.strip() for l in t.splitlines() if l.strip()]
        comps = []
        for l in secs.get("competences", []):
            comps += [c.strip(" •-–·") for c in re.split(r"[,;•|·]", l) if 1 < len(c.strip(" •-–·")) <= 40]
        langs = []
        for l in secs.get("langues", []) + lignes:
            for nom in LANGUES_CONNUES:
                if re.search(rf"\b{nom}\b", l.lower()) and nom not in [x["nom"].lower() for x in langs]:
                    niv = next((n for n in NIVEAUX_LANGUE[:6] if re.search(rf"\b{n}\b", l)), "")
                    if not niv:
                        niv = "maternelle" if re.search(r"maternelle|native", l, re.I) else "C1" if re.search(r"courant|fluent|bilingue", l, re.I) else "B1" if re.search(r"interm", l, re.I) else ""
                    langs.append({"nom": nom.capitalize(), "niveau": niv})
        extraction = {"identite": {"nom": lignes[0] if lignes and len(lignes[0]) < 60 else "", "titre": lignes[1] if len(lignes) > 1 and len(lignes[1]) < 80 else "",
                                   "email": email.group(0) if email else "", "telephone": tel.group(1).strip() if tel else "",
                                   "linkedin": linkedin.group(0) if linkedin else ""},
                      "resume": " ".join(secs.get("resume", []))[:900],
                      "competences": [{"nom": c, "categorie": "technique"} for c in dict.fromkeys(comps)][:30],
                      "langues": langs[:8], "experiences": [], "formations": [],
                      "centres_interet": [c.strip() for l in secs.get("interets", []) for c in re.split(r"[,;•]", l) if c.strip()][:10]}
    resultat = {
        "source": "regles", "texte": t, "langue_cv": "en" if len(re.findall(r"\b(the|and|with|skills)\b", bas)) > 6 else "fr",
        "criteres": criteres, "points_forts": [x for x, ok in (("Résultats chiffrés", chiffres >= 3), ("Coordonnées complètes", email and tel),
                                                               ("Sections claires", len(secs) >= 4)) if ok],
        "priorites": priorites, "corrections": corrections, "sections_manquantes": manquantes,
        "conseils_marche": ["Pour l'ONU et les ONG internationales : pas de photo, d'âge ni d'état civil, et deux pages au plus."] if perso else [],
        "extraction": extraction,
        "verdict": "Audit simplifié par règles. Avec l'assistant IA : correction des fautes ligne par ligne et import complet du parcours.",
    }
    return score_global(criteres), resultat


# ---------------------------------------------------------------------------
# 3. Import dans le parcours
# ---------------------------------------------------------------------------
def _date(valeur, fin=False):
    v = (valeur or "").strip()
    m = re.match(r"^(\d{4})(?:-(\d{1,2}))?", v)
    if not m:
        return None
    mois = int(m.group(2) or (12 if fin else 1))
    return date(int(m.group(1)), min(max(mois, 1), 12), 1)


def _cle(*morceaux):
    return re.sub(r"[^a-z0-9]", "", _plat(" ".join(m or "" for m in morceaux)))[:60]


def appliquer_corrections(texte, corrections):
    for c in corrections:
        if c.get("original") and c.get("original") in (texte or ""):
            texte = texte.replace(c["original"], c["correction"])
    return texte


def deja_presents(profil, extraction):
    """Pour l'affichage : indices des éléments déjà dans le parcours."""
    exps = {_cle(e.poste, e.entreprise) for e in profil.experiences.all()}
    forms = {_cle(f.diplome, f.etablissement) for f in profil.formations.all()}
    comps = {_cle(c.nom) for c in profil.competences.all()}
    langs = {_cle(l.nom) for l in profil.langues.all()}
    certs = {_cle(c.intitule) for c in profil.certifications.all()}
    x = extraction or {}
    return {
        "experiences": [i for i, e in enumerate(x.get("experiences", [])) if _cle(e.get("poste"), e.get("organisation")) in exps],
        "formations": [i for i, f in enumerate(x.get("formations", [])) if _cle(f.get("diplome"), f.get("etablissement")) in forms],
        "competences": [i for i, c in enumerate(x.get("competences", [])) if _cle(c.get("nom")) in comps],
        "langues": [i for i, l in enumerate(x.get("langues", [])) if _cle(l.get("nom")) in langs],
        "certifications": [i for i, c in enumerate(x.get("certifications", [])) if _cle(c.get("intitule")) in certs],
    }


@transaction.atomic
def importer(imp, choix):
    """choix : {"corrections": [indices acceptés], "identite": bool, "elements": {rubrique: [{"i": n, ...champs modifiés}]},
    "creer_cv": bool, "modele": ModeleCV|None, "titre": str}. Renvoie le bilan (et le CV créé)."""
    from .models import (CV, Benevolat, CentreInteret, Certification, Competence, Experience, Formation, Langue, ModeleCV,
                         Projet, Realisation)
    profil = imp.profil
    r = imp.resultat
    x = r.get("extraction") or {}
    acceptees = [c for i, c in enumerate(r.get("corrections", [])) if i in set(choix.get("corrections", []))]
    fix = lambda t: appliquer_corrections(t or "", acceptees)
    el = choix.get("elements", {})
    bilan = {"ajoutes": {}, "ignores": 0, "a_verifier": []}
    presents = deja_presents(profil, x)

    def selection(rubrique):
        for item in el.get(rubrique, []):
            i = item.get("i")
            liste = x.get(rubrique, [])
            if isinstance(i, int) and 0 <= i < len(liste):
                yield i, {**liste[i], **{k: v for k, v in item.items() if k != "i"}}

    def compter(rubrique, n=1):
        bilan["ajoutes"][rubrique] = bilan["ajoutes"].get(rubrique, 0) + n

    if choix.get("identite"):
        idt = x.get("identite") or {}
        champs = {"titre": fix(idt.get("titre", ""))[:150], "telephone": idt.get("telephone", "")[:30],
                  "email_public": idt.get("email", "")[:254], "linkedin": idt.get("linkedin", ""), "resume": fix(x.get("resume", ""))}
        if champs["linkedin"] and not champs["linkedin"].startswith("http"):
            champs["linkedin"] = "https://" + champs["linkedin"]
        modifies = []
        for k, v in champs.items():
            if v and (choix.get("remplacer_identite") or not getattr(profil, k, "")):
                setattr(profil, k, v)
                modifies.append(k)
        if modifies:
            profil.save(update_fields=modifies)
            compter("identite", len(modifies))

    nouvelles_exp, nouvelles_form, nouvelles_comp, nouvelles_cert = [], [], [], []
    ordre = profil.experiences.count()
    for i, e in selection("experiences"):
        if i in presents["experiences"]:
            bilan["ignores"] += 1
            continue
        debut = _date(e.get("debut"))
        if not debut:
            bilan["a_verifier"].append(f"Expérience « {e.get('poste')} » : date de début inconnue, mise au 1er janvier de l'année de fin.")
            debut = _date(e.get("fin")) or date.today().replace(month=1, day=1)
        exp = Experience.objects.create(
            profil=profil, ordre=ordre, poste=fix(e.get("poste", ""))[:150] or "Poste", entreprise=fix(e.get("organisation", ""))[:150] or "—",
            lieu=(e.get("lieu") or "")[:150], date_debut=debut, date_fin=None if e.get("en_cours") else _date(e.get("fin"), fin=True),
            en_cours=bool(e.get("en_cours")), type_contrat=e.get("contrat") if e.get("contrat") in ("cdi", "cdd", "freelance", "stage", "alternance", "autre") else "",
            missions="\n".join(fix(m) for m in e.get("missions", []) if m))
        ordre += 1
        for k, txt in enumerate(e.get("realisations", [])[:8]):
            if txt:
                Realisation.objects.create(experience=exp, texte=fix(txt)[:250], ordre=k)
        nouvelles_exp.append(exp)
    compter("experiences", len(nouvelles_exp)) if nouvelles_exp else None

    for i, f in selection("formations"):
        if i in presents["formations"]:
            bilan["ignores"] += 1
            continue
        fin = _date(f.get("fin"), fin=True)
        debut = _date(f.get("debut")) or (date(fin.year - 1, 9, 1) if fin else date.today().replace(month=1, day=1))
        nouvelles_form.append(Formation.objects.create(
            profil=profil, diplome=fix(f.get("diplome", ""))[:150] or "Diplôme", domaine=fix(f.get("domaine", ""))[:150],
            etablissement=fix(f.get("etablissement", ""))[:150] or "—", lieu=(f.get("lieu") or "")[:150],
            mention=(f.get("mention") or "")[:50], date_debut=debut, date_fin=fin))
    compter("formations", len(nouvelles_form)) if nouvelles_form else None

    existantes = {_cle(c.nom): c for c in profil.competences.all()}
    for i, c in selection("competences"):
        nom = fix(c.get("nom", "")).strip()[:100]
        if not nom:
            continue
        if _cle(nom) in existantes:
            nouvelles_comp.append(existantes[_cle(nom)])
            bilan["ignores"] += 1
            continue
        comp = Competence.objects.create(profil=profil, nom=nom, categorie=c.get("categorie") if c.get("categorie") in ("technique", "outil", "comportementale") else "technique")
        existantes[_cle(nom)] = comp
        nouvelles_comp.append(comp)
        compter("competences")

    deja = {_cle(l.nom) for l in profil.langues.all()}
    for i, l in selection("langues"):
        nom = (l.get("nom") or "").strip()[:50]
        if not nom or _cle(nom) in deja:
            bilan["ignores"] += 1
            continue
        Langue.objects.create(profil=profil, nom=nom.capitalize(), niveau=l.get("niveau") if l.get("niveau") in NIVEAUX_LANGUE else "B1")
        deja.add(_cle(nom))
        compter("langues")

    for i, c in selection("certifications"):
        if i in presents["certifications"]:
            bilan["ignores"] += 1
            continue
        quand = _date(c.get("date"))
        if not quand:
            bilan["a_verifier"].append(f"Certification « {c.get('intitule')} » : date d'obtention inconnue, mise à aujourd'hui.")
        nouvelles_cert.append(Certification.objects.create(profil=profil, intitule=fix(c.get("intitule", ""))[:200],
                                                           organisme=(c.get("organisme") or "—")[:150], date_obtention=quand or date.today()))
    compter("certifications", len(nouvelles_cert)) if nouvelles_cert else None

    for i, p in selection("projets"):
        from django.utils.text import slugify
        base = slugify(p.get("nom", ""))[:140] or "projet"
        slug, n = base, 2
        while Projet.objects.filter(profil=profil, slug=slug).exists():
            slug, n = f"{base}-{n}", n + 1
        Projet.objects.create(profil=profil, nom=fix(p.get("nom", ""))[:150], slug=slug, role=(p.get("role") or "")[:100],
                              description=fix(p.get("description", "")))
        compter("projets")
    for i, b in selection("benevolat"):
        Benevolat.objects.create(profil=profil, organisation=(b.get("organisation") or "")[:150], role=(b.get("role") or "")[:150],
                                 description=fix(b.get("description", "")), date_debut=_date(b.get("debut")) or date.today().replace(month=1, day=1),
                                 date_fin=_date(b.get("fin"), fin=True))
        compter("benevolat")
    for i, nom in enumerate(x.get("centres_interet", [])):
        if i in set(choix.get("interets", [])) and nom:
            _, cree = CentreInteret.objects.get_or_create(profil=profil, nom=nom.strip()[:100])
            if cree:
                compter("centres_interet")
            else:
                bilan["ignores"] += 1

    cv = None
    if choix.get("creer_cv"):
        modele = choix.get("modele") or ModeleCV.objects.filter(actif=True).order_by("ordre").first()
        idt = x.get("identite") or {}
        cv = CV.objects.create(profil=profil, modele=modele, titre_interne=(choix.get("titre") or f"CV corrigé – {imp.nom_fichier or 'import'}")[:150],
                               afficher_photo=bool(getattr(modele, "photo_possible", True)),
                               langue="en" if r.get("langue_cv") == "en" else "fr",
                               titre_affiche=fix(idt.get("titre", "") or profil.titre)[:150], resume_affiche=fix(x.get("resume", "")))
        exps = nouvelles_exp or list(profil.experiences.order_by("-en_cours", "-date_debut"))
        for k, e in enumerate(exps):
            cv.liens_experiences.create(experience=e, ordre=k)
        for nom, objets in (("formations", nouvelles_form), ("competences", nouvelles_comp), ("certifications", nouvelles_cert)):
            if objets:
                getattr(cv, nom).set(objets)
        imp.cv_cree = cv
    imp.applique = {**bilan, "date": date.today().isoformat(), "corrections": len(acceptees)}
    imp.save(update_fields=["applique", "cv_cree"])
    return bilan, cv


# ---------------------------------------------------------------------------
# 4. Corriger un CV EasyCareer (les textes vivent dans le CV et dans le parcours)
# ---------------------------------------------------------------------------
@transaction.atomic
def corriger_cv(imp, cv, indices):
    acceptees = [c for i, c in enumerate(imp.resultat.get("corrections", [])) if i in set(indices)]
    if not acceptees:
        return 0
    p = cv.profil
    cibles = [(cv, "titre_affiche"), (cv, "resume_affiche"), (p, "titre"), (p, "resume")]
    for lien in cv.liens_experiences.select_related("experience"):
        cibles += [(lien, "poste"), (lien, "missions")]
    for e in p.experiences.all():
        cibles += [(e, "poste"), (e, "missions")] + [(r, "texte") for r in e.realisations.all()]
    for f in p.formations.all():
        cibles += [(f, "diplome"), (f, "domaine"), (f, "etablissement"), (f, "description")]
    for c in p.competences.all():
        cibles.append((c, "nom"))
    for c in p.certifications.all():
        cibles.append((c, "intitule"))
    modifies, appliquees = {}, set()
    for obj, champ in cibles:
        avant = getattr(obj, champ, "") or ""
        apres = avant
        for k, c in enumerate(acceptees):
            if c["original"] in apres:
                apres = apres.replace(c["original"], c["correction"])
                appliquees.add(k)
        if apres != avant:
            setattr(obj, champ, apres)
            modifies.setdefault((type(obj), obj.pk), (obj, set()))[1].add(champ)
    for obj, champs in modifies.values():
        try:
            with transaction.atomic():                      # ex. : nom de compétence déjà pris
                obj.save(update_fields=list(champs))
        except Exception:
            pass
    imp.applique = {"date": date.today().isoformat(), "corrections": len(appliquees), "cv": cv.pk}
    imp.save(update_fields=["applique"])
    return len(appliquees)
