"""
Crée (ou met à jour) un modèle de CV pour chaque gabarit du studio.

    python manage.py creer_modeles              # crée les modèles manquants (visibles)
    python manage.py creer_modeles --masques    # crée-les masqués, à publier depuis le studio
    python manage.py creer_modeles --maj        # réécrit aussi la structure des modèles déjà créés

Un modèle existant est reconnu par son identifiant (slug « g-<clé du gabarit> ») :
relancer la commande ne crée jamais de doublon.
"""
from django.core.management.base import BaseCommand

from ...models import ModeleCV
from ...structure_cv import champs_depuis_structure, evaluer_structure, gabarits

TEMPLATE_MOTEUR = "cv/modeles/flexible.html"
PREMIUM = {"executif", "magazine", "creatif", "cartes"}     # à ajuster selon votre offre


class Command(BaseCommand):
    help = "Crée un modèle de CV pour chaque gabarit du studio."

    def add_arguments(self, parser):
        parser.add_argument("--masques", action="store_true", help="créer les modèles sans les rendre visibles")
        parser.add_argument("--maj", action="store_true", help="mettre aussi à jour les modèles existants")

    def handle(self, *args, **opts):
        styles = {v for v, _ in ModeleCV.Style.choices}
        crees = maj = 0
        for ordre, (cle, g) in enumerate(gabarits().items(), start=100):
            st = g["structure"]
            style = g["style"] if g["style"] in styles else next(iter(styles))
            if style == "ats" and evaluer_structure(st, "ats")["bloquant"]:
                style = "moderne" if "moderne" in styles else style
            modele = ModeleCV.objects.filter(slug=f"g-{cle}").first()
            if modele and not opts["maj"]:
                continue
            nouveau = modele is None
            modele = modele or ModeleCV(slug=f"g-{cle}", ordre=ordre, actif=not opts["masques"],
                                        est_premium=cle in PREMIUM)
            modele.nom = g["nom"]
            modele.description = g["description"]
            modele.style = style
            modele.template = TEMPLATE_MOTEUR
            modele.options = {"structure": st}
            for champ, valeur in champs_depuis_structure(st).items():
                setattr(modele, champ, valeur)
            modele.save()
            crees += nouveau
            maj += not nouveau
        self.stdout.write(self.style.SUCCESS(f"{crees} modèle(s) créé(s), {maj} mis à jour."))
