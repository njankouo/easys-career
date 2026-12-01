"""
Centre d'administration : tous les liens d'administration en un seul endroit.

- EspaceAdminView remplace l'ancienne EspaceAdmin (même gabarit admin.html,
  mêmes variables) et ajoute :
    liens_studios  : les studios de conception (CV, code libre, lettres, portfolio)
    liens_admin    : chaque modèle déclaré dans l'admin Django, groupé par application
    compteurs      : chiffres réels (modèles publiés, brouillons, utilisateurs…)
- Réservé aux superutilisateurs (les autres reçoivent une 404, la page n'existe pas pour eux).
- Une route manquante n'empêche jamais la page de s'afficher : le lien est simplement omis.
"""
from django.apps import apps
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.http import Http404
from django.urls import NoReverseMatch, reverse
from django.views import View
from django.views.generic import TemplateView


def _url(nom, *args):
    try:
        return reverse(nom, args=args)
    except NoReverseMatch:
        return ""


def _compte(nom_modele, **filtre):
    try:
        modele = apps.get_model("career_app" if apps.is_installed("career_app") else "cv", nom_modele)
    except (LookupError, ValueError):
        for conf in apps.get_app_configs():
            try:
                modele = conf.get_model(nom_modele)
                break
            except LookupError:
                continue
        else:
            return None
    try:
        return modele.objects.filter(**filtre).count()
    except Exception:
        return None


STUDIOS = [
    # (clé, titre, description, route, route secondaire, libellé secondaire)
    ("cv", "Modèles de CV", "Éditeur visuel par blocs, et code libre HTML/CSS pour un design sans limite.",
     "studio-modeles", "studio-modele-nouveau", "Nouveau modèle"),
    ("lettres", "Mises en page de lettres", "Concevoir, contrôler et publier les lettres de motivation.",
     "studio-lettres", "studio-lettre-nouveau", "Nouvelle mise en page"),
    ("portfolio", "Thèmes de portfolio", "Sites complets en HTML, CSS et JS, publiés pour tous les profils.",
     "studio-themes", "studio-theme-nouveau", "Nouveau thème"),
]

AUTRES = [
    ("Admin Django (accueil)", "admin:index"),
    ("Utilisateurs", "admin:auth_user_changelist"),
    ("Groupes et permissions", "admin:auth_group_changelist"),
    ("Offre Premium", "premium"),
    ("Pages pour Google", "admin:{app}_pageexemple_changelist"),
    ("Exemples publics", "exemples"),
    ("Mon espace", "espace-utilisateur"),
]


def liens_studios():
    sortie = []
    for cle, titre, desc, route, route2, lib2 in STUDIOS:
        url = _url(route)
        if url:
            sortie.append({"cle": cle, "titre": titre, "description": desc, "url": url,
                           "url_nouveau": _url(route2), "libelle_nouveau": lib2})
    return sortie


def liens_admin(request):
    """Tous les modèles enregistrés dans l'admin Django, groupés par application."""
    groupes = {}
    for modele, modele_admin in admin.site._registry.items():
        if not modele_admin.has_module_permission(request):
            continue
        meta = modele._meta
        url = _url(f"admin:{meta.app_label}_{meta.model_name}_changelist")
        if not url:
            continue
        g = groupes.setdefault(meta.app_label, {"app": apps.get_app_config(meta.app_label).verbose_name, "modeles": []})
        try:
            nombre = modele._default_manager.count()
        except Exception:
            nombre = None
        g["modeles"].append({"nom": str(meta.verbose_name_plural).capitalize(), "url": url,
                             "ajout": _url(f"admin:{meta.app_label}_{meta.model_name}_add"), "nombre": nombre})
    resultat = sorted(groupes.values(), key=lambda g: str(g["app"]))
    for g in resultat:
        g["modeles"].sort(key=lambda m: m["nom"])
    return resultat


class SuperUtilisateurMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_superuser

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            raise Http404
        return super().handle_no_permission()


class EspaceAdminView(SuperUtilisateurMixin, TemplateView):
    template_name = "admin.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["liens_studios"] = liens_studios()
        ctx["liens_admin"] = liens_admin(self.request)
        app = apps.get_containing_app_config(type(self).__module__).label
        ctx["liens_autres"] = [{"titre": t, "url": u} for t, r in AUTRES if (u := _url(r.replace("{app}", app)))]
        from .tableau_admin import tableau
        ctx["tableau"] = tableau(self.request)          # chiffres réels du tableau de bord
        ctx["compteurs"] = {
            "utilisateurs": get_user_model().objects.count(),
            "modeles_cv": _compte("ModeleCV"),
            "lettres_publiees": _compte("ThemeLettre", statut="publie"),
            "lettres_brouillons": _compte("ThemeLettre", statut="brouillon"),
            "themes_publies": _compte("ThemePortfolio", statut="publie"),
            "themes_brouillons": _compte("ThemePortfolio", statut="brouillon"),
        }
        return ctx


class EspaceAdminActionView(SuperUtilisateurMixin, View):
    """Actions réelles depuis la fiche utilisateur du tableau de bord : Premium offert, suspension, réactivation.
    Chaque action est inscrite dans l'historique de l'admin Django (visible dans le journal)."""

    def post(self, request):
        import json
        from datetime import timedelta
        from django.contrib.admin.models import CHANGE, LogEntry
        from django.contrib.contenttypes.models import ContentType
        from django.http import JsonResponse
        from django.utils import timezone
        try:
            d = json.loads(request.body or b"{}")
        except ValueError:
            d = {}
        U = get_user_model()
        u = U.objects.filter(pk=d.get("id")).first()
        if not u:
            return JsonResponse({"ok": False, "erreur": "Compte introuvable."}, status=404)
        action = d.get("action")
        if action in ("suspendre", "reactiver"):
            if u.pk == request.user.pk:
                return JsonResponse({"ok": False, "erreur": "Vous ne pouvez pas suspendre votre propre compte."}, status=400)
            u.is_active = action == "reactiver"
            u.save(update_fields=["is_active"])
            message = f"Compte de {u.get_full_name() or u.username} {'réactivé' if u.is_active else 'suspendu'}"
        elif action == "offrir_premium":
            Abonnement = apps.get_model(apps.get_containing_app_config(type(self).__module__).label, "Abonnement")
            debut = max([timezone.now()] + list(Abonnement.objects.filter(utilisateur=u, fin__gt=timezone.now()).values_list("fin", flat=True)))
            Abonnement.objects.create(utilisateur=u, formule="offert", debut=debut, fin=debut + timedelta(days=30))
            message = f"1 mois de Premium offert à {u.get_full_name() or u.username}"
        else:
            return JsonResponse({"ok": False, "erreur": "Action inconnue."}, status=400)
        LogEntry.objects.create(user_id=request.user.pk, content_type=ContentType.objects.get_for_model(U), object_id=str(u.pk),
                                object_repr=str(u)[:200], action_flag=CHANGE, change_message=message)
        return JsonResponse({"ok": True, "message": message})
