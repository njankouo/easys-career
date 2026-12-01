# Dans career_app/models.py, classe Portfolio, juste après « date_publication » :

    options = models.JSONField("options d'affichage", default=dict, blank=True,
                               help_text="WhatsApp, e-mail, téléphone, disponibilité, code QR.")

# Puis :  python3.14 manage.py makemigrations career_app && python3.14 manage.py migrate
