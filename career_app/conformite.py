"""
Consentements (CGU, traitement par l'IA) et garde des routes qui envoient des données à l'IA.

Loi camerounaise n° 2024/017 du 23 décembre 2024 sur la protection des données à caractère
personnel : informer, recueillir un consentement, permettre de le retirer, d'accéder à ses données
et de les effacer. Le transfert vers un pays tiers (l'API d'Anthropic) est encadré : faites valider
votre dossier par l'Autorité de protection des données (APDP) et par un juriste.
"""
from functools import wraps

from django.conf import settings
from django.http import JsonResponse

VERSIONS = getattr(settings, "VERSIONS_TEXTES_LEGAUX", {"cgu": "2026-12", "ia": "2026-12"})


def a_consenti(user, type_):
    if not getattr(user, "is_authenticated", False):
        return False
    from .models import Consentement
    dernier = Consentement.objects.filter(utilisateur=user, type=type_).order_by("-date").first()
    return bool(dernier and dernier.accepte and dernier.version == VERSIONS.get(type_))


def enregistrer(request, type_, accepte=True):
    from .models import Consentement
    ip = (request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip() or request.META.get("REMOTE_ADDR")) or None
    return Consentement.objects.create(utilisateur=request.user, type=type_, version=VERSIONS.get(type_, "1"),
                                       accepte=accepte, adresse_ip=ip)


def ia_requise(vue):
    """Pour les routes qui envoient un document à l'IA : sans accord, réponse 428 que espace.js
    transforme en fenêtre de consentement, puis relance la demande. Sans clé d'API, rien ne part :
    aucun accord n'est demandé."""
    @wraps(vue)
    def garde(request, *args, **kwargs):
        sans_ia = request.POST.get("depart") in ("modele", "vierge")          # lettre sans assistant
        if request.method == "POST" and request.user.is_authenticated and not sans_ia:
            from . import candidature_ia
            if candidature_ia.ia_disponible() and not a_consenti(request.user, "ia"):
                r = JsonResponse({"ok": False, "consentement": "ia",
                                  "erreur": "Avant d'utiliser l'assistant, acceptez le traitement de vos documents par l'IA."}, status=428)
                r["X-Consentement"] = "ia"
                return r
        return vue(request, *args, **kwargs)
    return garde
