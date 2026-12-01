#!/usr/bin/env python3
"""Retouches automatiques d'EasyCareer : views.py et settings.py.

À lancer depuis le dossier qui contient manage.py :

    python3.14 appliquer_correctifs.py            # applique
    python3.14 appliquer_correctifs.py --essai    # montre ce qui changerait, sans rien écrire

Ce que fait le script (rien d'autre n'est touché) :
  1. views.py, LettreApercuView et LettrePDFView : la lettre passe par html_lettre(),
     donc le modèle choisi par l'utilisateur s'applique à l'aperçu et au PDF.
  2. views.py, ModeleStudioForm.save : garde les options existantes du modèle de CV
     (l'éditeur visuel n'efface plus le code libre).
  3. settings.py, TEMPLATES : ajoute le chargeur career_app.chargeur_modeles.Chargeur
     (code libre des CV) en gardant vos dossiers et context_processors.

Avant chaque écriture, une copie est faite : views.py.avant-correctifs, settings.py.avant-correctifs.
Chaque retouche déjà faite est reconnue et sautée : on peut relancer le script sans risque.
"""
import py_compile
import re
import shutil
import sys
from pathlib import Path

ESSAI = "--essai" in sys.argv
RACINE = Path.cwd()
APP = "career_app"


def ok(msg):
    print(f"  ✓ {msg}")


def ko(msg):
    print(f"  ✗ {msg}")


def info(msg):
    print(f"  · {msg}")


def trouver_settings():
    manage = RACINE / "manage.py"
    if not manage.exists():
        sys.exit("✗ Lancez ce script depuis le dossier qui contient manage.py.")
    m = re.search(r"DJANGO_SETTINGS_MODULE['\"]\s*,\s*['\"]([\w.]+)['\"]", manage.read_text(encoding="utf-8"))
    if not m:
        sys.exit("✗ DJANGO_SETTINGS_MODULE introuvable dans manage.py.")
    chemin = RACINE / (m.group(1).replace(".", "/") + ".py")
    if not chemin.exists():
        sys.exit(f"✗ Fichier de réglages introuvable : {chemin}")
    return chemin


def ecrire(chemin, ancien, nouveau):
    if nouveau == ancien:
        return False
    if ESSAI:
        info(f"(essai) {chemin.name} serait modifié")
        return True
    sauvegarde = chemin.with_name(chemin.name + ".avant-correctifs")
    if not sauvegarde.exists():
        shutil.copy2(chemin, sauvegarde)
    chemin.write_text(nouveau, encoding="utf-8")
    try:
        py_compile.compile(str(chemin), doraise=True)
    except py_compile.PyCompileError as e:
        shutil.copy2(sauvegarde, chemin)
        sys.exit(f"✗ {chemin.name} ne compilait plus après la retouche : fichier d'origine remis en place.\n{e}")
    ok(f"{chemin.name} enregistré (copie d'origine : {sauvegarde.name})")
    return True


# ---------------------------------------------------------------------------
# 1 et 2. views.py
# ---------------------------------------------------------------------------
def corriger_views():
    print(f"\n{APP}/views.py")
    chemin = RACINE / APP / "views.py"
    if not chemin.exists():
        ko(f"{chemin} introuvable"); return
    s = ancien = chemin.read_text(encoding="utf-8")

    # 1a. Aperçu de la lettre
    motif = re.compile(r'^(?P<ind>[ \t]*)return render\(\s*request\s*,\s*["\']lettres/lettre\.html["\']\s*,\s*'
                       r'contexte_lettre\(\s*(?P<lettre>lettre_de\(\s*request\s*,\s*pk\s*\)|lettre)\s*\)\s*\)\s*$', re.M)
    m = motif.search(s)
    if m:
        ind, l = m.group("ind"), m.group("lettre")
        s = s[:m.start()] + (f"{ind}from .lettres_themes import html_lettre          # modèle de lettre choisi par l'utilisateur\n"
                             f"{ind}return HttpResponse(html_lettre(request, {l}))") + s[m.end():]
        ok("LettreApercuView : passe par html_lettre()")
    elif "html_lettre(request, lettre_de(request, pk))" in s or re.search(r"class LettreApercuView[\s\S]{0,400}html_lettre", s):
        ok("LettreApercuView : déjà fait")
    else:
        ko("LettreApercuView : ligne « return render(request, \"lettres/lettre.html\", …) » introuvable, à faire à la main")

    # 1b. PDF de la lettre
    motif = re.compile(r'^(?P<ind>[ \t]*)html\s*=\s*render_to_string\(\s*["\']lettres/lettre\.html["\']\s*,\s*'
                       r'contexte_lettre\(\s*lettre\s*\)\s*,\s*request\s*\)\s*$', re.M)
    m = motif.search(s)
    if m:
        ind = m.group("ind")
        s = s[:m.start()] + (f"{ind}from .lettres_themes import html_lettre\n"
                             f"{ind}html = html_lettre(request, lettre)") + s[m.end():]
        ok("LettrePDFView : passe par html_lettre()")
    elif re.search(r"class LettrePDFView[\s\S]{0,600}html_lettre\(request, lettre\)", s):
        ok("LettrePDFView : déjà fait")
    else:
        ko("LettrePDFView : ligne « html = render_to_string(\"lettres/lettre.html\", …) » introuvable, à faire à la main")

    # HttpResponse doit être importé (il l'est presque toujours)
    if "HttpResponse(html_lettre" in s and not re.search(r"from django\.http import[^\n]*\bHttpResponse\b", s) \
            and "import HttpResponse" not in s:
        s = "from django.http import HttpResponse\n" + s
        info("import de HttpResponse ajouté en tête du fichier")

    # 2. ModeleStudioForm.save
    motif = re.compile(r'modele\.options\s*=\s*\{\s*["\']structure["\']\s*:\s*st\s*\}')
    if motif.search(s):
        s = motif.sub('modele.options = {**(modele.options or {}), "structure": st}', s, count=1)
        ok("ModeleStudioForm.save : garde le code libre et les autres options")
    elif '{**(modele.options or {}), "structure": st}' in s:
        ok("ModeleStudioForm.save : déjà fait")
    else:
        ko("ModeleStudioForm.save : ligne « modele.options = {\"structure\": st} » introuvable, à vérifier")

    ecrire(chemin, ancien, s)


# ---------------------------------------------------------------------------
# 3. settings.py
# ---------------------------------------------------------------------------
CHARGEURS = '''"loaders": [
                "career_app.chargeur_modeles.Chargeur",          # code libre des modèles de CV (db:cv/…)
                ("django.template.loaders.cached.Loader", [
                    "django.template.loaders.filesystem.Loader",
                    "django.template.loaders.app_directories.Loader",
                ]),
            ],
            '''


def corriger_settings():
    chemin = trouver_settings()
    print(f"\n{chemin.relative_to(RACINE)}")
    s = ancien = chemin.read_text(encoding="utf-8")
    if "career_app.chargeur_modeles.Chargeur" in s:
        ok("TEMPLATES : chargeur déjà présent")
        return
    debut = s.find("TEMPLATES")
    if debut < 0:
        ko("TEMPLATES introuvable : à faire à la main (voir LISEZMOI)"); return
    bloc_fin = s.find("\n]", debut)
    bloc = s[debut:bloc_fin]
    if re.search(r"['\"]loaders['\"]\s*:", bloc):
        ko("TEMPLATES a déjà ses propres « loaders » : ajoutez \"career_app.chargeur_modeles.Chargeur\" en tête de la liste, à la main")
        return
    nouveau = re.sub(r"(['\"]APP_DIRS['\"]\s*:\s*)True", r"\1False", bloc, count=1)
    if nouveau == bloc and not re.search(r"['\"]APP_DIRS['\"]\s*:\s*False", bloc):
        info("APP_DIRS absent : rien à désactiver")
    m = re.search(r"(['\"]OPTIONS['\"]\s*:\s*\{[ \t]*\n)(?P<ind>[ \t]*)", nouveau)
    if not m:
        ko("« OPTIONS » introuvable dans TEMPLATES : à faire à la main"); return
    ind = m.group("ind") or " " * 12
    nouveau = nouveau[:m.end(1)] + ind + CHARGEURS.replace("\n            ", "\n" + ind) + nouveau[m.end(1) + len(m.group("ind")):]
    s = s[:debut] + nouveau + s[bloc_fin:]
    ok("TEMPLATES : APP_DIRS passé à False (obligatoire avec « loaders »), chargeur ajouté")
    ecrire(chemin, ancien, s)


def verifier_fichiers():
    print("\nFichiers nécessaires")
    for nom in ("lettres_themes.py", "lettres_visuel.py", "chargeur_modeles.py", "images_pdf.py"):
        (ok if (RACINE / APP / nom).exists() else ko)(f"{APP}/{nom}")


if __name__ == "__main__":
    print("Retouches EasyCareer" + (" (essai : rien n'est écrit)" if ESSAI else ""))
    verifier_fichiers()
    corriger_views()
    corriger_settings()
    print("\nEnsuite : python3.14 manage.py check  puis  python3.14 manage.py runserver")
