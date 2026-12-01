"""24. CODE LIBRE DES MODÈLES DE CV (équipe du studio des modèles : user.is_staff)

    GET  studio/modeles/<pk>/code/            éditeur HTML / CSS + aperçu A4 (CV d'exemple débutant, confirmé, senior)
    POST studio/modeles/<pk>/code/            enregistre ; « actif » bascule le modèle en code libre
    GET  studio/modeles/<pk>/code/apercu/     rendu du code non enregistré (POST) ou enregistré (GET)

Le code libre n'a aucune limite : colonnes, couleurs, marges, plusieurs pages, frises, graphiques en SVG…
L'éditeur visuel reste disponible : désactiver le code libre rend le modèle à l'éditeur visuel.
"""
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.template import engines
from django.template.loader import get_template
from django.views import View

from . import themes as th
from .chargeur_modeles import injecter_css
from .modeles_cv import NIVEAUX_EXEMPLE, cv_exemple
from .models import ModeleCV
from .structure_cv import contexte_rendu
from .views import EspaceUtilisateur, TEMPLATE_MOTEUR, _json_requete

VARIABLES_CV = [
    ("cv.titre_final / cv.resume_final", "Titre et résumé du CV"),
    ("profil.photo / profil.telephone / profil.email_public / profil.ville", "Identité et coordonnées"),
    ("profil.utilisateur.get_full_name", "Nom complet"),
    ("cv.couleur_finale / cv.couleur_secondaire_finale", "Couleurs choisies par l'utilisateur (ou celles du modèle)"),
    ("cv.police_titres_finale / cv.police_texte_finale", "Polices"),
    ("cv.taille_page / cv.densite / cv.taille_texte", "Format A4 ou lettre, densité, taille du texte"),
    ("cv.afficher_photo / cv.afficher_coordonnees / cv.afficher_niveaux", "Choix d'affichage de l'utilisateur"),
    ("cv.sections_visibles", "Sections dans l'ordre choisi : s.type, s.titre_affiche"),
    ("cv.experiences_affichees", "e.affiche.poste, e.entreprise, e.date_debut, e.date_fin, e.en_cours, e.affiche.missions, e.realisations_affichees"),
    ("cv.formations_affichees", "f.affiche.diplome, f.etablissement, f.date_debut, f.date_fin"),
    ("cv.competences_affichees", "c.affiche.nom, c.niveau (1 à 4), c.get_niveau_display, c.get_categorie_display"),
    ("cv.projets_affiches / cv.certifications_affichees", "Projets et certifications"),
    ("o.fmt_date", "Format de date du modèle : {{ e.date_debut|date:o.fmt_date }}"),
    ("{% include \"cv/modeles/_section.html\" %}", "Rendu standard d'une section (dans {% for s in cv.sections_visibles %})"),
]


class EquipeMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_staff or self.request.user.is_superuser

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            raise Http404
        return super().handle_no_permission()

    def modele(self):
        return get_object_or_404(ModeleCV, pk=self.kwargs["pk"])


def code_de(modele):
    code = dict((modele.options or {}).get("code") or {})
    if not code.get("html"):
        try:
            code["html"] = get_template("cv/modeles/classique.html").template.source
        except Exception:
            code["html"] = ""
    code.setdefault("css", "")
    return code


def rendre_code(modele, html, css, niveau="confirme", request=None):
    cv, profil = cv_exemple(modele, niveau)
    ctx = {"cv": cv, "profil": profil, "modele": modele, **contexte_rendu(modele, cv, ordre_structure=True)}
    if "{% extends" in html:
        raise th.ErreurTheme("Le code libre doit être une page complète, sans {% extends %}.")
    try:
        gabarit = engines["django"].from_string(html)
        return injecter_css(gabarit.render(ctx, request), css)
    except th.ErreurTheme:
        raise
    except Exception as e:
        info = getattr(e, "template_debug", None) or {}
        raise th.ErreurTheme(f"{type(e).__name__} : {e}", info.get("line"))


class CVCodeView(EquipeMixin, EspaceUtilisateur):
    template_name = "studio/cv_code.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        m = self.modele()
        code = code_de(m)
        ctx.update(page="studio-modeles", modele=m, donnees={"html": code["html"], "css": code["css"]},
                   actif=str(m.template or "").startswith("db:"), niveaux=NIVEAUX_EXEMPLE, variables=VARIABLES_CV)
        return ctx

    def post(self, request, pk):
        m = self.modele()
        d = _json_requete(request)
        html, css = d.get("html", ""), d.get("css", "")
        erreur = None
        try:
            rendre_code(m, html, css)
        except th.ErreurTheme as e:
            erreur = {"message": e.message, "ligne": e.ligne}
        if erreur and d.get("actif"):
            return JsonResponse({"ok": False, "erreur": erreur, "message": "Corrigez l'erreur avant d'activer le code libre."}, status=400)
        m.options = {**(m.options or {}), "code": {"html": html, "css": css}}
        if d.get("actif"):
            m.template = f"db:cv/{m.slug}"
        elif str(m.template or "").startswith("db:"):
            m.template = TEMPLATE_MOTEUR
        m.save(update_fields=["options", "template"])
        return JsonResponse({"ok": True, "erreur": erreur, "actif": m.template.startswith("db:"),
                             "message": "Code enregistré" + (" et actif pour ce modèle" if m.template.startswith("db:") else " (le modèle utilise encore l'éditeur visuel)")})


class CVCodeApercuView(EquipeMixin, View):
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)

    def rendre(self, request, html, css):
        m = self.modele()
        niveau = request.GET.get("niveau", "confirme")
        try:
            return HttpResponse(rendre_code(m, html, css, niveau if niveau in dict(NIVEAUX_EXEMPLE) else "confirme", request))
        except th.ErreurTheme as e:
            lignes = html.splitlines()
            debut = max(0, (e.ligne or 1) - 4)
            return render(request, "studio/_erreur_theme.html",
                          {"erreur": e, "extrait": [(i + 1, lignes[i]) for i in range(debut, min(len(lignes), debut + 7))]})

    def get(self, request, pk):
        code = code_de(self.modele())
        return self.rendre(request, code["html"], code["css"])

    def post(self, request, pk):
        d = _json_requete(request)
        return self.rendre(request, d.get("html", ""), d.get("css", ""))
