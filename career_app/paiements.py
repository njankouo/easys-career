"""
Premium et paiements Mobile Money.

    FORMULES                      les offres (prix et durées réglables dans settings.PREMIUM_FORMULES)
    est_premium(user)             abonnement en cours ?
    abonnement_actif(user)        l'abonnement qui fait foi (ou None)
    fournisseur()                 le prestataire configuré : CinetPay, ou la simulation en développement
    activer(paiement)             paiement réussi → période Premium (sans double activation)

Prestataire : CinetPay (MTN Mobile Money, Orange Money, Wave, Moov, cartes ; XAF et XOF).
Les clés restent dans l'environnement :
    export CINETPAY_API_KEY=...      export CINETPAY_SITE_ID=...
Un autre prestataire (NotchPay, Campay, Flutterwave) s'ajoute en écrivant une classe
avec les deux mêmes méthodes, initier() et verifier().

Règle de sécurité : on ne croit jamais la notification reçue. Le statut est toujours redemandé
au prestataire, et le montant payé doit être celui de la formule.
"""
import json
import os
import secrets
import urllib.error
import urllib.request
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

FORMULES = getattr(settings, "PREMIUM_FORMULES", {
    "semaine": {"libelle": "Premium 7 jours", "prix": 500, "jours": 7,
                "aide": "Pour une candidature urgente."},
    "mois": {"libelle": "Premium 1 mois", "prix": 1500, "jours": 30,
             "aide": "Le temps d'une recherche active.", "conseillee": True},
    "trimestre": {"libelle": "Premium 3 mois", "prix": 3500, "jours": 90,
                  "aide": "Le plus avantageux, pour voir venir."},
})
DEVISE = getattr(settings, "PREMIUM_DEVISE", "XAF")
AVANTAGES = getattr(settings, "PREMIUM_AVANTAGES", [
    "L'assistant IA sans compte à rebours mensuel (usage raisonnable)",
    "Relectures de CV et de lettres autant que nécessaire",
    "Un CV et une lettre adaptés à chaque offre, pour toutes vos candidatures",
])


class PaiementImpossible(Exception):
    pass


# ---------------------------------------------------------------------------
# Abonnement
# ---------------------------------------------------------------------------
def abonnement_actif(user):
    if not getattr(user, "is_authenticated", False):
        return None
    from .models import Abonnement
    return Abonnement.objects.filter(utilisateur=user, fin__gt=timezone.now()).order_by("-fin").first()


def est_premium(user):
    return bool(getattr(user, "est_premium", False)) or abonnement_actif(user) is not None


def nouvelle_reference():
    return f"EC{timezone.now():%y%m%d}{secrets.token_hex(5).upper()}"


@transaction.atomic
def activer(paiement, donnees=None, moyen=""):
    """Idempotent : un paiement déjà validé n'ajoute jamais une seconde période."""
    from .models import Abonnement, Paiement
    p = Paiement.objects.select_for_update().get(pk=paiement.pk)
    if p.statut == Paiement.Statut.REUSSI:
        return p, False
    p.statut = Paiement.Statut.REUSSI
    p.date_validation = timezone.now()
    p.moyen = moyen or p.moyen
    if donnees:
        p.donnees = {**(p.donnees or {}), "verification": donnees}
    p.save()
    if p.utilisateur_id:
        dernier = Abonnement.objects.filter(utilisateur_id=p.utilisateur_id, fin__gt=timezone.now()).order_by("-fin").first()
        debut = dernier.fin if dernier else timezone.now()
        Abonnement.objects.create(utilisateur_id=p.utilisateur_id, formule=p.formule, debut=debut,
                                  fin=debut + timedelta(days=p.jours), paiement=p)
    return p, True


def marquer(paiement, statut, donnees=None):
    from .models import Paiement
    if paiement.statut == Paiement.Statut.REUSSI:
        return paiement
    paiement.statut = statut
    if donnees:
        paiement.donnees = {**(paiement.donnees or {}), "verification": donnees}
    paiement.save(update_fields=["statut", "donnees"])
    return paiement


# ---------------------------------------------------------------------------
# Prestataires
# ---------------------------------------------------------------------------
def _poster_json(url, corps, delai=25):
    req = urllib.request.Request(url, data=json.dumps(corps).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=delai) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode() or "{}")
        except ValueError:
            return {"code": str(e.code), "message": e.reason}
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        raise PaiementImpossible(f"Le service de paiement ne répond pas ({e}). Réessayez dans un instant.")


class CinetPay:
    nom = "cinetpay"
    URL_INIT = "https://api-checkout.cinetpay.com/v2/payment"
    URL_VERIF = "https://api-checkout.cinetpay.com/v2/payment/check"

    def __init__(self):
        self.apikey = os.environ.get("CINETPAY_API_KEY") or getattr(settings, "CINETPAY_API_KEY", "")
        self.site_id = os.environ.get("CINETPAY_SITE_ID") or getattr(settings, "CINETPAY_SITE_ID", "")

    @property
    def pret(self):
        return bool(self.apikey and self.site_id)

    def initier(self, paiement, request):
        u = paiement.utilisateur
        retour = request.build_absolute_uri(reverse("paiement-retour") + f"?ref={paiement.reference}")
        corps = {
            "apikey": self.apikey, "site_id": self.site_id, "transaction_id": paiement.reference,
            "amount": paiement.montant, "currency": paiement.devise,
            "description": f"EasyCareer {paiement.libelle}".replace("_", " "),
            "notify_url": request.build_absolute_uri(reverse("paiement-notification")),
            "return_url": retour, "channels": getattr(settings, "CINETPAY_CANAUX", "ALL"), "lang": "FR",
            "metadata": paiement.reference,
            "customer_id": str(u.pk) if u else "", "customer_name": (u.last_name or u.username)[:50] if u else "",
            "customer_surname": (u.first_name or u.username)[:50] if u else "", "customer_email": paiement.email,
        }
        r = _poster_json(self.URL_INIT, corps)
        paiement.donnees = {**(paiement.donnees or {}), "initialisation": r}
        paiement.save(update_fields=["donnees"])
        url = (r.get("data") or {}).get("payment_url")
        if str(r.get("code")) != "201" or not url:
            raise PaiementImpossible(f"Paiement refusé par CinetPay : {r.get('description') or r.get('message') or 'erreur inconnue'}.")
        return url

    def verifier(self, paiement):
        """Renvoie (statut, moyen, données brutes)."""
        r = _poster_json(self.URL_VERIF, {"apikey": self.apikey, "site_id": self.site_id, "transaction_id": paiement.reference})
        d = r.get("data") or {}
        statut = d.get("status", "")
        if str(r.get("code")) == "00" and statut == "ACCEPTED":
            try:
                paye = int(float(d.get("amount", 0)))
            except (TypeError, ValueError):
                paye = 0
            if paye < paiement.montant or (d.get("currency") and d["currency"] != paiement.devise):
                return "echoue", "", {**r, "alerte": "montant ou devise différents de la formule"}
            return "reussi", d.get("payment_method", ""), r
        if statut in ("REFUSED",) or str(r.get("code")) in ("600", "627"):
            return ("annule" if str(r.get("code")) == "627" else "echoue"), d.get("payment_method", ""), r
        return "en_attente", "", r


class Simulation:
    """Développement uniquement (DEBUG) : une page locale joue le rôle du prestataire."""
    nom = "simulation"
    pret = True

    def initier(self, paiement, request):
        return reverse("paiement-simulation", args=[paiement.reference])

    def verifier(self, paiement):
        choix = (paiement.donnees or {}).get("simulation")
        return ({"ok": "reussi", "ko": "echoue"}.get(choix, "en_attente"), "Simulation", {"simulation": choix})


def fournisseur():
    choix = getattr(settings, "PAIEMENT_FOURNISSEUR", "")
    cp = CinetPay()
    if choix == "cinetpay" or (not choix and cp.pret):
        return cp
    if settings.DEBUG:
        return Simulation()
    return cp                                   # en production sans clés : erreur claire à l'initialisation


def verifier_et_appliquer(paiement):
    """Demande le statut au prestataire et met la base à jour. Renvoie le paiement à jour."""
    from .models import Paiement
    if paiement.statut != Paiement.Statut.EN_ATTENTE:
        return paiement
    f = CinetPay() if paiement.fournisseur == "cinetpay" else Simulation()
    if paiement.fournisseur == "simulation" and not settings.DEBUG:
        return paiement
    statut, moyen, brut = f.verifier(paiement)
    if statut == "reussi":
        paiement, nouveau = activer(paiement, brut, moyen)
        if nouveau and paiement.utilisateur_id:
            from . import notifier
            notifier.envoyer(paiement.utilisateur, "Premium activé", f"{paiement.libelle} : merci pour votre confiance.",
                             reverse("parametres") + "#abonnement")
        return paiement
    if statut in ("echoue", "annule"):
        return marquer(paiement, statut, brut)
    return paiement
