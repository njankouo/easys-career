# =============================================================================
# 22. STUDIO DES LETTRES + CODE LIBRE DES CV + CENTRE D'ADMINISTRATION
#     → à coller dans career_app/urls.py, dans urlpatterns
#     En haut du fichier :
#         from . import views_lettres_studio as vl
#         from . import views_cv_code as vc
#         from . import views_admin as va
# =============================================================================
    # ---- Studio des mises en page de lettres (administrateur)
    path("studio/lettres/", vl.LettresStudioView.as_view(), name="studio-lettres"),
    path("studio/lettres/nouvelle/", vl.LettreThemeNouveauView.as_view(), name="studio-lettre-nouveau"),
    path("studio/lettres/importer/", vl.LettreThemeImporterView.as_view(), name="studio-lettre-importer"),
    path("studio/lettres/<int:pk>/", vl.LettreThemeEditView.as_view(), name="studio-lettre"),
    path("studio/lettres/<int:pk>/enregistrer/", vl.LettreThemeEnregistrerView.as_view(), name="studio-lettre-enregistrer"),
    path("studio/lettres/<int:pk>/apercu/", vl.LettreThemeApercuView.as_view(), name="studio-lettre-apercu"),
    path("studio/lettres/<int:pk>/controler/", vl.LettreThemeControlerView.as_view(), name="studio-lettre-controler"),
    path("studio/lettres/<int:pk>/publier/", vl.LettreThemePublierView.as_view(), name="studio-lettre-publier"),
    path("studio/lettres/<int:pk>/exporter/", vl.LettreThemeExporterView.as_view(), name="studio-lettre-exporter"),
    path("studio/lettres/<int:pk>/versions/<int:numero>/restaurer/", vl.LettreThemeRestaurerView.as_view(), name="studio-lettre-restaurer"),
    # ---- Éditeur visuel des lettres (sans code)
    path("studio/lettres/<int:pk>/visuel/", vl.LettreVisuelView.as_view(), name="studio-lettre-visuel"),
    path("studio/lettres/<int:pk>/visuel/enregistrer/", vl.LettreVisuelEnregistrerView.as_view(), name="studio-lettre-visuel-enregistrer"),
    path("studio/lettres/<int:pk>/visuel/apercu/", vl.LettreVisuelApercuView.as_view(), name="studio-lettre-visuel-apercu"),
    path("studio/lettres/<int:pk>/visuel/code/", vl.LettreVisuelCodeView.as_view(), name="studio-lettre-visuel-code"),
    path("studio/lettres/<int:pk>/visuel/repartir/", vl.LettreVisuelRepartirView.as_view(), name="studio-lettre-visuel-repartir"),
    path("studio/lettres/<int:pk>/<str:action>/", vl.LettreThemeActionView.as_view(), name="studio-lettre-action"),

    # ---- Côté utilisateur : choisir la mise en page de sa lettre
    path("lettres/mises-en-page/", vl.LettresMisesEnPageView.as_view(), name="lettres-mises-en-page"),
    path("lettres/<int:pk>/mise-en-page/", vl.LettreMiseEnPageView.as_view(), name="lettre-mise-en-page"),
    path("lettres/modeles/", vl.LettresModelesView.as_view(), name="lettres-modeles"),
    path("lettres/modeles/<str:slug>/apercu/", vl.LettreModeleApercuView.as_view(), name="lettre-modele-apercu"),

    # ---- Code libre d'un modèle de CV (aucune limite de design)
    path("studio/modeles/<int:pk>/code/", vc.CVCodeView.as_view(), name="studio-modele-code"),
    path("studio/modeles/<int:pk>/code/apercu/", vc.CVCodeApercuView.as_view(), name="studio-modele-code-apercu"),
