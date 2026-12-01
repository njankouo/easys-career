"""
Contenu d'exemple d'un CV.

L'utilisateur choisit un modèle « avec le contenu d'exemple » : on verse dans son
CV le même contenu que celui des vignettes de la galerie (modeles_cv.cv_exemple),
sous forme de vrais éléments de profil, modifiables comme les siens. Chaque
élément versé est noté dans ContenuExemple : on peut ensuite l'effacer seul,
le garder (il devient le sien) ou tout effacer d'un coup.
"""
from django.contrib.contenttypes.models import ContentType
from django.db import transaction

from .models import CV, Certification, Competence, ContenuExemple, Experience, Formation, Langue, Realisation
from .modeles_cv import NIVEAUX_EXEMPLE, cv_exemple

# Types d'éléments que l'éditeur sait afficher, avec leur nom côté interface
TYPES = {"experience": Experience, "formation": Formation, "competence": Competence,
         "certification": Certification, "langue": Langue}
CHAMPS_TEXTE = ("titre_affiche", "resume_affiche")


def _noter(cv, objet=None, champ="", valeur=""):
    cible = objet if objet is not None else cv
    ContenuExemple.objects.create(cv=cv, content_type=ContentType.objects.get_for_model(cible),
                                  object_id=cible.pk, champ=champ, valeur=valeur)


def _figer_selection(cv):
    """Dans l'éditeur, une sélection vide veut dire « tout afficher ». Avant d'ajouter
    les exemples, on coche explicitement ce que l'utilisateur voyait déjà."""
    profil = cv.profil
    if not cv.liens_experiences.exists():
        for i, e in enumerate(profil.experiences.order_by("ordre", "-date_debut")):
            cv.liens_experiences.create(experience=e, ordre=i)
    for nom in ("formations", "competences", "certifications"):
        if not getattr(cv, nom).exists():
            getattr(cv, nom).add(*getattr(profil, nom).all())


@transaction.atomic
def remplir(cv, niveau="confirme"):
    """Verse le contenu d'exemple du modèle du CV. Renvoie le nombre d'éléments créés."""
    niveau = niveau if niveau in dict(NIVEAUX_EXEMPLE) else "confirme"
    effacer(cv)                                     # jamais deux exemples l'un sur l'autre
    ex, ex_profil = cv_exemple(cv.modele, niveau)
    profil = cv.profil
    _figer_selection(cv)
    n = 0

    for champ, texte in (("titre_affiche", ex.titre_final), ("resume_affiche", ex.resume_final)):
        if not getattr(cv, champ):                  # on n'écrase jamais un texte de l'utilisateur
            setattr(cv, champ, texte)
            _noter(cv, champ=champ, valeur=texte)
    cv.save(update_fields=list(CHAMPS_TEXTE))

    for i, e in enumerate(ex.experiences_affichees):
        exp = Experience.objects.create(profil=profil, poste=e.poste, entreprise=e.entreprise,
                                        lieu=e.affiche.get("lieu", ""), date_debut=e.date_debut,
                                        date_fin=e.date_fin, en_cours=e.en_cours,
                                        missions=e.affiche.get("missions", ""), ordre=i)
        for j, r in enumerate(e.realisations_affichees):
            Realisation.objects.create(experience=exp, texte=r.texte, ordre=j)
        cv.liens_experiences.create(experience=exp, ordre=i)
        _noter(cv, exp); n += 1

    for i, f in enumerate(ex.formations_affichees):
        form = Formation.objects.create(profil=profil, diplome=f.diplome, etablissement=f.etablissement,
                                        date_debut=f.date_debut, date_fin=f.date_fin, en_cours=f.en_cours,
                                        mention=f.affiche.get("mention", ""), lieu=f.affiche.get("lieu", ""),
                                        description=f.affiche.get("description", ""), ordre=i)
        cv.formations.add(form); _noter(cv, form); n += 1

    categories = {v for v, _ in Competence._meta.get_field("categorie").choices or []}
    for i, c in enumerate(ex.competences_affichees):
        deja = profil.competences.filter(nom__iexact=c.nom).first()
        if deja:                                    # déjà dans son profil : on la coche, sans la marquer « exemple »
            cv.competences.add(deja)
            continue
        comp = Competence.objects.create(profil=profil, nom=c.nom, niveau=c.niveau, ordre=i,
                                         categorie=c.categorie if (not categories or c.categorie in categories)
                                         else Competence._meta.get_field("categorie").default)
        cv.competences.add(comp); _noter(cv, comp); n += 1

    for c in ex.certifications_affichees:
        if profil.certifications.filter(intitule__iexact=c.intitule).exists():
            continue
        cert = Certification.objects.create(profil=profil, intitule=c.intitule, organisme=c.organisme,
                                            date_obtention=c.date_obtention)
        cv.certifications.add(cert); _noter(cv, cert); n += 1

    niveaux_langue = {v for v, _ in Langue._meta.get_field("niveau").choices or []}
    for l in ex_profil.langues.all:
        if profil.langues.filter(nom__iexact=l.nom).exists():
            continue                                # la langue est déjà dans son profil
        lg = Langue.objects.create(profil=profil, nom=l.nom,
                                   niveau=l.niveau if (not niveaux_langue or l.niveau in niveaux_langue)
                                   else Langue._meta.get_field("niveau").default)
        _noter(cv, lg); n += 1
    return n


@transaction.atomic
def effacer(cv, type_nom=None, pk=None):
    """Efface tout le contenu d'exemple du CV, ou un seul élément (type_nom + pk)."""
    lignes = cv.contenus_exemple.select_related("content_type")
    if type_nom:
        lignes = lignes.filter(content_type=ContentType.objects.get_for_model(TYPES[type_nom]), object_id=pk)
    vides = []
    for ligne in lignes:
        if ligne.champ:                              # texte du CV : effacé seulement s'il n'a pas été retouché
            if getattr(cv, ligne.champ) == ligne.valeur:
                setattr(cv, ligne.champ, "")
                vides.append(ligne.champ)
        elif ligne.objet is not None:
            ligne.objet.delete()                     # supprime aussi les liens avec le CV
    lignes.delete()
    if vides:
        cv.save(update_fields=vides)


def garder(cv, type_nom, pk):
    """L'utilisateur garde l'élément : il n'est plus considéré comme un exemple."""
    cv.contenus_exemple.filter(content_type=ContentType.objects.get_for_model(TYPES[type_nom]), object_id=pk).delete()


def etat(cv):
    """{"experience": [ids], …, "champs": ["titre_affiche"], "total": n} pour l'éditeur."""
    resultat = {nom: [] for nom in TYPES}
    resultat["champs"] = []
    modeles = {ContentType.objects.get_for_model(m).pk: nom for nom, m in TYPES.items()}
    for ligne in cv.contenus_exemple.all():
        if ligne.champ:
            if getattr(cv, ligne.champ) == ligne.valeur:
                resultat["champs"].append(ligne.champ)
        elif ligne.content_type_id in modeles:
            resultat[modeles[ligne.content_type_id]].append(ligne.object_id)
    resultat["total"] = sum(len(v) for v in resultat.values())
    return resultat
