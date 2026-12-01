"""Rappels quotidiens par e-mail : Premium bientôt terminé, Premium terminé.

À lancer une fois par jour, par exemple à 9 h :
    crontab -e   →   0 9 * * * cd /chemin/careerprojet && python3.14 manage.py envoyer_courriels
Avec --essai, affiche ce qui partirait sans rien envoyer.
"""
from django.core.management.base import BaseCommand

from ... import courriels


class Command(BaseCommand):
    help = "Envoie les e-mails de rappel Premium du jour (une seule fois par abonnement)."

    def add_arguments(self, parser):
        parser.add_argument("--essai", action="store_true", help="Affiche les envois prévus sans rien envoyer.")

    def handle(self, *args, **opts):
        if opts["essai"]:
            for genre, ab in courriels.abonnements_a_prevenir():
                self.stdout.write(f"{genre:16} {ab.utilisateur.email or '(sans e-mail)'}  fin : {ab.fin:%d/%m/%Y}")
            return
        n = courriels.envoyer_rappels_premium()
        self.stdout.write(self.style.SUCCESS(f"{n} e-mail(s) envoyé(s)."))
