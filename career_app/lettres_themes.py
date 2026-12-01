"""Mises en page de lettre de motivation conçues dans le studio.

    html_lettre(request, lettre)        → HTML complet de la lettre (mise en page choisie, sinon la classique)
    page(request, lettre, theme, ...)   → rendu d'une mise en page donnée (brouillon ou publiée)
    lettre_demo(niveau)                 → lettre fictive « complète » ou « courte » pour tester un modèle
    audit(theme, rendus)                → contrôle qualité avant publication
    importer_base(auteur, publier)      → les 3 mises en page de départ
"""
import io
import re

from django.core.files.base import ContentFile
from django.template.loader import render_to_string
from django.utils import timezone

from . import lettres_visuel as _lv
from . import themes as th

POLICES_LETTRE = ["Fraunces", "Libre Caslon Text", "Source Serif 4", "Lora", "Playfair Display", "Cormorant Garamond",
                  "Inter", "Public Sans", "IBM Plex Sans", "Manrope", "DM Sans", "Figtree", "Lato", "Montserrat",
                  "Plus Jakarta Sans", "Instrument Serif", "Newsreader", "Work Sans"]


def reglages_complets(r):
    r = dict(r or {})
    return {
        "suivre_cv": r.get("suivre_cv", True),                       # couleur et polices du CV assorti
        "couleur": r.get("couleur") if re.fullmatch(r"#[0-9A-Fa-f]{6}", str(r.get("couleur", ""))) else "#123F47",
        "couleur2": r.get("couleur2") if re.fullmatch(r"#[0-9A-Fa-f]{6}", str(r.get("couleur2", ""))) else "#C08A3E",
        "titres": r.get("titres") or "Fraunces", "texte": r.get("texte") or "Inter",
        "taille": float(r.get("taille", 10.5) or 10.5),
    }


def _url_polices(*noms):
    noms = [n for n in dict.fromkeys(noms) if n]
    return "https://fonts.googleapis.com/css2?" + "&".join(
        "family=" + n.replace(" ", "+") + ":ital,wght@0,400;0,500;0,600;0,700;1,400" for n in noms) + "&display=swap"


def contexte(lettre, theme=None, brouillon=False):
    """Contexte commun : celui de la lettre classique, plus les variables des mises en page."""
    from .views import contexte_lettre                     # import tardif : views importe ce module
    ctx = contexte_lettre(lettre)
    profil, u = lettre.profil, lettre.profil.utilisateur
    brut = ((theme.reglages if brouillon else theme.reglages_publies) if theme else {}) or {}
    r = reglages_complets(brut)
    cv = getattr(lettre, "cv", None)
    couleur = (getattr(lettre, "couleur_finale", "") if r["suivre_cv"] else "") or r["couleur"]
    couleur2 = ((getattr(cv, "couleur_secondaire_finale", "") if cv and r["suivre_cv"] else "") or r["couleur2"])
    titres = (getattr(lettre, "police_titres_finale", "") if r["suivre_cv"] else "") or r["titres"]
    texte = (getattr(lettre, "police_texte_finale", "") if r["suivre_cv"] else "") or r["texte"]
    en = lettre.langue == "en"
    ctx.update(
        nom=u.get_full_name() or u.username, titre_pro=(getattr(cv, "titre_affiche", "") if cv else "") or profil.titre,
        email=profil.email_public or u.email, telephone=profil.telephone, en=en,
        visuel=profil.photo.url if profil.photo else "", initiales=(u.first_name[:1] + u.last_name[:1]).upper(),
        couleur=couleur, couleur2=couleur2, police_titres=titres, police_texte=texte, taille=r["taille"],
        v=_lv.visuel_complet(brut.get("visuel")), teinte=_lv.teinte(couleur),
        polices_url=_url_polices(titres, texte), date_affichee=lettre.date_lettre or ctx.get("aujourdhui"),
        t={"objet": "Subject:" if en else "Objet :", "reference": "Reference:" if en else "Référence :",
           "pj": "Enclosures:" if en else "Pièces jointes :", "fait_a": "" if en else "Fait à",
           "le": "" if en else "le", "vide": "Your letter text will appear here." if en else "Le texte de votre lettre apparaîtra ici."},
    )
    return ctx


def page(request, lettre, theme, brouillon=False, strict=False):
    ctx = contexte(lettre, theme, brouillon)
    code = theme.html if brouillon else theme.html_publie
    try:
        corps = th.rendre(code, ctx, request)
    except th.ErreurTheme:
        if strict:
            raise
        return render_to_string("lettres/lettre.html", ctx, request)
    ctx.update(corps=corps, theme_css=theme.css if brouillon else theme.css_publie, theme=theme)
    return render_to_string("lettres/theme_page.html", ctx, request)


def html_lettre(request, lettre):
    """À utiliser dans LettreApercuView et LettrePDFView à la place de « lettres/lettre.html »."""
    theme = getattr(lettre, "mise_en_page", None)
    if theme is not None and theme.statut == theme.Statut.PUBLIE and theme.html_publie:
        return page(request, lettre, theme)
    from .views import contexte_lettre
    return render_to_string("lettres/lettre.html", contexte_lettre(lettre), request)


# ---------------------------------------------------------------------------
# Lettres de démonstration
# ---------------------------------------------------------------------------
def lettre_demo(niveau="complet"):
    from .models import LettreMotivation, ParagrapheLettre
    profil = th.profil_demo("debutant" if niveau == "court" else "complet")
    lettre = LettreMotivation.objects.filter(profil=profil, titre__startswith="Démonstration").first()
    if lettre:
        return lettre
    complet = niveau != "court"
    lettre = LettreMotivation.objects.create(
        profil=profil, titre=f"Démonstration {niveau}", poste_vise="Chargée de programme éducation" if complet else "Assistant administratif",
        entreprise="Fondation Avenir Jeunesse" if complet else "Brasseries du Cameroun",
        destinataire_nom="Mme Clarisse Mbida" if complet else "", destinataire_fonction="Directrice des ressources humaines" if complet else "",
        destinataire_adresse="BP 1234\nYaoundé, Cameroun" if complet else "", lieu_redaction="Yaoundé" if complet else "Douala",
        objet="Candidature au poste de chargée de programme éducation" if complet else "Candidature au poste d'assistant administratif",
        reference_offre="FAJ-2026-14" if complet else "", pieces_jointes="CV, copies des diplômes" if complet else "",
    )
    textes = ([
        "Votre annonce pour le poste de chargée de programme éducation a retenu toute mon attention : elle rejoint dix années passées à concevoir et piloter des programmes qui remettent les enfants à l'école.",
        "Chez Plan International, j'ai coordonné trois programmes représentant 2,4 millions d'euros et une équipe de dix-huit personnes. Avec les communautés de l'Extrême-Nord, nous avons rouvert 46 écoles fermées par l'insécurité : 18 000 enfants ont repris le chemin de la classe.",
        "J'aimerais mettre cette expérience du terrain, ma rigueur dans le suivi des indicateurs et mon aisance avec les bailleurs au service de la Fondation Avenir Jeunesse.",
        "Je serais heureuse de vous présenter plus en détail ma vision du programme lors d'un entretien.",
    ] if complet else [
        "Récemment diplômé en gestion, je souhaite mettre mon sérieux et mon envie d'apprendre au service de votre équipe administrative.",
        "Mon stage aux Brasseries du Cameroun m'a appris à tenir des tableaux de bord fiables et à respecter les délais.",
    ])
    for i, texte in enumerate(textes):
        ParagrapheLettre.objects.create(lettre=lettre, ordre=i, contenu=texte)
    return lettre


# ---------------------------------------------------------------------------
# Contrôle qualité
# ---------------------------------------------------------------------------
def audit(theme, rendus, brouillon=True):
    points = []

    def point(niveau, titre, detail=""):
        points.append({"niveau": niveau, "titre": titre, "detail": detail})

    for nom, rendu in rendus.items():
        libelle = {"complet": "une lettre complète", "court": "une lettre courte", "reel": "une de vos lettres"}.get(nom, nom)
        if isinstance(rendu, th.ErreurTheme):
            point("erreur", f"Le modèle plante avec {libelle}", rendu.message + (f" (ligne {rendu.ligne})" if rendu.ligne else ""))
        else:
            point("ok", f"S'affiche correctement avec {libelle}")
    html = rendus.get("complet") if isinstance(rendus.get("complet"), str) else ""
    if html:
        manquants = [lib for cle, lib in (("Votre annonce pour le poste", "le corps de la lettre (paragraphes)"),
                                          ("Candidature au poste de chargée", "l'objet"),
                                          ("Mireille Etoga", "le nom du candidat"),
                                          ("Fondation Avenir Jeunesse", "l'organisation destinataire")) if cle not in html]
        if manquants:
            point("erreur", "Information absente de la page : " + ", ".join(manquants),
                  "Une lettre doit au minimum montrer l'expéditeur, le destinataire, l'objet et le texte.")
        if re.search(r"<img(?![^>]*\balt=)[^>]*>", html):
            point("erreur", "Image sans texte alternatif (alt)")
        if "<script" in html.lower():
            point("avertissement", "Script dans la lettre : il ne s'exécute pas dans le PDF")
    r = reglages_complets(theme.reglages if brouillon else theme.reglages_publies)
    c = th.contraste(r["couleur"], "#FFFFFF")
    point("ok" if c >= 4.5 else "avertissement", f"Couleur par défaut sur blanc : {c}:1",
          "" if c >= 4.5 else "Les titres colorés risquent d'être pâles à l'impression.")
    css = theme.css if brouillon else theme.css_publie
    if re.search(r"font-size\s*:\s*([0-7](\.\d+)?)pt", css or ""):
        point("avertissement", "Texte de moins de 8 pt dans la feuille de style", "Difficile à lire une fois imprimé.")
    ordre = {"erreur": 0, "avertissement": 1, "ok": 2}
    points.sort(key=lambda x: ordre[x["niveau"]])
    return points


def publier(theme, auteur=None, note=""):
    from .models import VersionThemeLettre
    theme.html_publie, theme.css_publie, theme.reglages_publies = theme.html, theme.css, dict(theme.reglages or {})
    theme.version += 1
    theme.statut = theme.Statut.PUBLIE
    theme.date_publication = timezone.now()
    theme.save()
    VersionThemeLettre.objects.create(theme=theme, numero=theme.version, html=theme.html, css=theme.css,
                                      reglages=theme.reglages, note=note[:200], auteur=auteur)
    return theme


def vignette(request, theme, html):
    from .pdf_cv import _chromium
    base = request.build_absolute_uri("/")
    page_html = html.replace("<head>", f'<head><base href="{base}"><style>html{{background:#fff!important}}.page{{box-shadow:none!important;margin:0!important}}</style>', 1)
    octets = _chromium.pdf(page_html, base, image={"largeur": 794, "hauteur": 1123})
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(octets)).convert("RGB")
        im.thumbnail((600, 849))
        sortie = io.BytesIO()
        im.save(sortie, "JPEG", quality=84, optimize=True)
        octets = sortie.getvalue()
    except Exception:
        pass
    if theme.vignette:
        theme.vignette.delete(save=False)
    theme.vignette.save(f"lettre-{theme.slug}-v{theme.version}.jpg", ContentFile(octets), save=True)


# ---------------------------------------------------------------------------
# Mises en page de départ
# ---------------------------------------------------------------------------
BASE = [
    {
        "slug": "assortie", "nom": "Sobre", "usage": "Toutes les candidatures",
        "description": "Liseré de couleur, en-tête du CV, destinataire à droite. Sobre et efficace.",
        "reglages": {"suivre_cv": True, "couleur": "#123F47", "couleur2": "#C08A3E", "titres": "Fraunces", "texte": "Inter", "taille": 10.5},
        "html": """<div class="la-lisere" aria-hidden="true"></div>
<header class="la-entete">
  <div>
    <p class="la-nom">{{ nom }}</p>
    {% if titre_pro %}<p class="la-titre">{{ titre_pro }}</p>{% endif %}
  </div>
  <p class="la-coord">{% if telephone %}{{ telephone }}<br>{% endif %}{{ email }}{% if ville_nom %}<br>{{ ville_nom }}{% if pays_nom %}, {{ pays_nom }}{% endif %}{% endif %}</p>
</header>

<div class="la-dest">
  {% if lettre.destinataire_nom %}<b>{{ lettre.destinataire_nom }}</b><br>{% endif %}
  {% if lettre.destinataire_fonction %}{{ lettre.destinataire_fonction }}<br>{% endif %}
  <b>{{ lettre.entreprise }}</b>{% if lettre.destinataire_adresse %}<br>{{ lettre.destinataire_adresse|linebreaksbr }}{% endif %}
</div>

<p class="la-date">{% if lettre.lieu_redaction %}{% if en %}{{ lettre.lieu_redaction }}, {% else %}{{ t.fait_a }} {{ lettre.lieu_redaction }}, {{ t.le }} {% endif %}{% endif %}{{ date_affichee|date:"j F Y" }}</p>

<p class="la-objet"><span>{{ t.objet }}</span> {{ lettre.objet }}</p>
{% if lettre.reference_offre %}<p class="la-ref">{{ t.reference }} {{ lettre.reference_offre }}</p>{% endif %}

<p class="la-appel">{{ lettre.formule_appel }}</p>
<div class="la-corps">{% for p in paragraphes %}<p>{{ p.contenu|linebreaksbr }}</p>{% empty %}<p class="la-vide">{{ t.vide }}</p>{% endfor %}</div>
<p class="la-politesse">{{ lettre.formule_politesse }}</p>

<div class="la-signature">
  {% if lettre.signature %}<img src="{{ lettre.signature.url }}" alt="Signature">{% endif %}
  <b>{{ nom }}</b>
</div>
{% if lettre.pieces_jointes %}<p class="la-pj">{{ t.pj }} {{ lettre.pieces_jointes }}</p>{% endif %}
""",
        "css": """.page { padding: 18mm 20mm; }
.la-lisere { position: absolute; left: 0; top: 0; bottom: 0; width: 4mm; background: var(--c); }
.la-entete { display: flex; justify-content: space-between; gap: 10mm; align-items: flex-start; }
.la-nom { font-family: var(--titres); font-size: 20pt; font-weight: 600; line-height: 1.1; color: var(--c); }
.la-titre { margin-top: 1.5mm; color: #4A5658; }
.la-coord { font-size: 9pt; line-height: 1.6; color: #4A5658; text-align: right; }
.la-dest { margin: 14mm 0 0 auto; width: 78mm; font-size: 10pt; }
.la-date { margin-top: 8mm; text-align: right; font-size: 10pt; color: #4A5658; }
.la-objet { margin-top: 9mm; font-weight: 600; }
.la-objet span { color: var(--c); }
.la-ref { font-size: 9.5pt; color: #4A5658; margin-top: 1mm; }
.la-appel { margin-top: 7mm; }
.la-corps p { margin-top: 3.6mm; text-align: justify; hyphens: auto; }
.la-politesse { margin-top: 5mm; text-align: justify; }
.la-signature { margin: 10mm 0 0 auto; width: 70mm; text-align: center; }
.la-signature img { max-height: 20mm; max-width: 60mm; display: block; margin: 0 auto 2mm; }
.la-signature b { font-family: var(--titres); font-size: 12pt; font-weight: 600; color: var(--c); }
.la-pj { margin-top: 10mm; font-size: 9pt; color: #4A5658; }
.la-vide { color: #B9763F; font-style: italic; }
""",
    },
    {
        "slug": "bandeau", "nom": "Bandeau", "usage": "Entreprises, banques, cabinets",
        "description": "Grand bandeau de couleur avec nom et coordonnées, corps aéré, signature alignée à gauche.",
        "reglages": {"suivre_cv": True, "couleur": "#1F2E5C", "couleur2": "#E2BF74", "titres": "Manrope", "texte": "Inter", "taille": 10.5},
        "html": """<header class="lb-bandeau">
  {% if visuel %}<img class="lb-photo" src="{{ visuel }}" alt="{{ nom }}">{% endif %}
  <div class="lb-identite">
    <p class="lb-nom">{{ nom }}</p>
    {% if titre_pro %}<p class="lb-titre">{{ titre_pro }}</p>{% endif %}
  </div>
  <ul class="lb-coord">
    {% if telephone %}<li>{{ telephone }}</li>{% endif %}
    <li>{{ email }}</li>
    {% if ville_nom %}<li>{{ ville_nom }}{% if pays_nom %}, {{ pays_nom }}{% endif %}</li>{% endif %}
  </ul>
</header>

<div class="lb-contenu">
  <div class="lb-haut">
    <p class="lb-date">{% if lettre.lieu_redaction %}{{ lettre.lieu_redaction }}, {% endif %}{{ date_affichee|date:"j F Y" }}</p>
    <div class="lb-dest">
      <p class="lb-a">{% if en %}To{% else %}À l'attention de{% endif %}</p>
      {% if lettre.destinataire_nom %}<b>{{ lettre.destinataire_nom }}</b><br>{% endif %}
      {% if lettre.destinataire_fonction %}{{ lettre.destinataire_fonction }}<br>{% endif %}
      {{ lettre.entreprise }}{% if lettre.destinataire_adresse %}<br>{{ lettre.destinataire_adresse|linebreaksbr }}{% endif %}
    </div>
  </div>

  <h1 class="lb-objet">{{ lettre.objet }}</h1>
  {% if lettre.reference_offre %}<p class="lb-ref">{{ t.reference }} {{ lettre.reference_offre }}</p>{% endif %}

  <p class="lb-appel">{{ lettre.formule_appel }}</p>
  <div class="lb-corps">{% for p in paragraphes %}<p>{{ p.contenu|linebreaksbr }}</p>{% empty %}<p>{{ t.vide }}</p>{% endfor %}</div>
  <p class="lb-politesse">{{ lettre.formule_politesse }}</p>

  <div class="lb-signature">
    {% if lettre.signature %}<img src="{{ lettre.signature.url }}" alt="Signature">{% endif %}
    <b>{{ nom }}</b>
  </div>
  {% if lettre.pieces_jointes %}<p class="lb-pj">{{ t.pj }} {{ lettre.pieces_jointes }}</p>{% endif %}
</div>
""",
        "css": """.page { padding: 0; }
.lb-bandeau { display: flex; align-items: center; gap: 7mm; padding: 14mm 20mm 12mm; background: var(--c); color: #fff; }
.lb-photo { width: 24mm; height: 24mm; border-radius: 50%; object-fit: cover; border: .8mm solid var(--c2); }
.lb-identite { flex: 1; }
.lb-nom { font-family: var(--titres); font-size: 22pt; font-weight: 700; letter-spacing: -.01em; line-height: 1.05; }
.lb-titre { margin-top: 1.5mm; color: var(--c2); font-size: 11pt; }
.lb-coord { list-style: none; padding: 0; margin: 0; font-size: 9pt; line-height: 1.7; text-align: right; opacity: .92; }
.lb-contenu { padding: 12mm 20mm 16mm; }
.lb-haut { display: flex; justify-content: space-between; gap: 10mm; align-items: flex-start; }
.lb-date { font-size: 9.5pt; color: #5A6575; }
.lb-dest { width: 80mm; font-size: 10pt; line-height: 1.5; padding-left: 4mm; border-left: .6mm solid var(--c2); }
.lb-a { font-size: 8.5pt; color: #5A6575; margin-bottom: 1mm; }
.lb-objet { margin-top: 12mm; font-family: var(--titres); font-size: 13pt; font-weight: 700; color: var(--c); line-height: 1.3; }
.lb-ref { font-size: 9pt; color: #5A6575; margin-top: 1mm; }
.lb-appel { margin-top: 8mm; }
.lb-corps p { margin-top: 3.8mm; text-align: justify; hyphens: auto; }
.lb-politesse { margin-top: 5mm; }
.lb-signature { margin-top: 12mm; }
.lb-signature img { max-height: 18mm; max-width: 55mm; display: block; margin-bottom: 2mm; }
.lb-signature b { font-family: var(--titres); font-size: 12pt; color: var(--c); }
.lb-pj { margin-top: 10mm; font-size: 9pt; color: #5A6575; }
""",
    },
    {
        "slug": "elegance", "nom": "Élégance", "usage": "Institutions, recherche, postes de direction",
        "description": "En-tête centré avec monogramme, filets fins, typographie à empattements.",
        "reglages": {"suivre_cv": False, "couleur": "#2B2D42", "couleur2": "#9A7B4F", "titres": "Cormorant Garamond", "texte": "Source Serif 4", "taille": 10.5},
        "html": """<header class="lx-entete">
  <p class="lx-mono" aria-hidden="true">{{ initiales }}</p>
  <p class="lx-nom">{{ nom }}</p>
  {% if titre_pro %}<p class="lx-titre">{{ titre_pro }}</p>{% endif %}
  <p class="lx-coord">{% if telephone %}{{ telephone }} · {% endif %}{{ email }}{% if ville_nom %} · {{ ville_nom }}{% endif %}</p>
</header>

<div class="lx-meta">
  <div class="lx-dest">
    {% if lettre.destinataire_nom %}{{ lettre.destinataire_nom }}<br>{% endif %}
    {% if lettre.destinataire_fonction %}<i>{{ lettre.destinataire_fonction }}</i><br>{% endif %}
    {{ lettre.entreprise }}{% if lettre.destinataire_adresse %}<br>{{ lettre.destinataire_adresse|linebreaksbr }}{% endif %}
  </div>
  <p class="lx-date">{% if lettre.lieu_redaction %}{{ lettre.lieu_redaction }}, {% endif %}{% if not en %}le {% endif %}{{ date_affichee|date:"j F Y" }}</p>
</div>

<p class="lx-objet"><span>{{ t.objet }}</span> {{ lettre.objet }}{% if lettre.reference_offre %} <small>({{ t.reference }} {{ lettre.reference_offre }})</small>{% endif %}</p>

<p class="lx-appel">{{ lettre.formule_appel }}</p>
<div class="lx-corps">{% for p in paragraphes %}<p>{{ p.contenu|linebreaksbr }}</p>{% empty %}<p>{{ t.vide }}</p>{% endfor %}</div>
<p class="lx-politesse">{{ lettre.formule_politesse }}</p>

<div class="lx-signature">
  {% if lettre.signature %}<img src="{{ lettre.signature.url }}" alt="Signature">{% endif %}
  <b>{{ nom }}</b>
</div>
{% if lettre.pieces_jointes %}<p class="lx-pj">{{ t.pj }} {{ lettre.pieces_jointes }}</p>{% endif %}
""",
        "css": """.page { padding: 16mm 24mm 18mm; }
.lx-entete { text-align: center; padding-bottom: 6mm; border-bottom: .3mm solid var(--c2); }
.lx-mono { display: inline-grid; place-items: center; width: 14mm; height: 14mm; border: .3mm solid var(--c2); border-radius: 50%; font-family: var(--titres); font-size: 13pt; color: var(--c2); letter-spacing: .05em; }
.lx-nom { margin-top: 3mm; font-family: var(--titres); font-size: 24pt; font-weight: 500; color: var(--c); letter-spacing: .02em; }
.lx-titre { font-style: italic; color: #555B66; margin-top: .5mm; }
.lx-coord { margin-top: 2mm; font-size: 9pt; color: #555B66; letter-spacing: .02em; }
.lx-meta { display: flex; justify-content: space-between; gap: 10mm; margin-top: 12mm; align-items: flex-start; }
.lx-dest { font-size: 10pt; line-height: 1.55; }
.lx-date { font-size: 10pt; color: #555B66; white-space: nowrap; }
.lx-objet { margin-top: 12mm; font-weight: 600; }
.lx-objet span { font-family: var(--titres); font-style: italic; font-weight: 500; color: var(--c2); }
.lx-objet small { font-weight: 400; color: #555B66; }
.lx-appel { margin-top: 7mm; }
.lx-corps p { margin-top: 3.4mm; text-align: justify; hyphens: auto; text-indent: 6mm; }
.lx-politesse { margin-top: 5mm; text-indent: 6mm; }
.lx-signature { margin: 12mm 0 0 auto; width: 70mm; text-align: center; }
.lx-signature img { max-height: 18mm; max-width: 60mm; display: block; margin: 0 auto 2mm; }
.lx-signature b { font-family: var(--titres); font-size: 14pt; font-weight: 500; color: var(--c); }
.lx-pj { margin-top: 12mm; font-size: 9pt; color: #555B66; font-style: italic; }
""",
    },
]


def importer_base(auteur=None, publier_aussi=False):
    from .models import ThemeLettre
    crees = []
    for i, d in enumerate(BASE):
        if ThemeLettre.objects.filter(slug=d["slug"]).exists():
            continue
        t = ThemeLettre.objects.create(slug=d["slug"], nom=d["nom"], usage=d["usage"], description=d["description"],
                                       html=d["html"], css=d["css"], reglages=d["reglages"], ordre=i, auteur=auteur)
        if publier_aussi:
            publier(t, auteur, "Mise en page de départ")
        crees.append(t)
    return crees
