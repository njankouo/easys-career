"""
Lettres de motivation : rédaction, retouches, relecture et e-mail d'accompagnement.

    TYPES                              les situations prises en charge (offre, spontanée, stage…)
    rediger(profil, params)            premier jet complet, à partir du parcours (jamais inventé)
    retoucher(texte, action, ctx)      un paragraphe : améliorer, raccourcir, plus formel, traduire…
    relire(lettre)                     note, critères, remarques précises, clichés, longueur
    email_accompagnement(lettre)       objet et corps de l'e-mail qui porte la lettre

Chaque fonction marche aussi sans clé d'API (règles et modèles rédigés), avec un résultat
plus simple mais jamais une page cassée.
"""
import json
import re

from django.conf import settings

from . import candidature_ia, offres

# ---------------------------------------------------------------------------
# Les situations
# ---------------------------------------------------------------------------
TYPES = {
    "offre": {"libelle": "Réponse à une offre", "aide": "Vous répondez à une annonce précise.",
              "objet": "Candidature au poste de {poste}", "objet_en": "Application for the position of {poste}"},
    "spontanee": {"libelle": "Candidature spontanée", "aide": "Aucune annonce : vous proposez vos services.",
                  "objet": "Candidature spontanée : {poste}", "objet_en": "Unsolicited application: {poste}"},
    "stage": {"libelle": "Stage ou alternance", "aide": "Stage académique, professionnel, ou alternance.",
              "objet": "Demande de stage : {poste}", "objet_en": "Internship application: {poste}"},
    "premier_emploi": {"libelle": "Premier emploi", "aide": "Jeune diplômé(e), peu d'expérience à mettre en avant.",
                       "objet": "Candidature au poste de {poste}", "objet_en": "Application for the position of {poste}"},
    "reconversion": {"libelle": "Reconversion", "aide": "Vous changez de métier ou de secteur.",
                     "objet": "Candidature au poste de {poste}", "objet_en": "Application for the position of {poste}"},
    "interne": {"libelle": "Mobilité interne", "aide": "Un poste dans votre organisation actuelle.",
                "objet": "Candidature interne au poste de {poste}", "objet_en": "Internal application: {poste}"},
    "concours": {"libelle": "Concours, bourse, programme", "aide": "Fonction publique, bourse d'études, programme de jeunes talents.",
                 "objet": "Candidature : {poste}", "objet_en": "Application: {poste}"},
    "relance": {"libelle": "Relance après candidature", "aide": "Sans nouvelles, vous relancez avec tact.",
                "objet": "Suivi de ma candidature au poste de {poste}", "objet_en": "Follow-up on my application for {poste}"},
    "remerciement": {"libelle": "Remerciement après entretien", "aide": "Dans les 24 heures qui suivent l'entretien.",
                     "objet": "Merci pour notre entretien : {poste}", "objet_en": "Thank you for our interview: {poste}"},
}
TONS = {"sobre": "sobre et professionnel", "chaleureux": "chaleureux et engagé", "direct": "direct et percutant"}
LONGUEURS = {"courte": (160, 230), "standard": (250, 380), "detaillee": (380, 480)}
COURTS = ("relance", "remerciement")          # lettres brèves par nature

POLITESSE = {
    "fr": "Je vous prie d'agréer, Madame, Monsieur, l'expression de mes salutations distinguées.",
    "en": "Yours faithfully,",
}

# Retouches d'un paragraphe : (libellé, consigne)
ACTIONS = {
    "ameliorer": ("Améliorer", "Réécris ce paragraphe pour qu'il soit plus clair, plus précis et plus convaincant, sans l'allonger."),
    "raccourcir": ("Raccourcir", "Raccourcis ce paragraphe d'environ un tiers en gardant les faits importants."),
    "developper": ("Développer", "Développe ce paragraphe avec un exemple concret tiré du profil (une réalisation réelle). N'invente rien."),
    "formel": ("Plus formel", "Réécris ce paragraphe dans un registre plus soutenu, adapté à une administration ou une organisation internationale."),
    "percutant": ("Plus percutant", "Réécris ce paragraphe de façon plus directe et dynamique : verbes d'action, phrases courtes, résultats d'abord."),
    "corriger": ("Corriger les fautes", "Corrige uniquement l'orthographe, la grammaire, la ponctuation et la typographie française (espaces avant : ; ! ?). Ne change pas le style."),
    "personnaliser": ("Personnaliser pour l'organisation", "Réécris ce paragraphe pour qu'il parle précisément de l'organisation et du poste visés, sans formule générique."),
    "anglais": ("Traduire en anglais", "Traduis ce paragraphe en anglais professionnel naturel (pas mot à mot)."),
    "francais": ("Traduire en français", "Traduis ce paragraphe en français professionnel naturel (pas mot à mot)."),
}

CLICHES = [
    "je me permets de", "dynamique et motivé", "dynamique, motivé", "motivé et dynamique", "sérieux et rigoureux",
    "rigoureux et organisé", "esprit d'équipe", "votre prestigieuse", "votre prestigieux", "entreprise leader",
    "n'hésitez pas", "je suis la personne qu'il vous faut", "polyvalent", "force de proposition", "passionné depuis toujours",
    "relever de nouveaux défis", "mettre à profit mes compétences", "dans l'attente d'une réponse favorable",
    "veuillez agréer", "je reste à votre entière disposition", "suite à votre annonce", "vif intérêt",
]
LIBELLES_CRITERES = {
    "personnalisation": "Personnalisation", "preuves": "Preuves et réalisations", "structure": "Structure",
    "clarte": "Clarté et style", "langue": "Orthographe et grammaire", "adequation": "Adéquation au poste",
}


def _modele_rapide():
    return getattr(settings, "IA_MODELE_RAPIDE", "claude-haiku-5-5")


def _profil_court(profil):
    pj = candidature_ia.profil_json(profil)
    return json.dumps(pj, ensure_ascii=False)[:16000]


# ---------------------------------------------------------------------------
# 1. Premier jet
# ---------------------------------------------------------------------------
SCHEMA_LETTRE = {
    "type": "object",
    "properties": {
        "objet": {"type": "string"}, "formule_appel": {"type": "string"},
        "destinataire_nom": {"type": "string"}, "destinataire_fonction": {"type": "string"},
        "paragraphes": {"type": "array", "items": {"type": "object", "properties": {
            "role": {"type": "string", "enum": ["accroche", "vous", "moi", "nous", "conclusion", "libre"]},
            "contenu": {"type": "string"}}, "required": ["role", "contenu"]}},
        "formule_politesse": {"type": "string"}, "pieces_jointes": {"type": "string"},
        "a_completer": {"type": "array", "items": {"type": "string"},
                        "description": "Informations manquantes que le candidat doit ajouter (entre crochets dans le texte)"},
    },
    "required": ["objet", "formule_appel", "paragraphes", "formule_politesse"],
}


def rediger(profil, params):
    """params : type, poste, entreprise, destinataire_nom, destinataire_fonction, langue, ton, longueur,
    offre (texte), points (ce que le candidat veut mettre en avant), date_entretien, interlocuteur."""
    t = params.get("type") if params.get("type") in TYPES else "offre"
    langue = "en" if params.get("langue") == "en" else "fr"
    mini, maxi = (120, 200) if t in COURTS else LONGUEURS.get(params.get("longueur"), LONGUEURS["standard"])
    if candidature_ia.ia_disponible():
        consigne = (
            f"Rédige une lettre de type « {TYPES[t]['libelle']} » ({TYPES[t]['aide']}) en {'anglais' if langue == 'en' else 'français'}, "
            f"sur un ton {TONS.get(params.get('ton'), TONS['sobre'])}, de {mini} à {maxi} mots pour le corps.\n"
            f"Poste ou objet : {params.get('poste') or '(non précisé)'}. Organisation : {params.get('entreprise') or '(non précisée)'}.\n"
            "Structure : pour une candidature, accroche / vous (l'organisation, ses besoins) / moi (2 ou 3 preuves réelles du profil) / "
            "nous (l'apport concret) / conclusion (demande d'entretien). Pour une relance ou un remerciement : 2 ou 3 paragraphes courts.\n"
            "Règles absolues : n'utilise que des faits du profil ; si une information manque (nom du recruteur, détail sur "
            "l'organisation, chiffre), écris-la entre crochets, ex. [chiffre], et liste-la dans a_completer. "
            "Pas de cliché (« je me permets », « dynamique et motivé », « votre prestigieuse entreprise »). "
            "Typographie française correcte (espace avant : ; ! ?), ou anglaise si la lettre est en anglais.\n"
        )
        if params.get("points"):
            consigne += f"\nCe que le candidat veut absolument mettre en avant : {params['points'][:1500]}\n"
        if params.get("date_entretien") or params.get("interlocuteur"):
            consigne += f"\nEntretien : {params.get('date_entretien', '')} avec {params.get('interlocuteur', '')}\n"
        if params.get("offre"):
            consigne += f"\nOFFRE OU CONTEXTE :\n{params['offre'][:9000]}\n"
        consigne += f"\nPROFIL DU CANDIDAT (JSON) :\n{_profil_court(profil)}"
        try:
            d = candidature_ia.appeler_outil("lettre_motivation", "Lettre de motivation complète.", SCHEMA_LETTRE,
                                             [{"type": "text", "text": consigne}], max_tokens=4000)
            d["source"] = "ia"
            return d
        except offres.IAIndisponible:
            pass
    return _lettre_regles(profil, t, langue, params)


def _lettre_regles(profil, t, langue, params):
    """Sans IA : une lettre rédigée à partir du parcours, avec des [repères] à compléter."""
    pj = candidature_ia.profil_json(profil)
    poste = params.get("poste") or ("[poste visé]" if langue == "fr" else "[position]")
    orga = params.get("entreprise") or ("[organisation]" if langue == "fr" else "[organisation]")
    e0 = pj["experiences"][0] if pj["experiences"] else None
    f0 = pj["formations"][0] if pj["formations"] else None
    real = next((r["texte"] for e in pj["experiences"] for r in e["realisations"]), "")
    comps = ", ".join(c["nom"] for c in pj["competences"][:4])
    ans = pj["annees_experience"]
    en = langue == "en"
    objet = TYPES[t]["objet_en" if en else "objet"].format(poste=poste)
    P = []
    if t == "relance":
        P = [("accroche", f"On {params.get('date_candidature') or '[date]'}, I applied for the position of {poste} at {orga}. I remain very interested in this opportunity." if en else
              f"Le {params.get('date_candidature') or '[date]'}, je vous ai adressé ma candidature au poste de {poste} au sein de {orga}. Ce poste m'intéresse toujours vivement."),
             ("moi", (f"My experience as {e0['poste']} at {e0['organisation']} matches the needs you described." if en else
                      f"Mon expérience de {e0['poste']} chez {e0['organisation']} répond directement aux besoins que vous décrivez.") if e0 else
              ("[One strong argument for your application.]" if en else "[Un argument fort pour votre candidature.]")),
             ("conclusion", "Could you let me know where the recruitment process stands? I would be glad to provide any further information." if en else
              "Pourriez-vous m'indiquer où en est le processus de recrutement ? Je me tiens prêt(e) à vous apporter tout complément.")]
    elif t == "remerciement":
        qui = params.get("interlocuteur") or ("[name]" if en else "[nom de l'interlocuteur]")
        P = [("accroche", f"Thank you for the time you gave me on {params.get('date_entretien') or '[date]'} to discuss the position of {poste}." if en else
              f"Je tiens à vous remercier, ainsi que {qui}, pour l'entretien du {params.get('date_entretien') or '[date]'} consacré au poste de {poste}."),
             ("moi", "Our discussion confirmed my motivation, especially regarding [a point discussed during the interview]." if en else
              "Nos échanges ont renforcé ma motivation, en particulier sur [un point abordé pendant l'entretien], pour lequel je peux m'appuyer sur mon expérience."),
             ("conclusion", "I remain at your disposal for any further information." if en else
              "Je reste à votre disposition pour tout complément d'information et serais heureux(se) de rejoindre votre équipe.")]
    else:
        if en:
            accroche = f"I am writing to apply for the position of {poste} at {orga}."
            if ans:
                accroche += f" With {ans} years of experience, I would like to bring my skills to your team."
        else:
            accroche = {"spontanee": f"Je vous propose ma candidature pour un poste de {poste} au sein de {orga}.",
                        "stage": f"Actuellement {('étudiant(e) en ' + f0['domaine']) if f0 and f0.get('domaine') else '[votre formation]'}, je souhaite effectuer mon stage de [durée] au sein de {orga}, sur les missions de {poste}.",
                        "interne": f"Je souhaite vous présenter ma candidature interne au poste de {poste}.",
                        "reconversion": f"Après {ans or '[nombre]'} ans dans [votre secteur actuel], je souhaite mettre mon expérience au service du métier de {poste} au sein de {orga}.",
                        }.get(t, f"Je souhaite vous présenter ma candidature au poste de {poste} au sein de {orga}.")
            if ans and t not in ("stage", "reconversion"):
                accroche += f" Fort(e) de {ans} ans d'expérience, je suis prêt(e) à contribuer à vos projets."
        vous = ("[What you know about the organisation, its mission and its needs.]" if en else
                f"[Ce qui vous attire chez {orga} : sa mission, un projet récent, ses besoins pour ce poste.]")
        if e0:
            moi = (f"As {e0['poste']} at {e0['organisation']}, I {('achieved: ' + real) if real else '[a measurable achievement]'}." if en else
                   f"En tant que {e0['poste']} chez {e0['organisation']}, {('j’ai notamment obtenu ce résultat : ' + real[0].lower() + real[1:]) if real else 'j’ai [une réalisation mesurable]'}.")
        elif f0:
            moi = (f"My degree in {f0['domaine'] or f0['diplome']} from {f0['etablissement']} gave me solid foundations." if en else
                   f"Ma formation en {f0['domaine'] or f0['diplome']} à {f0['etablissement']} m'a donné des bases solides, que j'ai mises en pratique dans [un projet ou stage].")
        else:
            moi = "[Two or three facts that prove you can do the job.]" if en else "[Deux ou trois faits qui prouvent que vous savez faire ce métier.]"
        if comps:
            moi += f" I master {comps}." if en else f" Je maîtrise notamment {comps}."
        nous = ("In this role, I would [what you will deliver in your first months]." if en else
                "Dans ce poste, je mettrai en place [ce que vous apporterez dans vos premiers mois].")
        conclusion = ("I would welcome the opportunity to discuss my application with you in an interview." if en else
                      "Je serais heureux(se) de vous exposer ma motivation lors d'un entretien.")
        P = [("accroche", accroche), ("vous", vous), ("moi", moi), ("nous", nous), ("conclusion", conclusion)]
    return {"source": "regles", "objet": objet, "formule_appel": "Dear Sir or Madam," if en else "Madame, Monsieur,",
            "destinataire_nom": params.get("destinataire_nom", ""), "destinataire_fonction": params.get("destinataire_fonction", ""),
            "paragraphes": [{"role": r, "contenu": c} for r, c in P],
            "formule_politesse": POLITESSE[langue], "pieces_jointes": "" if t in COURTS else ("CV" if en else "CV"),
            "a_completer": sorted(set(re.findall(r"\[[^\]]+\]", " ".join(c for _, c in P))))}


# ---------------------------------------------------------------------------
# 2. Retoucher un paragraphe
# ---------------------------------------------------------------------------
def retoucher(texte, action, lettre):
    texte = (texte or "").strip()
    if action not in ACTIONS or not texte:
        raise ValueError("Action inconnue ou paragraphe vide.")
    if candidature_ia.ia_disponible():
        schema = {"type": "object", "properties": {"texte": {"type": "string"}, "explication": {"type": "string", "description": "Une phrase : ce qui a changé"}},
                  "required": ["texte"]}
        contexte = (f"Lettre pour le poste de {lettre.poste_vise} chez {lettre.entreprise}, en {'anglais' if lettre.langue == 'en' else 'français'}.\n"
                    f"Lettre complète, pour le contexte :\n{lettre.texte_complet()[:5000]}\n\n")
        if action in ("developper", "personnaliser"):
            contexte += f"PROFIL (JSON) :\n{_profil_court(lettre.profil)}\n\n"
        try:
            r = candidature_ia.appeler_outil("paragraphe", "Paragraphe réécrit.", schema, [{"type": "text", "text":
                f"{ACTIONS[action][1]} N'invente aucun fait : un chiffre absent s'écrit [chiffre]. Réponds par le seul paragraphe.\n\n"
                f"{contexte}PARAGRAPHE À TRAITER :\n{texte}"}], max_tokens=1500,
                **({"modele": _modele_rapide()} if action in ("corriger", "raccourcir", "anglais", "francais") else {}))
            return {"texte": r.get("texte", "").strip(), "explication": r.get("explication", ""), "source": "ia"}
        except offres.IAIndisponible:
            pass
    if action == "corriger":
        return {"texte": corriger_typo(texte, lettre.langue), "explication": "Typographie corrigée (espaces, apostrophes, majuscules).", "source": "regles"}
    raise offres.IAIndisponible("Cette retouche demande l'assistant IA, qui n'est pas configuré.")


def corriger_typo(texte, langue="fr"):
    t = re.sub(r"[ \t]{2,}", " ", texte)
    t = re.sub(r"\s+([,.])", r"\1", t)
    if langue != "en":
        t = re.sub(r"\s*([;!?»])", " \\1", t)
        t = re.sub(r"(?<!\d)\s*:(?!\d|//)", " :", t)      # ni 10:30, ni https://
        t = re.sub(r"«\s*", "« ", t)
        t = t.replace("'", "’")
    t = re.sub(r"(^|[.!?]\s+)([a-zà-ÿ])", lambda m: m.group(1) + m.group(2).upper(), t)
    return t.strip()


# ---------------------------------------------------------------------------
# 3. Relecture complète
# ---------------------------------------------------------------------------
SCHEMA_RELECTURE = {
    "type": "object",
    "properties": {
        "criteres": {"type": "object", "properties": {k: {"type": "object", "properties": {
            "score": {"type": "integer", "minimum": 0, "maximum": 100}, "commentaire": {"type": "string"}}, "required": ["score", "commentaire"]}
            for k in LIBELLES_CRITERES}, "required": list(LIBELLES_CRITERES)},
        "remarques": {"type": "array", "items": {"type": "object", "properties": {
            "extrait": {"type": "string", "description": "Passage exact de la lettre"},
            "probleme": {"type": "string"}, "suggestion": {"type": "string", "description": "Texte de remplacement prêt à l'emploi"},
            "gravite": {"type": "string", "enum": ["haute", "moyenne", "basse"]}}, "required": ["extrait", "probleme", "suggestion", "gravite"]}},
        "points_forts": {"type": "array", "items": {"type": "string"}},
        "verdict": {"type": "string"},
    },
    "required": ["criteres", "remarques", "points_forts", "verdict"],
}


def _mots(texte):
    return len(re.findall(r"\b[\w’'-]+\b", texte))


def constats(lettre):
    """Vérifications mesurables, avec ou sans IA."""
    corps = lettre.corps
    bas = corps.lower()
    n = _mots(corps)
    paras = [p for p in lettre.paragraphes.all()]
    trouves = [c for c in CLICHES if c in bas]
    repetes = {}
    for m in re.findall(r"\b[a-zà-ÿ]{6,}\b", bas):
        repetes[m] = repetes.get(m, 0) + 1
    debuts_je = sum(1 for ph in re.split(r"(?<=[.!?])\s+", corps) if re.match(r"\s*(je|j’|j')", ph, re.I))
    phrases = max(1, len(re.findall(r"[.!?](\s|$)", corps)))
    return {
        "mots": n, "paragraphes": len(paras),
        "longueur": "courte" if n < 180 else "longue" if n > 450 else "bonne",
        "cliches": trouves,
        "repetitions": sorted([m for m, k in repetes.items() if k >= 3], key=lambda m: -repetes[m])[:6],
        "a_completer": sorted(set(re.findall(r"\[[^\]]{1,80}\]", lettre.texte_complet()))),
        "nomme_entreprise": bool(lettre.entreprise) and lettre.entreprise.lower()[:12] in bas,
        "nomme_poste": bool(lettre.poste_vise) and lettre.poste_vise.lower()[:12] in bas,
        "chiffres": bool(re.search(r"\d", corps)),
        "demande_entretien": bool(re.search(r"entretien|rencontr|échanger|interview|meet", bas)),
        "part_je": round(100 * debuts_je / phrases),
    }


def relire(lettre):
    c = constats(lettre)
    if candidature_ia.ia_disponible() and c["mots"] >= 40:
        try:
            r = candidature_ia.appeler_outil("relecture_lettre", "Relecture de la lettre par un recruteur.", SCHEMA_RELECTURE, [{"type": "text", "text":
                "Relis cette lettre de motivation comme un recruteur exigeant d'Afrique francophone. Note chaque critère de 0 à 100, honnêtement. "
                "Pour chaque problème, cite l'extrait exact et propose un remplacement prêt à coller (sans inventer de faits : [chiffre] si besoin). "
                "Signale les fautes d'orthographe et de grammaire une par une.\n\n"
                f"Poste : {lettre.poste_vise}. Organisation : {lettre.entreprise}. Langue : {lettre.langue}.\n\n"
                f"LETTRE :\n{lettre.texte_complet()[:8000]}\n\nPROFIL (JSON) :\n{_profil_court(lettre.profil)[:8000]}"}], max_tokens=4000)
            criteres = r.get("criteres", {})
            r["score"] = round(sum(int((criteres.get(k) or {}).get("score", 0)) for k in LIBELLES_CRITERES) / len(LIBELLES_CRITERES))
            r.update(constats=c, source="ia")
            return r
        except offres.IAIndisponible:
            pass
    return _relecture_regles(lettre, c)


def _relecture_regles(lettre, c):
    def note(ok, partiel=False):
        return 90 if ok else (60 if partiel else 30)
    criteres = {
        "personnalisation": {"score": note(c["nomme_entreprise"] and not c["a_completer"], c["nomme_entreprise"]),
                             "commentaire": "L'organisation est nommée dans le texte." if c["nomme_entreprise"] else "Citez l'organisation et ce qui vous attire chez elle."},
        "preuves": {"score": note(c["chiffres"]), "commentaire": "Des résultats chiffrés appuient vos propos." if c["chiffres"] else "Ajoutez au moins une réalisation chiffrée."},
        "structure": {"score": note(4 <= c["paragraphes"] <= 6, c["paragraphes"] >= 3),
                      "commentaire": f"{c['paragraphes']} paragraphes : visez 4 ou 5 (accroche, vous, moi, nous, conclusion)."},
        "clarte": {"score": max(20, 90 - 15 * len(c["cliches"]) - 10 * len(c["repetitions"])),
                   "commentaire": "Pas de formule toute faite." if not c["cliches"] else f"{len(c['cliches'])} formule(s) toute(s) faite(s) à remplacer."},
        "langue": {"score": 70, "commentaire": "Relecture orthographique complète disponible avec l'assistant IA."},
        "adequation": {"score": note(c["nomme_poste"] and c["demande_entretien"], c["nomme_poste"]),
                       "commentaire": "Le poste et la demande d'entretien sont présents." if c["nomme_poste"] and c["demande_entretien"] else "Nommez le poste et terminez par une demande d'entretien."},
    }
    remarques = [{"extrait": cl, "probleme": "Formule toute faite, lue des centaines de fois par les recruteurs.",
                  "suggestion": "", "gravite": "moyenne"} for cl in c["cliches"]]
    remarques += [{"extrait": a, "probleme": "Information à compléter avant l'envoi.", "suggestion": "", "gravite": "haute"} for a in c["a_completer"]]
    score = round(sum(v["score"] for v in criteres.values()) / len(criteres))
    return {"source": "regles", "score": score, "criteres": criteres, "remarques": remarques, "constats": c,
            "points_forts": [x for x, ok in (("Longueur adaptée", c["longueur"] == "bonne"), ("Résultats chiffrés", c["chiffres"]),
                                              ("Demande d'entretien", c["demande_entretien"])) if ok],
            "verdict": "Relecture simplifiée. L'assistant IA ajoute la correction des fautes et des propositions de réécriture."}


# ---------------------------------------------------------------------------
# 4. E-mail d'accompagnement
# ---------------------------------------------------------------------------
def email_accompagnement(lettre):
    en = lettre.langue == "en"
    nom = lettre.profil.utilisateur.get_full_name() or lettre.profil.utilisateur.username
    if candidature_ia.ia_disponible():
        schema = {"type": "object", "properties": {"objet": {"type": "string"}, "corps": {"type": "string"}}, "required": ["objet", "corps"]}
        try:
            r = candidature_ia.appeler_outil("email", "E-mail d'envoi de la candidature.", schema, [{"type": "text", "text":
                f"Écris l'e-mail qui accompagne cette candidature (CV et lettre en pièces jointes), en {'anglais' if en else 'français'} : "
                "objet clair avec le poste et la référence, corps de 60 à 110 mots, poli, sans répéter la lettre, signé du nom du candidat.\n\n"
                f"Candidat : {nom}. Téléphone : {lettre.profil.telephone}.\nLETTRE :\n{lettre.texte_complet()[:5000]}"}],
                max_tokens=800, modele=_modele_rapide())
            return {"objet": r["objet"], "corps": r["corps"], "source": "ia"}
        except offres.IAIndisponible:
            pass
    ref = f" (réf. {lettre.reference_offre})" if lettre.reference_offre and not en else (f" (ref. {lettre.reference_offre})" if lettre.reference_offre else "")
    if en:
        return {"source": "regles", "objet": f"Application – {lettre.poste_vise}{ref} – {nom}",
                "corps": f"Dear Sir or Madam,\n\nPlease find attached my application for the position of {lettre.poste_vise}{ref} at {lettre.entreprise}: my CV and cover letter.\n\n"
                         f"I would be glad to discuss my application with you at your convenience.\n\nKind regards,\n{nom}\n{lettre.profil.telephone}"}
    return {"source": "regles", "objet": f"Candidature – {lettre.poste_vise}{ref} – {nom}",
            "corps": f"Madame, Monsieur,\n\nJe vous prie de trouver ci-joint ma candidature au poste de {lettre.poste_vise}{ref} au sein de {lettre.entreprise} : mon CV et ma lettre de motivation.\n\n"
                     f"Je me tiens à votre disposition pour un entretien à votre convenance.\n\nBien cordialement,\n{nom}\n{lettre.profil.telephone}"}
