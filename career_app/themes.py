"""Moteur des thèmes de portfolio conçus dans le studio.

    modele_actif(portfolio, ...)  → réglages à appliquer (thème publié, essai, ou modèle intégré)
    rendre(code, contexte)        → HTML du thème pour un profil donné
    audit(theme)                  → contrôle qualité avant publication (contraste, accessibilité, robustesse)
    profil_demo(niveau)           → profils fictifs « complet » et « débutant » pour tester un thème
    importer_integres(auteur)     → les 40 modèles de base deviennent des thèmes modifiables
    vignette(request, theme)      → capture PNG du thème pour la galerie
    recommander(profil, themes)   → thèmes les plus proches du métier de l'utilisateur
"""
import hashlib
import io
import logging
import re
import unicodedata
from datetime import date

from django.core.files.base import ContentFile
from django.template import TemplateSyntaxError, engines
from django.utils.text import slugify

from . import modeles_portfolio as mp
from . import portfolio as pf

journal = logging.getLogger(__name__)

ICONES_STYLES = [("trait", "Trait fin"), ("plein", "Plein"), ("arrondi", "Trait épais arrondi")]


# ---------------------------------------------------------------------------
# Réglages d'un thème
# ---------------------------------------------------------------------------
def reglages_complets(r, famille="dossier"):
    """Réglages du thème complétés par ceux de sa famille (rien ne manque jamais au rendu)."""
    fam = mp.FAMILLES.get(famille) or mp.FAMILLES["dossier"]
    r = dict(r or {})
    jetons = {k: fam[k] for k in ("fond", "surface", "encre", "doux", "trait")}
    jetons.update({k: v for k, v in (r.get("jetons") or {}).items() if re.fullmatch(r"#[0-9A-Fa-f]{6}", str(v))})
    sombre = dict(mp.SOMBRE)
    sombre.update({k: v for k, v in (r.get("jetons_sombre") or {}).items() if re.fullmatch(r"#[0-9A-Fa-f]{6}", str(v))})
    palettes = [p for p in (r.get("palettes") or []) if isinstance(p, (list, tuple)) and len(p) == 2] or [["#1E4D5C", "#D9A441"]]
    return {
        "jetons": jetons, "jetons_sombre": sombre, "palettes": palettes,
        "titres": r.get("titres") or fam["titres"], "texte": r.get("texte") or fam["texte"],
        "mono": r.get("mono") or fam.get("mono", ""), "icones": r.get("icones") or "trait",
        "rayon": int(r.get("rayon", 10) or 0), "mode": r.get("mode") if r.get("mode") in ("clair", "sombre") else "clair",
        "sombre_possible": r.get("sombre_possible", True), "libelles": r.get("libelles") or {},
        "ordre": r.get("ordre") or fam["ordre"],
    }


def modele_depuis_theme(theme, brouillon=False, palette=None, mode=None):
    """Dictionnaire au même format que modeles_portfolio.modele_de()."""
    r = reglages_complets(theme.reglages if brouillon else theme.reglages_publies, theme.famille)
    mode = mode if mode in ("clair", "sombre") and r["sombre_possible"] else r["mode"]
    p, s = r["palettes"][palette if isinstance(palette, int) and 0 <= palette < len(r["palettes"]) else 0]
    return {
        "slug": theme.slug, "nom": theme.nom, "secteur": theme.secteur, "famille": theme.famille,
        "famille_info": mp.FAMILLES.get(theme.famille, mp.FAMILLES["dossier"]),
        "principale": p, "secondaire": s, "jetons": r["jetons_sombre"] if mode == "sombre" else r["jetons"],
        "mode_actif": mode, "mode": r["mode"], "titres": r["titres"], "texte": r["texte"], "mono": r["mono"],
        "libelles": r["libelles"], "ordre": r["ordre"], "icones": r["icones"], "rayon": r["rayon"],
        "palettes": r["palettes"], "theme": theme, "brouillon": brouillon, "conseil": "", "accroche": "",
        "html": theme.html if brouillon else theme.html_publie,
        "css": theme.css if brouillon else theme.css_publie,
        "js": theme.js if brouillon else theme.js_publie,
    }


def modele_actif(p, essai_theme=None, essai_modele=None, brouillon=False, palette=None):
    """Thème publié choisi par l'utilisateur, sinon modèle intégré ; l'essai prime (aperçu)."""
    from .models import ThemePortfolio
    opts = getattr(p, "options", None) or {}
    slug = essai_theme or (None if essai_modele else opts.get("theme"))
    if slug:
        qs = ThemePortfolio.objects.filter(slug=slug)
        if not brouillon:
            qs = qs.filter(statut=ThemePortfolio.Statut.PUBLIE)
        theme = qs.first()
        if theme:
            if essai_theme:
                return modele_depuis_theme(theme, brouillon, palette)
            return modele_depuis_theme(theme, False, opts.get("palette") if palette is None else palette, opts.get("mode"))
    m = mp.modele_de(p, essai_modele)
    m.setdefault("icones", "trait")
    m.setdefault("rayon", 10)
    m.setdefault("html", "")
    m.setdefault("css", "")
    m.setdefault("js", "")
    return m


# ---------------------------------------------------------------------------
# Rendu
# ---------------------------------------------------------------------------
class ErreurTheme(Exception):
    def __init__(self, message, ligne=None):
        super().__init__(message)
        self.message, self.ligne = message, ligne


_cache = {}


def compiler(code):
    if re.search(r"{%\s*extends\b", code or ""):
        raise ErreurTheme("Un thème ne peut pas utiliser {% extends %} : la page est déjà fournie par la plateforme.")
    cle = hashlib.sha256((code or "").encode()).hexdigest()
    if cle not in _cache:
        try:
            _cache[cle] = engines["django"].from_string(code or "")
        except TemplateSyntaxError as e:
            info = getattr(e, "template_debug", None) or {}
            raise ErreurTheme(f"Erreur de syntaxe : {e}", info.get("line"))
        if len(_cache) > 200:
            _cache.pop(next(iter(_cache)))
    return _cache[cle]


def rendre(code, contexte, request=None):
    gabarit = compiler(code)
    try:
        return gabarit.render(contexte, request)
    except ErreurTheme:
        raise
    except Exception as e:
        info = getattr(e, "template_debug", None) or {}
        raise ErreurTheme(f"{type(e).__name__} : {e}", info.get("line"))


# ---------------------------------------------------------------------------
# Contrôle qualité
# ---------------------------------------------------------------------------
def _lum(c):
    r, g, b = (int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contraste(c1, c2):
    a, b = sorted((_lum(c1), _lum(c2)), reverse=True)
    return round((a + 0.05) / (b + 0.05), 2)


def audit(theme, rendus, brouillon=True):
    """rendus : {"complet": html | ErreurTheme, "debutant": ..., "reel": ...}. Renvoie une liste de points."""
    points = []

    def point(niveau, titre, detail=""):
        points.append({"niveau": niveau, "titre": titre, "detail": detail})

    r = reglages_complets(theme.reglages if brouillon else theme.reglages_publies, theme.famille)
    for nom, rendu in rendus.items():
        libelle = {"complet": "profil complet", "debutant": "profil débutant", "reel": "votre profil"}.get(nom, nom)
        if isinstance(rendu, ErreurTheme):
            point("erreur", f"Le thème plante avec un {libelle}",
                  rendu.message + (f" (ligne {rendu.ligne})" if rendu.ligne else ""))
        else:
            point("ok", f"S'affiche correctement avec un {libelle}")

    for mode, j in (("clair", r["jetons"]), ("sombre", r["jetons_sombre"])):
        if mode == "sombre" and not r["sombre_possible"]:
            continue
        c = contraste(j["encre"], j["fond"])
        point("ok" if c >= 7 else "avertissement" if c >= 4.5 else "erreur",
              f"Lisibilité du texte ({mode}) : {c}:1", "Minimum 4,5:1, idéal 7:1." if c < 7 else "")
        c2 = contraste(j["doux"], j["fond"])
        if c2 < 4.5:
            point("avertissement" if c2 >= 3 else "erreur", f"Texte secondaire peu lisible ({mode}) : {c2}:1",
                  "Assombrissez la couleur « doux » (4,5:1 conseillé).")
    for p, s in r["palettes"]:
        meilleur = max(contraste(p, "#FFFFFF"), contraste(p, "#14161A"))
        if meilleur < 4.5:
            point("avertissement", f"Palette {p} : texte des boutons peu lisible ({meilleur}:1)",
                  "Choisissez une couleur principale plus franche.")
        if contraste(p, r["jetons"]["fond"]) < 1.6:
            point("avertissement", f"Palette {p} : la couleur principale se confond avec le fond")

    html = next((x for x in rendus.values() if isinstance(x, str)), "")
    css = theme.css if brouillon else theme.css_publie
    code = theme.html if brouillon else theme.html_publie
    if html:
        n_h1 = len(re.findall(r"<h1[\s>]", html))
        if n_h1 != 1:
            point("avertissement", f"{n_h1} titre(s) principal(aux) <h1>", "Un seul <h1> par page aide Google et les lecteurs d'écran.")
        sans_alt = len(re.findall(r"<img(?![^>]*\balt=)[^>]*>", html))
        if sans_alt:
            point("erreur", f"{sans_alt} image(s) sans texte alternatif (alt)")
        if "http://" in re.sub(r'xmlns="http://[^"]+"|http://www\.w3\.org[^"\s]*', "", html):
            point("avertissement", "Adresse en http:// non sécurisée dans le thème")
        if 'id="contact"' not in html and "#contact" in html:
            point("avertissement", "Les liens « #contact » ne mènent nulle part", "Gardez la section Contact ou un élément id=\"contact\".")
        for src in re.findall(r'<script[^>]+src="([^"]+)"', html):
            if not re.search(r"googletagmanager|plausible\.io|youtube|vimeo", src):
                point("avertissement", "Script externe chargé par le thème", src[:80])
        if "<form" in html and "csrfmiddlewaretoken" not in html:
            point("erreur", "Formulaire sans jeton CSRF", "Ajoutez {% csrf_token %} dans chaque <form method=\"post\">.")
        poids = len(html.encode()) // 1024
        if poids > 400:
            point("avertissement", f"Page lourde ({poids} Ko de HTML)", "Pensez aux connexions mobiles lentes.")
    if code.strip() and css.strip() and "@media" not in css:
        point("avertissement", "Aucune règle @media dans la feuille de style", "Vérifiez l'affichage sur téléphone.")
    if re.search(r"position\s*:\s*fixed", css or "") and "@media print" not in css:
        point("avertissement", "Élément fixe : vérifiez la version imprimée / PDF")
    ordre = {"erreur": 0, "avertissement": 1, "ok": 2}
    points.sort(key=lambda x: ordre[x["niveau"]])
    return points


def bloquant(points):
    return [p for p in points if p["niveau"] == "erreur"]


# ---------------------------------------------------------------------------
# Profils de démonstration (pour concevoir et tester un thème)
# ---------------------------------------------------------------------------
def _image_demo(texte, couleur, taille=(1600, 1000)):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", taille, couleur)
    d = ImageDraw.Draw(im)
    l, h = taille
    for i in range(0, l, l // 12):
        d.rectangle([i, int(h * .55) - (i * 7 % int(h * .35)), i + l // 20, h], fill=tuple(min(255, c + 60) for c in couleur))
    d.ellipse([int(l * .68), int(h * .12), int(l * .9), int(h * .47)], fill=tuple(min(255, c + 110) for c in couleur))
    tampon = io.BytesIO()
    im.save(tampon, "JPEG", quality=82)
    return ContentFile(tampon.getvalue(), name=f"{slugify(texte)[:40] or 'demo'}.jpg")


def profil_demo(niveau="complet"):
    """Crée (une seule fois) un profil fictif riche ou débutant, avec son portfolio."""
    from django.contrib.auth import get_user_model
    from .models import (Certification, Competence, Experience, Formation, GroupeCompetence, ImageProjet, Langue,
                         Portfolio, Profil, Projet, Realisation, Service, Temoignage)
    User = get_user_model()
    nom_u = f"demo-portfolio-{niveau}"
    u, cree = User.objects.get_or_create(username=nom_u, defaults={
        "first_name": "Mireille" if niveau == "complet" else "Junior", "last_name": "Etoga" if niveau == "complet" else "Mbarga",
        "email": f"{nom_u}@exemple.cm", "is_active": False})
    profil = Profil.objects.filter(utilisateur=u).first()
    if profil and not cree:
        return profil
    profil = profil or Profil.objects.create(
        utilisateur=u, titre="Responsable de programmes" if niveau == "complet" else "Jeune diplômé en gestion",
        resume=("Dix ans à concevoir et piloter des programmes de santé et d'éducation en Afrique centrale. "
                "J'aime les équipes de terrain, les données fiables et les résultats qui se voient dans la vie des gens. "
                "Anglais courant, à l'aise avec les bailleurs comme avec les communautés.") if niveau == "complet"
        else "Diplômé en gestion, motivé et curieux, je cherche un premier poste pour apprendre vite.",
        telephone="+237 699 00 00 00", email_public=f"{nom_u}@exemple.cm",
        linkedin="https://www.linkedin.com/in/exemple" if niveau == "complet" else "",
    )
    if niveau == "complet":
        profil.photo.save("portrait-demo.jpg", _image_demo("portrait", (92, 70, 58), (900, 1100)), save=True)
    g1 = GroupeCompetence.objects.create(profil=profil, nom="Gestion de programme", ordre=1)
    g2 = GroupeCompetence.objects.create(profil=profil, nom="Outils", ordre=2)
    comps = []
    for nom, g, niv, ans in ([("Cadre logique", g1, 4, 8), ("Gestion budgétaire", g1, 3, 6), ("Suivi-évaluation", g1, 4, 9),
                              ("Plaidoyer", g1, 3, 5), ("KoboToolbox", g2, 4, 6), ("Power BI", g2, 3, 3), ("Excel avancé", g2, 4, 10)]
                             if niveau == "complet" else [("Excel", g2, 2, 1), ("Communication", g1, 3, 2)]):
        comps.append(Competence.objects.create(profil=profil, nom=nom, groupe=g, niveau=niv, annees_pratique=ans))
    exps = [("Responsable de programmes", "Plan International", "Yaoundé", date(2020, 3, 1), None, True, "Pilotage de 3 programmes éducation (2,4 M€), équipe de 18 personnes."),
            ("Chargée de suivi-évaluation", "UNICEF", "Maroua", date(2016, 6, 1), date(2020, 2, 1), False, "Système de suivi de 40 indicateurs dans 12 districts."),
            ("Assistante de projet", "Croix-Rouge camerounaise", "Douala", date(2014, 1, 1), date(2016, 5, 1), False, "Appui logistique et rapports aux bailleurs.")]
    if niveau != "complet":
        exps = [("Stagiaire en gestion", "Brasseries du Cameroun", "Douala", date(2025, 2, 1), date(2025, 7, 1), False, "Suivi des stocks et tableaux de bord hebdomadaires.")]
    for i, (poste, ent, lieu, d1, d2, en_cours, missions) in enumerate(exps):
        e = Experience.objects.create(profil=profil, poste=poste, entreprise=ent, lieu=lieu, date_debut=d1, date_fin=d2,
                                      en_cours=en_cours, missions=missions, ordre=i)
        e.competences_utilisees.set(comps[:3])
        if i == 0 and niveau == "complet":
            Realisation.objects.create(experience=e, texte="d'enfants scolarisés dans les zones du programme", valeur=34, unite="%")
            Realisation.objects.create(experience=e, texte="bénéficiaires directs", valeur=52000, unite="")
    Formation.objects.create(profil=profil, etablissement="Université de Yaoundé II", diplome="Master en gestion de projets" if niveau == "complet" else "Licence en gestion",
                             domaine="Gestion", date_debut=date(2011 if niveau == "complet" else 2022, 10, 1), date_fin=date(2013 if niveau == "complet" else 2025, 7, 1))
    Langue.objects.create(profil=profil, nom="Français", niveau="maternelle")
    Langue.objects.create(profil=profil, nom="Anglais", niveau="C1" if niveau == "complet" else "B1")
    if niveau == "complet":
        Certification.objects.create(profil=profil, intitule="PMP", organisme="PMI", date_obtention=date(2019, 5, 1))
        couleurs = [(30, 77, 92), (192, 138, 62), (40, 79, 56), (70, 40, 75)]
        for i, (nom, client, desc) in enumerate([
            ("Écoles ouvertes à l'Extrême-Nord", "Plan International", "Rouvrir 46 écoles fermées par l'insécurité, avec les communautés."),
            ("Tableau de bord santé maternelle", "UNICEF", "40 indicateurs suivis chaque semaine dans 12 districts."),
            ("Formation de 300 enquêteurs", "INS Cameroun", "Collecte mobile hors ligne pour l'enquête nationale."),
            ("Campagne de plaidoyer #ÉcoleDAbord", "Coalition éducation", "Mobiliser parlementaires et médias pour le budget de l'éducation."),
        ]):
            pr = Projet.objects.create(profil=profil, nom=nom, slug=slugify(nom)[:140], client=client, description=desc,
                                       role="Cheffe de projet", contexte="Une région touchée par l'insécurité, des écoles fermées depuis 2015.",
                                       probleme="Les enfants perdaient des années de scolarité.", demarche="Diagnostic avec les communautés, plan de sécurité, recrutement d'enseignants locaux.",
                                       resultats="46 écoles rouvertes, 18 000 enfants de retour en classe.", est_publie=True, est_phare=i == 0,
                                       date_debut=date(2021 - i, 1, 1), ordre=i, video="https://youtu.be/dQw4w9WgXcQ" if i == 0 else "")
            pr.competences_utilisees.set(comps[i % 3:i % 3 + 3])
            for k in range(2 if i < 2 else 1):
                ImageProjet.objects.create(projet=pr, image=_image_demo(f"{nom}-{k}", couleurs[(i + k) % 4]), est_couverture=k == 0,
                                           ordre=k, texte_alternatif=nom)
            Realisation.objects.create(projet=pr, texte="enfants de retour à l'école" if i == 0 else "indicateurs suivis", valeur=18000 if i == 0 else 40, unite="")
        Temoignage.objects.create(profil=profil, auteur_nom="Jean-Paul Nkoulou", auteur_poste="Directeur pays", auteur_entreprise="Plan International",
                                  texte="Mireille transforme des situations bloquées en résultats concrets. Une leader respectée par les équipes comme par les bailleurs.",
                                  note=5, autorisation_publication=True, visible=True)
        Temoignage.objects.create(profil=profil, auteur_nom="Awa Diallo", auteur_poste="Spécialiste éducation", auteur_entreprise="UNICEF",
                                  texte="Rigoureuse, pédagogue et d'une grande humanité sur le terrain.", autorisation_publication=True, visible=True)
        Service.objects.create(profil=profil, titre="Conception de programmes", description="Du diagnostic au cadre logique et au budget.", tarif_indicatif="Sur devis")
        Service.objects.create(profil=profil, titre="Évaluation de projets", description="Évaluations à mi-parcours et finales, méthodes mixtes.", tarif_indicatif="À partir de 1 500 000 FCFA")
    from . import portfolio as pf
    port = pf.portfolio_de(profil)
    port.titre_accueil = ("Je conçois des programmes qui changent durablement la vie des enfants."
                          if niveau == "complet" else "Jeune diplômé prêt à apprendre et à m'investir.")
    port.slug = f"demo-{niveau}"
    port.indexable = False
    port.save()
    return profil


# ---------------------------------------------------------------------------
# Thèmes de départ : les 40 modèles intégrés deviennent modifiables
# ---------------------------------------------------------------------------
CORPS_DEFAUT = """{%% comment %%}
  Thème « %(nom)s » — famille %(famille)s.
  Composants disponibles : _hero, _section, _faits, _boutons, _reseaux, _cv, _galerie, _video.
  Remplacez un include par votre propre code pour personnaliser cette partie.
{%% endcomment %%}
%(corps)s
"""

CORPS_FAMILLE = {
    "dossier": """<div class="dossier">
  <aside class="dossier-cote">
    <div class="dossier-cote-int">
      {% if visuel %}<img src="{{ visuel }}" alt="{{ nom }}" class="dossier-photo">{% endif %}
      <p class="dossier-nom">{{ nom }}</p>
      <p class="dossier-titre">{{ profil.titre }}</p>
      {% include "portfolio/public/_faits.html" %}
      {% include "portfolio/public/_boutons.html" %}
      <nav class="dossier-menu pas-imprime" aria-label="Sections">{% for s in menu %}<a href="#{{ s.ancre }}">{{ s.titre }}</a>{% endfor %}<a href="#contact">{{ t.contact }}</a></nav>
      {% include "portfolio/public/_reseaux.html" %}
    </div>
  </aside>
  <div class="dossier-corps">
    <section class="h-dossier">
      <h1>{{ portfolio.titre_accueil }}</h1>
      {% if portfolio.sous_titre_accueil %}<p class="h-dossier-sous">{{ portfolio.sous_titre_accueil }}</p>{% endif %}
      {% if chiffres %}<div class="kpi">{% for r in chiffres|slice:":3" %}<div><b>{{ r.valeur|floatformat:"-2" }}{% if r.unite %}<small>{{ r.unite }}</small>{% endif %}</b><span>{{ r.texte }}</span><em>{{ r.source }}</em></div>{% endfor %}</div>{% endif %}
    </section>
    {% for s in sections %}{% include "portfolio/public/_section.html" %}{% endfor %}
  </div>
</div>""",
}
CORPS_GENERIQUE = """{% include "portfolio/public/_hero.html" %}

{% for s in sections %}
  {% include "portfolio/public/_section.html" %}
{% endfor %}"""


def css_famille(famille):
    """Le bloc CSS propre à une famille, extrait de _familles.css, pour servir de point de départ."""
    from django.template.loader import get_template
    try:
        source = get_template("portfolio/public/_familles.css").template.source
    except Exception:
        return ""
    noms = {"dossier": "DOSSIER", "vitrine": "VITRINE", "code": "CODE", "academique": "ACADÉMIQUE", "atelier": "ATELIER",
            "cabinet": "CABINET", "scene": "SCÈNE", "impact": "IMPACT", "soin": "SOIN", "terrain": "TERRAIN"}
    m = re.search(r"/\* ===== %s ===== \*/(.*?)(?=/\* ===== |/\* Mode sombre)" % re.escape(noms.get(famille, "")), source, re.S)
    return ("/* Styles de la famille « %s » : modifiez-les librement. */\n" % famille
            + (m.group(1).strip("\n") if m else "")) + "\n"


def theme_depuis_modele(m, auteur=None):
    from .models import ThemePortfolio
    fam = mp.FAMILLES[m["famille"]]
    corps = CORPS_FAMILLE.get(m["famille"], CORPS_GENERIQUE)
    reglages = {
        "palettes": [[m["principale"], m["secondaire"]]] + [list(x) for x in pf.PALETTES if x[0] != m["principale"]][:3],
        "titres": m["titres"] or fam["titres"], "texte": m["texte"] or fam["texte"], "mono": fam.get("mono", ""),
        "jetons": {k: fam[k] for k in ("fond", "surface", "encre", "doux", "trait")}, "jetons_sombre": dict(mp.SOMBRE),
        "mode": m["mode"], "sombre_possible": True, "icones": "trait", "rayon": 10,
        "libelles": m["libelles"], "ordre": m["ordre"] or fam["ordre"],
    }
    html = CORPS_DEFAUT % {"nom": m["nom"], "famille": fam["nom"], "corps": corps}
    css = css_famille(m["famille"])
    theme, _ = ThemePortfolio.objects.update_or_create(slug=m["slug"], defaults={
        "nom": m["nom"], "secteur": m["secteur"], "famille": m["famille"], "description": fam["idee"],
        "mots_cles": f"{m['secteur']} {m['nom']} {m['accroche']}".lower()[:300],
        "html": html, "css": css, "js": "", "reglages": reglages, "auteur": auteur,
    })
    return theme


def reparer_commentaires(theme):
    """Ancien en-tête {# … #} sur plusieurs lignes (affiché en clair par Django) → {% comment %}."""
    changes = False
    for champ in ("html", "html_publie"):
        code = getattr(theme, champ) or ""
        m = re.match(r"\{#(.*?)#\}", code, re.S)
        if m and "\n" in m.group(1):
            setattr(theme, champ, "{% comment %}" + m.group(1) + "{% endcomment %}" + code[m.end():])
            changes = True
    if changes:
        theme.save(update_fields=["html", "html_publie"])
    return changes


def importer_integres(auteur=None, publier=False, request=None):
    from .models import ThemePortfolio
    themes = []
    for i, m in enumerate(mp.MODELES):
        existe = ThemePortfolio.objects.filter(slug=m["slug"]).exists()
        if existe:
            continue
        t = theme_depuis_modele(m, auteur)
        t.ordre = i
        t.save(update_fields=["ordre"])
        if publier:
            publier_theme(t, auteur, "Import des modèles de base")
        themes.append(t)
    return themes


def publier_theme(theme, auteur=None, note=""):
    from django.utils import timezone
    from .models import VersionThemePortfolio
    theme.html_publie, theme.css_publie, theme.js_publie = theme.html, theme.css, theme.js
    theme.reglages_publies = dict(theme.reglages or {})
    theme.version += 1
    theme.statut = theme.Statut.PUBLIE
    theme.date_publication = timezone.now()
    theme.save()
    VersionThemePortfolio.objects.create(theme=theme, numero=theme.version, html=theme.html, css=theme.css,
                                         js=theme.js, reglages=theme.reglages, note=note[:200], auteur=auteur)
    return theme


# ---------------------------------------------------------------------------
# Vignette (capture de la page avec le profil complet)
# ---------------------------------------------------------------------------
def vignette(request, theme, html):
    from .pdf_cv import _chromium
    base = request.build_absolute_uri("/")
    page = html.replace("<head>", f'<head><base href="{base}">', 1)
    octets = _chromium.pdf(page, base, image={"largeur": 1280, "hauteur": 860})
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(octets)).convert("RGB")
        im.thumbnail((960, 645))
        sortie = io.BytesIO()
        im.save(sortie, "JPEG", quality=82, optimize=True)
        octets = sortie.getvalue()
    except Exception:
        pass
    if theme.vignette:
        theme.vignette.delete(save=False)
    theme.vignette.save(f"{theme.slug}-v{theme.version}.jpg", ContentFile(octets), save=True)


# ---------------------------------------------------------------------------
# Recommandations
# ---------------------------------------------------------------------------
def _mots(texte):
    t = unicodedata.normalize("NFD", (texte or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return {w for w in re.findall(r"[a-z]{4,}", t)}


def recommander(profil, themes, nombre=3):
    textes = [profil.titre, profil.resume] + [f"{e.poste} {e.secteur}" for e in profil.experiences.all()[:6]]
    mots = _mots(" ".join(x or "" for x in textes))
    scores = []
    for t in themes:
        cible = _mots(f"{t.mots_cles} {t.secteur} {t.nom}")
        commun = len(mots & cible)
        if commun:
            scores.append((commun, t))
    scores.sort(key=lambda x: -x[0])
    return [t for _, t in scores[:nombre]]
