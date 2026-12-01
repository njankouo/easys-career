"""23. STUDIO DES MISES EN PAGE DE LETTRE (super-administrateurs, ou permission « change_themelettre »)

    GET  studio/lettres/                         galerie, import des 3 mises en page de départ
    GET|POST studio/lettres/nouveau/             nouvelle mise en page (GET : ouvre la fenêtre de création)
    GET  studio/lettres/<pk>/                    éditeur HTML / CSS / réglages + aperçu A4
    POST studio/lettres/<pk>/enregistrer/        brouillon
    GET  studio/lettres/<pk>/apercu/             rendu du brouillon (lettre complète, courte, ou l'une des vôtres)
    POST studio/lettres/<pk>/controler/          contrôle qualité
    POST studio/lettres/<pk>/publier/            publication + vignette
    POST studio/lettres/<pk>/<action>/           retirer, remettre, dupliquer, supprimer
    POST studio/lettres/<pk>/versions/<n>/restaurer/
    GET  studio/lettres/<pk>/exporter/ ; POST studio/lettres/importer/

Côté utilisateur :
    GET  lettres/mises-en-page/?lettre=<pk>      liste des mises en page publiées (JSON)
    POST lettres/<pk>/mise-en-page/              choisir une mise en page pour sa lettre
"""
import json

from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.text import slugify
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.clickjacking import xframe_options_sameorigin

from . import lettres_themes as lt
from . import lettres_visuel as lv
from . import themes as th
from .models import LettreMotivation, ThemeLettre, VersionThemeLettre
from .views import EspaceUtilisateur, _json_requete

VARIABLES_LETTRE = [
    ("nom", "Nom du candidat"), ("titre_pro", "Titre professionnel (celui du CV assorti)"),
    ("email / telephone", "Coordonnées"), ("ville_nom / pays_nom", "Ville et pays"), ("visuel", "Photo de profil (adresse)"),
    ("initiales", "Initiales, pour un monogramme"), ("lettre.entreprise", "Organisation destinataire"),
    ("lettre.destinataire_nom / _fonction / _adresse", "Destinataire"), ("lettre.lieu_redaction", "Fait à…"),
    ("date_affichee", "Date de la lettre (|date:\"j F Y\")"), ("lettre.objet", "Objet"), ("lettre.reference_offre", "Référence de l'offre"),
    ("lettre.formule_appel", "Madame, Monsieur,"), ("paragraphes", "Corps : {% for p in paragraphes %}{{ p.contenu|linebreaksbr }}{% endfor %}"),
    ("lettre.formule_politesse", "Formule de politesse"), ("lettre.signature", "Image de signature (.url)"),
    ("lettre.pieces_jointes", "Pièces jointes"), ("en", "Vrai si la lettre est en anglais"),
    ("t.objet, t.reference, t.pj…", "Libellés traduits"), ("CSS : var(--c) var(--c2) var(--titres) var(--texte)", "Couleurs et polices (celles du CV si « suivre le CV »)"),
]


def peut_concevoir(user):
    return user.is_authenticated and (user.is_superuser or user.has_perm("career_app.change_themelettre"))


class ConcepteurMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return peut_concevoir(self.request.user)

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            raise Http404
        return super().handle_no_permission()

    def theme(self):
        return get_object_or_404(ThemeLettre, pk=self.kwargs["pk"])


def _slug_libre(base):
    base = slugify(base)[:70] or "lettre"
    slug, n = base, 2
    while ThemeLettre.objects.filter(slug=slug).exists():
        slug, n = f"{base}-{n}", n + 1
    return slug


class LettresStudioView(ConcepteurMixin, EspaceUtilisateur):
    template_name = "studio/lettres.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        themes = list(ThemeLettre.objects.all())
        for t in themes:
            t.nb_lettres = t.lettres.count()
        filtre = self.request.GET.get("statut", "")
        ctx.update(page="studio-lettres", themes=[t for t in themes if not filtre or t.statut == filtre], tous=themes,
                   filtre=filtre, total=len(themes), nb={s: sum(1 for t in themes if t.statut == s) for s, _ in ThemeLettre.Statut.choices},
                   base_restants=[d for d in lt.BASE if not any(t.slug == d["slug"] for t in themes)],
                   ouvrir_nouveau=self.request.GET.get("nouveau") == "1")
        return ctx


class LettreThemeNouveauView(ConcepteurMixin, View):
    def get(self, request):
        return redirect(reverse("studio-lettres") + "?nouveau=1")

    def post(self, request):
        d = request.POST
        nom = (d.get("nom") or "Nouvelle mise en page").strip()[:80]
        depart = d.get("depart", "assortie")
        if depart.startswith("visuel:"):
            g = lv.gabarit(depart[7:])
            t = ThemeLettre(nom=nom, slug=_slug_libre(nom), usage=(d.get("usage") or g["pour"])[:150], auteur=request.user)
            lv.appliquer(t, g["v"])
            t.save()
            return redirect("studio-lettre-visuel", pk=t.pk)
        if depart.startswith("theme:"):
            s = get_object_or_404(ThemeLettre, pk=depart[6:])
            html, css, reglages, usage = s.html, s.css, dict(s.reglages), s.usage
        else:
            b = next((x for x in lt.BASE if x["slug"] == depart), lt.BASE[0])
            html, css, reglages, usage = b["html"], b["css"], dict(b["reglages"]), b["usage"]
        t = ThemeLettre.objects.create(nom=nom, slug=_slug_libre(nom), usage=(d.get("usage") or usage)[:150],
                                       html=html, css=css, reglages=reglages, auteur=request.user)
        return redirect("studio-lettre", pk=t.pk)


class LettreThemeEditView(ConcepteurMixin, EspaceUtilisateur):
    template_name = "studio/lettre.html"

    def get(self, request, *args, **kwargs):
        if lv.est_visuel(self.theme()) and not request.GET.get("code"):
            return redirect("studio-lettre-visuel", pk=self.kwargs["pk"])
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        t = self.theme()
        ctx.update(page="studio-lettres", theme=t, polices=lt.POLICES_LETTRE, variables=VARIABLES_LETTRE,
                   donnees={"html": t.html, "css": t.css, "reglages": lt.reglages_complets(t.reglages),
                            "meta": {"nom": t.nom, "usage": t.usage, "description": t.description,
                                     "est_premium": t.est_premium, "ordre": t.ordre}},
                   versions=list(t.versions.all()[:30]), nb_lettres=t.lettres.count(),
                   mes_lettres=list(LettreMotivation.objects.filter(profil__utilisateur=self.request.user).order_by("-date_modification")[:10]))
        return ctx


class LettreThemeEnregistrerView(ConcepteurMixin, View):
    def post(self, request, pk):
        t = self.theme()
        d = _json_requete(request)
        t.html, t.css = d.get("html", t.html), d.get("css", t.css)
        if isinstance(d.get("reglages"), dict):
            t.reglages = d["reglages"]
        meta = d.get("meta") or {}
        for champ, n in (("nom", 80), ("usage", 150), ("description", 250)):
            if champ in meta:
                setattr(t, champ, (meta[champ] or "")[:n])
        if "est_premium" in meta:
            t.est_premium = bool(meta["est_premium"])
        if str(meta.get("ordre", "")).isdigit():
            t.ordre = int(meta["ordre"])
        erreur = None
        try:
            th.compiler(t.html)
        except th.ErreurTheme as e:
            erreur = {"message": e.message, "ligne": e.ligne}
        t.save()
        return JsonResponse({"ok": True, "erreur": erreur, "modifie": t.a_des_modifications,
                             "message": "Brouillon enregistré" + (" (le HTML contient une erreur)" if erreur else "")})


def _lettre_test(request, qui):
    if qui.isdigit():
        return get_object_or_404(LettreMotivation, pk=int(qui), profil__utilisateur=request.user)
    return lt.lettre_demo("court" if qui == "court" else "complet")


@method_decorator(xframe_options_sameorigin, name="dispatch")
class LettreThemeApercuView(ConcepteurMixin, View):
    def get(self, request, pk):
        t = self.theme()
        try:
            html = lt.page(request, _lettre_test(request, request.GET.get("lettre", "complet")), t, brouillon=True, strict=True)
        except th.ErreurTheme as e:
            lignes = t.html.splitlines()
            debut = max(0, (e.ligne or 1) - 4)
            return render(request, "studio/_erreur_theme.html",
                          {"erreur": e, "extrait": [(i + 1, lignes[i]) for i in range(debut, min(len(lignes), debut + 7))]})
        return HttpResponse(html)


def _rendus(request, t, avec_reel=True):
    rendus = {}
    for qui in ("complet", "court"):
        try:
            rendus[qui] = lt.page(request, lt.lettre_demo(qui), t, brouillon=True, strict=True)
        except th.ErreurTheme as e:
            rendus[qui] = e
    if avec_reel:
        mienne = LettreMotivation.objects.filter(profil__utilisateur=request.user).first()
        if mienne:
            try:
                rendus["reel"] = lt.page(request, mienne, t, brouillon=True, strict=True)
            except th.ErreurTheme as e:
                rendus["reel"] = e
    return rendus


class LettreThemeControlerView(ConcepteurMixin, View):
    def post(self, request, pk):
        t = self.theme()
        points = lt.audit(t, _rendus(request, t))
        return JsonResponse({"ok": True, "points": points})


class LettreThemePublierView(ConcepteurMixin, View):
    def post(self, request, pk):
        t = self.theme()
        rendus = _rendus(request, t, avec_reel=False)
        points = lt.audit(t, rendus)
        if any(p["niveau"] == "erreur" for p in points):
            return JsonResponse({"ok": False, "points": points, "erreur": "Corrigez les erreurs avant de publier."}, status=400)
        lt.publier(t, request.user, (_json_requete(request).get("note") or "")[:200])
        try:
            lt.vignette(request, t, rendus["complet"])
        except Exception:
            pass
        return JsonResponse({"ok": True, "message": f"Version {t.version} publiée : proposée aux utilisateurs dans l'éditeur de lettre"})


class LettreThemeActionView(ConcepteurMixin, View):
    def post(self, request, pk, action):
        t = self.theme()
        if action == "retirer":
            t.statut = ThemeLettre.Statut.RETIRE
            t.save(update_fields=["statut"])
            return JsonResponse({"ok": True, "message": "Mise en page retirée : les lettres concernées reviennent à la mise en page assortie."})
        if action == "remettre":
            if not t.version:
                return JsonResponse({"ok": False, "erreur": "Publiez d'abord une version."}, status=400)
            t.statut = ThemeLettre.Statut.PUBLIE
            t.save(update_fields=["statut"])
            return JsonResponse({"ok": True, "message": "Mise en page de nouveau proposée"})
        if action == "dupliquer":
            c = ThemeLettre.objects.create(nom=f"{t.nom} (copie)"[:80], slug=_slug_libre(f"{t.nom} copie"), usage=t.usage,
                                           description=t.description, html=t.html, css=t.css, reglages=dict(t.reglages), auteur=request.user)
            return JsonResponse({"ok": True, "url": reverse("studio-lettre", args=[c.pk]), "message": "Copie créée"})
        if action == "supprimer":
            if t.lettres.exists():
                return JsonResponse({"ok": False, "erreur": "Des lettres utilisent cette mise en page : retirez-la plutôt."}, status=400)
            if t.vignette:
                t.vignette.delete(save=False)
            t.delete()
            return JsonResponse({"ok": True, "message": "Mise en page supprimée"})
        raise Http404


class LettreThemeRestaurerView(ConcepteurMixin, View):
    def post(self, request, pk, numero):
        t = self.theme()
        v = get_object_or_404(VersionThemeLettre, theme=t, numero=numero)
        t.html, t.css, t.reglages = v.html, v.css, dict(v.reglages)
        t.save()
        return JsonResponse({"ok": True, "message": f"Version {numero} rechargée dans le brouillon"})


class LettreThemeExporterView(ConcepteurMixin, View):
    def get(self, request, pk):
        t = self.theme()
        d = {"format": "easycareer-lettre-1", "nom": t.nom, "slug": t.slug, "usage": t.usage, "description": t.description,
             "html": t.html, "css": t.css, "reglages": t.reglages, "est_premium": t.est_premium}
        r = HttpResponse(json.dumps(d, ensure_ascii=False, indent=2), content_type="application/json; charset=utf-8")
        r["Content-Disposition"] = f'attachment; filename="lettre-{t.slug}.json"'
        return r


class LettreThemeImporterView(ConcepteurMixin, View):
    def post(self, request):
        if request.POST.get("base"):
            crees = lt.importer_base(request.user, publier_aussi=bool(request.POST.get("publier")))
            if request.POST.get("publier"):
                for t in crees:
                    try:
                        lt.vignette(request, t, lt.page(request, lt.lettre_demo("complet"), t))
                    except Exception:
                        pass
            return JsonResponse({"ok": True, "message": f"{len(crees)} mise(s) en page importée(s)"})
        f = request.FILES.get("fichier")
        try:
            d = json.loads(f.read().decode("utf-8")) if f else {}
            assert d.get("format") == "easycareer-lettre-1"
        except Exception:
            return JsonResponse({"ok": False, "erreur": "Fichier de mise en page illisible."}, status=400)
        t = ThemeLettre.objects.create(nom=(d.get("nom") or "Mise en page importée")[:80], slug=_slug_libre(d.get("slug") or d.get("nom") or "lettre"),
                                       usage=(d.get("usage") or "")[:150], description=(d.get("description") or "")[:250],
                                       html=d.get("html") or "", css=d.get("css") or "", reglages=d.get("reglages") or {},
                                       est_premium=bool(d.get("est_premium")), auteur=request.user)
        return JsonResponse({"ok": True, "url": reverse("studio-lettre", args=[t.pk]), "message": "Importée en brouillon"})


# =============================================================================
# Côté utilisateur : choisir la mise en page de sa lettre
# =============================================================================
class LettresMisesEnPageView(LoginRequiredMixin, View):
    def get(self, request):
        lettre = None
        if (request.GET.get("lettre") or "").isdigit():
            lettre = LettreMotivation.objects.filter(pk=int(request.GET["lettre"]), profil__utilisateur=request.user).first()
        themes = ThemeLettre.objects.filter(statut=ThemeLettre.Statut.PUBLIE).order_by("ordre", "nom")
        return JsonResponse({
            "actuelle": lettre.mise_en_page.slug if lettre and lettre.mise_en_page_id else "",
            "mises_en_page": [{"slug": t.slug, "nom": t.nom, "usage": t.usage, "description": t.description,
                               "premium": t.est_premium, "vignette": t.vignette.url if t.vignette else ""} for t in themes],
        })


class LettreMiseEnPageView(LoginRequiredMixin, View):
    def post(self, request, pk):
        from . import paiements
        lettre = get_object_or_404(LettreMotivation, pk=pk, profil__utilisateur=request.user)
        slug = _json_requete(request).get("theme") or ""
        if not slug:
            lettre.mise_en_page = None
            lettre.save(update_fields=["mise_en_page"])
            return JsonResponse({"ok": True, "message": "Mise en page assortie au CV"})
        t = ThemeLettre.objects.filter(slug=slug, statut=ThemeLettre.Statut.PUBLIE).first()
        if not t:
            return JsonResponse({"ok": False, "erreur": "Cette mise en page n'est plus disponible."}, status=400)
        if t.est_premium and not paiements.est_premium(request.user):
            return JsonResponse({"ok": False, "erreur": "Mise en page réservée aux comptes Premium.", "premium": reverse("premium")}, status=402)
        lettre.mise_en_page = t
        lettre.save(update_fields=["mise_en_page"])
        return JsonResponse({"ok": True, "message": f"Mise en page « {t.nom} » appliquée"})


# =============================================================================
# Éditeur visuel (sans code), comme le studio des modèles de CV
# =============================================================================
class LettreVisuelView(ConcepteurMixin, EspaceUtilisateur):
    template_name = "studio/lettre_visuel.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        t = self.theme()
        ctx.update(page="studio-lettres", theme=t, gabarits=lv.GABARITS, choix=lv.CHOIX, polices=lt.POLICES_LETTRE,
                   est_visuel=lv.est_visuel(t), nb_lettres=t.lettres.count(), versions=list(t.versions.all()[:30]),
                   donnees={"visuel": {k: lv.visuel_complet((t.reglages or {}).get("visuel"))[k] for k in lv.DEFAUTS},
                            "bornes": {k: list(b[:4]) + [b[4]] for k, b in lv.BORNES.items()},
                            "gabarits": {g["cle"]: g["v"] for g in lv.GABARITS}, "defauts": lv.DEFAUTS,
                            "meta": {"nom": t.nom, "usage": t.usage, "description": t.description,
                                     "est_premium": t.est_premium, "ordre": t.ordre}},
                   mes_lettres=list(LettreMotivation.objects.filter(profil__utilisateur=self.request.user).order_by("-date_modification")[:10]))
        return ctx


class LettreVisuelEnregistrerView(ConcepteurMixin, View):
    def post(self, request, pk):
        t = self.theme()
        d = _json_requete(request)
        lv.appliquer(t, d.get("visuel") or {})
        meta = d.get("meta") or {}
        for champ, n in (("nom", 80), ("usage", 150), ("description", 250)):
            if champ in meta:
                setattr(t, champ, (meta[champ] or "")[:n])
        if "est_premium" in meta:
            t.est_premium = bool(meta["est_premium"])
        if str(meta.get("ordre", "")).isdigit():
            t.ordre = int(meta["ordre"])
        t.save()
        return JsonResponse({"ok": True, "modifie": t.a_des_modifications, "message": "Brouillon enregistré"})


class LettreVisuelApercuView(ConcepteurMixin, View):
    """Aperçu des réglages non enregistrés (rien n'est écrit en base)."""
    def post(self, request, pk):
        t = self.theme()
        d = _json_requete(request)
        essai = ThemeLettre(pk=t.pk, nom=t.nom, slug=t.slug, reglages=dict(t.reglages or {}))
        lv.appliquer(essai, d.get("visuel") or {})
        lettre = _lettre_test(request, str(d.get("lettre") or "complet"))
        return HttpResponse(lt.page(request, lettre, essai, brouillon=True))


class LettreVisuelCodeView(ConcepteurMixin, View):
    """Passer au code : le moteur est copié dans la mise en page, qui devient modifiable sans limite."""
    def post(self, request, pk):
        t = self.theme()
        if not lv.est_visuel(t):
            lv.appliquer(t, (t.reglages or {}).get("visuel") or {})
        lv.vers_code(t)
        t.save()
        return JsonResponse({"ok": True, "url": reverse("studio-lettre", args=[t.pk]) + "?code=1",
                             "message": "Le code est prêt : modifiez-le librement"})


class LettreVisuelRepartirView(ConcepteurMixin, View):
    """Revenir à l'éditeur visuel (le code personnalisé est remplacé, les versions publiées restent)."""
    def post(self, request, pk):
        t = self.theme()
        lv.appliquer(t, (t.reglages or {}).get("visuel") or lv.gabarit("lisere")["v"])
        t.save()
        return JsonResponse({"ok": True, "url": reverse("studio-lettre-visuel", args=[t.pk])})


# =============================================================================
# Côté utilisateur : galerie des modèles de lettre, puis rédaction à partir du choix
# =============================================================================
CLE_CV = "_cv"      # « Assortie au CV » : la mise en page classique, aux couleurs du CV


class LettresModelesView(EspaceUtilisateur):
    """Galerie des mises en page publiées. « Rédiger avec ce modèle » ouvre le formulaire de nouvelle lettre."""
    template_name = "lettres/modeles.html"

    def get_context_data(self, **kwargs):
        from . import paiements
        ctx = super().get_context_data(**kwargs)
        lettre = None
        if (self.request.GET.get("lettre") or "").isdigit():
            lettre = LettreMotivation.objects.filter(pk=int(self.request.GET["lettre"]), profil__utilisateur=self.request.user).first()
        ctx.update(modeles=ThemeLettre.objects.filter(statut=ThemeLettre.Statut.PUBLIE).order_by("ordre", "nom"),
                   premium=paiements.est_premium(self.request.user), lettre_cible=lettre, cle_cv=CLE_CV,
                   actuelle=(lettre.mise_en_page.slug if lettre and lettre.mise_en_page_id else CLE_CV) if lettre else "")
        return ctx


@method_decorator(xframe_options_sameorigin, name="dispatch")
class LettreModeleApercuView(LoginRequiredMixin, View):
    """Aperçu A4 d'un modèle publié, avec une lettre d'exemple (ou une lettre de l'utilisateur : ?lettre=pk)."""
    def get(self, request, slug):
        lettre = None
        if (request.GET.get("lettre") or "").isdigit():
            lettre = LettreMotivation.objects.filter(pk=int(request.GET["lettre"]), profil__utilisateur=request.user).first()
        lettre = lettre or lt.lettre_demo("complet")
        if slug == CLE_CV:
            from .views import contexte_lettre
            return render(request, "lettres/lettre.html", contexte_lettre(lettre))
        t = get_object_or_404(ThemeLettre, slug=slug, statut=ThemeLettre.Statut.PUBLIE)
        return HttpResponse(lt.page(request, lettre, t))
