"""Portfolio : création, contenu affiché, liste de contrôle, visites, statistiques, contact.

Aucune adresse IP n'est enregistrée : les visites sont dédoublonnées en mémoire (cache)
avec une empreinte éphémère, puis seuls la page, la provenance, le type d'appareil,
la langue et le pays (si le serveur le fournit) sont gardés.
"""
import hashlib
import io
import re
import time
from collections import Counter, OrderedDict
from datetime import timedelta
from urllib.parse import urlparse

from django.core import signing
from django.core.cache import cache
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.text import slugify

from .models import (Portfolio, Projet, SectionPortfolio, SectionPersonnalisee, TypeSection,
                     VisitePortfolio, MessageContact)

# ---------------------------------------------------------------------------
# Réglages
# ---------------------------------------------------------------------------
ADRESSES_RESERVEES = {"admin", "api", "static", "media", "p", "cv", "portfolio", "login", "logout",
                      "inscription", "premium", "aide", "contact", "easycareer", "www", "conditions",
                      "confidentialite", "parametres", "temoignage"}

# Ordre et présentation proposés à la création ; visibles seulement s'il y a du contenu
SECTIONS_PAR_DEFAUT = [
    (TypeSection.A_PROPOS, "liste"), (TypeSection.PROJETS, "grille"), (TypeSection.SERVICES, "grille"),
    (TypeSection.EXPERIENCES, "chronologie"), (TypeSection.COMPETENCES, "grille"),
    (TypeSection.TEMOIGNAGES, "carrousel"), (TypeSection.FORMATIONS, "liste"),
    (TypeSection.CERTIFICATIONS, "liste"), (TypeSection.DISTINCTIONS, "liste"),
    (TypeSection.PUBLICATIONS, "liste"), (TypeSection.BENEVOLAT, "liste"), (TypeSection.LANGUES, "liste"),
    (TypeSection.CENTRES_INTERET, "liste"), (TypeSection.REFERENCES, "liste"), (TypeSection.CONTACT, "liste"),
]
VISIBLES_A_LA_CREATION = {TypeSection.A_PROPOS, TypeSection.PROJETS, TypeSection.EXPERIENCES,
                          TypeSection.COMPETENCES, TypeSection.TEMOIGNAGES, TypeSection.SERVICES,
                          TypeSection.FORMATIONS, TypeSection.CONTACT}

# Relation du profil qui alimente chaque section (pour savoir si elle a du contenu)
RELATION_SECTION = {
    TypeSection.EXPERIENCES: "experiences", TypeSection.PROJETS: "projets", TypeSection.FORMATIONS: "formations",
    TypeSection.COMPETENCES: "competences", TypeSection.LANGUES: "langues",
    TypeSection.CERTIFICATIONS: "certifications", TypeSection.DISTINCTIONS: "distinctions",
    TypeSection.PUBLICATIONS: "publications", TypeSection.BENEVOLAT: "benevolats",
    TypeSection.CENTRES_INTERET: "centres_interet", TypeSection.REFERENCES: "references",
    TypeSection.TEMOIGNAGES: "temoignages", TypeSection.SERVICES: "services",
}

TITRES_EN = {
    "a_propos": "About", "experiences": "Experience", "projets": "Projects", "formations": "Education",
    "competences": "Skills", "langues": "Languages", "certifications": "Certifications",
    "distinctions": "Awards", "publications": "Publications", "benevolats": "Volunteering",
    "centres_interet": "Interests", "references": "References", "temoignages": "Testimonials",
    "services": "Services", "contact": "Contact",
}

THEMES = [  # (valeur, libellé, description courte, fond, encre)
    ("clair", "Clair", "Net et lumineux, pour tous les métiers", "#FFFFFF", "#17262A"),
    ("sombre", "Sombre", "Contrasté, met les images en valeur", "#121A1C", "#EEF2F1"),
    ("editorial", "Éditorial", "Grands titres à empattements, esprit magazine", "#F6F1E8", "#1E1B16"),
    ("minimal", "Minimal", "Beaucoup de blanc, rien qui distrait", "#FAFAF7", "#222222"),
    ("audacieux", "Audacieux", "Accueil plein écran dans votre couleur", "#FFFFFF", "#14161A"),
]
POLICES_PORTFOLIO = ["Fraunces", "Inter", "DM Sans", "Manrope", "Playfair Display", "Lora", "Poppins",
                     "Montserrat", "Source Serif 4", "Space Grotesk", "Work Sans", "Libre Baskerville",
                     "Outfit", "Nunito Sans", "Cormorant Garamond", "IBM Plex Sans"]
PALETTES = [("#123F47", "#C08A3E"), ("#1F2E5C", "#E2BF74"), ("#284F38", "#C9A04E"), ("#8E3A2A", "#F0B27A"),
            ("#46284B", "#C77D9B"), ("#0E4C92", "#F2B705"), ("#1A1A1A", "#A8842C"), ("#0F5257", "#F2A541")]

OPTIONS_DEFAUT = {"whatsapp": True, "telephone": False, "email": True, "disponibilite": True, "qr": True}


def options(portfolio):
    """Options d'affichage (champ JSON « options »), avec les valeurs par défaut."""
    return {**OPTIONS_DEFAUT, **(getattr(portfolio, "options", None) or {})}


# ---------------------------------------------------------------------------
# Création et sections
# ---------------------------------------------------------------------------
def adresse_libre(base, exclure=None):
    base = (slugify(base)[:50] or "portfolio").strip("-")
    if base in ADRESSES_RESERVEES:
        base = f"{base}-cv"
    slug, n = base, 2
    qs = Portfolio.objects.all()
    if exclure:
        qs = qs.exclude(pk=exclure)
    while qs.filter(slug=slug).exists():
        slug, n = f"{base}-{n}", n + 1
    return slug


def portfolio_de(profil):
    """Le portfolio du profil, créé au premier passage avec un contenu de départ raisonnable."""
    p = Portfolio.objects.filter(profil=profil).first()
    if not p:
        u = profil.utilisateur
        resume = (profil.resume or "").strip()
        premiere_phrase = re.split(r"(?<=[.!?])\s", resume, maxsplit=1)[0][:250] if resume else ""
        p = Portfolio.objects.create(
            profil=profil, slug=adresse_libre(u.get_full_name() or u.username),
            titre_accueil=(profil.titre or "Bienvenue sur mon portfolio")[:150],
            sous_titre_accueil=premiere_phrase, langues_disponibles=profil.langue_principale or "fr",
        )
    synchroniser_sections(p)
    return p


def a_du_contenu(profil, type_section):
    if type_section == TypeSection.A_PROPOS:
        return bool(profil.resume)
    if type_section == TypeSection.CONTACT:
        return True
    rel = RELATION_SECTION.get(type_section)
    if not rel or not hasattr(profil, rel):
        return False
    qs = getattr(profil, rel).all()
    if type_section == TypeSection.PROJETS:
        qs = qs.filter(est_publie=True)
    elif type_section == TypeSection.TEMOIGNAGES:
        qs = qs.filter(visible=True)
    elif type_section == TypeSection.SERVICES:
        qs = qs.filter(actif=True)
    return qs.exists()


def synchroniser_sections(p):
    """Chaque type de section existe une fois, plus une par section personnalisée du profil."""
    existantes = {s.type for s in p.sections.exclude(type=TypeSection.PERSONNALISEE)}
    ordre = (p.sections.order_by("-ordre").values_list("ordre", flat=True).first() or 0)
    nouvelles = []
    for type_section, mise in SECTIONS_PAR_DEFAUT:
        if type_section not in existantes:
            ordre += 1
            nouvelles.append(SectionPortfolio(
                portfolio=p, type=type_section, mise_en_page=mise, ordre=ordre,
                visible=type_section in VISIBLES_A_LA_CREATION,
            ))
    perso_faites = set(p.sections.filter(type=TypeSection.PERSONNALISEE).values_list("section_personnalisee_id", flat=True))
    for sp in SectionPersonnalisee.objects.filter(profil=p.profil).exclude(pk__in=perso_faites):
        ordre += 1
        nouvelles.append(SectionPortfolio(portfolio=p, type=TypeSection.PERSONNALISEE, section_personnalisee=sp,
                                          mise_en_page="liste", ordre=ordre, visible=True))
    if nouvelles:
        SectionPortfolio.objects.bulk_create(nouvelles)


def titre_section(section, langue, principale, libelles=None):
    if section.titre_personnalise:
        return section.titre_personnalise
    if libelles and section.type in libelles and (not langue or langue == principale):
        return libelles[section.type]
    if langue and langue != principale and section.type in TITRES_EN and langue == "en":
        return TITRES_EN[section.type]
    return section.titre_dans(langue)


# ---------------------------------------------------------------------------
# Contenu affiché (site public et aperçu)
# ---------------------------------------------------------------------------
def _traduire(objets, langue, principale):
    """Remplace en mémoire les textes par leur traduction (l'objet n'est jamais enregistré)."""
    if not langue or langue == principale:
        return objets
    for o in objets:
        for champ in getattr(o, "CHAMPS_TRADUISIBLES", ()):
            try:
                setattr(o, champ, o.traduire(champ, langue))
            except Exception:
                pass
    return objets


def projet_a_une_etude(p):
    return bool(p.contexte or p.probleme or p.demarche or p.resultats or len(p.images.all()) > 1 or p.video)


def contenu_sections(p, langue=None, libelles=None):
    """[(section, titre, éléments)] dans l'ordre, sections vides retirées."""
    profil, principale = p.profil, p.profil.langue_principale
    sortie = []
    for s in p.sections.filter(visible=True).select_related("section_personnalisee").order_by("ordre"):
        t, el = s.type, []
        if t == TypeSection.A_PROPOS:
            el = [profil.resume] if profil.resume else []
        elif t == TypeSection.PROJETS:
            el = list(profil.projets.filter(est_publie=True)
                      .prefetch_related("images", "categories", "competences_utilisees", "traductions", "realisations")
                      .order_by("ordre", "-est_phare", "-date_debut"))
            for pr in el:
                pr.a_etude = projet_a_une_etude(pr)
        elif t == TypeSection.EXPERIENCES:
            el = list(profil.experiences.prefetch_related("traductions", "realisations", "competences_utilisees")
                      .order_by("-en_cours", "-date_debut", "ordre"))
            for e in el:
                e.chiffres = [r for r in e.realisations.all()]
                e.outils = [c.nom for c in e.competences_utilisees.all()][:8]
        elif t == TypeSection.COMPETENCES:
            el = savoir_faire(profil)
        elif t == TypeSection.TEMOIGNAGES:
            el = list(profil.temoignages.filter(visible=True).prefetch_related("traductions"))
        elif t == TypeSection.SERVICES:
            el = list(profil.services.filter(actif=True).prefetch_related("traductions"))
        elif t == TypeSection.REFERENCES:
            el = list(profil.references.filter(visible=True)) if hasattr(profil, "references") else []
        elif t == TypeSection.CONTACT:
            el = [True]
        elif t == TypeSection.PERSONNALISEE and s.section_personnalisee_id:
            el = list(s.section_personnalisee.elements.all()) if hasattr(s.section_personnalisee, "elements") else []
        else:
            rel = RELATION_SECTION.get(t)
            el = list(getattr(profil, rel).all()) if rel and hasattr(profil, rel) else []
        if not el:
            continue
        if t not in (TypeSection.A_PROPOS, TypeSection.COMPETENCES, TypeSection.CONTACT):
            _traduire(el, langue, principale)
        sortie.append({"section": s, "type": t, "titre": titre_section(s, langue, principale, libelles),
                       "ancre": t if t != TypeSection.PERSONNALISEE else f"s{s.pk}", "elements": el,
                       "mise": s.mise_en_page, "dans_menu": s.dans_menu})
    return sortie


def savoir_faire(profil):
    """[(groupe, [compétences])] ; chaque compétence porte son niveau, ses années et ses preuves."""
    projets_publies = set(profil.projets.filter(est_publie=True).values_list("pk", flat=True))
    groupes = OrderedDict()
    for c in (profil.competences.select_related("groupe").prefetch_related("projets", "experiences")
              .order_by("groupe__ordre", "groupe__nom", "-niveau", "ordre", "nom")):
        projets = [x for x in c.projets.all() if x.pk in projets_publies]
        experiences = list(c.experiences.all())
        c.preuves_projets = [x.nom for x in projets][:4]
        c.preuves_postes = [f"{x.poste} · {x.entreprise}" for x in experiences][:4]
        c.nb_preuves = len(projets) + len(experiences)
        c.pourcent = {1: 30, 2: 55, 3: 80, 4: 100}.get(c.niveau or 0, 0)
        groupe = c.groupe.nom if c.groupe_id else (c.get_categorie_display() if getattr(c, "categorie", "") else "")
        groupes.setdefault(groupe, []).append(c)
    return list(groupes.items())


def faits(profil):
    """Repères affichés à côté de l'identité : années, organisations, lieu, langues, disponibilité."""
    from datetime import date
    exps = list(profil.experiences.all())
    debut = min((e.date_debut for e in exps if e.date_debut), default=None)
    annees = 0
    if debut:
        annees = max(0, (date.today() - debut).days // 365)
    organisations = {e.entreprise.strip().lower() for e in exps if e.entreprise}
    langues = [(l.nom, l.get_niveau_display().split(" — ")[0] if l.niveau else "") for l in profil.langues.all()]
    return {
        "annees": annees, "organisations": len(organisations),
        "projets": profil.projets.filter(est_publie=True).count(),
        "lieu": ", ".join(dict.fromkeys(getattr(x, "name", str(x)) for x in (profil.ville, profil.pays) if x)),
        "langues": langues, "mobilite": profil.mobilite, "permis": profil.permis_conduire,
        "disponibilite": profil.disponibilite,
    }


def chiffres_cles(profil, maximum=6):
    """Les réalisations chiffrées les plus parlantes (expériences et projets publiés)."""
    from .models import Realisation
    qs = (Realisation.objects.filter(valeur__isnull=False)
          .filter(Q(experience__profil=profil) | Q(projet__profil=profil, projet__est_publie=True))
          .select_related("experience", "projet").order_by("ordre", "-valeur"))
    sortie = []
    for r in qs[:maximum]:
        r.source = r.experience.entreprise if r.experience_id else r.projet.nom
        sortie.append(r)
    return sortie


def organisations(profil, maximum=12):
    """Organisations pour qui la personne a travaillé (logos s'il y en a), sans doublon."""
    vues, sortie = set(), []
    for e in profil.experiences.order_by("-date_debut"):
        cle = (e.entreprise or "").strip().lower()
        if cle and cle not in vues:
            vues.add(cle)
            sortie.append({"nom": e.entreprise, "logo": e.logo_entreprise.url if e.logo_entreprise else "",
                           "lien": e.site_entreprise or ""})
    for x in profil.projets.filter(est_publie=True).exclude(client=""):
        cle = x.client.strip().lower()
        if cle not in vues:
            vues.add(cle)
            sortie.append({"nom": x.client, "logo": "", "lien": ""})
    return sortie[:maximum]


def lien_video(url):
    """Adresse YouTube ou Vimeo → adresse intégrable."""
    if not url:
        return ""
    m = re.search(r"(?:youtu\.be/|youtube\.com/(?:watch\?v=|embed/|shorts/))([\w-]{11})", url)
    if m:
        return f"https://www.youtube-nocookie.com/embed/{m.group(1)}"
    m = re.search(r"vimeo\.com/(?:video/)?(\d+)", url)
    if m:
        return f"https://player.vimeo.com/video/{m.group(1)}"
    return ""


def texte_sur(couleur):
    """Blanc ou presque noir, selon ce qui se lit le mieux sur la couleur donnée."""
    try:
        r, g, b = (int(couleur[i:i + 2], 16) / 255 for i in (1, 3, 5))
    except (TypeError, ValueError):
        return "#FFFFFF"
    lin = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    lum = 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
    return "#FFFFFF" if (1.05 / (lum + 0.05)) >= (lum + 0.05) / 0.05 else "#14161A"


def numero_whatsapp(telephone):
    chiffres = re.sub(r"\D", "", telephone or "")
    if chiffres.startswith("00"):
        chiffres = chiffres[2:]
    if len(chiffres) == 9 and chiffres[0] in "62":       # numéro camerounais sans indicatif
        chiffres = "237" + chiffres
    return chiffres if len(chiffres) >= 10 else ""


# ---------------------------------------------------------------------------
# Liste de contrôle avant publication
# ---------------------------------------------------------------------------
def liste_controle(p):
    profil = p.profil
    projets = list(profil.projets.filter(est_publie=True).prefetch_related("images"))
    avec_image = [x for x in projets if x.images.all()]
    phares = [x for x in projets if x.est_phare]
    etudes = [x for x in projets if x.contexte and x.demarche and x.resultats]
    contact = p.formulaire_contact_actif or profil.email_public or profil.telephone
    o = options(p)
    points = [
        ("accroche", "Une accroche qui dit ce que vous apportez", bool(p.titre_accueil and len(p.titre_accueil) >= 25),
         "Ex. : « Je conçois des outils de suivi-évaluation qui servent le terrain ». Évitez un simple intitulé de poste.", "accueil", 2),
        ("photo", "Une photo professionnelle", bool(profil.photo),
         "Un visage inspire confiance. Ajoutez-la dans Mon parcours.", "profil", 1),
        ("apropos", "Un paragraphe « À propos »", len(profil.resume or "") >= 120,
         "3 à 5 phrases : qui vous êtes, pour qui vous travaillez, ce qui vous distingue.", "profil", 2),
        ("projets", "Au moins 3 projets publiés", len(projets) >= 3,
         f"{len(projets)} publié{'s' if len(projets) > 1 else ''} pour l'instant. Les recruteurs jugent sur pièces.", "projets", 3),
        ("images", "Une image pour chaque projet", bool(projets) and len(avec_image) == len(projets),
         f"{len(avec_image)} sur {len(projets)}. Capture d'écran, photo de terrain ou couverture de rapport.", "projets", 2),
        ("etude", "Une étude de cas complète", bool(etudes),
         "Contexte, démarche et résultats chiffrés sur votre meilleur projet : c'est ce qui convainc.", "projets", 3),
        ("phare", "Un projet mis en avant", bool(phares), "Marquez d'une étoile le projet à voir en premier.", "projets", 1),
        ("contact", "Un moyen de vous joindre", bool(contact), "Activez le formulaire ou affichez votre e-mail.", "contact", 2),
        ("cv", "Votre CV téléchargeable", bool(p.cv_telechargeable_id),
         "Le recruteur repart avec votre CV en un clic.", "accueil", 1),
        ("partage", "Une description pour Google et WhatsApp", bool(p.meta_description),
         "C'est le texte qui s'affiche sous le lien quand vous le partagez.", "partage", 1),
    ]
    if o.get("whatsapp") and not numero_whatsapp(profil.telephone):
        points.append(("whatsapp", "Un numéro pour le bouton WhatsApp", False,
                       "Renseignez votre téléphone avec l'indicatif (ex. +237…) dans Mon parcours.", "profil", 1))
    total = sum(x[5] for x in points)
    fait = sum(x[5] for x in points if x[2])
    liste = [{"cle": c, "libelle": l, "fait": f, "conseil": cs, "onglet": og} for c, l, f, cs, og, _ in points]
    return liste, round(100 * fait / total) if total else 0


def peut_publier(p):
    raisons = []
    if not p.titre_accueil:
        raisons.append("Écrivez un titre d'accueil.")
    if not any(a_du_contenu(p.profil, s.type) for s in p.sections.filter(visible=True)
               if s.type not in (TypeSection.CONTACT, TypeSection.PERSONNALISEE)):
        raisons.append("Ajoutez du contenu : un résumé, un projet ou une expérience.")
    return not raisons, raisons


# ---------------------------------------------------------------------------
# Visites
# ---------------------------------------------------------------------------
ROBOTS = re.compile(r"bot|crawl|spider|slurp|preview|facebookexternalhit|whatsapp|linkedinbot|"
                    r"telegrambot|headless|lighthouse|curl|wget|python-requests", re.I)


def appareil(ua):
    ua = ua or ""
    if re.search(r"ipad|tablet|kindle|silk", ua, re.I):
        return VisitePortfolio.Appareil.TABLETTE
    if re.search(r"mobi|android|iphone|opera mini", ua, re.I):
        return VisitePortfolio.Appareil.MOBILE
    if re.search(r"windows|macintosh|linux|cros", ua, re.I):
        return VisitePortfolio.Appareil.ORDINATEUR
    return VisitePortfolio.Appareil.INCONNU


def provenance(referent, hote=""):
    """Provenance lisible : LinkedIn, WhatsApp, Google… ou le nom de domaine."""
    if not referent:
        return ""
    h = (urlparse(referent).hostname or "").lower().removeprefix("www.")
    if not h or (hote and h == hote.split(":")[0].lower()):
        return ""
    for motif, nom in (("linkedin", "LinkedIn"), ("lnkd", "LinkedIn"), ("whatsapp", "WhatsApp"), ("wa.me", "WhatsApp"),
                       ("facebook", "Facebook"), ("fb.", "Facebook"), ("google", "Google"), ("bing", "Bing"),
                       ("t.co", "X / Twitter"), ("twitter", "X / Twitter"), ("x.com", "X / Twitter"),
                       ("instagram", "Instagram"), ("telegram", "Telegram"), ("mail", "E-mail")):
        if motif in h:
            return nom
    return h[:250]


CANAUX = {"whatsapp": "WhatsApp", "statut": "Statut WhatsApp", "linkedin": "LinkedIn", "facebook": "Facebook",
          "x": "X / Twitter", "telegram": "Telegram", "email": "E-mail", "sms": "SMS", "qr": "Code QR",
          "cv": "Lien du CV", "signature": "Signature d'e-mail", "instagram": "Instagram", "tiktok": "TikTok"}


def enregistrer_visite(request, p, chemin, projet=None, cv=False):
    """Une visite par personne, par page et par demi-heure ; jamais pour le propriétaire ni les robots."""
    ua = request.META.get("HTTP_USER_AGENT", "")
    if ROBOTS.search(ua) or (request.user.is_authenticated and request.user.pk == p.profil.utilisateur_id):
        return
    if request.META.get("HTTP_DNT") == "1" and not cv:
        return
    ip = (request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip() or request.META.get("REMOTE_ADDR", ""))
    empreinte = hashlib.sha256(f"{ip}|{ua}|{p.pk}|{chemin}|{cv}".encode()).hexdigest()[:32]
    if not cache.add(f"pf-vu-{empreinte}", 1, 1800):
        return
    try:
        VisitePortfolio.objects.create(
            portfolio=p, chemin=chemin[:250], projet=projet, cv_telecharge=cv,
            referent=(CANAUX.get(request.GET.get("via", ""), "")
                      or provenance(request.META.get("HTTP_REFERER", ""), request.get_host())),
            pays=(request.META.get("HTTP_CF_IPCOUNTRY", "") or "")[:2].upper().replace("XX", ""),
            appareil=appareil(ua), langue=(request.GET.get("lang") or "")[:5],
        )
    except Exception:
        pass


def statistiques(p, jours=30):
    debut = timezone.localdate() - timedelta(days=jours - 1)
    qs = p.visites.filter(date__date__gte=debut)
    pages = qs.filter(cv_telecharge=False)
    par_jour = dict(pages.annotate(j=TruncDate("date")).values("j").annotate(n=Count("id")).values_list("j", "n"))
    serie = [(debut + timedelta(days=i), par_jour.get(debut + timedelta(days=i), 0)) for i in range(jours)]
    maxi = max([n for _, n in serie] + [1])
    total = sum(n for _, n in serie)
    precedent = p.visites.filter(cv_telecharge=False, date__date__gte=debut - timedelta(days=jours),
                                 date__date__lt=debut).count()
    sources = Counter(pages.values_list("referent", flat=True))
    appareils = Counter(pages.values_list("appareil", flat=True))
    libelles = dict(VisitePortfolio.Appareil.choices)
    projets = (pages.exclude(projet=None).values("projet__nom").annotate(n=Count("id")).order_by("-n")[:5])
    return {
        "jours": jours, "total": total, "precedent": precedent,
        "evolution": (round(100 * (total - precedent) / precedent) if precedent else None),
        "serie": [{"jour": j, "n": n, "h": round(100 * n / maxi)} for j, n in serie],
        "cv": qs.filter(cv_telecharge=True).count(),
        "messages": p.messages.filter(date_reception__date__gte=debut).exclude(statut="spam").count(),
        "sources": [(s or "Accès direct ou lien copié", n, round(100 * n / total) if total else 0)
                    for s, n in sources.most_common(6)],
        "appareils": [(libelles.get(a, a), n, round(100 * n / total) if total else 0) for a, n in appareils.most_common()],
        "projets": [(x["projet__nom"], x["n"]) for x in projets],
        "taux_cv": round(100 * qs.filter(cv_telecharge=True).count() / total) if total else 0,
    }


# ---------------------------------------------------------------------------
# Formulaire de contact : anti-spam sans captcha
# ---------------------------------------------------------------------------
def jeton_formulaire():
    return signing.dumps(int(time.time()), salt="pf-contact")


def jeton_valide(jeton):
    try:
        t = signing.loads(jeton, salt="pf-contact", max_age=86400)
    except Exception:
        return False
    return time.time() - t >= 3                       # un humain met plus de 3 secondes à écrire


def trop_de_demandes(request, cle, maximum=5, secondes=3600):
    ip = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip() or request.META.get("REMOTE_ADDR", "")
    k = "pf-lim-" + hashlib.sha256(f"{cle}|{ip}".encode()).hexdigest()[:24]
    cache.add(k, 0, secondes)
    try:
        n = cache.incr(k)
    except ValueError:
        cache.set(k, 1, secondes)
        n = 1
    return n > maximum


def ressemble_a_du_spam(texte):
    liens = len(re.findall(r"https?://", texte or ""))
    return liens > 3 or bool(re.search(r"\b(viagra|casino|crypto ?invest|bitcoin double|seo services)\b", texte or "", re.I))


# ---------------------------------------------------------------------------
# Témoignages demandés par lien
# ---------------------------------------------------------------------------
def jeton_temoignage(profil, nom="", projet_id=None):
    return signing.dumps({"p": profil.pk, "n": nom[:150], "pr": projet_id}, salt="pf-temoignage", compress=True)


def lire_jeton_temoignage(jeton):
    try:
        return signing.loads(jeton, salt="pf-temoignage", max_age=60 * 60 * 24 * 45)
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Code QR et fiche contact (vCard)
# ---------------------------------------------------------------------------
def qr_svg(url, couleur="#17262A", echelle=6):
    """Code QR en SVG (pip install segno). None si la bibliothèque manque."""
    try:
        import segno
    except ImportError:
        return None
    tampon = io.BytesIO()
    segno.make(url, error="m").save(tampon, kind="svg", scale=echelle, dark=couleur, light="#FFFFFF",
                                    border=2, xmldecl=False, svgns=True)
    return tampon.getvalue().decode()


def qr_png(url, couleur="#17262A"):
    try:
        import segno
    except ImportError:
        return None
    tampon = io.BytesIO()
    segno.make(url, error="m").save(tampon, kind="png", scale=12, dark=couleur, light="#FFFFFF", border=3)
    return tampon.getvalue()


def _v(texte):
    return (texte or "").replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")


def vcard(p, url):
    profil, u = p.profil, p.profil.utilisateur
    o = options(p)
    lignes = ["BEGIN:VCARD", "VERSION:3.0", f"N:{_v(u.last_name)};{_v(u.first_name)};;;",
              f"FN:{_v(u.get_full_name() or u.username)}", f"TITLE:{_v(profil.titre)}", f"URL:{url}"]
    email = profil.email_public or (u.email if o.get("email") else "")
    if email and o.get("email"):
        lignes.append(f"EMAIL;TYPE=INTERNET:{email}")
    if profil.telephone and (o.get("telephone") or o.get("whatsapp")):
        lignes.append(f"TEL;TYPE=CELL:{profil.telephone}")
    if profil.linkedin:
        lignes.append(f"X-SOCIALPROFILE;TYPE=linkedin:{profil.linkedin}")
    if getattr(profil, "ville", None):
        lignes.append(f"ADR;TYPE=WORK:;;;{_v(str(profil.ville))};;;{_v(str(profil.pays or ''))}")
    lignes.append("END:VCARD")
    return "\r\n".join(lignes) + "\r\n"


# ---------------------------------------------------------------------------
# Images : réduites à 1600 px pour un chargement rapide sur réseau mobile
# ---------------------------------------------------------------------------
TYPES_IMAGES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
POIDS_MAX = 8 * 1024 * 1024


def preparer_image(fichier, cote_max=1600):
    """Vérifie et réduit une image téléversée. Renvoie (fichier, erreur)."""
    from django.core.files.uploadedfile import InMemoryUploadedFile
    if fichier.size > POIDS_MAX:
        return None, f"« {fichier.name} » dépasse 8 Mo."
    try:
        from PIL import Image, ImageOps
        img = Image.open(fichier)
        img.verify()
        fichier.seek(0)
        img = ImageOps.exif_transpose(Image.open(fichier))
    except Exception:
        return None, f"« {fichier.name} » n'est pas une image lisible (JPEG, PNG ou WebP)."
    if img.format == "GIF":
        fichier.seek(0)
        return fichier, None
    if max(img.size) > cote_max:
        img.thumbnail((cote_max, cote_max))
    sortie = io.BytesIO()
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        img.save(sortie, "WEBP", quality=82)
        ext, mime = "webp", "image/webp"
    else:
        img.convert("RGB").save(sortie, "JPEG", quality=84, optimize=True, progressive=True)
        ext, mime = "jpg", "image/jpeg"
    nom = (slugify(fichier.name.rsplit(".", 1)[0])[:60] or "image") + "." + ext
    return InMemoryUploadedFile(sortie, "image", nom, mime, sortie.tell(), None), None


# ---------------------------------------------------------------------------
# Cartes de partage (PNG) : aperçu de lien, statut / story, bannière LinkedIn
# ---------------------------------------------------------------------------
FORMATS_CARTE = {
    "apercu": {"largeur": 1200, "hauteur": 630, "nom": "Aperçu de lien (WhatsApp, LinkedIn, Facebook)"},
    "story": {"largeur": 1080, "hauteur": 1920, "nom": "Statut WhatsApp, story Instagram et Facebook"},
    "carre": {"largeur": 1080, "hauteur": 1080, "nom": "Publication carrée (Instagram, Facebook)"},
    "banniere": {"largeur": 1584, "hauteur": 396, "nom": "Bannière de profil LinkedIn"},
}


def carte_png(request, p, format_, html):
    """PNG de la carte, gardé sur le disque tant que le portfolio ne change pas."""
    import os
    from django.conf import settings
    from django.core.files.storage import default_storage
    from .pdf_cv import _chromium
    f = FORMATS_CARTE[format_]
    cle = hashlib.sha256(html.encode()).hexdigest()[:16]
    chemin = f"portfolios/cartes/{p.slug}-{format_}-{cle}.png"
    if default_storage.exists(chemin):
        with default_storage.open(chemin, "rb") as fichier:
            return fichier.read()
    base = request.build_absolute_uri("/")
    page = html.replace("<head>", f'<head><base href="{base}">', 1)
    octets = _chromium.pdf(page, base, image={"largeur": f["largeur"], "hauteur": f["hauteur"]})
    try:                                               # ménage : anciennes versions de cette carte
        dossier = os.path.join(settings.MEDIA_ROOT, "portfolios", "cartes")
        for nom in os.listdir(dossier) if os.path.isdir(dossier) else []:
            if nom.startswith(f"{p.slug}-{format_}-"):
                os.remove(os.path.join(dossier, nom))
    except OSError:
        pass
    from django.core.files.base import ContentFile
    default_storage.save(chemin, ContentFile(octets))
    return octets


def textes_partage(p, url, nom):
    """Messages prêts à copier, par canal."""
    profil = p.profil
    titre = profil.titre or "professionnel"
    projets = list(profil.projets.filter(est_publie=True).order_by("-est_phare", "ordre")[:3])
    liste = "".join(f"\n• {x.nom}" for x in projets)
    return {
        "whatsapp": f"Bonjour ! Voici mon portfolio de {titre.lower()} : mes projets, mes résultats et mes contacts au même endroit 👉 {url}?via=whatsapp",
        "statut": f"Mon portfolio est en ligne ✨ {titre} — découvrez mes réalisations : {url}?via=statut",
        "linkedin": (f"Je partage aujourd'hui mon portfolio en ligne.\n\n{p.titre_accueil}\n\n"
                     f"Vous y trouverez notamment :{liste or chr(10) + '• mes expériences et compétences'}\n\n"
                     f"👉 {url}?via=linkedin\n\nVos retours sont les bienvenus !"),
        "email": (f"Bonjour,\n\nJe me permets de vous adresser le lien vers mon portfolio, où vous trouverez mes "
                  f"réalisations et mon CV à jour : {url}?via=email\n\nJe reste à votre disposition pour un échange.\n\n"
                  f"Cordialement,\n{nom}"),
        "sms": f"Bonjour, voici mon portfolio : {url}?via=sms — {nom}",
        "cv": f"{url.replace('https://', '').replace('http://', '')}?via=cv",
    }


# ---------------------------------------------------------------------------
# CV publiés sur le portfolio
# ---------------------------------------------------------------------------
def cvs_publies(request, p):
    """CV que l'utilisateur a choisi de montrer : options["cvs"] = [{"id": 12, "libelle": "CV en anglais"}]."""
    from django.urls import reverse
    from .models import CV
    choix = [c for c in (options(p).get("cvs") or []) if str(c.get("id", "")).isdigit()]
    if not choix:
        return []
    par_id = {cv.pk: cv for cv in CV.objects.filter(profil=p.profil, pk__in=[int(c["id"]) for c in choix])}
    sortie = []
    for c in choix:
        cv = par_id.get(int(c["id"]))
        if not cv:
            continue
        sortie.append({
            "id": cv.pk, "libelle": (c.get("libelle") or getattr(cv, "titre_interne", "") or "CV")[:80],
            "titre": getattr(cv, "titre_interne", "") or str(cv),
            "langue": getattr(cv, "langue", ""), "date": cv.date_modification,
            "url_pdf": reverse("portfolio-cv-n", args=[p.slug, cv.pk]),
            "url_image": reverse("portfolio-cv-image", args=[p.slug, cv.pk]) + f"?v={int(cv.date_modification.timestamp())}",
        })
    return sortie


def image_cv_en_cache(request, cv):
    """PNG de la première page du CV, gardé sur le disque tant que le CV ne change pas."""
    from django.core.files.storage import default_storage
    from .pdf_cv import image_du_cv
    chemin = f"portfolios/cv/{cv.pk}-{int(cv.date_modification.timestamp())}.png"
    if default_storage.exists(chemin):
        with default_storage.open(chemin, "rb") as f:
            return f.read()
    octets = image_du_cv(request, cv)
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(octets)).convert("RGB")
        im.thumbnail((900, 1300))
        tampon = io.BytesIO()
        im.save(tampon, "PNG", optimize=True)
        octets = tampon.getvalue()
    except Exception:
        pass
    from django.core.files.base import ContentFile
    default_storage.save(chemin, ContentFile(octets))
    return octets


# ---------------------------------------------------------------------------
# Photos et vidéos
# ---------------------------------------------------------------------------
TYPES_VIDEOS = {"video/mp4": "mp4", "video/webm": "webm", "video/quicktime": "mov"}
POIDS_VIDEO_MAX = 80 * 1024 * 1024


def media_dict(m):
    return {"id": m.pk, "genre": m.genre, "fichier": m.fichier.url if m.fichier else "",
            "embed": lien_video(m.lien) if m.lien else "", "lien": m.lien,
            "miniature": m.miniature.url if m.miniature else "", "titre": m.titre, "legende": m.legende,
            "duree": m.duree, "emplacement": m.emplacement}


def medias_portfolio(p):
    try:
        medias = list(p.medias.filter(projet__isnull=True).order_by("ordre", "pk"))
    except Exception:                                  # table pas encore créée
        return {"presentation": None, "galerie": []}
    pres = next((m for m in medias if m.emplacement == "presentation"), None)
    return {"presentation": media_dict(pres) if pres else None,
            "galerie": [media_dict(m) for m in medias if m.emplacement == "galerie"]}


def medias_projet(projet):
    try:
        return [media_dict(m) for m in projet.medias.order_by("ordre", "pk")]
    except Exception:
        return []


def miniature_video(chemin_fichier):
    """Image extraite à 1 seconde (ffmpeg) et durée ; (None, None) si ffmpeg est absent."""
    import json as _json
    import shutil
    import subprocess
    import tempfile
    if not shutil.which("ffmpeg"):
        return None, None
    duree = None
    try:
        sortie = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", chemin_fichier],
                                capture_output=True, timeout=30, text=True).stdout
        duree = int(float(_json.loads(sortie)["format"]["duration"]))
    except Exception:
        pass
    with tempfile.NamedTemporaryFile(suffix=".jpg") as tmp:
        try:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1", "-i", chemin_fichier, "-frames:v", "1",
                            "-vf", "scale='min(1280,iw)':-2", tmp.name], timeout=60, check=True)
            with open(tmp.name, "rb") as f:
                return f.read(), duree
        except Exception:
            return None, duree


def ajouter_sections_virtuelles(sections, p, cvs, medias, en=False):
    """Insère « Vidéo de présentation », « Mon CV » et « Galerie » à leur place."""
    o = options(p)
    types = [s["type"] for s in sections]

    def inserer(apres, bloc):
        for cible in apres:
            if cible in types:
                i = types.index(cible) + 1
                sections.insert(i, bloc)
                types.insert(i, bloc["type"])
                return
        i = types.index("contact") if "contact" in types else len(sections)
        sections.insert(i, bloc)
        types.insert(i, bloc["type"])

    if medias.get("presentation") and o.get("video_visible", True):
        sections.insert(0, {"section": None, "type": "video", "titre": "Introduction" if en else "En vidéo",
                            "ancre": "video", "elements": [medias["presentation"]], "mise": "liste", "dans_menu": False})
        types.insert(0, "video")
    if cvs:
        bloc = {"section": None, "type": "cv", "titre": ("My CV" if en else "Mon CV") if len(cvs) == 1 else ("My CVs" if en else "Mes CV"),
                "ancre": "cv", "elements": cvs, "mise": "grille", "dans_menu": True}
        position = o.get("cv_position", "apres_apropos")
        if position == "debut":
            sections.insert(1 if types and types[0] == "video" else 0, bloc)
            types.insert(1 if types and types[0] == "video" else 0, "cv")
        elif position == "fin":
            inserer([], bloc)
        else:
            inserer(["a_propos", "video"], bloc)
    if medias.get("galerie"):
        inserer(["projets", "services"], {"section": None, "type": "galerie", "titre": "Gallery" if en else "Galerie",
                                          "ancre": "galerie", "elements": medias["galerie"], "mise": "grille", "dans_menu": True})
