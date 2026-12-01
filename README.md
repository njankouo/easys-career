# EasyCareer

CV, lettres de motivation et portfolios en ligne, pensés pour l'Afrique francophone.

EasyCareer aide un candidat à remplir son parcours une seule fois, puis à en tirer autant de CV, de lettres assorties et de pages portfolio qu'il a de candidatures. La plateforme fonctionne sur téléphone, même avec une connexion faible, et accepte le paiement par Mobile Money.

---

## Sommaire

1. [Fonctionnalités](#fonctionnalités)
2. [Technologies](#technologies)
3. [Installation en local](#installation-en-local)
4. [Configuration](#configuration)
5. [Commandes utiles](#commandes-utiles)
6. [Structure du projet](#structure-du-projet)
7. [Administration et studios](#administration-et-studios)
8. [Mise en production](#mise-en-production)
9. [Sécurité et données personnelles](#sécurité-et-données-personnelles)
10. [Contribuer](#contribuer)

---

## Fonctionnalités

### Pour les candidats
- **Parcours unique** : expériences, formations, compétences, langues, projets… saisis une fois, réutilisés partout.
- **CV** : éditeur avec aperçu A4 en direct, modèles gratuits et Premium, score de lisibilité pour les logiciels de tri, export PDF, Word et image, lien de partage public.
- **Lettres de motivation** : rédaction par l'assistant, trame à compléter ou page blanche ; choix d'un modèle de mise en page ; versions, relecture, e-mail d'envoi, signature manuscrite.
- **Candidature assistée** : à partir d'une annonce, un rapport de cadrage puis un CV adapté et la lettre assortie.
- **Import de CV** : un ancien CV (PDF, Word) est analysé, noté et remis en forme.
- **Portfolio** : site personnel avec thèmes, projets, CV publiés, photos et vidéos, témoignages, formulaire de contact, QR code et carte de partage.
- **Sur téléphone** : application installable, pages et derniers PDF disponibles hors ligne, modifications gardées sans réseau puis envoyées au retour de la connexion, PDF léger pour la 3G, envoi par WhatsApp en un geste.
- **Premium** : paiement Orange Money, MTN MoMo ou carte via CinetPay ; sans renouvellement automatique.

### Pour l'équipe
- **Tableau de bord** sur les vraies données : inscriptions, Premium, revenus, paiements, documents, activité du jour.
- **Studio des modèles de CV** : éditeur visuel par blocs, et code libre HTML/CSS pour un design sans limite.
- **Studio des lettres** : éditeur visuel (sans code) ou en code, contrôle qualité, versions, publication.
- **Studio des thèmes de portfolio** : thèmes complets en HTML, CSS et JS, publiés pour tous les profils.
- **Pages pour Google** : exemples de CV et de lettres par métier et par pays, avec sitemap et données structurées.
- **E-mails automatiques** : bienvenue, CV prêt, Premium bientôt terminé, Premium terminé.
- **Admin Django complet**, avec des liens directs vers les studios, les aperçus et les PDF.

---

## Technologies

| Rôle | Outil |
|---|---|
| Application | Python 3.12+ (développé avec 3.14), Django 5.2 ou plus récent |
| Base de données | SQLite en développement, PostgreSQL recommandé en production |
| PDF | Chromium sans écran via Playwright (fidèle à l'aperçu), WeasyPrint en secours |
| Images | Pillow (et `pillow-heif`, facultatif, pour les photos d'iPhone) |
| Assistant de rédaction | API Anthropic |
| Paiements | CinetPay (Orange Money, MTN MoMo, carte) |
| Villes et pays | django-cities-light |
| QR codes | segno |
| File de tâches PDF (facultatif) | Redis + RQ |
| Interface | Gabarits Django, Tailwind, JavaScript sans framework |

---

## Installation en local

### 1. Prérequis
- Python 3.12 ou plus récent
- Git
- Chromium ou Google Chrome (pour des PDF fidèles)
- Sous Fedora : `sudo dnf install chromium pango` (Pango sert à WeasyPrint)
- Sous Debian/Ubuntu : `sudo apt install chromium libpango-1.0-0 libpangoft2-1.0-0`

### 2. Récupérer le projet
```bash
git clone <adresse-du-depot> easycareer
cd easycareer/backend/careerprojet
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Installer les dépendances
```bash
pip install -r requirements.txt
```
Sans fichier `requirements.txt`, l'essentiel est :
```bash
pip install "django>=5.2" pillow anthropic django-cities-light playwright weasyprint pypdf segno
pip install pillow-heif redis rq          # facultatif
```

### 4. Configurer
```bash
cp .env.exemple .env      # puis remplissez les valeurs (voir « Configuration »)
```

### 5. Créer la base et le compte administrateur
```bash
python manage.py migrate
python manage.py cities_light            # pays et villes (une fois, quelques minutes)
python manage.py createsuperuser
python manage.py charger_exemples        # 8 pages d'exemples pour Google, en brouillon
```

### 6. Lancer
```bash
python manage.py runserver
```
- Site : http://127.0.0.1:8000/
- Espace utilisateur : http://127.0.0.1:8000/espace-utilisateur/
- Administration : http://127.0.0.1:8000/espace-administrateur/ (superutilisateur)
- Admin Django : http://127.0.0.1:8000/admin/

> **Sans clé Anthropic**, lancez `MOCK_IA=1 python manage.py runserver` : l'assistant renvoie des réponses de démonstration et tout le reste fonctionne.

---

## Configuration

Les clés ne sont **jamais** écrites dans le code : elles viennent des variables d'environnement (fichier `.env`, jamais versionné).

### Variables d'environnement
| Variable | Rôle |
|---|---|
| `ANTHROPIC_API_KEY` | Clé de l'assistant de rédaction |
| `CINETPAY_API_KEY` | Clé de l'API CinetPay |
| `CINETPAY_SITE_ID` | Identifiant du site CinetPay |
| `MOCK_IA` | `1` pour simuler l'assistant en développement |

### Réglages de `settings.py`
| Réglage | Exemple | Rôle |
|---|---|---|
| `SITE_URL` | `"https://easycareer.cm"` | Liens absolus des e-mails et du sitemap |
| `DEFAULT_FROM_EMAIL` | `"EasyCareer <bonjour@easycareer.cm>"` | Expéditeur des e-mails |
| `PDF_MOTEUR` | `"chromium"` | `"weasyprint"` pour se passer de Chromium |
| `PDF_CHROMIUM_CHEMIN` | `"/usr/bin/chromium-browser"` | Navigateur déjà installé (sinon celui de Playwright) |
| `PDF_CHROMIUM_TRAVAILLEURS` | `3` | Navigateurs en parallèle par processus |
| `PDF_CACHE_SECONDES` | `600` | Durée de cache d'un PDF identique (0 pour désactiver) |
| `PDF_FILE_REDIS` | `"redis://localhost:6379/1"` | File de tâches PDF partagée (facultatif) |
| `PREMIUM_FORMULES`, `PREMIUM_DEVISE` | | Formules et prix Premium |

Le serveur d'e-mail se règle avec `MAILERS` (Django 6) ou `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS` (Django 5).

Le code libre des modèles de CV demande ce chargeur de gabarits, dans `TEMPLATES` :
```python
"APP_DIRS": False,
"OPTIONS": {
    "loaders": [
        "career_app.chargeur_modeles.Chargeur",
        ("django.template.loaders.cached.Loader", [
            "django.template.loaders.filesystem.Loader",
            "django.template.loaders.app_directories.Loader",
        ]),
    ],
    # context_processors…
},
```

---

## Commandes utiles

| Commande | Rôle |
|---|---|
| `python manage.py envoyer_courriels` | Rappels Premium du jour (à planifier chaque jour) |
| `python manage.py envoyer_courriels --essai` | Affiche les envois prévus sans rien envoyer |
| `python manage.py charger_exemples [--publier]` | Crée les pages d'exemples de départ |
| `rq worker pdf` | Travailleur PDF séparé (si `PDF_FILE_REDIS` est réglé) |
| `python -m playwright install chromium` | Installe le Chromium de Playwright, si aucun n'est présent |

---

## Structure du projet

```
careerprojet/
├── manage.py
├── careerprojet/            réglages (settings.py, urls.py, wsgi.py)
├── career_app/
│   ├── models.py            profil, CV, lettres, portfolio, paiements, thèmes, pages d'exemples…
│   ├── views.py             vues principales (espace, éditeurs, Premium…)
│   ├── views_portfolio.py   portfolio et site public
│   ├── views_themes.py      studio des thèmes de portfolio
│   ├── views_lettres_studio.py  studio des lettres, galerie des modèles
│   ├── views_cv_code.py     code libre des modèles de CV
│   ├── views_admin.py       centre d'administration et actions sur les comptes
│   ├── views_public.py      pages d'exemples, sitemap.xml, robots.txt
│   ├── views_pwa.py         manifeste, service worker, page hors ligne
│   ├── views_courriels.py   désinscription des e-mails
│   ├── tableau_admin.py     chiffres réels du tableau de bord
│   ├── pdf_cv.py            moteur PDF (pool Chromium, cache, WeasyPrint)
│   ├── images_pdf.py        photos intégrées aux PDF
│   ├── lettres_themes.py, lettres_visuel.py   mises en page de lettres
│   ├── courriels.py         e-mails automatiques
│   ├── paiements.py         CinetPay et abonnements
│   ├── admin.py             admin Django
│   └── management/commands/ envoyer_courriels, charger_exemples…
├── templates/
│   ├── espace.html, admin.html          mises en page de l'espace et de l'administration
│   ├── cv/, lettres/, portfolio/, studio/
│   ├── emails/, public/, pwa/
└── static/
    ├── js/   (editeur-cv.js, espace.js, hors_ligne.js…)
    ├── css/  (easycareer.css, mobile-a11y.css)
    └── img/
```

---

## Administration et studios

Toutes les adresses de l'équipe sont réservées aux superutilisateurs.

| Adresse | Contenu |
|---|---|
| `/espace-administrateur/` | Tableau de bord ; rubrique « Outils » avec tous les liens |
| `/studio/modeles/` | Modèles de CV (éditeur visuel, puis « Code libre ») |
| `/studio/lettres/` | Mises en page de lettres (éditeur visuel ou code) |
| `/studio/themes/` | Thèmes de portfolio |
| `/admin/` | Toutes les tables ; « Pages d'exemples (Google) » pour publier les exemples |

**Publier un modèle de lettre** : Studio des lettres → « Nouvelle mise en page » → « Éditeur visuel » → choisir un modèle de départ → régler → « Contrôler la qualité » → « Publier ». Il apparaît aussitôt dans la galerie des utilisateurs (`/lettres/modeles/`).

---

## Mise en production

À vérifier avant d'ouvrir le site :

- [ ] `DEBUG = False`, `ALLOWED_HOSTS` et `CSRF_TRUSTED_ORIGINS` renseignés
- [ ] **HTTPS** obligatoire (paiements, application installable, cookies sécurisés)
- [ ] `python manage.py collectstatic`, et `/static/` et `/media/` servis par Nginx
- [ ] Chromium installé dans l'image Docker ou sur le serveur, `PDF_CHROMIUM_CHEMIN` réglé
- [ ] Serveur d'e-mail configuré et testé
- [ ] Clés CinetPay de production, et vérification des notifications de paiement
- [ ] Tâche quotidienne : `0 9 * * * cd /chemin/careerprojet && python manage.py envoyer_courriels`
- [ ] Sauvegardes automatiques de la base **et** du dossier `media/`
- [ ] Suivi des erreurs (par exemple Sentry)

**Docker** : partez d'une image `python:3.12-slim`, installez `chromium` et les bibliothèques de WeasyPrint, réglez `PDF_CHROMIUM_CHEMIN=/usr/bin/chromium`, et lancez Gunicorn derrière Nginx. Avec plusieurs processus Gunicorn, activez `PDF_FILE_REDIS` et un conteneur `rq worker pdf` pour garder le nombre de Chromium maîtrisé.

---

## Sécurité et données personnelles

- Les clés API vivent dans les variables d'environnement, jamais dans Git (voir `.gitignore`).
- Les fichiers des utilisateurs (`media/` : photos, signatures, CV importés) ne sont jamais versionnés.
- Les documents restent privés tant que l'utilisateur ne les partage pas.
- L'utilisateur peut exporter ou supprimer ses données depuis ses paramètres.
- L'envoi d'un document à l'assistant demande d'abord son accord explicite.
- À la déconnexion, le cache de l'application est vidé sur le téléphone.

---

## Contribuer

1. Créez une branche : `git checkout -b ma-modification`
2. Respectez les conventions du projet :
   - code, noms et textes **en français** ;
   - dans les gabarits, **ne renommez pas** les identifiants, classes, noms de champs, variables Django ou fonctions JavaScript existants : ajoutez plutôt ;
   - aucune clé, aucun mot de passe dans le code.
3. Vérifiez : `python manage.py check` et `python manage.py makemigrations --check`
4. Ouvrez une demande de fusion en décrivant le changement et la façon de le tester.

---

EasyCareer · CV, lettres et portfolios pour l'Afrique francophone.
