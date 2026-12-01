# =============================================================================
# À AJOUTER À LA FIN DE career_app/models.py
# puis : python3.14 manage.py makemigrations career_app && python3.14 manage.py migrate
# =============================================================================

class CourrielEnvoye(models.Model):
    """Trace des e-mails automatiques : chacun ne part qu'une fois par (utilisateur, genre, clé).
    Le genre « desinscription » enregistre qu'un utilisateur ne veut plus les e-mails non indispensables."""

    utilisateur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="courriels_envoyes")
    genre = models.CharField("genre", max_length=40)
    cle = models.CharField("clé", max_length=80, blank=True)
    date = models.DateTimeField("envoyé le", auto_now_add=True)

    class Meta:
        verbose_name = "e-mail automatique envoyé"
        verbose_name_plural = "e-mails automatiques envoyés"
        ordering = ["-date"]
        constraints = [models.UniqueConstraint(fields=["utilisateur", "genre", "cle"], name="courriel_unique")]

    def __str__(self):
        return f"{self.genre} → {self.utilisateur}"
