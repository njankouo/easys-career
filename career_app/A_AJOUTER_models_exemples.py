# =============================================================================
# À AJOUTER À LA FIN DE career_app/models.py
# puis : python3.14 manage.py makemigrations career_app && python3.14 manage.py migrate
#        python3.14 manage.py charger_exemples        (8 pages de départ, en brouillon)
# =============================================================================

class PageExemple(Horodatage):
    """Page publique pour Google : « Exemple de CV de comptable au Cameroun », « Lettre pour un concours »…

    Rédigée et publiée par l'équipe depuis l'admin Django. Le document d'exemple est du vrai texte
    (lisible par Google), suivi de conseils, d'une FAQ et d'un bouton pour créer le sien.
    """

    class Genre(models.TextChoices):
        CV = "cv", "Exemple de CV"
        LETTRE = "lettre", "Exemple de lettre de motivation"

    genre = models.CharField("type", max_length=10, choices=Genre.choices, default=Genre.CV)
    titre = models.CharField("titre (H1)", max_length=120, help_text="Ex. : Exemple de CV de comptable au Cameroun")
    slug = models.SlugField("adresse", max_length=120, unique=True, help_text="Ex. : comptable-cameroun")
    metier = models.CharField("métier ou situation", max_length=80, help_text="Ex. : Comptable, Concours de l'ENAM, Stage")
    pays = models.CharField("pays", max_length=60, blank=True, help_text="Vide : page valable partout")
    secteur = models.CharField("secteur", max_length=60, blank=True)
    meta_description = models.CharField("description pour Google", max_length=160,
                                        help_text="160 caractères au plus : ce qui s'affiche sous le titre dans Google.")
    introduction = models.TextField("introduction", help_text="2 ou 3 phrases : à qui s'adresse l'exemple, ce qu'il montre.")
    exemple = models.JSONField("document d'exemple", default=dict, blank=True, help_text=(
        "CV : {\"nom\", \"titre\", \"resume\", \"experiences\": [{\"poste\", \"structure\", \"lieu\", \"periode\", \"points\": []}], "
        "\"formations\": [{\"diplome\", \"etablissement\", \"annee\"}], \"competences\": [], \"langues\": []}. "
        "Lettre : {\"objet\", \"destinataire\", \"paragraphes\": [], \"politesse\"}."))
    conseils = models.JSONField("conseils", default=list, blank=True, help_text="[{\"titre\": \"…\", \"texte\": \"…\"}]")
    faq = models.JSONField("questions fréquentes", default=list, blank=True, help_text="[{\"q\": \"…\", \"r\": \"…\"}]")
    modele_cv = models.ForeignKey("ModeleCV", on_delete=models.SET_NULL, null=True, blank=True, related_name="pages_exemples",
                                  verbose_name="modèle de CV proposé")
    theme_lettre = models.ForeignKey("ThemeLettre", on_delete=models.SET_NULL, null=True, blank=True, related_name="pages_exemples",
                                     verbose_name="mise en page de lettre proposée")
    publie = models.BooleanField("publiée", default=False)
    date_publication = models.DateTimeField("publiée le", null=True, blank=True)
    vues = models.PositiveIntegerField("vues", default=0, editable=False)
    ordre = models.PositiveIntegerField("ordre", default=0)

    class Meta:
        verbose_name = "page d'exemple (Google)"
        verbose_name_plural = "pages d'exemples (Google)"
        ordering = ["genre", "ordre", "metier"]

    def __str__(self):
        return self.titre

    def save(self, *args, **kwargs):
        from django.utils import timezone
        if self.publie and not self.date_publication:
            self.date_publication = timezone.now()
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        from django.urls import reverse
        return reverse("exemple", args=[self.genre, self.slug])
