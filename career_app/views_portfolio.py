"""21. PORTFOLIO : gestion (espace connecté) et site public.

Gestion (connecté) :
    GET  portfolio/                                   tableau de gestion + aperçu en direct
    POST portfolio/enregistrer/                       un onglet (accueil, apparence, contact, partage)
    POST portfolio/sections/                          ordre, visibilité, titres, présentation
    POST portfolio/publier/                           publier ou retirer
    GET  portfolio/apercu/                            le site tel qu'il sera publié (même non publié)
    GET  portfolio/qr.png                             code QR à imprimer
    GET/POST portfolio/projets/nouveau/ et <pk>/      éditeur d'étude de cas
    POST portfolio/projets/<pk>/<action>/             publier, phare, dupliquer, supprimer
    POST portfolio/projets/ordre/                     ordre d'affichage
    POST portfolio/projets/<pk>/images/               ajout d'images (réduites à 1600 px)
    POST portfolio/images/<pk>/<action>/              couverture, legende, supprimer, monter, descendre
    POST portfolio/messages/<pk>/                     statut d'un message reçu
    POST portfolio/temoignages/...                    lien de demande, ajout, afficher, masquer, supprimer
    POST portfolio/services/ et <pk>/supprimer/       ce que vous proposez

Public :
    GET  p/<slug>/                                    le site
    GET  p/<slug>/projets/<projet>/                   une étude de cas
    POST p/<slug>/contact/                            formulaire de contact (anti-spam sans captcha)
    GET  p/<slug>/cv/                                 CV téléchargeable (PDF)
    GET  p/<slug>/contact.vcf                         fiche contact pour le répertoire du téléphone
    GET/POST temoignage/<jeton>/                      une personne écrit son témoignage
"""
import json
import logging
from decimal import Decimal, InvalidOperation

from django import forms
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.core.mail import EmailMessage
from django.db import transaction
from django.db.models import Max
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.text import slugify
from django.views import View
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.generic import TemplateView

from . import notifier
from . import portfolio as pf
from . import modeles_portfolio as mp
from . import themes as th
from .models import (CV, CategorieProjet, Competence, ImageProjet, MessageContact, Portfolio, Projet, Realisation,
                     SectionPortfolio, Service, Temoignage, Profil as ProfilModele)
from .pdf_cv import nom_du_fichier, pdf_du_cv, pdf_html
from django.template.loader import render_to_string
from .views import EspaceUtilisateur, _json_requete


journal_pf = logging.getLogger(__name__)


def _profil(request):
    profil, _ = ProfilModele.objects.get_or_create(utilisateur=request.user, defaults={"titre": ""})
    return profil


def _erreurs(form):
    return {champ: " ".join(e) for champ, e in form.errors.items()}


def _url_publique(request, p):
    return request.build_absolute_uri(reverse("portfolio-public", args=[p.slug]))


class PortfolioMixin(LoginRequiredMixin):
    def portfolio(self):
        if not hasattr(self, "_pf"):
            self._pf = pf.portfolio_de(_profil(self.request))
        return self._pf


# =============================================================================
# Tableau de gestion
# =============================================================================
class PortfolioGestionView(PortfolioMixin, EspaceUtilisateur):
    template_name = "portfolio/gestion.html"

    def themes_publies(self, profil):
        try:
            from .models import ThemePortfolio
            liste = list(ThemePortfolio.objects.filter(statut=ThemePortfolio.Statut.PUBLIE).order_by("ordre", "nom"))
        except Exception:
            return {"liste": [], "recommandes": [], "actuel": None}
        recommandes = th.recommander(profil, liste)
        actuel = (self.portfolio().options or {}).get("theme")
        for t in liste:
            t.r = th.reglages_complets(t.reglages_publies, t.famille)
            t.recommande = t in recommandes
        return {"liste": liste, "recommandes": recommandes, "actuel": actuel}

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        p = self.portfolio()
        profil = p.profil
        controle, score = pf.liste_controle(p)
        publiable, raisons = pf.peut_publier(p)
        url = _url_publique(self.request, p)
        sections = list(p.sections.select_related("section_personnalisee").order_by("ordre"))
        for s in sections:
            s.titre_defaut = s.titre_dans(None) if not s.titre_personnalise else s.get_type_display()
            s.a_contenu = (pf.a_du_contenu(profil, s.type) if s.type != "personnalisee"
                           else s.section_personnalisee.elements.exists())
        projets = list(profil.projets.prefetch_related("images", "categories").order_by("ordre", "-est_phare", "-date_debut"))
        for x in projets:
            x.a_etude = pf.projet_a_une_etude(x)
            x.vues = x.visites.count()
        messages_recus = list(p.messages.select_related("service").exclude(statut="archive")[:60])
        ctx.update(
            page="portfolio", portfolio=p, profil_pf=profil, controle=controle, score=score,
            publiable=publiable, raisons=raisons, url_publique=url, sections=sections, projets=projets,
            messages_recus=messages_recus, nb_nouveaux=p.messages.filter(statut="nouveau").count(),
            nb_archives=p.messages.filter(statut="archive").count(),
            temoignages=list(profil.temoignages.select_related("projet").order_by("visible", "ordre", "-date_creation")),
            services=list(profil.services.order_by("ordre", "titre")),
            cvs=list(CV.objects.filter(profil=profil).order_by("-date_modification")),
            themes=pf.THEMES, polices=mp.POLICES, palettes=pf.PALETTES, options_pf=pf.options(p),
            stats=pf.statistiques(p), qr=pf.qr_svg(url), whatsapp=pf.numero_whatsapp(profil.telephone),
            mises=SectionPortfolio.Mise.choices, catalogue=mp.catalogue(), secteurs=mp.SECTEURS,
            modele_actif=th.modele_actif(p),
            themes_publies=self.themes_publies(profil), cvs_publies_ids=[c["id"] for c in (pf.options(p).get("cvs") or [])],
            cvs_libelles={str(c["id"]): c.get("libelle", "") for c in (pf.options(p).get("cvs") or [])},
            medias=pf.medias_portfolio(p), peut_concevoir=th_peut_concevoir(self.request.user),
            canaux_textes=[("whatsapp", "Message WhatsApp"), ("statut", "Légende de statut WhatsApp"),
                           ("linkedin", "Publication LinkedIn"), ("email", "E-mail à un recruteur"),
                           ("sms", "SMS"), ("cv", "Ligne à mettre sur votre CV")], familles=mp.FAMILLES, formats_carte=pf.FORMATS_CARTE,
            textes_partage=pf.textes_partage(p, url, profil.utilisateur.get_full_name() or profil.utilisateur.username),
            langues_choix=[("fr", "Français"), ("en", "Anglais")],
            sections_json=[{"id": s.pk} for s in sections],
        )
        return ctx


def th_peut_concevoir(user):
    return user.is_authenticated and (user.is_superuser or user.has_perm("career_app.change_themeportfolio"))


ONGLETS = {
    "accueil": ["titre_accueil", "sous_titre_accueil", "texte_appel_action", "lien_appel_action",
                "cv_telechargeable", "image_accueil"],
    "apparence": ["couleur_principale", "couleur_secondaire", "police_titres", "police_texte", "favicon"],
    "contact": ["formulaire_contact_actif", "email_notification"],
    "partage": ["slug", "meta_titre", "meta_description", "image_partage", "indexable", "langues_disponibles",
                "id_analytics"],
}
IMAGES_PORTFOLIO = {"image_accueil": 2000, "favicon": 256, "image_partage": 1200}


class PortfolioEnregistrerView(PortfolioMixin, View):
    def post(self, request):
        p = self.portfolio()
        onglet = request.POST.get("onglet")
        if onglet not in ONGLETS:
            return JsonResponse({"ok": False, "erreur": "Onglet inconnu."}, status=400)
        champs = ONGLETS[onglet]
        Formulaire = forms.modelform_factory(Portfolio, fields=champs)
        fichiers = request.FILES.copy()
        for champ, cote in IMAGES_PORTFOLIO.items():
            if champ in champs and champ in fichiers:
                image, erreur = pf.preparer_image(fichiers[champ], cote)
                if erreur:
                    return JsonResponse({"ok": False, "erreurs": {champ: erreur}}, status=400)
                fichiers[champ] = image
        donnees = request.POST.copy()
        if "langues_disponibles" in champs:
            donnees["langues_disponibles"] = ",".join(request.POST.getlist("langues") or ["fr"])
        form = Formulaire(donnees, fichiers, instance=p)
        if "cv_telechargeable" in champs:
            form.fields["cv_telechargeable"].queryset = CV.objects.filter(profil=p.profil)
        if form.is_valid():
            slug = form.cleaned_data.get("slug")
            if slug is not None:
                slug = slugify(slug)
                if not slug or slug in pf.ADRESSES_RESERVEES:
                    return JsonResponse({"ok": False, "erreurs": {"slug": "Cette adresse est réservée, choisissez-en une autre."}}, status=400)
                form.instance.slug = slug
            for champ in IMAGES_PORTFOLIO:
                if champ in champs and request.POST.get(f"effacer_{champ}"):
                    getattr(form.instance, champ).delete(save=False)
                    setattr(form.instance, champ, "")
            if onglet == "contact" and hasattr(form.instance, "options"):
                form.instance.options = {**(form.instance.options or {}),
                                         **{k: bool(request.POST.get(f"opt_{k}")) for k in pf.OPTIONS_DEFAUT}}
            try:
                form.instance.full_clean()
            except ValidationError as e:
                return JsonResponse({"ok": False, "erreurs": {k: " ".join(v) for k, v in e.message_dict.items()}}, status=400)
            form.save()
            controle, score = pf.liste_controle(p)
            return JsonResponse({"ok": True, "message": "Modifications enregistrées", "score": score,
                                 "url": _url_publique(request, p),
                                 "controle": [c["cle"] for c in controle if c["fait"]]})
        return JsonResponse({"ok": False, "erreurs": _erreurs(form)}, status=400)


class PortfolioSectionsView(PortfolioMixin, View):
    def post(self, request):
        p = self.portfolio()
        lignes = _json_requete(request).get("sections") or []
        mises = {m for m, _ in SectionPortfolio.Mise.choices}
        sections = {s.pk: s for s in p.sections.all()}
        with transaction.atomic():
            for i, ligne in enumerate(lignes):
                s = sections.get(int(ligne.get("id", 0)))
                if not s:
                    continue
                s.ordre = i
                s.visible = bool(ligne.get("visible"))
                s.dans_menu = bool(ligne.get("dans_menu", True))
                s.titre_personnalise = (ligne.get("titre") or "").strip()[:100]
                if ligne.get("mise") in mises:
                    s.mise_en_page = ligne["mise"]
                s.save(update_fields=["ordre", "visible", "dans_menu", "titre_personnalise", "mise_en_page"])
        return JsonResponse({"ok": True, "message": "Sections enregistrées"})


class PortfolioPublierView(PortfolioMixin, View):
    def post(self, request):
        p = self.portfolio()
        publier = bool(_json_requete(request).get("publier"))
        if publier:
            ok, raisons = pf.peut_publier(p)
            if not ok:
                return JsonResponse({"ok": False, "erreur": " ".join(raisons)}, status=400)
            if not p.date_publication:
                p.date_publication = timezone.now()
        p.est_publie = publier
        p.save(update_fields=["est_publie", "date_publication"])
        url = _url_publique(request, p)
        return JsonResponse({"ok": True, "publie": publier, "url": url,
                             "message": "Votre portfolio est en ligne" if publier else "Portfolio retiré : il n'est plus visible"})


class PortfolioQRView(PortfolioMixin, View):
    def get(self, request):
        p = self.portfolio()
        png = pf.qr_png(_url_publique(request, p), p.couleur_principale)
        if not png:
            return HttpResponse("Installez segno sur le serveur : pip install segno", status=501,
                                content_type="text/plain; charset=utf-8")
        r = HttpResponse(png, content_type="image/png")
        r["Content-Disposition"] = f'attachment; filename="qr-portfolio-{p.slug}.png"'
        return r


# =============================================================================
# Projets : éditeur d'étude de cas
# =============================================================================
class ProjetPortfolioForm(forms.ModelForm):
    etiquettes = forms.CharField(label="catégories", required=False, max_length=400,
                                 help_text="Séparées par des virgules. Ex. : Suivi-évaluation, Santé")

    class Meta:
        model = Projet
        fields = ["nom", "role", "client", "description", "contexte", "probleme", "demarche", "resultats",
                  "date_debut", "date_fin", "lien_demo", "lien_code", "video", "competences_utilisees",
                  "est_phare", "est_publie"]
        widgets = {"date_debut": forms.DateInput(attrs={"type": "month"}, format="%Y-%m"),
                   "date_fin": forms.DateInput(attrs={"type": "month"}, format="%Y-%m"),
                   "competences_utilisees": forms.CheckboxSelectMultiple}

    def __init__(self, *args, profil=None, **kwargs):
        self.profil = profil
        super().__init__(*args, **kwargs)
        self.fields["competences_utilisees"].queryset = Competence.objects.filter(profil=profil).order_by("nom")
        for champ in ("date_debut", "date_fin"):
            self.fields[champ].input_formats = ["%Y-%m", "%Y-%m-%d"]
        lignes = {"description": 3, "contexte": 4, "probleme": 3, "demarche": 5, "resultats": 4}
        for champ, n in lignes.items():
            self.fields[champ].widget.attrs.update(rows=n)
        exemples = {"nom": "Ex. : Tableau de bord de suivi des indicateurs du projet SANTÉ+",
                    "role": "Ex. : Chargée de suivi-évaluation", "client": "Ex. : UNICEF Cameroun",
                    "lien_demo": "https://…", "lien_code": "https://github.com/…", "video": "https://youtu.be/…",
                    "etiquettes": "Ex. : Suivi-évaluation, Santé, Power BI"}
        for champ, texte in exemples.items():
            self.fields[champ].widget.attrs.setdefault("placeholder", texte)
        if self.instance.pk:
            self.fields["etiquettes"].initial = ", ".join(c.nom for c in self.instance.categories.all())

    def save(self, commit=True):
        projet = super().save(commit=False)
        projet.profil = self.profil
        if not projet.slug:
            base, n = slugify(projet.nom)[:140] or "projet", 2
            projet.slug = base
            while Projet.objects.filter(profil=self.profil, slug=projet.slug).exclude(pk=projet.pk).exists():
                projet.slug, n = f"{base}-{n}", n + 1
        if not projet.pk:
            projet.ordre = (Projet.objects.filter(profil=self.profil).aggregate(m=Max("ordre"))["m"] or 0) + 1
        projet.save()
        self.save_m2m()
        noms = [x.strip()[:80] for x in (self.cleaned_data.get("etiquettes") or "").split(",") if x.strip()]
        categories = []
        for nom in dict.fromkeys(noms):
            s = slugify(nom)[:80] or "categorie"
            c, _ = CategorieProjet.objects.get_or_create(profil=self.profil, slug=s, defaults={"nom": nom})
            categories.append(c)
        projet.categories.set(categories)
        return projet


class ProjetPortfolioView(PortfolioMixin, EspaceUtilisateur):
    template_name = "portfolio/projet.html"

    def projet(self):
        pk = self.kwargs.get("pk")
        return get_object_or_404(Projet, pk=pk, profil=self.portfolio().profil) if pk else None

    def get_context_data(self, form=None, **kwargs):
        ctx = super().get_context_data(**kwargs)
        p = self.portfolio()
        projet = self.projet()
        form = form or ProjetPortfolioForm(instance=projet, profil=p.profil)
        ctx.update(page="portfolio", portfolio=p, projet=projet, form=form,
                   images=list(projet.images.all()) if projet else [],
                   realisations=list(projet.realisations.order_by("ordre")) if projet else [],
                   temoins=list(projet.temoignages.all()) if projet else [],
                   medias_projet=pf.medias_projet(projet) if projet else [],
                   suggestions=list(CategorieProjet.objects.filter(profil=p.profil).values_list("nom", flat=True)),
                   apercu=(reverse("portfolio-apercu") + f"?projet={projet.slug}") if projet else "")
        return ctx

    def post(self, request, pk=None):
        p = self.portfolio()
        projet = self.projet()
        form = ProjetPortfolioForm(request.POST, instance=projet, profil=p.profil)
        if not form.is_valid():
            return JsonResponse({"ok": False, "erreurs": _erreurs(form)}, status=400)
        projet = form.save()
        try:                                              # réalisations chiffrées : [{texte, valeur, unite}]
            lignes = json.loads(request.POST.get("realisations") or "[]")
        except ValueError:
            lignes = []
        with transaction.atomic():
            projet.realisations.all().delete()
            for i, r in enumerate(lignes[:8]):
                texte = (r.get("texte") or "").strip()
                try:
                    valeur = Decimal(str(r.get("valeur")).replace(",", ".").replace(" ", "")) if r.get("valeur") not in (None, "") else None
                except InvalidOperation:
                    valeur = None
                if texte:
                    Realisation.objects.create(projet=projet, texte=texte[:250], valeur=valeur,
                                               unite=(r.get("unite") or "")[:30], ordre=i)
        return JsonResponse({"ok": True, "message": "Projet enregistré", "id": projet.pk,
                             "url": reverse("portfolio-projet", args=[projet.pk]),
                             "apercu": reverse("portfolio-apercu") + f"?projet={projet.slug}"})


class ProjetActionView(PortfolioMixin, View):
    def post(self, request, pk, action):
        projet = get_object_or_404(Projet, pk=pk, profil=self.portfolio().profil)
        if action == "publier":
            projet.est_publie = not projet.est_publie
            projet.save(update_fields=["est_publie"])
            return JsonResponse({"ok": True, "etat": projet.est_publie,
                                 "message": "Projet publié" if projet.est_publie else "Projet masqué du portfolio"})
        if action == "phare":
            projet.est_phare = not projet.est_phare
            projet.save(update_fields=["est_phare"])
            return JsonResponse({"ok": True, "etat": projet.est_phare,
                                 "message": "Projet mis en avant" if projet.est_phare else "Projet retiré des projets phares"})
        if action == "supprimer":
            nom = projet.nom
            for img in projet.images.all():
                img.image.delete(save=False)
            projet.delete()
            return JsonResponse({"ok": True, "message": f"Projet supprimé : « {nom} »"})
        if action == "dupliquer":
            source = projet
            cats, comps = list(source.categories.all()), list(source.competences_utilisees.all())
            reals = list(source.realisations.all())
            projet.pk = None
            projet.nom = f"{source.nom} (copie)"[:150]
            projet.slug, projet.est_publie, projet.est_phare = "", False, False
            base, n = slugify(projet.nom)[:140] or "projet", 2
            projet.slug = base
            while Projet.objects.filter(profil=projet.profil, slug=projet.slug).exists():
                projet.slug, n = f"{base}-{n}", n + 1
            projet._state.adding = True
            projet.save()
            projet.categories.set(cats)
            projet.competences_utilisees.set(comps)
            for r in reals:
                Realisation.objects.create(projet=projet, texte=r.texte, valeur=r.valeur, unite=r.unite, ordre=r.ordre)
            return JsonResponse({"ok": True, "url": reverse("portfolio-projet", args=[projet.pk]),
                                 "message": "Copie créée (non publiée)"})
        raise Http404


class ProjetsOrdreView(PortfolioMixin, View):
    def post(self, request):
        ids = [int(x) for x in _json_requete(request).get("ids", []) if str(x).isdigit()]
        projets = {x.pk: x for x in Projet.objects.filter(profil=self.portfolio().profil, pk__in=ids)}
        with transaction.atomic():
            for i, pk in enumerate(ids):
                if pk in projets:
                    projets[pk].ordre = i
                    projets[pk].save(update_fields=["ordre"])
        return JsonResponse({"ok": True, "message": "Ordre des projets enregistré"})


def _image_json(img):
    return {"id": img.pk, "url": img.image.url, "legende": img.legende, "alt": img.texte_alternatif,
            "couverture": img.est_couverture}


class ProjetImagesView(PortfolioMixin, View):
    def post(self, request, pk):
        projet = get_object_or_404(Projet, pk=pk, profil=self.portfolio().profil)
        fichiers = request.FILES.getlist("images")[:12]
        if projet.images.count() + len(fichiers) > 20:
            return JsonResponse({"ok": False, "erreur": "20 images au plus par projet."}, status=400)
        ajoutees, erreurs = [], []
        ordre = projet.images.aggregate(m=Max("ordre"))["m"] or 0
        premiere = not projet.images.exists()
        for f in fichiers:
            image, erreur = pf.preparer_image(f)
            if erreur:
                erreurs.append(erreur)
                continue
            ordre += 1
            img = ImageProjet.objects.create(projet=projet, image=image, ordre=ordre, est_couverture=premiere,
                                             texte_alternatif=projet.nom[:250])
            premiere = False
            ajoutees.append(_image_json(img))
        return JsonResponse({"ok": bool(ajoutees), "images": ajoutees, "erreurs": erreurs,
                             "message": f"{len(ajoutees)} image{'s' if len(ajoutees) > 1 else ''} ajoutée{'s' if len(ajoutees) > 1 else ''}"},
                            status=200 if ajoutees else 400)


class ImageProjetActionView(PortfolioMixin, View):
    def post(self, request, pk, action):
        img = get_object_or_404(ImageProjet, pk=pk, projet__profil=self.portfolio().profil)
        if action == "couverture":
            with transaction.atomic():
                ImageProjet.objects.filter(projet=img.projet, est_couverture=True).update(est_couverture=False)
                img.est_couverture = True
                img.save(update_fields=["est_couverture"])
            return JsonResponse({"ok": True, "message": "Image de couverture choisie"})
        if action == "legende":
            d = _json_requete(request)
            img.legende = (d.get("legende") or "")[:250]
            img.texte_alternatif = (d.get("alt") or "")[:250]
            img.save(update_fields=["legende", "texte_alternatif"])
            return JsonResponse({"ok": True, "message": "Légende enregistrée"})
        if action in ("monter", "descendre"):
            liste = list(img.projet.images.order_by("ordre", "pk"))
            i = liste.index(img)
            j = i - 1 if action == "monter" else i + 1
            if 0 <= j < len(liste):
                liste[i], liste[j] = liste[j], liste[i]
                for k, x in enumerate(liste):
                    if x.ordre != k:
                        x.ordre = k
                        x.save(update_fields=["ordre"])
            return JsonResponse({"ok": True})
        if action == "supprimer":
            projet, etait_couverture = img.projet, img.est_couverture
            img.image.delete(save=False)
            img.delete()
            if etait_couverture:
                suivante = projet.images.order_by("ordre").first()
                if suivante:
                    suivante.est_couverture = True
                    suivante.save(update_fields=["est_couverture"])
            return JsonResponse({"ok": True, "message": "Image supprimée"})
        raise Http404


# =============================================================================
# Messages, témoignages, services
# =============================================================================
class MessageStatutView(PortfolioMixin, View):
    def post(self, request, pk):
        m = get_object_or_404(MessageContact, pk=pk, portfolio=self.portfolio())
        statut = _json_requete(request).get("statut")
        if statut == "supprimer":
            m.delete()
            return JsonResponse({"ok": True, "message": "Message supprimé"})
        if statut not in dict(MessageContact.Statut.choices):
            return JsonResponse({"ok": False}, status=400)
        m.statut = statut
        m.save(update_fields=["statut"])
        libelles = {"lu": "Marqué comme lu", "repondu": "Marqué comme répondu", "archive": "Message archivé",
                    "spam": "Classé indésirable", "nouveau": "Marqué comme non lu"}
        return JsonResponse({"ok": True, "message": libelles.get(statut, "Statut mis à jour")})


class TemoignageGestionView(PortfolioMixin, View):
    def post(self, request, action, pk=None):
        p = self.portfolio()
        profil = p.profil
        d = _json_requete(request) if request.content_type == "application/json" else request.POST
        if action == "lien":
            projet_id = d.get("projet") or None
            if projet_id and not Projet.objects.filter(pk=projet_id, profil=profil).exists():
                projet_id = None
            jeton = pf.jeton_temoignage(profil, (d.get("nom") or "").strip(), int(projet_id) if projet_id else None)
            url = request.build_absolute_uri(reverse("temoignage-ecrire", args=[jeton]))
            nom_u = profil.utilisateur.get_full_name() or profil.utilisateur.username
            texte = (f"Bonjour{(' ' + d.get('nom').strip()) if d.get('nom') else ''}, j'aimerais beaucoup avoir votre avis sur notre "
                     f"travail ensemble pour mon portfolio professionnel. Cela prend 3 minutes : {url} Merci ! {nom_u}")
            return JsonResponse({"ok": True, "url": url, "texte": texte})
        if action == "ajouter":
            nom, texte = (d.get("auteur_nom") or "").strip(), (d.get("texte") or "").strip()
            if not nom or len(texte) < 20:
                return JsonResponse({"ok": False, "erreur": "Indiquez le nom de l'auteur et un témoignage d'au moins 20 caractères."}, status=400)
            autorise = bool(d.get("autorisation_publication"))
            Temoignage.objects.create(profil=profil, auteur_nom=nom[:150], auteur_poste=(d.get("auteur_poste") or "")[:150],
                                      auteur_entreprise=(d.get("auteur_entreprise") or "")[:150], texte=texte,
                                      autorisation_publication=autorise, visible=autorise, date=timezone.localdate())
            return JsonResponse({"ok": True, "message": "Témoignage ajouté" + ("" if autorise else " (masqué tant que l'accord n'est pas coché)")})
        t = get_object_or_404(Temoignage, pk=pk, profil=profil)
        if action == "basculer":
            if not t.visible and not t.autorisation_publication:
                return JsonResponse({"ok": False, "erreur": "Obtenez d'abord l'accord de l'auteur pour publier son témoignage."}, status=400)
            t.visible = not t.visible
            t.save(update_fields=["visible"])
            return JsonResponse({"ok": True, "etat": t.visible, "message": "Témoignage affiché" if t.visible else "Témoignage masqué"})
        if action == "supprimer":
            t.delete()
            return JsonResponse({"ok": True, "message": "Témoignage supprimé"})
        raise Http404


class ServiceForm(forms.ModelForm):
    class Meta:
        model = Service
        fields = ["titre", "description", "tarif_indicatif", "actif"]


class ServiceGestionView(PortfolioMixin, View):
    def post(self, request, pk=None, supprimer=False):
        profil = self.portfolio().profil
        service = get_object_or_404(Service, pk=pk, profil=profil) if pk else None
        if supprimer:
            service.delete()
            return JsonResponse({"ok": True, "message": "Service supprimé"})
        form = ServiceForm(request.POST, instance=service)
        if not form.is_valid():
            return JsonResponse({"ok": False, "erreurs": _erreurs(form)}, status=400)
        s = form.save(commit=False)
        s.profil = profil
        if not s.pk:
            s.ordre = (profil.services.aggregate(m=Max("ordre"))["m"] or 0) + 1
        s.save()
        return JsonResponse({"ok": True, "id": s.pk, "message": "Service enregistré"})


# =============================================================================
# Site public
# =============================================================================
def contexte_public(request, p, apercu=False, projet=None, essai=None, impression=False,
                    essai_theme=None, brouillon=False, palette=None, strict=False):
    profil, u = p.profil, p.profil.utilisateur
    langues = p.liste_langues() or [profil.langue_principale or "fr"]
    langue = request.GET.get("lang") if request.GET.get("lang") in langues else langues[0]
    principale = profil.langue_principale or langues[0]
    pf._traduire([p], langue, principale)
    if langue != principale:
        pf._traduire([profil], langue, principale)
    m = th.modele_actif(p, essai_theme=essai_theme, essai_modele=essai, brouillon=brouillon, palette=palette)
    essai = essai or essai_theme
    o = pf.options(p)
    en = langue == "en"
    sections = pf.contenu_sections(p, langue, None if en else m["libelles"])
    cvs = pf.cvs_publies(request, p)
    medias = pf.medias_portfolio(p)
    pf.ajouter_sections_virtuelles(sections, p, cvs, medias, en)
    url = _url_publique(request, p)
    base = reverse("portfolio-apercu") if apercu else reverse("portfolio-public", args=[p.slug])
    principale_c = m["principale"] if essai else p.couleur_principale
    secondaire_c = m["secondaire"] if essai else p.couleur_secondaire
    police_t = m["titres"] if essai else p.police_titres
    police_x = m["texte"] if essai else p.police_texte
    polices = [x for x in dict.fromkeys([police_t, police_x, m["mono"]]) if x]
    nom = u.get_full_name() or u.username
    image_partage = (request.build_absolute_uri(p.image_partage.url) if p.image_partage
                     else request.build_absolute_uri(reverse("portfolio-carte", args=[p.slug, "apercu"])))
    ctx = {
        "portfolio": p, "profil": profil, "personne": u, "nom": nom, "m": m, "famille": m["famille"],
        "sections": sections, "menu": [s for s in sections if s.get("dans_menu", True) and s["type"] not in ("a_propos", "contact", "video")],
        "cvs": cvs, "medias": medias, "video_presentation": medias["presentation"],
        "icones_style": m.get("icones", "trait"), "rayon": m.get("rayon", 10),
        "langue": langue, "langues": langues if len(langues) > 1 else [], "en": en,
        "apercu": apercu, "impression": impression, "url_publique": url, "base": base, "options_pf": o,
        "couleur_p": principale_c, "couleur_s": secondaire_c, "police_t": police_t, "police_x": police_x,
        "sur_p": pf.texte_sur(principale_c), "sur_s": pf.texte_sur(secondaire_c),
        "polices_url": "https://fonts.googleapis.com/css2?" + "&".join(
            "family=" + f.replace(" ", "+") + (":wght@400;500;600;700" if f not in ("Anton",) else "") for f in polices
        ) + "&display=swap",
        "whatsapp": pf.numero_whatsapp(profil.telephone) if o.get("whatsapp") else "",
        "email_contact": (profil.email_public or u.email) if o.get("email") else "",
        "telephone": profil.telephone if o.get("telephone") else "",
        "jeton": pf.jeton_formulaire(), "services_contact": list(profil.services.filter(actif=True)),
        "qr": pf.qr_svg(url + "?via=qr", principale_c, 4) if o.get("qr") else None,
        "image_partage": image_partage, "projet": projet,
        "visuel": (p.image_accueil.url if p.image_accueil else (profil.photo.url if profil.photo else "")),
        "theme_css": m.get("css", ""), "theme_js": m.get("js", ""),
        "faits": pf.faits(profil), "chiffres": pf.chiffres_cles(profil), "organisations": pf.organisations(profil),
        "textes_partage": pf.textes_partage(p, url, nom),
        "analytics_ga": p.id_analytics if (p.id_analytics or "").upper().startswith("G-") else "",
        "analytics_plausible": p.id_analytics if p.id_analytics and "." in p.id_analytics and not p.id_analytics.upper().startswith("G-") else "",
        "t": {
            "contact": "Contact" if en else "Me contacter", "cv": "Download my CV" if en else "Télécharger mon CV",
            "voir": "Read the case study" if en else "Lire l'étude de cas", "demo": "Live demo" if en else "Voir en ligne",
            "code": "Source code" if en else "Code source", "contexte": "Context" if en else "Contexte",
            "probleme": "The challenge" if en else "Le problème", "demarche": "Approach" if en else "La démarche",
            "resultats": "Results" if en else "Les résultats", "retour": "All projects" if en else "Tous les projets",
            "envoyer": "Send" if en else "Envoyer", "enregistrer": "Save my contact" if en else "Enregistrer mon contact",
            "disponible": ({"immediate": "Available now", "un_mois": "Available within a month", "trois_mois": "Available within 3 months"}
                           if en else {"immediate": "Disponible immédiatement", "un_mois": "Disponible sous 1 mois",
                                       "trois_mois": "Disponible sous 3 mois"}).get(profil.disponibilite, ""),
            "aujourdhui": "present" if en else "aujourd'hui", "suivant": "Next project" if en else "Projet suivant",
            "partager": "Share" if en else "Partager", "ans": "years of experience" if en else "ans d'expérience",
            "orgs": "organisations" if en else "organisations", "projets_n": "published projects" if en else "projets publiés",
            "confiance": "They worked with me" if en else "Ils m'ont fait confiance",
            "prouve": "Used in" if en else "Mis en œuvre dans", "mobile": "Open to relocation" if en else "Mobilité géographique",
            "permis": "Driving licence" if en else "Permis",
            "mon_cv": "My CV" if en else "Mon CV", "voir_cv": "View" if en else "Consulter",
            "galerie": "Gallery" if en else "Galerie", "presentation": "Introduction video" if en else "Vidéo de présentation",
            "maj": "Updated" if en else "Mis à jour le",
        },
    }
    ctx["cv_principal"] = (reverse("portfolio-cv", args=[p.slug]) if p.cv_telechargeable_id
                           else (cvs[0]["url_pdf"] if cvs else ""))
    if m.get("html"):
        try:
            ctx["theme_html"] = th.rendre(m["html"], ctx, request)
        except th.ErreurTheme as e:
            if strict:
                raise
            journal_pf.error("Thème %s : %s", m.get("slug"), e.message)
            ctx["theme_html"] = ""
    return ctx


class PortfolioPublicMixin:
    apercu = False

    def charger(self, request, slug=None):
        if self.apercu:
            if not request.user.is_authenticated:
                raise Http404
            return pf.portfolio_de(_profil(request))
        p = get_object_or_404(Portfolio.objects.select_related("profil__utilisateur"), slug=slug)
        proprietaire = request.user.is_authenticated and request.user.pk == p.profil.utilisateur_id
        if not p.est_publie and not proprietaire:
            raise Http404("Portfolio non publié.")
        self.proprietaire_non_publie = proprietaire and not p.est_publie
        return p

    def entetes(self, reponse, p):
        if self.apercu or not p.indexable or getattr(self, "proprietaire_non_publie", False):
            reponse["X-Robots-Tag"] = "noindex, nofollow"
        return reponse


@method_decorator(xframe_options_sameorigin, name="dispatch")
class PortfolioPublicView(PortfolioPublicMixin, View):
    def get(self, request, slug=None):
        p = self.charger(request, slug)
        slug_projet = request.GET.get("projet") if self.apercu else None
        if slug_projet:
            return ProjetPublicView.rendre(self, request, p, slug_projet)
        if not self.apercu:
            pf.enregistrer_visite(request, p, request.path)
        essai = request.GET.get("modele") if self.apercu else None
        essai_theme = request.GET.get("theme") if self.apercu else None
        palette = int(request.GET["palette"]) if self.apercu and (request.GET.get("palette") or "").isdigit() else None
        ctx = contexte_public(request, p, self.apercu, essai=essai, essai_theme=essai_theme, palette=palette)
        ctx["non_publie"] = self.apercu or getattr(self, "proprietaire_non_publie", False)
        ctx["essai_modele"] = (essai if essai in mp.PAR_SLUG else None) or (ctx["m"]["nom"] if essai_theme else None)
        ctx["envoye"] = request.GET.get("envoye") == "1"
        return self.entetes(render(request, "portfolio/public/site.html", ctx), p)


class PortfolioApercuView(LoginRequiredMixin, PortfolioPublicView):
    apercu = True


@method_decorator(xframe_options_sameorigin, name="dispatch")
class ProjetPublicView(PortfolioPublicMixin, View):
    def get(self, request, slug, projet):
        p = self.charger(request, slug)
        return self.rendre(request, p, projet)

    def rendre(self, request, p, slug_projet):
        projets = list(p.profil.projets.filter(est_publie=True).order_by("ordre", "-est_phare", "-date_debut")
                       .prefetch_related("images", "categories", "competences_utilisees", "realisations", "traductions"))
        projet = next((x for x in projets if x.slug == slug_projet), None)
        if not projet:
            if self.apercu:                                 # brouillon : visible par son auteur dans l'aperçu
                projet = get_object_or_404(Projet, profil=p.profil, slug=slug_projet)
            else:
                raise Http404
        if not self.apercu:
            pf.enregistrer_visite(request, p, request.path, projet=projet)
        ctx = contexte_public(request, p, self.apercu, projet)
        pf._traduire([projet] + list(projet.realisations.all()), ctx["langue"], p.profil.langue_principale)
        i = next((k for k, x in enumerate(projets) if x.pk == projet.pk), -1)
        ctx.update(
            video=pf.lien_video(projet.video), images=list(projet.images.all()), medias_projet=pf.medias_projet(projet),
            suivant=projets[(i + 1) % len(projets)] if len(projets) > 1 and i >= 0 else None,
            temoins=list(projet.temoignages.filter(visible=True)), non_publie=self.apercu or not projet.est_publie
            or getattr(self, "proprietaire_non_publie", False),
            lien_projet=(lambda x: (ctx["base"] + f"?projet={x.slug}") if self.apercu
                         else reverse("portfolio-projet-public", args=[p.slug, x.slug])),
        )
        if ctx["suivant"]:
            ctx["lien_suivant"] = ctx["lien_projet"](ctx["suivant"])
        return self.entetes(render(request, "portfolio/public/projet.html", ctx), p)


class ContactPublicView(View):
    def post(self, request, slug):
        p = get_object_or_404(Portfolio, slug=slug, est_publie=True, formulaire_contact_actif=True)
        d = request.POST
        en_json = "application/json" in request.headers.get("Accept", "")

        def reponse(ok, message, status=200):
            if en_json:
                return JsonResponse({"ok": ok, "message": message}, status=status)
            return redirect(reverse("portfolio-public", args=[p.slug]) + ("?envoye=1#contact" if ok else "#contact"))

        if d.get("site_internet"):                         # champ piège invisible : un robot l'a rempli
            return reponse(True, "Message envoyé")
        if not pf.jeton_valide(d.get("jeton", "")):
            return reponse(False, "Le formulaire a expiré : rechargez la page puis réessayez.", 400)
        if pf.trop_de_demandes(request, f"contact-{p.pk}"):
            return reponse(False, "Trop de messages envoyés depuis cette connexion. Réessayez dans une heure.", 429)
        nom, email, texte = (d.get("nom") or "").strip(), (d.get("email") or "").strip(), (d.get("message") or "").strip()
        erreurs = []
        if not nom:
            erreurs.append("votre nom")
        try:
            forms.EmailField().clean(email)
        except ValidationError:
            erreurs.append("une adresse e-mail valide")
        if len(texte) < 10:
            erreurs.append("un message d'au moins 10 caractères")
        if erreurs:
            return reponse(False, "Indiquez " + ", ".join(erreurs) + ".", 400)
        service = Service.objects.filter(pk=d.get("service") or 0, profil=p.profil).first()
        m = MessageContact.objects.create(
            portfolio=p, nom=nom[:150], email=email, telephone=(d.get("telephone") or "")[:30],
            entreprise=(d.get("entreprise") or "")[:150], sujet=(d.get("sujet") or "")[:200], message=texte[:5000],
            service=service, statut="spam" if pf.ressemble_a_du_spam(texte) else "nouveau",
        )
        if m.statut == "nouveau":
            u = p.profil.utilisateur
            notifier.envoyer(u, f"Nouveau message de {m.nom}", (m.sujet or m.message)[:200], reverse("portfolio-gestion") + "#messages")
            destinataire = p.email_notification or u.email
            if destinataire:
                corps = (f"{m.nom} vous a écrit depuis votre portfolio EasyCareer.\n\n"
                         f"E-mail : {m.email}\n" + (f"Téléphone : {m.telephone}\n" if m.telephone else "")
                         + (f"Organisation : {m.entreprise}\n" if m.entreprise else "")
                         + (f"Service : {service.titre}\n" if service else "") + f"\n{m.message}\n\n"
                         "Répondez directement à cet e-mail pour lui écrire.")
                try:
                    EmailMessage(f"[Portfolio] {m.sujet or 'Nouveau message de ' + m.nom}", corps,
                                 to=[destinataire], reply_to=[m.email]).send(fail_silently=True)
                except Exception:
                    pass
        merci = "Message sent. Thank you!" if request.GET.get("lang") == "en" else "Message envoyé. Merci, je vous réponds rapidement."
        return reponse(True, merci)


class CVPortfolioView(View):
    def get(self, request, slug):
        p = get_object_or_404(Portfolio.objects.select_related("cv_telechargeable__modele"), slug=slug, est_publie=True)
        cv = p.cv_telechargeable
        if not cv:
            raise Http404
        try:
            contenu = pdf_du_cv(request, cv)
        except Exception:
            return HttpResponse("Le CV n'a pas pu être généré pour le moment. Réessayez dans un instant.",
                                status=503, content_type="text/plain; charset=utf-8")
        pf.enregistrer_visite(request, p, request.path, cv=True)
        r = HttpResponse(contenu, content_type="application/pdf")
        r["Content-Disposition"] = f'inline; filename="{nom_du_fichier(cv)}"'
        r["X-Robots-Tag"] = "noindex"
        return r


class VCardView(View):
    def get(self, request, slug):
        p = get_object_or_404(Portfolio.objects.select_related("profil__utilisateur"), slug=slug, est_publie=True)
        r = HttpResponse(pf.vcard(p, _url_publique(request, p)), content_type="text/vcard; charset=utf-8")
        r["Content-Disposition"] = f'attachment; filename="{p.slug}.vcf"'
        return r


class TemoignageEcrireView(View):
    """Page publique : la personne sollicitée écrit son témoignage (publié après validation du titulaire)."""

    def dispatch(self, request, *args, **kwargs):
        self.donnees = pf.lire_jeton_temoignage(kwargs["jeton"])
        if not self.donnees:
            return render(request, "portfolio/public/temoignage.html", {"expire": True}, status=410)
        self.profil = get_object_or_404(ProfilModele.objects.select_related("utilisateur"), pk=self.donnees["p"])
        return super().dispatch(request, *args, **kwargs)

    def contexte(self, **extra):
        projet = Projet.objects.filter(pk=self.donnees.get("pr"), profil=self.profil).first() if self.donnees.get("pr") else None
        p = getattr(self.profil, "portfolio", None)
        return {"profil": self.profil, "nom": self.profil.utilisateur.get_full_name() or self.profil.utilisateur.username,
                "projet": projet, "nom_invite": self.donnees.get("n", ""), "portfolio": p, **extra}

    def get(self, request, jeton):
        return render(request, "portfolio/public/temoignage.html", self.contexte())

    def post(self, request, jeton):
        d = request.POST
        if d.get("site_internet"):
            return render(request, "portfolio/public/temoignage.html", self.contexte(merci=True))
        if pf.trop_de_demandes(request, f"temoignage-{self.profil.pk}", 5):
            return render(request, "portfolio/public/temoignage.html", self.contexte(erreur="Trop d'envois depuis cette connexion. Réessayez plus tard."), status=429)
        nom, texte = (d.get("auteur_nom") or "").strip(), (d.get("texte") or "").strip()
        if not nom or len(texte) < 30:
            return render(request, "portfolio/public/temoignage.html",
                          self.contexte(erreur="Indiquez votre nom et un témoignage d'au moins 30 caractères.", saisie=d), status=400)
        note = d.get("note")
        projet = self.contexte()["projet"]
        Temoignage.objects.create(
            profil=self.profil, auteur_nom=nom[:150], auteur_poste=(d.get("auteur_poste") or "")[:150],
            auteur_entreprise=(d.get("auteur_entreprise") or "")[:150], auteur_lien=(d.get("auteur_lien") or "")[:200],
            texte=texte[:2000], note=int(note) if note in {"1", "2", "3", "4", "5"} else None, projet=projet,
            date=timezone.localdate(), autorisation_publication=bool(d.get("autorisation")), visible=False,
        )
        notifier.envoyer(self.profil.utilisateur, f"{nom} a écrit un témoignage",
                         "Relisez-le puis affichez-le sur votre portfolio.", reverse("portfolio-gestion") + "#avis")
        return render(request, "portfolio/public/temoignage.html", self.contexte(merci=True))


# =============================================================================
# Modèles, cartes de partage, version PDF
# =============================================================================
class ModeleAppliquerView(PortfolioMixin, View):
    """Applique un modèle : structure, couleurs, polices, ordre et vocabulaire des sections."""

    def post(self, request):
        p = self.portfolio()
        d = _json_requete(request)
        if d.get("theme"):
            return self.appliquer_theme(p, d)
        m = mp.PAR_SLUG.get(d.get("modele"))
        if not m:
            return JsonResponse({"ok": False, "erreur": "Modèle inconnu."}, status=400)
        fam = mp.FAMILLES[m["famille"]]
        mode = d.get("mode") if d.get("mode") in ("clair", "sombre") else m["mode"]
        p.options = {**(p.options or {}), "modele": m["slug"], "mode": mode}
        p.couleur_principale, p.couleur_secondaire = m["principale"], m["secondaire"]
        p.police_titres, p.police_texte = m["titres"] or fam["titres"], m["texte"] or fam["texte"]
        p.theme = "sombre" if mode == "sombre" else "clair"
        p.save(update_fields=["options", "couleur_principale", "couleur_secondaire", "police_titres",
                              "police_texte", "theme"])
        ordre = m["ordre"] or fam["ordre"]
        rang = {t: i for i, t in enumerate(ordre)}
        sections = sorted(p.sections.all(), key=lambda s: (rang.get(s.type, 100), s.ordre))
        with transaction.atomic():
            for i, s in enumerate(sections):
                s.ordre = i
                s.titre_personnalise = ""
                if s.type in rang:
                    s.visible = True
                elif s.type != "personnalisee":
                    s.visible = False
                s.save(update_fields=["ordre", "titre_personnalise", "visible"])
        return JsonResponse({"ok": True, "message": f"Modèle « {m['nom']} » appliqué"})

    def appliquer_theme(self, p, d):
        from .models import ThemePortfolio
        from . import paiements
        theme = ThemePortfolio.objects.filter(slug=d["theme"], statut=ThemePortfolio.Statut.PUBLIE).first()
        if not theme:
            return JsonResponse({"ok": False, "erreur": "Ce thème n'est plus disponible."}, status=400)
        if theme.est_premium and not paiements.est_premium(self.request.user):
            return JsonResponse({"ok": False, "erreur": "Ce thème est réservé aux comptes Premium.",
                                 "premium": reverse("premium")}, status=402)
        r = th.reglages_complets(theme.reglages_publies, theme.famille)
        palette = int(d.get("palette") or 0)
        palette = palette if 0 <= palette < len(r["palettes"]) else 0
        mode = d.get("mode") if d.get("mode") in ("clair", "sombre") else (p.options or {}).get("mode") or r["mode"]
        p.options = {**(p.options or {}), "theme": theme.slug, "palette": palette, "mode": mode}
        p.options.pop("modele", None)
        p.couleur_principale, p.couleur_secondaire = r["palettes"][palette]
        p.police_titres, p.police_texte = r["titres"], r["texte"]
        p.theme = "sombre" if mode == "sombre" else "clair"
        p.save(update_fields=["options", "couleur_principale", "couleur_secondaire", "police_titres", "police_texte", "theme"])
        if not d.get("garder_sections"):
            rang = {t: i for i, t in enumerate(r["ordre"])}
            with transaction.atomic():
                for i, s in enumerate(sorted(p.sections.all(), key=lambda s: (rang.get(s.type, 100), s.ordre))):
                    s.ordre, s.titre_personnalise = i, ""
                    if s.type in rang:
                        s.visible = True
                    s.save(update_fields=["ordre", "titre_personnalise", "visible"])
        return JsonResponse({"ok": True, "message": f"Thème « {theme.nom} » appliqué"})


class CartePartageView(View):
    """Image de partage générée : p/<slug>/carte-<format>.png"""

    def get(self, request, slug, format_):
        if format_ not in pf.FORMATS_CARTE:
            raise Http404
        p = get_object_or_404(Portfolio.objects.select_related("profil__utilisateur"), slug=slug)
        proprietaire = request.user.is_authenticated and request.user.pk == p.profil.utilisateur_id
        if not p.est_publie and not proprietaire:
            raise Http404
        ctx = contexte_public(request, p)
        ctx.update(format=format_, dim=pf.FORMATS_CARTE[format_],
                   projets_cartes=[x for x in p.profil.projets.filter(est_publie=True).prefetch_related("images")
                                   .order_by("-est_phare", "ordre") if x.image_couverture][:3])
        html = render_to_string("portfolio/public/carte.html", ctx, request)
        if request.GET.get("html") and proprietaire:
            return HttpResponse(html)
        try:
            octets = pf.carte_png(request, p, format_, html)
        except Exception:
            return HttpResponse("Image indisponible pour le moment.", status=503, content_type="text/plain; charset=utf-8")
        r = HttpResponse(octets, content_type="image/png")
        if request.GET.get("telecharger"):
            r["Content-Disposition"] = f'attachment; filename="{p.slug}-{format_}.png"'
        r["Cache-Control"] = "public, max-age=3600"
        return r


class PortfolioPDFView(PortfolioPublicMixin, View):
    """Le portfolio en PDF, à joindre à un e-mail ou une candidature."""

    def get(self, request, slug):
        p = self.charger(request, slug)
        ctx = contexte_public(request, p, impression=True)
        ctx["non_publie"] = False
        html = render_to_string("portfolio/public/site.html", ctx, request)
        try:
            octets = pdf_html(request, html)
        except Exception:
            return HttpResponse("Le PDF n'a pas pu être généré pour le moment.", status=503,
                                content_type="text/plain; charset=utf-8")
        nom = slugify(p.profil.utilisateur.get_full_name() or p.slug)
        r = HttpResponse(octets, content_type="application/pdf")
        r["Content-Disposition"] = f'{"attachment" if request.GET.get("telecharger") else "inline"}; filename="portfolio-{nom}.pdf"'
        return self.entetes(r, p)


# =============================================================================
# CV publiés et médias (photos, vidéos)
# =============================================================================
def _cv_du_portfolio(request, slug, cv_id):
    p = get_object_or_404(Portfolio.objects.select_related("profil__utilisateur"), slug=slug)
    proprietaire = request.user.is_authenticated and request.user.pk == p.profil.utilisateur_id
    if not p.est_publie and not proprietaire:
        raise Http404
    ids = {int(c["id"]) for c in (pf.options(p).get("cvs") or []) if str(c.get("id", "")).isdigit()}
    if p.cv_telechargeable_id:
        ids.add(p.cv_telechargeable_id)
    if cv_id not in ids and not proprietaire:
        raise Http404
    return p, get_object_or_404(CV.objects.select_related("modele"), pk=cv_id, profil=p.profil)


class CVPublieView(View):
    """p/<slug>/cv/<id>/ : un des CV publiés, en PDF."""

    def get(self, request, slug, cv_id):
        p, cv = _cv_du_portfolio(request, slug, cv_id)
        try:
            contenu = pdf_du_cv(request, cv)
        except Exception:
            return HttpResponse("Le CV n'a pas pu être généré pour le moment.", status=503, content_type="text/plain; charset=utf-8")
        pf.enregistrer_visite(request, p, request.path, cv=True)
        r = HttpResponse(contenu, content_type="application/pdf")
        r["Content-Disposition"] = f'{"attachment" if request.GET.get("telecharger") else "inline"}; filename="{nom_du_fichier(cv)}"'
        r["X-Robots-Tag"] = "noindex"
        return r


class CVImagePublieeView(View):
    """p/<slug>/cv/<id>/apercu.png : première page, pour la vignette du site."""

    def get(self, request, slug, cv_id):
        p, cv = _cv_du_portfolio(request, slug, cv_id)
        try:
            octets = pf.image_cv_en_cache(request, cv)
        except Exception:
            return HttpResponse(status=503)
        r = HttpResponse(octets, content_type="image/png")
        r["Cache-Control"] = "public, max-age=86400"
        return r


class PortfolioCVsView(PortfolioMixin, View):
    """Choix des CV montrés sur le portfolio, leur libellé, leur ordre et leur place."""

    def post(self, request):
        p = self.portfolio()
        d = _json_requete(request)
        mes_cv = set(CV.objects.filter(profil=p.profil).values_list("pk", flat=True))
        choix = []
        for c in d.get("cvs") or []:
            if str(c.get("id", "")).isdigit() and int(c["id"]) in mes_cv:
                choix.append({"id": int(c["id"]), "libelle": (c.get("libelle") or "").strip()[:80]})
        position = d.get("position") if d.get("position") in ("debut", "apres_apropos", "fin") else "apres_apropos"
        p.options = {**(p.options or {}), "cvs": choix[:6], "cv_position": position,
                     "video_visible": bool(d.get("video_visible", True))}
        p.save(update_fields=["options"])
        return JsonResponse({"ok": True, "message": f"{len(choix)} CV publié{'s' if len(choix) > 1 else ''} sur le portfolio"
                             if choix else "Aucun CV affiché sur le portfolio"})


class MediaAjouterView(PortfolioMixin, View):
    """Ajout de photos, de vidéos (fichier) ou de liens vidéo : présentation, galerie ou projet."""

    def post(self, request):
        from django.core.files.base import ContentFile
        from django.db.models import Max as _Max
        from .models import MediaPortfolio
        p = self.portfolio()
        emplacement = request.POST.get("emplacement", "galerie")
        if emplacement not in ("presentation", "galerie", "projet"):
            return JsonResponse({"ok": False, "erreur": "Emplacement inconnu."}, status=400)
        projet = None
        if emplacement == "projet":
            projet = get_object_or_404(Projet, pk=request.POST.get("projet") or 0, profil=p.profil)
        titre = (request.POST.get("titre") or "")[:150]
        ajoutes, erreurs = [], []
        base = MediaPortfolio.objects.filter(portfolio=p, projet=projet, emplacement=emplacement)
        ordre = base.aggregate(m=_Max("ordre"))["m"] or 0
        if emplacement == "presentation":                  # une seule vidéo de présentation
            for ancien in base:
                if ancien.fichier:
                    ancien.fichier.delete(save=False)
                if ancien.miniature:
                    ancien.miniature.delete(save=False)
                ancien.delete()
        lien = (request.POST.get("lien") or "").strip()
        if lien:
            if not lien.startswith("https://"):
                erreurs.append("Le lien doit commencer par https://")
            else:
                ordre += 1
                m = MediaPortfolio.objects.create(portfolio=p, projet=projet, emplacement=emplacement, genre="video",
                                                  lien=lien[:200], titre=titre, ordre=ordre)
                if not pf.lien_video(lien):
                    erreurs.append("Lien enregistré, mais seuls YouTube et Vimeo s'affichent dans la page ; les autres ouvrent un nouvel onglet.")
                ajoutes.append(pf.media_dict(m))
        for f in request.FILES.getlist("fichiers")[:12]:
            type_ = (f.content_type or "").split(";")[0]
            if type_ in pf.TYPES_VIDEOS:
                if f.size > pf.POIDS_VIDEO_MAX:
                    erreurs.append(f"« {f.name} » dépasse 80 Mo : publiez-la sur YouTube et collez le lien.")
                    continue
                ordre += 1
                m = MediaPortfolio(portfolio=p, projet=projet, emplacement=emplacement, genre="video", titre=titre or f.name.rsplit(".", 1)[0][:150], ordre=ordre)
                m.fichier.save(f"{slugify(f.name.rsplit('.', 1)[0])[:60] or 'video'}.{pf.TYPES_VIDEOS[type_]}", f, save=False)
                image, duree = pf.miniature_video(m.fichier.path) if hasattr(m.fichier, "path") else (None, None)
                if image:
                    m.miniature.save(f"{slugify(m.titre)[:50] or 'video'}.jpg", ContentFile(image), save=False)
                m.duree = duree
                m.save()
                ajoutes.append(pf.media_dict(m))
            elif type_ in pf.TYPES_IMAGES:
                if emplacement == "presentation":
                    erreurs.append("La présentation attend une vidéo.")
                    continue
                image, erreur = pf.preparer_image(f)
                if erreur:
                    erreurs.append(erreur)
                    continue
                ordre += 1
                m = MediaPortfolio.objects.create(portfolio=p, projet=projet, emplacement=emplacement, genre="photo",
                                                  fichier=image, titre=titre, ordre=ordre)
                ajoutes.append(pf.media_dict(m))
            else:
                erreurs.append(f"« {f.name} » : format non pris en charge (photos JPEG, PNG, WebP ; vidéos MP4, WebM, MOV).")
        n = len(ajoutes)
        return JsonResponse({"ok": bool(ajoutes), "medias": ajoutes, "erreurs": erreurs,
                             "message": f"{n} média{'s' if n > 1 else ''} ajouté{'s' if n > 1 else ''}" if n else (erreurs[0] if erreurs else "Rien à ajouter.")},
                            status=200 if ajoutes else 400)


class MediaActionView(PortfolioMixin, View):
    def post(self, request, pk, action):
        from .models import MediaPortfolio
        m = get_object_or_404(MediaPortfolio, pk=pk, portfolio=self.portfolio())
        if action == "supprimer":
            for champ in (m.fichier, m.miniature):
                if champ:
                    champ.delete(save=False)
            m.delete()
            return JsonResponse({"ok": True, "message": "Média supprimé"})
        if action == "legende":
            d = _json_requete(request)
            m.titre, m.legende = (d.get("titre") or "")[:150], (d.get("legende") or "")[:300]
            m.save(update_fields=["titre", "legende"])
            return JsonResponse({"ok": True, "message": "Légende enregistrée"})
        if action in ("monter", "descendre"):
            freres = list(MediaPortfolio.objects.filter(portfolio=m.portfolio, projet=m.projet, emplacement=m.emplacement).order_by("ordre", "pk"))
            i = freres.index(m)
            j = i - 1 if action == "monter" else i + 1
            if 0 <= j < len(freres):
                freres[i], freres[j] = freres[j], freres[i]
                for k, x in enumerate(freres):
                    if x.ordre != k:
                        x.ordre = k
                        x.save(update_fields=["ordre"])
            return JsonResponse({"ok": True})
        raise Http404
