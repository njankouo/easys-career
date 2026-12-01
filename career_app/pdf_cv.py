"""
Export PDF des CV, côté serveur.

Moteur par défaut : Chromium sans écran (Playwright). Il imprime le CV exactement comme
l'aperçu de l'éditeur : grilles, colonnes, @container, color-mix, polices, règles @page.
WeasyPrint reste disponible en secours (et si Chromium n'est pas installé).

Installation sur le serveur :
    pip install playwright
    python -m playwright install --with-deps chromium

Réglages facultatifs (settings.py) :
    PDF_MOTEUR = "chromium"              # ou "weasyprint"
    PDF_CHROMIUM_CHEMIN = ""             # exécutable Chrome/Chromium déjà installé (sinon celui de Playwright)
    PDF_DELAI = 30                       # secondes au plus pour produire un PDF
    PDF_CHROMIUM_TRAVAILLEURS = 3        # navigateurs en parallèle par processus (défaut : 2 à 4)
    PDF_CACHE_SECONDES = 600             # un PDF identique redemandé sort du cache (0 pour désactiver)
    PDF_FILE_REDIS = ""                  # ex. "redis://localhost:6379/1" + « rq worker pdf » (facultatif)

Les photos et fichiers statiques sont lus directement sur le disque : Chromium ne refait pas
de requête vers le site (aucun risque de blocage avec un seul processus gunicorn).
"""
import logging
import mimetypes
import os
import queue
import re
import threading
from urllib.parse import unquote, urlparse

from django.conf import settings
from django.contrib.staticfiles import finders
from django.template.loader import select_template

from .images_pdf import incruster_images
from django.utils.text import slugify

from .modeles_cv import contexte_rendu

journal = logging.getLogger(__name__)

# Réglages propres au PDF, ajoutés après les styles du modèle
CSS_PDF = """
html, body { background: #fff !important; }
.page { box-shadow: none !important; margin: 0 auto !important; }
/* WeasyPrint découpe mal une page « flex » en plusieurs feuilles (pages blanches en trop) :
   en PDF, la page est un simple bloc ; les fonds de colonnes sont peints sur la feuille (voir fond_de_page). */
.page { display: block !important; min-height: 0 !important; }
.page::after { display: none !important; }                 /* repères de fin de page de l'aperçu */
a { text-decoration: none; }
/* Une longue section peut commencer en bas d'une page : seuls les éléments restent d'un seul tenant */
section { break-inside: auto !important; }
h1, h2, h3, h4 { break-after: avoid; }
"""


def _chercher_fichier(url):
    """Chemin local d'une URL /media/… ou /static/…, sinon None."""
    chemin = unquote(urlparse(url).path)
    media, static = settings.MEDIA_URL or "/media/", settings.STATIC_URL or "/static/"
    if chemin.startswith(media) and settings.MEDIA_ROOT:
        fichier = os.path.join(settings.MEDIA_ROOT, chemin[len(media):])
        return fichier if os.path.isfile(fichier) else None
    if chemin.startswith(static):
        return finders.find(chemin[len(static):]) or (
            os.path.join(settings.STATIC_ROOT, chemin[len(static):]) if settings.STATIC_ROOT else None)
    return None


def _local(url):
    """(octets, type) d'une photo ou d'un fichier statique servi par ce site, sinon None."""
    hote = urlparse(url).hostname
    if url.startswith(("http://", "https://")) and hote not in ("localhost", "127.0.0.1", "testserver") \
            and hote not in getattr(settings, "ALLOWED_HOSTS", []):
        return None
    fichier = _chercher_fichier(url)
    if fichier and os.path.isfile(fichier):
        with open(fichier, "rb") as f:
            return f.read(), mimetypes.guess_type(fichier)[0] or "application/octet-stream"
    return None


_CACHE_RESEAU = {}          # polices Google : téléchargées une fois par processus, pas à chaque PDF


def _en_cache(url):
    return "fonts.googleapis.com" in url or "fonts.gstatic.com" in url


def lecteur_url():
    """Lit photos et fichiers statiques sur le disque ; le reste (polices Google…) par le réseau.
    Compatible avec les deux interfaces de WeasyPrint (fonction avant la v67, classe ensuite)."""
    import weasyprint.urls as w
    if hasattr(w, "URLFetcher"):                                   # WeasyPrint récent
        class Lecteur(w.URLFetcher):
            def fetch(self, url, headers=None):
                trouve = _local(url) or _CACHE_RESEAU.get(url)
                if trouve:
                    return w.URLFetcherResponse(url, trouve[0], {"Content-Type": trouve[1]}, 200)
                reponse = super().fetch(url, headers)
                if _en_cache(url):
                    corps = reponse.read()
                    type_ = reponse.headers.get("Content-Type", "application/octet-stream")
                    _CACHE_RESEAU[url] = (corps, type_)
                    return w.URLFetcherResponse(url, corps, {"Content-Type": type_}, 200)
                return reponse
        return Lecteur(timeout=8)

    def lecteur(url, *args, **kwargs):                             # WeasyPrint plus ancien
        trouve = _local(url) or _CACHE_RESEAU.get(url)
        if trouve:
            return {"string": trouve[0], "mime_type": trouve[1].split(";")[0], "redirected_url": url}
        resultat = w.default_url_fetcher(url, *args, **kwargs)
        if _en_cache(url):
            corps = resultat.get("string") or resultat["file_obj"].read()
            _CACHE_RESEAU[url] = (corps, resultat.get("mime_type") or "application/octet-stream")
            return {"string": corps, "mime_type": _CACHE_RESEAU[url][1], "redirected_url": url}
        return resultat
    return lecteur


# ---------------------------------------------------------------------------
# color-mix() n'est pas compris par WeasyPrint : on calcule la couleur à l'avance
# ---------------------------------------------------------------------------
NOMMEES = {"white": (255, 255, 255, 1), "black": (0, 0, 0, 1), "transparent": (0, 0, 0, 0)}


def _lire_couleur(texte):
    t = texte.strip().lower()
    if t in NOMMEES:
        return NOMMEES[t]
    m = re.fullmatch(r"#([0-9a-f]{3,8})", t)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        a = int(h[6:8], 16) / 255 if len(h) == 8 else 1
        return r, g, b, a
    m = re.fullmatch(r"rgba?\(([^)]+)\)", t)
    if m:
        parts = [x.strip() for x in re.split(r"[,/ ]+", m.group(1)) if x.strip()]
        r, g, b = (float(x) for x in parts[:3])
        a = float(parts[3]) if len(parts) > 3 else 1
        return r, g, b, a
    return None


def _melanger(c1, p1, c2):
    """color-mix(in srgb, c1 p1, c2) avec alpha prémultiplié, comme les navigateurs."""
    p2 = 1 - p1
    a = c1[3] * p1 + c2[3] * p2
    if a == 0:
        return "rgba(0,0,0,0)"
    r, g, b = ((c1[i] * c1[3] * p1 + c2[i] * c2[3] * p2) / a for i in range(3))
    return f"rgba({round(r)},{round(g)},{round(b)},{round(a, 3)})"


def resoudre_color_mix(html):
    variables = {}
    for nom, valeur in re.findall(r"(--[\w-]+)\s*:\s*([^;{}]+)", html):
        variables.setdefault(nom, valeur.strip())

    def valeur_de(texte, profondeur=0):
        texte = texte.strip()
        m = re.fullmatch(r"var\((--[\w-]+)\s*(?:,\s*(.+))?\)", texte)
        if m and profondeur < 8:
            return valeur_de(variables.get(m.group(1), m.group(2) or ""), profondeur + 1)
        return texte

    motif = re.compile(r"color-mix\(\s*in\s+srgb\s*,\s*((?:[^,()]|\([^()]*\))+?)\s+(\d+(?:\.\d+)?)%\s*,"
                       r"\s*((?:[^,()]|\([^()]*\))+?)\s*\)")

    def remplacer(m):
        c1, c2 = _lire_couleur(valeur_de(m.group(1))), _lire_couleur(valeur_de(m.group(3)))
        if not c1 or not c2:
            return m.group(0)
        return _melanger(c1, float(m.group(2)) / 100, c2)

    for _ in range(3):                                      # color-mix imbriqués
        html, n = motif.subn(remplacer, html)
        if not n:
            break
    # Les variables qui contenaient un color-mix ont été résolues dans leur déclaration
    return html


def fond_de_page(contexte):
    """Les colonnes de couleur (barre latérale…) peintes sur toute la hauteur de chaque feuille,
    comme dans l'aperçu où la ligne « étirée » descend jusqu'en bas de la page."""
    largeur_page = 216 if getattr(contexte.get("cv"), "taille_page", "") == "lettre" else 210
    for ligne in reversed(contexte.get("zones") or []):
        if "etirer" not in ligne["classes"].split():
            continue
        gabarit = re.search(r"grid-template-columns:([^;]+)", ligne["style"])
        if not gabarit:
            return ""
        pistes = gabarit.group(1).split()
        fixes = sum(float(p[:-2]) for p in pistes if p.endswith("mm"))
        souples = sum(1 for p in pistes if not p.endswith("mm")) or 1
        largeurs = [float(p[:-2]) if p.endswith("mm") else (largeur_page - fixes) / souples for p in pistes]
        fond_ligne = re.search(r"(?:^|;)background:([^;]+)", ligne["style"])
        base = fond_ligne.group(1) if fond_ligne else "transparent"
        par_rang = {}
        for col in ligne["colonnes"]:
            f = re.search(r"(?:^|;)background:([^;]+)", col["style"])
            par_rang[col["rang"]] = f.group(1) if f else base
        if all(par_rang.get(i, base) in ("transparent", "") for i in range(len(pistes))):
            return ""
        arrets, x = [], 0.0
        for i, w in enumerate(largeurs):
            couleur = par_rang.get(i, base)
            arrets.append(f"{couleur} {x:.2f}mm {x + w:.2f}mm")
            x += w
        return "@page { background: linear-gradient(to right, %s); }" % ", ".join(arrets)
    return ""


def html_du_cv(request, cv, resoudre=True):
    """Le HTML complet du CV, exactement comme l'aperçu de l'éditeur."""
    noms = [cv.modele.template, f"cv/modeles/{cv.modele.slug}.html", "cv/modeles/classique.html"]
    ctx = {"cv": cv, "profil": cv.profil, "modele": cv.modele, "pour_pdf": True, **contexte_rendu(cv.modele, cv)}
    html = select_template([n for n in noms if n]).render(ctx, request)
    if not resoudre:                                         # Chromium comprend tout tel quel
        return html
    feuille = fond_de_page(ctx)                              # ajustements propres à WeasyPrint
    if feuille:
        html = html.replace("</head>", f"<style>{feuille}</style></head>", 1)
    return resoudre_color_mix(html)


# ---------------------------------------------------------------------------
# Moteur Chromium : un navigateur lancé une fois, dans son propre fil d'exécution
# (Playwright « sync » ne doit pas tourner dans la boucle asyncio de Django ni changer de fil)
# ---------------------------------------------------------------------------
CSS_CHROMIUM = """
html, body { background: #fff !important; }
.page { box-shadow: none !important; margin: 0 auto !important; }
.page::after { display: none !important; }
/* Une longue section peut commencer en bas d'une page (sinon elle part entière à la suivante
   et laisse un grand vide) ; chaque expérience reste d'un seul tenant, un titre ne finit jamais une page. */
section { break-inside: auto !important; }
h1, h2, h3, h4 { break-after: avoid; }
"""


class _Chromium:
    """Plusieurs Chromium en parallèle, chacun dans son propre fil (Playwright « sync » ne change pas de fil).

    - PDF_CHROMIUM_TRAVAILLEURS (défaut : 2 à 4 selon le processeur) navigateurs travaillent en même temps ;
      les demandes suivantes attendent leur tour dans la file, sans jamais lancer un Chromium de plus.
    - Un PDF identique demandé à nouveau (même HTML) sort du cache pendant PDF_CACHE_SECONDES (défaut 600).
    - Chaque navigateur est relancé tous les PDF_CHROMIUM_RECYCLAGE documents (défaut 200) : mémoire stable.
    - Si PDF_FILE_REDIS est réglé (ex. "redis://localhost:6379/1") et que le paquet « rq » est installé,
      les PDF sont produits par des processus séparés (commande : rq worker pdf), partagés par tous
      les processus gunicorn : le nombre total de Chromium reste maîtrisé sur le serveur.
    """

    def __init__(self):
        self._taches = queue.Queue()
        self._fils = []
        self._verrou = threading.Lock()

    @staticmethod
    def _nombre():
        defaut = max(2, min(4, (os.cpu_count() or 2) // 2))
        try:
            return max(1, int(getattr(settings, "PDF_CHROMIUM_TRAVAILLEURS", defaut)))
        except (TypeError, ValueError):
            return defaut

    def _demarrer(self):
        with self._verrou:
            self._fils = [f for f in self._fils if f.is_alive()]
            for n in range(len(self._fils), self._nombre()):
                fil = threading.Thread(target=self._boucle, name=f"pdf-chromium-{n + 1}", daemon=True)
                fil.start()
                self._fils.append(fil)

    def _boucle(self):
        from playwright.sync_api import sync_playwright
        chemin = getattr(settings, "PDF_CHROMIUM_CHEMIN", "") or None
        recyclage = int(getattr(settings, "PDF_CHROMIUM_RECYCLAGE", 200) or 200)
        with sync_playwright() as pw:
            navigateur, servis = None, 0
            while True:
                html, base, resultat, image = self._taches.get()
                try:
                    if navigateur is not None and (servis >= recyclage or not navigateur.is_connected()):
                        try:
                            navigateur.close()
                        except Exception:
                            pass
                        navigateur, servis = None, 0
                    if navigateur is None:
                        navigateur = pw.chromium.launch(executable_path=chemin, args=["--disable-dev-shm-usage", "--no-sandbox"])
                    resultat["pdf"] = self._imprimer(navigateur, html, base, image)
                    servis += 1
                except Exception as erreur:                      # renvoyé à la vue, le fil continue
                    resultat["erreur"] = erreur
                    try:
                        if navigateur:
                            navigateur.close()
                    except Exception:
                        pass
                    navigateur, servis = None, 0
                finally:
                    resultat["fini"].set()
                    self._taches.task_done()

    @staticmethod
    def _imprimer(navigateur, html, base, image=None):
        # image : None pour un PDF, sinon {"largeur": px, "hauteur": px} pour une image PNG de la première page
        contexte = (navigateur.new_context(viewport={"width": image["largeur"], "height": image["hauteur"]}, device_scale_factor=2)
                    if image else navigateur.new_context())
        try:
            page = contexte.new_page()

            def servir(route):
                url = route.request.url
                if url.startswith("data:"):
                    route.continue_()
                elif url.startswith(base):                   # fichier du site non intégré : lu sur le disque
                    trouve = _chercher_fichier(url)
                    if trouve and os.path.isfile(trouve):
                        with open(trouve, "rb") as f:
                            route.fulfill(body=f.read(), content_type=mimetypes.guess_type(trouve)[0] or "application/octet-stream")
                    else:
                        route.abort()                        # jamais de requête vers le site lui-même
                else:
                    route.continue_()                        # polices Google, etc.

            page.route("**/*", servir)
            delai = getattr(settings, "PDF_DELAI", 30) * 1000
            page.set_content(html, wait_until="load", timeout=delai)
            try:
                page.evaluate("document.fonts.ready.then(() => true)")   # polices chargées avant d'imprimer
            except Exception:
                pass
            if image:
                return page.screenshot(type="png", clip={"x": 0, "y": 0, "width": image["largeur"], "height": image["hauteur"]})
            return page.pdf(print_background=True, prefer_css_page_size=True)
        finally:
            contexte.close()

    def _local(self, html, base, image=None):
        self._demarrer()
        resultat = {"fini": threading.Event()}
        self._taches.put((html, base, resultat, image))
        attente = getattr(settings, "PDF_DELAI", 30) + 15 + 2 * self._taches.qsize()
        if not resultat["fini"].wait(attente):
            raise TimeoutError("Chromium n'a pas produit le PDF à temps (file d'attente pleine ?).")
        if "erreur" in resultat:
            raise resultat["erreur"]
        return resultat["pdf"]

    def pdf(self, html, base, image=None, leger=False):
        html = incruster_images(html, leger)                    # photos lues dans le stockage, jamais téléchargées
        cle = _cle_cache(html, image)
        en_cache = _cache_lire(cle)
        if en_cache is not None:
            return en_cache
        file_redis = getattr(settings, "PDF_FILE_REDIS", "")
        octets = None
        if file_redis:
            try:
                octets = _par_rq(file_redis, html, base, image)
            except ImportError:
                journal.warning("PDF_FILE_REDIS est réglé mais « rq » n'est pas installé : PDF produit dans ce processus.")
            except Exception:
                journal.exception("File Redis indisponible : PDF produit dans ce processus.")
        if octets is None:
            octets = self._local(html, base, image)
        _cache_ecrire(cle, octets)
        return octets

    def etat(self):
        """Pour le tableau de bord : navigateurs actifs et demandes en attente."""
        return {"travailleurs": len([f for f in self._fils if f.is_alive()]), "en_attente": self._taches.qsize()}


def _cle_cache(html, image):
    import hashlib
    return "pdf:" + hashlib.sha256((repr(image) + html).encode("utf-8", "ignore")).hexdigest()


def _cache_lire(cle):
    if not getattr(settings, "PDF_CACHE_SECONDES", 600):
        return None
    try:
        from django.core.cache import cache
        return cache.get(cle)
    except Exception:
        return None


def _cache_ecrire(cle, octets):
    duree = getattr(settings, "PDF_CACHE_SECONDES", 600)
    if not duree or not octets or len(octets) > 8 * 1024 * 1024:
        return
    try:
        from django.core.cache import cache
        cache.set(cle, octets, duree)
    except Exception:
        pass


def produire_pour_rq(html, base, image=None):
    """Exécuté par « rq worker pdf » : le processus séparé utilise son propre pool de Chromium."""
    return _chromium._local(html, base, image)


def _par_rq(url_redis, html, base, image):
    import time
    from redis import Redis
    from rq import Queue
    file = Queue("pdf", connection=Redis.from_url(url_redis), default_timeout=getattr(settings, "PDF_DELAI", 30) + 30)
    travail = file.enqueue(produire_pour_rq, html, base, image, result_ttl=120, failure_ttl=300)
    limite = time.monotonic() + getattr(settings, "PDF_DELAI", 30) + 30
    while time.monotonic() < limite:
        statut = travail.get_status(refresh=True)
        if statut == "finished":
            return travail.return_value() if hasattr(travail, "return_value") else travail.result
        if statut in ("failed", "stopped", "canceled"):
            raise RuntimeError(f"Le travailleur PDF a échoué ({statut}).")
        time.sleep(0.15)
    raise TimeoutError("Aucun travailleur PDF n'a répondu (lancez : rq worker pdf).")


_chromium = _Chromium()


def _leger(request):
    return bool(request is not None and getattr(request, "GET", {}).get("leger"))


def _pdf_chromium(request, cv):
    base = request.build_absolute_uri("/")
    html = html_du_cv(request, cv, resoudre=False)
    entete = f'<base href="{base}"><style>{CSS_CHROMIUM}</style>'
    html = html.replace("<head>", "<head>" + entete, 1) if "<head>" in html else entete + html
    return _chromium.pdf(html, base, leger=_leger(request))


def _pdf_weasyprint(request, cv):
    from weasyprint import CSS, HTML                         # importé ici : le site démarre même sans WeasyPrint
    document = HTML(string=incruster_images(html_du_cv(request, cv), _leger(request)), base_url=request.build_absolute_uri("/"),
                    url_fetcher=lecteur_url())
    return document.write_pdf(stylesheets=[CSS(string=CSS_PDF)])


def pdf_du_cv(request, cv):
    """Octets du PDF : Chromium d'abord (fidèle à l'aperçu), WeasyPrint en secours."""
    octets = None
    if getattr(settings, "PDF_MOTEUR", "chromium") == "chromium":
        try:
            octets = _pdf_chromium(request, cv)
        except ImportError:
            journal.warning("Playwright n'est pas installé : PDF produit avec WeasyPrint.")
        except Exception:
            journal.exception("Chromium a échoué : PDF produit avec WeasyPrint.")
    if octets is None:
        octets = _pdf_weasyprint(request, cv)
    try:
        from .courriels import cv_telecharge              # e-mail « Votre CV est prêt » au premier téléchargement
        cv_telecharge(cv)
    except Exception:
        pass
    return octets


def pdf_html(request, html):
    """PDF de n'importe quelle page HTML complète (lettre de motivation…), avec le même moteur que les CV."""
    base = request.build_absolute_uri("/")
    if getattr(settings, "PDF_MOTEUR", "chromium") == "chromium":
        try:
            entete = f'<base href="{base}"><style>{CSS_CHROMIUM}</style>'
            page = html.replace("<head>", "<head>" + entete, 1) if "<head>" in html else entete + html
            return _chromium.pdf(page, base, leger=_leger(request))
        except ImportError:
            journal.warning("Playwright n'est pas installé : PDF produit avec WeasyPrint.")
        except Exception:
            journal.exception("Chromium a échoué : PDF produit avec WeasyPrint.")
    from weasyprint import CSS, HTML
    return HTML(string=incruster_images(resoudre_color_mix(html), _leger(request)), base_url=base, url_fetcher=lecteur_url()).write_pdf(stylesheets=[CSS(string=CSS_PDF)])


def nom_du_fichier(cv):
    """« CV-Aicha-Ngo-Bassa-CV-UNICEF.pdf »"""
    user = cv.profil.utilisateur
    nom = user.get_full_name() or user.username
    return f"CV-{slugify(nom)}-{slugify(cv.titre_interne)}".strip("-")[:120] + ".pdf"


# ---------------------------------------------------------------------------
# Ajouts : image de la première page (WhatsApp) et texte lu par les logiciels de tri
# ---------------------------------------------------------------------------
def image_du_cv(request, cv):
    """PNG net (×2) de la première page, pour l'envoyer sur WhatsApp ou l'afficher en aperçu."""
    largeur, hauteur = (816, 1056) if cv.taille_page == "lettre" else (794, 1123)
    base = request.build_absolute_uri("/")
    html = html_du_cv(request, cv, resoudre=False)
    entete = f'<base href="{base}"><style>{CSS_CHROMIUM} html, body {{ margin: 0 !important; }}</style>'
    html = html.replace("<head>", "<head>" + entete, 1) if "<head>" in html else entete + html
    return _chromium.pdf(html, base, image={"largeur": largeur, "hauteur": hauteur})


def texte_lu_par_les_robots(octets_pdf):
    """Ce qu'un logiciel de tri extrait du PDF, dans l'ordre où il le lit. Renvoie (pages, texte)."""
    import io
    from pypdf import PdfReader
    lecteur = PdfReader(io.BytesIO(octets_pdf))
    pages = [(p.extract_text() or "").strip() for p in lecteur.pages]
    return len(pages), "\n\n".join(pages)
