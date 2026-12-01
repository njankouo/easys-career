"""Photos et images toujours présentes dans les PDF, les impressions et les vignettes.

Le problème : le moteur PDF (Chromium ou WeasyPrint) devait télécharger la photo du profil
par son adresse (/media/…). Selon l'installation, ce téléchargement échoue sans bruit :
MEDIA_URL écrit sans « / » initial, ALLOWED_HOSTS = ["*"], site derrière Docker ou nginx
(l'adresse vue par le serveur n'est pas celle du navigateur), fichiers sur un stockage distant,
médias non servis quand DEBUG = False, photo de téléphone au format HEIC ou trop lourde…
Résultat : un cadre vide à la place de la photo.

La solution : avant d'imprimer, chaque image du site est lue directement dans le stockage
(default_storage, ou les fichiers statiques) et insérée dans le HTML en « data: ».
Le moteur n'a plus rien à télécharger. Au passage, la photo est redressée (orientation EXIF),
convertie en JPEG ou PNG et réduite à une taille d'impression raisonnable.

    incruster_images(html)  → le même HTML, images incluses
"""
import base64
import io
import logging
import mimetypes
import re
from functools import lru_cache
from urllib.parse import unquote, urlparse

from django.conf import settings
from django.contrib.staticfiles import finders
from django.core.files.storage import default_storage

journal = logging.getLogger(__name__)

TAILLE_MAX = 1400            # pixels du plus grand côté : net à l'impression, léger dans le PDF
_ATTR = re.compile(r'''(?P<avant>\b(?:src|href|xlink:href|poster)\s*=\s*)(?P<q>["'])(?P<url>[^"']+)(?P=q)''', re.I)
_SRCSET = re.compile(r'''\bsrcset\s*=\s*(["'])[^"']*\1''', re.I)
_PARESSEUX = re.compile(r'''\s+loading\s*=\s*(["'])lazy\1''', re.I)
_CSS_URL = re.compile(r'''url\(\s*(?P<q>["']?)(?P<url>[^)"']+)(?P=q)\s*\)''', re.I)
_IMAGE = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".heic", ".heif", ".avif", ".bmp", ".tif", ".tiff")


def _prefixe(valeur, defaut):
    valeur = valeur or defaut
    if not valeur.startswith(("/", "http://", "https://")):
        valeur = "/" + valeur                     # MEDIA_URL = "media/" est accepté par Django
    return valeur if valeur.endswith("/") else valeur + "/"


def _hote_du_site(hote):
    if not hote:
        return True
    hote = hote.lower()
    if hote in ("localhost", "127.0.0.1", "0.0.0.0", "testserver", "web", "django", "app"):
        return True
    for permis in getattr(settings, "ALLOWED_HOSTS", []) or []:
        permis = permis.lower()
        if permis == "*" or permis == hote or (permis.startswith(".") and (hote.endswith(permis) or hote == permis[1:])):
            return True
    return False


def _chemin(url):
    """('media'|'static', nom relatif) pour une image de ce site, sinon None."""
    if url.startswith(("data:", "#", "mailto:", "tel:", "javascript:")):
        return None
    morceaux = urlparse(url)
    if morceaux.scheme in ("http", "https") and not _hote_du_site(morceaux.hostname):
        # Stockage distant (S3…) : on garde l'adresse, accessible au moteur
        media = _prefixe(settings.MEDIA_URL, "/media/")
        if media.startswith("http") and url.startswith(media):
            return "media", unquote(url[len(media):].split("?")[0])
        return None
    chemin = unquote(morceaux.path or "")
    if not chemin.lower().endswith(_IMAGE):
        return None
    media = urlparse(_prefixe(settings.MEDIA_URL, "/media/")).path
    static = urlparse(_prefixe(settings.STATIC_URL, "/static/")).path
    if chemin.startswith(media):
        return "media", chemin[len(media):]
    if chemin.startswith(static):
        return "static", chemin[len(static):]
    if not chemin.startswith("/"):                 # chemin relatif « media/… » sans base
        for genre, prefixe in (("media", media.lstrip("/")), ("static", static.lstrip("/"))):
            if chemin.startswith(prefixe):
                return genre, chemin[len(prefixe):]
    return None


def _lire(genre, nom):
    if genre == "media":
        if not default_storage.exists(nom):
            return None
        with default_storage.open(nom, "rb") as f:
            return f.read()
    trouve = finders.find(nom)
    if not trouve and getattr(settings, "STATIC_ROOT", None):
        import os
        trouve = os.path.join(settings.STATIC_ROOT, nom)
        if not os.path.isfile(trouve):
            trouve = None
    if not trouve:
        return None
    with open(trouve, "rb") as f:
        return f.read()


def _normaliser(octets, nom, taille_max=TAILLE_MAX, qualite=88):
    """Redresse, convertit et réduit une photo. Renvoie (octets, type MIME)."""
    type_ = mimetypes.guess_type(nom)[0] or "application/octet-stream"
    if nom.lower().endswith(".svg"):
        return octets, "image/svg+xml"
    try:
        from PIL import Image, ImageOps
        try:
            import pillow_heif                    # facultatif : photos d'iPhone (HEIC)
            pillow_heif.register_heif_opener()
        except ImportError:
            pass
        img = Image.open(io.BytesIO(octets))
        if getattr(img, "is_animated", False):
            return octets, type_
        img = ImageOps.exif_transpose(img)
        a_transparence = img.mode in ("RGBA", "LA", "P") and ("transparency" in img.info or img.mode != "P")
        if max(img.size) > taille_max:
            img.thumbnail((taille_max, taille_max))
        sortie = io.BytesIO()
        if a_transparence:
            img.convert("RGBA").save(sortie, "PNG", optimize=True)
            return sortie.getvalue(), "image/png"
        img.convert("RGB").save(sortie, "JPEG", quality=qualite, optimize=True, progressive=True)
        return sortie.getvalue(), "image/jpeg"
    except Exception:                              # Pillow absent ou format inconnu : fichier tel quel
        return octets, type_


@lru_cache(maxsize=256)
def _data_uri(genre, nom, _signature, leger=False):
    octets = _lire(genre, nom)
    if octets is None:
        return None
    octets, type_ = _normaliser(octets, nom, *((640, 66) if leger else (TAILLE_MAX, 88)))
    return f"data:{type_};base64,{base64.b64encode(octets).decode('ascii')}"


def _signature(genre, nom):
    try:
        return str(default_storage.get_modified_time(nom).timestamp()) if genre == "media" else "static"
    except Exception:
        return ""


def image_en_ligne(url, leger=False):
    """data: URI de l'image si elle appartient au site, sinon None."""
    trouve = _chemin(url.strip())
    if not trouve:
        return None
    genre, nom = trouve
    try:
        return _data_uri(genre, nom, _signature(genre, nom), leger)
    except Exception:
        journal.warning("Image non incluse dans le PDF : %s", url, exc_info=True)
        return None


def incruster_images(html, leger=False):
    """leger=True : photos réduites (640 px, JPEG 66 %) pour un PDF à envoyer en 3G."""
    if not html:
        return html

    def attr(m):
        uri = image_en_ligne(m.group("url"), leger)
        return f'{m.group("avant")}{m.group("q")}{uri}{m.group("q")}' if uri else m.group(0)

    def css(m):
        uri = image_en_ligne(m.group("url"), leger)
        return f'url("{uri}")' if uri else m.group(0)

    html = _SRCSET.sub("", html)                   # src suffit pour l'impression
    html = _PARESSEUX.sub("", html)                # loading="lazy" : image parfois absente du PDF
    html = _ATTR.sub(attr, html)
    return _CSS_URL.sub(css, html)
