"""Pages publiques pour les moteurs de recherche : exemples de CV et de lettres, sitemap.xml, robots.txt.

    /exemples/                         toutes les pages publiées, filtrables
    /exemples/<cv|lettre>/<slug>/      une page d'exemple
    /sitemap.xml  et  /robots.txt
"""
import json
from urllib.parse import quote

from django.conf import settings
from django.db.models import F, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.urls import NoReverseMatch, reverse
from django.utils.html import escape
from django.views import View

from .models import PageExemple


def site(request):
    return (getattr(settings, "SITE_URL", "") or request.build_absolute_uri("/")).rstrip("/")


def _url(nom, *args):
    try:
        return reverse(nom, args=args)
    except NoReverseMatch:
        return ""


class ExemplesView(View):
    def get(self, request):
        pages = PageExemple.objects.filter(publie=True)
        genre = request.GET.get("type", "")
        if genre in dict(PageExemple.Genre.choices):
            pages = pages.filter(genre=genre)
        q = (request.GET.get("q") or "").strip()[:60]
        if q:
            pages = pages.filter(Q(titre__icontains=q) | Q(metier__icontains=q) | Q(pays__icontains=q) | Q(secteur__icontains=q))
        pays = sorted({p for p in PageExemple.objects.filter(publie=True).values_list("pays", flat=True) if p})
        if request.GET.get("pays") in pays:
            pages = pages.filter(pays=request.GET["pays"])
        return render(request, "public/exemples.html", {
            "pages": pages, "genre": genre, "q": q, "pays": pays, "pays_choisi": request.GET.get("pays", ""),
            "canonique": site(request) + reverse("exemples"),
        })


class ExempleView(View):
    def get(self, request, genre, slug):
        page = get_object_or_404(PageExemple, genre=genre, slug=slug, publie=True)
        PageExemple.objects.filter(pk=page.pk).update(vues=F("vues") + 1)
        voisines = PageExemple.objects.filter(publie=True).exclude(pk=page.pk)
        proches = list(voisines.filter(Q(metier__iexact=page.metier) | Q(pays__iexact=page.pays, genre=page.genre))[:3])
        if len(proches) < 3:
            proches += list(voisines.filter(genre=page.genre).exclude(pk__in=[p.pk for p in proches])[:3 - len(proches)])
        canonique = site(request) + page.get_absolute_url()
        # Où mène le bouton : la création du document (après inscription si besoin)
        if page.genre == PageExemple.Genre.CV:
            cible = _url("editeur-cv-principal")
        else:
            cible = _url("lettre-nouvelle") + f"?poste={quote(page.metier)}" + (f"&mise_en_page={quote(page.theme_lettre.slug)}" if page.theme_lettre_id else "")
        if not request.user.is_authenticated:
            cible = (_url("inscription") or "/") + "?next=" + quote(cible, safe="")
        donnees = [
            {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Exemples", "item": site(request) + reverse("exemples")},
                {"@type": "ListItem", "position": 2, "name": page.get_genre_display(), "item": site(request) + reverse("exemples") + f"?type={page.genre}"},
                {"@type": "ListItem", "position": 3, "name": page.titre, "item": canonique}]},
            {"@context": "https://schema.org", "@type": "Article", "headline": page.titre, "description": page.meta_description,
             "inLanguage": "fr", "mainEntityOfPage": canonique,
             "datePublished": page.date_publication.isoformat() if page.date_publication else None,
             "dateModified": page.date_modification.isoformat(),
             "publisher": {"@type": "Organization", "name": "EasyCareer"}},
        ]
        if page.faq:
            donnees.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": f.get("q", ""), "acceptedAnswer": {"@type": "Answer", "text": f.get("r", "")}}
                for f in page.faq if f.get("q")]})
        return render(request, "public/exemple.html", {
            "page": page, "ex": page.exemple or {}, "proches": proches, "cible": cible, "canonique": canonique,
            "donnees_structurees": json.dumps(donnees, ensure_ascii=False).replace("</", "<\\/"),
        })


class SitemapView(View):
    def get(self, request):
        base = site(request)
        adresses = [(base + "/", None), (base + reverse("exemples"), None)]
        for nom in ("premium", "cgu", "confidentialite"):
            if _url(nom):
                adresses.append((base + _url(nom), None))
        for p in PageExemple.objects.filter(publie=True).only("genre", "slug", "date_modification"):
            adresses.append((base + p.get_absolute_url(), p.date_modification))
        try:
            from .models import Portfolio
            champ_publie = "est_publie" if any(f.name == "est_publie" for f in Portfolio._meta.get_fields()) else None
            for pf in (Portfolio.objects.filter(**{champ_publie: True}) if champ_publie else Portfolio.objects.none()).only("slug", "date_modification"):
                if pf.slug and _url("portfolio-public", pf.slug):
                    adresses.append((base + _url("portfolio-public", pf.slug), pf.date_modification))
        except Exception:
            pass
        lignes = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        for loc, modif in adresses:
            lignes.append(f"  <url><loc>{escape(loc)}</loc>" + (f"<lastmod>{modif:%Y-%m-%d}</lastmod>" if modif else "") + "</url>")
        lignes.append("</urlset>")
        return HttpResponse("\n".join(lignes), content_type="application/xml")


class RobotsView(View):
    def get(self, request):
        prives = ["/admin/", "/espace-utilisateur/", "/espace-administrateur/", "/studio/", "/cv/editeur/", "/lettres/",
                  "/parametres/", "/profil/", "/candidature/", "/offres/", "/portfolio/", "/premium/payer/", "/premium/recu/"]
        texte = "User-agent: *\n" + "".join(f"Disallow: {p}\n" for p in prives) + "Allow: /exemples/\nAllow: /p/\n\n"
        texte += f"Sitemap: {site(request)}{reverse('sitemap')}\n"
        return HttpResponse(texte, content_type="text/plain")
