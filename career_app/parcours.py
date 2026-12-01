"""
Rubriques du parcours : ajout, modification et suppression depuis la page Profil.

Chaque rubrique (expérience, formation, compétence, langue, certification, projet,
bénévolat, distinction, publication, centre d'intérêt, référence) est décrite une
seule fois dans RUBRIQUES. Les vues génériques (views.py, section 11) et le tiroir
de saisie (templates/profil/_tiroir_rubrique.html) s'en servent pour tout le reste.

Ajouter une rubrique = ajouter une entrée dans RUBRIQUES. Rien d'autre.
"""
import datetime as dt

from django import forms
from django.db.models import Max
from django.utils.text import slugify

from .models import (Benevolat, CentreInteret, Certification, Competence, Distinction, Experience, Formation,
                     Langue, Projet, Publication, Realisation, Reference)


# ---------------------------------------------------------------------------
# Champs et widgets communs
# ---------------------------------------------------------------------------
class ChampMois(forms.DateField):
    """Mois et année (« 2024-03 »), enregistré au 1er du mois. Accepte aussi une date complète."""

    widget = forms.DateInput(attrs={"type": "month", "placeholder": "AAAA-MM"}, format="%Y-%m")

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("input_formats", ["%Y-%m", "%Y-%m-%d", "%m/%Y", "%d/%m/%Y"])
        super().__init__(*args, **kwargs)

    def to_python(self, value):
        valeur = super().to_python(value)
        return valeur.replace(day=1) if isinstance(valeur, dt.date) else valeur


class ChampDate(forms.DateField):
    widget = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


def _textarea(lignes=4, aide=""):
    return forms.Textarea(attrs={"rows": lignes, "placeholder": aide})


# ---------------------------------------------------------------------------
# Formulaire de base : rattache l'élément au profil, gère l'ordre et les doublons
# ---------------------------------------------------------------------------
class FormRubrique(forms.ModelForm):
    rubrique = None          # renseigné par formulaire_pour()

    def __init__(self, *args, profil=None, **kwargs):
        self.profil = profil
        super().__init__(*args, **kwargs)
        for nom, champ in self.fields.items():
            if isinstance(champ, forms.ModelMultipleChoiceField):          # compétences du profil seulement
                champ.queryset = profil.competences.order_by("nom")
                champ.label_from_instance = lambda o: o.nom
                champ.widget = forms.CheckboxSelectMultiple()
                champ.widget.choices = champ.choices
            elif isinstance(champ, forms.ChoiceField) and champ.choices and list(champ.choices)[0][0] in ("", None):
                champ.choices = [("", "Choisir…")] + list(champ.choices)[1:]
            if nom in self.rubrique.get("mois", ()):
                self.fields[nom] = ChampMois(label=champ.label, required=champ.required, help_text=champ.help_text)
            elif isinstance(champ, forms.DateField):
                self.fields[nom] = ChampDate(label=champ.label, required=champ.required, help_text=champ.help_text)
        for champ in self.fields.values():
            if isinstance(champ.widget, forms.Textarea):
                champ.widget.attrs.setdefault("rows", 4)
                champ.widget.attrs["rows"] = min(int(champ.widget.attrs["rows"]), 5)
        for nom, texte in self.rubrique.get("exemples", {}).items():
            if nom in self.fields:
                self.fields[nom].widget.attrs.setdefault("placeholder", texte)

    def clean(self):
        donnees = super().clean()
        unique = self.rubrique.get("unique")
        if unique and donnees.get(unique):
            doublon = self._meta.model.objects.filter(profil=self.profil, **{f"{unique}__iexact": donnees[unique]})
            if self.instance.pk:
                doublon = doublon.exclude(pk=self.instance.pk)
            if doublon.exists():
                self.add_error(unique, "Cet élément est déjà dans votre profil.")
        if donnees.get("en_cours") and "date_fin" in self.fields:
            donnees["date_fin"] = None                                     # « en cours » l'emporte sur la date de fin
        return donnees

    def _post_clean(self):
        self.instance.profil = self.profil                                 # avant la validation du modèle
        super()._post_clean()

    def save(self, commit=True):
        objet = super().save(commit=False)
        objet.profil = self.profil
        if not objet.pk and hasattr(objet, "ordre"):                       # nouvel élément : en dernier
            dernier = self._meta.model.objects.filter(profil=self.profil).aggregate(m=Max("ordre"))["m"]
            objet.ordre = (dernier or 0) + 1
        if isinstance(objet, Projet) and not objet.slug:
            base, n = slugify(objet.nom)[:140] or "projet", 2
            objet.slug = base
            while Projet.objects.filter(profil=self.profil, slug=objet.slug).exclude(pk=objet.pk).exists():
                objet.slug, n = f"{base}-{n}", n + 1
        if commit:
            objet.save()
            self.save_m2m()
            self.apres_enregistrement(objet)
        return objet

    def apres_enregistrement(self, objet):
        pass


class FormExperience(FormRubrique):
    """Expérience + ses réalisations chiffrées, saisies une par ligne."""

    realisations = forms.CharField(
        label="Réalisations", required=False,
        help_text="Une par ligne, avec un chiffre si possible : « 1 200 dossiers numérisés en 3 mois ».",
        widget=_textarea(4, "Temps de saisie réduit de 40 %\n25 enquêteurs formés"))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["realisations"].initial = "\n".join(
                self.instance.realisations.order_by("ordre").values_list("texte", flat=True))

    def apres_enregistrement(self, objet):
        lignes = [l.strip(" -•\t")[:250] for l in self.cleaned_data.get("realisations", "").splitlines()]
        objet.realisations.all().delete()
        for i, texte in enumerate(l for l in lignes if l):
            Realisation.objects.create(experience=objet, texte=texte, ordre=i)


# ---------------------------------------------------------------------------
# Les rubriques
#   champs   : dans l'ordre d'affichage
#   demi     : champs affichés sur une demi-largeur (deux par ligne)
#   mois     : dates saisies en mois et année
#   unique   : champ qui ne doit pas se répéter dans le profil
#   titre / sous_titre : comment résumer un élément dans les listes
# ---------------------------------------------------------------------------
RUBRIQUES = {
    "experience": {
        "modele": Experience, "form": FormExperience, "accord": "une",
        "libelle": "expérience", "pluriel": "Expériences", "relation": "experiences",
        "champs": ["poste", "entreprise", "type_contrat", "lieu", "date_debut", "date_fin", "en_cours",
                   "missions", "secteur", "site_entreprise", "competences_utilisees"],
        "demi": ["type_contrat", "lieu", "date_debut", "date_fin", "secteur", "site_entreprise"],
        "mois": ["date_debut", "date_fin"],
        "exemples": {"poste": "Ex. : Chargée de suivi-évaluation", "entreprise": "Ex. : ONG Santé Plus",
                     "lieu": "Ex. : Bertoua", "missions": "Ce que vous faisiez au quotidien, une mission par ligne.",
                     "secteur": "Ex. : Humanitaire"},
        "titre": "poste", "sous_titre": "entreprise", "ordre": ("ordre", "-date_debut"),
    },
    "formation": {
        "modele": Formation, "accord": "une", "libelle": "formation", "pluriel": "Formations", "relation": "formations",
        "champs": ["diplome", "etablissement", "domaine", "lieu", "date_debut", "date_fin", "en_cours",
                   "mention", "description"],
        "demi": ["domaine", "lieu", "date_debut", "date_fin", "mention"],
        "mois": ["date_debut", "date_fin"],
        "exemples": {"diplome": "Ex. : Master en statistique appliquée", "etablissement": "Ex. : Université de Yaoundé II",
                     "domaine": "Ex. : Statistique", "mention": "Ex. : Bien"},
        "titre": "diplome", "sous_titre": "etablissement", "ordre": ("ordre", "-date_debut"),
    },
    "competence": {
        "modele": Competence, "accord": "une", "libelle": "compétence", "pluriel": "Compétences", "relation": "competences",
        "champs": ["nom", "categorie", "niveau", "annees_pratique"],
        "demi": ["categorie", "niveau"], "unique": "nom",
        "exemples": {"nom": "Ex. : KoboToolbox, gestion de projet, Excel"},
        "titre": "nom", "sous_titre": "get_niveau_display", "ordre": ("ordre", "-niveau"),
    },
    "langue": {
        "modele": Langue, "accord": "une", "libelle": "langue", "pluriel": "Langues", "relation": "langues",
        "champs": ["nom", "niveau"], "demi": ["nom", "niveau"], "unique": "nom",
        "exemples": {"nom": "Ex. : Anglais"},
        "titre": "nom", "sous_titre": "get_niveau_display", "ordre": ("ordre",),
    },
    "certification": {
        "modele": Certification, "accord": "une", "libelle": "certification", "pluriel": "Certifications",
        "relation": "certifications",
        "champs": ["intitule", "organisme", "date_obtention", "date_expiration", "identifiant", "lien_verification"],
        "demi": ["date_obtention", "date_expiration", "identifiant", "lien_verification"],
        "exemples": {"intitule": "Ex. : PMP, Kobo Toolbox avancé", "organisme": "Ex. : PMI, Kobo"},
        "titre": "intitule", "sous_titre": "organisme", "ordre": ("-date_obtention",),
    },
    "projet": {
        "modele": Projet, "accord": "un", "libelle": "projet", "pluriel": "Projets", "relation": "projets",
        "champs": ["nom", "role", "client", "description", "date_debut", "date_fin", "resultats",
                   "lien_demo", "lien_code", "competences_utilisees", "est_publie"],
        "demi": ["role", "client", "date_debut", "date_fin", "lien_demo", "lien_code"],
        "mois": ["date_debut", "date_fin"],
        "exemples": {"nom": "Ex. : Tableau de bord de suivi des indicateurs", "role": "Ex. : Conceptrice",
                     "resultats": "Ce que le projet a changé, chiffres à l'appui."},
        "titre": "nom", "sous_titre": "role", "ordre": ("ordre", "-date_debut"),
    },
    "benevolat": {
        "modele": Benevolat, "accord": "un", "libelle": "engagement bénévole", "pluriel": "Bénévolat",
        "relation": "benevolats",
        "champs": ["role", "organisation", "cause", "date_debut", "date_fin", "en_cours", "description"],
        "demi": ["date_debut", "date_fin"], "mois": ["date_debut", "date_fin"],
        "exemples": {"role": "Ex. : Trésorière", "organisation": "Ex. : Club de lecture du campus", "cause": "Ex. : Éducation"},
        "titre": "role", "sous_titre": "organisation", "ordre": ("ordre", "-date_debut"),
    },
    "distinction": {
        "modele": Distinction, "accord": "une", "libelle": "distinction", "pluriel": "Distinctions",
        "relation": "distinctions",
        "champs": ["titre", "decernee_par", "date", "description"], "demi": ["decernee_par", "date"],
        "exemples": {"titre": "Ex. : Prix du meilleur mémoire", "decernee_par": "Ex. : Université de Douala"},
        "titre": "titre", "sous_titre": "decernee_par", "ordre": ("ordre", "-date"),
    },
    "publication": {
        "modele": Publication, "accord": "une", "libelle": "publication", "pluriel": "Publications",
        "relation": "publications",
        "champs": ["titre", "type", "editeur", "date", "lien", "resume"], "demi": ["type", "date", "editeur", "lien"],
        "exemples": {"titre": "Ex. : Évaluation finale du projet WASH", "editeur": "Ex. : UNICEF Cameroun"},
        "titre": "titre", "sous_titre": "editeur", "ordre": ("ordre", "-date"),
    },
    "centre_interet": {
        "modele": CentreInteret, "accord": "un", "libelle": "centre d'intérêt", "pluriel": "Centres d'intérêt",
        "relation": "centres_interet", "champs": ["nom"],
        "exemples": {"nom": "Ex. : Basket-ball, chorale, lecture"},
        "titre": "nom", "sous_titre": "", "ordre": ("ordre",),
    },
    "reference": {
        "modele": Reference, "accord": "une", "libelle": "référence", "pluriel": "Références", "relation": "references",
        "champs": ["nom_complet", "poste", "entreprise", "relation", "email", "telephone", "visible"],
        "demi": ["poste", "entreprise", "email", "telephone"],
        "exemples": {"nom_complet": "Ex. : Jean Mbarga", "relation": "Ex. : ancien responsable direct"},
        "titre": "nom_complet", "sous_titre": "entreprise", "ordre": ("ordre",),
    },
}

# Rubriques déjà présentes dans la section « Parcours » de profil.html ;
# les autres sont affichées dans la section « Autres rubriques ».
DANS_PARCOURS = ("experience", "formation", "competence", "langue", "certification")


def formulaire_pour(type_rubrique):
    r = RUBRIQUES[type_rubrique]
    base = r.get("form", FormRubrique)
    meta = type("Meta", (), {"model": r["modele"], "fields": r["champs"]})
    return type(f"Form_{type_rubrique}", (base,), {"Meta": meta, "rubrique": r})


def resumer(objet, r):
    """(titre, sous-titre) d'un élément pour les listes."""
    def valeur(nom):
        if not nom:
            return ""
        v = getattr(objet, nom, "")
        return v() if callable(v) else (v or "")
    return valeur(r["titre"]), valeur(r["sous_titre"])


def elements(profil, type_rubrique):
    r = RUBRIQUES[type_rubrique]
    liste = list(getattr(profil, r["relation"]).order_by(*r["ordre"]))
    for o in liste:
        o.titre_liste, o.sous_titre_liste = resumer(o, r)
    return liste


def autres_rubriques(profil):
    """Pour la section « Autres rubriques » de la page Profil."""
    resultat = []
    for cle, r in RUBRIQUES.items():
        if cle in DANS_PARCOURS:
            continue
        liste = elements(profil, cle)
        resultat.append({"cle": cle, "pluriel": r["pluriel"], "libelle": r["libelle"], "accord": r["accord"],
                         "elements": liste, "nb": len(liste)})
    return resultat
