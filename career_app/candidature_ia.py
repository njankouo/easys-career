"""
Candidature assistée par l'IA d'Anthropic (Claude).

    lire_offre(fichier, texte)        texte de l'offre ou pièce (PDF, image) à envoyer à Claude
    analyser(offre, profil)           rapport de cadrage : fiche de l'offre, statistiques par dimension, écarts, vigilance
    generer(analyse, options)         CV construit depuis le profil + lettre de motivation assortie

Claude répond toujours par un « outil » au schéma imposé : la réponse est un objet structuré,
jamais du texte libre à interpréter. Il ne peut citer que les éléments du profil (par leurs
identifiants) : il réécrit et met en valeur, il n'invente ni employeur, ni diplôme, ni chiffre.

Sans clé ANTHROPIC_API_KEY, une version par règles prend le relais pour que rien ne casse.

Réglages (settings.py) :
    ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
    CANDIDATURE_IA_MODELE = "claude-sonnet-5-5"    # analyse et rédaction (qualité)
"""
import base64
import io
import json
import logging
import re
import zipfile
from datetime import date

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from . import offres

journal = logging.getLogger(__name__)

TYPES_ACCEPTES = {
    "application/pdf": "pdf", "image/jpeg": "image", "image/png": "image", "image/webp": "image",
    "text/plain": "texte",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
}
TAILLE_MAX = 10 * 1024 * 1024
DIMENSIONS = [  # (clé, libellé, poids dans le score global)
    ("competences", "Compétences techniques", 30), ("experience", "Expérience", 25), ("formation", "Formation", 15),
    ("mots_cles", "Mots-clés de l'offre", 15), ("langues", "Langues", 10), ("savoir_etre", "Savoir-être", 5),
]


class OffreIllisible(Exception):
    pass


# ---------------------------------------------------------------------------
# 1. Lire l'offre : texte collé, PDF, Word, image
# ---------------------------------------------------------------------------
def _texte_docx(contenu):
    with zipfile.ZipFile(io.BytesIO(contenu)) as z:
        xml = z.read("word/document.xml").decode("utf-8", "ignore")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab/>", "\t", xml)
    texte = re.sub(r"<[^>]+>", "", xml)
    return re.sub(r"\n{3,}", "\n\n", texte).strip()


def _texte_pdf(contenu):
    try:
        from pypdf import PdfReader
        return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(contenu)).pages).strip()
    except Exception:
        return ""


def lire_offre(fichier=None, texte=""):
    """{"texte": str, "piece": {"type": "pdf"|"image", "media_type", "data"} ou None, "nom": str}"""
    texte = (texte or "").strip()
    if not fichier:
        if len(texte) < 80:
            raise OffreIllisible("Collez le texte complet de l'annonce, ou déposez le fichier de l'offre.")
        return {"texte": texte, "piece": None, "nom": ""}
    if fichier.size > TAILLE_MAX:
        raise OffreIllisible("Ce fichier dépasse 10 Mo.")
    nom = fichier.name.lower()
    media = getattr(fichier, "content_type", "") or ""
    if nom.endswith(".docx"):
        media = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    elif nom.endswith(".pdf"):
        media = "application/pdf"
    elif nom.endswith(".txt"):
        media = "text/plain"
    elif nom.endswith((".jpg", ".jpeg")):
        media = "image/jpeg"
    elif nom.endswith(".png"):
        media = "image/png"
    genre = TYPES_ACCEPTES.get(media)
    if not genre:
        raise OffreIllisible("Format non pris en charge : déposez un PDF, un Word (.docx), une image ou un texte.")
    contenu = fichier.read()
    if genre == "texte":
        return {"texte": (contenu.decode("utf-8", "ignore") + "\n" + texte).strip(), "piece": None, "nom": fichier.name}
    if genre == "docx":
        return {"texte": (_texte_docx(contenu) + "\n" + texte).strip(), "piece": None, "nom": fichier.name}
    extrait = _texte_pdf(contenu) if genre == "pdf" else ""
    if not ia_disponible() and len(extrait) < 80:
        raise OffreIllisible("Ce fichier est une image ou un scan : sa lecture demande l'assistant IA. Collez le texte de l'annonce.")
    return {"texte": (extrait + "\n" + texte).strip(), "nom": fichier.name,
            "piece": {"type": "document" if genre == "pdf" else "image", "media_type": media,
                      "data": base64.b64encode(contenu).decode()}}


# ---------------------------------------------------------------------------
# 2. Le profil, tel que Claude le voit (avec identifiants, pour qu'il ne cite que du vrai)
# ---------------------------------------------------------------------------
def _date(d):
    return d.strftime("%m/%Y") if d else ""


def profil_json(profil):
    u = profil.utilisateur
    return {
        "nom": u.get_full_name() or u.username, "titre": getattr(profil, "titre", ""), "resume": getattr(profil, "resume", ""),
        "ville": getattr(getattr(profil, "ville", None), "name", "") or "", "annees_experience": offres.annees_experience(profil),
        "experiences": [{"id": e.pk, "poste": e.poste, "organisation": e.entreprise, "lieu": e.lieu, "debut": _date(e.date_debut),
                         "fin": "en cours" if e.en_cours else _date(e.date_fin), "contrat": e.type_contrat, "missions": e.missions,
                         "realisations": [{"id": r.pk, "texte": r.texte} for r in e.realisations.all()]}
                        for e in profil.experiences.order_by("-date_debut")],
        "formations": [{"id": f.pk, "diplome": f.diplome, "domaine": f.domaine, "etablissement": f.etablissement,
                        "fin": _date(f.date_fin), "mention": f.mention} for f in profil.formations.order_by("-date_debut")],
        "competences": [{"id": c.pk, "nom": c.nom, "niveau": c.get_niveau_display(), "categorie": c.categorie}
                        for c in profil.competences.all()],
        "langues": [{"id": l.pk, "langue": l.nom, "niveau": l.get_niveau_display()} for l in profil.langues.all()],
        "certifications": [{"id": c.pk, "intitule": c.intitule, "organisme": c.organisme, "date": _date(c.date_obtention)}
                           for c in profil.certifications.all()],
        "projets": [{"id": p.pk, "nom": p.nom, "role": p.role, "resume": p.description} for p in profil.projets.all()],
        "benevolat": [{"role": b.role, "organisation": b.organisation} for b in profil.benevolats.all()],
    }


# ---------------------------------------------------------------------------
# 3. Analyse : le rapport de cadrage
# ---------------------------------------------------------------------------
_TXT = {"type": "string"}
_LISTE = {"type": "array", "items": {"type": "string"}}
SCHEMA_RAPPORT = {
    "type": "object",
    "properties": {
        "texte_offre": {"type": "string", "description": "Transcription fidèle et complète de l'offre (surtout si elle vient d'une image ou d'un PDF)."},
        "fiche": {"type": "object", "properties": {
            "poste": _TXT, "organisation": _TXT, "lieu": _TXT, "type_contrat": _TXT, "duree": _TXT, "niveau": _TXT,
            "secteur": _TXT, "date_limite": {"type": "string", "description": "AAAA-MM-JJ, vide si absente"},
            "reference": _TXT, "salaire": _TXT, "langue_offre": {"type": "string", "enum": ["fr", "en", "autre"]},
            "mode_candidature": _TXT, "adresse_candidature": {"type": "string", "description": "E-mail ou lien de dépôt"},
            "pieces_demandees": _LISTE, "destinataire": {"type": "string", "description": "Nom ou fonction à qui adresser la lettre, si indiqué"},
            "missions": _LISTE, "mots_cles": _LISTE,
        }, "required": ["poste", "organisation", "langue_offre", "missions", "mots_cles"]},
        "exigences": {"type": "array", "items": {"type": "object", "properties": {
            "texte": _TXT, "categorie": {"type": "string", "enum": ["competences", "experience", "formation", "langues", "savoir_etre", "autre"]},
            "importance": {"type": "string", "enum": ["obligatoire", "souhaitee"]},
            "couvert": {"type": "string", "enum": ["oui", "partiel", "non"]},
            "preuve": {"type": "string", "description": "Élément précis du profil qui couvre l'exigence, sinon vide"}},
            "required": ["texte", "categorie", "importance", "couvert"]}},
        "dimensions": {"type": "object", "properties": {k: {"type": "object", "properties": {
            "score": {"type": "integer", "minimum": 0, "maximum": 100}, "commentaire": _TXT}, "required": ["score", "commentaire"]}
            for k, _, _ in DIMENSIONS}, "required": [k for k, _, _ in DIMENSIONS]},
        "mots_cles_couverts": _LISTE, "mots_cles_manquants": _LISTE,
        "annees_demandees": {"type": "integer", "description": "0 si non précisé"},
        "diplome_demande": _TXT,
        "points_forts": _LISTE, "ecarts": {"type": "array", "items": {"type": "object", "properties": {
            "ecart": _TXT, "action": {"type": "string", "description": "Comment le compenser dans le CV ou la lettre"}}, "required": ["ecart", "action"]}},
        "vigilance": {"type": "array", "items": _TXT, "description": "Alertes : frais demandés au candidat (arnaque probable), date dépassée, offre floue…"},
        "experiences_cles": {"type": "array", "items": {"type": "integer"}, "description": "Identifiants des expériences du profil les plus pertinentes, par ordre"},
        "verdict": _TXT,
    },
    "required": ["fiche", "exigences", "dimensions", "mots_cles_couverts", "mots_cles_manquants", "points_forts", "ecarts", "vigilance", "experiences_cles", "verdict"],
}

CONSIGNES = ("Tu es un recruteur et conseiller carrière expert du marché de l'emploi en Afrique francophone "
             "(ONG, agences des Nations unies, administration, banques, télécoms, entreprises). Tu es précis, franc et bienveillant. "
             "Tu n'inventes jamais d'information sur le candidat : tu ne t'appuies que sur le profil fourni. "
             "Tu écris en français, sauf pour les textes destinés à une candidature en anglais.")


def score_global(dimensions):
    total = sum(p for _, _, p in DIMENSIONS)
    return round(sum(int((dimensions.get(k) or {}).get("score", 0)) * p for k, _, p in DIMENSIONS) / total)


def analyser(offre, profil):
    """Renvoie (score, rapport). offre : résultat de lire_offre()."""
    pj = profil_json(profil)
    if ia_disponible():
        contenu = []
        if offre.get("piece"):
            p = offre["piece"]
            contenu.append({"type": p["type"], "source": {"type": "base64", "media_type": p["media_type"], "data": p["data"]}})
        contenu.append({"type": "text", "text":
            "Analyse cette offre d'emploi sous tous ses aspects, puis compare-la au profil du candidat.\n"
            "- Fiche : toutes les informations pratiques de l'offre (date limite, mode et adresse de candidature, pièces demandées…).\n"
            "- Exigences : chaque condition de l'offre, classée, avec sa couverture par le profil et la preuve.\n"
            "- Dimensions : un score de 0 à 100 par dimension, justifié en une phrase, honnête (ne gonfle pas).\n"
            "- Écarts : ce qui manque, et comment le compenser sans mentir.\n"
            "- Vigilance : signale toute demande d'argent au candidat, une date limite passée "
            f"(aujourd'hui : {date.today():%Y-%m-%d}) ou une offre suspecte.\n\n"
            f"OFFRE (texte extrait, peut être incomplet si une pièce est jointe) :\n{offre.get('texte', '')[:12000]}\n\n"
            f"PROFIL DU CANDIDAT (JSON) :\n{json.dumps(pj, ensure_ascii=False)[:20000]}"})
        try:
            r = appeler_outil("rapport_offre", "Rapport de cadrage de l'offre et du profil.", SCHEMA_RAPPORT, contenu, max_tokens=8000)
            r["source"] = "ia"
            r["texte_offre"] = (r.get("texte_offre") or offre.get("texte", "")).strip()
            return score_global(r["dimensions"]), r
        except offres.IAIndisponible:
            pass
    return _analyse_secours(offre, profil, pj)


def _analyse_secours(offre, profil, pj):
    """Sans IA : règles et vocabulaire métier (offres.py), présentées dans le même format."""
    texte = offre.get("texte", "")
    res = _regles_profil(texte, profil)
    poste, organisation = offres.deviner_poste_entreprise(texte)
    exi = res["exigences"]
    def part(pred, liste):
        liste = [e for e in liste if pred(e)]
        return round(100 * sum(e["couvert"] == "oui" for e in liste) / len(liste)) if liste else None
    mk = res["mots_cles"]
    score_mk = round(100 * sum(m["present"] for m in mk) / len(mk)) if mk else 50
    dims = {
        "competences": part(lambda e: e["categorie"] == "competences", exi) or score_mk,
        "experience": part(lambda e: e["categorie"] == "experience", exi) or (70 if pj["experiences"] else 10),
        "formation": part(lambda e: e["categorie"] == "formation", exi) or (70 if pj["formations"] else 20),
        "mots_cles": score_mk,
        "langues": part(lambda e: e["categorie"] == "langues", exi) or (70 if pj["langues"] else 30),
        "savoir_etre": 60,
    }
    dimensions = {k: {"score": int(v), "commentaire": "Estimation par mots-clés (assistant IA non configuré)."} for k, v in dims.items()}
    langue = "en" if len(re.findall(r"\b(the|and|with|experience|skills)\b", texte.lower())) > 8 else "fr"
    rapport = {
        "source": "regles", "texte_offre": texte,
        "fiche": {"poste": poste or "Offre sans titre", "organisation": organisation, "langue_offre": langue,
                  "missions": [], "mots_cles": [m["terme"] for m in mk], "pieces_demandees": []},
        "exigences": exi, "dimensions": dimensions,
        "mots_cles_couverts": [m["terme"] for m in mk if m["present"]],
        "mots_cles_manquants": [m["terme"] for m in mk if not m["present"]],
        "annees_demandees": 0, "diplome_demande": "",
        "points_forts": [f"{pj['annees_experience']} ans d'expérience"] if pj["annees_experience"] else [],
        "ecarts": [{"ecart": f"« {m['terme']} » n'apparaît pas dans votre profil", "action": "Ajoutez-le s'il fait partie de votre pratique."}
                   for m in mk if not m["present"]][:6],
        "vigilance": ["L'offre demande de l'argent au candidat : prudence, c'est souvent une arnaque."]
                     if re.search(r"frais (de dossier|d'inscription)|payer|versement|mobile money", texte.lower()) else [],
        "experiences_cles": [e["id"] for e in pj["experiences"][:4]],
        "verdict": "Analyse simplifiée : activez l'assistant IA pour un rapport complet.",
    }
    return score_global(dimensions), rapport


def _regles_profil(texte, profil):
    """Analyse par règles contre tout le profil (et non un CV précis)."""
    class _CVProfil:                                           # ce que texte_cv() attend, alimenté par le profil
        def __init__(self, p):
            self.profil, self.titre_affiche, self.resume_affiche = p, "", ""
            vide = type("V", (), {"all": staticmethod(lambda: []), "select_related": lambda *a: []})()
            self.liens_experiences = vide
            self.competences = self.formations = self.certifications = vide
    r = offres.analyse_regles(texte, _CVProfil(profil))
    cat = lambda t: ("experience" if re.search(r"exp[eé]rience|ans|years", t, re.I) else
                     "formation" if offres._niveau_diplome(offres.plat(t)) else
                     "langues" if re.search(r"anglais|english|français|french|langue", t, re.I) else "competences")
    r["exigences"] = [{"texte": e["texte"], "categorie": cat(e["texte"]), "importance": "obligatoire",
                       "couvert": "oui" if e["couvert"] else "non", "preuve": e.get("preuve", "")} for e in r["exigences"]]
    return r


# ---------------------------------------------------------------------------
# 4. Génération : CV construit depuis le profil + lettre assortie
# ---------------------------------------------------------------------------
SCHEMA_DOSSIER = {
    "type": "object",
    "properties": {
        "cv": {"type": "object", "properties": {
            "titre": {"type": "string", "description": "Intitulé du CV aligné sur le poste, 8 mots maximum"},
            "resume": {"type": "string", "description": "Accroche de 350 à 550 caractères, première personne"},
            "experiences": {"type": "array", "items": {"type": "object", "properties": {
                "id": {"type": "integer"}, "poste": _TXT,
                "missions": {"type": "string", "description": "3 à 5 lignes séparées par des retours à la ligne, verbes d'action, mots de l'offre quand ils sont vrais"},
                "realisations": {"type": "array", "items": {"type": "integer"}}}, "required": ["id", "missions"]},
                "description": "Expériences à garder, dans l'ordre d'affichage (les plus pertinentes d'abord)"},
            "competences": {"type": "array", "items": {"type": "integer"}, "description": "Identifiants des compétences à afficher, 6 à 14"},
            "formations": {"type": "array", "items": {"type": "integer"}},
            "certifications": {"type": "array", "items": {"type": "integer"}},
        }, "required": ["titre", "resume", "experiences", "competences"]},
        "lettre": {"type": "object", "properties": {
            "objet": _TXT, "formule_appel": _TXT, "destinataire_nom": _TXT, "destinataire_fonction": _TXT,
            "accroche": {"type": "string", "description": "Paragraphe 1 : le poste visé et une accroche forte"},
            "vous": {"type": "string", "description": "Paragraphe 2 : ce que le candidat a compris de l'organisation et de ses besoins"},
            "moi": {"type": "string", "description": "Paragraphe 3 : 2 ou 3 réalisations du profil qui répondent aux exigences"},
            "nous": {"type": "string", "description": "Paragraphe 4 : ce qu'il apportera dans le poste"},
            "conclusion": {"type": "string", "description": "Paragraphe 5 : disponibilité et demande d'entretien"},
            "formule_politesse": _TXT, "pieces_jointes": _TXT,
        }, "required": ["objet", "formule_appel", "accroche", "vous", "moi", "nous", "conclusion", "formule_politesse"]},
    },
    "required": ["cv", "lettre"],
}

TONS = {"sobre": "sobre et professionnel", "chaleureux": "chaleureux et engagé", "direct": "direct et percutant"}


def generer(analyse, langue="fr", ton="sobre", modele=None):
    """Crée le CV et la lettre pour la candidature de l'analyse. Renvoie (cv, lettre)."""
    cand = analyse.candidature
    profil, r = cand.profil, analyse.resultat
    pj = profil_json(profil)
    if ia_disponible():
        try:
            d = appeler_outil("dossier_candidature", "CV et lettre de motivation adaptés à l'offre.", SCHEMA_DOSSIER, [{"type": "text", "text":
                f"Rédige le CV et la lettre de motivation de ce candidat pour cette offre, en {'anglais' if langue == 'en' else 'français'}, "
                f"sur un ton {TONS.get(ton, TONS['sobre'])}.\n"
                "Règles absolues : n'utilise que les éléments du profil, cités par leurs identifiants ; réécris les missions pour "
                "faire ressortir ce que l'offre demande, sans rien inventer (mets [chiffre] si un chiffre manque). "
                "La lettre fait 250 à 380 mots au total, sans formule creuse, avec des exemples tirés des réalisations.\n\n"
                f"RAPPORT DE CADRAGE :\n{json.dumps({k: r.get(k) for k in ('fiche', 'exigences', 'points_forts', 'ecarts', 'experiences_cles')}, ensure_ascii=False)[:12000]}\n\n"
                f"OFFRE :\n{(r.get('texte_offre') or cand.texte_offre)[:8000]}\n\n"
                f"PROFIL (JSON) :\n{json.dumps(pj, ensure_ascii=False)[:20000]}"}], max_tokens=8000)
            return _creer(analyse, d, langue, modele, source="ia")
        except offres.IAIndisponible:
            pass
    return _creer(analyse, _dossier_secours(analyse, pj, langue), langue, modele, source="regles")


def _dossier_secours(analyse, pj, langue):
    r, cand = analyse.resultat, analyse.candidature
    fiche = r.get("fiche", {})
    ids = r.get("experiences_cles") or [e["id"] for e in pj["experiences"]]
    exps = [e for i in ids for e in pj["experiences"] if e["id"] == i] + [e for e in pj["experiences"] if e["id"] not in ids]
    termes = [t.lower() for t in fiche.get("mots_cles", [])]
    comps = sorted(pj["competences"], key=lambda c: -any(t in c["nom"].lower() or c["nom"].lower() in t for t in termes))
    poste, orga = fiche.get("poste") or cand.poste, fiche.get("organisation") or cand.entreprise
    fort = (r.get("points_forts") or [""])[0]
    e0 = exps[0] if exps else None
    real = (e0["realisations"][0]["texte"] if e0 and e0["realisations"] else "")
    return {
        "cv": {"titre": poste, "resume": pj["resume"] or "",
               "experiences": [{"id": e["id"], "poste": e["poste"], "missions": e["missions"], "realisations": [x["id"] for x in e["realisations"]]} for e in exps[:6]],
               "competences": [c["id"] for c in comps[:12]], "formations": [f["id"] for f in pj["formations"]],
               "certifications": [c["id"] for c in pj["certifications"]]},
        "lettre": {
            "objet": f"Candidature au poste de {poste}", "formule_appel": "Madame, Monsieur,",
            "destinataire_nom": "", "destinataire_fonction": fiche.get("destinataire", ""),
            "accroche": f"Je souhaite vous proposer ma candidature au poste de {poste}{' au sein de ' + orga if orga else ''}.",
            "vous": "[Ce qui vous attire dans la mission de la structure et ce que vous avez compris de ses besoins.]",
            "moi": (f"Fort(e) de {fort.lower()}, j'ai notamment occupé le poste de {e0['poste']} chez {e0['organisation']}"
                    f"{', où ' + real[0].lower() + real[1:] if real else ''}." if e0 else "[Vos réalisations les plus proches de l'offre.]"),
            "nous": "[Ce que vous apporterez dès vos premiers mois dans le poste.]",
            "conclusion": "Je serais heureux(se) de vous exposer ma motivation lors d'un entretien.",
            "formule_politesse": "Je vous prie d'agréer, Madame, Monsieur, l'expression de mes salutations distinguées.",
            "pieces_jointes": "CV",
        }}


@transaction.atomic
def _creer(analyse, d, langue, modele, source):
    from .models import CV, LettreMotivation, ModeleCV, ParagrapheLettre
    cand, profil = analyse.candidature, analyse.candidature.profil
    dc, dl = d.get("cv", {}), d.get("lettre", {})
    modele = modele or (analyse.cv_source.modele if analyse.cv_source else None) or \
        ModeleCV.objects.filter(actif=True, style="ats").order_by("ordre").first() or ModeleCV.objects.filter(actif=True).order_by("ordre").first()
    titre = " – ".join(x for x in (cand.poste, cand.entreprise) if x)[:140] or "Candidature"
    cv = CV.objects.create(profil=profil, modele=modele, titre_interne=titre, langue=langue,
                           afficher_photo=bool(getattr(modele, "photo_possible", True)),
                           titre_affiche=(dc.get("titre") or cand.poste)[:150], resume_affiche=dc.get("resume", ""))
    ids_exp = {e.pk: e for e in profil.experiences.all()}
    for i, x in enumerate(dc.get("experiences", [])):
        e = ids_exp.get(int(x.get("id", 0) or 0))
        if not e:
            continue                                            # identifiant inventé : ignoré
        lien = cv.liens_experiences.create(experience=e, ordre=i, poste=(x.get("poste") or "")[:150] if x.get("poste") != e.poste else "",
                                           missions=x.get("missions", "") if x.get("missions") != e.missions else "")
        reals = e.realisations.filter(pk__in=[int(r) for r in x.get("realisations", []) if str(r).isdigit()])
        if reals:
            lien.realisations_retenues.set(reals)
    for nom, relation in (("competences", profil.competences), ("formations", profil.formations), ("certifications", profil.certifications)):
        ids = [int(i) for i in dc.get(nom, []) if str(i).isdigit()]
        if ids:
            getattr(cv, nom).set(relation.filter(pk__in=ids))
    fiche = analyse.resultat.get("fiche", {})
    lettre = LettreMotivation.objects.create(
        profil=profil, cv=cv, titre=f"Lettre – {titre}"[:150], langue=langue,
        poste_vise=(cand.poste or "")[:150], entreprise=(cand.entreprise or "")[:150],
        reference_offre=(fiche.get("reference") or "")[:100], lien_offre=cand.lien_offre or "",
        destinataire_nom=(dl.get("destinataire_nom") or "")[:150],
        destinataire_fonction=(dl.get("destinataire_fonction") or fiche.get("destinataire") or "")[:150],
        lieu_redaction=(getattr(getattr(profil, "ville", None), "name", "") or "")[:100], date_lettre=timezone.localdate(),
        objet=(dl.get("objet") or f"Candidature au poste de {cand.poste}")[:250],
        formule_appel=(dl.get("formule_appel") or "Madame, Monsieur,")[:150],
        formule_politesse=dl.get("formule_politesse") or LettreMotivation._meta.get_field("formule_politesse").default,
        pieces_jointes=(dl.get("pieces_jointes") or "")[:250])
    for i, role in enumerate(("accroche", "vous", "moi", "nous", "conclusion")):
        if dl.get(role):
            ParagrapheLettre.objects.create(lettre=lettre, ordre=i, role=role, contenu=dl[role])
    cand.cv, cand.lettre = cv, lettre
    cand.save(update_fields=["cv", "lettre"])
    analyse.resultat = {**analyse.resultat, "generation": {"source": source, "langue": langue, "date": timezone.now().isoformat()}}
    analyse.save(update_fields=["resultat"])
    return cv, lettre


# ---------------------------------------------------------------------------
# Appel à Claude, avec réponse structurée imposée (outil)
# ---------------------------------------------------------------------------
def ia_disponible():
    return bool(getattr(settings, "ANTHROPIC_API_KEY", ""))


def appeler_outil(nom, description, schema, contenu, max_tokens=6000, modele=None):
    if not ia_disponible():
        raise offres.IAIndisponible("Assistant IA non configuré.")
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY, timeout=120)
        reponse = client.messages.create(
            model=modele or getattr(settings, "CANDIDATURE_IA_MODELE", "claude-sonnet-5-5"), max_tokens=max_tokens, system=CONSIGNES,
            tools=[{"name": nom, "description": description, "input_schema": schema}],
            tool_choice={"type": "tool", "name": nom},
            messages=[{"role": "user", "content": contenu}])
        for bloc in reponse.content:
            if getattr(bloc, "type", "") == "tool_use":
                return bloc.input
        raise ValueError("Réponse sans résultat structuré.")
    except offres.IAIndisponible:
        raise
    except Exception as erreur:
        journal.exception("Appel à Claude impossible")
        raise offres.IAIndisponible(str(erreur))
