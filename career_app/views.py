"""Vues d'EasyCareer.

Plan du fichier (chercher le numéro, ex. « 5. ÉDITEUR ») :
    1. Constantes
    2. Utilitaires
    3. Pages publiques ........ Index (accueil + carte), Login, pages d'erreur
    4. Inscription ............ Inscription, InscriptionUser, SearchCities, CheckEmail
    5. Connexion par code ..... EnvoiCodeView, VerificationCodeView, Logout
    6. Espace utilisateur ..... EspaceUtilisateur, EspaceAdmin, Profil, ProfilView, VillesView
    7. Éditeur de CV .......... EditeurView, EnregistrerCVView, ApercuCVView, ModelView
    8. Studio des modèles ..... StudioModelesView, ModeleEditView, ModeleApercuView,
                                DupliquerModeleView, BasculerModeleView (réservé à l'équipe)
    9. Galerie des modèles .... ModeleVignetteView (vrai rendu des modèles dans les cartes)
   10. Exemple et assistant ... ContenuExempleView, AssistantIAView
   11. Rubriques du parcours .. RubriqueListeView, RubriqueFormView, RubriqueSupprimerView
   12. Export PDF ............ TelechargerPDFView (Chromium, WeasyPrint en secours)
   13. Adapter à une offre ... OffreAnalyserView, OffreView, OffreActionView
   14. Candidature IA ........ CandidatureNouvelleView, CandidatureView, CandidatureGenererView,
                                LettreEditView, LettreEnregistrerView, LettreApercuView, LettrePDFView
   15. Lettres de motivation .. LettresListeView, LettreNouvelleView, LettreIAView, LettreRelireView, LettreEmailView,
                                LettreVersionsView, LettreVersionRestaurerView, LettreDupliquerView, LettreSupprimerView,
                                LettreSignatureView, LettreWordView
   16. Importer / corriger un CV CVImporterView, CVImportView, CVImportAppliquerView, CVWordView

Mise en page des modèles : structure_cv.py (structure libre, rendu, ATS). Polices et CV d'exemple : modeles_cv.py.
"""
import json
import re
import logging
from datetime import date, timedelta
from urllib.parse import urlencode

from cities_light.models import City, Country
from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.core import signing
from django.db import models, transaction
from django.db.models import F
from django.db.models import Count
from django.db.models.functions import Coalesce, TruncDate
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string, select_template
from django.urls import NoReverseMatch, reverse
from django.utils import timezone
from django.conf import settings
from django.core.cache import cache
from django.utils.decorators import method_decorator
from django.utils.crypto import get_random_string
from django.utils.text import slugify
from django.views.decorators.csrf import csrf_exempt
from urllib.parse import quote
from django.views import View
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.generic import TemplateView

from .modeles_cv import NIVEAUX_EXEMPLE, POLICES, cv_exemple
from . import contenu_exemple
from .assistant_ia import ACTIONS as ACTIONS_IA, proposer
from .pdf_cv import image_du_cv, nom_du_fichier, pdf_du_cv, pdf_html, texte_lu_par_les_robots
from . import atelier_cv
from . import candidature_ia
from . import offres
from . import docx_simple, import_cv, lettres_ia
from . import conformite, notifier, paiements
from .parcours import (RUBRIQUES, autres_rubriques, elements as elements_rubrique, formulaire_pour,
                       resumer as resumer_rubrique)
from .structure_cv import (BORNES, CHOIX, LIBELLES_BLOCS, TYPES_ELEMENTS, TYPES_NIVEAUX, champs_depuis_structure,
                           contexte_rendu, evaluer_modele, evaluer_structure, gabarits, miniature, normaliser,
                           structure_de)
from .models import (Abonnement, Consentement, Notification, Paiement, UsageAssistant)
from .models import (CV, AnalyseOffre, Candidature, CodeConnexion, Competence, ImportCV, LettreMotivation, ParagrapheLettre, ExperienceCV, ModeleCV, SectionCV, TypeSection,
                     Profil as ProfilModele)   # « Profil » est aussi le nom d'une vue plus bas

User = get_user_model()
journal = logging.getLogger(__name__)


# =============================================================================
# 1. CONSTANTES
# =============================================================================

# Carte de la communauté (page d'accueil)
SEUIL_VILLE = getattr(settings, "CARTE_SEUIL_VILLE", 3)   # une ville apparaît à partir de 3 candidats : personne n'est identifiable
VILLES_MAX = 150       # nombre de points sur la carte
DUREE_CACHE = 600      # 10 minutes : l'accueil reste rapide même avec beaucoup d'inscrits

# Connexion par code
ENVOIS_PAR_HEURE = 5            # codes envoyés par utilisateur et par heure
VERIFICATIONS_PAR_HEURE = 20    # adresses testées par IP et par heure

# Inscription
SITUATIONS = {"etudiant", "recherche", "en_poste", "concours"}

# Éditeur de CV : sections créées par défaut, dans cet ordre
SECTIONS_PAR_DEFAUT = [
    (TypeSection.A_PROPOS, "principale"),
    (TypeSection.EXPERIENCES, "principale"),
    (TypeSection.FORMATIONS, "principale"),
    (TypeSection.PROJETS, "principale"),
    (TypeSection.COMPETENCES, "laterale"),
    (TypeSection.LANGUES, "laterale"),
    (TypeSection.CERTIFICATIONS, "laterale"),
]
# Choix proposés dans l'éditeur. Attention : ne pas l'appeler POLICES,
# ce nom désigne la liste complète importée de modeles_cv (utilisée par le studio).
POLICES_EDITEUR = [nom for nom, *_ in POLICES]   # toutes les polices connues du moteur (les thèmes en utilisent plusieurs)
COULEURS_EDITEUR = ["#123F47", "#8E3A2A", "#284F38", "#222B45", "#46284B", "#1F2E5C", "#17262A", "#9C6B1E"]

# Studio des modèles
TEMPLATE_MOTEUR = "cv/modeles/flexible.html"
PALETTES_STUDIO = [   # accords rapides (couleur principale, accent)
    ("#123F47", "#C08A3E"), ("#1F2E5C", "#E2BF74"), ("#284F38", "#C9A04E"), ("#8E3A2A", "#F0B27A"),
    ("#46284B", "#C77D9B"), ("#0E4C92", "#F2B705"), ("#1A1A1A", "#A8842C"), ("#0F5257", "#F2A541"),
    ("#2D3A8C", "#3FA796"), ("#7A2E2E", "#D9A441"), ("#22313F", "#5DADE2"), ("#3B3B3B", "#E07A5F"),
]


# =============================================================================
# 2. UTILITAIRES
# =============================================================================

def lire_donnees(request):
    """Accepte un formulaire classique (FormData) ou du JSON envoyé par fetch."""
    if request.content_type == "application/json":
        try:
            return json.loads(request.body or "{}")
        except ValueError:
            return {}
    return request.POST


def adresse_ip(request):
    return request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip() or request.META.get("REMOTE_ADDR", "")


def envoyer_code(utilisateur, sujet, message):
    """Crée un code de connexion et l'envoie par e-mail. Renvoie False si l'e-mail n'est pas parti.

    `message` contient {code}, remplacé par le code généré.
    """
    code = CodeConnexion.creer_pour(utilisateur)
    try:
        send_mail(subject=sujet, message=message.replace("{code}", str(code)),
                  from_email=None,               # DEFAULT_FROM_EMAIL
                  recipient_list=[utilisateur.email])
        return True
    except Exception:
        journal.exception("Envoi du code impossible pour l'utilisateur %s", utilisateur.pk)
        return False


def reponse_email_echoue():
    return JsonResponse({"ok": False, "erreur": "L'e-mail n'a pas pu partir. Réessayez dans un instant."}, status=503)


# =============================================================================
# 3. PAGES PUBLIQUES
# =============================================================================

# Noms des pays en français (cities_light les donne en anglais)
NOMS_PAYS = {
    "CM": "Cameroun", "CI": "Côte d'Ivoire", "SN": "Sénégal", "CD": "RD Congo", "CG": "Congo", "GA": "Gabon",
    "TD": "Tchad", "CF": "Centrafrique", "GQ": "Guinée équatoriale", "BF": "Burkina Faso", "ML": "Mali", "NE": "Niger",
    "GN": "Guinée", "BJ": "Bénin", "TG": "Togo", "MR": "Mauritanie", "MG": "Madagascar", "RW": "Rwanda", "BI": "Burundi",
    "DJ": "Djibouti", "KM": "Comores", "MA": "Maroc", "DZ": "Algérie", "TN": "Tunisie", "HT": "Haïti", "NG": "Nigeria",
    "GH": "Ghana", "FR": "France", "BE": "Belgique", "CH": "Suisse", "CA": "Canada", "US": "États-Unis",
    "GB": "Royaume-Uni", "DE": "Allemagne", "IT": "Italie", "ES": "Espagne", "KE": "Kenya", "ET": "Éthiopie",
}


def nom_pays(pays):
    return NOMS_PAYS.get(getattr(pays, "code2", ""), getattr(pays, "name", "")) if pays else ""


def calculer_communaute():
    """Données de la carte du monde de l'accueil (mises en cache par Index)."""
    # ---- Villes : nombre de profils par ville, avec leurs coordonnées (cities_light)
    villes = (
        City.objects.annotate(nb=Count("profil"))
        .filter(nb__gte=SEUIL_VILLE)
        .select_related("country")
        .order_by("-nb")[:VILLES_MAX]
    )
    liste_villes = [
        {
            "nom": v.name,
            "pays": nom_pays(v.country) if v.country_id else "",
            "lat": round(float(v.latitude), 3),     # Decimal -> float, sinon json_script échoue
            "lon": round(float(v.longitude), 3),
            "nb": v.nb,
        }
        for v in villes
        if v.latitude is not None and v.longitude is not None
    ]

    # ---- Pays : celui du profil, sinon celui de la ville
    par_pays = list(
        ProfilModele.objects.annotate(pays_calcule=Coalesce("pays", "ville__country"))
        .exclude(pays_calcule=None)
        .values("pays_calcule")
        .annotate(nb=Count("id"))
        .order_by("-nb")
    )
    noms = Country.objects.in_bulk([p["pays_calcule"] for p in par_pays])
    liste_pays = [{"nom": nom_pays(noms[p["pays_calcule"]]), "nb": p["nb"]}
                  for p in par_pays if p["pays_calcule"] in noms]

    # ---- Chiffres affichés à côté de la carte
    debut_mois = timezone.localtime().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return {
        "villes": liste_villes,
        "pays": liste_pays[:10],
        "stats": {
            "utilisateurs": ProfilModele.objects.count(),
            "pays": len(liste_pays),
            "villes": City.objects.filter(profil__isnull=False).distinct().count(),
            "cv_mois": CV.objects.filter(date_creation__gte=debut_mois).count(),
        },
    }


class Index(TemplateView):
    template_name = "accueil.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["communaute"] = cache.get_or_set("ec-communaute", calculer_communaute, DUREE_CACHE)
        return ctx


class Login(TemplateView):
    template_name = "connexion.html"


class custom_404_view(TemplateView):
    template_name = "404.html"


class custom_500_view(TemplateView):
    template_name = "500.html"


# =============================================================================
# 4. INSCRIPTION
# =============================================================================

class Inscription(TemplateView):
    template_name = "inscription.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["pays"] = Country.objects.all()
        return ctx


class InscriptionUser(TemplateView):
    """Crée le compte (inactif) puis envoie le code. Pas de LoginRequiredMixin : la page sert aux nouveaux."""

    template_name = "inscription.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("espace-utilisateur")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["pays"] = Country.objects.order_by("name").only("id", "name", "code2", "phone")
        return ctx

    def post(self, request, *args, **kwargs):
        d = request.POST
        prenom, nom = d.get("prenom", "").strip(), d.get("nom", "").strip()
        email = d.get("email", "").strip().lower()

        # ---- Validation des champs
        champs = {}
        if len(prenom) < 2:
            champs["prenom"] = "Indiquez votre prénom."
        if len(nom) < 2:
            champs["nom"] = "Indiquez votre nom."
        try:
            validate_email(email)
        except ValidationError:
            champs["email"] = "Cette adresse ne semble pas complète. Exemple : vous@exemple.cm"
        if d.get("situation") not in SITUATIONS:
            champs["situation"] = "Choisissez la situation qui vous ressemble le plus."
        if not d.get("accepte_conditions"):
            champs["accepte_conditions"] = "Acceptez les conditions pour créer votre compte."

        pays = Country.objects.filter(pk=d.get("pays")).first() if d.get("pays", "").isdigit() else None
        ville = City.objects.filter(pk=d.get("ville")).first() if d.get("ville", "").isdigit() else None
        if ville and pays and ville.country_id != pays.pk:
            champs["ville"] = "Cette ville n'est pas dans le pays choisi."
        if ville and not pays:
            pays = ville.country

        chiffres = "".join(c for c in d.get("telephone", "") if c.isdigit())
        indicatif = "".join(c for c in d.get("indicatif", "") if c.isdigit())
        if chiffres and not 6 <= len(chiffres) <= 12:
            champs["telephone"] = "Ce numéro ne semble pas complet."

        if champs:
            return JsonResponse({"ok": False, "champs": champs}, status=400)

        # ---- Compte déjà actif : la page affiche « Vous avez déjà un compte »
        existant = User.objects.filter(email__iexact=email).first()
        if existant and existant.is_active:
            return JsonResponse({"ok": False, "code": "existe"}, status=409)

        # ---- Création (ou reprise d'une inscription abandonnée = compte inactif)
        with transaction.atomic():
            utilisateur = existant or User(username=email[:150], email=email, is_active=False)
            utilisateur.first_name, utilisateur.last_name = prenom[:150], nom[:150]
            utilisateur.set_unusable_password()          # connexion par code uniquement
            utilisateur.save()

            profil, _ = ProfilModele.objects.get_or_create(utilisateur=utilisateur, defaults={"titre": ""})
            profil.titre = d.get("poste_vise", "").strip()[:150]
            profil.telephone = f"+{indicatif} {chiffres}" if chiffres else ""
            profil.pays, profil.ville = pays, ville
            profil.save()
            # À stocker selon votre modèle : d["situation"] et bool(d.get("recoit_conseils"))

        # ---- Code d'activation
        envoye = envoyer_code(
            utilisateur, "Votre code pour activer votre compte EasyCareer",
            f"Bonjour {prenom},\n\nVotre code : {{code}}\nIl est valable 10 minutes.\n\n"
            "Vous n'avez pas créé de compte ? Ignorez cet e-mail.\n\nL'équipe EasyCareer",
        )
        if not envoye:
            return reponse_email_echoue()

        request.session["email_connexion"] = email      # lu par VerificationCodeView
        return JsonResponse({"ok": True})


class SearchCities(View):
    """Villes d'un pays pour la liste « Ville » (appelée par getData dans fetch-inscription.js)."""

    def get(self, request):
        pays = request.GET.get("pays", "")
        if not pays.isdigit():
            return JsonResponse({"villes": []})
        # Les 500 plus peuplées, affichées dans l'ordre alphabétique
        villes = City.objects.filter(country_id=pays).order_by("-population", "name").values("id", "name")[:500]
        return JsonResponse({"villes": sorted(villes, key=lambda v: v["name"])})


class CheckEmail(View):
    """Dit si une adresse est valide et déjà utilisée (vérification en direct du formulaire)."""

    def post(self, request, *args, **kwargs):
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({"error": "JSON invalide"}, status=400)

        email = (data.get("email") or "").strip().lower()
        if not email:
            return JsonResponse({"valid": False, "exists": False})
        try:
            validate_email(email)
        except ValidationError:
            return JsonResponse({"valid": False, "exists": False, "message": "Format d'e-mail invalide"})

        return JsonResponse({"valid": True, "exists": User.objects.filter(email__iexact=email).exists()})


# =============================================================================
# 5. CONNEXION PAR CODE
# =============================================================================

class EnvoiCodeView(View):
    """Étape 1 de connexion.html : reçoit l'adresse et envoie un code."""

    def post(self, request):
        email = (lire_donnees(request).get("email") or "").strip().lower()
        if "@" not in email or len(email) > 254:
            return JsonResponse({"ok": False, "erreur": "Indiquez une adresse e-mail valide."}, status=400)

        # On dit si un compte existe : il faut donc empêcher un robot de tester des milliers d'adresses
        cle = f"ec-verif-adresse:{adresse_ip(request)}"
        if cache.get(cle, 0) >= VERIFICATIONS_PAR_HEURE:
            return JsonResponse({"ok": False, "erreur": "Trop de tentatives. Réessayez dans une heure."}, status=429)
        cache.add(cle, 0, 3600)
        cache.incr(cle)

        utilisateur = User.objects.filter(email__iexact=email).first()
        if not utilisateur:
            return JsonResponse({
                "ok": False, "code": "inconnu",
                "erreur": "Aucun compte EasyCareer n'utilise cette adresse.",
                "inscription": f"{reverse('inscription')}?{urlencode({'email': email})}",
            }, status=404)

        une_heure = timezone.now() - timedelta(hours=1)
        if utilisateur.codes_connexion.filter(cree_le__gte=une_heure).count() >= ENVOIS_PAR_HEURE:
            return JsonResponse({"ok": False, "erreur": "Trop de codes demandés. Réessayez dans une heure."}, status=429)

        envoye = envoyer_code(
            utilisateur, "Votre code de connexion EasyCareer",
            "Bonjour,\n\nVotre code de connexion : {code}\nIl est valable 10 minutes et ne sert qu'une fois.\n\n"
            "Vous n'avez rien demandé ? Ignorez cet e-mail.\n\nL'équipe EasyCareer",
        )
        if not envoye:
            return reponse_email_echoue()

        request.session["email_connexion"] = email
        return JsonResponse({"ok": True})


class VerificationCodeView(View):
    """Étape 2 de connexion.html (et de l'inscription) : vérifie le code et ouvre la session."""

    def post(self, request):
        code = "".join(c for c in (lire_donnees(request).get("code") or "") if c.isdigit())
        email = request.session.get("email_connexion")
        if not email or len(code) != 6:
            return JsonResponse({"ok": False, "erreur": "Demandez un nouveau code."}, status=400)

        utilisateur = User.objects.filter(email__iexact=email).first()
        dernier = utilisateur.codes_connexion.first() if utilisateur else None
        if not dernier or not dernier.valide:
            return JsonResponse(
                {"ok": False, "erreur": "Ce code a expiré ou a été bloqué. Demandez-en un nouveau."}, status=400)

        if not dernier.verifier(code):
            return JsonResponse({
                "ok": False, "erreur": "Ce code n'est pas le bon. Vérifiez le dernier e-mail reçu.",
                "essais_restants": max(0, CodeConnexion.ESSAIS_MAX - dernier.essais),
            }, status=400)

        # Compte créé par inscription.html : il devient actif au premier code validé
        if not utilisateur.is_active:
            utilisateur.is_active = True
            utilisateur.save(update_fields=["is_active"])

        login(request, utilisateur, backend="django.contrib.auth.backends.ModelBackend")
        request.session.pop("email_connexion", None)
        destination = "espace-administrateur" if utilisateur.is_superuser else "espace-utilisateur"
        return JsonResponse({"ok": True, "redirection": reverse(destination)})


class Logout(View):
    http_method_names = ["post"]   # la déconnexion passe par un formulaire POST (protection CSRF)

    def post(self, request):
        prenom = request.user.first_name if request.user.is_authenticated else ""
        logout(request)  # vide la session et renouvelle la clé
        messages.success(request, f"À bientôt {prenom} !".replace("  ", " "))
        return redirect("login")


# =============================================================================
# 6. ESPACE UTILISATEUR
# =============================================================================

class EspaceUtilisateur(LoginRequiredMixin, TemplateView):
    """Tableau de bord. Les autres pages de l'espace (profil, éditeur, studio) en héritent :
    la barre latérale (compteurs, assistant) reçoit donc partout les vraies données."""

    template_name = "espace.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(contexte_espace(self.request))
        return ctx


def _adresse(nom, *args):
    """URL nommée si elle existe déjà dans le projet, sinon « # »."""
    try:
        return reverse(nom, args=args)
    except NoReverseMatch:
        return "#"


def _quand(date):
    """« il y a 5 min », « hier », « le 12/11 »."""
    delta = timezone.now() - date
    if delta < timedelta(minutes=1):
        return "à l'instant"
    if delta < timedelta(hours=1):
        return f"il y a {int(delta.total_seconds() // 60)} min"
    if delta < timedelta(hours=24):
        return f"il y a {int(delta.total_seconds() // 3600)} h"
    if delta < timedelta(hours=48):
        return "hier"
    return f"le {timezone.localtime(date):%d/%m}"


def _apercu_cv(cv):
    """Adresse du vrai rendu du CV, réduit dans les cartes (vue ModeleVignetteView)."""
    url = _adresse("modele-vignette", cv.modele_id)
    return f"{url}?cv={cv.pk}&tel_quel=1&v={int(cv.date_modification.timestamp())}" if url != "#" else ""


def contexte_espace(request):
    """Toutes les données du tableau de bord et de la barre latérale."""
    user = request.user
    profil = ProfilModele.objects.filter(utilisateur=user).first()
    restant = assistant_restant(user)
    base = {
        "assistant_quota": ASSISTANT_QUOTA_MOIS,
        "assistant_restant": ASSISTANT_QUOTA_MOIS if restant is None else restant,
        "assistant_pourcentage": 100 if restant is None else round(restant * 100 / max(1, ASSISTANT_QUOTA_MOIS)),
        "est_premium": restant is None,
    }
    base["notifications"], base["notifications_non_lues"] = notifier.pour(user)
    if profil is None:                                   # compte sans profil : page « nouveau »
        return {**base, "etat": "nouveau", "nb_cv": 0, "nb_lettres": 0, "parcours_pourcentage": 0,
                "modeles_accueil": modeles_avec_score()[:6]}

    cvs = list(profil.cvs.select_related("modele").order_by("-date_modification"))
    lettres = list(profil.lettres_motivation.order_by("-date_modification")) if hasattr(profil, "lettres_motivation") else []

    # ---- Parcours : 5 rubriques, 20 % chacune
    rubriques = [
        ("vos expériences", "Expériences", "experience", profil.experiences.count()),
        ("vos compétences", "Compétences", "competence", profil.competences.count()),
        ("vos formations", "Formations", "formation", profil.formations.count()),
        ("vos langues", "Langues", "langue", profil.langues.count()),
        ("vos certifications", "Certifications", "certification", profil.certifications.count()),
    ]
    manquantes = [r for r in rubriques if not r[3]]
    url_profil = _adresse("profil")

    # ---- Documents (format attendu par le JavaScript de la page)
    documents = []
    for cv in cvs[:8]:
        documents.append({
            "titre": cv.titre_interne, "type": "cv",
            "detail": f"Modifié {_quand(cv.date_modification)}",
            "statut": "Principal" if cv.est_principal else "Prêt",
            "ton": "nouveau" if cv.est_principal else "ok",
            "fond": "var(--as)" if cv.est_principal else "#E7E9F1",
            "mise": "lateral" if cv.est_principal else "sobre",
            "url": _adresse("editeur-cv", cv.pk), "apercu": _apercu_cv(cv), "pdf": _adresse("cv-pdf", cv.pk),
            "word": _adresse("cv-word", cv.pk), "adapter": _adresse("candidature-nouvelle"),
            "dupliquer": _adresse("cv-dupliquer", cv.pk), "supprimer": _adresse("cv-supprimer", cv.pk),
            "partage": _adresse("cv-partage", cv.pk),
            "_date": cv.date_modification,
        })
    statuts = {"brouillon": ("En cours", "cours"), "finalisee": ("Finalisée", "ok"),
               "envoyee": ("Envoyée", "ok"), "archivee": ("Archivée", "ok")}
    for lm in lettres[:6]:
        libelle, ton = statuts.get(getattr(lm, "statut", ""), ("Lettre", "ok"))
        documents.append({
            "titre": lm.titre, "type": "lettre", "detail": f"Modifiée {_quand(lm.date_modification)}",
            "statut": libelle, "ton": ton, "fond": "#F5E1D9", "mise": "lettre",
            "url": _adresse("lettre", lm.pk), "apercu": _adresse("lettre-apercu", lm.pk) + f"?v={lm.date_modification:%s}",
            "pdf": _adresse("lettre-pdf", lm.pk), "word": _adresse("lettre-word", lm.pk), "_date": lm.date_modification,
            "dupliquer": _adresse("lettre-dupliquer", lm.pk), "supprimer": _adresse("lettre-supprimer", lm.pk),
            "adapter": _adresse("candidature-nouvelle"),
        })
    documents.sort(key=lambda d: d["_date"], reverse=True)
    activites = [{"texte": f"{'CV' if d['type'] == 'cv' else 'Lettre'} « {d['titre']} » modifié{'e' if d['type'] == 'lettre' else ''}",
                  "quand": _quand(d["_date"]), "url": d["url"]} for d in documents[:5]]
    documents = documents[:8]
    for d in documents:                                  # json_script ne sait pas sérialiser les dates
        d.pop("_date")

    # ---- À reprendre : le CV modifié en dernier
    dernier = cvs[0] if cvs else None
    a_reprendre = None
    if dernier:
        a_reprendre = {"titre": dernier.titre_interne, "url": _adresse("editeur-cv", dernier.pk),
                       "apercu": _apercu_cv(dernier), "apercu_complet": _adresse("cv-apercu", dernier.pk),
                       "quand": _quand(dernier.date_modification)}

    # ---- Portfolio : visites des 7 derniers jours, courbe SVG 140 x 56
    portfolio = getattr(profil, "portfolio", None) if hasattr(profil, "portfolio") else None
    visites_7j, serie, courbe, dernier_y, provenance = 0, [], None, 50, ""
    try:
        if portfolio:
            depuis = timezone.localdate() - timedelta(days=6)
            par_jour = dict(portfolio.visites.filter(date__date__gte=depuis).annotate(jour=TruncDate("date"))
                            .values_list("jour").annotate(n=Count("id")))
            serie = [par_jour.get(depuis + timedelta(days=k), 0) for k in range(7)]
            visites_7j = sum(serie)
            haut = max(serie) or 1
            points = [(2 + k * 22.66, 50 - (v / haut) * 42) for k, v in enumerate(serie)]
            courbe = "M" + " L".join(f"{x:.0f} {y:.0f}" for x, y in points)
            dernier_y = round(points[-1][1])
            if visites_7j:
                refs = (portfolio.visites.filter(date__date__gte=depuis).values("referent")
                        .annotate(n=Count("id")).order_by("-n")[:3])
                provenance = ", ".join(f"{r['referent'] or 'accès direct'} {round(r['n'] * 100 / visites_7j)} %" for r in refs)
    except Exception:                                    # pas de portfolio ou de visites : on affiche zéro
        portfolio = None

    return {
        **base,
        "etat": "existant" if (cvs or lettres) else "nouveau",
        "nb_cv": len(cvs), "nb_lettres": len(lettres),
        "nb_experiences": rubriques[0][3], "nb_competences": rubriques[1][3], "nb_formations": rubriques[2][3],
        "parcours_pourcentage": (5 - len(manquantes)) * 20,
        "parcours_manquants": [r[0] for r in manquantes],
        "parcours_a_ajouter": [{"nom": r[1], "url": f"{url_profil}#parcours", "type": r[2]} for r in manquantes],
        "parcours_etapes": [{"nom": r[1], "fait": bool(r[3])} for r in rubriques],
        "documents": documents, "a_reprendre": a_reprendre, "activites": activites,
        "cvs_liste": [{"titre": c.titre_interne, "pk": c.pk} for c in cvs],
        "modeles_accueil": [] if cvs else modeles_avec_score()[:6],
        "portfolio_en_ligne": bool(portfolio and getattr(portfolio, "est_publie", False)),
        "portfolio_slug": getattr(portfolio, "slug", "") or user.username,
        "portfolio_visites": visites_7j,
        "portfolio_serie": ", ".join(map(str, serie)) if serie else "",
        "portfolio_courbe": courbe or "M2 50 L138 50", "portfolio_dernier_y": dernier_y,
        "portfolio_provenance": provenance,
    }


class EspaceAdmin(LoginRequiredMixin, UserPassesTestMixin, TemplateView):
    """Espace administrateur : réservé aux super-administrateurs."""
    template_name = "admin.html"
    raise_exception = False          # visiteur non connecté : renvoyé vers la page de connexion

    def test_func(self):
        return self.request.user.is_superuser

    def handle_no_permission(self):
        # Connecté mais pas super-administrateur : retour à son espace, sans révéler que la page existe
        if self.request.user.is_authenticated:
            return redirect("espace-utilisateur")
        return super().handle_no_permission()


class Profil(LoginRequiredMixin, TemplateView):
    """Ancienne page profil (profil/profil.html). La page actuelle est ProfilView."""

    template_name = "profil/profil.html"


# ---- Formulaires du profil ----

class IdentiteForm(forms.ModelForm):
    """Prénom et nom sont rangés sur l'utilisateur, pas sur le profil."""

    class Meta:
        model = User
        fields = ["first_name", "last_name"]


class ProfilForm(forms.ModelForm):
    class Meta:
        model = ProfilModele
        fields = [
            "titre", "photo", "resume", "date_naissance",
            "telephone", "email_public", "ville", "pays", "site_web",
            "linkedin", "pseudo_github", "facebook",
            "disponibilite", "permis_conduire", "mobilite", "est_public", "langue_principale",
        ]

    def clean(self):
        donnees = super().clean()
        ville, pays = donnees.get("ville"), donnees.get("pays")
        if ville and not pays:
            donnees["pays"] = ville.country          # la ville suffit à connaître le pays
        elif ville and pays and ville.country_id != pays.pk:
            self.add_error("ville", "Cette ville n'est pas dans le pays choisi.")
        return donnees

    def clean_photo(self):
        photo = self.cleaned_data.get("photo")
        if photo and hasattr(photo, "size") and photo.size > 3 * 1024 * 1024:
            raise forms.ValidationError("Cette photo dépasse 3 Mo. Choisissez-en une plus légère.")
        return photo


class ProfilView(EspaceUtilisateur):
    """Page profil : reprend le contexte du tableau de bord et ajoute les formulaires."""

    template_name = "profil.html"

    def get_profil(self):
        profil, _ = ProfilModele.objects.get_or_create(utilisateur=self.request.user, defaults={"titre": ""})
        return profil

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        profil = self.get_profil()
        ctx.setdefault("form", ProfilForm(instance=profil))
        ctx.setdefault("form_identite", IdentiteForm(instance=self.request.user))
        ctx.update(
            profil=profil,
            experiences=profil.experiences.order_by("ordre", "-date_debut"),
            formations=profil.formations.order_by("ordre", "-date_debut"),
            competences=profil.competences.order_by("ordre", "-niveau"),
            langues=profil.langues.order_by("ordre"),
            certifications=profil.certifications.order_by("-date_obtention"),
            pays_liste=Country.objects.order_by("name").only("id", "name", "code2"),
        )
        ctx["autres_rubriques"] = autres_rubriques(profil)      # projets, bénévolat, distinctions… (section 11)
        return ctx

    def post(self, request, *args, **kwargs):
        profil = self.get_profil()
        form = ProfilForm(request.POST, request.FILES, instance=profil)
        form_identite = IdentiteForm(request.POST, instance=request.user)
        if form.is_valid() and form_identite.is_valid():
            form_identite.save()
            profil = form.save()
            if request.POST.get("supprimer_photo") == "1" and profil.photo:
                profil.photo.delete(save=True)
            messages.success(request, "Profil enregistré. Vos CV et votre portfolio sont à jour.")
            return redirect("profil")
        messages.error(request, "Certaines informations sont à corriger : elles sont signalées en rouge.")
        return self.render_to_response(self.get_context_data(form=form, form_identite=form_identite), status=400)


class VillesView(LoginRequiredMixin, View):
    """Suggestions pour le champ « Ville » du profil (recherche par début de nom, cities_light)."""

    def get(self, request):
        q = request.GET.get("q", "").strip()
        if len(q) < 2:
            return JsonResponse({"villes": []})
        villes = City.objects.filter(name__istartswith=q).select_related("country", "region")
        pays = request.GET.get("pays")
        if pays and pays.isdigit():
            villes = villes.filter(country_id=pays)
        villes = villes.order_by("-population")[:12]
        return JsonResponse({"villes": [
            {
                "id": v.pk, "nom": v.name,
                "region": v.region.name if v.region_id else "",
                "pays": v.country.name if v.country_id else "",
                "pays_id": v.country_id,
            }
            for v in villes
        ]})


# =============================================================================
# 7. ÉDITEUR DE CV  (cv/editeur-cv.html + aperçu en direct dans une iframe)
#
#    La page envoie tout l'état du CV en JSON (enregistrement automatique), puis recharge
#    l'aperçu, rendu par le template du modèle choisi (ModeleCV.template).
# =============================================================================

def cv_de(request, pk):
    """Un utilisateur n'ouvre que ses propres CV."""
    return get_object_or_404(CV.objects.select_related("modele", "profil"), pk=pk, profil__utilisateur=request.user)


def preparer_sections(cv):
    """Crée les sections par défaut d'un CV qui n'en a pas encore."""
    if not cv.sections.exists():
        SectionCV.objects.bulk_create([
            SectionCV(cv=cv, type=t, colonne=col, ordre=i) for i, (t, col) in enumerate(SECTIONS_PAR_DEFAUT)
        ])


def modeles_avec_score():
    """Modèles proposés dans l'éditeur, chacun avec son score de lecture par les logiciels de tri (m.ats)."""
    return modeles_galerie()      # + filtres, colonnes… pour la galerie (section 9)


class EditeurView(EspaceUtilisateur):
    template_name = "cv/editeur-cv.html"

    def get(self, request, *args, **kwargs):
        if "pk" not in kwargs:
            # Pas de CV précisé : on ouvre le principal, ou on en crée un premier
            profil, _ = ProfilModele.objects.get_or_create(utilisateur=request.user, defaults={"titre": ""})
            cv = profil.cvs.order_by("-est_principal", "-date_modification").first()
            if cv is None:
                modele = ModeleCV.objects.filter(actif=True, est_premium=False).order_by("ordre").first()
                if modele is None:
                    raise Http404("Aucun modèle de CV n'est disponible. Ajoutez-en un dans le studio.")
                cv = CV.objects.create(profil=profil, modele=modele, titre_interne="Mon CV", est_principal=True)
            return redirect("editeur-cv", pk=cv.pk)
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        cv = cv_de(self.request, self.kwargs["pk"])
        preparer_sections(cv)
        profil = cv.profil

        # Expériences : celles retenues d'abord, dans l'ordre du CV, avec leurs textes réécrits
        ids_exp = list(cv.liens_experiences.order_by("ordre").values_list("experience_id", flat=True))
        liens = {lien.experience_id: lien for lien in cv.liens_experiences.all()}
        experiences = list(profil.experiences.order_by("ordre", "-date_debut"))
        if ids_exp:
            experiences.sort(key=lambda e: (e.pk not in ids_exp, ids_exp.index(e.pk) if e.pk in ids_exp else 0))
        for e in experiences:
            lien = liens.get(e.pk)
            e.dans_cv = not ids_exp or e.pk in ids_exp
            e.poste_cv = lien.poste if lien else ""
            e.missions_cv = lien.missions if lien else ""

        def selection(nom, tous):
            """Marque les éléments choisis pour ce CV (sélection vide = tout afficher)."""
            choisis = set(getattr(cv, nom).values_list("pk", flat=True))
            for o in tous:
                o.dans_cv = not choisis or o.pk in choisis
            return tous

        ctx.update(
            cv=cv,
            profil=profil,
            modeles=modeles_avec_score(),
            experiences=experiences,
            formations=selection("formations", list(profil.formations.order_by("ordre", "-date_debut"))),
            competences=selection("competences", list(profil.competences.order_by("ordre", "-niveau"))),
            certifications=selection("certifications", list(profil.certifications.order_by("-date_obtention"))),
            sections=cv.sections.order_by("ordre"),
            polices=POLICES_EDITEUR,
            couleurs=COULEURS_EDITEUR,
            densites=CV.Densite.choices,
            formats=CV.TaillePage.choices,
            langues_cv=CV._meta.get_field("langue").choices,
            autres_cvs=profil.cvs.exclude(pk=cv.pk).order_by("-date_modification")[:6],
        )
        # Atelier (section 20) : thèmes, offres pour la couverture des mots-clés
        u = self.request.user
        ctx["atelier_donnees"] = {
            "themes": atelier_cv.THEMES,
            "offres": [{"id": c.pk, "poste": c.poste, "entreprise": c.entreprise,
                        "mots": [m.strip() for m in (c.mots_cles or "").split(",") if m.strip()][:40]}
                       for c in profil.candidatures.order_by("-date_creation")[:10]] if hasattr(profil, "candidatures") else [],
            "profil": {"email": profil.email_public or u.email, "telephone": profil.telephone or "", "titre": profil.titre or "",
                       "resume": profil.resume or "", "linkedin": profil.linkedin or "",
                       "ville": str(getattr(profil.ville, "name", profil.ville) or "") if getattr(profil, "ville", None) else "",
                       "photo": profil.photo.url if profil.photo else ""},
            "liens": {"profil": reverse("profil")},
        }
        # Contenu d'exemple et assistant (section 10)
        ctx.update(
            exemple_etat=contenu_exemple.etat(cv),
            niveaux_exemple=NIVEAUX_EXEMPLE,
            assistant_restant=assistant_restant(self.request.user),
            assistant_quota=ASSISTANT_QUOTA_MOIS,
        )
        return ctx


class ReglagesCVForm(forms.ModelForm):
    """Réglages simples du CV, envoyés par l'éditeur dans « reglages »."""

    CASES = ("afficher_photo", "afficher_coordonnees", "afficher_niveaux", "afficher_logos")

    class Meta:
        model = CV
        fields = [
            "titre_interne", "langue", "titre_affiche", "resume_affiche", "modele",
            "couleur_principale", "couleur_secondaire", "police_titres", "police_texte",
            "taille_texte", "densite", "taille_page",
            "afficher_photo", "afficher_coordonnees", "afficher_niveaux", "afficher_logos",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["modele"].queryset = ModeleCV.objects.filter(actif=True)


class EnregistrerCVView(LoginRequiredMixin, View):
    """Reçoit tout l'état de l'éditeur (JSON) et l'enregistre."""

    http_method_names = ["post"]

    def post(self, request, pk):
        cv = cv_de(request, pk)
        try:
            d = json.loads(request.body or "{}")
        except ValueError:
            return JsonResponse({"ok": False, "erreur": "Données illisibles."}, status=400)

        # ---- Réglages (on complète avec les valeurs actuelles ce qui n'est pas envoyé)
        r = d.get("reglages", {})
        donnees = {champ: r.get(champ, getattr(cv, champ)) for champ in ReglagesCVForm.Meta.fields}
        donnees["modele"] = r.get("modele") or cv.modele_id
        # Une case cochée doit être présente, une case décochée absente (comportement de Django)
        for case in ReglagesCVForm.CASES:
            if not r.get(case, getattr(cv, case)):
                donnees.pop(case)
        # Un modèle sans photo : la case est ignorée au lieu de bloquer tout l'enregistrement
        modele_choisi = ModeleCV.objects.filter(pk=donnees["modele"]).first()
        if modele_choisi is not None and not getattr(modele_choisi, "photo_possible", True):
            donnees.pop("afficher_photo", None)
        form = ReglagesCVForm(donnees, instance=cv)
        if not form.is_valid():
            return JsonResponse({"ok": False, "champs": {k: v[0] for k, v in form.errors.items()}}, status=400)

        profil = cv.profil
        with transaction.atomic():
            cv = form.save()
            self.enregistrer_experiences(cv, profil, d.get("experiences"))
            self.enregistrer_selections(cv, profil, d)
            self.enregistrer_sections(cv, d.get("sections") or [])

        return JsonResponse({"ok": True, "modifie": timezone.localtime(cv.date_modification).strftime("%H:%M")})

    @staticmethod
    def enregistrer_experiences(cv, profil, exp):
        """Ordre des expériences et textes réécrits pour ce CV."""
        if exp is None:
            return
        autorisees = set(profil.experiences.values_list("pk", flat=True))
        retenues = [e for e in exp if e.get("id") in autorisees and e.get("dans_cv")]
        tout = len(retenues) == len(autorisees) and not any(e.get("poste") or e.get("missions") for e in retenues)
        cv.liens_experiences.all().delete()
        if not tout:   # « tout coché sans réécriture » = sélection vide = tout afficher
            ExperienceCV.objects.bulk_create([
                ExperienceCV(cv=cv, experience_id=e["id"], ordre=i,
                             poste=(e.get("poste") or "")[:150], missions=e.get("missions") or "")
                for i, e in enumerate(retenues)
            ])

    @staticmethod
    def enregistrer_selections(cv, profil, d):
        """Formations, compétences, certifications retenues (tout coché = sélection vide)."""
        for nom, source in (("formations", profil.formations), ("competences", profil.competences),
                            ("certifications", profil.certifications)):
            ids = d.get(nom)
            if ids is None:
                continue
            autorisees = set(source.values_list("pk", flat=True))
            ids = [i for i in ids if i in autorisees]
            getattr(cv, nom).set([] if len(ids) == len(autorisees) else ids)

    @staticmethod
    def enregistrer_sections(cv, sections):
        """Ordre, visibilité et titre personnalisé des sections."""
        for i, s in enumerate(sections):
            cv.sections.filter(pk=s.get("id")).update(
                ordre=i, visible=bool(s.get("visible", True)),
                titre_personnalise=(s.get("titre") or "")[:100],
            )


@method_decorator(xframe_options_sameorigin, name="dispatch")   # sinon Django interdit l'affichage dans l'iframe
class ApercuCVView(LoginRequiredMixin, TemplateView):
    """Rendu du CV avec le template de son modèle (affiché dans l'iframe de l'éditeur)."""

    def get_template_names(self):
        cv = cv_de(self.request, self.kwargs["pk"])
        return [n for n in (cv.modele.template, f"cv/modeles/{cv.modele.slug}.html", "cv/modeles/classique.html") if n]

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        cv = cv_de(self.request, self.kwargs["pk"])
        g = self.request.GET                         # « Ajuster à une page » : essais en mémoire, jamais enregistrés
        if g.get("essai_taille"):
            try:
                cv.taille_texte = max(8, min(14, float(g["essai_taille"])))
            except ValueError:
                pass
        if g.get("essai_densite") in dict(CV.Densite.choices):
            cv.densite = g["essai_densite"]
        ctx.update(cv=cv, profil=cv.profil, modele=cv.modele)
        ctx.update(contexte_rendu(cv.modele, cv))   # options du studio (o, polices…) pour flexible.html
        return ctx


class ModelView(TemplateView):
    template_name = "cv/model-cv.html"


# =============================================================================
# 8. STUDIO DES MODÈLES DE CV  (réservé à l'équipe : user.is_staff)
#
#    Un modèle est une « structure » libre (structure_cv.py) rangée dans ModeleCV.options["structure"] :
#    lignes, colonnes, blocs, styles par section, réglages fins, CSS libre.
#    ModeleCV doit avoir le champ :
#        options = models.JSONField("options de mise en page", default=dict, blank=True)
# =============================================================================

class EquipeRequiseMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_staff


class ModeleStudioForm(forms.ModelForm):
    """Champs de publication du modèle + sa structure (JSON envoyé par le studio)."""

    structure = forms.CharField(widget=forms.HiddenInput, required=False)

    class Meta:
        model = ModeleCV
        fields = ["nom", "slug", "description", "style", "template", "apercu", "est_premium", "actif", "ordre"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slug"].required = False
        self.fields["template"].required = False

    def clean_slug(self):
        slug = self.cleaned_data.get("slug") or slugify(self.cleaned_data.get("nom") or "")
        if ModeleCV.objects.filter(slug=slug).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Cet identifiant est déjà pris.")
        return slug

    def clean_template(self):
        return self.cleaned_data.get("template") or TEMPLATE_MOTEUR

    def clean_structure(self):
        brute = self.cleaned_data.get("structure")
        return normaliser(brute) if brute else structure_de(self.instance)

    def clean(self):
        d = super().clean()
        if not self.errors and d.get("style") == ModeleCV.Style.ATS:
            rapport = evaluer_structure(d["structure"], "ats")
            bloquants = [p["titre"] for p in rapport["points"] if p["etat"] == "bloquant"]
            if bloquants:
                raise forms.ValidationError(
                    "Un modèle « Compatible ATS » ne peut pas être enregistré avec : "
                    + ", ".join(bloquants).lower() + ".")
        return d

    def save(self, commit=True):
        modele = super().save(commit=False)
        st = self.cleaned_data["structure"]
        modele.options = {**(modele.options or {}), "structure": st}
        for champ, valeur in champs_depuis_structure(st).items():    # couleurs, polices, disposition, photo
            setattr(modele, champ, valeur)
        if commit:
            modele.save()
        return modele


def rendre_exemple(modele, niveau="confirme"):
    """HTML complet du CV d'exemple dans ce modèle (enregistré ou non). niveau : debutant, confirme, senior."""
    cv, profil = cv_exemple(modele, niveau)
    ctx = {"cv": cv, "profil": profil, "modele": modele, **contexte_rendu(modele, cv, ordre_structure=True)}
    gabarit = select_template([n for n in (modele.template, TEMPLATE_MOTEUR) if n])
    return gabarit.render(ctx)


def modele_depuis_structure(st, **champs):
    """ModeleCV non enregistré, prêt à être rendu (aperçu, gabarits)."""
    modele = ModeleCV(template=TEMPLATE_MOTEUR, options={"structure": st}, **champs)
    for champ, valeur in champs_depuis_structure(st).items():
        setattr(modele, champ, valeur)
    return modele


class StudioModelesView(EquipeRequiseMixin, EspaceUtilisateur):
    """Liste des modèles avec leur miniature et leur score ATS."""

    template_name = "cv/studio-modeles.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        modeles = list(ModeleCV.objects.annotate(nb_cv=Count("cvs")))
        for m in modeles:
            st = structure_de(m)
            m.ats = evaluer_structure(st, m.style)
            m.mini = miniature(st)
        filtre = self.request.GET.get("style", "")
        ctx.update(
            modeles=[m for m in modeles if not filtre or m.style == filtre],
            nb_total=len(modeles), nb_actifs=sum(m.actif for m in modeles),
            nb_ats=sum(1 for m in modeles if m.ats["score"] >= 85 and not m.ats["bloquant"]),
            styles=ModeleCV.Style.choices, filtre=filtre,
        )
        return ctx


class ModeleEditView(EquipeRequiseMixin, EspaceUtilisateur):
    """Création (sans pk) ou modification d'un modèle dans le studio."""

    template_name = "cv/studio-modele.html"

    def modele(self):
        if not hasattr(self, "_modele"):
            pk = self.kwargs.get("pk")
            if pk:
                self._modele = get_object_or_404(ModeleCV, pk=pk)
            else:
                depart = gabarits()["ats-pur"]
                self._modele = modele_depuis_structure(depart["structure"], style=ModeleCV.Style.ATS)
        return self._modele

    def get_context_data(self, form=None, **kwargs):
        ctx = super().get_context_data(**kwargs)
        modele = self.modele()
        st = structure_de(modele)
        tous = gabarits()
        ctx.update(
            form=form or ModeleStudioForm(instance=modele), modele=modele, est_nouveau=modele.pk is None,
            structure=st, gabarits=tous, gabarits_structures={k: g["structure"] for k, g in tous.items()},
            palettes=PALETTES_STUDIO, niveaux_exemple=NIVEAUX_EXEMPLE,
            reglages={"choix": CHOIX, "bornes": BORNES, "blocs": LIBELLES_BLOCS,
                      "elements": sorted(TYPES_ELEMENTS), "niveaux": sorted(TYPES_NIVEAUX),
                      "polices": [{"nom": n, "ats": a} for n, _, _, a in POLICES]},
            apercu_html=rendre_exemple(modele), ats=evaluer_structure(st, modele.style),
        )
        return ctx

    def post(self, request, *args, **kwargs):
        form = ModeleStudioForm(request.POST, request.FILES, instance=self.modele())
        ajax = request.headers.get("x-requested-with") == "fetch"
        if form.is_valid():
            modele = form.save()
            url = reverse("studio-modele", args=[modele.pk])
            if ajax:
                return JsonResponse({"ok": True, "url": url, "pk": modele.pk, "slug": modele.slug,
                                     "ats": evaluer_modele(modele)})
            return redirect(url)
        if ajax:
            return JsonResponse({"ok": False, "erreurs": form.errors.get_json_data()}, status=400)
        return self.render_to_response(self.get_context_data(form=form))


class ModeleApercuView(EquipeRequiseMixin, View):
    """POST de la structure (sans enregistrer) → {html, ats}. Sert l'aperçu en direct du studio."""

    def post(self, request):
        st = normaliser(request.POST.get("structure", ""))
        style = request.POST.get("style") or "moderne"
        modele = modele_depuis_structure(st, nom=request.POST.get("nom") or "Sans nom", style=style)
        niveau = request.POST.get("exemple")
        niveau = niveau if niveau in dict(NIVEAUX_EXEMPLE) else "confirme"
        # La structure normalisée revient aussi : le studio la reprend après un import
        return JsonResponse({"html": rendre_exemple(modele, niveau), "ats": evaluer_structure(st, style), "structure": st})


class DupliquerModeleView(EquipeRequiseMixin, View):
    """Copie masquée d'un modèle, ouverte aussitôt dans le studio."""

    def post(self, request, pk):
        copie = get_object_or_404(ModeleCV, pk=pk)
        base = f"{copie.nom} (copie)"
        nom, i = base, 2
        while ModeleCV.objects.filter(nom=nom).exists():
            nom, i = f"{base} {i}", i + 1
        copie.pk = None                       # enregistrer sans pk = créer une nouvelle ligne
        copie.nom, copie.slug, copie.actif = nom, slugify(nom), False
        copie.save()
        return redirect("studio-modele", pk=copie.pk)


class BasculerModeleView(EquipeRequiseMixin, View):
    """Affiche ou masque un modèle dans l'éditeur des utilisateurs."""

    def post(self, request, pk):
        modele = get_object_or_404(ModeleCV, pk=pk)
        modele.actif = not modele.actif
        modele.save(update_fields=["actif"])
        if request.headers.get("x-requested-with") == "fetch":
            return JsonResponse({"actif": modele.actif})
        return redirect("studio-modeles")


# =============================================================================
# 9. GALERIE DES MODÈLES  (éditeur utilisateur + studio équipe)
#
#    Chaque carte de modèle affiche le VRAI rendu du modèle (même moteur que
#    l'aperçu du studio), réduit dans une iframe. Deux contenus possibles :
#      ?cv=<pk>  → le CV de l'utilisateur, habillé avec ce modèle (sans l'enregistrer)
#      sinon     → le CV d'exemple du studio (?niveau=debutant|confirme|senior)
# =============================================================================

STYLE_VIGNETTE = """
<style id="style-vignette">
  html, body { background: #fff !important; overflow: hidden !important; scrollbar-width: none; }
  html::-webkit-scrollbar { display: none; }
  body { margin: 0 !important; padding: 0 !important; }
  .page { margin: 0 !important; box-shadow: none !important; }
  .page::after { display: none !important; }          /* repères de fin de page du studio */
  a, button { pointer-events: none !important; }
</style>
"""


def filtres_modele(m, st):
    """Mots-clés utilisés par les filtres de la galerie (data-filtres)."""
    nb_colonnes = max((len(l["colonnes"]) for l in st["lignes"]), default=1)
    mots = [
        "ats" if (m.ats["score"] >= 85 and not m.ats["bloquant"]) else "",
        "une-colonne" if nb_colonnes == 1 else "deux-colonnes",
        "photo" if m.photo_possible else "sans-photo",
        "premium" if m.est_premium else "gratuit",
        f"style-{m.style}",
    ]
    return " ".join(x for x in mots if x)


def modeles_galerie(queryset=None):
    """Comme modeles_avec_score(), avec en plus ce qu'il faut à la galerie."""
    modeles = list(queryset if queryset is not None else ModeleCV.objects.filter(actif=True).order_by("ordre", "nom"))
    for m in modeles:
        st = structure_de(m)
        m.ats = evaluer_structure(st, m.style)
        m.mini = miniature(st)
        m.filtres = filtres_modele(m, st)
        m.nb_colonnes = max((len(l["colonnes"]) for l in st["lignes"]), default=1)
        m.points_a_revoir = [p for p in m.ats["points"] if p["etat"] != "ok"]
        m.police_titres_aff = st["polices"].get("titres") if isinstance(st.get("polices"), dict) else ""
    return modeles


@method_decorator(xframe_options_sameorigin, name="dispatch")
class ModeleVignetteView(LoginRequiredMixin, View):
    """Rendu complet d'un modèle, affiché réduit dans les cartes de la galerie."""

    def get(self, request, pk):
        filtre = {} if request.user.is_staff else {"actif": True}     # l'équipe voit aussi les modèles masqués
        modele = get_object_or_404(ModeleCV, pk=pk, **filtre)

        cv_pk = request.GET.get("cv")
        if cv_pk:
            cv = cv_de(request, cv_pk)
            # On habille le CV avec ce modèle, en mémoire seulement : rien n'est enregistré.
            cv.modele = modele
            if not request.GET.get("tel_quel"):                 # galerie : couleurs et polices du modèle
                cv.couleur_principale = cv.couleur_secondaire = ""
                cv.police_titres = cv.police_texte = ""
            if not modele.photo_possible:
                cv.afficher_photo = False
            ctx = {"cv": cv, "profil": cv.profil, "modele": modele, **contexte_rendu(modele, cv)}
            noms = [modele.template, f"cv/modeles/{modele.slug}.html", TEMPLATE_MOTEUR]
            html = select_template([n for n in noms if n]).render(ctx, request)
        else:
            niveau = request.GET.get("niveau", "confirme")
            html = rendre_exemple(modele, niveau if niveau in dict(NIVEAUX_EXEMPLE) else "confirme")

        html = html.replace("</head>", STYLE_VIGNETTE + "</head>", 1) if "</head>" in html else STYLE_VIGNETTE + html
        reponse = HttpResponse(html)
        reponse["Cache-Control"] = "private, max-age=120"
        return reponse


# =============================================================================
# 10. CONTENU D'EXEMPLE ET ASSISTANT IA  (éditeur de CV)
#
#    ContenuExempleView  POST cv/<pk>/exemple/   action = remplir | effacer | effacer_element | garder
#    AssistantIAView     POST cv/<pk>/assistant/ action = titre | resume | missions | competences
#                                                        | ajouter_competences
# =============================================================================

def _json_requete(request):
    try:
        return json.loads(request.body or "{}")
    except ValueError:
        return {}


class ContenuExempleView(LoginRequiredMixin, View):
    """Verse, garde ou efface le contenu d'exemple d'un CV."""

    def post(self, request, pk):
        cv = cv_de(request, pk)
        d = _json_requete(request)
        action = d.get("action")

        if action == "remplir":
            if d.get("modele"):                                    # modèle choisi dans la galerie
                cv.modele = get_object_or_404(ModeleCV, pk=d["modele"], actif=True)
                if not cv.modele.photo_possible:
                    cv.afficher_photo = False
                cv.save(update_fields=["modele", "afficher_photo"])
            n = contenu_exemple.remplir(cv, d.get("niveau", "confirme"))
            preparer_sections(cv)
            return JsonResponse({"ok": True, "crees": n, "etat": contenu_exemple.etat(cv)})

        if action == "effacer":
            contenu_exemple.effacer(cv)
        elif action in ("effacer_element", "garder"):
            type_nom, element = d.get("type"), d.get("id")
            if type_nom not in contenu_exemple.TYPES or not str(element).isdigit():
                return JsonResponse({"ok": False, "erreur": "Élément inconnu."}, status=400)
            if action == "garder":
                contenu_exemple.garder(cv, type_nom, int(element))
            else:
                contenu_exemple.effacer(cv, type_nom, int(element))
        else:
            return JsonResponse({"ok": False, "erreur": "Action inconnue."}, status=400)
        return JsonResponse({"ok": True, "etat": contenu_exemple.etat(cv)})


ASSISTANT_QUOTA_MOIS = getattr(settings, "ASSISTANT_IA_QUOTA", 10)


def _cle_quota(user):
    return f"assistant-ia:{user.pk}:{timezone.now():%Y-%m}"


ASSISTANT_PLAFOND_PREMIUM = getattr(settings, "ASSISTANT_IA_PLAFOND_PREMIUM", 400)   # usage raisonnable, protège le coût de l'IA


def _usage_du_mois(user):
    return UsageAssistant.objects.filter(utilisateur=user, mois=f"{timezone.now():%Y-%m}").values_list("compte", flat=True).first() or 0


def _compter_usage(user):
    """+1 sur le compteur du mois, en base (survit aux redémarrages), sans perte en cas d'appels simultanés."""
    mois = f"{timezone.now():%Y-%m}"
    obj, cree = UsageAssistant.objects.get_or_create(utilisateur=user, mois=mois, defaults={"compte": 1})
    if not cree:
        UsageAssistant.objects.filter(pk=obj.pk).update(compte=F("compte") + 1)
    reste = ASSISTANT_QUOTA_MOIS - _usage_du_mois(user)
    if not paiements.est_premium(user) and reste == 2:
        notifier.envoyer(user, "Plus que 2 propositions ce mois-ci", "Passez à Premium pour continuer sans compter.", _adresse("premium"))


def assistant_restant(user):
    """Propositions restantes ce mois-ci (None = Premium, sans compte à rebours)."""
    if paiements.est_premium(user):
        return None
    return max(0, ASSISTANT_QUOTA_MOIS - _usage_du_mois(user))


class AssistantIAView(LoginRequiredMixin, View):
    """Propositions de rédaction (titre, résumé, missions, compétences)."""

    def post(self, request, pk):
        cv = cv_de(request, pk)
        d = _json_requete(request)
        action = d.get("action")

        if action == "ajouter_competences":                        # chips « Ajouter » des propositions
            ajoutees = []
            for nom in [str(n).strip()[:100] for n in d.get("noms", []) if str(n).strip()][:10]:
                comp = cv.profil.competences.filter(nom__iexact=nom).first()
                if comp is None:
                    comp = Competence.objects.create(profil=cv.profil, nom=nom, niveau=3)
                if cv.competences.exists():
                    cv.competences.add(comp)                       # sélection vide = tout afficher
                ajoutees.append({"id": comp.pk, "nom": comp.nom})
            return JsonResponse({"ok": True, "ajoutees": ajoutees})

        if action not in ACTIONS_IA:
            return JsonResponse({"ok": False, "erreur": "Action inconnue."}, status=400)
        restant = assistant_restant(request.user)
        if restant == 0 or (restant is None and _usage_du_mois(request.user) >= ASSISTANT_PLAFOND_PREMIUM):
            return JsonResponse({"ok": False, "quota": True,
                                 "erreur": "Vous avez utilisé toutes vos propositions ce mois-ci. "
                                           "Passez à Premium pour un usage illimité."}, status=429)

        experience = None
        if action == "missions":
            experience = get_object_or_404(cv.profil.experiences, pk=d.get("experience"))
        resultat = proposer(action, cv, texte=str(d.get("texte", ""))[:3000], experience=experience)
        _compter_usage(request.user)
        if restant is not None:
            restant -= 1
        return JsonResponse({"ok": True, "restant": restant, **resultat})


# =============================================================================
# 11. RUBRIQUES DU PARCOURS  (page Profil : ajouter, modifier, supprimer)
#
#    Une seule série de vues pour toutes les rubriques décrites dans parcours.py :
#      GET  profil/rubriques/<type>/                 liste complète (tiroir « Voir tout »)
#      GET  profil/rubriques/<type>/nouveau/         formulaire vide
#      POST profil/rubriques/<type>/nouveau/         création
#      GET  profil/rubriques/<type>/<pk>/            formulaire rempli
#      POST profil/rubriques/<type>/<pk>/            modification
#      POST profil/rubriques/<type>/<pk>/supprimer/  suppression
#    Réponses : fragment HTML (formulaire, liste) ou JSON {ok, message}.
# =============================================================================

class RubriqueMixin(LoginRequiredMixin):
    def dispatch(self, request, *args, **kwargs):
        if kwargs.get("type") not in RUBRIQUES:
            raise Http404("Rubrique inconnue.")
        self.r = RUBRIQUES[kwargs["type"]]
        return super().dispatch(request, *args, **kwargs)

    def profil(self):
        profil, _ = ProfilModele.objects.get_or_create(utilisateur=self.request.user, defaults={"titre": ""})
        return profil

    def objet(self, profil):
        pk = self.kwargs.get("pk")
        return get_object_or_404(self.r["modele"], pk=pk, profil=profil) if pk else None


class RubriqueListeView(RubriqueMixin, View):
    def get(self, request, type):
        profil = self.profil()
        return render(request, "profil/_rubrique_liste.html",
                      {"r": self.r, "type": type, "elements": elements_rubrique(profil, type)})


class RubriqueFormView(RubriqueMixin, View):
    def rendre(self, form, type, objet, status=200):
        demi = set(self.r.get("demi", ()))
        return render(request=self.request, template_name="profil/_rubrique_form.html", status=status, context={
            "form": form, "r": self.r, "type": type, "objet": objet,
            "champs": [(champ, champ.name in demi) for champ in form],
            "titre_objet": resumer_rubrique(objet, self.r)[0] if objet else "",
        })

    def get(self, request, type, pk=None):
        profil = self.profil()
        objet = self.objet(profil)
        return self.rendre(formulaire_pour(type)(instance=objet, profil=profil), type, objet)

    def post(self, request, type, pk=None):
        profil = self.profil()
        objet = self.objet(profil)
        form = formulaire_pour(type)(request.POST, request.FILES, instance=objet, profil=profil)
        if form.is_valid():
            element = form.save()
            titre = resumer_rubrique(element, self.r)[0]
            accord = "ajoutée" if self.r["accord"] == "une" else "ajouté"
            if objet:
                accord = "modifiée" if self.r["accord"] == "une" else "modifié"
            return JsonResponse({"ok": True, "id": element.pk,
                                 "message": f"{self.r['libelle'].capitalize()} {accord} : « {titre} »"})
        return self.rendre(form, type, objet, status=400)


class RubriqueSupprimerView(RubriqueMixin, View):
    def post(self, request, type, pk):
        objet = self.objet(self.profil())
        titre = resumer_rubrique(objet, self.r)[0]
        objet.delete()                                    # retiré aussi de tous les CV qui l'utilisaient
        accord = "supprimée" if self.r["accord"] == "une" else "supprimé"
        return JsonResponse({"ok": True, "message": f"{self.r['libelle'].capitalize()} {accord} : « {titre} »"})


# =============================================================================
# 12. EXPORT PDF  (WeasyPrint, côté serveur)
#     GET cv/<pk>/pdf/          téléchargement
#     GET cv/<pk>/pdf/?voir=1   affichage dans le navigateur
# =============================================================================

class TelechargerPDFView(LoginRequiredMixin, View):
    def get(self, request, pk):
        cv = cv_de(request, pk)
        try:
            contenu = pdf_du_cv(request, cv)
        except ImportError:
            return HttpResponse("WeasyPrint n'est pas installé sur le serveur : pip install weasyprint",
                                status=500, content_type="text/plain; charset=utf-8")
        reponse = HttpResponse(contenu, content_type="application/pdf")
        mode = "inline" if request.GET.get("voir") else "attachment"
        reponse["Content-Disposition"] = f'{mode}; filename="{nom_du_fichier(cv)}"'
        reponse["Cache-Control"] = "no-store"
        return reponse


# =============================================================================
# 13. ADAPTER À UNE OFFRE  (score d'adéquation, version adaptée, anglais, recruteur, entretien)
#      POST offres/analyser/                 texte de l'offre + CV → crée la candidature et son analyse
#      GET  offres/<pk>/                     page de l'offre
#      POST offres/<pk>/<action>/            adapter | anglais | recruteur | entretien | reanalyser
# =============================================================================

def _consommer_assistant(user):
    """Décompte une proposition de l'assistant (si l'IA est utilisée). False si le quota est épuisé."""
    if not offres.ia_disponible():
        return True
    restant = assistant_restant(user)
    if restant is None:
        if _usage_du_mois(user) >= ASSISTANT_PLAFOND_PREMIUM:
            return False
        _compter_usage(user)
        return True
    if restant <= 0:
        return False
    _compter_usage(user)
    return True


def _analyse_de(request, pk):
    return get_object_or_404(AnalyseOffre.objects.select_related("candidature", "cv_source", "candidature__cv"),
                             pk=pk, candidature__profil__utilisateur=request.user)


class OffreAnalyserView(LoginRequiredMixin, View):
    def post(self, request):
        donnees = _json_requete(request) if request.content_type == "application/json" else request.POST
        texte = (donnees.get("texte") or "").strip()
        if len(texte) < 80:
            return JsonResponse({"ok": False, "erreur": "Collez le texte complet de l'annonce (au moins quelques lignes)."}, status=400)
        profil = ProfilModele.objects.filter(utilisateur=request.user).first()
        cv = profil.cvs.filter(pk=donnees.get("cv")).first() if profil and str(donnees.get("cv", "")).isdigit() else None
        cv = cv or (profil.cvs.order_by("-est_principal", "-date_modification").first() if profil else None)
        if cv is None:
            return JsonResponse({"ok": False, "erreur": "Créez d'abord un CV : l'analyse le compare à l'offre."}, status=400)
        _consommer_assistant(request.user)
        score, resultat = offres.analyser(texte, cv)
        lien = re.search(r"https?://\S+", texte)
        cand = Candidature.objects.create(
            profil=profil, poste=resultat.get("poste") or "Offre sans titre", entreprise=resultat.get("entreprise") or "",
            texte_offre=texte, lien_offre=lien.group(0)[:200] if lien else "",
            mots_cles=", ".join(m["terme"] for m in resultat.get("mots_cles", []))[:2000])
        analyse = AnalyseOffre.objects.create(candidature=cand, cv_source=cv, score=score, resultat=resultat)
        url = reverse("offre", args=[analyse.pk])
        if request.content_type == "application/json" or request.headers.get("X-Requested-With"):
            return JsonResponse({"ok": True, "url": url, "score": score})
        return redirect(url)


class OffreView(EspaceUtilisateur):
    template_name = "offres/offre.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        analyse = _analyse_de(self.request, self.kwargs["pk"])
        res = analyse.resultat or {}
        mk = res.get("mots_cles", [])
        ctx.update(
            analyse=analyse, cand=analyse.candidature, res=res,
            presents=[m for m in mk if m.get("present")], manquants=[m for m in mk if not m.get("present")],
            exigences=res.get("exigences", []), conseils=res.get("conseils", []),
            nb_mots=len(mk), nb_couvertes=sum(1 for e in res.get("exigences", []) if e.get("couvert")),
            niveau="bon" if analyse.score >= 75 else "moyen" if analyse.score >= 50 else "faible",
            ia=offres.ia_disponible(),
            mes_cvs=analyse.candidature.profil.cvs.order_by("-date_modification"),
            autres_offres=AnalyseOffre.objects.filter(candidature__profil=analyse.candidature.profil)
                .exclude(pk=analyse.pk).select_related("candidature").order_by("-date_creation")[:6],
        )
        return ctx


class OffreActionView(LoginRequiredMixin, View):
    ACTIONS = ("adapter", "anglais", "recruteur", "entretien", "reanalyser")

    def post(self, request, pk, action):
        if action not in self.ACTIONS:
            raise Http404()
        analyse = _analyse_de(request, pk)
        d = _json_requete(request)
        if not _consommer_assistant(request.user):
            return JsonResponse({"ok": False, "erreur": "Vous avez utilisé toutes vos propositions ce mois-ci. "
                                                        "Passez à Premium pour un usage illimité."}, status=429)
        try:
            if action == "adapter":
                cv = offres.adapter(analyse)
                return JsonResponse({"ok": True, "url": reverse("editeur-cv", args=[cv.pk]), "titre": cv.titre_interne})
            if action == "anglais":
                base = analyse.candidature.cv or analyse.cv_source
                cv = offres.traduire(base)
                analyse.cv_anglais = cv
                analyse.save(update_fields=["cv_anglais"])
                return JsonResponse({"ok": True, "url": reverse("editeur-cv", args=[cv.pk]), "titre": cv.titre_interne})
            if action == "recruteur":
                analyse.recruteur = offres.recruteur(analyse)
                analyse.save(update_fields=["recruteur"])
                return JsonResponse({"ok": True, "recruteur": analyse.recruteur})
            if action == "entretien":
                analyse.entretien = offres.entretien(analyse)
                analyse.save(update_fields=["entretien"])
                return JsonResponse({"ok": True, "entretien": analyse.entretien})
            if action == "reanalyser":
                profil = analyse.candidature.profil
                cv = profil.cvs.filter(pk=d.get("cv")).first() if str(d.get("cv", "")).isdigit() else None
                analyse.cv_source = cv or analyse.candidature.cv or analyse.cv_source
                analyse.score, analyse.resultat = offres.analyser(analyse.candidature.texte_offre, analyse.cv_source)
                analyse.save(update_fields=["cv_source", "score", "resultat"])
                return JsonResponse({"ok": True, "url": reverse("offre", args=[analyse.pk])})
        except offres.IAIndisponible as erreur:
            return JsonResponse({"ok": False, "erreur": f"{erreur} Ajoutez la clé ANTHROPIC_API_KEY dans les réglages du serveur."}, status=503)


# =============================================================================
# 14. CANDIDATURE ASSISTÉE PAR L'IA  (offre déposée → rapport de cadrage → CV + lettre)
#      GET/POST candidature/nouvelle/            dépôt de l'offre (texte, PDF, Word, image)
#      GET      candidature/<pk>/                rapport de cadrage (+ dossier généré)
#      POST     candidature/<pk>/generer/        génère le CV et la lettre
#      GET      lettres/<pk>/                    éditeur de la lettre
#      POST     lettres/<pk>/enregistrer/        enregistrement automatique
#      GET      lettres/<pk>/apercu/  ·  lettres/<pk>/pdf/
# =============================================================================

def _url_polices(*noms):
    familles = "&".join(f"family={n.replace(' ', '+')}:wght@400;600" for n in dict.fromkeys(n for n in noms if n))
    return f"https://fonts.googleapis.com/css2?{familles}&display=swap" if familles else ""


class CandidatureNouvelleView(EspaceUtilisateur):
    template_name = "candidature/nouvelle.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["ia"] = candidature_ia.ia_disponible()
        ctx["recentes"] = (AnalyseOffre.objects.filter(candidature__profil__utilisateur=self.request.user)
                           .select_related("candidature").order_by("-date_creation")[:6])
        return ctx

    def post(self, request, *args, **kwargs):
        profil, _ = ProfilModele.objects.get_or_create(utilisateur=request.user, defaults={"titre": ""})
        if not profil.experiences.exists() and not profil.formations.exists():
            return JsonResponse({"ok": False, "erreur": "Complétez d'abord votre parcours (au moins une expérience ou une formation) : "
                                                       "le CV sera construit à partir de lui."}, status=400)
        if not _consommer_assistant(request.user):
            return JsonResponse({"ok": False, "erreur": "Vous avez utilisé toutes vos propositions ce mois-ci. Passez à Premium pour continuer.", "premium": reverse("premium")}, status=429)
        donnees = _json_requete(request) if request.content_type == "application/json" else request.POST
        try:
            offre = candidature_ia.lire_offre(request.FILES.get("fichier"), donnees.get("texte", ""))
        except candidature_ia.OffreIllisible as erreur:
            return JsonResponse({"ok": False, "erreur": str(erreur)}, status=400)
        score, rapport = candidature_ia.analyser(offre, profil)
        fiche = rapport.get("fiche", {})
        texte = rapport.get("texte_offre") or offre["texte"]
        lien = re.search(r"https?://\S+", texte)
        cand = Candidature.objects.create(
            profil=profil, poste=(fiche.get("poste") or "Offre sans titre")[:150], entreprise=(fiche.get("organisation") or "")[:150],
            texte_offre=texte, lien_offre=(donnees.get("lien") or (lien.group(0) if lien else ""))[:200],
            mots_cles=", ".join(fiche.get("mots_cles", []))[:2000])
        analyse = AnalyseOffre.objects.create(
            candidature=cand, score=score, resultat=rapport,
            cv_source=profil.cvs.order_by("-est_principal", "-date_modification").first())
        return JsonResponse({"ok": True, "url": reverse("candidature", args=[analyse.pk])})


class CandidatureView(EspaceUtilisateur):
    template_name = "candidature/rapport.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        analyse = _analyse_de(self.request, self.kwargs["pk"])
        r = analyse.resultat or {}
        fiche = r.get("fiche", {})
        dims = r.get("dimensions", {})
        dimensions = [{"cle": k, "libelle": lib, "poids": p, "score": int((dims.get(k) or {}).get("score", 0)),
                       "commentaire": (dims.get(k) or {}).get("commentaire", "")} for k, lib, p in candidature_ia.DIMENSIONS]
        exigences = r.get("exigences", [])
        jours = None
        if fiche.get("date_limite"):
            try:
                jours = (date.fromisoformat(fiche["date_limite"][:10]) - timezone.localdate()).days
            except ValueError:
                pass
        ctx.update(
            analyse=analyse, cand=analyse.candidature, r=r, fiche=fiche, dimensions=dimensions, exigences=exigences,
            obligatoires=[e for e in exigences if e.get("importance") == "obligatoire"],
            nb_oui=sum(e.get("couvert") == "oui" for e in exigences), nb_partiel=sum(e.get("couvert") == "partiel" for e in exigences),
            jours_restants=jours, nb_mots_cles=len(r.get("mots_cles_couverts", [])) + len(r.get("mots_cles_manquants", [])), niveau="bon" if analyse.score >= 75 else "moyen" if analyse.score >= 50 else "faible",
            langue_defaut="en" if fiche.get("langue_offre") == "en" else "fr",
            modeles=modeles_avec_score(), ia=candidature_ia.ia_disponible(),
            lettre=analyse.candidature.lettre, cv=analyse.candidature.cv,
        )
        return ctx


class CandidatureGenererView(LoginRequiredMixin, View):
    def post(self, request, pk):
        analyse = _analyse_de(request, pk)
        d = _json_requete(request)
        if not _consommer_assistant(request.user):
            return JsonResponse({"ok": False, "erreur": "Vous avez utilisé toutes vos propositions ce mois-ci. Passez à Premium pour continuer.", "premium": reverse("premium")}, status=429)
        modele = ModeleCV.objects.filter(pk=d.get("modele"), actif=True).first() if str(d.get("modele", "")).isdigit() else None
        cv, lettre = candidature_ia.generer(analyse, langue="en" if d.get("langue") == "en" else "fr",
                                            ton=d.get("ton", "sobre"), modele=modele)
        preparer_sections(cv)
        notifier.envoyer(request.user, "CV et lettre prêts", f"Pour « {analyse.candidature.poste} » : relisez-les avant l'envoi.",
                         reverse("candidature", args=[analyse.pk]) + "#dossier")
        return JsonResponse({"ok": True, "url": reverse("candidature", args=[analyse.pk]) + "#dossier",
                             "cv": reverse("editeur-cv", args=[cv.pk]), "lettre": reverse("lettre", args=[lettre.pk])})


def lettre_de(request, pk):
    return get_object_or_404(LettreMotivation.objects.select_related("cv", "profil__utilisateur"), pk=pk, profil__utilisateur=request.user)


def contexte_lettre(lettre):
    profil = lettre.profil
    pays = getattr(profil, "pays", None) or getattr(getattr(profil, "ville", None), "country", None)
    traduire = globals().get("nom_pays", lambda p: getattr(p, "name", "") if p else "")
    return {"lettre": lettre, "profil": profil, "paragraphes": [p for p in lettre.paragraphes.order_by("ordre") if p.contenu.strip()],
            "ville_nom": getattr(getattr(profil, "ville", None), "name", "") or "", "pays_nom": traduire(pays) if pays else "",
            "aujourdhui": timezone.localdate(), "polices_url": _url_polices(lettre.police_titres_finale, lettre.police_texte_finale)}


class LettreEditView(EspaceUtilisateur):
    template_name = "lettres/editeur.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        lettre = lettre_de(self.request, self.kwargs["pk"])
        ctx.update(lettre=lettre, paragraphes=lettre.paragraphes.order_by("ordre"),
                   roles=ParagrapheLettre.Role.choices, candidature=lettre.candidatures.select_related("analyse").first())
        # Ajouts : statut, CV assorti, retouches de l'assistant
        ctx.update(statuts=LettreMotivation.Statut.choices, cvs=lettre.profil.cvs.order_by("-est_principal", "-date_modification"),
                   actions_ia=[(k, v[0]) for k, v in lettres_ia.ACTIONS.items()], ia=candidature_ia.ia_disponible(),
                   nouvelle=self.request.GET.get("nouvelle") == "1")
        return ctx


class LettreEnregistrerView(LoginRequiredMixin, View):
    CHAMPS = {"objet": 250, "formule_appel": 150, "destinataire_nom": 150, "destinataire_fonction": 150,
              "destinataire_adresse": 600, "lieu_redaction": 100, "formule_politesse": 600, "pieces_jointes": 250, "reference_offre": 100,
              "titre": 150, "poste_vise": 150, "entreprise": 150}

    def post(self, request, pk):
        lettre = lettre_de(request, pk)
        d = _json_requete(request)
        for champ, longueur in self.CHAMPS.items():
            if champ in d:
                setattr(lettre, champ, str(d[champ])[:longueur])
        if d.get("statut") in dict(LettreMotivation.Statut.choices):
            lettre.statut = d["statut"]
        if d.get("langue") in ("fr", "en"):
            lettre.langue = d["langue"]
        if "date_lettre" in d:
            try:
                lettre.date_lettre = date.fromisoformat(str(d["date_lettre"])[:10]) if d["date_lettre"] else None
            except ValueError:
                pass
        if "cv" in d:
            lettre.cv = lettre.profil.cvs.filter(pk=d["cv"]).first() if str(d["cv"]).isdigit() else None
        lettre.save()
        if isinstance(d.get("paragraphes"), list):
            lettre.paragraphes.all().delete()
            roles = dict(ParagrapheLettre.Role.choices)
            for i, p in enumerate(d["paragraphes"]):
                texte = str(p.get("contenu", "")).strip()
                if texte or p.get("role") in roles and p.get("role") != "libre":
                    ParagrapheLettre.objects.create(lettre=lettre, ordre=i, contenu=texte[:4000],
                                                    role=p.get("role") if p.get("role") in roles else "libre")
        return JsonResponse({"ok": True, "modifie": timezone.localtime().strftime("%H:%M")})


@method_decorator(xframe_options_sameorigin, name="dispatch")
class LettreApercuView(LoginRequiredMixin, View):
    def get(self, request, pk):
        from .lettres_themes import html_lettre          # modèle de lettre choisi par l'utilisateur
        return HttpResponse(html_lettre(request, lettre_de(request, pk)))
class LettrePDFView(LoginRequiredMixin, View):
    def get(self, request, pk):
        lettre = lettre_de(request, pk)
        from .lettres_themes import html_lettre
        html = html_lettre(request, lettre)
        reponse = HttpResponse(pdf_html(request, html), content_type="application/pdf")
        nom = slugify(f"lettre-{lettre.profil.utilisateur.get_full_name() or lettre.profil.utilisateur.username}-{lettre.entreprise or lettre.poste_vise}")
        reponse["Content-Disposition"] = f'{"inline" if request.GET.get("voir") else "attachment"}; filename="{nom[:110]}.pdf"'
        reponse["Cache-Control"] = "no-store"
        return reponse

# =============================================================================
# 15. LETTRES DE MOTIVATION  (liste, création guidée, retouches IA, relecture, versions, Word)
#      GET      lettres/                          Mes lettres
#      GET/POST lettres/nouvelle/                 création guidée (9 situations, IA, modèle ou page blanche)
#      POST     lettres/<pk>/ia/                  retouche d'un paragraphe
#      POST     lettres/<pk>/relire/              relecture complète (note, critères, remarques)
#      POST     lettres/<pk>/email/               e-mail d'accompagnement
#      GET/POST lettres/<pk>/versions/            historique (liste / enregistrer une version)
#      POST     lettres/<pk>/versions/<n>/restaurer/
#      POST     lettres/<pk>/dupliquer/  ·  lettres/<pk>/supprimer/  ·  lettres/<pk>/signature/
#      GET      lettres/<pk>/word/
# =============================================================================

def _profil_de(request):
    profil, _ = ProfilModele.objects.get_or_create(utilisateur=request.user, defaults={"titre": ""})
    return profil


def _quota_epuise():
    return JsonResponse({"ok": False, "erreur": "Vous avez utilisé toutes vos propositions de l'assistant ce mois-ci. Passez à Premium pour continuer.", "premium": reverse("premium")}, status=429)


class LettresListeView(EspaceUtilisateur):
    template_name = "lettres/liste.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        profil = _profil_de(self.request)
        toutes = profil.lettres_motivation.select_related("cv").order_by("-date_modification")
        statut = self.request.GET.get("statut", "")
        if statut not in dict(LettreMotivation.Statut.choices):
            statut = ""
        comptes = {s: 0 for s, _ in LettreMotivation.Statut.choices}
        for s in toutes.values_list("statut", flat=True):
            comptes[s] = comptes.get(s, 0) + 1
        ctx.update(lettres=toutes.filter(statut=statut) if statut else toutes, statut=statut, total=sum(comptes.values()),
                   filtres=[(s, lib, comptes.get(s, 0)) for s, lib in LettreMotivation.Statut.choices])
        return ctx


class LettreNouvelleView(EspaceUtilisateur):
    template_name = "lettres/nouvelle.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        profil = _profil_de(self.request)
        g = self.request.GET
        ctx.update(types=lettres_ia.TYPES, ia=candidature_ia.ia_disponible(),
                   cvs=profil.cvs.order_by("-est_principal", "-date_modification"),
                   parcours_vide=not profil.experiences.exists() and not profil.formations.exists(),
                   pre={"type": g.get("type", "offre"), "poste": g.get("poste", ""), "entreprise": g.get("entreprise", ""),
                        "cv": g.get("cv", "")})
        return ctx

    def post(self, request, *args, **kwargs):
        profil = _profil_de(request)
        d = request.POST
        poste, entreprise = d.get("poste", "").strip()[:150], d.get("entreprise", "").strip()[:150]
        t = d.get("type") if d.get("type") in lettres_ia.TYPES else "offre"
        depart = d.get("depart") if d.get("depart") in ("ia", "modele", "vierge") else "ia"
        langue = "en" if d.get("langue") == "en" else "fr"
        if not poste:
            return JsonResponse({"ok": False, "erreur": "Indiquez le poste visé (ou l'objet de la lettre)."}, status=400)
        offre = d.get("offre", "").strip()
        if request.FILES.get("fichier"):
            try:
                lu = candidature_ia.lire_offre(request.FILES["fichier"], offre)
                offre = lu["texte"] or offre
            except candidature_ia.OffreIllisible as e:
                return JsonResponse({"ok": False, "erreur": str(e)}, status=400)
        cv = profil.cvs.filter(pk=d.get("cv")).first() if str(d.get("cv", "")).isdigit() else None
        params = {"type": t, "poste": poste, "entreprise": entreprise, "langue": langue, "ton": d.get("ton", "sobre"),
                  "longueur": d.get("longueur", "standard"), "offre": offre, "points": d.get("points", "")[:1500],
                  "destinataire_nom": d.get("destinataire_nom", "")[:150], "destinataire_fonction": d.get("destinataire_fonction", "")[:150],
                  "date_entretien": d.get("date_entretien", "")[:40], "interlocuteur": d.get("interlocuteur", "")[:150],
                  "date_candidature": d.get("date_candidature", "")[:40]}
        if depart == "ia" and candidature_ia.ia_disponible() and not _consommer_assistant(request.user):
            return _quota_epuise()
        if depart == "vierge":
            contenu = {"objet": lettres_ia.TYPES[t]["objet_en" if langue == "en" else "objet"].format(poste=poste),
                       "formule_appel": "Dear Sir or Madam," if langue == "en" else "Madame, Monsieur,",
                       "paragraphes": [{"role": r, "contenu": ""} for r in ("accroche", "vous", "moi", "nous", "conclusion")],
                       "formule_politesse": lettres_ia.POLITESSE[langue], "source": "vierge"}
        elif depart == "modele":
            contenu = lettres_ia._lettre_regles(profil, t, langue, params)
        else:
            contenu = lettres_ia.rediger(profil, params)
        lien = re.search(r"https?://\S+", offre)
        lettre = LettreMotivation.objects.create(
            profil=profil, cv=cv, titre=((lettres_ia.TYPES[t]["libelle"] + " – ") if t != "offre" else "") + " – ".join(x for x in (poste, entreprise) if x)[:120],
            langue=langue, poste_vise=poste, entreprise=entreprise or "", candidature_spontanee=t in ("spontanee", "stage"),
            lien_offre=(d.get("lien") or (lien.group(0) if lien else ""))[:200],
            destinataire_nom=(contenu.get("destinataire_nom") or params["destinataire_nom"])[:150],
            destinataire_fonction=(contenu.get("destinataire_fonction") or params["destinataire_fonction"])[:150],
            lieu_redaction=(getattr(getattr(profil, "ville", None), "name", "") or "")[:100], date_lettre=timezone.localdate(),
            objet=(contenu.get("objet") or poste)[:250], formule_appel=(contenu.get("formule_appel") or "Madame, Monsieur,")[:150],
            formule_politesse=contenu.get("formule_politesse") or lettres_ia.POLITESSE[langue],
            pieces_jointes=(contenu.get("pieces_jointes") or "")[:250])
        roles = dict(ParagrapheLettre.Role.choices)
        for i, p in enumerate(contenu.get("paragraphes", [])):
            ParagrapheLettre.objects.create(lettre=lettre, ordre=i, role=p.get("role") if p.get("role") in roles else "libre",
                                            contenu=(p.get("contenu") or "")[:4000])
        lettre.creer_version("Premier jet" + (" (assistant IA)" if contenu.get("source") == "ia" else ""))
        return JsonResponse({"ok": True, "url": reverse("lettre", args=[lettre.pk]) + ("?nouvelle=1" if contenu.get("a_completer") else "")})


class LettreIAView(LoginRequiredMixin, View):
    def post(self, request, pk):
        lettre = lettre_de(request, pk)
        d = _json_requete(request)
        if candidature_ia.ia_disponible() and d.get("action") != "corriger" and not _consommer_assistant(request.user):
            return _quota_epuise()
        try:
            r = lettres_ia.retoucher(d.get("texte", ""), d.get("action", ""), lettre)
        except ValueError as e:
            return JsonResponse({"ok": False, "erreur": str(e)}, status=400)
        except offres.IAIndisponible as e:
            return JsonResponse({"ok": False, "erreur": str(e) if "configuré" in str(e) else "L'assistant ne répond pas. Réessayez dans un instant."}, status=503)
        return JsonResponse({"ok": True, **r, "restant": assistant_restant(request.user)})


class LettreRelireView(LoginRequiredMixin, View):
    def post(self, request, pk):
        lettre = lettre_de(request, pk)
        if candidature_ia.ia_disponible() and not _consommer_assistant(request.user):
            return _quota_epuise()
        r = lettres_ia.relire(lettre)
        r["criteres_liste"] = [{"cle": k, "libelle": lib, **(r.get("criteres", {}).get(k) or {"score": 0, "commentaire": ""})}
                               for k, lib in lettres_ia.LIBELLES_CRITERES.items()]
        return JsonResponse({"ok": True, **r})


class LettreEmailView(LoginRequiredMixin, View):
    def post(self, request, pk):
        lettre = lettre_de(request, pk)
        r = lettres_ia.email_accompagnement(lettre)
        candidature = lettre.candidatures.select_related("analyse").first()
        destinataire = ""
        if candidature and getattr(candidature, "analyse", None):
            destinataire = (candidature.analyse.resultat.get("fiche") or {}).get("adresse_candidature", "")
        return JsonResponse({"ok": True, **r, "destinataire": destinataire if "@" in destinataire else ""})


def _version_vers_json(lettre):
    return json.dumps({"format": "easycareer-lettre-1", "objet": lettre.objet, "formule_appel": lettre.formule_appel,
                       "formule_politesse": lettre.formule_politesse, "pieces_jointes": lettre.pieces_jointes,
                       "paragraphes": [{"role": p.role, "contenu": p.contenu} for p in lettre.paragraphes.order_by("ordre")]},
                      ensure_ascii=False)


def _lire_version(v):
    try:
        d = json.loads(v.contenu)
        if d.get("format") == "easycareer-lettre-1":
            return d
    except (ValueError, AttributeError):
        pass
    return None


class LettreVersionsView(LoginRequiredMixin, View):
    def get(self, request, pk):
        lettre = lettre_de(request, pk)
        versions = []
        for v in lettre.versions.order_by("-numero")[:30]:
            d = _lire_version(v)
            texte = "\n\n".join(p["contenu"] for p in d["paragraphes"]) if d else v.contenu
            versions.append({"numero": v.numero, "commentaire": v.commentaire, "quand": _quand(v.date_creation),
                             "mots": len(texte.split()), "extrait": texte[:220], "restaurable": bool(d)})
        return JsonResponse({"ok": True, "versions": versions})

    def post(self, request, pk):
        lettre = lettre_de(request, pk)
        from django.db.models import Max
        n = (lettre.versions.aggregate(n=Max("numero"))["n"] or 0) + 1
        lettre.versions.create(numero=n, contenu=_version_vers_json(lettre), commentaire=_json_requete(request).get("commentaire", "")[:250])
        return JsonResponse({"ok": True, "numero": n})


class LettreVersionRestaurerView(LoginRequiredMixin, View):
    @transaction.atomic
    def post(self, request, pk, numero):
        lettre = lettre_de(request, pk)
        v = get_object_or_404(lettre.versions, numero=numero)
        d = _lire_version(v)
        if not d:
            return JsonResponse({"ok": False, "erreur": "Cette version ancienne ne contient que le texte : copiez-le à la main."}, status=400)
        from django.db.models import Max
        n = (lettre.versions.aggregate(n=Max("numero"))["n"] or 0) + 1
        lettre.versions.create(numero=n, contenu=_version_vers_json(lettre), commentaire=f"Avant la restauration de la version {numero}")
        for champ in ("objet", "formule_appel", "formule_politesse", "pieces_jointes"):
            setattr(lettre, champ, d.get(champ, getattr(lettre, champ)))
        lettre.save()
        lettre.paragraphes.all().delete()
        for i, p in enumerate(d["paragraphes"]):
            ParagrapheLettre.objects.create(lettre=lettre, ordre=i, role=p["role"], contenu=p["contenu"] or "")
        return JsonResponse({"ok": True, "url": reverse("lettre", args=[lettre.pk])})


class LettreDupliquerView(LoginRequiredMixin, View):
    @transaction.atomic
    def post(self, request, pk):
        source = lettre_de(request, pk)
        paragraphes = list(source.paragraphes.order_by("ordre"))
        copie = source
        copie.pk = None
        copie._state.adding = True
        copie.titre = f"{source.titre} (copie)"[:150]
        copie.statut = LettreMotivation.Statut.BROUILLON
        copie.fichier_pdf = ""
        copie.save()
        for p in paragraphes:
            ParagrapheLettre.objects.create(lettre=copie, ordre=p.ordre, role=p.role, contenu=p.contenu)
        return JsonResponse({"ok": True, "url": reverse("lettre", args=[copie.pk])})


class LettreSupprimerView(LoginRequiredMixin, View):
    def post(self, request, pk):
        lettre_de(request, pk).delete()
        return JsonResponse({"ok": True, "url": reverse("lettres-liste")})


class LettreSignatureView(LoginRequiredMixin, View):
    TYPES = ("image/png", "image/jpeg", "image/webp")

    def post(self, request, pk):
        lettre = lettre_de(request, pk)
        if request.POST.get("retirer"):
            lettre.signature.delete(save=False)
            lettre.signature = ""
            lettre.save(update_fields=["signature"])
            return JsonResponse({"ok": True, "url": ""})
        f = request.FILES.get("signature")
        if not f or f.content_type not in self.TYPES or f.size > 2 * 1024 * 1024:
            return JsonResponse({"ok": False, "erreur": "Déposez une image PNG ou JPEG de 2 Mo au plus (idéalement sur fond blanc ou transparent)."}, status=400)
        lettre.signature.save(f"signature-{lettre.pk}.{f.name.rsplit('.', 1)[-1].lower()[:4]}", f, save=True)
        return JsonResponse({"ok": True, "url": lettre.signature.url})


class LettreWordView(LoginRequiredMixin, View):
    def get(self, request, pk):
        lettre = lettre_de(request, pk)
        ctx = contexte_lettre(lettre)
        reponse = HttpResponse(docx_simple.lettre_docx(lettre, ctx),
                               content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        nom = slugify(f"lettre-{lettre.profil.utilisateur.get_full_name() or lettre.profil.utilisateur.username}-{lettre.entreprise or lettre.poste_vise}")
        reponse["Content-Disposition"] = f'attachment; filename="{nom[:110]}.docx"'
        return reponse


# =============================================================================
# 16. IMPORTER ET CORRIGER UN CV  (dépôt → audit et corrections → parcours rempli, CV corrigé)
#      GET/POST cv/importer/                dépôt d'un CV (PDF, Word, photo, texte) ou relecture d'un CV EasyCareer
#      GET      cv/import/<pk>/             rapport : note, corrections une à une, données extraites
#      POST     cv/import/<pk>/appliquer/   importe la sélection dans le parcours (+ CV corrigé) ou corrige le CV relu
#      GET      cv/<pk>/word/               le CV au format Word
# =============================================================================

def _import_de(request, pk):
    return get_object_or_404(ImportCV.objects.select_related("cv_source", "cv_cree"), pk=pk, profil__utilisateur=request.user)


class CVImporterView(EspaceUtilisateur):
    template_name = "import/depot.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        profil = _profil_de(self.request)
        ctx.update(ia=candidature_ia.ia_disponible(), cvs=profil.cvs.select_related("modele").order_by("-est_principal", "-date_modification"),
                   recents=profil.imports_cv.order_by("-date_creation")[:6],
                   cv_choisi=int(self.request.GET["cv"]) if self.request.GET.get("cv", "").isdigit() else None)
        return ctx

    def post(self, request, *args, **kwargs):
        profil = _profil_de(request)
        cv = profil.cvs.filter(pk=request.POST.get("cv")).first() if str(request.POST.get("cv", "")).isdigit() else None
        try:
            lu = ({"texte": import_cv.texte_de_cv(cv), "piece": None, "nom": cv.titre_interne} if cv
                  else import_cv.lire_cv(request.FILES.get("fichier"), request.POST.get("texte", "")))
        except import_cv.CVIllisible as e:
            return JsonResponse({"ok": False, "erreur": str(e)}, status=400)
        if candidature_ia.ia_disponible() and not _consommer_assistant(request.user):
            return _quota_epuise()
        score, resultat = import_cv.analyser(lu, extraire=cv is None)
        imp = ImportCV.objects.create(profil=profil, cv_source=cv, nom_fichier=(lu.get("nom") or "Texte collé")[:200],
                                      texte=resultat.get("texte", lu.get("texte", ""))[:60000], score=score, resultat=resultat)
        notifier.envoyer(request.user, f"Relecture prête : {score}/100", f"{len(resultat.get('corrections', []))} correction(s) proposée(s) pour {imp.nom_fichier}.",
                         reverse("cv-import", args=[imp.pk]))
        return JsonResponse({"ok": True, "url": reverse("cv-import", args=[imp.pk])})


class CVImportView(EspaceUtilisateur):
    template_name = "import/rapport.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        imp = _import_de(self.request, self.kwargs["pk"])
        r = imp.resultat or {}
        x = r.get("extraction") or {}
        criteres = [{"cle": k, "libelle": lib, "poids": p, **(r.get("criteres", {}).get(k) or {"score": 0, "commentaire": ""})}
                    for k, lib, p in import_cv.CRITERES]
        corrections = [{**c, "i": i, "type_libelle": import_cv.TYPES_CORRECTION.get(c.get("type"), "Correction")}
                       for i, c in enumerate(r.get("corrections", []))]
        presents = import_cv.deja_presents(imp.profil, x)
        mois = lambda v: (v[:7] if re.match(r"^\d{4}-\d{2}", v or "") else (f"{v[:4]}-01" if re.match(r"^\d{4}", v or "") else ""))
        affiche = {k: [{**e, "i": i, "debut_mois": mois(e.get("debut")), "fin_mois": mois(e.get("fin")), "present": i in presents.get(k, [])}
                       for i, e in enumerate(x.get(k, []) or [])]
                   for k in ("experiences", "formations", "competences", "langues", "certifications", "projets", "benevolat")}
        nb_elements = sum(len(x.get(k, []) or []) for k in ("experiences", "formations", "competences", "langues", "certifications", "projets", "benevolat"))
        ctx.update(imp=imp, r=r, x=x, criteres=criteres, corrections=corrections, presents=presents, nb_elements=nb_elements,
                   par_gravite={g: sum(1 for c in corrections if c.get("gravite") == g) for g in ("haute", "moyenne", "basse")},
                   niveau="bon" if imp.score >= 75 else "moyen" if imp.score >= 50 else "faible",
                   modeles=modeles_avec_score(), ia=candidature_ia.ia_disponible(),
                   el=affiche, interets=list(enumerate(x.get("centres_interet", []) or [])),
                   niveaux_langue=import_cv.NIVEAUX_LANGUE, types_correction=import_cv.TYPES_CORRECTION)
        return ctx


class CVImportAppliquerView(LoginRequiredMixin, View):
    def post(self, request, pk):
        imp = _import_de(request, pk)
        d = _json_requete(request)
        indices = [int(i) for i in d.get("corrections", []) if str(i).isdigit()]
        if imp.cv_source_id:
            n = import_cv.corriger_cv(imp, imp.cv_source, indices)
            return JsonResponse({"ok": True, "message": f"{n} correction{'s' if n > 1 else ''} appliquée{'s' if n > 1 else ''} à votre CV.",
                                 "cv": reverse("editeur-cv", args=[imp.cv_source_id])})
        modele = ModeleCV.objects.filter(pk=d.get("modele"), actif=True).first() if str(d.get("modele", "")).isdigit() else None
        bilan, cv = import_cv.importer(imp, {"corrections": indices, "identite": bool(d.get("identite")),
                                             "remplacer_identite": bool(d.get("remplacer_identite")), "elements": d.get("elements") or {},
                                             "interets": [int(i) for i in d.get("interets", []) if str(i).isdigit()],
                                             "creer_cv": bool(d.get("creer_cv")), "modele": modele})
        if cv:
            preparer_sections(cv)
        total = sum(bilan["ajoutes"].values())
        return JsonResponse({"ok": True, "bilan": bilan, "message": f"{total} élément{'s' if total > 1 else ''} ajouté{'s' if total > 1 else ''} à votre parcours.",
                             "cv": reverse("editeur-cv", args=[cv.pk]) if cv else "", "profil": reverse("profil")})


class CVWordView(LoginRequiredMixin, View):
    def get(self, request, pk):
        cv = cv_de(request, pk)
        reponse = HttpResponse(docx_simple.cv_docx(cv), content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        u = cv.profil.utilisateur
        reponse["Content-Disposition"] = f'attachment; filename="{slugify("cv-" + (u.get_full_name() or u.username))[:100]}.docx"'
        return reponse

# =============================================================================
# 17. TABLEAU DE BORD : ACTIONS RÉELLES  (dupliquer, supprimer, partager un CV, notifications)
#      POST cv/<pk>/dupliquer/   ·   POST cv/<pk>/supprimer/   ·   POST cv/<pk>/partage/
#      GET  cv/p/<lien>/         CV en lecture seule, pour qui a le lien
#      POST notifications/lues/
# =============================================================================

class CVDupliquerView(LoginRequiredMixin, View):
    @transaction.atomic
    def post(self, request, pk):
        source = cv_de(request, pk)
        liens = list(source.liens_experiences.all()) + list(source.liens_projets.all())
        m2m = {nom: list(getattr(source, nom).all()) for nom in ("formations", "competences", "certifications")}
        sections = list(source.sections.all()) if hasattr(source, "sections") else []
        copie = source
        copie.pk = None
        copie._state.adding = True
        copie.titre_interne = f"{source.titre_interne or 'CV'} (copie)"[:150]
        copie.est_principal = False
        copie.lien_public = None
        copie.est_public = False
        copie.fichier_pdf = ""
        copie.save()
        for lien in liens:
            retenues = list(lien.realisations_retenues.all())
            lien.pk = None
            lien._state.adding = True
            lien.cv = copie
            lien.save()
            if retenues:
                lien.realisations_retenues.set(retenues)
        for nom, objets in m2m.items():
            if objets:
                getattr(copie, nom).set(objets)
        for s in sections:
            s.pk = None
            s._state.adding = True
            s.cv = copie
            s.save()
        if not sections:
            preparer_sections(copie)
        return JsonResponse({"ok": True, "url": reverse("editeur-cv", args=[copie.pk]), "message": "Copie créée"})


class CVSupprimerView(LoginRequiredMixin, View):
    def post(self, request, pk):
        cv = cv_de(request, pk)
        titre = cv.titre_interne or "CV"
        if cv.fichier_pdf:
            cv.fichier_pdf.delete(save=False)
        cv.delete()
        return JsonResponse({"ok": True, "message": f"« {titre} » supprimé"})


class CVPartageView(LoginRequiredMixin, View):
    """Crée (ou coupe) le lien public en lecture seule. Le lien est imprévisible."""

    def post(self, request, pk):
        cv = cv_de(request, pk)
        if _json_requete(request).get("couper"):
            cv.est_public = False
            cv.save(update_fields=["est_public"])
            return JsonResponse({"ok": True, "message": "Lien de partage désactivé"})
        if not cv.lien_public:
            base = slugify(cv.profil.utilisateur.get_full_name() or cv.profil.utilisateur.username)[:30] or "cv"
            cv.lien_public = f"{base}-{get_random_string(8).lower()}"
        cv.est_public = True
        cv.save(update_fields=["lien_public", "est_public"])
        return JsonResponse({"ok": True, "url": request.build_absolute_uri(reverse("cv-public", args=[cv.lien_public])),
                             "message": "Lien copié : il ouvre une version en lecture seule"})


class CVPublicView(TemplateView):
    """Lecture seule, sans connexion, pour qui possède le lien (jamais indexé par les moteurs)."""

    def dispatch(self, request, *args, **kwargs):
        self.cv = get_object_or_404(CV.objects.select_related("modele", "profil__utilisateur"),
                                    lien_public=kwargs["lien"], est_public=True)
        reponse = super().dispatch(request, *args, **kwargs)
        reponse["X-Robots-Tag"] = "noindex, nofollow"
        return reponse

    def get_template_names(self):
        m = self.cv.modele
        return [n for n in (m.template, f"cv/modeles/{m.slug}.html", "cv/modeles/classique.html") if n]

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(cv=self.cv, profil=self.cv.profil, modele=self.cv.modele, lecture_seule=True)
        ctx.update(contexte_rendu(self.cv.modele, self.cv))
        return ctx


class NotificationsLuesView(LoginRequiredMixin, View):
    def post(self, request):
        Notification.objects.filter(utilisateur=request.user, lue=False).update(lue=True)
        return JsonResponse({"ok": True})


# =============================================================================
# 18. PREMIUM ET PAIEMENTS MOBILE MONEY  (paiements.py)
#      GET  premium/                         formules et avantages
#      POST premium/payer/                   crée le paiement → page du prestataire
#      GET  premium/retour/?ref=…            retour du client : statut vérifié auprès du prestataire
#      POST premium/notification/            appel du prestataire (statut toujours revérifié)
#      GET  premium/recu/<ref>/              reçu imprimable (PDF : ?pdf=1)
#      GET/POST premium/simulation/<ref>/    développement uniquement (DEBUG)
# =============================================================================

class PremiumView(EspaceUtilisateur):
    template_name = "premium/tarifs.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(formules=paiements.FORMULES, devise=paiements.DEVISE, avantages=paiements.AVANTAGES,
                   abonnement=paiements.abonnement_actif(self.request.user), quota_gratuit=ASSISTANT_QUOTA_MOIS,
                   simulation=paiements.fournisseur().nom == "simulation")
        return ctx


class PaiementCommencerView(LoginRequiredMixin, View):
    def post(self, request):
        d = _json_requete(request) if request.content_type == "application/json" else request.POST
        cle = d.get("formule")
        f = paiements.FORMULES.get(cle)
        if not f:
            return JsonResponse({"ok": False, "erreur": "Choisissez une formule."}, status=400)
        if not conformite.a_consenti(request.user, "cgu") and not d.get("cgu"):
            return JsonResponse({"ok": False, "erreur": "Acceptez les conditions d'utilisation pour continuer."}, status=400)
        if d.get("cgu"):
            conformite.enregistrer(request, "cgu")
        prestataire = paiements.fournisseur()
        u = request.user
        p = Paiement.objects.create(utilisateur=u, email=u.email, nom_client=u.get_full_name() or u.username,
                                    formule=cle, libelle=f["libelle"], montant=int(f["prix"]), devise=paiements.DEVISE,
                                    jours=int(f["jours"]), fournisseur=prestataire.nom, reference=paiements.nouvelle_reference())
        try:
            url = prestataire.initier(p, request)
        except paiements.PaiementImpossible as e:
            paiements.marquer(p, Paiement.Statut.ECHOUE, {"erreur": str(e)})
            return JsonResponse({"ok": False, "erreur": str(e)}, status=502)
        return JsonResponse({"ok": True, "url": url})


class PaiementRetourView(EspaceUtilisateur):
    template_name = "premium/retour.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        p = get_object_or_404(Paiement, reference=self.request.GET.get("ref", ""), utilisateur=self.request.user)
        try:
            p = paiements.verifier_et_appliquer(p)
        except paiements.PaiementImpossible as e:
            ctx["erreur_verif"] = str(e)
        ctx.update(paiement=p, abonnement=paiements.abonnement_actif(self.request.user))
        ctx.update(contexte_espace(self.request))         # barre latérale à jour (Premium)
        return ctx


@method_decorator(csrf_exempt, name="dispatch")
class PaiementNotificationView(View):
    """Le prestataire prévient ; on ne le croit pas sur parole : le statut est redemandé."""

    def get(self, request):
        return HttpResponse("OK")                                       # test de disponibilité

    def post(self, request):
        ref = request.POST.get("cpm_trans_id") or request.POST.get("transaction_id") or _json_requete(request).get("transaction_id", "")
        p = Paiement.objects.filter(reference=str(ref)[:40]).first()
        if p:
            try:
                paiements.verifier_et_appliquer(p)
            except paiements.PaiementImpossible:
                return HttpResponse("RETRY", status=503)               # le prestataire réessaiera
        return HttpResponse("OK")


class PaiementRecuView(LoginRequiredMixin, TemplateView):
    template_name = "premium/recu.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        p = get_object_or_404(Paiement, reference=kwargs["ref"], utilisateur=self.request.user, statut=Paiement.Statut.REUSSI)
        ctx.update(paiement=p, abonnement=getattr(p, "abonnement", None),
                   vendeur=getattr(settings, "EASYCAREER_SOCIETE", {"nom": "EasyCareer", "adresse": "", "contact": "contact@easycareer.cm", "niu": ""}))
        return ctx

    def render_to_response(self, context, **kwargs):
        if self.request.GET.get("pdf"):
            html = render_to_string(self.template_name, context, request=self.request)
            pdf = pdf_html(self.request, html)
            r = HttpResponse(pdf, content_type="application/pdf")
            r["Content-Disposition"] = f'attachment; filename="recu-{context["paiement"].reference}.pdf"'
            return r
        return super().render_to_response(context, **kwargs)


class PaiementSimulationView(LoginRequiredMixin, TemplateView):
    template_name = "premium/simulation.html"

    def dispatch(self, request, *args, **kwargs):
        if not settings.DEBUG:
            raise Http404
        self.paiement = get_object_or_404(Paiement, reference=kwargs["ref"], utilisateur=request.user, fournisseur="simulation")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), "paiement": self.paiement}

    def post(self, request, ref):
        self.paiement.donnees = {**(self.paiement.donnees or {}), "simulation": "ok" if request.POST.get("issue") == "ok" else "ko"}
        self.paiement.save(update_fields=["donnees"])
        return redirect(reverse("paiement-retour") + f"?ref={ref}")


# =============================================================================
# 19. COMPTE, CONFIDENTIALITÉ ET TEXTES LÉGAUX  (conformite.py)
#      GET  parametres/                      compte, abonnement, confidentialité
#      POST parametres/compte/               nom et prénom
#      POST parametres/email/                envoie un lien de confirmation à la nouvelle adresse
#      GET  parametres/email/<jeton>/        confirme la nouvelle adresse
#      GET  parametres/export/               toutes mes données (zip : JSON + fichiers)
#      POST parametres/supprimer/            supprime le compte et les fichiers
#      POST consentement/                    accorder ou retirer un consentement (cgu, ia)
#      GET  conditions/  ·  confidentialite/  pages publiques
# =============================================================================

class ParametresView(EspaceUtilisateur):
    template_name = "compte/parametres.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        u = self.request.user
        ctx.update(abonnement=paiements.abonnement_actif(u),
                   paiements_liste=Paiement.objects.filter(utilisateur=u).order_by("-date_creation")[:20],
                   consent_ia=conformite.a_consenti(u, "ia"), consent_cgu=conformite.a_consenti(u, "cgu"),
                   historique_consentements=Consentement.objects.filter(utilisateur=u).order_by("-date")[:10],
                   ia=candidature_ia.ia_disponible(), message=self.request.GET.get("message", ""))
        return ctx


class ParametresCompteView(LoginRequiredMixin, View):
    def post(self, request):
        d = _json_requete(request)
        u = request.user
        u.first_name = str(d.get("first_name", u.first_name)).strip()[:150]
        u.last_name = str(d.get("last_name", u.last_name)).strip()[:150]
        u.save(update_fields=["first_name", "last_name"])
        return JsonResponse({"ok": True, "message": "Vos informations sont enregistrées"})


SEL_EMAIL = "easycareer-changement-email"


class ParametresEmailView(LoginRequiredMixin, View):
    def post(self, request):
        nouvelle = str(_json_requete(request).get("email", "")).strip().lower()
        try:
            validate_email(nouvelle)
        except ValidationError:
            return JsonResponse({"ok": False, "erreur": "Cette adresse e-mail n'est pas valide."}, status=400)
        Utilisateur = get_user_model()
        if Utilisateur.objects.filter(email__iexact=nouvelle).exclude(pk=request.user.pk).exists():
            return JsonResponse({"ok": False, "erreur": "Cette adresse est déjà utilisée par un autre compte."}, status=400)
        jeton = signing.dumps({"u": request.user.pk, "e": nouvelle}, salt=SEL_EMAIL)
        lien = request.build_absolute_uri(reverse("parametres-email-confirmer", args=[jeton]))
        try:
            send_mail("Confirmez votre nouvelle adresse EasyCareer",
                      f"Bonjour,\n\nPour utiliser {nouvelle} sur EasyCareer, ouvrez ce lien dans l'heure :\n{lien}\n\n"
                      "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message : rien ne changera.\n\nL'équipe EasyCareer",
                      None, [nouvelle])
        except Exception:
            return JsonResponse({"ok": False, "erreur": "L'e-mail n'a pas pu partir. Réessayez plus tard."}, status=502)
        return JsonResponse({"ok": True, "message": f"Un lien de confirmation a été envoyé à {nouvelle}. Il est valable une heure."})


class ParametresEmailConfirmerView(LoginRequiredMixin, View):
    def get(self, request, jeton):
        try:
            d = signing.loads(jeton, salt=SEL_EMAIL, max_age=3600)
        except signing.BadSignature:
            return redirect(reverse("parametres") + "?message=" + quote("Lien expiré ou invalide : refaites la demande."))
        if d.get("u") != request.user.pk:
            return redirect(reverse("parametres") + "?message=" + quote("Ce lien a été demandé depuis un autre compte."))
        u = request.user
        ancienne = u.email
        u.email = d["e"]
        champs = ["email"]
        if u.username == ancienne:                     # comptes dont l'identifiant est l'e-mail
            u.username = d["e"][:150]
            champs.append("username")
        u.save(update_fields=champs)
        notifier.envoyer(u, "Adresse e-mail modifiée", f"Vous vous connectez désormais avec {u.email}.")
        return redirect(reverse("parametres") + "?message=" + quote("Votre nouvelle adresse est confirmée."))


def _donnees_utilisateur(user):
    """Tous les objets liés au compte : profil et ses rubriques (deux niveaux), et les objets rattachés
    directement à l'utilisateur. Générique : suit vos modèles sans liste à tenir à jour."""
    vus, objets = set(), []

    def ajouter(obj):
        cle = (obj._meta.label, obj.pk)
        if cle in vus:
            return False
        vus.add(cle)
        objets.append(obj)
        return True

    def enfants(obj):
        for rel in obj._meta.related_objects:
            if rel.related_model._meta.app_label != obj._meta.app_label or rel.many_to_many:
                continue
            nom = rel.get_accessor_name()
            try:
                cible = getattr(obj, nom)
            except Exception:
                continue
            if rel.one_to_one:
                yield cible
            else:
                yield from cible.all()

    from collections import deque
    file = deque()
    for rel in user._meta.related_objects:
        if rel.related_model._meta.app_label in ("auth", "admin", "sessions", "contenttypes"):
            continue
        try:
            cible = getattr(user, rel.get_accessor_name())
        except Exception:
            continue
        for o in ([cible] if rel.one_to_one else cible.all()):
            if ajouter(o):
                file.append((o, 1))
    while file:                                    # en largeur : chaque objet est exploré au plus court chemin
        obj, niveau = file.popleft()
        if niveau >= 4:
            continue
        for e in enfants(obj):
            if ajouter(e):
                file.append((e, niveau + 1))
    return objets


class ParametresExportView(LoginRequiredMixin, View):
    def get(self, request):
        import io, zipfile
        from django.core import serializers
        u = request.user
        objets = _donnees_utilisateur(u)
        tampon = io.BytesIO()
        with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
            compte = {"identifiant": u.username, "email": u.email, "prenom": u.first_name, "nom": u.last_name,
                      "inscrit_le": u.date_joined.isoformat(), "derniere_connexion": u.last_login.isoformat() if u.last_login else None}
            z.writestr("compte.json", json.dumps(compte, ensure_ascii=False, indent=2))
            z.writestr("donnees.json", serializers.serialize("json", objets, indent=2, ensure_ascii=False))
            for o in objets:
                for champ in o._meta.fields:
                    if isinstance(champ, models.FileField):
                        f = getattr(o, champ.name)
                        if f and f.name:
                            try:
                                with f.open("rb") as fichier:
                                    z.writestr("fichiers/" + f.name, fichier.read())
                            except (OSError, ValueError):
                                pass
            z.writestr("LISEZMOI.txt", "Export de vos données EasyCareer.\n\ncompte.json : votre compte.\n"
                                        "donnees.json : profil, parcours, CV, lettres, candidatures, paiements, consentements.\n"
                                        "fichiers/ : photos, signatures, documents déposés.\n")
        r = HttpResponse(tampon.getvalue(), content_type="application/zip")
        r["Content-Disposition"] = f'attachment; filename="easycareer-mes-donnees-{timezone.localdate():%Y%m%d}.zip"'
        return r


class ParametresSupprimerView(LoginRequiredMixin, View):
    def post(self, request):
        if str(_json_requete(request).get("confirmation", "")).strip().upper() != "SUPPRIMER":
            return JsonResponse({"ok": False, "erreur": "Écrivez SUPPRIMER pour confirmer."}, status=400)
        u = request.user
        for o in _donnees_utilisateur(u):
            for champ in o._meta.fields:
                if isinstance(champ, models.FileField):
                    f = getattr(o, champ.name)
                    if f and f.name:
                        try:
                            f.delete(save=False)
                        except OSError:
                            pass
        logout(request)
        u.delete()                                     # les paiements restent, sans lien vers le compte
        return JsonResponse({"ok": True, "url": "/"})


class ConsentementView(LoginRequiredMixin, View):
    def post(self, request):
        d = _json_requete(request)
        type_ = d.get("type")
        if type_ not in ("cgu", "ia"):
            return JsonResponse({"ok": False, "erreur": "Consentement inconnu."}, status=400)
        conformite.enregistrer(request, type_, accepte=bool(d.get("accepte", True)))
        return JsonResponse({"ok": True})


class PageLegaleView(TemplateView):
    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), "societe": getattr(settings, "EASYCAREER_SOCIETE", {}),
                "versions": conformite.VERSIONS, "quota_gratuit": ASSISTANT_QUOTA_MOIS}

# =============================================================================
# 20. ATELIER DU CV  (atelier_cv.py)
#      GET  cv/<pk>/image/      première page en PNG (WhatsApp)
#      GET  cv/<pk>/robot/      texte lu par les logiciels de tri + constats + poids du PDF
#      POST profil/photo/       photo retouchée dans l'éditeur (JPEG ou PNG, 3 Mo au plus)
#      L'aperçu accepte ?essai_taille=9.5&essai_densite=compacte (sans rien enregistrer) pour « Ajuster à une page »
# =============================================================================

class CVImageView(LoginRequiredMixin, View):
    def get(self, request, pk):
        cv = cv_de(request, pk)
        try:
            png = image_du_cv(request, cv)
        except Exception:
            journal.exception("Image du CV impossible")
            return JsonResponse({"ok": False, "erreur": "L'image n'a pas pu être produite (Chromium indisponible). Téléchargez le PDF."}, status=503)
        r = HttpResponse(png, content_type="image/png")
        r["Content-Disposition"] = f'attachment; filename="{nom_du_fichier(cv).rsplit(".", 1)[0]}.png"'
        return r


class CVRobotView(LoginRequiredMixin, View):
    def get(self, request, pk):
        cv = cv_de(request, pk)
        try:
            octets = pdf_du_cv(request, cv)
            pages, texte = texte_lu_par_les_robots(octets)
        except Exception:
            journal.exception("Lecture robot impossible")
            return JsonResponse({"ok": False, "erreur": "Le PDF n'a pas pu être analysé. Réessayez dans un instant."}, status=503)
        r = atelier_cv.analyse_robot(texte, cv, pages)
        return JsonResponse({"ok": True, "texte": texte, "poids_ko": round(len(octets) / 1024), **r})


class PhotoProfilView(LoginRequiredMixin, View):
    TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}

    def post(self, request):
        f = request.FILES.get("photo")
        if not f or f.content_type not in self.TYPES or f.size > 3 * 1024 * 1024:
            return JsonResponse({"ok": False, "erreur": "Image JPEG ou PNG de 3 Mo au plus."}, status=400)
        profil = _profil_de(request)
        ancienne = profil.photo.name if profil.photo else ""
        profil.photo.save(f"photo-{profil.pk}-{get_random_string(6).lower()}.{self.TYPES[f.content_type]}", f, save=True)
        if ancienne and ancienne != profil.photo.name:
            try:
                profil.photo.storage.delete(ancienne)
            except OSError:
                pass
        return JsonResponse({"ok": True, "url": profil.photo.url})
