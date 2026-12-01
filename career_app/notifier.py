"""Notifications du tableau de bord (la cloche)."""
from django.utils import timezone


def envoyer(utilisateur, titre, texte="", url=""):
    """Crée une notification. Ne casse jamais l'action en cours si la table n'existe pas encore."""
    try:
        from .models import Notification
        return Notification.objects.create(utilisateur=utilisateur, titre=titre[:150], texte=texte[:300], url=url[:300])
    except Exception:
        return None


def pour(utilisateur, nombre=8):
    """Les dernières notifications, au format attendu par espace.html."""
    from .models import Notification
    from .views import _quand          # import tardif : views importe ce module
    try:
        liste = list(Notification.objects.filter(utilisateur=utilisateur)[:nombre])
    except Exception:
        return [], 0
    non_lues = sum(1 for n in liste if not n.lue)
    return [{"titre": n.titre, "texte": n.texte, "url": n.url or "#", "lue": n.lue, "quand": _quand(n.date_creation)} for n in liste], non_lues
