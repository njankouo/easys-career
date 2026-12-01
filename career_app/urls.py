from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from . import views_portfolio as vp
from . import views
from .conformite import ia_requise          # demande l'accord avant d'envoyer un document à l'IA
from . import views_themes as vt
from . import views_lettres_studio as vl     # studio des lettres (visuel + code)
from . import views_cv_code as vc           # code libre des modèles de CV
from . import views_admin as va             # centre d'administration
from . import views_courriels as vm         # désinscription des e-mails
from . import views_pwa as vpwa             # application installable
from . import views_public as vpub          # pages publiques pour Google
urlpatterns = [
    # =========================================================================
    # 1. Pages publiques, inscription et connexion
    # =========================================================================
    path('', views.Index.as_view(), name='index'),
    path('login/', views.Login.as_view(), name='login'),
    path('inscription/', views.Inscription.as_view(), name='inscription'),
    path('inscription-user/', views.InscriptionUser.as_view(), name='inscription-user'),
    path('check-email/', views.CheckEmail.as_view(), name='check-email'),
    path("connexion/code/", views.EnvoiCodeView.as_view(), name="envoi-code"),
    path("connexion/verification/", views.VerificationCodeView.as_view(), name="verification-code"),
    path('logout/', views.Logout.as_view(), name='logout'),
    path('search-cities/', views.SearchCities.as_view(), name='search-cities'),

    # =========================================================================
    # 2. Espace utilisateur et profil
    # =========================================================================
    path('espace-utilisateur/', views.EspaceUtilisateur.as_view(), name='espace-utilisateur'),
    path('profil/', views.ProfilView.as_view(), name='profil'),
    path("espace/profil/", views.ProfilView.as_view(), name="espace-profil"),
    path('profil/ancien/', views.Profil.as_view(), name='profil-ancien'),
    path("espace/villes/", views.VillesView.as_view(), name="villes-recherche"),
    path("profil/rubriques/<str:type>/", views.RubriqueListeView.as_view(), name="rubrique-liste"),
    path("profil/rubriques/<str:type>/nouveau/", views.RubriqueFormView.as_view(), name="rubrique-nouveau"),
    path("profil/rubriques/<str:type>/<int:pk>/", views.RubriqueFormView.as_view(), name="rubrique-modifier"),
    path("profil/rubriques/<str:type>/<int:pk>/supprimer/", views.RubriqueSupprimerView.as_view(), name="rubrique-supprimer"),

    # =========================================================================
    # 3. Éditeur de CV
    # =========================================================================
    path('editeur-cv/', views.EditeurView.as_view(), name='editeur-cv'),
    path("cv/editeur/", views.EditeurView.as_view(), name="editeur-cv-principal"),
    path("cv/editeur/<int:pk>/", views.EditeurView.as_view(), name="editeur-cv"),
    path("cv/<int:pk>/enregistrer/", views.EnregistrerCVView.as_view(), name="cv-enregistrer"),
    path("cv/<int:pk>/apercu/", views.ApercuCVView.as_view(), name="cv-apercu"),
    path("cv/<int:pk>/pdf/", views.TelechargerPDFView.as_view(), name="cv-pdf"),
    path("cv/<int:pk>/word/", views.CVWordView.as_view(), name="cv-word"),
    path("cv/<int:pk>/image/", views.CVImageView.as_view(), name="cv-image"),
    path("cv/<int:pk>/robot/", views.CVRobotView.as_view(), name="cv-robot"),
    path("profil/photo/", views.PhotoProfilView.as_view(), name="profil-photo"),
    path("cv/<int:pk>/exemple/", views.ContenuExempleView.as_view(), name="cv-exemple"),
    path("cv/<int:pk>/assistant/", ia_requise(views.AssistantIAView.as_view()), name="cv-assistant"),
    path("cv/modeles/<int:pk>/vignette/", views.ModeleVignetteView.as_view(), name="modele-vignette"),
    path('modeles-cv/', views.ModelView.as_view(), name='ModelView'),

    # Importer et corriger un CV (« Améliorer un document »)
    path("cv/importer/", ia_requise(views.CVImporterView.as_view()), name="cv-importer"),
    path("cv/import/<int:pk>/", views.CVImportView.as_view(), name="cv-import"),
    path("cv/import/<int:pk>/appliquer/", views.CVImportAppliquerView.as_view(), name="cv-import-appliquer"),
    path("cv/<int:pk>/dupliquer/", views.CVDupliquerView.as_view(), name="cv-dupliquer"),
    path("cv/<int:pk>/supprimer/", views.CVSupprimerView.as_view(), name="cv-supprimer"),
    path("cv/<int:pk>/partage/", views.CVPartageView.as_view(), name="cv-partage"),
    path("cv/p/<slug:lien>/", views.CVPublicView.as_view(), name="cv-public"),

    # =========================================================================
    # 4. Candidature assistée par l'IA (offre → rapport de cadrage → CV + lettre)
    # =========================================================================
    path("candidature/nouvelle/", ia_requise(views.CandidatureNouvelleView.as_view()), name="candidature-nouvelle"),
    path("candidature/<int:pk>/", views.CandidatureView.as_view(), name="candidature"),
    path("candidature/<int:pk>/generer/", ia_requise(views.CandidatureGenererView.as_view()), name="candidature-generer"),
    path("offres/analyser/", ia_requise(views.OffreAnalyserView.as_view()), name="offre-analyser"),
    path("offres/<int:pk>/", views.OffreView.as_view(), name="offre"),
    path("offres/<int:pk>/<str:action>/", ia_requise(views.OffreActionView.as_view()), name="offre-action"),

    # =========================================================================
    # 5. Lettres de motivation
    # =========================================================================
    path("lettres/", views.LettresListeView.as_view(), name="lettres-liste"),
    path("lettres/nouvelle/", ia_requise(views.LettreNouvelleView.as_view()), name="lettre-nouvelle"),
    path("lettres/<int:pk>/", views.LettreEditView.as_view(), name="lettre"),
    path("lettres/<int:pk>/enregistrer/", views.LettreEnregistrerView.as_view(), name="lettre-enregistrer"),
    path("lettres/<int:pk>/apercu/", views.LettreApercuView.as_view(), name="lettre-apercu"),
    path("lettres/<int:pk>/pdf/", views.LettrePDFView.as_view(), name="lettre-pdf"),
    path("lettres/<int:pk>/word/", views.LettreWordView.as_view(), name="lettre-word"),
    path("lettres/<int:pk>/ia/", ia_requise(views.LettreIAView.as_view()), name="lettre-ia"),
    path("lettres/<int:pk>/relire/", ia_requise(views.LettreRelireView.as_view()), name="lettre-relire"),
    path("lettres/<int:pk>/email/", ia_requise(views.LettreEmailView.as_view()), name="lettre-email"),
    path("lettres/<int:pk>/versions/", views.LettreVersionsView.as_view(), name="lettre-versions"),
    path("lettres/<int:pk>/versions/<int:numero>/restaurer/", views.LettreVersionRestaurerView.as_view(), name="lettre-version-restaurer"),
    path("lettres/<int:pk>/dupliquer/", views.LettreDupliquerView.as_view(), name="lettre-dupliquer"),
    path("lettres/<int:pk>/supprimer/", views.LettreSupprimerView.as_view(), name="lettre-supprimer"),
    path("lettres/<int:pk>/signature/", views.LettreSignatureView.as_view(), name="lettre-signature"),

    # =========================================================================
    # 6. Premium et paiements (Mobile Money)
    # =========================================================================
    path("premium/", views.PremiumView.as_view(), name="premium"),
    path("premium/payer/", views.PaiementCommencerView.as_view(), name="paiement-commencer"),
    path("premium/retour/", views.PaiementRetourView.as_view(), name="paiement-retour"),
    path("premium/notification/", views.PaiementNotificationView.as_view(), name="paiement-notification"),
    path("premium/recu/<str:ref>/", views.PaiementRecuView.as_view(), name="paiement-recu"),
    path("premium/simulation/<str:ref>/", views.PaiementSimulationView.as_view(), name="paiement-simulation"),

    # =========================================================================
    # 7. Compte, notifications, confidentialité, textes légaux
    # =========================================================================
    path("parametres/", views.ParametresView.as_view(), name="parametres"),
    path("parametres/compte/", views.ParametresCompteView.as_view(), name="parametres-compte"),
    path("parametres/email/", views.ParametresEmailView.as_view(), name="parametres-email"),
    path("parametres/email/<str:jeton>/", views.ParametresEmailConfirmerView.as_view(), name="parametres-email-confirmer"),
    path("parametres/export/", views.ParametresExportView.as_view(), name="parametres-export"),
    path("parametres/supprimer/", views.ParametresSupprimerView.as_view(), name="parametres-supprimer"),
    path("consentement/", views.ConsentementView.as_view(), name="consentement"),
    path("notifications/lues/", views.NotificationsLuesView.as_view(), name="notifications-lues"),
    path("conditions/", views.PageLegaleView.as_view(template_name="legal/cgu.html"), name="cgu"),
    path("confidentialite/", views.PageLegaleView.as_view(template_name="legal/confidentialite.html"), name="confidentialite"),

    # =========================================================================
    # 8. Administration et studio des modèles (réservé à l'équipe)
    # =========================================================================
    path('espace-administrateur/', va.EspaceAdminView.as_view(), name='espace-administrateur'),   # avant : views.EspaceAdmin
    path("espace-administrateur/action/", va.EspaceAdminActionView.as_view(), name="espace-administrateur-action"),
    path("studio/modeles/", views.StudioModelesView.as_view(), name="studio-modeles"),
    path("studio/modeles/nouveau/", views.ModeleEditView.as_view(), name="studio-modele-nouveau"),
    path("studio/modeles/apercu/", views.ModeleApercuView.as_view(), name="studio-modele-apercu"),
    path("studio/modeles/<int:pk>/", views.ModeleEditView.as_view(), name="studio-modele"),
    path("studio/modeles/<int:pk>/dupliquer/", views.DupliquerModeleView.as_view(), name="studio-modele-dupliquer"),
    path("studio/modeles/<int:pk>/activer/", views.BasculerModeleView.as_view(), name="studio-modele-activer"),



        # ===== 21. Portfolio : gestion (connecté)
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

    # ===== 21. Portfolio : site public (sans connexion)
    path("p/<slug:slug>/", vp.PortfolioPublicView.as_view(), name="portfolio-public"),
    path("p/<slug:slug>/projets/<slug:projet>/", vp.ProjetPublicView.as_view(), name="portfolio-projet-public"),
    path("p/<slug:slug>/contact/", vp.ContactPublicView.as_view(), name="portfolio-contact"),
    path("p/<slug:slug>/cv/", vp.CVPortfolioView.as_view(), name="portfolio-cv"),
    path("p/<slug:slug>/contact.vcf", vp.VCardView.as_view(), name="portfolio-vcard"),
    path("temoignage/<str:jeton>/", vp.TemoignageEcrireView.as_view(), name="temoignage-ecrire"),


    path("portfolio/modele/", vp.ModeleAppliquerView.as_view(), name="portfolio-modele"),
    path("p/<slug:slug>/carte-<str:format_>.png", vp.CartePartageView.as_view(), name="portfolio-carte"),
    path("p/<slug:slug>/pdf/", vp.PortfolioPDFView.as_view(), name="portfolio-pdf"),


        # ===== Portfolio v3 : CV publiés, photos et vidéos
    path("portfolio/cv/", vp.PortfolioCVsView.as_view(), name="portfolio-cvs"),
    path("portfolio/medias/", vp.MediaAjouterView.as_view(), name="portfolio-media-ajouter"),
    path("portfolio/medias/<int:pk>/<str:action>/", vp.MediaActionView.as_view(), name="portfolio-media-action"),
    path("p/<slug:slug>/cv/<int:cv_id>/", vp.CVPublieView.as_view(), name="portfolio-cv-n"),
    path("p/<slug:slug>/cv/<int:cv_id>/apercu.png", vp.CVImagePublieeView.as_view(), name="portfolio-cv-image"),

    # ===== 22. Studio des thèmes (super-administrateur)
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

    # ===== 23. Studio des lettres, code libre des CV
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

    # ===== 24. E-mails, application installable, pages pour Google
    path("courriels/desinscription/<str:jeton>/", vm.DesinscriptionView.as_view(), name="courriels-desinscription"),
    path("manifest.webmanifest", vpwa.ManifesteView.as_view(), name="pwa-manifeste"),
    path("sw.js", vpwa.ServiceWorkerView.as_view(), name="pwa-service-worker"),
    path("hors-ligne/", vpwa.HorsLigneView.as_view(), name="pwa-hors-ligne"),
    path("exemples/", vpub.ExemplesView.as_view(), name="exemples"),
    path("exemples/<str:genre>/<slug:slug>/", vpub.ExempleView.as_view(), name="exemple"),
    path("sitemap.xml", vpub.SitemapView.as_view(), name="sitemap"),
    path("robots.txt", vpub.RobotsView.as_view(), name="robots"),
] + static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

# Fichiers déposés (photos, signatures) : servis par Django en développement uniquement
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler404 = views.custom_404_view
handler500 = views.custom_500_view
