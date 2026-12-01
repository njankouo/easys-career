"""Administration Django d'EasyCareer : toutes les tables, avec les liens vers les studios.

- Chaque modèle de career_app apparaît dans /admin/, rangé, filtrable et cherchable.
- Les modèles conçus par l'équipe (CV, lettres, thèmes de portfolio) ont un lien direct
  vers leur studio, et les documents des utilisateurs un lien vers leur aperçu et leur PDF.
- Le fichier ne plante jamais au démarrage : un champ ou un modèle absent de votre
  models.py est simplement ignoré. Un nouveau modèle apparaît tout seul (fin du fichier).
"""
from django.apps import apps
from django.contrib import admin, messages
from django.db import models as m
from django.urls import NoReverseMatch, reverse
from django.utils.html import format_html, format_html_join

from . import models as modeles

try:                                           # connecte les e-mails automatiques (bienvenue…)
    from . import courriels  # noqa: F401
except Exception:
    pass

# -----------------------------------------------------------------------------
# En-tête du site d'administration
# -----------------------------------------------------------------------------
admin.site.site_header = "EasyCareer · administration"
admin.site.site_title = "EasyCareer"
admin.site.index_title = "Toutes les données"
admin.site.site_url = "/espace-administrateur/"      # « Voir le site » ouvre le centre d'administration


# -----------------------------------------------------------------------------
# Outils
# -----------------------------------------------------------------------------
def _modele(nom):
    return getattr(modeles, nom, None)


def _champs(modele, noms):
    """Garde seulement les champs qui existent vraiment sur le modèle."""
    existants = {f.name for f in modele._meta.get_fields()}
    return [n for n in noms if n.split("__")[0] in existants]


def _url(nom, *args):
    try:
        return reverse(nom, args=args)
    except NoReverseMatch:
        return ""


def _liens(*paires):
    """Petits liens « Studio · Aperçu · PDF » dans une colonne de la liste."""
    paires = [(t, u) for t, u in paires if u]
    if not paires:
        return "—"
    return format_html_join(" · ", '<a href="{}" target="_blank" rel="noopener">{}</a>', ((u, t) for t, u in paires))


def enregistrer(nom, **options):
    """Enregistre un modèle avec un admin construit à partir des champs disponibles."""
    modele = _modele(nom)
    if modele is None or admin.site.is_registered(modele):
        return None
    attrs = {"list_per_page": 50, "show_full_result_count": False}
    for cle in ("list_display", "list_filter", "search_fields", "readonly_fields", "list_editable",
                "autocomplete_fields", "raw_id_fields", "ordering"):
        if cle in options:
            valeurs = options.pop(cle)
            if cle == "list_display":
                attrs[cle] = [v for v in valeurs if callable(v) or v == "__str__" or v in options
                              or v in _champs(modele, [v])]
            else:
                attrs[cle] = _champs(modele, valeurs)
    if "date_hierarchy" in options:
        dh = options.pop("date_hierarchy")
        if _champs(modele, [dh]):
            attrs["date_hierarchy"] = dh
    if attrs.get("list_editable"):
        attrs["list_editable"] = [c for c in attrs["list_editable"] if c in attrs.get("list_display", [])][:4]
        if attrs.get("list_display") and attrs["list_display"][0] in attrs["list_editable"]:
            attrs["list_editable"].remove(attrs["list_display"][0])
    attrs.update(options)
    classe = type(f"{nom}Admin", (admin.ModelAdmin,), attrs)
    admin.site.register(modele, classe)
    return classe


def inline(nom, champs, tabulaire=True, lecture_seule=False, **options):
    """Inline construit seulement si le modèle et ses champs existent."""
    modele = _modele(nom)
    if modele is None:
        return None
    attrs = {"model": modele, "extra": 0, "show_change_link": True, "fields": _champs(modele, champs)}
    if lecture_seule:
        attrs.update(readonly_fields=attrs["fields"], can_delete=False, max_num=0)
    attrs.update(options)
    return type(f"{nom}Inline", (admin.TabularInline if tabulaire else admin.StackedInline,), attrs)


def _inlines(*liste):
    return [i for i in liste if i]


# -----------------------------------------------------------------------------
# Actions réutilisables
# -----------------------------------------------------------------------------
def _action_statut(valeur, libelle):
    def action(modeladmin, request, queryset):
        n = queryset.update(statut=valeur)
        modeladmin.message_user(request, f"{n} élément(s) : {libelle.lower()}.", messages.SUCCESS)
    action.short_description = libelle
    action.__name__ = f"statut_{valeur}"
    return action


def _action_booleen(champ, valeur, libelle):
    def action(modeladmin, request, queryset):
        n = queryset.update(**{champ: valeur})
        modeladmin.message_user(request, f"{n} élément(s) : {libelle.lower()}.", messages.SUCCESS)
    action.short_description = libelle
    action.__name__ = f"{champ}_{'oui' if valeur else 'non'}"
    return action


# =============================================================================
# 1. Modèles conçus par l'équipe (studios)
# =============================================================================
@admin.display(description="Studio")
def _liens_modele_cv(obj):
    return _liens(("Éditeur visuel", _url("studio-modele", obj.pk)), ("Code libre", _url("studio-modele-code", obj.pk)))


enregistrer(
    "ModeleCV",
    list_display=["nom", "style", "est_premium", "actif", "ordre", _liens_modele_cv],
    list_filter=["style", "disposition", "est_premium", "actif", "photo_possible"],
    list_editable=["est_premium", "actif", "ordre"],
    search_fields=["nom", "slug", "description"],
    prepopulated_fields={"slug": ("nom",)} if _modele("ModeleCV") and _champs(_modele("ModeleCV"), ["slug"]) else {},
    actions=[_action_booleen("actif", True, "Activer"), _action_booleen("actif", False, "Désactiver"),
             _action_booleen("est_premium", True, "Réserver aux comptes Premium"),
             _action_booleen("est_premium", False, "Ouvrir à tous")],
)


@admin.display(description="Studio")
def _liens_theme_lettre(obj):
    return _liens(("Éditeur visuel", _url("studio-lettre-visuel", obj.pk)), ("Code", _url("studio-lettre", obj.pk) + "?code=1"))


enregistrer(
    "ThemeLettre",
    list_display=["nom", "statut", "version", "est_premium", "ordre", "date_publication", _liens_theme_lettre],
    list_filter=["statut", "est_premium"],
    list_editable=["est_premium", "ordre"],
    search_fields=["nom", "slug", "usage", "description"],
    readonly_fields=["version", "date_publication", "html_publie", "css_publie", "reglages_publies"],
    inlines=_inlines(inline("VersionThemeLettre", ["numero", "note", "auteur", "date"], lecture_seule=True)),
    actions=[_action_statut("retire", "Retirer (n'est plus proposée)"), _action_statut("publie", "Remettre en ligne")],
)


@admin.display(description="Studio")
def _liens_theme_portfolio(obj):
    return _liens(("Ouvrir dans le studio", _url("studio-theme", obj.pk)))


enregistrer(
    "ThemePortfolio",
    list_display=["nom", "secteur", "famille", "statut", "version", "est_premium", "ordre", _liens_theme_portfolio],
    list_filter=["statut", "famille", "secteur", "est_premium"],
    list_editable=["est_premium", "ordre"],
    search_fields=["nom", "slug", "secteur", "mots_cles", "description"],
    readonly_fields=["version", "date_publication", "html_publie", "css_publie", "js_publie", "reglages_publies"],
    inlines=_inlines(inline("VersionThemePortfolio", ["numero", "note", "auteur", "date"], lecture_seule=True)),
    actions=[_action_statut("retire", "Retirer (n'est plus proposé)"), _action_statut("publie", "Remettre en ligne")],
)

enregistrer("VersionThemeLettre", list_display=["theme", "numero", "note", "auteur", "date"],
            list_filter=["theme"], search_fields=["theme__nom", "note"], date_hierarchy="date")
enregistrer("VersionThemePortfolio", list_display=["theme", "numero", "note", "auteur", "date"],
            list_filter=["theme"], search_fields=["theme__nom", "note"], date_hierarchy="date")
enregistrer("ContenuExemple", list_display=["cv", "champ", "content_type"], search_fields=["champ", "valeur"])


@admin.display(description="Page")
def _lien_exemple(obj):
    return _liens(("Voir", obj.get_absolute_url() if obj.publie else ""))


enregistrer(
    "PageExemple",
    list_display=["titre", "genre", "metier", "pays", "publie", "vues", "ordre", _lien_exemple],
    list_filter=["genre", "publie", "pays", "secteur"],
    list_editable=["publie", "ordre"],
    search_fields=["titre", "metier", "pays", "secteur", "slug"],
    prepopulated_fields={"slug": ("titre",)} if _modele("PageExemple") else {},
    readonly_fields=["vues", "date_publication"],
    actions=[_action_booleen("publie", True, "Publier"), _action_booleen("publie", False, "Dépublier")],
)
enregistrer("CourrielEnvoye", list_display=["utilisateur", "genre", "cle", "date"], list_filter=["genre"],
            search_fields=["utilisateur__email", "utilisateur__username"], raw_id_fields=["utilisateur"], date_hierarchy="date")


# =============================================================================
# 2. Utilisateurs et profils
# =============================================================================
enregistrer(
    "Profil",
    list_display=["__str__", "utilisateur", "titre", "telephone", "ville", "pays", "date_creation"],
    list_filter=["langue_principale", "pays"],
    search_fields=["utilisateur__username", "utilisateur__email", "utilisateur__first_name", "utilisateur__last_name",
                   "titre", "telephone", "email_public"],
    raw_id_fields=["utilisateur", "ville", "pays"],
    date_hierarchy="date_creation",
    inlines=_inlines(
        inline("Experience", ["poste", "entreprise", "date_debut", "date_fin", "en_cours", "ordre"]),
        inline("Formation", ["diplome", "etablissement", "date_debut", "date_fin", "ordre"]),
        inline("Competence", ["nom", "groupe", "niveau", "ordre"]),
        inline("Langue", ["nom", "niveau", "ordre"]),
        inline("Certification", ["intitule", "organisme", "date_obtention"]),
    ),
)

_profil = dict(raw_id_fields=["profil"], search_fields=["profil__utilisateur__username", "profil__utilisateur__email"])
enregistrer("Experience", list_display=["poste", "entreprise", "profil", "date_debut", "date_fin", "en_cours"],
            list_filter=["type_contrat", "en_cours"], **{**_profil, "search_fields": _profil["search_fields"] + ["poste", "entreprise"]})
enregistrer("Formation", list_display=["diplome", "etablissement", "profil", "date_debut", "date_fin"],
            **{**_profil, "search_fields": _profil["search_fields"] + ["diplome", "etablissement"]})
enregistrer("Competence", list_display=["nom", "profil", "groupe", "categorie", "niveau"], list_filter=["categorie", "niveau"],
            **{**_profil, "search_fields": _profil["search_fields"] + ["nom"]})
enregistrer("GroupeCompetence", list_display=["nom", "profil", "ordre"], **{**_profil, "search_fields": _profil["search_fields"] + ["nom"]})
enregistrer("Langue", list_display=["nom", "niveau", "profil"], list_filter=["niveau"], **{**_profil, "search_fields": _profil["search_fields"] + ["nom"]})
enregistrer("Certification", list_display=["intitule", "organisme", "profil", "date_obtention", "date_expiration"],
            **{**_profil, "search_fields": _profil["search_fields"] + ["intitule", "organisme"]})
enregistrer("Distinction", list_display=["titre", "decernee_par", "profil", "date"], **_profil)
enregistrer("Publication", list_display=["titre", "type", "editeur", "profil", "date"], list_filter=["type"], **_profil)
enregistrer("Benevolat", list_display=["role", "organisation", "profil", "date_debut", "date_fin"], **_profil)
enregistrer("CentreInteret", list_display=["nom", "profil"], **_profil)
enregistrer("Reference", list_display=["nom_complet", "poste", "entreprise", "profil", "visible"], list_filter=["visible"], **_profil)
enregistrer("SectionPersonnalisee", list_display=["titre", "profil", "ordre"], **_profil,
            inlines=_inlines(inline("ElementSectionPersonnalisee", ["titre", "sous_titre", "date_debut", "date_fin", "ordre"])))
enregistrer("ElementSectionPersonnalisee", list_display=["titre", "section", "ordre"], raw_id_fields=["section"])
enregistrer("CategorieProjet", list_display=["nom", "profil", "ordre"], **_profil)
enregistrer("Projet", list_display=["nom", "profil", "role", "client", "date_debut"], **{**_profil, "search_fields": _profil["search_fields"] + ["nom", "client"]},
            inlines=_inlines(inline("ImageProjet", ["image", "legende", "texte_alternatif", "est_couverture", "ordre"])))
enregistrer("ImageProjet", list_display=["projet", "legende", "est_couverture", "ordre"], raw_id_fields=["projet"])
enregistrer("Realisation", list_display=["texte", "valeur", "unite", "experience", "projet"], raw_id_fields=["experience", "projet"])
enregistrer("Traduction", list_display=["champ", "langue", "content_type", "object_id"], list_filter=["langue", "content_type"],
            search_fields=["texte", "champ"])


# =============================================================================
# 3. Documents des utilisateurs : CV et lettres
# =============================================================================
@admin.display(description="Voir")
def _liens_cv(obj):
    return _liens(("Aperçu", _url("cv-apercu", obj.pk)), ("PDF", _url("cv-pdf", obj.pk) + "?voir=1"))


enregistrer(
    "CV",
    list_display=["titre_interne", "profil", "modele", "langue", "est_principal", "date_modification", _liens_cv],
    list_filter=["modele", "langue", "est_principal", "taille_page", "afficher_photo"],
    search_fields=["titre_interne", "titre_affiche", "profil__utilisateur__username", "profil__utilisateur__email"],
    raw_id_fields=["profil", "modele"],
    date_hierarchy="date_modification",
    inlines=_inlines(inline("SectionCV", ["type", "titre_personnalise", "colonne", "ordre", "visible"])),
)
enregistrer("SectionCV", list_display=["cv", "type", "colonne", "ordre", "visible"], list_filter=["type", "colonne", "visible"], raw_id_fields=["cv"])
enregistrer("ExperienceCV", list_display=["cv", "experience", "poste", "ordre"], raw_id_fields=["cv", "experience"])
enregistrer("ProjetCV", list_display=["cv", "projet", "role", "ordre"], raw_id_fields=["cv", "projet"])


@admin.display(description="Voir")
def _liens_lettre(obj):
    return _liens(("Aperçu", _url("lettre-apercu", obj.pk)), ("PDF", _url("lettre-pdf", obj.pk) + "?voir=1"))


enregistrer(
    "LettreMotivation",
    list_display=["titre", "profil", "entreprise", "poste_vise", "statut", "mise_en_page", "date_modification", _liens_lettre],
    list_filter=["statut", "langue", "mise_en_page", "candidature_spontanee"],
    search_fields=["titre", "entreprise", "poste_vise", "profil__utilisateur__username", "profil__utilisateur__email"],
    raw_id_fields=["profil", "cv", "modele"],
    date_hierarchy="date_modification",
    inlines=_inlines(inline("ParagrapheLettre", ["ordre", "role", "contenu"], tabulaire=False),
                     inline("VersionLettre", ["numero", "commentaire"], lecture_seule=True)),
)
enregistrer("ParagrapheLettre", list_display=["lettre", "ordre", "role"], list_filter=["role"], raw_id_fields=["lettre"])
enregistrer("VersionLettre", list_display=["lettre", "numero", "commentaire"], raw_id_fields=["lettre"])
enregistrer("ModeleLettre", list_display=["nom", "profil", "langue"], list_filter=["langue"], search_fields=["nom", "objet"], raw_id_fields=["profil"])
enregistrer(
    "Candidature",
    list_display=["poste", "entreprise", "profil", "statut", "canal", "date_envoi", "date_relance"],
    list_filter=["statut", "canal"],
    search_fields=["poste", "entreprise", "contact_nom", "contact_email", "profil__utilisateur__username"],
    raw_id_fields=["profil", "cv", "lettre"],
)
enregistrer("AnalyseOffre", list_display=["candidature", "score", "cv_source"], raw_id_fields=["candidature", "cv_source", "cv_anglais"])
enregistrer("ImportCV", list_display=["nom_fichier", "profil", "score", "applique", "date_creation"], list_filter=["applique"],
            search_fields=["nom_fichier", "profil__utilisateur__username"], raw_id_fields=["profil", "cv_source", "cv_cree"])


# =============================================================================
# 4. Portfolios
# =============================================================================
@admin.display(description="Voir")
def _liens_portfolio(obj):
    return _liens(("Site public", _url("portfolio-public", obj.slug) if getattr(obj, "slug", "") else ""))


enregistrer(
    "Portfolio",
    list_display=["slug", "profil", "theme", "est_publie", "date_modification", _liens_portfolio],
    list_filter=["est_publie", "theme"],
    search_fields=["slug", "titre_accueil", "profil__utilisateur__username", "profil__utilisateur__email"],
    raw_id_fields=["profil", "cv_telechargeable"],
    inlines=_inlines(inline("SectionPortfolio", ["type", "titre_personnalise", "ordre", "visible", "dans_menu"]),
                     inline("MediaPortfolio", ["genre", "emplacement", "titre", "fichier", "lien", "ordre"])),
    actions=[_action_booleen("est_publie", False, "Dépublier (signalement)")] if _modele("Portfolio") and _champs(_modele("Portfolio"), ["est_publie"]) else [],
)
enregistrer("SectionPortfolio", list_display=["portfolio", "type", "ordre", "visible", "dans_menu"], list_filter=["type", "visible"], raw_id_fields=["portfolio"])
enregistrer("MediaPortfolio", list_display=["titre", "portfolio", "genre", "emplacement", "ordre"], list_filter=["genre", "emplacement"], raw_id_fields=["portfolio", "projet"])
enregistrer(
    "Temoignage",
    list_display=["auteur_nom", "auteur_entreprise", "profil", "note", "autorisation_publication", "visible"],
    list_filter=["visible", "autorisation_publication", "note"],
    list_editable=["visible"],
    search_fields=["auteur_nom", "auteur_entreprise", "texte"],
    raw_id_fields=["profil", "projet", "experience"],
    actions=[_action_booleen("visible", True, "Publier"), _action_booleen("visible", False, "Masquer")],
)
enregistrer("Service", list_display=["titre", "profil", "tarif_indicatif", "actif"], list_filter=["actif"], raw_id_fields=["profil"], search_fields=["titre"])
enregistrer(
    "MessageContact",
    list_display=["nom", "email", "sujet", "portfolio", "statut", "date_reception"],
    list_filter=["statut"],
    search_fields=["nom", "email", "sujet", "message"],
    raw_id_fields=["portfolio", "service"],
    date_hierarchy="date_reception",
)
enregistrer("VisitePortfolio", list_display=["portfolio", "chemin", "pays", "appareil", "cv_telecharge", "date"],
            list_filter=["appareil", "cv_telecharge", "pays"], raw_id_fields=["portfolio", "projet"], date_hierarchy="date")


# =============================================================================
# 5. Revenus, compte et système
# =============================================================================
@admin.display(description="Reçu")
def _lien_recu(obj):
    return _liens(("Reçu", _url("paiement-recu", obj.reference) if getattr(obj, "reference", "") else ""))


enregistrer(
    "Paiement",
    list_display=["reference", "utilisateur", "formule", "montant", "devise", "moyen", "statut", "date_creation", _lien_recu],
    list_filter=["statut", "formule", "moyen", "fournisseur"],
    search_fields=["reference", "email", "nom_client", "utilisateur__username", "utilisateur__email"],
    raw_id_fields=["utilisateur"],
    readonly_fields=["reference", "donnees", "date_validation"],
    date_hierarchy="date_creation",
)
enregistrer("Abonnement", list_display=["utilisateur", "formule", "debut", "fin"], list_filter=["formule"],
            search_fields=["utilisateur__username", "utilisateur__email"], raw_id_fields=["utilisateur", "paiement"])
enregistrer("UsageAssistant", list_display=["utilisateur", "mois", "compte"], list_filter=["mois"],
            search_fields=["utilisateur__username"], raw_id_fields=["utilisateur"])
enregistrer("Notification", list_display=["titre", "utilisateur", "lue", "date_creation"], list_filter=["lue"],
            search_fields=["titre", "texte", "utilisateur__username"], raw_id_fields=["utilisateur"],
            actions=[_action_booleen("lue", True, "Marquer comme lues")])
enregistrer("Consentement", list_display=["utilisateur", "type", "version", "accepte", "date"], list_filter=["type", "accepte", "version"],
            search_fields=["utilisateur__username", "utilisateur__email"], raw_id_fields=["utilisateur"],
            readonly_fields=["utilisateur", "type", "version", "accepte", "adresse_ip", "date"])
enregistrer("CodeConnexion", list_display=["email", "date_creation"], search_fields=["email"], readonly_fields=["code"])


# =============================================================================
# 6. Filet de sécurité : tout modèle non déclaré ci-dessus apparaît quand même
# =============================================================================
def _admin_auto(modele):
    champs = [f for f in modele._meta.get_fields() if getattr(f, "concrete", False) and not f.many_to_many]
    affichage = ["__str__"] + [f.name for f in champs if not f.primary_key and not isinstance(f, (m.TextField, m.JSONField))
                               and isinstance(f, (m.CharField, m.BooleanField, m.IntegerField, m.DateField, m.ForeignKey))][:5]
    attrs = {
        "list_display": affichage,
        "search_fields": [f.name for f in champs if isinstance(f, (m.CharField, m.EmailField, m.SlugField))][:4],
        "list_filter": [f.name for f in champs if isinstance(f, m.BooleanField) or (isinstance(f, m.CharField) and f.choices)][:4],
        "raw_id_fields": [f.name for f in champs if isinstance(f, m.ForeignKey)],
        "list_per_page": 50, "show_full_result_count": False,
    }
    return type(f"{modele.__name__}AdminAuto", (admin.ModelAdmin,), attrs)


for _m in apps.get_app_config(modeles.__name__.split(".")[0]).get_models():
    if not admin.site.is_registered(_m):
        admin.site.register(_m, _admin_auto(_m))
