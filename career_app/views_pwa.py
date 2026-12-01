"""Application installable (PWA) : manifeste, service worker et page hors ligne.

Le service worker est servi à la racine du site (/sw.js) pour couvrir toutes les pages.
Il garde les pages déjà visitées et les fichiers statiques pour une connexion faible ou absente ;
les modifications faites hors ligne sont gardées sur le téléphone par static/js/hors_ligne.js.
"""
import json

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.views import View
from django.views.decorators.cache import cache_control
from django.utils.decorators import method_decorator


def version():
    return str(getattr(settings, "VERSION_STATIQUE", "") or getattr(settings, "PWA_VERSION", "1"))


class ManifesteView(View):
    def get(self, request):
        donnees = {
            "name": "EasyCareer",
            "short_name": "EasyCareer",
            "description": "CV, lettres de motivation et portfolio, depuis votre téléphone.",
            "lang": "fr",
            "start_url": "/espace-utilisateur/?source=application",
            "scope": "/",
            "display": "standalone",
            "orientation": "portrait",
            "background_color": "#F6F1E9",
            "theme_color": "#123F47",
            "icons": [
                {"src": static("img/app-192.png"), "sizes": "192x192", "type": "image/png"},
                {"src": static("img/app-512.png"), "sizes": "512x512", "type": "image/png"},
                {"src": static("img/app-maskable-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
            ],
            "shortcuts": [
                {"name": "Mes CV", "url": "/espace-utilisateur/"},
                {"name": "Nouvelle lettre", "url": "/lettres/nouvelle/"},
            ],
        }
        return HttpResponse(json.dumps(donnees, ensure_ascii=False), content_type="application/manifest+json")


@method_decorator(cache_control(no_cache=True, max_age=0), name="dispatch")
class ServiceWorkerView(View):
    def get(self, request):
        reponse = render(request, "pwa/sw.js", {"version": version(), "statique": settings.STATIC_URL},
                         content_type="application/javascript")
        reponse["Service-Worker-Allowed"] = "/"
        return reponse


class HorsLigneView(View):
    def get(self, request):
        return render(request, "pwa/hors_ligne.html")
