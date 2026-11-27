"""
URL configuration for careerprojet project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from . import views
from django.conf.urls.static import static
from django.conf import settings
from django.conf.urls import handler404, handler500
urlpatterns = [
    path('', views.Index.as_view(), name='index'),
    path('login/', views.Login.as_view(), name='login'),
    path('espace-utilisateur/', views.EspaceUtilisateur.as_view(), name='espace-utilisateur'),
    path('inscription/', views.Inscription.as_view(), name='inscription'),
    path("connexion/code/", views.EnvoiCodeView.as_view(), name="envoi-code"),
    path("connexion/verification/", views.VerificationCodeView.as_view(), name="verification-code"),
    path('logout/', views.Logout.as_view(), name='logout') ,
    path('profil/',views.Profil.as_view(),name='profil'),
    path('espace-administrateur/', views.EspaceAdmin.as_view(), name='espace-administrateur')
    
]+ static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
handler404 = views.custom_404_view
handler500 = views.custom_500_view