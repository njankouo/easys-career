"""Chiffres réels du tableau de bord de l'administration (admin.html).

    tableau(request) → dict prêt pour {{ tableau|json_script:"tableau-admin" }} et les {{ tableau.… }} du gabarit

Chaque bloc est calculé à part : une table absente ou une erreur dans un bloc ne casse pas la page,
le bloc concerné s'affiche simplement vide. Ce qui n'est pas encore mesuré par la plateforme
(visiteurs du site, coût de l'assistant, temps de réponse…) est affiché « — » et jamais inventé.
"""
import logging
from collections import Counter, OrderedDict
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Count, Q, Sum
from django.urls import NoReverseMatch, reverse
from django.utils import timezone

from . import models as M

journal = logging.getLogger(__name__)

MOIS_COURTS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
MOIS_LONGS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
COULEURS_MOYENS = {"Orange Money": "#E07B2E", "MTN MoMo": "#E3B23C", "Carte bancaire": "#2B3A67", "Autre": "#8C92A3"}
STATUTS_PAIEMENT = {"reussi": "Réussi", "echoue": "Échoué", "en_attente": "En attente", "annule": "Annulé"}


# -----------------------------------------------------------------------------
# Mise en forme
# -----------------------------------------------------------------------------
def nb(n):
    return f"{int(n or 0):,}".replace(",", " ")


def court(n):
    """2 815 000 → « 2,8 M » ; 184 000 → « 184 k » ; 950 → « 950 »."""
    n = int(n or 0)
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}".replace(".", ",") + " M"
    if n >= 10_000:
        return f"{round(n / 1000)} k"
    return nb(n)


def ecart(actuel, avant):
    if not avant:
        return ("nouveau" if actuel else "—"), ("haut" if actuel else "neutre")
    p = round((actuel - avant) / avant * 100)
    return (f"+{p} %" if p >= 0 else f"−{abs(p)} %"), ("haut" if p > 0 else "neutre" if p == 0 else "bas")


def quand(d):
    if not d:
        return "Jamais"
    maintenant = timezone.now()
    d = timezone.localtime(d) if timezone.is_aware(d) else d
    delta = maintenant - d
    if delta < timedelta(minutes=1):
        return "À l'instant"
    if delta < timedelta(hours=1):
        return f"Il y a {int(delta.total_seconds() // 60)} min"
    if delta < timedelta(hours=24) and d.date() == timezone.localdate():
        return f"Aujourd'hui, {d:%H} h {d:%M}"
    if d.date() == timezone.localdate() - timedelta(days=1):
        return f"Hier, {d:%H} h {d:%M}"
    if delta < timedelta(days=7):
        return f"Il y a {delta.days} j"
    return date_fr(d)


def date_fr(d):
    return f"{d.day} {MOIS_COURTS[d.month - 1]} {d.year}" if d else "—"


def initiales(nom):
    return "".join(m[0] for m in nom.split()[:2]).upper() or "?"


def moyen_lisible(m):
    m = (m or "").lower()
    if "orange" in m or m.startswith("om"):
        return "Orange Money"
    if "mtn" in m or "momo" in m:
        return "MTN MoMo"
    if any(x in m for x in ("carte", "card", "visa", "master")):
        return "Carte bancaire"
    return "Autre"


def nom_de(u):
    return (u.get_full_name() or u.username) if u else "—"


def _url(nom, *args):
    try:
        return reverse(nom, args=args)
    except NoReverseMatch:
        return ""


def _bloc(fonction, defaut):
    try:
        return fonction()
    except Exception:
        journal.exception("Tableau de bord : bloc %s non calculé", fonction.__name__)
        return defaut


def _modele(nom):
    return getattr(M, nom, None)


# -----------------------------------------------------------------------------
# Calculs
# -----------------------------------------------------------------------------
def tableau(request):
    U = get_user_model()
    maintenant = timezone.now()
    j30, j60 = maintenant - timedelta(days=30), maintenant - timedelta(days=60)
    debut_mois = timezone.localtime(maintenant).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    Paiement, Abonnement = _modele("Paiement"), _modele("Abonnement")
    R = {}

    def premium_ids():
        ids = set()
        if Abonnement:
            ids |= set(Abonnement.objects.filter(fin__gte=maintenant).values_list("utilisateur_id", flat=True))
        if any(f.name == "est_premium" for f in U._meta.concrete_fields):
            ids |= set(U.objects.filter(est_premium=True).values_list("pk", flat=True))
        return ids
    premium = _bloc(premium_ids, set())

    # ---- Indicateurs de la vue d'ensemble
    def indicateurs():
        def serie(qs, champ, pas=7, n=9):
            return [qs.filter(**{f"{champ}__gte": maintenant - timedelta(days=pas * (n - i)),
                                 f"{champ}__lt": maintenant - timedelta(days=pas * (n - i - 1))}).count() for i in range(n)]

        def cumul(qs, champ, n=9, pas=7):
            return [qs.filter(**{f"{champ}__lt": maintenant - timedelta(days=pas * (n - i - 1))}).count() for i in range(n)]

        total = U.objects.count()
        inscrits, avant = U.objects.filter(date_joined__gte=j30).count(), U.objects.filter(date_joined__gte=j60, date_joined__lt=j30).count()
        lignes = [["Utilisateurs", nb(total), "", *ecart(total, total - inscrits), cumul(U.objects.all(), "date_joined")],
                  ["Inscriptions", nb(inscrits), "", *ecart(inscrits, avant), serie(U.objects.all(), "date_joined")]]
        abonnes_avant = Abonnement.objects.filter(debut__lte=j30, fin__gte=j30).values("utilisateur").distinct().count() if Abonnement else 0
        lignes.append(["Abonnés Premium", nb(len(premium)), "", *ecart(len(premium), abonnes_avant),
                       [Abonnement.objects.filter(debut__lte=maintenant - timedelta(days=7 * (8 - i)), fin__gte=maintenant - timedelta(days=7 * (8 - i))).values("utilisateur").distinct().count() for i in range(9)] if Abonnement else [0] * 9])
        if Paiement:
            ok = Paiement.objects.filter(statut="reussi")
            rev = ok.filter(date_creation__gte=debut_mois).aggregate(s=Sum("montant"))["s"] or 0
            mois_avant = (debut_mois - timedelta(days=1)).replace(day=1)
            rev_avant = ok.filter(date_creation__gte=mois_avant, date_creation__lt=debut_mois).aggregate(s=Sum("montant"))["s"] or 0
            lignes.append(["Revenus du mois", court(rev), "FCFA", *ecart(rev, rev_avant),
                           [ok.filter(date_creation__gte=maintenant - timedelta(days=7 * (9 - i)), date_creation__lt=maintenant - timedelta(days=7 * (8 - i))).aggregate(s=Sum("montant"))["s"] or 0 for i in range(9)]])
        docs = M.CV.objects.count() + M.LettreMotivation.objects.count()
        docs30 = M.CV.objects.filter(date_creation__gte=j30).count() + M.LettreMotivation.objects.filter(date_creation__gte=j30).count()
        docs60 = M.CV.objects.filter(date_creation__gte=j60, date_creation__lt=j30).count() + M.LettreMotivation.objects.filter(date_creation__gte=j60, date_creation__lt=j30).count()
        lignes.append(["Documents créés", nb(docs), "", *ecart(docs30, docs60),
                       [a + b for a, b in zip(serie(M.CV.objects.all(), "date_creation"), serie(M.LettreMotivation.objects.all(), "date_creation"))]])
        UA = _modele("UsageAssistant")
        if UA:
            usages = list(UA.objects.values("mois").annotate(s=Sum("compte")).order_by("mois"))
            ce_mois = usages[-1]["s"] if usages else 0
            avant_m = usages[-2]["s"] if len(usages) > 1 else 0
            s9 = [u["s"] for u in usages[-9:]]
            lignes.append(["Usage de l'assistant", nb(ce_mois), "ce mois", *ecart(ce_mois, avant_m), [0] * (9 - len(s9)) + s9])
        return lignes
    R["indicateurs"] = _bloc(indicateurs, [])

    def assistant():
        UA = _modele("UsageAssistant")
        if not UA:
            return {}
        usages = list(UA.objects.values("mois").annotate(s=Sum("compte")).order_by("mois"))[-6:]
        haut = max([u["s"] for u in usages] or [1]) or 1
        ce_mois = usages[-1]["s"] if usages else 0
        avant = usages[-2]["s"] if len(usages) > 1 else 0
        def lib(m):
            try:
                return f"{MOIS_LONGS[m.month - 1].capitalize()} {m.year}"
            except AttributeError:
                return str(m)
        return {"usage_ia": [[lib(u["mois"]), nb(u["s"]), round(u["s"] / haut * 100)] for u in reversed(usages)],
                "ia_mois": nb(ce_mois), "ia_ecart": ecart(ce_mois, avant)[0]}
    R.update(_bloc(assistant, {"usage_ia": [], "ia_mois": "0", "ia_ecart": "—"}))

    # ---- Graphique des 30 derniers jours
    def graphique():
        jours = [timezone.localdate() - timedelta(days=29 - i) for i in range(30)]
        par_jour = Counter(timezone.localtime(d).date() for d in U.objects.filter(date_joined__gte=maintenant - timedelta(days=31)).values_list("date_joined", flat=True))
        prem = Counter()
        if Paiement:
            prem = Counter(timezone.localtime(d).date() for d in Paiement.objects.filter(statut="reussi", date_creation__gte=maintenant - timedelta(days=31)).values_list("date_creation", flat=True))
        return {"inscr": [par_jour.get(j, 0) for j in jours], "prem": [prem.get(j, 0) for j in jours],
                "jours": [f"{j.day} {MOIS_COURTS[j.month - 1]}" for j in jours],
                "periode": f"Par jour, du {jours[0].day} {MOIS_LONGS[jours[0].month - 1]} au {jours[-1].day} {MOIS_LONGS[jours[-1].month - 1]}"}
    R.update(_bloc(graphique, {"inscr": [0] * 30, "prem": [0] * 30, "jours": [""] * 30, "periode": ""}))

    # ---- Entonnoir (30 jours)
    def entonnoir():
        nouveaux = U.objects.filter(date_joined__gte=j30)
        profil_ok = nouveaux.filter(Q(profil__experiences__isnull=False) | Q(profil__formations__isnull=False)).distinct().count()
        avec_cv = nouveaux.filter(profil__cvs__isnull=False).distinct().count()
        passes = len(set(nouveaux.values_list("pk", flat=True)) & premium)
        return [["Inscrits", nouveaux.count()], ["Parcours renseigné", profil_ok], ["Premier CV créé", avec_cv], ["Passés à Premium", passes]]
    R["etapes"] = _bloc(entonnoir, [["Inscrits", 0], ["Parcours renseigné", 0], ["Premier CV créé", 0], ["Passés à Premium", 0]])

    # ---- Paiements
    def paiements():
        if not Paiement:
            return {}
        mois_qs = Paiement.objects.filter(date_creation__gte=debut_mois)
        ok_mois = mois_qs.filter(statut="reussi")
        total = ok_mois.aggregate(s=Sum("montant"))["s"] or 0
        par_moyen = OrderedDict()
        for p in ok_mois.values("moyen", "montant"):
            k = moyen_lisible(p["moyen"])
            par_moyen[k] = par_moyen.get(k, 0) + p["montant"]
        parts = [[k, round(v / total * 100) if total else 0, COULEURS_MOYENS[k], nb(v)] for k, v in sorted(par_moyen.items(), key=lambda x: -x[1])]
        operateurs = []
        compte = Counter()
        echecs = Counter()
        for p in mois_qs.exclude(statut="en_attente").values("moyen", "statut"):
            k = moyen_lisible(p["moyen"]); compte[k] += 1
            if p["statut"] in ("echoue", "annule"):
                echecs[k] += 1
        for k, n in compte.most_common():
            taux = round(echecs[k] / n * 100) if n else 0
            operateurs.append([k, 100 - taux, f"{taux} % d'échecs", taux >= 5, n])
        # 6 derniers mois
        mois = []
        d = debut_mois
        bornes = []
        for _ in range(6):
            bornes.insert(0, d)
            d = (d - timedelta(days=1)).replace(day=1)
        sommes = []
        for i, b in enumerate(bornes):
            fin = bornes[i + 1] if i + 1 < len(bornes) else maintenant + timedelta(days=1)
            sommes.append(Paiement.objects.filter(statut="reussi", date_creation__gte=b, date_creation__lt=fin).aggregate(s=Sum("montant"))["s"] or 0)
        grand = max(sommes) >= 1_000_000
        diviseur = 1_000_000 if grand else 1000
        mois = [[MOIS_COURTS[b.month - 1], round(s / diviseur, 2)] for b, s in zip(bornes, sommes)]
        premier = next((s for s in sommes if s), 0)
        evolution = ecart(sommes[-1], premier)[0] if premier and sommes[-1] != premier else ""
        dernieres = [[p.reference, p.nom_client or nom_de(p.utilisateur) or p.email, p.montant, moyen_lisible(p.moyen),
                      quand(p.date_creation), STATUTS_PAIEMENT.get(p.statut, p.statut)]
                     for p in Paiement.objects.select_related("utilisateur").order_by("-date_creation")[:30]]
        termines = mois_qs.exclude(statut="en_attente").count()
        echoues = mois_qs.filter(statut__in=("echoue", "annule")).count()
        rev30 = Paiement.objects.filter(statut="reussi", date_creation__gte=j30).aggregate(s=Sum("montant"))["s"] or 0
        rev60 = Paiement.objects.filter(statut="reussi", date_creation__gte=j60, date_creation__lt=j30).aggregate(s=Sum("montant"))["s"] or 0
        expires = Abonnement.objects.filter(fin__gte=j30, fin__lt=maintenant).exclude(utilisateur_id__in=premium).values("utilisateur").distinct().count() if Abonnement else 0
        nouveaux_abonnes = Abonnement.objects.filter(debut__gte=debut_mois).values("utilisateur").distinct().count() if Abonnement else 0
        pire = max(operateurs, key=lambda o: 100 - o[1]) if operateurs else None
        return {
            "parts": parts, "total_mois": court(total), "operateurs": operateurs, "mois": mois,
            "unite_revenus": "En millions de FCFA" if grand else "En milliers de FCFA", "evolution_revenus": evolution,
            "debut_serie": mois[0][0] if mois else "", "paiements": dernieres,
            "nb_transactions_mois": nb(mois_qs.count()), "nb_affichees": nb(len(dernieres)),
            "revenu_30j": nb(rev30), "ecart_revenu": ecart(rev30, rev60)[0],
            "nouveaux_abonnes": nb(nouveaux_abonnes),
            "desabonnements": (f"{round(expires / (len(premium) + expires) * 100, 1)} %".replace(".", ",") if (len(premium) + expires) else "0 %"),
            "echecs": (f"{round(echoues / termines * 100, 1)} %".replace(".", ",") if termines else "0 %"),
            "echecs_detail": (f"{pire[2].split(' ')[0]} % chez {pire[0]}" if pire and pire[1] < 100 else "Aucun échec ce mois-ci"),
            "mois_nom": f"{MOIS_LONGS[debut_mois.month - 1].capitalize()} {debut_mois.year}",
        }
    R.update(_bloc(paiements, {}))

    # ---- Pays et modèles
    def pays():
        lignes = list(M.Profil.objects.values("pays__name").annotate(n=Count("pk")).order_by("-n"))
        tete, reste = lignes[:5], sum(l["n"] for l in lignes[5:])
        haut = tete[0]["n"] if tete else 1
        sortie = [[l["pays__name"] or "Non renseigné", nb(l["n"]), round(l["n"] / haut * 100)] for l in tete]
        if reste:
            sortie.append(["Autres pays", nb(reste), round(reste / haut * 100)])
        return sortie
    R["pays"] = _bloc(pays, [])

    def modeles():
        usage = dict(M.CV.objects.values_list("modele").annotate(n=Count("pk")))
        total = sum(usage.values()) or 1
        lignes = []
        for m in M.ModeleCV.objects.all().order_by("-actif", "nom"):
            n = usage.get(m.pk, 0)
            lignes.append([m.nom, getattr(m, "get_disposition_display", lambda: "")() or (m.description or "")[:60],
                           m.couleur_defaut or "#2B3A67", getattr(m, "couleur_secondaire_defaut", "") or "#C9A04E",
                           bool(m.est_premium), bool(m.actif), nb(n), round(n / total * 100)])
        lignes.sort(key=lambda l: -int(l[6].replace(" ", "")))
        top = [[l[0] + (" (Premium)" if l[4] else ""), f"{l[7]} %", round(l[7] / (lignes[0][7] or 1) * 100)] for l in lignes[:6]] if lignes else []
        return {"modeles": lignes, "top_modeles": top}
    R.update(_bloc(modeles, {"modeles": [], "top_modeles": []}))

    # ---- Activité de l'équipe et journal (historique de l'admin Django)
    def activite():
        from django.contrib.admin.models import LogEntry, ADDITION, CHANGE, DELETION
        libelles = {ADDITION: ("a ajouté", "t-ok", "Ajout"), CHANGE: ("a modifié", "t-neutre", "Modification"), DELETION: ("a supprimé", "t-attention", "Suppression")}
        entrees = list(LogEntry.objects.select_related("user", "content_type").order_by("-action_time")[:30])
        equipe = [[initiales(nom_de(e.user)), nom_de(e.user), f"{libelles.get(e.action_flag, ('a agi sur', '', ''))[0]} {e.object_repr[:60]}",
                   quand(e.action_time), libelles.get(e.action_flag, ("", "t-neutre", ""))[1], libelles.get(e.action_flag, ("", "", "Action"))[2]]
                  for e in entrees[:4]]
        def texte(e):
            if e.change_message and not e.change_message.lstrip().startswith("["):
                return e.change_message[:160]                       # message écrit par EasyCareer
            return f"{libelles.get(e.action_flag, ('Action', '', ''))[2]} : {e.object_repr[:80]}" + (f" ({e.content_type.name})" if e.content_type else "")
        lignes = [[quand(e.action_time), texte(e), nom_de(e.user), "—",
                   "Attention" if e.action_flag == DELETION else "Info"] for e in entrees]
        return {"activite_equipe": equipe, "journal": lignes}
    R.update(_bloc(activite, {"activite_equipe": [], "journal": []}))

    # ---- Utilisateurs (les 100 plus récents)
    def utilisateurs():
        total = U.objects.count()
        qs = U.objects.select_related("profil", "profil__pays").order_by("-date_joined")[:100]
        lignes = []
        for u in qs:
            p = getattr(u, "profil", None)
            docs = (p.cvs.count() + p.lettres_motivation.count()) if p else 0
            formule = "Suspendu" if not u.is_active else ("Premium" if u.pk in premium else "Gratuit")
            portfolio = getattr(p, "portfolio", None) if p else None
            extra = {
                "vues": VisitePortfolio_compte(portfolio),
                "paiements": (f"{Paiement.objects.filter(utilisateur=u, statut='reussi').count()} réussis" if Paiement else "—"),
                "portfolio": _url("portfolio-public", portfolio.slug) if portfolio and getattr(portfolio, "slug", "") else "",
                "admin": _url("admin:auth_user_change", u.pk),
                "id": u.pk,
                "cvs": (_url(f"admin:{M.CV._meta.app_label}_cv_changelist") + f"?profil__utilisateur__id__exact={u.pk}") if p else "",
                "activite": activite_de(u, p),
            }
            lignes.append([nom_de(u), u.email or "—", (p.pays.name if p and p.pays_id else "—"), formule, docs,
                           date_fr(timezone.localtime(u.date_joined)), quand(u.last_login), extra])
        suspendus = U.objects.filter(is_active=False).count()
        gratuits = total - len(premium) - suspendus
        return {"utilisateurs": lignes, "total_utilisateurs": nb(total), "nb_premium": nb(len(premium)),
                "nb_gratuit": nb(max(gratuits, 0)), "nb_suspendus": nb(suspendus)}
    R.update(_bloc(utilisateurs, {"utilisateurs": [], "total_utilisateurs": "0", "nb_premium": "0", "nb_gratuit": "0"}))

    # ---- Documents importés à analyser (rubrique « Améliorations »)
    def ameliorations():
        IC = _modele("ImportCV")
        if not IC:
            return {}
        lignes, hors, attente_max = [], 0, 0
        for i in IC.objects.select_related("profil__utilisateur").order_by("-date_creation")[:40]:
            heures = round((maintenant - i.date_creation).total_seconds() / 3600, 1)
            statut = "Corrigé" if i.applique else ("Hors délai" if heures >= 24 else ("En cours" if i.score else "Reçu"))
            if statut == "Hors délai":
                hors += 1; attente_max = max(attente_max, heures)
            lignes.append([i.nom_fichier or "Document", nom_de(i.profil.utilisateur), heures,
                           f"Analyse automatique{f', score {i.score}/100' if i.score else ''}", statut, "Non attribué"])
        a_traiter = IC.objects.filter(applique=False).count()
        return {"amelio": lignes, "amelio_a_traiter": nb(a_traiter), "amelio_hors_delai": nb(hors),
                "amelio_en_cours": nb(IC.objects.filter(applique=False).exclude(score=None).count()),
                "amelio_attente_max": f"{int(attente_max)} h" if attente_max else ""}
    R.update(_bloc(ameliorations, {}))

    # ---- Modération : témoignages avec accord de publication, pas encore visibles
    def moderation():
        T = _modele("Temoignage")
        if not T:
            return {"temoignages": [], "nb_temoignages": "0"}
        qs = T.objects.filter(autorisation_publication=True, visible=False).order_by("-date_creation")
        return {"temoignages": [[t.auteur_nom, t.auteur_entreprise or "", t.texte[:400], i] for i, t in enumerate(qs[:20])],
                "nb_temoignages": nb(qs.count())}
    R.update(_bloc(moderation, {"temoignages": [], "nb_temoignages": "0"}))

    # ---- Messages reçus sur les portfolios (il n'existe pas encore de messagerie du support)
    def messages():
        MC = _modele("MessageContact")
        return {"nb_messages_nouveaux": nb(MC.objects.filter(statut="nouveau").count()) if MC else "0"}
    R.update(_bloc(messages, {"nb_messages_nouveaux": "0"}))

    # ---- Équipe
    def equipe():
        return [[nom_de(u), u.email or "—", "Super administrateur" if u.is_superuser else "Équipe",
                 "Tout" if u.is_superuser else ", ".join(sorted({p.split(".")[0] for p in u.get_all_permissions()}))[:60] or "Lecture",
                 quand(u.last_login), i] for i, u in enumerate(U.objects.filter(Q(is_staff=True) | Q(is_superuser=True)).order_by("-is_superuser", "first_name")[:30])]
    R["equipe"] = _bloc(equipe, [])

    # ---- « À traiter maintenant »
    a_traiter = []
    if R.get("amelio_hors_delai", "0") != "0":
        a_traiter.append(["alerte", f"{R['amelio_hors_delai']} document(s) importé(s) en attente depuis plus de 24 h", f"Attente maximale : {R.get('amelio_attente_max', '')}", "ameliorations"])
    if Paiement:
        attente = _bloc(lambda: Paiement.objects.filter(statut="en_attente", date_creation__lt=maintenant - timedelta(minutes=30)).count(), 0)
        if attente:
            a_traiter.append(["paiement", f"{nb(attente)} paiement(s) en attente depuis plus de 30 min", "À vérifier auprès de l'opérateur", "paiements"])
        echoues_jour = _bloc(lambda: Paiement.objects.filter(statut="echoue", date_creation__date=timezone.localdate()).count(), 0)
        if echoues_jour:
            a_traiter.append(["paiement", f"{nb(echoues_jour)} paiement(s) échoué(s) aujourd'hui", R.get("echecs_detail", ""), "paiements"])
    if R.get("nb_temoignages", "0") != "0":
        a_traiter.append(["moderation", f"{R['nb_temoignages']} témoignage(s) à publier", "Accord de publication donné", "moderation"])
    if R.get("nb_messages_nouveaux", "0") != "0":
        a_traiter.append(["message", f"{R['nb_messages_nouveaux']} message(s) de contact non lu(s)", "Reçus sur les portfolios", "support"])
    R["a_traiter"] = a_traiter

    def services():
        from django.conf import settings
        aujourd_hui = timezone.localdate()
        lignes = [["Connexions", nb(U.objects.filter(last_login__date=aujourd_hui).count()), False],
                  ["Inscriptions", nb(U.objects.filter(date_joined__date=aujourd_hui).count()), False]]
        if Paiement:
            fini = Paiement.objects.filter(date_creation__date=aujourd_hui).exclude(statut="en_attente")
            n, ko = fini.count(), fini.filter(statut__in=("echoue", "annule")).count()
            lignes.append(["Paiements", f"{n - ko}/{n} réussis" if n else "Aucun", bool(n and ko / n >= .1)])
        if getattr(settings, "PDF_MOTEUR", "chromium") == "chromium":
            try:
                from .pdf_cv import _chromium
                e = _chromium.etat() if hasattr(_chromium, "etat") else {"travailleurs": 0, "en_attente": 0}
                lignes.append(["PDF en attente", nb(e["en_attente"]), e["en_attente"] > 10])
            except Exception:
                lignes.append(["Moteur PDF", "Chromium", False])
        else:
            lignes.append(["Moteur PDF", "WeasyPrint", False])
        return lignes
    R["services"] = _bloc(services, [])
    R["mesure"] = timezone.localtime(maintenant).strftime("%d/%m/%Y à %H:%M")
    R["url_action"] = _url("espace-administrateur-action")
    return R


def VisitePortfolio_compte(portfolio):
    VP = _modele("VisitePortfolio")
    if not VP or not portfolio:
        return 0
    try:
        return VP.objects.filter(portfolio=portfolio).count()
    except Exception:
        return 0


def activite_de(u, p):
    """Les 3 derniers événements connus d'un compte (documents, paiements)."""
    evenements = []
    if p:
        for cv in p.cvs.order_by("-date_modification")[:2]:
            evenements.append((cv.date_modification, f"CV « {cv.titre_interne or 'sans titre'} » modifié"))
        for l in p.lettres_motivation.order_by("-date_modification")[:2]:
            evenements.append((l.date_modification, f"Lettre « {l.titre or l.entreprise or 'sans titre'} » modifiée"))
    Paiement = _modele("Paiement")
    if Paiement:
        for pa in Paiement.objects.filter(utilisateur=u).order_by("-date_creation")[:2]:
            evenements.append((pa.date_creation, f"Paiement de {nb(pa.montant)} FCFA : {STATUTS_PAIEMENT.get(pa.statut, pa.statut).lower()}"))
    evenements.sort(key=lambda e: e[0], reverse=True)
    return [[t, quand(d)] for d, t in evenements[:3]]
