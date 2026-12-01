# =============================================================================
# À AJOUTER À LA FIN DE career_app/models.py
# puis :  python3.14 manage.py makemigrations career_app && python3.14 manage.py migrate
# =============================================================================


class ThemePortfolio(Horodatage):
    """Thème de portfolio conçu par l'administrateur dans le studio, puis publié pour les utilisateurs.

    Le thème est un gabarit Django (HTML), une feuille de style et un script facultatif. La page est
    enveloppée par la plateforme (balises de partage, référencement, bouton Partager, mesure d'audience) :
    le thème ne s'occupe que du contenu de <body>. Il reçoit le profil de chaque utilisateur et s'y adapte.

    On modifie toujours le brouillon (html, css, js, reglages) ; « Publier » le recopie dans les champs
    *_publie, que voient les utilisateurs. Chaque publication est gardée dans VersionThemePortfolio.
    """

    class Statut(models.TextChoices):
        BROUILLON = "brouillon", "Brouillon"
        PUBLIE = "publie", "Publié"
        RETIRE = "retire", "Retiré"

    nom = models.CharField("nom", max_length=80)
    slug = models.SlugField("identifiant", max_length=80, unique=True)
    secteur = models.CharField("secteur", max_length=120, blank=True,
                               help_text="Ex. : Couture et confection. Affiché aux utilisateurs.")
    mots_cles = models.CharField("mots-clés", max_length=300, blank=True,
                                 help_text="Pour recommander le thème : couture, styliste, mode, tailleur…")
    description = models.CharField("description", max_length=250, blank=True)
    famille = models.CharField("famille de départ", max_length=20, default="dossier",
                               help_text="Structure par défaut si le thème n'a pas de HTML propre.")

    # Brouillon (édité dans le studio)
    html = models.TextField("gabarit HTML (brouillon)", blank=True)
    css = models.TextField("feuille de style (brouillon)", blank=True)
    js = models.TextField("script (brouillon)", blank=True)
    reglages = models.JSONField("réglages (brouillon)", default=dict, blank=True,
                                help_text="Palettes, polices, couleurs de fond, style d'icônes, vocabulaire, ordre.")

    # Version publiée (vue par les utilisateurs)
    html_publie = models.TextField("gabarit HTML publié", blank=True)
    css_publie = models.TextField("feuille de style publiée", blank=True)
    js_publie = models.TextField("script publié", blank=True)
    reglages_publies = models.JSONField("réglages publiés", default=dict, blank=True)
    version = models.PositiveIntegerField("version publiée", default=0)
    date_publication = models.DateTimeField("publié le", null=True, blank=True)

    statut = models.CharField("statut", max_length=10, choices=Statut.choices, default=Statut.BROUILLON)
    vignette = models.ImageField("vignette", upload_to="portfolios/themes/", blank=True)
    est_premium = models.BooleanField("réservé aux comptes Premium", default=False)
    ordre = models.PositiveIntegerField("ordre dans la galerie", default=0)
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                               related_name="+", verbose_name="auteur")

    class Meta:
        verbose_name = "thème de portfolio"
        verbose_name_plural = "thèmes de portfolio"
        ordering = ["ordre", "nom"]

    @property
    def a_des_modifications(self):
        return (self.html, self.css, self.js, self.reglages) != (
            self.html_publie, self.css_publie, self.js_publie, self.reglages_publies)

    def __str__(self):
        return f"{self.nom} (v{self.version})"


class VersionThemePortfolio(models.Model):
    """Chaque publication d'un thème, pour pouvoir revenir en arrière."""

    theme = models.ForeignKey(ThemePortfolio, on_delete=models.CASCADE, related_name="versions",
                              verbose_name="thème")
    numero = models.PositiveIntegerField("numéro")
    html = models.TextField(blank=True)
    css = models.TextField(blank=True)
    js = models.TextField(blank=True)
    reglages = models.JSONField(default=dict, blank=True)
    note = models.CharField("note de version", max_length=200, blank=True)
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                               related_name="+")
    date = models.DateTimeField("date", auto_now_add=True)

    class Meta:
        verbose_name = "version de thème"
        verbose_name_plural = "versions de thème"
        ordering = ["theme", "-numero"]
        constraints = [models.UniqueConstraint(fields=["theme", "numero"], name="version_theme_unique")]

    def __str__(self):
        return f"{self.theme.nom} v{self.numero}"


class MediaPortfolio(models.Model):
    """Photo ou vidéo du portfolio : vidéo de présentation, galerie, ou média d'un projet."""

    class Emplacement(models.TextChoices):
        PRESENTATION = "presentation", "Vidéo de présentation"
        GALERIE = "galerie", "Galerie"
        PROJET = "projet", "Projet"

    class Genre(models.TextChoices):
        PHOTO = "photo", "Photo"
        VIDEO = "video", "Vidéo"

    portfolio = models.ForeignKey("Portfolio", on_delete=models.CASCADE, related_name="medias",
                                  verbose_name="portfolio")
    projet = models.ForeignKey("Projet", on_delete=models.CASCADE, null=True, blank=True,
                               related_name="medias", verbose_name="projet")
    emplacement = models.CharField("emplacement", max_length=12, choices=Emplacement.choices,
                                   default=Emplacement.GALERIE)
    genre = models.CharField("type", max_length=6, choices=Genre.choices, default=Genre.PHOTO)
    fichier = models.FileField("fichier", upload_to="portfolios/medias/", blank=True)
    lien = models.URLField("lien (YouTube, Vimeo, Facebook, TikTok…)", blank=True)
    miniature = models.ImageField("miniature", upload_to="portfolios/medias/miniatures/", blank=True)
    titre = models.CharField("titre", max_length=150, blank=True)
    legende = models.CharField("légende", max_length=300, blank=True)
    duree = models.PositiveIntegerField("durée (secondes)", null=True, blank=True)
    ordre = models.PositiveIntegerField("ordre", default=0)
    date_creation = models.DateTimeField("ajouté le", auto_now_add=True)

    class Meta:
        verbose_name = "photo ou vidéo"
        verbose_name_plural = "photos et vidéos"
        ordering = ["emplacement", "ordre", "pk"]

    def clean(self):
        if not self.fichier and not self.lien:
            raise ValidationError("Ajoutez un fichier ou un lien.")
        if self.projet_id and self.portfolio_id and self.projet.profil_id != self.portfolio.profil_id:
            raise ValidationError({"projet": "Ce projet n'appartient pas à ce portfolio."})

    def __str__(self):
        return self.titre or (self.fichier.name if self.fichier else self.lien)
