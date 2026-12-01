"""
Assistant de rédaction de l'éditeur de CV.

    proposer(action, cv, texte="", experience=None) -> {"propositions": [...], "source": "ia"|"modele"}

Actions :
    titre        3 titres de CV
    resume       2 résumés (150 à 600 caractères)
    missions     2 réécritures des missions d'une expérience (verbes d'action, résultats)
    competences  jusqu'à 10 compétences à ajouter, d'après les postes occupés

Réglages (settings.py) :
    ANTHROPIC_API_KEY      clé de l'API Claude (sinon : propositions de secours, sans IA)
    ASSISTANT_IA_MODELE    modèle utilisé, par défaut "claude-haiku-5-5"
    ASSISTANT_IA_QUOTA     propositions gratuites par mois et par utilisateur (défaut 10)

Installation : pip install anthropic
"""
import json
import logging
import re

from django.conf import settings

journal = logging.getLogger(__name__)
ACTIONS = ("titre", "resume", "missions", "competences")

CONSIGNES = """Tu aides des candidats d'Afrique francophone à rédiger leur CV.
Règles :
- Écris dans la langue demandée, au ton professionnel et simple, sans jargon creux.
- N'invente jamais d'employeur, de diplôme, de date ni de chiffre. Si un chiffre manquerait,
  écris un repère entre crochets à compléter, par exemple [nombre] ou [%].
- Commence les missions par un verbe d'action et mets en avant les résultats.
- Le texte doit rester lisible par les logiciels de tri des recruteurs (ATS) : pas d'émoji, pas de tableau.
- Réponds uniquement avec un objet JSON de la forme {"propositions": [...]}, sans autre texte."""

DEMANDES = {
    "titre": "Propose 3 titres de CV courts (8 mots maximum), précis sur le métier visé. "
             "Chaque proposition est une chaîne.",
    "resume": "Propose 2 résumés de CV différents, de 150 à 600 caractères chacun, à la première personne : "
              "métier, années d'expérience, points forts, un résultat. Chaque proposition est une chaîne.",
    "missions": "Réécris les missions de l'expérience indiquée. Propose 2 versions, chacune en 3 à 5 lignes "
                "séparées par des retours à la ligne, sans puce au début. Chaque proposition est une chaîne.",
    "competences": "Propose jusqu'à 10 compétences utiles pour ce profil qui ne figurent pas déjà dans la liste "
                   "des compétences. Chaque proposition est une chaîne de 1 à 4 mots.",
}


# ---------------------------------------------------------------------------
# Contexte envoyé à l'IA : seulement ce qui sert à rédiger
# ---------------------------------------------------------------------------
def _contexte(cv, texte="", experience=None):
    profil = cv.profil
    lignes = [f"Langue du CV : {cv.get_langue_display() if hasattr(cv, 'get_langue_display') else cv.langue}"]
    titre = cv.titre_affiche or getattr(profil, "titre", "")
    if titre:
        lignes.append(f"Titre actuel : {titre}")
    resume = cv.resume_affiche or getattr(profil, "resume", "")
    if resume:
        lignes.append(f"Résumé actuel : {resume}")
    lignes.append("Expériences :")
    for e in profil.experiences.order_by("-date_debut")[:6]:
        fin = "aujourd'hui" if e.en_cours else (e.date_fin.year if e.date_fin else "")
        lignes.append(f"- {e.poste}, {e.entreprise} ({e.date_debut.year if e.date_debut else ''} à {fin}) : "
                      f"{(e.missions or '')[:400]}")
    formations = ", ".join(f"{f.diplome} ({f.etablissement})" for f in profil.formations.all()[:4])
    if formations:
        lignes.append(f"Formations : {formations}")
    competences = ", ".join(c.nom for c in profil.competences.all()[:30])
    lignes.append(f"Compétences déjà présentes : {competences or 'aucune'}")
    if experience is not None:
        lignes.append(f"Expérience à réécrire : {experience.poste}, {experience.entreprise}")
        lignes.append(f"Missions actuelles : {texte or experience.missions or '(vide)'}")
    elif texte:
        lignes.append(f"Texte saisi par le candidat : {texte}")
    return "\n".join(lignes)


def _lire_json(brut):
    trouve = re.search(r"\{.*\}", brut, re.S)
    if not trouve:
        return []
    try:
        valeurs = json.loads(trouve.group(0)).get("propositions", [])
    except (ValueError, AttributeError):
        return []
    return [str(v).strip() for v in valeurs if str(v).strip()]


def _appeler_claude(action, contexte):
    import anthropic                                   # importé ici : le site marche sans le paquet
    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    reponse = client.messages.create(
        model=getattr(settings, "ASSISTANT_IA_MODELE", "claude-haiku-5-5"),
        max_tokens=1200,
        system=CONSIGNES,
        messages=[{"role": "user", "content": f"{contexte}\n\nDemande : {DEMANDES[action]}"}],
    )
    return _lire_json("".join(b.text for b in reponse.content if getattr(b, "type", "") == "text"))


# ---------------------------------------------------------------------------
# Propositions de secours (pas de clé, ou API indisponible)
# ---------------------------------------------------------------------------
VERBES = ("Coordonné", "Mis en place", "Suivi", "Amélioré", "Organisé", "Formé", "Analysé", "Piloté")


def _secours(action, cv, texte="", experience=None):
    profil = cv.profil
    derniere = profil.experiences.order_by("-date_debut").first()
    poste = (derniere.poste if derniere else "") or cv.titre_affiche or getattr(profil, "titre", "") or "Professionnel"
    annees = 0
    premiere = profil.experiences.order_by("date_debut").first()
    if premiere and premiere.date_debut:
        from datetime import date
        annees = max(1, date.today().year - premiere.date_debut.year)
    comps = [c.nom for c in profil.competences.all()[:3]]

    if action == "titre":
        base = poste.split(",")[0].strip()
        return [base, f"{base}, {annees} ans d'expérience" if annees else f"{base}, motivé et opérationnel",
                f"{base} spécialisé en {comps[0]}" if comps else f"{base} orienté résultats"]
    if action == "resume":
        atouts = ", ".join(comps) if comps else "rigueur et sens de l'organisation"
        duree = f"{annees} ans d'expérience" if annees else "une première expérience réussie"
        return [f"{poste} avec {duree}. Je maîtrise {atouts}. "
                f"Dans mon dernier poste, j'ai [résultat chiffré]. Je cherche à mettre ces acquis au service d'une équipe exigeante.",
                f"Fort de {duree} comme {poste}, je conçois et suis des activités de bout en bout. "
                f"Points forts : {atouts}. Résultat marquant : [résultat chiffré]."]
    if action == "missions":
        source = texte or (experience.missions if experience else "") or ""
        phrases = [p.strip(" .-•") for p in re.split(r"[\n.;]+", source) if len(p.strip(" .-•")) > 3]
        if not phrases:
            phrases = ["les activités quotidiennes du service", "le reporting auprès de la hiérarchie",
                       "la relation avec les partenaires"]
        def verbe(i, phrase):
            if any(phrase.lower().startswith(v.lower()) for v in VERBES):   # commence déjà par un verbe d'action
                return phrase[0].upper() + phrase[1:]
            return f"{VERBES[i % len(VERBES)]} {phrase[0].lower() + phrase[1:]}"
        phrases = [re.sub(r",? avec pour résultat \[chiffre\]$", "", p) for p in phrases]
        v1 = "\n".join(verbe(i, p) for i, p in enumerate(phrases[:5]))
        v2 = "\n".join(f"{verbe(i + 3, p)}, avec pour résultat [chiffre]" for i, p in enumerate(phrases[:4]))
        return [v1, v2]
    if action == "competences":
        deja = {c.nom.lower() for c in profil.competences.all()}
        socle = ["Gestion de projet", "Rédaction de rapports", "Excel avancé", "Travail en équipe",
                 "Communication écrite", "Analyse de données", "Gestion du temps", "Résolution de problèmes",
                 "Power BI", "Suivi budgétaire", "Animation de réunions", "Anglais professionnel"]
        return [c for c in socle if c.lower() not in deja][:10]
    return []


def proposer(action, cv, texte="", experience=None):
    if action not in ACTIONS:
        raise ValueError("action inconnue")
    if getattr(settings, "ANTHROPIC_API_KEY", ""):
        try:
            propositions = _appeler_claude(action, _contexte(cv, texte, experience))
            if propositions:
                return {"propositions": propositions, "source": "ia"}
        except Exception:                              # réseau, quota, clé invalide : on ne bloque pas l'utilisateur
            journal.exception("Assistant IA indisponible")
    return {"propositions": _secours(action, cv, texte, experience), "source": "modele"}
