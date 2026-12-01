# À coller à la fin de career_app/models.py (après ImportCV), puis :
#     python3.14 manage.py makemigrations career_app
#     python3.14 manage.py migrate
from django.conf import settings as _settings


class Notification(models.Model):
    """Message affiché dans la cloche du tableau de bord."""
    utilisateur = models.ForeignKey(_settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications_ec")
    titre = models.CharField("titre", max_length=150)
    texte = models.CharField("texte", max_length=300, blank=True)
    url = models.CharField("lien", max_length=300, blank=True)
    lue = models.BooleanField("lue", default=False)
    date_creation = models.DateTimeField("créée le", auto_now_add=True)

    class Meta:
        verbose_name = "notification"
        ordering = ["-date_creation"]

    def __str__(self):
        return self.titre


class UsageAssistant(models.Model):
    """Compteur mensuel des propositions de l'assistant (durable, contrairement au cache)."""
    utilisateur = models.ForeignKey(_settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="usages_assistant")
    mois = models.CharField("mois", max_length=7)                 # « 2026-12 »
    compte = models.PositiveIntegerField("propositions utilisées", default=0)

    class Meta:
        verbose_name = "usage de l'assistant"
        verbose_name_plural = "usages de l'assistant"
        constraints = [models.UniqueConstraint(fields=["utilisateur", "mois"], name="usage_unique_par_mois")]

    def __str__(self):
        return f"{self.utilisateur} – {self.mois} : {self.compte}"


class Paiement(models.Model):
    """Paiement Mobile Money ou carte. Conservé même si le compte est supprimé (comptabilité)."""
    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente"
        REUSSI = "reussi", "Réussi"
        ECHOUE = "echoue", "Échoué"
        ANNULE = "annule", "Annulé"

    utilisateur = models.ForeignKey(_settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="paiements_ec")
    email = models.EmailField("e-mail du client", blank=True)
    nom_client = models.CharField("nom du client", max_length=150, blank=True)
    formule = models.CharField("formule", max_length=30)
    libelle = models.CharField("libellé", max_length=120)
    montant = models.PositiveIntegerField("montant")
    devise = models.CharField("devise", max_length=3, default="XAF")
    jours = models.PositiveSmallIntegerField("durée en jours", default=30)
    fournisseur = models.CharField("prestataire", max_length=30)
    reference = models.CharField("référence", max_length=40, unique=True)
    statut = models.CharField("statut", max_length=12, choices=Statut.choices, default=Statut.EN_ATTENTE)
    moyen = models.CharField("moyen de paiement", max_length=40, blank=True)
    donnees = models.JSONField("réponses du prestataire", default=dict, blank=True)
    date_creation = models.DateTimeField("créé le", auto_now_add=True)
    date_validation = models.DateTimeField("validé le", null=True, blank=True)

    class Meta:
        verbose_name = "paiement"
        ordering = ["-date_creation"]

    def __str__(self):
        return f"{self.reference} – {self.montant} {self.devise} ({self.get_statut_display()})"


class Abonnement(models.Model):
    """Période Premium. Plusieurs abonnements se suivent : le plus tardif fait foi."""
    utilisateur = models.ForeignKey(_settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="abonnements_ec")
    formule = models.CharField("formule", max_length=30)
    debut = models.DateTimeField("début")
    fin = models.DateTimeField("fin")
    paiement = models.OneToOneField(Paiement, on_delete=models.SET_NULL, null=True, blank=True, related_name="abonnement")
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "abonnement Premium"
        verbose_name_plural = "abonnements Premium"
        ordering = ["-fin"]

    def __str__(self):
        return f"{self.utilisateur} : {self.formule} jusqu'au {self.fin:%d/%m/%Y}"


class Consentement(models.Model):
    """Trace des accords donnés ou retirés (CGU, traitement par l'IA). Le plus récent fait foi."""
    class Type(models.TextChoices):
        CGU = "cgu", "Conditions d'utilisation et confidentialité"
        IA = "ia", "Traitement de mes documents par l'assistant IA"

    utilisateur = models.ForeignKey(_settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="consentements_ec")
    type = models.CharField("objet", max_length=10, choices=Type.choices)
    version = models.CharField("version du texte", max_length=20)
    accepte = models.BooleanField("accepté", default=True)
    adresse_ip = models.GenericIPAddressField("adresse IP", null=True, blank=True)
    date = models.DateTimeField("date", auto_now_add=True)

    class Meta:
        verbose_name = "consentement"
        ordering = ["-date"]

    def __str__(self):
        return f"{self.utilisateur} – {self.get_type_display()} : {'oui' if self.accepte else 'retiré'}"
