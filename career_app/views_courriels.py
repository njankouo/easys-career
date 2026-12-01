"""Désinscription des e-mails de conseils (lien en bas de chaque e-mail, sans connexion)."""
from django.contrib.auth import get_user_model
from django.core import signing
from django.db import IntegrityError
from django.shortcuts import render
from django.views import View

from . import courriels


class DesinscriptionView(View):
    def _utilisateur(self, jeton):
        try:
            d = signing.loads(jeton, salt=courriels.SEL, max_age=60 * 60 * 24 * 365)
        except signing.BadSignature:
            return None
        return get_user_model().objects.filter(pk=d.get("u")).first()

    def get(self, request, jeton):
        return render(request, "emails/desinscription.html", {"invalide": self._utilisateur(jeton) is None})

    def post(self, request, jeton):
        from .models import CourrielEnvoye
        u = self._utilisateur(jeton)
        if u is None:
            return render(request, "emails/desinscription.html", {"invalide": True})
        try:
            CourrielEnvoye.objects.get_or_create(utilisateur=u, genre="desinscription", cle="")
        except IntegrityError:
            pass
        return render(request, "emails/desinscription.html", {"fait": True})
