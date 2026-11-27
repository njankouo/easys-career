from django.shortcuts import render
from django.views.generic import ListView, TemplateView
from random import randint
import json
import logging
import secrets
from datetime import timedelta
from .models import *
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.contrib.auth.mixins import LoginRequiredMixin
from django.utils import timezone
from django.contrib.auth import get_user_model, login
from django.core.mail import send_mail
from django.http import JsonResponse
from django.urls import reverse
from django.views import View
from django.contrib.auth import logout
from urllib.parse import urlencode
from django.contrib import messages
from django.shortcuts import redirect
from django.contrib.auth import get_user_model, login
from django.core.cache import cache
from .tasks import *
class Index(TemplateView):
	template_name='accueil.html'

class Login(TemplateView):
	template_name='connexion.html'

class EspaceUtilisateur(LoginRequiredMixin,TemplateView):
	template_name = 'espace.html'


class Inscription(TemplateView):
	template_name = 'inscription.html'

class Profil(LoginRequiredMixin,TemplateView):
	template_name='profil/profil.html'

User = get_user_model()
journal = logging.getLogger(__name__)
ENVOIS_PAR_HEURE = 5
VERIFICATIONS_PAR_HEURE = 20  # adresses testées par IP et par heure


def lire_donnees(request):
    """Accepte un formulaire classique (FormData) ou du JSON envoyé par fetch."""
    if request.content_type == "application/json":
        try:
            return json.loads(request.body or "{}")
        except ValueError:
            return {}
    return request.POST


class EnvoiCodeView(View):
    """Étape 1 de connexion.html : reçoit l'adresse et envoie un code."""

    def post(self, request):
        donnees = lire_donnees(request)
        email = (donnees.get("email") or "").strip().lower()
        if "@" not in email or len(email) > 254:
            return JsonResponse({"ok": False, "erreur": "Indiquez une adresse e-mail valide."}, status=400)

        # Limite les vérifications d'adresse par IP : on dit maintenant si un compte existe,
        # il faut donc empêcher qu'un robot teste des milliers d'adresses.
        ip = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip() or request.META.get("REMOTE_ADDR", "")
        cle = f"ec-verif-adresse:{ip}"
        if cache.get(cle, 0) >= VERIFICATIONS_PAR_HEURE:
            return JsonResponse({"ok": False, "erreur": "Trop de tentatives. Réessayez dans une heure."}, status=429)
        cache.add(cle, 0, 3600)
        cache.incr(cle)

        utilisateur = User.objects.filter(email__iexact=email).first()
        if not utilisateur:
            # Demande produit : dire clairement que le compte n'existe pas et proposer l'inscription
            return JsonResponse(
                {
                    "ok": False,
                    "code": "inconnu",
                    "erreur": "Aucun compte EasyCareer n'utilise cette adresse.",
                    "inscription": f"{reverse('inscription')}?{urlencode({'email': email})}",
                },
                status=404,
            )
        if utilisateur:
            une_heure = timezone.now() - timedelta(hours=1)
            if utilisateur.codes_connexion.filter(cree_le__gte=une_heure).count() >= ENVOIS_PAR_HEURE:
                return JsonResponse(
                    {"ok": False, "erreur": "Trop de codes demandés. Réessayez dans une heure."}, status=429
                )
            code = CodeConnexion.creer_pour(utilisateur)
            try:
                send_mail(
                    subject="Votre code de connexion EasyCareer",
                    message=(
                        f"Bonjour,\n\nVotre code de connexion : {code}\n"
                        "Il est valable 10 minutes et ne sert qu'une fois.\n\n"
                        "Vous n'avez rien demandé ? Ignorez cet e-mail.\n\nL'équipe EasyCareer"
                    ),
                    from_email=None,  # utilise DEFAULT_FROM_EMAIL
                    recipient_list=[utilisateur.email],
                )
            except Exception:
                journal.exception("Envoi du code impossible pour l'utilisateur %s", utilisateur.pk)
                return JsonResponse(
                    {"ok": False, "erreur": "L'e-mail n'a pas pu partir. Réessayez dans un instant."}, status=503
                )

        request.session["email_connexion"] = email
        return JsonResponse({"ok": True})


class VerificationCodeView(View):
    """Étape 2 de connexion.html : vérifie le code et ouvre la session."""

    def post(self, request):
        donnees = lire_donnees(request)
        code = "".join(c for c in (donnees.get("code") or "") if c.isdigit())
        email = request.session.get("email_connexion")
        if not email or len(code) != 6:
            return JsonResponse({"ok": False, "erreur": "Demandez un nouveau code."}, status=400)

        utilisateur = User.objects.filter(email__iexact=email).first()
        dernier = utilisateur.codes_connexion.first() if utilisateur else None
        if not dernier or not dernier.valide:
            return JsonResponse(
                {"ok": False, "erreur": "Ce code a expiré ou a été bloqué. Demandez-en un nouveau."}, status=400
            )

        if not dernier.verifier(code):
            return JsonResponse(
                {
                    "ok": False,
                    "erreur": "Ce code n'est pas le bon. Vérifiez le dernier e-mail reçu.",
                    "essais_restants": max(0, CodeConnexion.ESSAIS_MAX - dernier.essais),
                },
                status=400,
            )

        # Compte créé par inscription.html : il devient actif au premier code validé
        if not utilisateur.is_active:
            utilisateur.is_active = True
            utilisateur.save(update_fields=["is_active"])

        login(request, utilisateur, backend="django.contrib.auth.backends.ModelBackend")
        request.session.pop("email_connexion", None)
        if utilisateur.is_superuser:
        	return JsonResponse({"ok": True, "redirection": reverse("espace-administrateur")})

        return JsonResponse({"ok": True, "redirection": reverse("espace-utilisateur")})

class Logout(View):
    http_method_names = ["post"] 

    def post(self, request):
        prenom = request.user.first_name if request.user.is_authenticated else ""
        logout(request)  # vide la session et renouvelle la clé
        messages.success(request, f"À bientôt {prenom} !".replace("  ", " "))
        return redirect("login")


class InscriptionUser(View):
	model = User

	def post(request):
		if request.method =='POST':
			nom = request.POST.get('nom')
			prenom = request.POST.get('prenom')
			tel = request.POST.get('tel')
			email = request.POST.get('email')
			situation_actuel = request.POST.get('situation_actuel')
			pays = request.POST.get('pays')
			ville = request.POST.get('ville')
			poste_vise = request.POST.get('poste_vise')
			accept_consdition_utilisation = request.POST.get('accept_consdition_utilisation')
			accept_conseil_cv = request.POST.get('accept_conseil_cv')
			otp_code = random.randint(1,100000)

			user_create = User.objects.create(username=email, )


class EspaceAdmin(LoginRequiredMixin,TemplateView):
	template_name='admin.html'


class custom_404_view(TemplateView):
	template_name='404.html'

class custom_500_view(TemplateView):
	template_name='500.html'