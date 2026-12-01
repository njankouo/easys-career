"""E-mails automatiques d'EasyCareer : bienvenue, CV prêt, Premium bientôt terminé, Premium terminé.

    envoyer(genre, utilisateur, cle="", **contexte)  → True si l'e-mail est parti (jamais deux fois le même)

- Chaque e-mail existe en HTML (templates/emails/<genre>.html) et en texte (templates/emails/<genre>.txt).
- Un e-mail n'est envoyé qu'une fois par (utilisateur, genre, clé) : la table CourrielEnvoye le retient.
- L'utilisateur peut se désinscrire des e-mails non indispensables par le lien en bas de chaque message.
- Une erreur d'envoi ne casse jamais l'action en cours (inscription, téléchargement…).

Déclencheurs :
    bienvenue          à la création d'un compte (signal post_save sur l'utilisateur)
    cv_pret            au premier téléchargement PDF d'un CV (appelé par pdf_cv.pdf_du_cv)
    premium_bientot    3 jours avant la fin de l'abonnement   } commande quotidienne :
    premium_termine    le jour où l'abonnement se termine     } python manage.py envoyer_courriels

Réglages (settings.py) :
    DEFAULT_FROM_EMAIL = "EasyCareer <bonjour@easycareer.cm>"
    SITE_URL = "https://easycareer.cm"           # pour les liens absolus des e-mails
    EMAIL_BACKEND / EMAIL_HOST / EMAIL_PORT / EMAIL_HOST_USER / EMAIL_HOST_PASSWORD / EMAIL_USE_TLS
"""
import logging
import threading

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import signing
from django.core.mail import EmailMultiAlternatives
from django.db import IntegrityError, transaction
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.template.loader import render_to_string
from django.urls import NoReverseMatch, reverse

journal = logging.getLogger(__name__)

# Genres indispensables : envoyés même après une désinscription (ils concernent l'abonnement payé)
ESSENTIELS = {"premium_bientot", "premium_termine"}
SUJETS = {
    "bienvenue": "Bienvenue sur EasyCareer, {prenom}",
    "cv_pret": "Votre CV « {titre} » est prêt",
    "premium_bientot": "Votre Premium se termine le {fin}",
    "premium_termine": "Votre Premium est terminé",
}
SEL = "easycareer.courriels"


def site():
    return (getattr(settings, "SITE_URL", "") or "http://127.0.0.1:8000").rstrip("/")


def lien(nom, *args):
    try:
        return site() + reverse(nom, args=args)
    except NoReverseMatch:
        return site() + "/"


def jeton_desinscription(utilisateur):
    return signing.dumps({"u": utilisateur.pk}, salt=SEL)


def est_desinscrit(utilisateur):
    from .models import CourrielEnvoye
    return CourrielEnvoye.objects.filter(utilisateur=utilisateur, genre="desinscription").exists()


def envoyer(genre, utilisateur, cle="", **contexte):
    """Envoie l'e-mail « genre » une seule fois pour cette clé. Renvoie True s'il est parti."""
    from .models import CourrielEnvoye
    if not utilisateur or not getattr(utilisateur, "email", "") or not utilisateur.is_active:
        return False
    if genre not in ESSENTIELS and est_desinscrit(utilisateur):
        return False
    try:
        with transaction.atomic():
            trace = CourrielEnvoye.objects.create(utilisateur=utilisateur, genre=genre, cle=str(cle)[:80])
    except IntegrityError:
        return False                                            # déjà envoyé
    prenom = utilisateur.first_name or utilisateur.get_full_name() or utilisateur.username
    ctx = {"prenom": prenom, "utilisateur": utilisateur, "site": site(),
           "lien_espace": lien("espace-utilisateur"), "lien_premium": lien("premium"),
           "lien_desinscription": site() + reverse("courriels-desinscription", args=[jeton_desinscription(utilisateur)]),
           "essentiel": genre in ESSENTIELS, **contexte}
    try:
        sujet = SUJETS.get(genre, "EasyCareer").format(**{k: v for k, v in ctx.items() if isinstance(v, str)})
        texte = render_to_string(f"emails/{genre}.txt", ctx)
        html = render_to_string(f"emails/{genre}.html", ctx)
        message = EmailMultiAlternatives(sujet, texte, None, [utilisateur.email],
                                         headers={"List-Unsubscribe": f"<{ctx['lien_desinscription']}>"})
        message.attach_alternative(html, "text/html")
        message.send()
        return True
    except Exception:
        journal.exception("E-mail « %s » non envoyé à l'utilisateur %s", genre, utilisateur.pk)
        trace.delete()                                          # on réessaiera la prochaine fois
        return False


def envoyer_plus_tard(genre, utilisateur, cle="", **contexte):
    """Après la transaction, dans un fil à part : l'utilisateur n'attend jamais le serveur d'e-mail."""
    def lancer():
        threading.Thread(target=envoyer, args=(genre, utilisateur, cle), kwargs=contexte, daemon=True).start()
    transaction.on_commit(lancer)


# -----------------------------------------------------------------------------
# Déclencheurs
# -----------------------------------------------------------------------------
@receiver(post_save, sender=get_user_model(), dispatch_uid="easycareer_courriel_bienvenue")
def _bienvenue(sender, instance, created, raw=False, **kwargs):
    if created and not raw and instance.email:
        envoyer_plus_tard("bienvenue", instance, cle="1",
                          lien_cv=lien("editeur-cv-principal"), lien_import=lien("cv-importer"),
                          lien_lettre=lien("lettre-nouvelle"))


def cv_telecharge(cv):
    """À appeler après un téléchargement PDF réussi : le premier déclenche l'e-mail « CV prêt »."""
    try:
        u = cv.profil.utilisateur
        envoyer_plus_tard("cv_pret", u, cle=f"cv-{cv.pk}", titre=cv.titre_interne or "Mon CV",
                          lien_cv=lien("editeur-cv", cv.pk), lien_partage=lien("cv-partage", cv.pk),
                          lien_lettre=lien("lettre-nouvelle") + f"?cv={cv.pk}", lien_portfolio=lien("portfolio-gestion"))
    except Exception:
        journal.exception("E-mail « CV prêt » non préparé")


def abonnements_a_prevenir(maintenant=None):
    """(genre, abonnement) à envoyer aujourd'hui. Utilisé par la commande quotidienne."""
    from datetime import timedelta
    from django.utils import timezone
    from .models import Abonnement
    maintenant = maintenant or timezone.now()
    a_faire = []
    # Se termine dans les 3 jours, sans autre abonnement qui prend le relais
    for ab in Abonnement.objects.filter(fin__gt=maintenant, fin__lte=maintenant + timedelta(days=3)).select_related("utilisateur"):
        if not Abonnement.objects.filter(utilisateur=ab.utilisateur, fin__gt=ab.fin).exists():
            a_faire.append(("premium_bientot", ab))
    # Terminé depuis moins de 2 jours, non renouvelé
    for ab in Abonnement.objects.filter(fin__lte=maintenant, fin__gt=maintenant - timedelta(days=2)).select_related("utilisateur"):
        if not Abonnement.objects.filter(utilisateur=ab.utilisateur, fin__gt=maintenant).exists():
            a_faire.append(("premium_termine", ab))
    return a_faire


def envoyer_rappels_premium():
    from django.utils import timezone
    mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
    envoyes = 0
    for genre, ab in abonnements_a_prevenir():
        fin = timezone.localtime(ab.fin)
        jour = "1er" if fin.day == 1 else str(fin.day)
        envoyes += envoyer(genre, ab.utilisateur, cle=f"abonnement-{ab.pk}", fin=f"{jour} {mois[fin.month - 1]}", formule=ab.formule)
    return envoyes
