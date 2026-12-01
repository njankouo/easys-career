# =============================================================================
# À coller À LA FIN de career_app/admin.py (le fichier peut déjà contenir vos
# propres admin.site.register : ils sont conservés, ce bloc ne les touche pas).
#
# 1. Admin soigné pour les modèles conçus par l'équipe (lettres, thèmes).
# 2. Enregistrement automatique de TOUS les autres modèles de l'application,
#    avec colonnes, recherche et filtres déduits des champs. Un nouveau modèle
#    apparaît donc dans l'admin sans rien écrire de plus.
# =============================================================================
from django.apps import apps as _apps
from django.contrib import admin as _admin
from django.db import models as _m

from . import models as _modeles


def _enregistrer(modele, classe):
    if not _admin.site.is_registered(modele):
        _admin.site.register(modele, classe)


if hasattr(_modeles, "ThemeLettre"):
    class VersionThemeLettreInline(_admin.TabularInline):
        model = _modeles.VersionThemeLettre
        extra = 0
        fields = ("numero", "note", "auteur", "date")
        readonly_fields = fields
        can_delete = False

    class ThemeLettreAdmin(_admin.ModelAdmin):
        list_display = ("nom", "statut", "version", "est_premium", "ordre", "date_publication")
        list_filter = ("statut", "est_premium")
        list_editable = ("ordre", "est_premium")
        search_fields = ("nom", "slug", "description", "usage")
        prepopulated_fields = {"slug": ("nom",)}
        readonly_fields = ("version", "date_publication")
        inlines = [VersionThemeLettreInline]

    _enregistrer(_modeles.ThemeLettre, ThemeLettreAdmin)

if hasattr(_modeles, "ThemePortfolio"):
    class ThemePortfolioAdmin(_admin.ModelAdmin):
        list_display = [c for c in ("nom", "statut", "version", "est_premium", "ordre") if hasattr(_modeles.ThemePortfolio, c)]
        list_filter = [c for c in ("statut", "est_premium") if hasattr(_modeles.ThemePortfolio, c)]
        search_fields = ("nom", "slug")

    _enregistrer(_modeles.ThemePortfolio, ThemePortfolioAdmin)


_TEXTES = (_m.CharField, _m.EmailField, _m.SlugField)
_FILTRES = (_m.BooleanField,)


def _admin_auto(modele):
    champs = [f for f in modele._meta.get_fields() if getattr(f, "concrete", False) and not f.many_to_many]
    affichage = ["__str__"] + [f.name for f in champs
                               if not f.primary_key and isinstance(f, (_m.CharField, _m.BooleanField, _m.IntegerField,
                                                                       _m.DateField, _m.ForeignKey))
                               and not isinstance(f, _m.TextField)][:5]
    recherche = [f.name for f in champs if isinstance(f, _TEXTES)][:4]
    filtres = [f.name for f in champs if isinstance(f, _FILTRES) or (isinstance(f, _m.CharField) and f.choices)][:4]
    dates = [f.name for f in champs if isinstance(f, _m.DateTimeField)]
    attrs = {"list_display": affichage, "search_fields": recherche, "list_filter": filtres,
             "list_per_page": 50, "show_full_result_count": False,
             "raw_id_fields": [f.name for f in champs if isinstance(f, _m.ForeignKey)]}
    if dates:
        attrs["date_hierarchy"] = dates[0]
    return type(f"{modele.__name__}AdminAuto", (_admin.ModelAdmin,), attrs)


for _modele in _apps.get_app_config(_modeles.__name__.split(".")[0]).get_models():
    if not _modele._meta.abstract and not _admin.site.is_registered(_modele):
        _admin.site.register(_modele, _admin_auto(_modele))
