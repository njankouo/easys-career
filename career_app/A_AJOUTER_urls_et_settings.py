# ---------------------------------------------------------------- urls.py
# Ajoutez ContenuExempleView et AssistantIAView à l'import depuis .views, puis dans urlpatterns :
path("cv/<int:pk>/exemple/", ContenuExempleView.as_view(), name="cv-exemple"),
path("cv/<int:pk>/assistant/", AssistantIAView.as_view(), name="cv-assistant"),

# ---------------------------------------------------------------- settings.py
# Clé de l'API Claude : à mettre dans une variable d'environnement, jamais dans le code versionné.
import os
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
ASSISTANT_IA_MODELE = "claude-haiku-5-5"   # rapide et économique pour ces textes courts
ASSISTANT_IA_QUOTA = 10                    # propositions gratuites par mois et par utilisateur

# ---------------------------------------------------------------- terminal
# pip install anthropic
# python manage.py makemigrations && python manage.py migrate
