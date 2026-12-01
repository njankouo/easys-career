# =============================================================================
# 21. PORTFOLIO  → à coller dans career_app/urls.py
#     (en haut du fichier :  from . import views_portfolio as vp)
# =============================================================================
    # ---- Gestion (connecté)
    path("portfolio/", vp.PortfolioGestionView.as_view(), name="portfolio-gestion"),
    path("portfolio/enregistrer/", vp.PortfolioEnregistrerView.as_view(), name="portfolio-enregistrer"),
    path("portfolio/sections/", vp.PortfolioSectionsView.as_view(), name="portfolio-sections"),
    path("portfolio/publier/", vp.PortfolioPublierView.as_view(), name="portfolio-publier"),
    path("portfolio/apercu/", vp.PortfolioApercuView.as_view(), name="portfolio-apercu"),
    path("portfolio/qr.png", vp.PortfolioQRView.as_view(), name="portfolio-qr"),
    path("portfolio/projets/nouveau/", vp.ProjetPortfolioView.as_view(), name="portfolio-projet-nouveau"),
    path("portfolio/projets/ordre/", vp.ProjetsOrdreView.as_view(), name="portfolio-projets-ordre"),
    path("portfolio/projets/<int:pk>/", vp.ProjetPortfolioView.as_view(), name="portfolio-projet"),
    path("portfolio/projets/<int:pk>/images/", vp.ProjetImagesView.as_view(), name="portfolio-projet-images"),
    path("portfolio/projets/<int:pk>/<str:action>/", vp.ProjetActionView.as_view(), name="portfolio-projet-action"),
    path("portfolio/images/<int:pk>/<str:action>/", vp.ImageProjetActionView.as_view(), name="portfolio-image-action"),
    path("portfolio/messages/<int:pk>/", vp.MessageStatutView.as_view(), name="portfolio-message"),
    path("portfolio/temoignages/<str:action>/", vp.TemoignageGestionView.as_view(), name="portfolio-temoignage"),
    path("portfolio/temoignages/<int:pk>/<str:action>/", vp.TemoignageGestionView.as_view(), name="portfolio-temoignage-action"),
    path("portfolio/services/", vp.ServiceGestionView.as_view(), name="portfolio-service"),
    path("portfolio/services/<int:pk>/", vp.ServiceGestionView.as_view(), name="portfolio-service-modifier"),
    path("portfolio/services/<int:pk>/supprimer/", vp.ServiceGestionView.as_view(), {"supprimer": True}, name="portfolio-service-supprimer"),

    # ---- Site public (sans connexion)
    path("p/<slug:slug>/", vp.PortfolioPublicView.as_view(), name="portfolio-public"),
    path("p/<slug:slug>/projets/<slug:projet>/", vp.ProjetPublicView.as_view(), name="portfolio-projet-public"),
    path("p/<slug:slug>/contact/", vp.ContactPublicView.as_view(), name="portfolio-contact"),
    path("p/<slug:slug>/cv/", vp.CVPortfolioView.as_view(), name="portfolio-cv"),
    path("p/<slug:slug>/contact.vcf", vp.VCardView.as_view(), name="portfolio-vcard"),
    path("temoignage/<str:jeton>/", vp.TemoignageEcrireView.as_view(), name="temoignage-ecrire"),
    path("portfolio/modele/", vp.ModeleAppliquerView.as_view(), name="portfolio-modele"),
    path("p/<slug:slug>/carte-<str:format_>.png", vp.CartePartageView.as_view(), name="portfolio-carte"),
    path("p/<slug:slug>/pdf/", vp.PortfolioPDFView.as_view(), name="portfolio-pdf"),
    path("portfolio/cv/", vp.PortfolioCVsView.as_view(), name="portfolio-cvs"),
    path("portfolio/medias/", vp.MediaAjouterView.as_view(), name="portfolio-media-ajouter"),
    path("portfolio/medias/<int:pk>/<str:action>/", vp.MediaActionView.as_view(), name="portfolio-media-action"),
    path("p/<slug:slug>/cv/<int:cv_id>/", vp.CVPublieView.as_view(), name="portfolio-cv-n"),
    path("p/<slug:slug>/cv/<int:cv_id>/apercu.png", vp.CVImagePublieeView.as_view(), name="portfolio-cv-image"),

# =============================================================================
# 22. STUDIO DES THÈMES  (en haut :  from . import views_themes as vt)
# =============================================================================
    path("studio/themes/", vt.ThemesStudioView.as_view(), name="studio-themes"),
    path("studio/themes/nouveau/", vt.ThemeNouveauView.as_view(), name="studio-theme-nouveau"),
    path("studio/themes/importer/", vt.ThemeImporterView.as_view(), name="studio-theme-importer"),
    path("studio/themes/<int:pk>/", vt.ThemeEditView.as_view(), name="studio-theme"),
    path("studio/themes/<int:pk>/enregistrer/", vt.ThemeEnregistrerView.as_view(), name="studio-theme-enregistrer"),
    path("studio/themes/<int:pk>/apercu/", vt.ThemeApercuView.as_view(), name="studio-theme-apercu"),
    path("studio/themes/<int:pk>/controler/", vt.ThemeControlerView.as_view(), name="studio-theme-controler"),
    path("studio/themes/<int:pk>/publier/", vt.ThemePublierView.as_view(), name="studio-theme-publier"),
    path("studio/themes/<int:pk>/versions/", vt.ThemeVersionsView.as_view(), name="studio-theme-versions"),
    path("studio/themes/<int:pk>/versions/<int:numero>/restaurer/", vt.ThemeVersionsView.as_view(), name="studio-theme-restaurer"),
    path("studio/themes/<int:pk>/exporter/", vt.ThemeExporterView.as_view(), name="studio-theme-exporter"),
    path("studio/themes/<int:pk>/<str:action>/", vt.ThemeActionView.as_view(), name="studio-theme-action"),
