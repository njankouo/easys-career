

from decimal import Decimal

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey, GenericRelation
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Max, Q
from cities_light.models import City, Country, Region
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.utils import timezone
valider_couleur = RegexValidator(
    r"^#[0-9A-Fa-f]{6}$", "Couleur hexadécimale attendue, ex. : #1F2937."
)


class CodeLangue(models.TextChoices):
    FRANCAIS = "fr", "Français"
    ANGLAIS = "en", "Anglais"
    ESPAGNOL = "es", "Espagnol"
    PORTUGAIS = "pt", "Portugais"
    ARABE = "ar", "Arabe"


# ===========================================================================
# Classes abstraites réutilisables (aucune table créée en base)
# ===========================================================================

class Horodatage(models.Model):
    date_creation = models.DateTimeField("créé le", auto_now_add=True)
    date_modification = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        abstract = True


class Traduisible(models.Model):
    """Rend des champs texte traduisibles via le modèle Traduction.

    Chaque modèle déclare CHAMPS_TRADUISIBLES = ("champ1", "champ2", ...).
    Astuce performance : .prefetch_related("traductions") sur les listes.
    """
    CHAMPS_TRADUISIBLES = ()

    traductions = GenericRelation("Traduction")

    class Meta:
        abstract = True

    def _profil_proprietaire(self):
        return self.profil

    def traduire(self, champ, langue):
        """Texte du champ dans la langue demandée, sinon le texte d'origine."""
        original = getattr(self, champ)
        profil = self._profil_proprietaire()
        if not langue or langue == profil.langue_principale:
            return original
        for t in self.traductions.all():
            if t.champ == champ and t.langue == langue and t.texte:
                return t.texte
        return original

    def textes(self, langue):
        """Tous les champs traduisibles dans la langue demandée (dict)."""
        return {c: self.traduire(c, langue) for c in self.CHAMPS_TRADUISIBLES}


class ElementProfil(Horodatage, Traduisible):
    """Élément du parcours rattaché à un profil, avec un ordre d'affichage."""
    ordre = models.PositiveIntegerField("ordre d'affichage", default=0)

    class Meta:
        abstract = True


class Periode(models.Model):
    """Période début / fin, avec la case « en cours »."""
    date_debut = models.DateField("date de début")
    date_fin = models.DateField("date de fin", null=True, blank=True)
    en_cours = models.BooleanField("en cours", default=False)

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        if self.en_cours and self.date_fin:
            raise ValidationError(
                {"date_fin": "Laissez la date de fin vide si c'est en cours."}
            )
        if not self.en_cours and not self.date_fin:
            raise ValidationError(
                {"date_fin": "Indiquez une date de fin, ou cochez « en cours »."}
            )
        if self.date_fin and self.date_debut and self.date_fin < self.date_debut:
            raise ValidationError(
                {"date_fin": "La date de fin doit être après la date de début."}
            )


def verifier_meme_profil(profil_id, objet, champ, libelle):
    """Empêche de relier un élément appartenant à un autre utilisateur."""
    if objet is not None and profil_id and objet.profil_id != profil_id:
        raise ValidationError({champ: f"{libelle} appartient à un autre profil."})


# ===========================================================================
# Traductions
# ===========================================================================

class Traduction(Horodatage):
    """Traduction d'un champ texte de n'importe quel objet traduisible."""
    content_type = models.ForeignKey(
        ContentType, on_delete=models.CASCADE, verbose_name="type d'objet",
    )
    object_id = models.PositiveBigIntegerField("identifiant de l'objet")
    objet = GenericForeignKey("content_type", "object_id")

    champ = models.CharField("champ traduit", max_length=60)
    langue = models.CharField("langue", max_length=5, choices=CodeLangue.choices)
    texte = models.TextField("texte traduit")

    class Meta:
        verbose_name = "traduction"
        verbose_name_plural = "traductions"
        indexes = [models.Index(fields=["content_type", "object_id"])]
        constraints = [
            models.UniqueConstraint(
                fields=["content_type", "object_id", "champ", "langue"],
                name="traduction_unique",
            ),
        ]

    def clean(self):
        super().clean()
        objet = self.objet
        if objet is None:
            return
        if self.champ not in getattr(objet, "CHAMPS_TRADUISIBLES", ()):
            raise ValidationError({"champ": "Ce champ n'est pas traduisible."})
        if self.langue == objet._profil_proprietaire().langue_principale:
            raise ValidationError(
                {"langue": "C'est déjà la langue d'origine du profil."}
            )

    def __str__(self):
        return f"{self.objet} · {self.champ} [{self.langue}]"


# ===========================================================================
# 1. PROFIL ET DONNÉES DU PARCOURS
# ===========================================================================

class Profil(Horodatage, Traduisible):
    CHAMPS_TRADUISIBLES = ("titre", "resume")

    class Disponibilite(models.TextChoices):
        IMMEDIATE = "immediate", "Immédiate"
        UN_MOIS = "un_mois", "Sous 1 mois"
        TROIS_MOIS = "trois_mois", "Sous 3 mois"
        PAS_EN_RECHERCHE = "pas_en_recherche", "Pas en recherche"

    utilisateur = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="profil", verbose_name="utilisateur",
    )
    langue_principale = models.CharField(
        "langue de saisie", max_length=5,
        choices=CodeLangue.choices, default=CodeLangue.FRANCAIS,
        help_text="Langue dans laquelle vous remplissez votre parcours.",
    )

    # Identité
    titre = models.CharField("titre professionnel", max_length=150)
    photo = models.ImageField("photo", upload_to="profils/photos/", blank=True)
    resume = models.TextField("résumé professionnel", blank=True)
    date_naissance = models.DateField("date de naissance", null=True, blank=True)

    # Coordonnées
    telephone = models.CharField("téléphone", max_length=30, blank=True)
    email_public = models.EmailField("e-mail public", blank=True)  
    pays = models.ForeignKey(Country, on_delete=models.SET_NULL, null=True, blank=True)
   
    ville = models.ForeignKey(City, on_delete=models.SET_NULL, null=True, blank=True)
    site_web = models.URLField("site web", blank=True)

    # Réseaux
    pseudo_github = models.CharField("pseudo GitHub", max_length=100, blank=True)
    linkedin = models.URLField("LinkedIn", blank=True)
    twitter = models.URLField("X / Twitter", blank=True)
    facebook = models.URLField("Facebook", blank=True)
    youtube = models.URLField("YouTube", blank=True)
    instagram = models.URLField("Instagram", blank=True)

    # Informations complémentaires
    disponibilite = models.CharField(
        "disponibilité", max_length=20,
        choices=Disponibilite.choices, default=Disponibilite.IMMEDIATE,
    )
    permis_conduire = models.CharField(
        "permis de conduire", max_length=50, blank=True, help_text="Ex. : B, A+B…",
    )
    mobilite = models.BooleanField("mobilité géographique", default=False)
    est_public = models.BooleanField("profil public", default=True)

    class Meta:
        verbose_name = "profil"
        verbose_name_plural = "profils"

    def _profil_proprietaire(self):
        return self

    def __str__(self):
        return f"{self.utilisateur} — {self.titre}"


class GroupeCompetence(ElementProfil):
    """Groupe libre : « Front-end », « Suivi-évaluation », « Bureautique »…"""
    CHAMPS_TRADUISIBLES = ("nom",)

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="groupes_competences",
        verbose_name="profil",
    )
    nom = models.CharField("nom du groupe", max_length=100)

    class Meta:
        verbose_name = "groupe de compétences"
        verbose_name_plural = "groupes de compétences"
        ordering = ["ordre", "nom"]
        constraints = [
            models.UniqueConstraint(
                fields=["profil", "nom"], name="groupe_competence_unique_par_profil"
            ),
        ]

    def __str__(self):
        return self.nom


class Competence(ElementProfil):
    CHAMPS_TRADUISIBLES = ("nom",)

    class Categorie(models.TextChoices):
        TECHNIQUE = "technique", "Technique"
        COMPORTEMENTALE = "comportementale", "Comportementale"
        OUTIL = "outil", "Outil / logiciel"

    class Niveau(models.IntegerChoices):
        DEBUTANT = 1, "Débutant"
        INTERMEDIAIRE = 2, "Intermédiaire"
        AVANCE = 3, "Avancé"
        EXPERT = 4, "Expert"

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="competences",
        verbose_name="profil",
    )
    groupe = models.ForeignKey(
        GroupeCompetence, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="competences", verbose_name="groupe",
    )
    nom = models.CharField("compétence", max_length=100)
    categorie = models.CharField(
        "catégorie", max_length=20,
        choices=Categorie.choices, default=Categorie.TECHNIQUE,
    )
    niveau = models.PositiveSmallIntegerField(
        "niveau", choices=Niveau.choices, default=Niveau.INTERMEDIAIRE,
    )
    annees_pratique = models.PositiveSmallIntegerField(
        "années de pratique", null=True, blank=True,
    )
    icone = models.CharField(
        "icône", max_length=60, blank=True,
        help_text="Nom d'icône (ex. : devicon-django-plain) ou emoji.",
    )

    class Meta:
        verbose_name = "compétence"
        verbose_name_plural = "compétences"
        ordering = ["ordre", "-niveau", "nom"]
        constraints = [
            models.UniqueConstraint(
                fields=["profil", "nom"], name="competence_unique_par_profil"
            ),
        ]

    def clean(self):
        super().clean()
        verifier_meme_profil(self.profil_id, self.groupe, "groupe", "Ce groupe")

    def __str__(self):
        return f"{self.nom} ({self.get_niveau_display()})"


class Experience(ElementProfil, Periode):
    CHAMPS_TRADUISIBLES = ("poste", "lieu", "secteur", "missions")

    class TypeContrat(models.TextChoices):
        CDI = "cdi", "CDI"
        CDD = "cdd", "CDD"
        FREELANCE = "freelance", "Freelance / consultant"
        STAGE = "stage", "Stage"
        ALTERNANCE = "alternance", "Alternance"
        AUTRE = "autre", "Autre"

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="experiences",
        verbose_name="profil",
    )
    poste = models.CharField("poste", max_length=150)
    entreprise = models.CharField("entreprise / organisation", max_length=150)
    logo_entreprise = models.ImageField(
        "logo de l'entreprise", upload_to="profils/logos/", blank=True,
    )
    site_entreprise = models.URLField("site de l'entreprise", blank=True)
    secteur = models.CharField("secteur d'activité", max_length=100, blank=True)
    lieu = models.CharField("lieu", max_length=150, blank=True)
    type_contrat = models.CharField(
        "type de contrat", max_length=20, choices=TypeContrat.choices, blank=True,
    )
    missions = models.TextField("missions", blank=True)
    competences_utilisees = models.ManyToManyField(
        Competence, blank=True, related_name="experiences",
        verbose_name="compétences mobilisées",
    )

    class Meta:
        verbose_name = "expérience"
        verbose_name_plural = "expériences"
        ordering = ["ordre", "-en_cours", "-date_debut"]

    def __str__(self):
        return f"{self.poste} — {self.entreprise}"


class Formation(ElementProfil, Periode):
    CHAMPS_TRADUISIBLES = ("diplome", "domaine", "lieu", "mention", "description")

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="formations",
        verbose_name="profil",
    )
    etablissement = models.CharField("établissement", max_length=150)
    diplome = models.CharField("diplôme", max_length=150)
    domaine = models.CharField("domaine d'études", max_length=150)
    lieu = models.CharField("lieu", max_length=150, blank=True)
    mention = models.CharField("mention / note", max_length=50, blank=True)
    description = models.TextField("description", blank=True)

    class Meta:
        verbose_name = "formation"
        verbose_name_plural = "formations"
        ordering = ["ordre", "-en_cours", "-date_debut"]

    def __str__(self):
        return f"{self.diplome} — {self.etablissement}"


class Langue(ElementProfil):
    CHAMPS_TRADUISIBLES = ("nom",)

    class Niveau(models.TextChoices):
        A1 = "A1", "A1 — Débutant"
        A2 = "A2", "A2 — Élémentaire"
        B1 = "B1", "B1 — Intermédiaire"
        B2 = "B2", "B2 — Intermédiaire avancé"
        C1 = "C1", "C1 — Avancé"
        C2 = "C2", "C2 — Maîtrise"
        MATERNELLE = "maternelle", "Langue maternelle"

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="langues",
        verbose_name="profil",
    )
    nom = models.CharField("langue", max_length=50)
    niveau = models.CharField("niveau", max_length=10, choices=Niveau.choices)

    class Meta:
        verbose_name = "langue"
        verbose_name_plural = "langues"
        ordering = ["ordre", "nom"]
        constraints = [
            models.UniqueConstraint(
                fields=["profil", "nom"], name="langue_unique_par_profil"
            ),
        ]

    def __str__(self):
        return f"{self.nom} ({self.get_niveau_display()})"


class Certification(ElementProfil):
    CHAMPS_TRADUISIBLES = ("intitule",)

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="certifications",
        verbose_name="profil",
    )
    intitule = models.CharField("intitulé", max_length=200)
    organisme = models.CharField("organisme", max_length=150)
    date_obtention = models.DateField("date d'obtention")
    date_expiration = models.DateField("date d'expiration", null=True, blank=True)
    identifiant = models.CharField("identifiant", max_length=100, blank=True)
    lien_verification = models.URLField("lien de vérification", blank=True)

    class Meta:
        verbose_name = "certification"
        verbose_name_plural = "certifications"
        ordering = ["ordre", "-date_obtention"]

    def clean(self):
        super().clean()
        if (
            self.date_expiration and self.date_obtention
            and self.date_expiration < self.date_obtention
        ):
            raise ValidationError(
                {"date_expiration": "L'expiration doit être après l'obtention."}
            )

    def __str__(self):
        return f"{self.intitule} — {self.organisme}"


class CategorieProjet(ElementProfil):
    """Tag de projet : « Application web », « Data », « Étude MEAL »…"""
    CHAMPS_TRADUISIBLES = ("nom",)

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="categories_projets",
        verbose_name="profil",
    )
    nom = models.CharField("nom", max_length=80)
    slug = models.SlugField("identifiant", max_length=80)

    class Meta:
        verbose_name = "catégorie de projet"
        verbose_name_plural = "catégories de projet"
        ordering = ["ordre", "nom"]
        constraints = [
            models.UniqueConstraint(
                fields=["profil", "slug"], name="categorie_projet_unique_par_profil"
            ),
        ]

    def __str__(self):
        return self.nom


class Projet(ElementProfil):
    """Projet du parcours, présenté en étude de cas dans le portfolio."""
    CHAMPS_TRADUISIBLES = (
        "nom", "role", "description", "contexte", "probleme", "demarche", "resultats",
    )

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="projets",
        verbose_name="profil",
    )
    nom = models.CharField("nom du projet", max_length=150)
    slug = models.SlugField("identifiant dans l'adresse", max_length=150)
    role = models.CharField("rôle", max_length=100, blank=True)
    client = models.CharField("client / commanditaire", max_length=150, blank=True)
    description = models.TextField(
        "résumé court", help_text="2 à 3 lignes, affiché sur les cartes.",
    )
    categories = models.ManyToManyField(
        CategorieProjet, blank=True, related_name="projets",
        verbose_name="catégories",
    )

    # Étude de cas
    contexte = models.TextField("contexte", blank=True)
    probleme = models.TextField("problème à résoudre", blank=True)
    demarche = models.TextField("démarche / solution", blank=True)
    resultats = models.TextField("résultats", blank=True)

    date_debut = models.DateField("date de début", null=True, blank=True)
    date_fin = models.DateField("date de fin", null=True, blank=True)
    lien_demo = models.URLField("lien démo", blank=True)
    lien_code = models.URLField("lien code source", blank=True)
    video = models.URLField("vidéo (YouTube, Vimeo…)", blank=True)
    competences_utilisees = models.ManyToManyField(
        Competence, blank=True, related_name="projets",
        verbose_name="technologies utilisées",
    )

    est_phare = models.BooleanField("projet phare", default=False)
    est_publie = models.BooleanField("publié dans le portfolio", default=True)

    class Meta:
        verbose_name = "projet"
        verbose_name_plural = "projets"
        ordering = ["ordre", "-est_phare", "-date_debut"]
        constraints = [
            models.UniqueConstraint(
                fields=["profil", "slug"], name="projet_slug_unique_par_profil"
            ),
        ]

    def clean(self):
        super().clean()
        if self.date_fin and self.date_debut and self.date_fin < self.date_debut:
            raise ValidationError(
                {"date_fin": "La date de fin doit être après la date de début."}
            )

    @property
    def image_couverture(self):
        images = list(self.images.all())
        for image in images:
            if image.est_couverture:
                return image
        return images[0] if images else None

    def __str__(self):
        return self.nom


class ImageProjet(Horodatage, Traduisible):
    CHAMPS_TRADUISIBLES = ("legende", "texte_alternatif")

    projet = models.ForeignKey(
        Projet, on_delete=models.CASCADE, related_name="images",
        verbose_name="projet",
    )
    image = models.ImageField("image", upload_to="profils/projets/")
    legende = models.CharField("légende", max_length=250, blank=True)
    texte_alternatif = models.CharField(
        "texte alternatif", max_length=250, blank=True,
        help_text="Description pour l'accessibilité et le référencement.",
    )
    est_couverture = models.BooleanField("image de couverture", default=False)
    ordre = models.PositiveIntegerField("ordre", default=0)

    class Meta:
        verbose_name = "image de projet"
        verbose_name_plural = "images de projet"
        ordering = ["projet", "-est_couverture", "ordre"]
        constraints = [
            models.UniqueConstraint(
                fields=["projet"], condition=Q(est_couverture=True),
                name="une_seule_couverture_par_projet",
            ),
        ]

    def _profil_proprietaire(self):
        return self.projet.profil

    def __str__(self):
        return f"{self.projet} — image {self.ordre}"


class Realisation(Horodatage, Traduisible):
    """Réalisation chiffrée, rattachée à UNE expérience OU à UN projet.

    Ex. : texte « de temps de saisie en moins », valeur 40, unité « % ».
    """
    CHAMPS_TRADUISIBLES = ("texte", "unite")

    experience = models.ForeignKey(
        Experience, on_delete=models.CASCADE, null=True, blank=True,
        related_name="realisations", verbose_name="expérience",
    )
    projet = models.ForeignKey(
        Projet, on_delete=models.CASCADE, null=True, blank=True,
        related_name="realisations", verbose_name="projet",
    )
    texte = models.CharField("réalisation", max_length=250)
    valeur = models.DecimalField(
        "chiffre clé", max_digits=12, decimal_places=2, null=True, blank=True,
    )
    unite = models.CharField(
        "unité", max_length=30, blank=True, help_text="Ex. : %, FCFA, utilisateurs",
    )
    ordre = models.PositiveIntegerField("ordre", default=0)

    class Meta:
        verbose_name = "réalisation"
        verbose_name_plural = "réalisations"
        ordering = ["ordre"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(experience__isnull=False, projet__isnull=True)
                    | Q(experience__isnull=True, projet__isnull=False)
                ),
                name="realisation_un_seul_parent",
            ),
        ]

    def clean(self):
        super().clean()
        if bool(self.experience_id) == bool(self.projet_id):
            raise ValidationError(
                "Rattachez la réalisation à une expérience OU à un projet."
            )

    def _profil_proprietaire(self):
        return (self.experience or self.projet).profil

    def __str__(self):
        if self.valeur is not None:
            valeur = format(Decimal(str(self.valeur)).normalize(), "f")
            return f"{valeur} {self.unite} {self.texte}".replace("  ", " ").strip()
        return self.texte


class Distinction(ElementProfil):
    CHAMPS_TRADUISIBLES = ("titre", "description")

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="distinctions",
        verbose_name="profil",
    )
    titre = models.CharField("distinction", max_length=200)
    decernee_par = models.CharField("décernée par", max_length=150, blank=True)
    date = models.DateField("date", null=True, blank=True)
    description = models.TextField("description", blank=True)

    class Meta:
        verbose_name = "distinction"
        verbose_name_plural = "distinctions"
        ordering = ["ordre", "-date"]

    def __str__(self):
        return self.titre


class Publication(ElementProfil):
    CHAMPS_TRADUISIBLES = ("titre", "resume")

    class Type(models.TextChoices):
        ARTICLE = "article", "Article"
        CONFERENCE = "conference", "Conférence / intervention"
        LIVRE = "livre", "Livre / chapitre"
        RAPPORT = "rapport", "Rapport / étude"
        AUTRE = "autre", "Autre"

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="publications",
        verbose_name="profil",
    )
    titre = models.CharField("titre", max_length=250)
    type = models.CharField("type", max_length=20, choices=Type.choices, default=Type.ARTICLE)
    editeur = models.CharField("éditeur / événement", max_length=150, blank=True)
    date = models.DateField("date", null=True, blank=True)
    lien = models.URLField("lien", blank=True)
    resume = models.TextField("résumé", blank=True)

    class Meta:
        verbose_name = "publication"
        verbose_name_plural = "publications"
        ordering = ["ordre", "-date"]

    def __str__(self):
        return self.titre


class Benevolat(ElementProfil, Periode):
    CHAMPS_TRADUISIBLES = ("role", "cause", "description")

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="benevolats",
        verbose_name="profil",
    )
    organisation = models.CharField("organisation", max_length=150)
    role = models.CharField("rôle", max_length=150)
    cause = models.CharField("cause", max_length=100, blank=True)
    description = models.TextField("description", blank=True)

    class Meta:
        verbose_name = "bénévolat"
        verbose_name_plural = "bénévolats"
        ordering = ["ordre", "-en_cours", "-date_debut"]

    def __str__(self):
        return f"{self.role} — {self.organisation}"


class CentreInteret(ElementProfil):
    CHAMPS_TRADUISIBLES = ("nom",)

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="centres_interet",
        verbose_name="profil",
    )
    nom = models.CharField("centre d'intérêt", max_length=100)

    class Meta:
        verbose_name = "centre d'intérêt"
        verbose_name_plural = "centres d'intérêt"
        ordering = ["ordre", "nom"]

    def __str__(self):
        return self.nom


class Reference(ElementProfil):
    CHAMPS_TRADUISIBLES = ("poste", "relation")

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="references",
        verbose_name="profil",
    )
    nom_complet = models.CharField("nom complet", max_length=150)
    poste = models.CharField("poste", max_length=150, blank=True)
    entreprise = models.CharField("entreprise", max_length=150, blank=True)
    email = models.EmailField("e-mail", blank=True)
    telephone = models.CharField("téléphone", max_length=30, blank=True)
    relation = models.CharField(
        "relation", max_length=150, blank=True,
        help_text="Ex. : ancien responsable direct",
    )
    visible = models.BooleanField(
        "afficher sur le CV public", default=False,
        help_text="Sinon, affiché comme « disponible sur demande ».",
    )

    class Meta:
        verbose_name = "référence"
        verbose_name_plural = "références"
        ordering = ["ordre", "nom_complet"]

    def __str__(self):
        return self.nom_complet


class SectionPersonnalisee(ElementProfil):
    """Section libre : « Missions terrain », « Associations »…"""
    CHAMPS_TRADUISIBLES = ("titre",)

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="sections_personnalisees",
        verbose_name="profil",
    )
    titre = models.CharField("titre de la section", max_length=100)

    class Meta:
        verbose_name = "section personnalisée"
        verbose_name_plural = "sections personnalisées"
        ordering = ["ordre", "titre"]

    def __str__(self):
        return self.titre


class ElementSectionPersonnalisee(Horodatage, Traduisible):
    CHAMPS_TRADUISIBLES = ("titre", "sous_titre", "description")

    section = models.ForeignKey(
        SectionPersonnalisee, on_delete=models.CASCADE, related_name="elements",
        verbose_name="section",
    )
    titre = models.CharField("titre", max_length=200)
    sous_titre = models.CharField("sous-titre", max_length=200, blank=True)
    date_debut = models.DateField("date de début", null=True, blank=True)
    date_fin = models.DateField("date de fin", null=True, blank=True)
    description = models.TextField("description", blank=True)
    lien = models.URLField("lien", blank=True)
    ordre = models.PositiveIntegerField("ordre", default=0)

    class Meta:
        verbose_name = "élément de section"
        verbose_name_plural = "éléments de section"
        ordering = ["section", "ordre"]

    def _profil_proprietaire(self):
        return self.section.profil

    def __str__(self):
        return self.titre


# ===========================================================================
# 2. MODÈLES DE CV ET VERSIONS DE CV
# ===========================================================================

class ModeleCV(Horodatage):
    """Mise en page proposée à tous les utilisateurs (catalogue).

    Rendu par un template Django, ex. : templates/cv/modeles/classique.html
    """

    class Style(models.TextChoices):
        CLASSIQUE = "classique", "Classique"
        MODERNE = "moderne", "Moderne"
        CREATIF = "creatif", "Créatif"
        MINIMALISTE = "minimaliste", "Minimaliste"
        ATS = "ats", "Compatible ATS (lecture par robots)"

    class Disposition(models.TextChoices):
        UNE_COLONNE = "une_colonne", "Une colonne"
        DEUX_COLONNES = "deux_colonnes", "Deux colonnes"
        BARRE_LATERALE = "barre_laterale", "Barre latérale"

    nom = models.CharField("nom", max_length=100, unique=True)
    slug = models.SlugField("identifiant", max_length=100, unique=True)
    description = models.TextField("description", blank=True)
    style = models.CharField("style", max_length=20, choices=Style.choices, default=Style.CLASSIQUE)
    disposition = models.CharField(
        "disposition", max_length=20,
        choices=Disposition.choices, default=Disposition.UNE_COLONNE,
    )
    template = models.CharField(
        "template du CV", max_length=200, help_text="Ex. : cv/modeles/classique.html",
    )
    template_lettre = models.CharField(
        "template de la lettre assortie", max_length=200, blank=True,
        help_text="Ex. : cv/lettres/classique.html (même en-tête que le CV).",
    )
    apercu = models.ImageField("aperçu", upload_to="modeles_cv/apercus/", blank=True)

    # Valeurs par défaut, modifiables dans chaque CV
    couleur_defaut = models.CharField(
        "couleur principale", max_length=7, default="#1F2937",
        validators=[valider_couleur],
    )
    couleur_secondaire_defaut = models.CharField(
        "couleur secondaire", max_length=7, default="#B45309",
        validators=[valider_couleur],
    )
    police_titres_defaut = models.CharField("police des titres", max_length=60, default="Fraunces")
    police_texte_defaut = models.CharField("police du texte", max_length=60, default="Inter")
    photo_possible = models.BooleanField("prévoit une photo", default=True)
    options = models.JSONField("options de mise en page", default=dict, blank=True)

    est_premium = models.BooleanField("premium", default=False)
    actif = models.BooleanField("actif", default=True)
    ordre = models.PositiveIntegerField("ordre d'affichage", default=0)

    class Meta:
        verbose_name = "modèle de CV"
        verbose_name_plural = "modèles de CV"
        ordering = ["ordre", "nom"]

    def __str__(self):
        return self.nom


class CV(Horodatage):
    """Une version du CV, rendue avec un ModeleCV, dans une langue donnée.

    Sélections vides (aucune expérience choisie…) = tout afficher.
    Dans les templates, chaque élément affiché porte un dict `.affiche`
    avec ses textes déjà traduits et réécrits :  {{ exp.affiche.poste }}
    """

    class TaillePage(models.TextChoices):
        A4 = "a4", "A4"
        LETTRE = "lettre", "Lettre US"

    class Densite(models.TextChoices):
        AEREE = "aeree", "Aérée"
        NORMALE = "normale", "Normale"
        COMPACTE = "compacte", "Compacte (tenir sur 1 page)"

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="cvs", verbose_name="profil",
    )
    modele = models.ForeignKey(
        ModeleCV, on_delete=models.PROTECT, related_name="cvs", verbose_name="modèle",
    )
    titre_interne = models.CharField(
        "titre interne", max_length=150,
        help_text="Pour vous retrouver. Ex. : CV ciblé chargé MEAL",
    )
    est_principal = models.BooleanField("CV principal", default=False)
    langue = models.CharField(
        "langue du CV", max_length=5,
        choices=CodeLangue.choices, default=CodeLangue.FRANCAIS,
    )

    # Textes propres à cette version (rédigés dans la langue du CV)
    titre_affiche = models.CharField(
        "titre affiché", max_length=150, blank=True,
        help_text="Vide = titre du profil (traduit si besoin).",
    )
    resume_affiche = models.TextField(
        "résumé affiché", blank=True,
        help_text="Vide = résumé du profil (traduit si besoin).",
    )

    # Mise en page
    couleur_principale = models.CharField(
        "couleur principale", max_length=7, blank=True, validators=[valider_couleur],
    )
    couleur_secondaire = models.CharField(
        "couleur secondaire", max_length=7, blank=True, validators=[valider_couleur],
    )
    police_titres = models.CharField("police des titres", max_length=60, blank=True)
    police_texte = models.CharField("police du texte", max_length=60, blank=True)
    taille_texte = models.DecimalField(
        "taille du texte (pt)", max_digits=4, decimal_places=1, default=10.5,
        validators=[MinValueValidator(8), MaxValueValidator(14)],
    )
    densite = models.CharField(
        "densité", max_length=10, choices=Densite.choices, default=Densite.NORMALE,
    )
    taille_page = models.CharField(
        "format de page", max_length=10, choices=TaillePage.choices, default=TaillePage.A4,
    )
    afficher_photo = models.BooleanField("afficher la photo", default=True)
    afficher_coordonnees = models.BooleanField("afficher les coordonnées", default=True)
    afficher_niveaux = models.BooleanField("afficher les niveaux de compétence", default=True)
    afficher_logos = models.BooleanField("afficher les logos d'entreprise", default=False)

    # Contenu sélectionné (vide = tout)
    experiences = models.ManyToManyField(
        Experience, blank=True, through="ExperienceCV", related_name="cvs",
        verbose_name="expériences retenues",
    )
    projets = models.ManyToManyField(
        Projet, blank=True, through="ProjetCV", related_name="cvs",
        verbose_name="projets retenus",
    )
    formations = models.ManyToManyField(
        Formation, blank=True, related_name="cvs", verbose_name="formations retenues",
    )
    competences = models.ManyToManyField(
        Competence, blank=True, related_name="cvs", verbose_name="compétences retenues",
    )
    certifications = models.ManyToManyField(
        Certification, blank=True, related_name="cvs",
        verbose_name="certifications retenues",
    )

    # Partage et export
    lien_public = models.SlugField(
        "lien public", max_length=60, unique=True, null=True, blank=True,
        help_text="Ex. : jean-dupont-meal → /cv/jean-dupont-meal/",
    )
    est_public = models.BooleanField("visible par lien public", default=False)
    fichier_pdf = models.FileField("PDF exporté", upload_to="profils/cv/", blank=True)

    class Meta:
        verbose_name = "CV"
        verbose_name_plural = "CV"
        ordering = ["-est_principal", "-date_modification"]
        constraints = [
            models.UniqueConstraint(
                fields=["profil"], condition=Q(est_principal=True),
                name="un_seul_cv_principal_par_profil",
            ),
        ]

    def clean(self):
        super().clean()
        if self.est_public and not self.lien_public:
            raise ValidationError(
                {"lien_public": "Choisissez un lien pour rendre le CV public."}
            )
        if self.modele_id and self.afficher_photo and not self.modele.photo_possible:
            raise ValidationError(
                {"afficher_photo": "Ce modèle ne prévoit pas de photo."}
            )

    # --- Valeurs finales utilisées par le template -----------------------

    @property
    def titre_final(self):
        return self.titre_affiche or self.profil.traduire("titre", self.langue)

    @property
    def resume_final(self):
        return self.resume_affiche or self.profil.traduire("resume", self.langue)

    @property
    def couleur_finale(self):
        return self.couleur_principale or self.modele.couleur_defaut

    @property
    def couleur_secondaire_finale(self):
        return self.couleur_secondaire or self.modele.couleur_secondaire_defaut

    @property
    def police_titres_finale(self):
        return self.police_titres or self.modele.police_titres_defaut

    @property
    def police_texte_finale(self):
        return self.police_texte or self.modele.police_texte_defaut

    # --- Contenu affiché (traduit + réécrit) ------------------------------

    def _preparer(self, objets):
        for objet in objets:
            objet.affiche = objet.textes(self.langue)
        return objets

    def _depuis_liens(self, liens, nom_objet, champ_realisations=True):
        resultat = []
        for lien in liens:
            objet = getattr(lien, nom_objet)
            objet.affiche = objet.textes(self.langue)
            objet.affiche.update(lien.surcharges())
            if champ_realisations:
                retenues = list(lien.realisations_retenues.all())
                objet.realisations_affichees = self._preparer(
                    retenues or list(objet.realisations.all())
                )
            resultat.append(objet)
        return resultat

    def experiences_affichees(self):
        liens = list(
            self.liens_experiences.select_related("experience")
            .prefetch_related(
                "experience__traductions", "realisations_retenues__traductions",
                "experience__realisations__traductions",
            )
        )
        if liens:
            return self._depuis_liens(liens, "experience")
        experiences = list(
            self.profil.experiences.prefetch_related(
                "traductions", "realisations__traductions"
            )
        )
        for e in self._preparer(experiences):
            e.realisations_affichees = self._preparer(list(e.realisations.all()))
        return experiences

    def projets_affiches(self):
        liens = list(
            self.liens_projets.select_related("projet")
            .prefetch_related(
                "projet__traductions", "realisations_retenues__traductions",
                "projet__realisations__traductions",
            )
        )
        if liens:
            return self._depuis_liens(liens, "projet")
        projets = list(
            self.profil.projets.prefetch_related("traductions", "realisations__traductions")
        )
        for p in self._preparer(projets):
            p.realisations_affichees = self._preparer(list(p.realisations.all()))
        return projets

    def _selection_simple(self, nom):
        choisis = list(getattr(self, nom).prefetch_related("traductions"))
        if not choisis:
            choisis = list(getattr(self.profil, nom).prefetch_related("traductions"))
        return self._preparer(choisis)

    def formations_affichees(self):
        return self._selection_simple("formations")

    def competences_affichees(self):
        return self._selection_simple("competences")

    def certifications_affichees(self):
        return self._selection_simple("certifications")

    def sections_visibles(self):
        sections = list(self.sections.filter(visible=True).select_related("section_personnalisee"))
        for s in sections:
            s.titre_affiche = s.titre_dans(self.langue)
        return sections

    def texte_brut(self):
        """Tout le texte du CV en minuscules (pour l'analyse des mots-clés)."""
        morceaux = [self.titre_final, self.resume_final]
        for e in self.experiences_affichees():
            morceaux += list(e.affiche.values())
            morceaux += [r.affiche["texte"] for r in e.realisations_affichees]
        for p in self.projets_affiches():
            morceaux += list(p.affiche.values())
        morceaux += [c.affiche["nom"] for c in self.competences_affichees()]
        for f in self.formations_affichees():
            morceaux += list(f.affiche.values())
        morceaux += [c.affiche["intitule"] for c in self.certifications_affichees()]
        return " ".join(m for m in morceaux if m).lower()

    def __str__(self):
        return f"{self.titre_interne} ({self.modele})"


class ElementCVBase(models.Model):
    """Lien CV ↔ élément du parcours : ordre propre et textes réécrits."""
    CHAMPS_SURCHARGEABLES = ()

    ordre = models.PositiveIntegerField("ordre dans ce CV", default=0)

    class Meta:
        abstract = True

    def surcharges(self):
        """Textes réécrits pour ce CV (seulement ceux qui sont remplis)."""
        return {
            champ: getattr(self, champ)
            for champ in self.CHAMPS_SURCHARGEABLES
            if getattr(self, champ)
        }


class ExperienceCV(ElementCVBase):
    CHAMPS_SURCHARGEABLES = ("poste", "missions")

    cv = models.ForeignKey(
        CV, on_delete=models.CASCADE, related_name="liens_experiences", verbose_name="CV",
    )
    experience = models.ForeignKey(
        Experience, on_delete=models.CASCADE, related_name="liens_cv",
        verbose_name="expérience",
    )
    poste = models.CharField(
        "poste réécrit", max_length=150, blank=True,
        help_text="Vide = poste d'origine. À rédiger dans la langue du CV.",
    )
    missions = models.TextField(
        "missions réécrites", blank=True,
        help_text="Vide = missions d'origine. Adaptez-les à l'offre visée.",
    )
    realisations_retenues = models.ManyToManyField(
        Realisation, blank=True, related_name="+",
        verbose_name="réalisations retenues", help_text="Vide = toutes.",
    )

    class Meta:
        verbose_name = "expérience dans le CV"
        verbose_name_plural = "expériences dans le CV"
        ordering = ["cv", "ordre"]
        constraints = [
            models.UniqueConstraint(fields=["cv", "experience"], name="experience_unique_par_cv"),
        ]

    def clean(self):
        super().clean()
        if self.cv_id and self.experience_id:
            verifier_meme_profil(self.cv.profil_id, self.experience, "experience", "Cette expérience")

    def __str__(self):
        return f"{self.cv} · {self.experience}"


class ProjetCV(ElementCVBase):
    CHAMPS_SURCHARGEABLES = ("role", "description")

    cv = models.ForeignKey(
        CV, on_delete=models.CASCADE, related_name="liens_projets", verbose_name="CV",
    )
    projet = models.ForeignKey(
        Projet, on_delete=models.CASCADE, related_name="liens_cv", verbose_name="projet",
    )
    role = models.CharField("rôle réécrit", max_length=100, blank=True)
    description = models.TextField("résumé réécrit", blank=True)
    realisations_retenues = models.ManyToManyField(
        Realisation, blank=True, related_name="+",
        verbose_name="réalisations retenues", help_text="Vide = toutes.",
    )

    class Meta:
        verbose_name = "projet dans le CV"
        verbose_name_plural = "projets dans le CV"
        ordering = ["cv", "ordre"]
        constraints = [
            models.UniqueConstraint(fields=["cv", "projet"], name="projet_unique_par_cv"),
        ]

    def clean(self):
        super().clean()
        if self.cv_id and self.projet_id:
            verifier_meme_profil(self.cv.profil_id, self.projet, "projet", "Ce projet")

    def __str__(self):
        return f"{self.cv} · {self.projet}"


class TypeSection(models.TextChoices):
    """Sections communes au CV et au portfolio."""
    A_PROPOS = "a_propos", "À propos / résumé"
    EXPERIENCES = "experiences", "Expériences"
    PROJETS = "projets", "Projets"
    FORMATIONS = "formations", "Formations"
    COMPETENCES = "competences", "Compétences"
    LANGUES = "langues", "Langues"
    CERTIFICATIONS = "certifications", "Certifications"
    DISTINCTIONS = "distinctions", "Distinctions"
    PUBLICATIONS = "publications", "Publications"
    BENEVOLAT = "benevolats", "Bénévolat"
    CENTRES_INTERET = "centres_interet", "Centres d'intérêt"
    REFERENCES = "references", "Références"
    TEMOIGNAGES = "temoignages", "Témoignages"
    SERVICES = "services", "Services"
    CONTACT = "contact", "Contact"
    PERSONNALISEE = "personnalisee", "Section personnalisée"


class SectionAffichageBase(models.Model):
    """Ordre, titre et visibilité d'une section (CV ou portfolio)."""
    type = models.CharField("section", max_length=20, choices=TypeSection.choices)
    section_personnalisee = models.ForeignKey(
        SectionPersonnalisee, on_delete=models.CASCADE, null=True, blank=True,
        related_name="+", verbose_name="section personnalisée",
    )
    titre_personnalise = models.CharField(
        "titre personnalisé", max_length=100, blank=True,
        help_text="Ex. : « Parcours » au lieu de « Expériences ».",
    )
    ordre = models.PositiveIntegerField("ordre", default=0)
    visible = models.BooleanField("visible", default=True)

    class Meta:
        abstract = True

    def _verifier_section(self, profil_id):
        if self.type == TypeSection.PERSONNALISEE and not self.section_personnalisee_id:
            raise ValidationError(
                {"section_personnalisee": "Choisissez la section personnalisée."}
            )
        if self.type != TypeSection.PERSONNALISEE and self.section_personnalisee_id:
            raise ValidationError(
                {"section_personnalisee": "Réservé au type « Section personnalisée »."}
            )
        verifier_meme_profil(
            profil_id, self.section_personnalisee, "section_personnalisee", "Cette section"
        )

    def titre_dans(self, langue):
        if self.titre_personnalise:
            return self.titre_personnalise
        if self.section_personnalisee_id:
            return self.section_personnalisee.traduire("titre", langue)
        return self.get_type_display()

    @property
    def titre(self):
        return self.titre_dans(None)


class SectionCV(SectionAffichageBase):
    class Colonne(models.TextChoices):
        PRINCIPALE = "principale", "Colonne principale"
        LATERALE = "laterale", "Colonne latérale"

    cv = models.ForeignKey(
        CV, on_delete=models.CASCADE, related_name="sections", verbose_name="CV",
    )
    colonne = models.CharField(
        "colonne", max_length=20, choices=Colonne.choices, default=Colonne.PRINCIPALE,
        help_text="Utile seulement pour les modèles à deux colonnes.",
    )

    class Meta:
        verbose_name = "section du CV"
        verbose_name_plural = "sections du CV"
        ordering = ["cv", "ordre"]
        constraints = [
            models.UniqueConstraint(
                fields=["cv", "type"], condition=~Q(type="personnalisee"),
                name="section_cv_unique",
            ),
            models.UniqueConstraint(
                fields=["cv", "section_personnalisee"],
                condition=Q(section_personnalisee__isnull=False),
                name="section_cv_personnalisee_unique",
            ),
        ]

    def clean(self):
        super().clean()
        if self.cv_id:
            self._verifier_section(self.cv.profil_id)

    def __str__(self):
        return f"{self.cv.titre_interne} — {self.titre}"


# ===========================================================================
# 3. LETTRES DE MOTIVATION ET CANDIDATURES
# ===========================================================================

class _ValeursSures(dict):
    """Laisse {variable} intact si la valeur n'est pas fournie."""
    def __missing__(self, cle):
        return "{" + cle + "}"


class ModeleLettre(Horodatage):
    """Modèle réutilisable. Variables : {entreprise}, {poste},
    {destinataire}, {nom_candidat}.
    """
    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="modeles_lettre",
        verbose_name="profil",
    )
    nom = models.CharField(
        "nom du modèle", max_length=150,
        help_text="Ex. : Candidature spontanée — développeur",
    )
    langue = models.CharField(
        "langue", max_length=5, choices=CodeLangue.choices, default=CodeLangue.FRANCAIS,
    )
    objet = models.CharField("objet", max_length=250, blank=True)
    formule_appel = models.CharField("formule d'appel", max_length=150, default="Madame, Monsieur,")
    contenu = models.TextField("contenu", help_text="Séparez les paragraphes par une ligne vide.")
    formule_politesse = models.TextField(
        "formule de politesse",
        default=(
            "Je vous prie d'agréer, Madame, Monsieur, l'expression de mes "
            "salutations distinguées."
        ),
    )

    class Meta:
        verbose_name = "modèle de lettre"
        verbose_name_plural = "modèles de lettre"
        ordering = ["nom"]
        constraints = [
            models.UniqueConstraint(fields=["profil", "nom"], name="modele_lettre_unique_par_profil"),
        ]

    def remplir(self, texte, **valeurs):
        return texte.format_map(_ValeursSures(**valeurs))

    def creer_lettre(self, poste_vise, entreprise, destinataire="", **autres_champs):
        """Crée une LettreMotivation et ses paragraphes à partir du modèle."""
        valeurs = {
            "entreprise": entreprise,
            "poste": poste_vise,
            "destinataire": destinataire,
            "nom_candidat": self.profil.utilisateur.get_full_name()
            or self.profil.utilisateur.get_username(),
        }
        lettre = LettreMotivation.objects.create(
            profil=self.profil,
            modele=self,
            langue=self.langue,
            titre=autres_champs.pop("titre", f"Lettre {entreprise} — {poste_vise}"),
            poste_vise=poste_vise,
            entreprise=entreprise,
            destinataire_nom=destinataire,
            objet=self.remplir(self.objet, **valeurs) or f"Candidature : {poste_vise}",
            formule_appel=self.formule_appel,
            formule_politesse=self.formule_politesse,
            **autres_champs,
        )
        paragraphes = [p.strip() for p in self.contenu.split("\n\n") if p.strip()]
        ParagrapheLettre.objects.bulk_create(
            ParagrapheLettre(lettre=lettre, ordre=i, contenu=self.remplir(p, **valeurs))
            for i, p in enumerate(paragraphes)
        )
        return lettre

    def __str__(self):
        return self.nom


class LettreMotivation(Horodatage):
    class Statut(models.TextChoices):
        BROUILLON = "brouillon", "Brouillon"
        FINALISEE = "finalisee", "Finalisée"
        ENVOYEE = "envoyee", "Envoyée"
        ARCHIVEE = "archivee", "Archivée"

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="lettres_motivation",
        verbose_name="profil",
    )
    modele = models.ForeignKey(
        ModeleLettre, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="lettres", verbose_name="créée à partir du modèle",
    )
    cv = models.ForeignKey(
        CV, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="lettres_motivation", verbose_name="CV assorti",
        help_text="La lettre reprend l'en-tête, les couleurs et les polices de ce CV.",
    )
    mise_en_page = models.ForeignKey(
        "ThemeLettre", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="lettres", verbose_name="mise en page",
        help_text="Vide : mise en page assortie au CV.",
    )

    # Repère interne
    titre = models.CharField(
        "titre interne", max_length=150,
        help_text="Pour vous retrouver. Ex. : Lettre UNICEF — chargé MEAL",
    )
    statut = models.CharField("statut", max_length=20, choices=Statut.choices, default=Statut.BROUILLON)
    langue = models.CharField(
        "langue", max_length=5, choices=CodeLangue.choices, default=CodeLangue.FRANCAIS,
    )

    # Poste visé
    poste_vise = models.CharField("poste visé", max_length=150)
    entreprise = models.CharField("entreprise / organisation", max_length=150)
    reference_offre = models.CharField("référence de l'offre", max_length=100, blank=True)
    lien_offre = models.URLField("lien de l'offre", blank=True)
    candidature_spontanee = models.BooleanField("candidature spontanée", default=False)

    # Destinataire
    destinataire_nom = models.CharField("nom du destinataire", max_length=150, blank=True)
    destinataire_fonction = models.CharField(
        "fonction du destinataire", max_length=150, blank=True,
        help_text="Ex. : Responsable des ressources humaines",
    )
    destinataire_adresse = models.TextField("adresse du destinataire", blank=True)

    # En-tête
    lieu_redaction = models.CharField("fait à", max_length=100, blank=True)
    date_lettre = models.DateField("date de la lettre", null=True, blank=True)
    objet = models.CharField("objet", max_length=250)
    formule_appel = models.CharField("formule d'appel", max_length=150, default="Madame, Monsieur,")

    # Fin (le corps est dans ParagrapheLettre)
    formule_politesse = models.TextField(
        "formule de politesse",
        default=(
            "Je vous prie d'agréer, Madame, Monsieur, l'expression de mes "
            "salutations distinguées."
        ),
    )
    signature = models.ImageField("signature", upload_to="profils/signatures/", blank=True)
    pieces_jointes = models.CharField(
        "mention pièces jointes", max_length=250, blank=True,
        help_text="Ex. : CV, copies des diplômes",
    )

    # Ce que la lettre met en avant
    competences_mises_en_avant = models.ManyToManyField(
        Competence, blank=True, related_name="lettres_motivation",
        verbose_name="compétences mises en avant",
    )
    experiences_mises_en_avant = models.ManyToManyField(
        Experience, blank=True, related_name="lettres_motivation",
        verbose_name="expériences mises en avant",
    )
    projets_mis_en_avant = models.ManyToManyField(
        Projet, blank=True, related_name="lettres_motivation",
        verbose_name="projets mis en avant",
    )

    fichier_pdf = models.FileField("PDF final", upload_to="profils/lettres/", blank=True)

    class Meta:
        verbose_name = "lettre de motivation"
        verbose_name_plural = "lettres de motivation"
        ordering = ["-date_modification"]

    def clean(self):
        super().clean()
        if not self.candidature_spontanee and not (self.reference_offre or self.lien_offre):
            raise ValidationError(
                "Indiquez la référence ou le lien de l'offre, "
                "ou cochez « candidature spontanée »."
            )
        verifier_meme_profil(self.profil_id, self.cv, "cv", "Ce CV")
        verifier_meme_profil(self.profil_id, self.modele, "modele", "Ce modèle")

    # Apparence reprise du CV assorti
    @property
    def couleur_finale(self):
        return self.cv.couleur_finale if self.cv_id else "#1F2937"

    @property
    def police_titres_finale(self):
        return self.cv.police_titres_finale if self.cv_id else "Fraunces"

    @property
    def police_texte_finale(self):
        return self.cv.police_texte_finale if self.cv_id else "Inter"

    @property
    def template(self):
        if self.cv_id and self.cv.modele.template_lettre:
            return self.cv.modele.template_lettre
        return "cv/lettres/defaut.html"

    @property
    def corps(self):
        return "\n\n".join(p.contenu for p in self.paragraphes.all())

    def texte_complet(self):
        morceaux = [self.objet, self.formule_appel, self.corps, self.formule_politesse]
        return "\n\n".join(m for m in morceaux if m)

    def creer_version(self, commentaire=""):
        """Enregistre une copie figée de la lettre dans l'historique."""
        dernier = self.versions.aggregate(n=Max("numero"))["n"] or 0
        return VersionLettre.objects.create(
            lettre=self, numero=dernier + 1,
            contenu=self.texte_complet(), commentaire=commentaire,
        )

    def __str__(self):
        return f"{self.titre} ({self.get_statut_display()})"


class ParagrapheLettre(models.Model):
    """Paragraphe réordonnable. Structure classique « vous / moi / nous »."""

    class Role(models.TextChoices):
        ACCROCHE = "accroche", "Accroche / introduction"
        VOUS = "vous", "Vous : l'entreprise et ses besoins"
        MOI = "moi", "Moi : mes atouts et réalisations"
        NOUS = "nous", "Nous : ce que nous ferons ensemble"
        CONCLUSION = "conclusion", "Conclusion / demande d'entretien"
        LIBRE = "libre", "Paragraphe libre"

    lettre = models.ForeignKey(
        LettreMotivation, on_delete=models.CASCADE, related_name="paragraphes",
        verbose_name="lettre",
    )
    ordre = models.PositiveIntegerField("ordre", default=0)
    role = models.CharField("rôle du paragraphe", max_length=20, choices=Role.choices, default=Role.LIBRE)
    contenu = models.TextField("contenu")

    class Meta:
        verbose_name = "paragraphe"
        verbose_name_plural = "paragraphes"
        ordering = ["lettre", "ordre"]

    def __str__(self):
        return f"{self.lettre.titre} — {self.get_role_display()}"


class VersionLettre(models.Model):
    """Historique : copie figée de la lettre à un instant donné."""
    lettre = models.ForeignKey(
        LettreMotivation, on_delete=models.CASCADE, related_name="versions",
        verbose_name="lettre",
    )
    numero = models.PositiveIntegerField("version n°")
    contenu = models.TextField("contenu figé")
    commentaire = models.CharField("commentaire", max_length=250, blank=True)
    date_creation = models.DateTimeField("enregistrée le", auto_now_add=True)

    class Meta:
        verbose_name = "version de lettre"
        verbose_name_plural = "versions de lettre"
        ordering = ["lettre", "-numero"]
        constraints = [
            models.UniqueConstraint(fields=["lettre", "numero"], name="version_lettre_unique"),
        ]

    def __str__(self):
        return f"{self.lettre.titre} — v{self.numero}"


class Candidature(Horodatage):
    """Suivi d'une candidature, avec analyse des mots-clés de l'offre."""

    class Statut(models.TextChoices):
        A_ENVOYER = "a_envoyer", "À envoyer"
        ENVOYEE = "envoyee", "Envoyée"
        RELANCEE = "relancee", "Relancée"
        ENTRETIEN = "entretien", "Entretien prévu"
        ACCEPTEE = "acceptee", "Acceptée"
        REFUSEE = "refusee", "Refusée"
        SANS_REPONSE = "sans_reponse", "Sans réponse"

    class Canal(models.TextChoices):
        EMAIL = "email", "E-mail"
        SITE = "site", "Site de l'entreprise"
        PLATEFORME = "plateforme", "Plateforme d'emploi"
        MAIN_PROPRE = "main_propre", "En main propre"
        COURRIER = "courrier", "Courrier postal"
        AUTRE = "autre", "Autre"

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="candidatures", verbose_name="profil",
    )
    cv = models.ForeignKey(
        CV, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="candidatures", verbose_name="version du CV",
    )
    lettre = models.ForeignKey(
        LettreMotivation, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="candidatures", verbose_name="lettre de motivation",
    )
    poste = models.CharField("poste", max_length=150)
    entreprise = models.CharField("entreprise / organisation", max_length=150)
    lien_offre = models.URLField("lien de l'offre", blank=True)
    texte_offre = models.TextField("texte de l'offre", blank=True, help_text="Collez l'annonce ici.")
    mots_cles = models.TextField(
        "mots-clés de l'offre", blank=True,
        help_text="Séparés par des virgules. Ex. : Kobo, Power BI, cadre logique",
    )
    canal = models.CharField("canal d'envoi", max_length=20, choices=Canal.choices, blank=True)
    contact_nom = models.CharField("personne contactée", max_length=150, blank=True)
    contact_email = models.EmailField("e-mail du contact", blank=True)

    statut = models.CharField("statut", max_length=20, choices=Statut.choices, default=Statut.A_ENVOYER)
    date_envoi = models.DateField("date d'envoi", null=True, blank=True)
    date_relance = models.DateField("date de relance prévue", null=True, blank=True)
    date_entretien = models.DateTimeField("date de l'entretien", null=True, blank=True)
    cv_envoye = models.FileField(
        "CV envoyé", upload_to="profils/candidatures/", blank=True,
        help_text="Le PDF exact envoyé (copie figée, même si le CV change ensuite).",
    )
    notes = models.TextField("notes", blank=True)

    class Meta:
        verbose_name = "candidature"
        verbose_name_plural = "candidatures"
        ordering = ["-date_envoi", "-date_creation"]

    def clean(self):
        super().clean()
        if self.date_relance and self.date_envoi and self.date_relance < self.date_envoi:
            raise ValidationError({"date_relance": "La relance doit être après l'envoi."})
        verifier_meme_profil(self.profil_id, self.lettre, "lettre", "Cette lettre")
        verifier_meme_profil(self.profil_id, self.cv, "cv", "Ce CV")

    def liste_mots_cles(self):
        return [m.strip() for m in self.mots_cles.split(",") if m.strip()]

    def analyser_mots_cles(self):
        """Quels mots-clés de l'offre apparaissent dans le CV et la lettre ?

        Retourne {"presents": [...], "absents": [...], "score": 0-100}.
        """
        texte = ""
        if self.cv_id:
            texte += self.cv.texte_brut()
        if self.lettre_id:
            texte += " " + self.lettre.texte_complet().lower()
        mots = self.liste_mots_cles()
        presents = [m for m in mots if m.lower() in texte]
        absents = [m for m in mots if m.lower() not in texte]
        score = round(100 * len(presents) / len(mots)) if mots else 0
        return {"presents": presents, "absents": absents, "score": score}

    def __str__(self):
        return f"{self.poste} — {self.entreprise} ({self.get_statut_display()})"


# ===========================================================================
# 4. PORTFOLIO
# ===========================================================================

class Portfolio(Horodatage, Traduisible):
    """Le site vitrine de l'utilisateur, ex. : /p/jean-dupont/"""
    CHAMPS_TRADUISIBLES = (
        "titre_accueil", "sous_titre_accueil", "texte_appel_action",
        "meta_titre", "meta_description",
    )

    class Theme(models.TextChoices):
        CLAIR = "clair", "Clair"
        SOMBRE = "sombre", "Sombre"
        EDITORIAL = "editorial", "Éditorial"
        MINIMAL = "minimal", "Minimal"
        AUDACIEUX = "audacieux", "Audacieux"

    profil = models.OneToOneField(
        Profil, on_delete=models.CASCADE, related_name="portfolio", verbose_name="profil",
    )
    slug = models.SlugField(
        "adresse", max_length=60, unique=True, help_text="Ex. : jean-dupont → /p/jean-dupont/",
    )
    domaine_personnalise = models.CharField(
        "domaine personnalisé", max_length=253, unique=True, null=True, blank=True,
        help_text="Ex. : jeandupont.com (configuration DNS nécessaire).",
    )
    langues_disponibles = models.CharField(
        "langues proposées", max_length=50, default="fr",
        help_text="Codes séparés par des virgules. Ex. : fr,en",
    )

    # Apparence
    theme = models.CharField("thème", max_length=20, choices=Theme.choices, default=Theme.CLAIR)
    couleur_principale = models.CharField(
        "couleur principale", max_length=7, default="#1F2937", validators=[valider_couleur],
    )
    couleur_secondaire = models.CharField(
        "couleur secondaire", max_length=7, default="#B45309", validators=[valider_couleur],
    )
    police_titres = models.CharField("police des titres", max_length=60, default="Fraunces")
    police_texte = models.CharField("police du texte", max_length=60, default="Inter")
    favicon = models.ImageField("icône d'onglet", upload_to="portfolios/favicons/", blank=True)

    # Accueil (hero)
    titre_accueil = models.CharField(
        "titre d'accueil", max_length=150,
        help_text="Ex. : Je conçois des outils de suivi-évaluation qui servent le terrain.",
    )
    sous_titre_accueil = models.CharField("sous-titre", max_length=250, blank=True)
    image_accueil = models.ImageField("image d'accueil", upload_to="portfolios/accueil/", blank=True)
    texte_appel_action = models.CharField(
        "texte du bouton principal", max_length=60, default="Me contacter",
    )
    lien_appel_action = models.CharField(
        "lien du bouton principal", max_length=250, default="#contact",
        help_text="Ancre (#contact), adresse web ou mailto:",
    )
    cv_telechargeable = models.ForeignKey(
        CV, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
        verbose_name="CV téléchargeable",
    )

    # Contact
    formulaire_contact_actif = models.BooleanField("formulaire de contact", default=True)
    email_notification = models.EmailField(
        "e-mail de notification", blank=True,
        help_text="Reçoit un e-mail à chaque message. Vide = e-mail du compte.",
    )

    # Référencement et partage
    meta_titre = models.CharField("titre pour Google", max_length=70, blank=True)
    meta_description = models.CharField("description pour Google", max_length=160, blank=True)
    image_partage = models.ImageField(
        "image de partage (réseaux sociaux)", upload_to="portfolios/partage/", blank=True,
        help_text="1200 × 630 px recommandé.",
    )
    indexable = models.BooleanField("visible dans les moteurs de recherche", default=True)
    id_analytics = models.CharField(
        "identifiant d'analyse d'audience", max_length=50, blank=True,
        help_text="Ex. : G-XXXXXXX (Google Analytics) ou identifiant Plausible.",
    )

    est_publie = models.BooleanField("publié", default=False)
    date_publication = models.DateTimeField("publié le", null=True, blank=True)


    options = models.JSONField("options d'affichage", default=dict, blank=True,
                               help_text="Modèle choisi, ambiance, WhatsApp, e-mail, téléphone, code QR.")


    class Meta:
        verbose_name = "portfolio"
        verbose_name_plural = "portfolios"

    def clean(self):
        super().clean()
        verifier_meme_profil(self.profil_id, self.cv_telechargeable, "cv_telechargeable", "Ce CV")
        codes = {c for c, _ in CodeLangue.choices}
        inconnues = [c for c in self.liste_langues() if c not in codes]
        if inconnues:
            raise ValidationError({"langues_disponibles": f"Codes inconnus : {', '.join(inconnues)}"})

    def liste_langues(self):
        return [c.strip() for c in self.langues_disponibles.split(",") if c.strip()]

    # Contenu affiché
    def sections_visibles(self, langue=None):
        sections = list(self.sections.filter(visible=True).select_related("section_personnalisee"))
        for s in sections:
            s.titre_affiche = s.titre_dans(langue)
        return sections

    def projets_affiches(self, langue=None):
        projets = list(
            self.profil.projets.filter(est_publie=True)
            .prefetch_related("traductions", "images", "categories", "competences_utilisees")
        )
        for p in projets:
            p.affiche = p.textes(langue)
        return projets

    def projets_phares(self, langue=None):
        return [p for p in self.projets_affiches(langue) if p.est_phare]

    def temoignages_affiches(self, langue=None):
        temoignages = list(self.profil.temoignages.filter(visible=True).prefetch_related("traductions"))
        for t in temoignages:
            t.affiche = t.textes(langue)
        return temoignages

    def services_affiches(self, langue=None):
        services = list(self.profil.services.filter(actif=True).prefetch_related("traductions"))
        for s in services:
            s.affiche = s.textes(langue)
        return services

    def __str__(self):
        return f"Portfolio de {self.profil.utilisateur} (/p/{self.slug}/)"


class SectionPortfolio(SectionAffichageBase):
    class Mise(models.TextChoices):
        GRILLE = "grille", "Grille de cartes"
        LISTE = "liste", "Liste"
        CHRONOLOGIE = "chronologie", "Frise chronologique"
        CARROUSEL = "carrousel", "Carrousel"

    portfolio = models.ForeignKey(
        Portfolio, on_delete=models.CASCADE, related_name="sections", verbose_name="portfolio",
    )
    mise_en_page = models.CharField(
        "présentation", max_length=20, choices=Mise.choices, default=Mise.GRILLE,
    )
    dans_menu = models.BooleanField("afficher dans le menu", default=True)

    class Meta:
        verbose_name = "section du portfolio"
        verbose_name_plural = "sections du portfolio"
        ordering = ["portfolio", "ordre"]
        constraints = [
            models.UniqueConstraint(
                fields=["portfolio", "type"], condition=~Q(type="personnalisee"),
                name="section_portfolio_unique",
            ),
            models.UniqueConstraint(
                fields=["portfolio", "section_personnalisee"],
                condition=Q(section_personnalisee__isnull=False),
                name="section_portfolio_personnalisee_unique",
            ),
        ]

    def clean(self):
        super().clean()
        if self.portfolio_id:
            self._verifier_section(self.portfolio.profil_id)

    def __str__(self):
        return f"{self.portfolio.slug} — {self.titre}"


class Temoignage(ElementProfil):
    CHAMPS_TRADUISIBLES = ("texte", "auteur_poste")

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="temoignages", verbose_name="profil",
    )
    auteur_nom = models.CharField("nom de l'auteur", max_length=150)
    auteur_poste = models.CharField("poste de l'auteur", max_length=150, blank=True)
    auteur_entreprise = models.CharField("entreprise de l'auteur", max_length=150, blank=True)
    auteur_photo = models.ImageField("photo de l'auteur", upload_to="profils/temoignages/", blank=True)
    auteur_lien = models.URLField("lien (LinkedIn…)", blank=True)
    texte = models.TextField("témoignage")
    note = models.PositiveSmallIntegerField(
        "note sur 5", null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    projet = models.ForeignKey(
        Projet, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="temoignages", verbose_name="projet concerné",
    )
    experience = models.ForeignKey(
        Experience, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="temoignages", verbose_name="expérience concernée",
    )
    date = models.DateField("date", null=True, blank=True)
    autorisation_publication = models.BooleanField(
        "l'auteur a autorisé la publication", default=False,
    )
    visible = models.BooleanField("visible", default=False)

    class Meta:
        verbose_name = "témoignage"
        verbose_name_plural = "témoignages"
        ordering = ["ordre", "-date"]

    def clean(self):
        super().clean()
        if self.visible and not self.autorisation_publication:
            raise ValidationError(
                {"visible": "Obtenez l'accord de l'auteur avant de publier son témoignage."}
            )
        verifier_meme_profil(self.profil_id, self.projet, "projet", "Ce projet")
        verifier_meme_profil(self.profil_id, self.experience, "experience", "Cette expérience")

    def __str__(self):
        return f"{self.auteur_nom} — {self.texte[:40]}"


class Service(ElementProfil):
    """Ce que l'utilisateur propose (freelance, consultance…)."""
    CHAMPS_TRADUISIBLES = ("titre", "description", "tarif_indicatif")

    profil = models.ForeignKey(
        Profil, on_delete=models.CASCADE, related_name="services", verbose_name="profil",
    )
    titre = models.CharField("service", max_length=150)
    description = models.TextField("description")
    icone = models.CharField("icône", max_length=60, blank=True)
    tarif_indicatif = models.CharField(
        "tarif indicatif", max_length=100, blank=True,
        help_text="Ex. : à partir de 150 000 FCFA, sur devis…",
    )
    competences = models.ManyToManyField(
        Competence, blank=True, related_name="services", verbose_name="compétences liées",
    )
    actif = models.BooleanField("actif", default=True)

    class Meta:
        verbose_name = "service"
        verbose_name_plural = "services"
        ordering = ["ordre", "titre"]

    def __str__(self):
        return self.titre


class MessageContact(models.Model):
    """Message reçu via le formulaire de contact du portfolio."""

    class Statut(models.TextChoices):
        NOUVEAU = "nouveau", "Nouveau"
        LU = "lu", "Lu"
        REPONDU = "repondu", "Répondu"
        ARCHIVE = "archive", "Archivé"
        SPAM = "spam", "Indésirable"

    portfolio = models.ForeignKey(
        Portfolio, on_delete=models.CASCADE, related_name="messages", verbose_name="portfolio",
    )
    nom = models.CharField("nom", max_length=150)
    email = models.EmailField("e-mail")
    telephone = models.CharField("téléphone", max_length=30, blank=True)
    entreprise = models.CharField("entreprise", max_length=150, blank=True)
    sujet = models.CharField("sujet", max_length=200, blank=True)
    message = models.TextField("message")
    service = models.ForeignKey(
        Service, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="messages", verbose_name="service demandé",
    )
    statut = models.CharField("statut", max_length=10, choices=Statut.choices, default=Statut.NOUVEAU)
    date_reception = models.DateTimeField("reçu le", auto_now_add=True)

    class Meta:
        verbose_name = "message de contact"
        verbose_name_plural = "messages de contact"
        ordering = ["-date_reception"]

    def __str__(self):
        return f"{self.nom} — {self.sujet or self.message[:40]}"


class VisitePortfolio(models.Model):
    """Statistiques simples, sans adresse IP (respect de la vie privée)."""

    class Appareil(models.TextChoices):
        ORDINATEUR = "ordinateur", "Ordinateur"
        MOBILE = "mobile", "Mobile"
        TABLETTE = "tablette", "Tablette"
        INCONNU = "inconnu", "Inconnu"

    portfolio = models.ForeignKey(
        Portfolio, on_delete=models.CASCADE, related_name="visites", verbose_name="portfolio",
    )
    chemin = models.CharField("page visitée", max_length=250)
    projet = models.ForeignKey(
        Projet, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="visites", verbose_name="projet consulté",
    )
    referent = models.CharField("provenance", max_length=250, blank=True)
    pays = models.CharField("pays", max_length=2, blank=True, help_text="Code ISO, ex. : CM")
    appareil = models.CharField(
        "appareil", max_length=12, choices=Appareil.choices, default=Appareil.INCONNU,
    )
    langue = models.CharField("langue affichée", max_length=5, blank=True)
    cv_telecharge = models.BooleanField("CV téléchargé", default=False)
    date = models.DateTimeField("date", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "visite"
        verbose_name_plural = "visites"
        ordering = ["-date"]
        indexes = [models.Index(fields=["portfolio", "date"])]

    def __str__(self):
        return f"{self.portfolio.slug} {self.chemin} ({self.date:%d/%m/%Y})"





class CodeConnexion(models.Model):
    """Un code envoyé par e-mail. On ne garde jamais le code en clair, seulement son empreinte."""

    DUREE = timedelta(minutes=10)
    ESSAIS_MAX = 5

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="codes_connexion"
    )
    code_hache = models.CharField(max_length=128)
    cree_le = models.DateTimeField(auto_now_add=True)
    expire_le = models.DateTimeField()
    essais = models.PositiveSmallIntegerField(default=0)
    utilise = models.BooleanField(default=False)

    class Meta:
        ordering = ["-cree_le"]
        indexes = [models.Index(fields=["utilisateur", "cree_le"])]

    @classmethod
    def creer_pour(cls, utilisateur):
        """Annule les anciens codes, en crée un nouveau et renvoie le code en clair (pour l'e-mail uniquement)."""
        cls.objects.filter(utilisateur=utilisateur, utilise=False).update(utilise=True)
        code = f"{secrets.randbelow(1_000_000):06d}"  # toujours 6 chiffres, de 000000 à 999999
        cls.objects.create(
            utilisateur=utilisateur,
            code_hache=make_password(code),
            expire_le=timezone.now() + cls.DUREE,
        )
        return code

    @property
    def valide(self):
        return not self.utilise and self.essais < self.ESSAIS_MAX and timezone.now() < self.expire_le

    def verifier(self, code):
        """Vrai si le code est bon. Chaque erreur compte un essai ; un bon code ne sert qu'une fois."""
        if not self.valide:
            return False
        if check_password(code, self.code_hache):
            self.utilise = True
            self.save(update_fields=["utilise"])
            return True
        self.essais += 1
        self.save(update_fields=["essais"])
        return False



# =============================================================================
# Contenu d'exemple versé dans un CV (pour pouvoir l'effacer en un clic)
# =============================================================================
class ContenuExemple(models.Model):
    cv = models.ForeignKey("CV", on_delete=models.CASCADE, related_name="contenus_exemple", verbose_name="CV")
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    objet = GenericForeignKey("content_type", "object_id")
    champ = models.CharField("champ du CV", max_length=40, blank=True)   # titre_affiche, resume_affiche
    valeur = models.TextField("texte d'exemple", blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "contenu d'exemple"
        verbose_name_plural = "contenus d'exemple"
        indexes = [models.Index(fields=["cv", "content_type"])]

    def __str__(self):
        return f"Exemple dans {self.cv_id} : {self.champ or self.content_type.model} {self.object_id}"


# =============================================================================
# Analyse d'une offre (une par candidature) : score, mots-clés, exigences, relecture, entretien.
# =============================================================================
class AnalyseOffre(models.Model):
    candidature = models.OneToOneField(Candidature, on_delete=models.CASCADE, related_name="analyse",
                                       verbose_name="candidature")
    cv_source = models.ForeignKey(CV, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                                  verbose_name="CV analysé")
    cv_anglais = models.ForeignKey(CV, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                                   verbose_name="version anglaise")
    score = models.PositiveSmallIntegerField("score d'adéquation", default=0)
    resultat = models.JSONField("analyse", default=dict, blank=True)
    recruteur = models.JSONField("relecture recruteur", default=dict, blank=True)
    entretien = models.JSONField("préparation à l'entretien", default=dict, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "analyse d'offre"
        verbose_name_plural = "analyses d'offres"

    def __str__(self):
        return f"{self.candidature} : {self.score} %"




class ImportCV(models.Model):
    """CV déposé (ou CV EasyCareer) passé à la relecture : audit, corrections, données extraites."""
    profil = models.ForeignKey(Profil, on_delete=models.CASCADE, related_name="imports_cv", verbose_name="profil")
    nom_fichier = models.CharField("fichier", max_length=200, blank=True)
    cv_source = models.ForeignKey(CV, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                                  verbose_name="CV EasyCareer relu")
    texte = models.TextField("texte du CV", blank=True)
    score = models.PositiveSmallIntegerField("note", default=0)
    resultat = models.JSONField("audit", default=dict, blank=True)
    applique = models.JSONField("ce qui a été importé ou corrigé", default=dict, blank=True)
    cv_cree = models.ForeignKey(CV, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                                verbose_name="CV corrigé créé")
    date_creation = models.DateTimeField("déposé le", auto_now_add=True)

    class Meta:
        verbose_name = "CV importé"
        verbose_name_plural = "CV importés"
        ordering = ["-date_creation"]

    def __str__(self):
        return f"{self.nom_fichier or self.cv_source or 'CV'} ({self.score}/100)"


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
    mois = models.CharField("mois", max_length=7)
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


    # =============================================================================
# 5. THÈMES DE PORTFOLIO (studio) ET MÉDIAS
# =============================================================================

class ThemePortfolio(Horodatage):
    """Thème conçu dans le studio puis publié pour les utilisateurs."""

    class Statut(models.TextChoices):
        BROUILLON = "brouillon", "Brouillon"
        PUBLIE = "publie", "Publié"
        RETIRE = "retire", "Retiré"

    nom = models.CharField("nom", max_length=80)
    slug = models.SlugField("identifiant", max_length=80, unique=True)
    secteur = models.CharField("secteur", max_length=120, blank=True)
    mots_cles = models.CharField("mots-clés", max_length=300, blank=True)
    description = models.CharField("description", max_length=250, blank=True)
    famille = models.CharField("famille de départ", max_length=20, default="dossier")

    # Brouillon (édité dans le studio)
    html = models.TextField("gabarit HTML (brouillon)", blank=True)
    css = models.TextField("feuille de style (brouillon)", blank=True)
    js = models.TextField("script (brouillon)", blank=True)
    reglages = models.JSONField("réglages (brouillon)", default=dict, blank=True)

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

    theme = models.ForeignKey(ThemePortfolio, on_delete=models.CASCADE, related_name="versions", verbose_name="thème")
    numero = models.PositiveIntegerField("numéro")
    html = models.TextField(blank=True)
    css = models.TextField(blank=True)
    js = models.TextField(blank=True)
    reglages = models.JSONField(default=dict, blank=True)
    note = models.CharField("note de version", max_length=200, blank=True)
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    date = models.DateTimeField("date", auto_now_add=True)

    class Meta:
        verbose_name = "version de thème"
        verbose_name_plural = "versions de thème"
        ordering = ["theme", "-numero"]
        constraints = [models.UniqueConstraint(fields=["theme", "numero"], name="version_theme_unique")]

    def __str__(self):
        return f"{self.theme.nom} v{self.numero}"


class MediaPortfolio(models.Model):
    """Photo ou vidéo : vidéo de présentation, galerie, ou média d'un projet."""

    class Emplacement(models.TextChoices):
        PRESENTATION = "presentation", "Vidéo de présentation"
        GALERIE = "galerie", "Galerie"
        PROJET = "projet", "Projet"

    class Genre(models.TextChoices):
        PHOTO = "photo", "Photo"
        VIDEO = "video", "Vidéo"

    portfolio = models.ForeignKey(Portfolio, on_delete=models.CASCADE, related_name="medias", verbose_name="portfolio")
    projet = models.ForeignKey(Projet, on_delete=models.CASCADE, null=True, blank=True,
                               related_name="medias", verbose_name="projet")
    emplacement = models.CharField("emplacement", max_length=12, choices=Emplacement.choices, default=Emplacement.GALERIE)
    genre = models.CharField("type", max_length=6, choices=Genre.choices, default=Genre.PHOTO)
    fichier = models.FileField("fichier", upload_to="portfolios/medias/", blank=True)
    lien = models.URLField("lien (YouTube, Vimeo…)", blank=True)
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
# =============================================================================
# Studio des lettres : mises en page conçues par l'administrateur
# =============================================================================
class ThemeLettre(Horodatage):
    """Mise en page de lettre de motivation conçue dans le studio, puis publiée pour les utilisateurs."""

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



# =============================================================================
# E-mails automatiques : chacun ne part qu'une fois
# =============================================================================
class CourrielEnvoye(models.Model):
    """Trace des e-mails automatiques : un seul envoi par (utilisateur, genre, clé).
    Le genre « desinscription » retient qu'un utilisateur ne veut plus les conseils."""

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


# =============================================================================
# Pages publiques pour Google : exemples de CV et de lettres
# =============================================================================
class PageExemple(Horodatage):
    """« Exemple de CV de comptable au Cameroun », « Lettre pour un concours »… publiée depuis l'admin."""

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