# =============================================================================
# À AJOUTER À LA FIN DE career_app/models.py  (après ThemePortfolio)
# =============================================================================

class ThemeLettre(Horodatage):
    """Mise en page de lettre de motivation conçue dans le studio, puis publiée pour les utilisateurs.

    Le gabarit HTML remplit la page A4 ; la plateforme fournit l'enveloppe (format, polices, couleurs).
    Par défaut, la lettre reprend la couleur et les polices du CV assorti.
    """

    class Statut(models.TextChoices):
        BROUILLON = "brouillon", "Brouillon"
        PUBLIE = "publie", "Publié"
        RETIRE = "retire", "Retiré"

    nom = models.CharField("nom", max_length=80)
    slug = models.SlugField("identifiant", max_length=80, unique=True)
    description = models.CharField("description", max_length=250, blank=True)
    usage = models.CharField("conseillé pour", max_length=150, blank=True,
                             help_text="Ex. : candidatures en ONG, banque, premier emploi…")

    html = models.TextField("gabarit HTML (brouillon)", blank=True)
    css = models.TextField("feuille de style (brouillon)", blank=True)
    reglages = models.JSONField("réglages (brouillon)", default=dict, blank=True)

    html_publie = models.TextField("gabarit HTML publié", blank=True)
    css_publie = models.TextField("feuille de style publiée", blank=True)
    reglages_publies = models.JSONField("réglages publiés", default=dict, blank=True)
    version = models.PositiveIntegerField("version publiée", default=0)
    date_publication = models.DateTimeField("publié le", null=True, blank=True)

    statut = models.CharField("statut", max_length=10, choices=Statut.choices, default=Statut.BROUILLON)
    vignette = models.ImageField("vignette", upload_to="lettres/themes/", blank=True)
    est_premium = models.BooleanField("réservé aux comptes Premium", default=False)
    ordre = models.PositiveIntegerField("ordre dans la galerie", default=0)
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                               related_name="+", verbose_name="auteur")

    class Meta:
        verbose_name = "modèle de mise en page de lettre"
        verbose_name_plural = "modèles de mise en page de lettre"
        ordering = ["ordre", "nom"]

    @property
    def a_des_modifications(self):
        return (self.html, self.css, self.reglages) != (self.html_publie, self.css_publie, self.reglages_publies)

    def __str__(self):
        return f"{self.nom} (v{self.version})"


class VersionThemeLettre(models.Model):
    theme = models.ForeignKey(ThemeLettre, on_delete=models.CASCADE, related_name="versions", verbose_name="modèle")
    numero = models.PositiveIntegerField("numéro")
    html = models.TextField(blank=True)
    css = models.TextField(blank=True)
    reglages = models.JSONField(default=dict, blank=True)
    note = models.CharField("note de version", max_length=200, blank=True)
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    date = models.DateTimeField("date", auto_now_add=True)

    class Meta:
        verbose_name = "version de mise en page de lettre"
        verbose_name_plural = "versions de mise en page de lettre"
        ordering = ["theme", "-numero"]
        constraints = [models.UniqueConstraint(fields=["theme", "numero"], name="version_theme_lettre_unique")]

    def __str__(self):
        return f"{self.theme.nom} v{self.numero}"


# -----------------------------------------------------------------------------
# ET dans la classe LettreMotivation (après le champ « cv ») :
# -----------------------------------------------------------------------------
#    mise_en_page = models.ForeignKey(
#        "ThemeLettre", on_delete=models.SET_NULL, null=True, blank=True,
#        related_name="lettres", verbose_name="mise en page",
#        help_text="Vide : mise en page assortie au CV.",
#    )
#
# puis :  python3.14 manage.py makemigrations career_app && python3.14 manage.py migrate
