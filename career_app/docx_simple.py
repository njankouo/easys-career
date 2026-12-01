"""
Fichiers Word (.docx) sans dépendance : lettre de motivation et CV.

Un .docx est une archive zip de quelques fichiers XML. On n'écrit que le nécessaire, avec des
mises en forme directes (police, taille, couleur, retraits, taquet à droite), si bien que le
fichier s'ouvre proprement dans Word, LibreOffice, Google Docs et WPS (très utilisé sur mobile).

    lettre_docx(lettre, contexte)  -> bytes
    cv_docx(cv)                    -> bytes
"""
import io
import zipfile
from xml.sax.saxutils import escape

LARGEUR_TEXTE = 9638          # largeur utile en vingtièmes de point (A4, marges de 2 cm)


def _couleur(hexa, defaut="1F2937"):
    h = (hexa or "").lstrip("#")
    return h.upper() if len(h) == 6 else defaut


def _run(texte, gras=False, italique=False, taille=None, couleur=None, police=None):
    props = []
    if police:
        props.append(f'<w:rFonts w:ascii="{escape(police)}" w:hAnsi="{escape(police)}" w:cs="{escape(police)}"/>')
    if gras:
        props.append("<w:b/>")
    if italique:
        props.append("<w:i/>")
    if couleur:
        props.append(f'<w:color w:val="{couleur}"/>')
    if taille:
        props.append(f'<w:sz w:val="{int(taille * 2)}"/><w:szCs w:val="{int(taille * 2)}"/>')
    rpr = f"<w:rPr>{''.join(props)}</w:rPr>" if props else ""
    morceaux = str(texte).split("\t")
    xml = []
    for i, m in enumerate(morceaux):
        if i:
            xml.append(f"<w:r>{rpr}<w:tab/></w:r>")
        lignes = m.split("\n")
        for j, l in enumerate(lignes):
            if j:
                xml.append(f"<w:r>{rpr}<w:br/></w:r>")
            if l:
                xml.append(f'<w:r>{rpr}<w:t xml:space="preserve">{escape(l)}</w:t></w:r>')
    return "".join(xml)


def _para(runs, aligne=None, avant=0, apres=80, retrait=0, suspendu=0, taquet_droite=False, filet=None, interligne=276):
    props = []
    if taquet_droite:
        props.append(f'<w:tabs><w:tab w:val="right" w:pos="{LARGEUR_TEXTE}"/></w:tabs>')
    if filet:
        props.append(f'<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="2" w:color="{filet}"/></w:pBdr>')
    props.append(f'<w:spacing w:before="{avant}" w:after="{apres}" w:line="{interligne}" w:lineRule="auto"/>')
    if retrait or suspendu:
        props.append(f'<w:ind w:left="{retrait}" w:hanging="{suspendu}"/>')
    if aligne:
        props.append(f'<w:jc w:val="{aligne}"/>')
    return f"<w:p><w:pPr>{''.join(props)}</w:pPr>{runs}</w:p>"


class Document:
    def __init__(self, police="Calibri", taille=10.5, couleur="1F2937"):
        self.police, self.taille, self.accent = police, taille, couleur
        self.corps = []

    def r(self, texte, **k):
        k.setdefault("police", self.police)
        k.setdefault("taille", self.taille)
        return _run(texte, **k)

    def ajouter(self, runs, **k):
        self.corps.append(_para(runs, **k))

    def texte(self, texte, **k):
        style = {c: k.pop(c) for c in ("gras", "italique", "taille", "couleur") if c in k}
        self.ajouter(self.r(texte, **style), **k)

    def titre_section(self, texte):
        self.ajouter(self.r(texte.upper(), gras=True, taille=self.taille + 1, couleur=self.accent), avant=240, apres=100, filet=self.accent)

    def puce(self, texte):
        self.ajouter(self.r("•\t" + texte), retrait=360, suspendu=360, apres=40)

    def octets(self, marges_cm=2):
        m = int(marges_cm * 567)
        sect = (f'<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                f'<w:pgMar w:top="{m}" w:right="{m}" w:bottom="{m}" w:left="{m}" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>')
        document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                    f"<w:body>{''.join(self.corps)}{sect}</w:body></w:document>")
        styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                  '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                  f'<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{self.police}" w:hAnsi="{self.police}" w:cs="{self.police}"/>'
                  f'<w:sz w:val="{int(self.taille * 2)}"/><w:lang w:val="fr-FR"/></w:rPr></w:rPrDefault>'
                  '<w:pPrDefault><w:pPr><w:spacing w:after="80"/></w:pPr></w:pPrDefault></w:docDefaults>'
                  '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')
        tampon = io.BytesIO()
        with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                       '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                       '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                       '<Default Extension="xml" ContentType="application/xml"/>'
                       '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                       '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
                       '</Types>')
            z.writestr("_rels/.rels",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                       '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                       '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                       '</Relationships>')
            z.writestr("word/_rels/document.xml.rels",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                       '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                       '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
                       '</Relationships>')
            z.writestr("word/document.xml", document)
            z.writestr("word/styles.xml", styles)
        return tampon.getvalue()


MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def _date_longue(d, langue):
    if not d:
        return ""
    return f"{MONTHS[d.month - 1]} {d.day}, {d.year}" if langue == "en" else f"{d.day} {MOIS[d.month - 1]} {d.year}"


# ---------------------------------------------------------------------------
# Lettre
# ---------------------------------------------------------------------------
def lettre_docx(lettre, ctx):
    """ctx : le contexte de lettres/lettre.html (contexte_lettre)."""
    en = lettre.langue == "en"
    profil = ctx["profil"]
    u = profil.utilisateur
    nom = u.get_full_name() or u.username
    doc = Document(police=lettre.police_texte_finale if lettre.police_texte_finale in ("Arial", "Calibri", "Georgia", "Lato", "Roboto", "Inter") else "Calibri",
                   taille=11, couleur=_couleur(lettre.couleur_finale))
    doc.texte(nom, gras=True, taille=18, couleur=doc.accent, apres=20)
    titre = (lettre.cv.titre_affiche if lettre.cv_id else "") or profil.titre
    if titre:
        doc.texte(titre, couleur="4A5658", apres=40)
    coord = [profil.telephone, profil.email_public or u.email,
             ", ".join(x for x in (ctx.get("ville_nom"), ctx.get("pays_nom")) if x)]
    doc.texte("\n".join(c for c in coord if c), taille=9.5, couleur="4A5658", apres=360)
    dest = [lettre.destinataire_nom, lettre.destinataire_fonction, lettre.entreprise, lettre.destinataire_adresse]
    runs = []
    for i, ligne in enumerate(x for x in dest if x):
        runs.append(doc.r(("\n" if i else "") + ligne, gras=ligne in (lettre.destinataire_nom, lettre.entreprise)))
    if runs:
        doc.ajouter("".join(runs), retrait=5200, apres=360)
    quand = _date_longue(lettre.date_lettre or ctx.get("aujourdhui"), lettre.langue)
    lieu = lettre.lieu_redaction
    doc.texte((f"{lieu}, {quand}" if en else f"Fait à {lieu}, le {quand}") if lieu else quand, aligne="right", couleur="4A5658", apres=360)
    doc.ajouter(doc.r("Subject: " if en else "Objet : ", gras=True, couleur=doc.accent) + doc.r(lettre.objet, gras=True), apres=60)
    if lettre.reference_offre:
        doc.texte(("Reference: " if en else "Référence : ") + lettre.reference_offre, taille=10, couleur="4A5658")
    doc.texte(lettre.formule_appel, avant=240, apres=160)
    for p in ctx["paragraphes"]:
        doc.texte(p.contenu, aligne="both", apres=160)
    doc.texte(lettre.formule_politesse, aligne="both", avant=80, apres=480)
    doc.texte(nom, gras=True, couleur=doc.accent, aligne="right", apres=360)
    if lettre.pieces_jointes:
        doc.texte(("Enclosures: " if en else "Pièces jointes : ") + lettre.pieces_jointes, taille=9.5, couleur="4A5658")
    return doc.octets()


# ---------------------------------------------------------------------------
# CV (une colonne : la mise en page que les recruteurs et les logiciels de tri lisent le mieux)
# ---------------------------------------------------------------------------
def _periode(debut, fin, en_cours, langue):
    f = lambda d: d.strftime("%m/%Y") if d else ""
    fin_txt = ("Present" if langue == "en" else "aujourd'hui") if en_cours else f(fin)
    return " – ".join(x for x in (f(debut), fin_txt) if x)


def donnees_cv(cv):
    """Contenu du CV, avec la même règle que le rendu : éléments choisis, sinon tout le profil."""
    p = cv.profil
    liens = list(cv.liens_experiences.select_related("experience").order_by("ordre"))
    if liens:
        exps = []
        for l in liens:
            e = l.experience
            reals = list(l.realisations_retenues.all()) or list(e.realisations.all())
            exps.append({"poste": l.poste or e.poste, "entreprise": e.entreprise, "lieu": e.lieu, "missions": l.missions or e.missions,
                         "periode": _periode(e.date_debut, e.date_fin, e.en_cours, cv.langue), "realisations": reals})
    else:
        exps = [{"poste": e.poste, "entreprise": e.entreprise, "lieu": e.lieu, "missions": e.missions,
                 "periode": _periode(e.date_debut, e.date_fin, e.en_cours, cv.langue), "realisations": list(e.realisations.all())}
                for e in p.experiences.order_by("-en_cours", "-date_debut")]
    choisis = lambda nom: list(getattr(cv, nom).all()) or list(getattr(p, nom).all())
    return {"experiences": exps, "formations": choisis("formations"), "competences": choisis("competences"),
            "certifications": choisis("certifications"), "langues": list(p.langues.all()),
            "benevolat": list(p.benevolats.all()) if hasattr(p, "benevolats") else [],
            "interets": list(p.centres_interet.all()) if hasattr(p, "centres_interet") else []}


def cv_docx(cv):
    en = cv.langue == "en"
    p, u = cv.profil, cv.profil.utilisateur
    d = donnees_cv(cv)
    doc = Document(police="Calibri", taille=10.5, couleur=_couleur(getattr(cv, "couleur_finale", "") or cv.couleur_principale, "123F47"))
    doc.texte(u.get_full_name() or u.username, gras=True, taille=20, couleur=doc.accent, apres=20)
    titre = cv.titre_affiche or p.titre
    if titre:
        doc.texte(titre, taille=12, couleur="4A5658", apres=60)
    ville = getattr(getattr(p, "ville", None), "name", "") or ""
    coord = [x for x in (p.telephone, p.email_public or u.email, ville, p.linkedin, p.site_web) if x]
    if coord and cv.afficher_coordonnees:
        doc.texte("  |  ".join(coord), taille=9.5, couleur="4A5658", apres=120)
    resume = cv.resume_affiche or p.resume
    if resume:
        doc.titre_section("Profile" if en else "Profil")
        doc.texte(resume, aligne="both")
    if d["experiences"]:
        doc.titre_section("Professional experience" if en else "Expérience professionnelle")
        for e in d["experiences"]:
            doc.ajouter(doc.r(e["poste"], gras=True) + doc.r("\t" + e["periode"], couleur="4A5658", taille=9.5), taquet_droite=True, avant=120, apres=0)
            doc.texte(", ".join(x for x in (e["entreprise"], e["lieu"]) if x), italique=True, couleur=doc.accent, apres=60)
            for ligne in (e["missions"] or "").splitlines():
                ligne = ligne.strip(" •-–\t")
                if ligne:
                    doc.puce(ligne)
            for r in e["realisations"]:
                chiffre = f"{r.valeur:g} {r.unite} ".replace(".", ",") if r.valeur is not None else ""
                doc.puce(f"{chiffre}{r.texte}".strip())
    if d["formations"]:
        doc.titre_section("Education" if en else "Formation")
        for f in d["formations"]:
            doc.ajouter(doc.r(" – ".join(x for x in (f.diplome, f.domaine) if x), gras=True)
                        + doc.r("\t" + _periode(f.date_debut, f.date_fin, f.en_cours, cv.langue), couleur="4A5658", taille=9.5),
                        taquet_droite=True, avant=80, apres=0)
            doc.texte(", ".join(x for x in (f.etablissement, f.lieu, f.mention) if x), italique=True, couleur="4A5658", apres=60)
    if d["competences"]:
        doc.titre_section("Skills" if en else "Compétences")
        groupes = {}
        for c in d["competences"]:
            groupes.setdefault(c.get_categorie_display(), []).append(c.nom)
        for g, noms in groupes.items():
            doc.ajouter(doc.r(g + " : ", gras=True) + doc.r(", ".join(noms)), apres=40)
    if d["langues"]:
        doc.titre_section("Languages" if en else "Langues")
        doc.texte("  |  ".join(f"{l.nom} ({l.get_niveau_display()})" for l in d["langues"]))
    if d["certifications"]:
        doc.titre_section("Certifications")
        for c in d["certifications"]:
            doc.puce(", ".join(x for x in (c.intitule, c.organisme, c.date_obtention.strftime("%Y") if c.date_obtention else "") if x))
    if d["benevolat"]:
        doc.titre_section("Volunteering" if en else "Engagement associatif")
        for b in d["benevolat"]:
            doc.puce(f"{b.role}, {b.organisation}")
    if d["interets"]:
        doc.titre_section("Interests" if en else "Centres d'intérêt")
        doc.texte(", ".join(i.nom for i in d["interets"]))
    return doc.octets(marges_cm=1.8)
