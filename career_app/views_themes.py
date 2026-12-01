"""22. STUDIO DES THÈMES DE PORTFOLIO (super-administrateurs, ou permission « change_themeportfolio »)

    GET  studio/themes/                              galerie des thèmes, import des modèles de base
    POST studio/themes/nouveau/                      nouveau thème (vide, depuis une famille ou un thème)
    GET  studio/themes/<pk>/                         éditeur : HTML, CSS, JS, réglages, aide, aperçu en direct
    POST studio/themes/<pk>/enregistrer/             enregistre le brouillon
    GET  studio/themes/<pk>/apercu/                  rendu du brouillon (profil complet, débutant ou le vôtre)
    POST studio/themes/<pk>/controler/               contrôle qualité
    POST studio/themes/<pk>/publier/                 publie (refusé s'il reste une erreur), vignette générée
    POST studio/themes/<pk>/<action>/                retirer, dupliquer, supprimer
    GET  studio/themes/<pk>/versions/                historique ; POST …/versions/<n>/restaurer/
    GET  studio/themes/<pk>/exporter/                fichier .json ; POST studio/themes/importer/
"""
import json

from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.text import slugify
from django.views import View

from . import modeles_portfolio as mp
from . import portfolio as pf
from . import themes as th
from .templatetags.portfolio_icones import MARQUES, TRACES
ICONES_LISTE = sorted(list(TRACES) + list(MARQUES))
from .models import Portfolio, ThemePortfolio, VersionThemePortfolio
from .views import EspaceUtilisateur, _json_requete
from .views_portfolio import _profil, contexte_public

VARIABLES = [
    ("nom", "Nom complet de la personne"), ("profil.titre", "Titre professionnel"), ("profil.resume", "Paragraphe « À propos »"),
    ("portfolio.titre_accueil", "Accroche"), ("portfolio.sous_titre_accueil", "Phrase d'introduction"),
    ("visuel", "Image d'accueil ou photo de profil (adresse)"), ("faits.annees / .lieu / .langues", "Repères"),
    ("chiffres", "Résultats chiffrés : r.valeur, r.unite, r.texte, r.source"), ("organisations", "o.nom, o.logo"),
    ("sections", "Liste des sections : s.type, s.titre, s.ancre, s.elements"), ("menu", "Sections à mettre dans le menu"),
    ("cvs", "CV publiés : c.libelle, c.url_pdf, c.url_image, c.date"), ("medias.galerie", "Photos et vidéos de la galerie"),
    ("video_presentation", "v.fichier, v.embed, v.miniature"), ("whatsapp / email_contact / telephone", "Moyens de contact"),
    ("cv_principal", "Adresse du CV à télécharger"), ("t.*", "Textes traduits (t.contact, t.cv, t.voir…)"),
    ("m.principale / m.secondaire", "Couleurs ; en CSS : var(--p), var(--s), var(--fond), var(--encre)…"),
    ("icones_style", "Style d'icônes du thème ; {% load portfolio_icones %}{% icone \"whatsapp\" %}"),
]
COMPOSANTS = [
    ("portfolio/public/_hero.html", "En-tête de la famille choisie"), ("portfolio/public/_section.html", "Une section (dans {% for s in sections %})"),
    ("portfolio/public/_faits.html", "Repères : lieu, années, langues, disponibilité"), ("portfolio/public/_boutons.html", "Contact, CV, WhatsApp"),
    ("portfolio/public/_reseaux.html", "Réseaux sociaux"), ("portfolio/public/_cv.html", "CV publiés (vignettes + PDF)"),
    ("portfolio/public/_galerie.html", "Galerie photos et vidéos"), ("portfolio/public/_video.html", "Vidéo de présentation"),
]
EXTRAITS = [
    ("Boucle des sections", '{% for s in sections %}\n  {% include "portfolio/public/_section.html" %}\n{% endfor %}'),
    ("Accroche", "<h1>{{ portfolio.titre_accueil }}</h1>\n{% if portfolio.sous_titre_accueil %}<p>{{ portfolio.sous_titre_accueil }}</p>{% endif %}"),
    ("Photo", '{% if visuel %}<img src="{{ visuel }}" alt="{{ nom }}">{% endif %}'),
    ("Boutons de contact", '{% include "portfolio/public/_boutons.html" %}'),
    ("Chiffres clés", '{% if chiffres %}<div class="kpi">{% for r in chiffres|slice:":4" %}<div><b>{{ r.valeur|floatformat:"-2" }}<small>{{ r.unite }}</small></b><span>{{ r.texte }}</span></div>{% endfor %}</div>{% endif %}'),
    ("Icône", '{% load portfolio_icones %}{% icone "whatsapp" 22 %}'),
    ("Projets (boucle libre)", '{% for s in sections %}{% if s.type == "projets" %}\n<section id="projets">\n  {% for x in s.elements %}\n    <article>{% if x.image_couverture %}<img src="{{ x.image_couverture.image.url }}" alt="{{ x.nom }}">{% endif %}<h3>{{ x.nom }}</h3><p>{{ x.description }}</p></article>\n  {% endfor %}\n</section>\n{% endif %}{% endfor %}'),
    ("Mes CV", '{% include "portfolio/public/_cv.html" %}'),
]


def peut_concevoir(user):
    return user.is_authenticated and (user.is_superuser or user.has_perm("career_app.change_themeportfolio"))


class ConcepteurMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return peut_concevoir(self.request.user)

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            raise Http404
        return super().handle_no_permission()

    def theme(self):
        return get_object_or_404(ThemePortfolio, pk=self.kwargs["pk"])


def _utilisateurs(theme):
    return Portfolio.objects.filter(options__theme=theme.slug).count()


class ThemesStudioView(ConcepteurMixin, EspaceUtilisateur):
    template_name = "studio/themes.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        themes = list(ThemePortfolio.objects.all())
        for t in themes:
            th.reparer_commentaires(t)
        filtre = self.request.GET.get("statut", "")
        for t in themes:
            t.nb_utilisateurs = _utilisateurs(t)
        ctx.update(page="studio-themes", themes=[t for t in themes if not filtre or t.statut == filtre], filtre=filtre,
                   nb={s: sum(1 for t in themes if t.statut == s) for s, _ in ThemePortfolio.Statut.choices},
                   total=len(themes), familles=mp.FAMILLES, modeles_restants=len([m for m in mp.MODELES if not any(t.slug == m["slug"] for t in themes)]),
                   tous=themes)
        return ctx


class ThemeNouveauView(ConcepteurMixin, View):
    def post(self, request):
        d = request.POST
        nom = (d.get("nom") or "Nouveau thème").strip()[:80]
        base = slugify(nom)[:70] or "theme"
        slug, n = base, 2
        while ThemePortfolio.objects.filter(slug=slug).exists():
            slug, n = f"{base}-{n}", n + 1
        depart = d.get("depart", "")
        if depart.startswith("theme:"):
            source = get_object_or_404(ThemePortfolio, pk=depart[6:])
            t = ThemePortfolio.objects.create(nom=nom, slug=slug, secteur=source.secteur, mots_cles=source.mots_cles,
                                              description=source.description, famille=source.famille, html=source.html,
                                              css=source.css, js=source.js, reglages=dict(source.reglages), auteur=request.user)
        else:
            famille = depart if depart in mp.FAMILLES else "dossier"
            modele = next((m for m in mp.MODELES if m["famille"] == famille), mp.MODELES[0])
            t = th.theme_depuis_modele({**modele, "slug": slug, "nom": nom, "secteur": d.get("secteur", "")}, request.user)
            if d.get("vide"):
                t.html = '{# Votre thème : écrivez ici le contenu de la page. Voir l\'onglet Aide. #}\n<header class="mon-entete">\n  <h1>{{ portfolio.titre_accueil }}</h1>\n</header>\n\n{% for s in sections %}\n  {% include "portfolio/public/_section.html" %}\n{% endfor %}\n'
                t.css = "/* Vos styles. Variables : var(--p) var(--s) var(--fond) var(--surface) var(--encre) var(--doux) var(--trait) var(--ft) var(--fx) */\n.mon-entete { padding: 80px 0 40px; text-align: center; }\n@media (max-width: 760px) { .mon-entete { padding: 40px 0 24px; } }\n"
                t.save()
        return redirect("studio-theme", pk=t.pk)


class ThemeEditView(ConcepteurMixin, EspaceUtilisateur):
    template_name = "studio/theme.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        t = self.theme()
        r = th.reglages_complets(t.reglages, t.famille)
        donnees = {"html": t.html, "css": t.css, "js": t.js, "reglages": r,
                   "meta": {"nom": t.nom, "slug": t.slug, "secteur": t.secteur, "mots_cles": t.mots_cles,
                            "description": t.description, "famille": t.famille, "est_premium": t.est_premium, "ordre": t.ordre}}
        ctx.update(page="studio-themes", theme=t, donnees=donnees, familles=mp.FAMILLES, polices=mp.POLICES,
                   types_sections=[(k, v) for k, v in pf.TITRES_EN.items()], libelles_fr=dict(pf.TypeSection.choices),
                   icones_styles=th.ICONES_STYLES, icones=ICONES_LISTE, variables=VARIABLES, composants=COMPOSANTS,
                   extraits=EXTRAITS, nb_utilisateurs=_utilisateurs(t), versions=list(t.versions.all()[:30]))
        return ctx


class ThemeEnregistrerView(ConcepteurMixin, View):
    def post(self, request, pk):
        t = self.theme()
        d = _json_requete(request)
        meta = d.get("meta") or {}
        t.html, t.css, t.js = d.get("html", t.html), d.get("css", t.css), d.get("js", t.js)
        if isinstance(d.get("reglages"), dict):
            t.reglages = d["reglages"]
        for champ, n in (("nom", 80), ("secteur", 120), ("mots_cles", 300), ("description", 250)):
            if champ in meta:
                setattr(t, champ, (meta[champ] or "")[:n])
        if meta.get("famille") in mp.FAMILLES:
            t.famille = meta["famille"]
        if "est_premium" in meta:
            t.est_premium = bool(meta["est_premium"])
        if str(meta.get("ordre", "")).isdigit():
            t.ordre = int(meta["ordre"])
        if t.statut == ThemePortfolio.Statut.RETIRE and d.get("reactiver"):
            t.statut = ThemePortfolio.Statut.BROUILLON
        erreur = None
        try:
            th.compiler(t.html)
        except th.ErreurTheme as e:
            erreur = {"message": e.message, "ligne": e.ligne}
        t.save()
        return JsonResponse({"ok": True, "erreur": erreur, "modifie": t.a_des_modifications,
                             "message": "Brouillon enregistré" + (" (le HTML contient une erreur)" if erreur else "")})


def _portfolio_test(request, qui):
    if qui == "reel":
        return pf.portfolio_de(_profil(request))
    return pf.portfolio_de(th.profil_demo("debutant" if qui == "debutant" else "complet"))


def rendu_brouillon(request, t, qui="complet", palette=None, mode=None, strict=True):
    p = _portfolio_test(request, qui)
    ctx = contexte_public(request, p, apercu=True, essai_theme=t.slug, brouillon=True, palette=palette, strict=strict)
    if mode in ("clair", "sombre"):                      # ambiance demandée dans le studio
        r = th.reglages_complets(t.reglages, t.famille)
        ctx["m"]["jetons"] = r["jetons_sombre"] if mode == "sombre" else r["jetons"]
        ctx["m"]["mode_actif"] = mode
    ctx.update(non_publie=False, studio=True)
    return render_to_string("portfolio/public/site.html", ctx, request)


class ThemeApercuView(ConcepteurMixin, View):
    def get(self, request, pk):
        t = self.theme()
        palette = int(request.GET["palette"]) if (request.GET.get("palette") or "").isdigit() else None
        try:
            html = rendu_brouillon(request, t, request.GET.get("profil", "complet"), palette, request.GET.get("mode"))
        except th.ErreurTheme as e:
            lignes = t.html.splitlines()
            debut = max(0, (e.ligne or 1) - 4)
            extrait = [(i + 1, lignes[i]) for i in range(debut, min(len(lignes), debut + 7))]
            return render(request, "studio/_erreur_theme.html", {"erreur": e, "extrait": extrait}, status=200)
        r = HttpResponse(html)
        r["X-Frame-Options"] = "SAMEORIGIN"
        return r


class ThemeControlerView(ConcepteurMixin, View):
    def post(self, request, pk):
        t = self.theme()
        rendus = {}
        for qui in ("complet", "debutant", "reel"):
            try:
                rendus[qui] = rendu_brouillon(request, t, qui)
            except th.ErreurTheme as e:
                rendus[qui] = e
        points = th.audit(t, rendus)
        return JsonResponse({"ok": True, "points": points, "bloquant": len(th.bloquant(points))})


class ThemePublierView(ConcepteurMixin, View):
    def post(self, request, pk):
        t = self.theme()
        rendus = {}
        for qui in ("complet", "debutant"):
            try:
                rendus[qui] = rendu_brouillon(request, t, qui)
            except th.ErreurTheme as e:
                rendus[qui] = e
        points = th.audit(t, rendus)
        if th.bloquant(points):
            return JsonResponse({"ok": False, "points": points,
                                 "erreur": "Corrigez les erreurs signalées avant de publier."}, status=400)
        th.publier_theme(t, request.user, (_json_requete(request).get("note") or "")[:200])
        try:
            th.vignette(request, t, rendus["complet"])
        except Exception:
            pass
        return JsonResponse({"ok": True, "version": t.version, "points": points,
                             "message": f"Version {t.version} publiée : les utilisateurs du thème la voient maintenant"})


class ThemeActionView(ConcepteurMixin, View):
    def post(self, request, pk, action):
        t = self.theme()
        if action == "retirer":
            t.statut = ThemePortfolio.Statut.RETIRE
            t.save(update_fields=["statut"])
            return JsonResponse({"ok": True, "message": "Thème retiré de la galerie. Ses utilisateurs reviennent au modèle par défaut."})
        if action == "remettre":
            if not t.version:
                return JsonResponse({"ok": False, "erreur": "Publiez d'abord une version."}, status=400)
            t.statut = ThemePortfolio.Statut.PUBLIE
            t.save(update_fields=["statut"])
            return JsonResponse({"ok": True, "message": "Thème de nouveau proposé aux utilisateurs"})
        if action == "dupliquer":
            base = slugify(f"{t.nom} copie")[:70]
            slug, n = base, 2
            while ThemePortfolio.objects.filter(slug=slug).exists():
                slug, n = f"{base}-{n}", n + 1
            c = ThemePortfolio.objects.create(nom=f"{t.nom} (copie)"[:80], slug=slug, secteur=t.secteur, mots_cles=t.mots_cles,
                                              description=t.description, famille=t.famille, html=t.html, css=t.css, js=t.js,
                                              reglages=dict(t.reglages), auteur=request.user)
            return JsonResponse({"ok": True, "url": reverse("studio-theme", args=[c.pk]), "message": "Copie créée"})
        if action == "supprimer":
            if _utilisateurs(t):
                return JsonResponse({"ok": False, "erreur": "Des portfolios utilisent ce thème : retirez-le plutôt."}, status=400)
            if t.vignette:
                t.vignette.delete(save=False)
            t.delete()
            return JsonResponse({"ok": True, "message": "Thème supprimé"})
        raise Http404


class ThemeVersionsView(ConcepteurMixin, View):
    def get(self, request, pk):
        t = self.theme()
        return JsonResponse({"versions": [{"numero": v.numero, "note": v.note, "date": v.date.strftime("%d/%m/%Y %H:%M"),
                                           "auteur": (v.auteur.get_full_name() or v.auteur.username) if v.auteur else ""}
                                          for v in t.versions.all()[:50]]})

    def post(self, request, pk, numero):
        t = self.theme()
        v = get_object_or_404(VersionThemePortfolio, theme=t, numero=numero)
        t.html, t.css, t.js, t.reglages = v.html, v.css, v.js, dict(v.reglages)
        t.save()
        return JsonResponse({"ok": True, "message": f"Version {numero} rechargée dans le brouillon (publiez pour la remettre en ligne)"})


class ThemeExporterView(ConcepteurMixin, View):
    def get(self, request, pk):
        t = self.theme()
        donnees = {"format": "easycareer-theme-1", "nom": t.nom, "slug": t.slug, "secteur": t.secteur, "mots_cles": t.mots_cles,
                   "description": t.description, "famille": t.famille, "html": t.html, "css": t.css, "js": t.js,
                   "reglages": t.reglages, "est_premium": t.est_premium}
        r = HttpResponse(json.dumps(donnees, ensure_ascii=False, indent=2), content_type="application/json; charset=utf-8")
        r["Content-Disposition"] = f'attachment; filename="theme-{t.slug}.json"'
        return r


class ThemeImporterView(ConcepteurMixin, View):
    def post(self, request):
        if request.POST.get("base"):
            crees = th.importer_integres(request.user, publier=bool(request.POST.get("publier")))
            for t in crees if request.POST.get("publier") else []:
                try:
                    th.vignette(request, t, rendu_brouillon(request, t, "complet", strict=False))
                except Exception:
                    pass
            return JsonResponse({"ok": True, "message": f"{len(crees)} thèmes importés" + (" et publiés" if request.POST.get("publier") else " en brouillon")})
        f = request.FILES.get("fichier")
        try:
            d = json.loads(f.read().decode("utf-8")) if f else {}
            assert d.get("format") == "easycareer-theme-1"
        except Exception:
            return JsonResponse({"ok": False, "erreur": "Fichier de thème illisible."}, status=400)
        base = slugify(d.get("slug") or d.get("nom") or "theme")[:70]
        slug, n = base, 2
        while ThemePortfolio.objects.filter(slug=slug).exists():
            slug, n = f"{base}-{n}", n + 1
        t = ThemePortfolio.objects.create(
            nom=(d.get("nom") or "Thème importé")[:80], slug=slug, secteur=(d.get("secteur") or "")[:120],
            mots_cles=(d.get("mots_cles") or "")[:300], description=(d.get("description") or "")[:250],
            famille=d.get("famille") if d.get("famille") in mp.FAMILLES else "dossier", html=d.get("html") or "",
            css=d.get("css") or "", js=d.get("js") or "", reglages=d.get("reglages") or {}, auteur=request.user,
            est_premium=bool(d.get("est_premium")))
        return JsonResponse({"ok": True, "url": reverse("studio-theme", args=[t.pk]), "message": "Thème importé en brouillon"})
