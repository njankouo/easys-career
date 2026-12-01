# urls.py : nouvelle section, par exemple après « Éditeur de CV »
    # =========================================================================
    # Adapter à une offre
    # =========================================================================
    path("offres/analyser/", views.OffreAnalyserView.as_view(), name="offre-analyser"),
    path("offres/<int:pk>/", views.OffreView.as_view(), name="offre"),
    path("offres/<int:pk>/<str:action>/", views.OffreActionView.as_view(), name="offre-action"),
