/* ==========================================================================
   editeur-pro.js — l'atelier de l'éditeur de CV, ajouté à editeur-cv.js sans le modifier
     1. Annuler / rétablir (Ctrl + Z, Ctrl + Maj + Z)
     2. Thèmes (couleurs + polices accordées)
     3. Mise en page : sauts de page visibles, section qui déborde, « Ajuster à une page »
     4. Aperçus : téléphone, noir et blanc, contraste
     5. Qualité : force des phrases, cohérence, check-list avant envoi, mots-clés d'une offre, lecture robot
     6. Export en image (WhatsApp)
     7. Retouche de la photo
   ========================================================================== */
(function () {
  "use strict";
  const racine = document.getElementById("editeur");
  if (!racine) return;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const D = racine.dataset;
  const iframe = $("#ed-iframe");
  const donnees = JSON.parse(($("#ed-pro-donnees") || {}).textContent || "{}");
  const csrf = $("input[name=csrfmiddlewaretoken]", racine)?.value || "";
  const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const HAUTEUR = { a4: 1123, lettre: 1056 };
  const formatPage = () => (racine.querySelector("[data-reglage=taille_page]:checked") || {}).value || D.format || "a4";
  const dire = (t) => { const e = $("#ed-etat-texte"); if (e) { $("#ed-etat").dataset.etat = "ok"; e.textContent = t; } };

  /** Déclenche l'enregistrement d'editeur-cv.js (il écoute « change » sur les réglages). */
  function enregistrerMaintenant() {
    const s = racine.querySelector("[data-reglage=police_titres]");
    if (s) s.dispatchEvent(new Event("change", { bubbles: true }));
  }

  /* =====================================================================
     1. ANNULER / RÉTABLIR
     ===================================================================== */
  function instantane() {
    return JSON.stringify({
      r: $$("[data-reglage]", racine).map((el) => [el.dataset.reglage, el.type === "checkbox" || el.type === "radio" ? el.checked : el.value, el.type === "radio" ? el.value : null]),
      s: $$("#ed-sections > li").map((li) => [li.dataset.id, li.dataset.visible, $("[data-champ=titre]", li).value]),
      e: $$("#ed-experiences > li[data-id]").map((li) => [li.dataset.id, $(".ed-case", li).checked, $("[data-champ=poste]", li).value, $("[data-champ=missions]", li).value]),
      l: $$("[data-liste] input[type=checkbox]", racine).map((i) => i.checked),
    });
  }
  function restaurer(json) {
    const etat = JSON.parse(json);
    etat.r.forEach(([cle, valeur, radio]) => {
      $$(`[data-reglage="${cle}"]`, racine).forEach((el) => {
        if (el.type === "radio") { if (el.value === radio) el.checked = valeur; }
        else if (el.type === "checkbox") el.checked = valeur;
        else el.value = valeur;
      });
    });
    const sections = $("#ed-sections");
    etat.s.forEach(([id, visible, titre]) => {
      const li = $(`#ed-sections > li[data-id="${id}"]`);
      if (!li) return;
      sections.appendChild(li);
      li.dataset.visible = visible; li.classList.toggle("ed-masquee", visible !== "1");
      $(".ed-oeil", li)?.setAttribute("aria-pressed", String(visible === "1"));
      $("[data-champ=titre]", li).value = titre;
    });
    const exps = $("#ed-experiences");
    etat.e.forEach(([id, coche, poste, missions]) => {
      const li = $(`#ed-experiences > li[data-id="${id}"]`);
      if (!li) return;
      exps.appendChild(li);
      $(".ed-case", li).checked = coche; $("[data-champ=poste]", li).value = poste; $("[data-champ=missions]", li).value = missions;
    });
    $$("[data-liste] input[type=checkbox]", racine).forEach((i, k) => { if (k < etat.l.length) i.checked = etat.l[k]; });
    $$("[data-couleurs]", racine).forEach((g) => {
      const v = ($(`[data-reglage="${g.dataset.couleurs}"]`, racine) || {}).value || "";
      $$(".ed-pastille", g).forEach((p) => p.setAttribute("aria-pressed", String(!!v && p.dataset.valeur.toLowerCase() === v.toLowerCase())));
    });
    $$("[data-modele]", racine).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.modele === ($("[data-reglage=modele]", racine) || {}).value)));
    const g = $("[data-reglage=taille_texte]", racine); if (g) g.dispatchEvent(new Event("input", { bubbles: false }));
    enregistrerMaintenant();
  }
  const pile = [instantane()], refaire = [];
  let attente = null, enRestauration = false;
  function memoriser() {
    if (enRestauration) return;
    clearTimeout(attente);
    attente = setTimeout(() => {
      const e = instantane();
      if (e !== pile[pile.length - 1]) { pile.push(e); if (pile.length > 80) pile.shift(); refaire.length = 0; majBoutons(); }
    }, 700);
  }
  function majBoutons() {
    const a = $("#ed-annuler"), r = $("#ed-retablir");
    if (a) a.disabled = pile.length < 2;
    if (r) r.disabled = !refaire.length;
  }
  function annuler() {
    if (pile.length < 2) return;
    refaire.push(pile.pop()); enRestauration = true; restaurer(pile[pile.length - 1]); enRestauration = false; majBoutons(); dire("Modification annulée");
  }
  function retablir() {
    if (!refaire.length) return;
    const e = refaire.pop(); pile.push(e); enRestauration = true; restaurer(e); enRestauration = false; majBoutons(); dire("Modification rétablie");
  }
  ["input", "change", "click"].forEach((t) => racine.addEventListener(t, (ev) => {
    if (ev.target.closest("#ed-annuler, #ed-retablir, .ed-pro-ignorer")) return;
    memoriser();
  }));
  ["#ed-sections", "#ed-experiences"].forEach((s) => { const l = $(s); if (l) new MutationObserver(memoriser).observe(l, { childList: true }); });
  $("#ed-annuler")?.addEventListener("click", annuler);
  $("#ed-retablir")?.addEventListener("click", retablir);
  document.addEventListener("keydown", (e) => {
    if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
    const dansTexte = e.target.matches("input[type=text], input:not([type]), textarea");
    const k = e.key.toLowerCase();
    if (dansTexte) return;                              // le champ garde son propre « annuler »
    if (k === "z" && !e.shiftKey) { e.preventDefault(); annuler(); }
    else if ((k === "z" && e.shiftKey) || k === "y") { e.preventDefault(); retablir(); }
  });
  majBoutons();

  /* =====================================================================
     2. THÈMES
     ===================================================================== */
  const grilleThemes = $("#ed-themes");
  function themeActuel() {
    const v = (cle) => (($(`[data-reglage="${cle}"]`, racine) || {}).value || "").toLowerCase();
    return (donnees.themes || []).find((t) => t.c1.toLowerCase() === v("couleur_principale") && t.c2.toLowerCase() === v("couleur_secondaire")) || null;
  }
  function appliquerTheme(t) {
    const fixer = (cle, valeur) => {
      const el = $(`[data-reglage="${cle}"]`, racine);
      if (!el) return;
      if (el.tagName === "SELECT" && ![...el.options].some((o) => o.value === valeur)) el.add(new Option(valeur, valeur));
      el.value = valeur;
    };
    fixer("couleur_principale", t.c1); fixer("couleur_secondaire", t.c2); fixer("police_titres", t.titres); fixer("police_texte", t.texte);
    $$("[data-couleurs]", racine).forEach((g) => {
      const v = $(`[data-reglage="${g.dataset.couleurs}"]`, racine).value.toLowerCase();
      $$(".ed-pastille", g).forEach((p) => p.setAttribute("aria-pressed", String(p.dataset.valeur.toLowerCase() === v)));
      const c = $("input[type=color]", g); if (c) c.value = v;
    });
    $$("[data-theme]", grilleThemes).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.theme === t.cle)));
    enregistrerMaintenant();
    dire(`Thème ${t.nom} appliqué`);
  }
  if (grilleThemes) {
    grilleThemes.innerHTML = (donnees.themes || []).map((t) =>
      `<button type="button" class="ed-theme" data-theme="${t.cle}" aria-pressed="false" title="${esc(t.humeur)}">
         <span class="ed-theme-nuancier"><i style="background:${t.c1}"></i><i style="background:${t.c2}"></i></span>
         <span class="ed-theme-nom" style="font-family:'${esc(t.titres)}',sans-serif">${esc(t.nom)}</span>
         <span class="ed-theme-humeur">${esc(t.humeur)}</span>
       </button>`).join("");
    grilleThemes.addEventListener("click", (e) => {
      const b = e.target.closest("[data-theme]"); if (!b) return;
      appliquerTheme(donnees.themes.find((t) => t.cle === b.dataset.theme));
    });
    const a = themeActuel(); if (a) $(`[data-theme="${a.cle}"]`, grilleThemes)?.setAttribute("aria-pressed", "true");
    // Les polices des noms de thèmes, pour juger sur pièce
    const familles = [...new Set((donnees.themes || []).map((t) => t.titres))].filter((f) => !/Arial|Georgia/.test(f));
    if (familles.length) {
      const l = document.createElement("link"); l.rel = "stylesheet";
      l.href = "https://fonts.googleapis.com/css2?" + familles.map((f) => "family=" + f.replace(/ /g, "+") + ":wght@600").join("&") + "&display=swap";
      document.head.appendChild(l);
    }
  }

  /* =====================================================================
     3. MISE EN PAGE
     ===================================================================== */
  const bandeau = $("#ed-mise-en-page");
  let montrerSauts = true;
  try { montrerSauts = localStorage.getItem("ec-sauts") !== "0"; } catch (e) {}
  const caseSauts = $("#ed-sauts"); if (caseSauts) caseSauts.checked = montrerSauts;

  /** Marges @page du modèle (le PDF les ajoute à chaque page ; l'aperçu continu ne les montre pas). */
  function marges(doc) {
    const mm = (v) => { const n = parseFloat(v); return isNaN(n) ? 0 : /mm/.test(v) ? n * 3.7795 : /cm/.test(v) ? n * 37.795 : /in/.test(v) ? n * 96 : /pt/.test(v) ? n * 1.333 : n; };
    const m = { haut: 0, bas: 0, hautPremiere: null };
    try {
      for (const f of doc.styleSheets) {
        let regles; try { regles = f.cssRules; } catch (e) { continue; }
        for (const r of regles) {
          if (!(r.constructor && r.constructor.name === "CSSPageRule") && r.type !== 6) continue;
          const st = r.style, sel = (r.selectorText || "").trim();
          const haut = st.marginTop || (st.margin || "").split(/\s+/)[0] || "";
          const bas = st.marginBottom || ((st.margin || "").split(/\s+/)[2] ?? (st.margin || "").split(/\s+/)[0]) || "";
          if (sel === ":first") { if (haut) m.hautPremiere = mm(haut); }
          else if (!sel) { if (haut) m.haut = mm(haut); if (bas) m.bas = mm(bas); }
        }
      }
    } catch (e) {}
    return m;
  }
  /** Nombre de pages du PDF et position des sauts, estimés depuis l'aperçu, en reproduisant les règles
      d'impression du modèle : un élément (.el) ne se coupe pas, un titre ne reste pas seul en bas de page. */
  function pagesDe(doc, H) {
    const m = marges(doc);
    const premiere = H - (m.hautPremiere ?? m.haut) - m.bas, autre = H - m.haut - m.bas;
    const sy = doc.defaultView.scrollY || 0;
    // Hauteur réelle du contenu, marges intérieures comprises : on neutralise un instant la hauteur minimale
    // de 297 mm de la feuille, qui masquerait un débordement de quelques millimètres
    const feuilles = $$(".page, .cv-page, .feuille", doc.body);
    const avant = feuilles.map((f) => f.style.minHeight);
    feuilles.forEach((f) => { f.style.minHeight = "0px"; });
    const hauteur = feuilles.length
      ? Math.max(...feuilles.map((f) => f.getBoundingClientRect().bottom + sy))
      : Math.max(0, ...$$("section, header, footer, .el, p, li", doc.body).map((e) => e.getBoundingClientRect().bottom + sy)) + 4;
    feuilles.forEach((f, i) => { f.style.minHeight = avant[i]; });
    const boites = (sel) => $$(sel, doc.body).map((e) => { const r = e.getBoundingClientRect(); return { haut: r.top + sy, bas: r.bottom + sy, h: r.height }; }).filter((b) => b.h > 0);
    const insecables = boites(".el, .ligne-niveau, article, figure, tr");
    const titres = boites("h2, h3");
    const sauts = [];
    let debut = 0, y = premiere;
    while (y < hauteur - 6 && sauts.length < 12) {
      let coupe = y;
      const el = insecables.find((b) => b.haut < coupe - 2 && b.bas > coupe + 2 && b.h < autre * 0.9);
      if (el) coupe = el.haut;                                         // l'élément part entier sur la page suivante
      const t = titres.find((b) => b.bas <= coupe && b.bas > coupe - 28 && b.haut > debut);
      if (t) coupe = t.haut;                                           // le titre suit son contenu
      if (coupe <= debut + 40) coupe = y;                              // garde-fou
      sauts.push(coupe);
      debut = coupe;
      y = coupe + autre;
    }
    return { pages: sauts.length + 1, sauts, hauteur, reste: hauteur - (sauts.length ? sauts[sauts.length - 1] : 0) };
  }
  function blocs(doc) {
    return $$("section, [data-section], header[data-bloc]", doc.body).filter((el, i, t) => !t.some((p) => p !== el && p.contains(el)));
  }
  function analyserPages() {
    const doc = iframe.contentDocument;
    if (!doc || !doc.body) return null;
    const H = HAUTEUR[formatPage()] || 1123;
    const est = pagesDe(doc, H), pages = est.pages, hauteur = est.hauteur;
    const coupes = [];
    for (let k = 1; k < pages; k++) {
      const y = est.sauts[k - 1];
      const coupe = blocs(doc).find((b) => { const r = b.getBoundingClientRect(), haut = r.top + doc.defaultView.scrollY; return haut < y - 8 && haut + r.height > y + 8; });
      let titre = coupe ? (coupe.querySelector("h2, h1")?.textContent || "").trim() : "";
      // élément (expérience) coupé en deux ?
      const el = $$(".el, article, li", doc.body).find((a) => { const r = a.getBoundingClientRect(), h = r.top + doc.defaultView.scrollY; return h < y - 4 && h + r.height > y + 4 && r.height < H / 2; });
      coupes.push({ y, titre, element: el ? (el.querySelector(".el-titre, h3")?.textContent || "").trim() : "" });
    }
    const pg = $("#ed-pages"); if (pg) pg.textContent = `· ${pages} page${pages > 1 ? "s" : ""}`;   // même calcul que le PDF
    return { pages, H, hauteur, coupes, lignesDernierePage: Math.round(est.reste / 16) };
  }
  function dessinerSauts(info) {
    const doc = iframe.contentDocument;
    if (!doc || !doc.body) return;
    doc.getElementById("ec-sauts")?.remove();
    if (!montrerSauts || !info || info.pages < 2) return;
    const calque = doc.createElement("div");
    calque.id = "ec-sauts";
    calque.style.cssText = "position:absolute;left:0;top:0;width:100%;height:0;pointer-events:none;z-index:2147483647";
    calque.innerHTML = info.coupes.map((c, i) =>
      `<div style="position:absolute;left:0;right:0;top:${c.y}px;border-top:2px dashed rgba(194,85,63,.75)">
         <span style="position:absolute;right:8px;top:4px;font:600 11px/1.4 system-ui,sans-serif;color:#fff;background:#C2553F;border-radius:99px;padding:1px 8px">Page ${i + 2}</span></div>`).join("");
    if (getComputedStyle(doc.body).position === "static") doc.body.style.position = "relative";
    doc.body.appendChild(calque);
  }
  function majBandeau(info) {
    if (!bandeau || !info) return;
    if (info.pages === 1) {
      bandeau.dataset.niveau = "ok";
      bandeau.innerHTML = `<b>1 page</b> · tout tient sur une page.`;
      return;
    }
    const c = info.coupes[0] || {};
    const presque = info.pages === 2 && info.lignesDernierePage < 12;
    bandeau.dataset.niveau = presque || info.pages > 2 ? "alerte" : "info";
    bandeau.innerHTML = `<b>${info.pages} pages</b>` +
      (presque ? ` · la page 2 ne contient qu'environ ${info.lignesDernierePage} ligne${info.lignesDernierePage > 1 ? "s" : ""} : un ajustement suffit.` : "") +
      (c.titre ? ` · la section « ${esc(c.titre)} » se poursuit sur la page suivante.` : "") +
      ` <button type="button" class="ed-pro-lien" data-ajuster="1">Ajuster à une page</button>`;
  }
  let derniereInfo = null;
  function apresChargement() {
    derniereInfo = analyserPages();
    dessinerSauts(derniereInfo);
    majBandeau(derniereInfo);
    appliquerFiltres();
    planifierQualite();
  }
  iframe.addEventListener("load", () => {
    const doc = iframe.contentDocument;
    Promise.race([doc && doc.fonts ? doc.fonts.ready : Promise.resolve(), new Promise((r) => setTimeout(r, 4000))])
      .then(() => setTimeout(apresChargement, 60));
  });
  if (iframe.contentDocument?.readyState === "complete") setTimeout(apresChargement, 300);
  caseSauts?.addEventListener("change", () => {
    montrerSauts = caseSauts.checked;
    try { localStorage.setItem("ec-sauts", montrerSauts ? "1" : "0"); } catch (e) {}
    dessinerSauts(derniereInfo);
  });

  // « Ajuster à une page » : essais dans un cadre caché (rien n'est enregistré avant le bon réglage)
  async function mesurer(taille, densite) {
    const { cadre, doc } = await chargerEssai(taille, densite);   // polices chargées : une police de secours fausse le compte
    const n = doc ? pagesDe(doc, HAUTEUR[formatPage()] || 1123).pages : 99;
    cadre.remove();
    return n;
  }
  /** Charge l'aperçu avec un réglage d'essai dans un cadre caché, polices prêtes. Renvoie { cadre, doc }. */
  function chargerEssai(taille, densite) {
    return new Promise((ok) => {
      const f = document.createElement("iframe");
      f.style.cssText = `position:fixed;left:-10000px;top:0;width:${formatPage() === "lettre" ? 816 : 794}px;height:400px;border:0;visibility:hidden`;
      f.src = `${D.apercu}?essai_taille=${taille}&essai_densite=${densite}&t=${Date.now()}`;
      f.onload = () => {
        const doc = f.contentDocument;
        Promise.race([doc && doc.fonts ? doc.fonts.ready : Promise.resolve(), new Promise((r) => setTimeout(r, 4000))])
          .then(() => setTimeout(() => ok({ cadre: f, doc }), 80));
      };
      document.body.appendChild(f);
    });
  }

  /** Quand aucun réglage ne suffit : on cherche ce qu'il faudrait retirer, en le simulant dans l'aperçu (rien n'est modifié). */
  const SECONDAIRES = /centres? d'int|loisirs|int[ée]r[êe]ts|r[ée]f[ée]rences|hobbies|interests|distinctions|publications|b[ée]n[ée]volat|engagement/i;
  async function proposerCoupes(cible) {
    const { cadre, doc } = await chargerEssai(9, "compacte");
    const H = HAUTEUR[formatPage()] || 1123;
    const mesurerSans = (noeuds) => {
      const caches = noeuds.map((n) => [n, n.style.display]);
      caches.forEach(([n]) => { n.style.display = "none"; });
      const pages = pagesDe(doc, H).pages;
      caches.forEach(([n, d]) => { n.style.display = d; });
      return pages;
    };
    const titreDe = (el) => (el.querySelector(".el-titre, h3")?.textContent || "").trim();
    const datesDe = (el) => (el.querySelector(".el-dates")?.textContent || "").trim();
    // Les expériences, de la plus ancienne à la plus récente (les CV les listent du plus récent au plus ancien)
    const exps = $$('section[data-section="experiences"] .el, section.sec-experiences .el, section.sec-experiences article', doc).reverse()
      .map((n) => ({ type: "exp", noeud: n, titre: titreDe(n), detail: datesDe(n) }))
      .filter((c, i, t) => i < t.length - 1 && !/aujourd|present|en cours|actuel/i.test(c.detail));   // jamais le poste actuel ni le plus récent
    const secs = $$("section", doc.body).filter((sct) => SECONDAIRES.test(sct.querySelector("h2")?.textContent || ""))
      .map((n) => ({ type: "sec", noeud: n, titre: (n.querySelector("h2")?.textContent || "").trim(), detail: "section" }));
    const candidats = secs.concat(exps);
    // 1. Une seule suppression suffit-elle ?
    const seules = candidats.filter((c) => mesurerSans([c.noeud]) <= cible).slice(0, 3).map((c) => [c]);
    // 2. Sinon : sections secondaires puis expériences les plus anciennes, cumulées
    let combinaison = null;
    if (!seules.length) {
      const pris = [];
      for (const c of candidats) {
        pris.push(c);
        if (mesurerSans(pris.map((x) => x.noeud)) <= cible) { combinaison = pris.slice(); break; }
        if (pris.length >= 5) break;
      }
    }
    cadre.remove();
    return (seules.length ? seules : combinaison ? [combinaison] : []).map((groupe) => groupe.map(({ type, titre, detail }) => ({ type, titre, detail })));
  }

  /** Applique une proposition dans l'éditeur (décocher l'expérience, masquer la section), puis relance l'ajustement. */
  function attendreEnregistrement() {
    return new Promise((ok) => {
      let n = 0;
      const t = setInterval(() => { if ($("#ed-etat").dataset.etat !== "attente" || ++n > 60) { clearInterval(t); setTimeout(ok, 300); } }, 250);
    });
  }
  async function appliquerCoupe(groupe, cible) {
    groupe.forEach((c) => {
      if (c.type === "exp") {
        const li = $$("#ed-experiences > li[data-id]").find((x) => norm(x.querySelector(".ed-exp-texte")?.textContent || "").includes(norm(c.titre).slice(0, 30)));
        const caseExp = li && $(".ed-case", li); if (caseExp && caseExp.checked) caseExp.click();
      } else {
        const li = $$("#ed-sections > li").find((x) => { const i = $("[data-champ=titre]", x); return norm(i.value || i.placeholder) === norm(c.titre); });
        if (li && li.dataset.visible === "1") $(".ed-oeil", li).click();
      }
    });
    enregistrerMaintenant();
    await new Promise((r) => setTimeout(r, 400));
    await attendreEnregistrement();
    ajuster(cible, true);
  }

  async function ajuster(cible, sansPropositions) {
    const boutons = $$("[data-ajuster]"); boutons.forEach((b) => { b.disabled = true; b.dataset.libelle = b.textContent; b.textContent = "Recherche du meilleur réglage…"; });
    const annoncer = (texte, niveau) => {            // le résultat s'affiche là où l'on a cliqué : bandeau de l'aperçu et onglet Style
      const res = $("#ed-ajuster-resultat"); if (res) { res.hidden = false; res.textContent = texte; }
      if (bandeau) { bandeau.dataset.niveau = niveau; bandeau.textContent = texte; }
      dire(texte);
    };

    const tailleActuelle = parseFloat(($("[data-reglage=taille_texte]", racine) || {}).value || "10.5");
    const densiteActuelle = (racine.querySelector("[data-reglage=densite]:checked") || {}).value || "normale";
    // Ordre : on resserre d'abord les espaces, puis le texte, demi-point par demi-point, jamais sous 9 pt
    const ordreDensites = ["aeree", "normale", "compacte"];
    const densites = ordreDensites.slice(Math.max(0, ordreDensites.indexOf(densiteActuelle)));
    const essais = [];
    for (let t = tailleActuelle; t >= 9 - 1e-9; t = Math.round((t - 0.5) * 10) / 10) densites.forEach((d) => essais.push([t, d]));
    let trouve = null;
    for (const [t, d] of essais) {
      if (t === tailleActuelle && d === densiteActuelle) continue;
      if (await mesurer(t, d) <= cible) { trouve = [t, d]; break; }
    }
    boutons.forEach((b) => { b.disabled = false; b.textContent = b.dataset.libelle; });
    if (!trouve) {
      const pages = `${cible} page${cible > 1 ? "s" : ""}`;
      if (sansPropositions) { annoncer(`Toujours trop long pour ${pages}. Raccourcissez les missions les plus longues (onglet Contenu, bouton « Adapter »).`, "alerte"); return; }
      annoncer(`Trop de contenu pour ${pages}, même en 9 pt. Recherche de ce qu'il faudrait retirer…`, "alerte");
      let props = [];
      try { props = await proposerCoupes(cible); } catch (e) {}
      if (!props.length) {
        // Une page n'est pas réaliste : on regarde si le cran suivant tient avec un simple réglage
        let suivantOk = false;
        if (cible < 3) for (const [t, d] of essais) { if (await mesurer(t, d) <= cible + 1) { suivantOk = true; break; } }
        const msg = `Tenir sur ${pages} demanderait de retirer une grande partie du contenu. Raccourcissez les missions les plus longues (onglet Contenu, « Adapter »)` +
          (suivantOk ? `, ou visez ${cible + 1} pages, l'usage au-delà de cinq ans d'expérience : <button type="button" class="ed-pro-lien" data-ajuster="${cible + 1}">Ajuster à ${cible + 1} pages</button>` : ".");
        if (bandeau) { bandeau.dataset.niveau = "alerte"; bandeau.innerHTML = msg; }
        const res = $("#ed-ajuster-resultat"); if (res) { res.hidden = false; res.innerHTML = msg; }
        dire("Ajustement impossible sur " + pages);
        return;
      }
      const decrire = (g) => g.map((c) => c.type === "exp" ? `l'expérience « ${esc(c.titre)} »${c.detail ? ` (${esc(c.detail)})` : ""}` : `la section « ${esc(c.titre)} »`).join(", ");
      const html = `<b>Pour tenir sur ${pages}</b>, il suffit de retirer de ce CV (votre profil n'est pas modifié) :` +
        `<span style="display:flex;flex-direction:column;gap:6px;margin-top:8px">${props.map((g, i) =>
          `<button type="button" class="ed-coupe" data-coupe="${i}" style="text-align:left;border-radius:12px;border:1px solid #E2D3B8;background:#fff;padding:7px 11px">${props.length > 1 ? "Ou " : ""}${decrire(g)}<b style="color:var(--a);margin-left:6px">Retirer et ajuster</b></button>`).join("").replace(/^(<button[^>]*>)Ou /, "$1")}</span>`;
      if (bandeau) { bandeau.dataset.niveau = "alerte"; bandeau.innerHTML = html; }
      const res = $("#ed-ajuster-resultat"); if (res) { res.hidden = false; res.innerHTML = html; }
      dire("Propositions prêtes au-dessus de l'aperçu");
      $$("[data-coupe]").forEach((b) => b.addEventListener("click", () => {
        $$("[data-coupe]").forEach((x) => { x.disabled = true; });
        annoncer("Retrait en cours, puis nouvel ajustement…", "info");
        appliquerCoupe(props[+b.dataset.coupe], cible);
      }));
      return;
    }
    const [t, d] = trouve;
    const g = $("[data-reglage=taille_texte]", racine); g.value = t; g.dispatchEvent(new Event("input"));
    const r = racine.querySelector(`[data-reglage=densite][value="${d}"]`); if (r) r.checked = true;
    annoncer(`Réglage appliqué : texte ${String(t).replace(".", ",")} pt, densité ${({ aeree: "aérée", normale: "normale", compacte: "compacte" })[d]}. L'aperçu se met à jour…`, "ok");
    enregistrerMaintenant(); memoriser();
  }
  racine.addEventListener("click", (e) => {
    const b = e.target.closest("[data-ajuster]");
    if (b) ajuster(+(b.dataset.ajuster || 1));
  });

  /* =====================================================================
     4. APERÇUS : téléphone, noir et blanc, contraste
     ===================================================================== */
  const vues = { gris: false, tel: false };
  function appliquerFiltres() {
    const cadre = $("#ed-cadre");
    if (cadre) cadre.style.filter = vues.gris ? "grayscale(1)" : "";
    const scene = $("#ed-scene-zone");
    if (scene) scene.classList.toggle("ed-vue-telephone", vues.tel);
  }
  $$("[data-vue-apercu]").forEach((b) => b.addEventListener("click", () => {
    const k = b.dataset.vueApercu; vues[k] = !vues[k]; b.setAttribute("aria-pressed", String(vues[k]));
    appliquerFiltres();
    if (k === "tel") window.dispatchEvent(new Event("resize"));     // editeur-cv.js recalcule l'échelle
  }));

  /* =====================================================================
     5. QUALITÉ
     ===================================================================== */
  const VERBES = ("conçu concevoir piloté piloter dirigé diriger géré gérer déployé déployer formé former encadré encadrer réduit réduire " +
    "augmenté augmenter amélioré améliorer développé développer créé créer lancé lancer négocié négocier coordonné coordonner organisé organiser " +
    "analysé analyser réalisé réaliser supervisé superviser optimisé optimiser rédigé rédiger mené mener conduit conduire accompagné accompagner " +
    "obtenu obtenir atteint atteindre mobilisé mobiliser collecté collecter évalué évaluer recruté recruter élaboré élaborer produit produire animé animer " +
    "renforcé renforcer structuré structurer automatisé automatiser digitalisé digitaliser sécurisé sécuriser instauré instaurer installé installer " +
    "assuré assurer piloté implanté implanter modernisé moderniser doublé doubler triplé tripler économisé économiser généré générer vendu vendre " +
    "conseillé conseiller planifié planifier budgétisé contrôlé contrôler audité auditer traité traiter résolu résoudre initié initier fédéré fédérer " +
    "designed led managed built launched reduced increased improved developed created delivered trained coordinated organized analyzed achieved " +
    "negotiated implemented supervised optimized wrote drove grew saved generated secured established streamlined").split(/\s+/);
  const FAIBLES = /^(charg[ée]e? de|responsable de|en charge de|participation|participer|particip[ée]|aide|aider|assister|assist[ée]|travaill[ée] sur|divers|diverses|plusieurs t[âa]ches|responsible for|helped|worked on)/i;
  const norm = (t) => t.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
  // Le style nominal est d'usage en français (« Conception… », « Pilotage… ») : on l'accepte comme un verbe d'action
  const NOMS_ACTION = ("conception pilotage direction coordination gestion mise elaboration suivi animation formation encadrement realisation " +
    "developpement organisation supervision analyse redaction negociation lancement creation deploiement implementation evaluation " +
    "conduite accompagnement optimisation reduction augmentation amelioration structuration automatisation production collecte " +
    "mobilisation recrutement planification controle audit administration management installation refonte modernisation").split(/\s+/);
  const VERBES_N = new Set(VERBES.map(norm).concat(NOMS_ACTION));

  function noterPhrase(ligne) {
    const t = ligne.replace(/^[\s•\-–·*]+/, "").trim();
    const mots = t.split(/\s+/).filter(Boolean);
    const premier = norm((mots[0] || "").replace(/[^\p{L}'-]/gu, ""));
    const deux = norm(mots.slice(0, 2).join(" "));
    // Verbe d'action en tête, ou résultat d'abord (« Temps de saisie réduit de 40 % », « 25 enquêteurs formés »)
    const debutMots = mots.slice(0, 7).map((m) => norm(m.replace(/[^\p{L}'-]/gu, "")));
    const verbe = VERBES_N.has(premier) || (/^(j'ai|ai|a)$/.test(premier) && VERBES_N.has(norm(mots[1] || ""))) ||
      debutMots.slice(1).some((m) => VERBES_N.has(m) || VERBES_N.has(m.replace(/e?s$/, "")) || VERBES_N.has(m.replace(/s$/, ""))) ||
      mots.slice(1, 7).some((m) => /\p{L}{3,}é(e?s?)$/iu.test(m.replace(/[^\p{L}]/gu, "")));      // participe passé : « divisé », « enquêtés »
    const chiffre = /\d|%|million|milliers?|centaines?/i.test(t);
    const faible = FAIBLES.test(t);
    const je = /^(je|j')\b|\bje\b/i.test(t);
    let score = 0, conseils = [];
    if (verbe && !faible) score += 40; else conseils.push(faible ? "Remplacez « " + t.split(/\s+/).slice(0, 2).join(" ") + " » par un verbe d'action : piloté, conçu, réduit…" : "Commencez par un verbe d'action (conçu, piloté, formé…).");
    if (chiffre) score += 35; else conseils.push("Ajoutez un chiffre : combien de personnes, quel budget, quel délai, quel pourcentage ?");
    if (mots.length >= 6 && mots.length <= 28) score += 25; else conseils.push(mots.length < 6 ? "Trop court : précisez le contexte ou le résultat." : "Trop long : coupez en deux puces.");
    if (je) { score = Math.max(0, score - 10); conseils.push("Évitez « je » : la puce commence directement par le verbe."); }
    return { texte: t, score, conseils, niveau: score >= 75 ? "fort" : score >= 40 ? "moyen" : "faible" };
  }

  function lireCV() {
    const doc = iframe.contentDocument;
    if (!doc || !doc.body) return null;
    const exps = $$('section[data-section="experiences"] .el, section.sec-experiences .el, section.sec-experiences article', doc).map((el) => {
      const titre = (el.querySelector(".el-titre, h3")?.textContent || "").trim();
      const lignes = [];
      $$("p.texte", el).forEach((p) => p.innerText.split(/\n|•|;(?=\s)/).forEach((l) => { if (l.trim().length > 2) lignes.push(l.trim()); }));
      $$("li", el).forEach((li) => { if (li.innerText.trim()) lignes.push(li.innerText.trim()); });
      return { titre, lignes };
    });
    const resume = (doc.querySelector('[data-section="a_propos"] .texte, .sec-a-propos .texte')?.innerText || "").trim();
    return { exps, resume, texte: doc.body.innerText || "", dates: $$(".el-dates", doc).map((d) => d.textContent.trim()) };
  }

  function coherence(cv) {
    const constats = [];
    const formats = new Set(cv.dates.map((d) => /\d{2}\/\d{4}/.test(d) ? "mm/aaaa" : /[a-zéû]{3,}\.? \d{4}/i.test(d) ? "mois aaaa" : /^\d{4}/.test(d) ? "aaaa" : "autre"));
    if (formats.size > 1) constats.push("Les dates ne sont pas écrites de la même façon partout (" + [...formats].join(", ") + ").");
    const toutes = cv.exps.flatMap((e) => e.lignes);
    const finPoint = toutes.filter((l) => /\.$/.test(l)).length;
    if (finPoint && finPoint !== toutes.length && toutes.length > 3) constats.push(`${finPoint} puce${finPoint > 1 ? "s" : ""} sur ${toutes.length} finissent par un point : choisissez une règle unique.`);
    const vues = new Map(); toutes.forEach((l) => { const k = norm(l).slice(0, 60); vues.set(k, (vues.get(k) || 0) + 1); });
    const doublons = [...vues.values()].filter((n) => n > 1).length;
    if (doublons) constats.push(`${doublons} phrase${doublons > 1 ? "s" : ""} répétée${doublons > 1 ? "s" : ""} à l'identique dans plusieurs expériences.`);
    const infinitifs = toutes.filter((l) => /^\p{L}+er\b/u.test(l)).length, participes = toutes.filter((l) => /^\p{L}+(é|ée|és|ées|i|it|u)\b/u.test(l)).length;
    if (infinitifs > 1 && participes > 1) constats.push("Les puces mélangent infinitifs (« Gérer ») et participes (« Géré ») : gardez une seule forme.");
    if (/ {2,}/.test(cv.texte)) constats.push("Des doubles espaces traînent dans le texte.");
    if (/\b(\w+) \1\b/i.test(cv.texte)) constats.push("Un mot est répété deux fois de suite quelque part.");
    return constats;
  }

  function checklist(info) {
    const p = donnees.profil || {}, items = [];
    const ajout = (ok, texte, conseil, lien) => items.push({ ok, texte, conseil, lien });
    const email = p.email || "";
    const pasPro = /(love|bebe|bébé|cherie|chéri|sexy|baby|princesse|prince|boss|king|queen|\d{4,})/i.test(email.split("@")[0] || "");
    ajout(!!email && !pasPro, "Adresse e-mail professionnelle", pasPro ? "Créez une adresse du type prenom.nom@… : une adresse fantaisie fait souvent écarter un CV." : "Ajoutez une adresse e-mail.", donnees.liens?.profil);
    ajout(/^\+\d/.test((p.telephone || "").trim()), "Téléphone avec l'indicatif du pays", "Écrivez +237…, +225… : votre CV peut être lu à l'étranger.", donnees.liens?.profil);
    ajout(!!p.ville, "Ville indiquée", "Les recruteurs filtrent souvent par ville.", donnees.liens?.profil);
    ajout(!!(p.titre || ($("[data-reglage=titre_affiche]", racine) || {}).value), "Un titre qui dit votre métier", "Ex. : « Chargée de suivi-évaluation, 6 ans en ONG ».");
    const res = (($("[data-reglage=resume_affiche]", racine) || {}).value || p.resume || "").trim().length;
    ajout(res >= 150 && res <= 600, "Résumé de 3 à 5 lignes", res < 150 ? "Ajoutez un résumé : métier, années d'expérience, un résultat chiffré." : "Raccourcissez le résumé sous 600 caractères.");
    ajout(!!p.linkedin, "Profil LinkedIn", "De plus en plus de recruteurs vérifient LinkedIn avant d'appeler.", donnees.liens?.profil);
    const photoActive = ($("[data-reglage=afficher_photo]", racine) || {}).checked;
    if (photoActive) ajout(!!p.photo, "Photo de qualité", "Ajoutez une photo nette, fond uni, tenue professionnelle (bouton « Retoucher ma photo »).");
    if (info) ajout(info.pages <= 2, "Deux pages au plus", "Au-delà, la suite est rarement lue.");
    ajout(!/\b(n[ée]e? le|[âa]ge\s*:|\d{2}\s?ans\b|mari[ée]e?|c[ée]libataire)/i.test((lireCV() || {}).texte || ""), "Pas d'âge ni d'état civil", "Retirez-les pour les ONG internationales et l'ONU (ils restent courants pour certains employeurs locaux).");
    return items;
  }

  let minuterieQualite = null;
  function planifierQualite() { clearTimeout(minuterieQualite); minuterieQualite = setTimeout(rendreQualite, 250); }

  function rendreQualite() {
    const zone = $("#ed-qualite");
    if (!zone) return;
    const cv = lireCV();
    if (!cv) return;
    // Phrases
    const notes = cv.exps.map((e) => ({ titre: e.titre, lignes: e.lignes.map(noterPhrase) }));
    const toutes = notes.flatMap((e) => e.lignes);
    const moyenne = toutes.length ? Math.round(toutes.reduce((s, l) => s + l.score, 0) / toutes.length) : 0;
    const faibles = toutes.filter((l) => l.niveau === "faible").length;
    // Check-list
    const items = checklist(derniereInfo);
    const okItems = items.filter((i) => i.ok).length;
    const coh = coherence(cv);
    const note = Math.round(moyenne * 0.5 + (okItems / Math.max(1, items.length)) * 100 * 0.35 + Math.max(0, 100 - coh.length * 20) * 0.15);
    const couleur = (n) => (n >= 75 ? "#2F7A55" : n >= 50 ? "#C08A2B" : "#C2553F");
    $("#ed-note-valeur").textContent = note;
    const arc = $("#ed-note-arc"); if (arc) { arc.setAttribute("stroke", couleur(note)); arc.setAttribute("stroke-dasharray", (2 * Math.PI * 24 * note / 100).toFixed(1) + " 999"); }
    $("#ed-note-texte").textContent = note >= 80 ? "Prêt à envoyer." : note >= 60 ? "Bon CV, quelques réglages le rendront excellent." : "Quelques corrections changeront beaucoup de choses.";
    const onglet = $("#onglet-qualite .ed-pastille-note"); if (onglet) { onglet.textContent = note; onglet.style.background = couleur(note); }

    $("#ed-checklist").innerHTML = items.map((i) => `<li class="${i.ok ? "ok" : "ko"}"><span class="ic" aria-hidden="true">${i.ok ? "✓" : "!"}</span><span><b>${esc(i.texte)}</b>${i.ok ? "" : `<small>${esc(i.conseil)}${i.lien ? ` <a href="${esc(i.lien)}">Corriger</a>` : ""}</small>`}</span></li>`).join("");
    $("#ed-coherence").innerHTML = coh.length ? coh.map((c) => `<li>${esc(c)}</li>`).join("") : `<li class="ok">Rien à signaler : dates, ponctuation et formes de verbes sont homogènes.</li>`;
    $("#ed-phrases-resume").textContent = toutes.length ? `${toutes.length} puce${toutes.length > 1 ? "s" : ""} analysée${toutes.length > 1 ? "s" : ""}, force moyenne ${moyenne}/100${faibles ? `, ${faibles} à renforcer` : ""}.` : "Aucune puce de mission trouvée dans vos expériences.";
    $("#ed-phrases").innerHTML = notes.filter((e) => e.lignes.length).map((e) => `
      <div class="ed-phr-exp"><p class="ed-phr-titre">${esc(e.titre)} <button type="button" class="ed-pro-lien" data-ouvrir-exp="${esc(e.titre)}">Modifier</button></p>
      <ul>${e.lignes.filter((l) => l.niveau !== "fort").map((l) => `<li class="${l.niveau}"><span class="jauge" aria-label="Force ${l.score} sur 100"><i style="width:${l.score}%"></i></span><span class="txt">${esc(l.texte)}${l.conseils.length ? `<small>${esc(l.conseils[0])}</small>` : ""}</span></li>`).join("")}</ul>
      ${(() => { const n = e.lignes.filter((l) => l.niveau === "fort").length; return n ? `<p class="ed-aide">✓ ${n} puce${n > 1 ? "s" : ""} déjà solide${n > 1 ? "s" : ""}</p>` : ""; })()}</div>`).join("");
    majMotsCles(cv);
  }
  $("#ed-qualite")?.addEventListener("click", (e) => {
    const b = e.target.closest("[data-ouvrir-exp]");
    if (!b) return;
    $("#onglet-contenu")?.click();
    const li = $$("#ed-experiences > li[data-id]").find((x) => norm(x.innerText).includes(norm(b.dataset.ouvrirExp).slice(0, 25)));
    if (!li) return;
    const zoneA = $(".ed-adapter", li);
    if (zoneA.hidden) $(".ed-ouvrir", li).click();
    const m = $("[data-champ=missions]", li);
    if (!m.value.trim()) m.value = m.getAttribute("placeholder")?.replace(/…$/, "") || "";
    m.focus(); li.scrollIntoView({ behavior: "smooth", block: "center" });
  });

  // Mots-clés d'une offre analysée
  const choixOffre = $("#ed-offre");
  if (choixOffre) {
    (donnees.offres || []).forEach((o) => choixOffre.add(new Option(`${o.poste}${o.entreprise ? " – " + o.entreprise : ""}`, o.id)));
    if (!(donnees.offres || []).length) $("#ed-mots-vide").hidden = false;
    choixOffre.addEventListener("change", () => majMotsCles(lireCV()));
  }
  function majMotsCles(cv) {
    const zone = $("#ed-mots"); if (!zone || !choixOffre) return;
    const o = (donnees.offres || []).find((x) => String(x.id) === choixOffre.value);
    if (!o || !cv) { zone.innerHTML = ""; return; }
    const texte = norm(cv.texte);
    const res = o.mots.map((m) => ({ m, ok: texte.includes(norm(m)) }));
    const pct = res.length ? Math.round(100 * res.filter((r) => r.ok).length / res.length) : 0;
    zone.innerHTML = `<p class="ed-aide"><b style="color:#17262A">${pct} %</b> des mots-clés de l'offre apparaissent dans ce CV.</p>
      <div class="mt-2 flex flex-wrap gap-1.5">${res.map((r) => r.ok ? `<span class="ed-mot ok">${esc(r.m)}</span>` : `<button type="button" class="ed-mot ko" data-ajouter-mot="${esc(r.m)}" title="Ajouter à mes compétences">+ ${esc(r.m)}</button>`).join("")}</div>
      <p class="ed-aide mt-2">Un mot manquant que vous maîtrisez vraiment ? Cliquez pour l'ajouter à vos compétences, ou glissez-le dans une mission.</p>`;
  }
  $("#ed-mots")?.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-ajouter-mot]"); if (!b || !D.assistant) return;
    b.disabled = true;
    try {
      const r = await fetch(D.assistant, { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json", "X-CSRFToken": csrf }, body: JSON.stringify({ action: "ajouter_competences", noms: [b.dataset.ajouterMot] }) });
      const j = await r.json();
      if (!j.ok) throw new Error();
      b.outerHTML = `<span class="ed-mot ok">${esc(b.dataset.ajouterMot)}</span>`;
      dire("Compétence ajoutée"); setTimeout(() => location.reload(), 600);
    } catch (err) { b.disabled = false; dire("Ajout impossible pour le moment"); }
  });

  // Ce que lit le robot
  $("#ed-robot-lancer")?.addEventListener("click", async () => {
    const b = $("#ed-robot-lancer"), zone = $("#ed-robot");
    b.disabled = true; b.textContent = "Lecture du PDF…";
    try {
      const r = await fetch(D.robot, { credentials: "same-origin" });
      const j = await r.json();
      if (!j.ok) throw new Error(j.erreur);
      zone.hidden = false;
      zone.innerHTML = `<p class="text-[14px]"><b>${j.note}/100</b> · ${j.pages} page${j.pages > 1 ? "s" : ""} · ${j.mots} mots · PDF de ${j.poids_ko} Ko${j.poids_ko > 1500 ? ' <span style="color:#9C6B1E">(certains portails refusent au-delà de 1 à 2 Mo)</span>' : ""}</p>
        <ul class="ed-liste-pro mt-2">${j.constats.length ? j.constats.map((c) => `<li class="${c.gravite === "haute" ? "ko" : ""}">${esc(c.message)}</li>`).join("") : '<li class="ok">Le logiciel lit votre nom, vos coordonnées et toutes vos sections.</li>'}</ul>
        <details class="mt-2"><summary class="ed-aide cursor-pointer">Voir le texte exactement comme il est lu</summary><pre class="ed-robot-texte">${esc(j.texte)}</pre></details>`;
    } catch (err) {
      zone.hidden = false; zone.innerHTML = `<p style="color:#9E3D2B">${esc(err.message || "Lecture impossible.")}</p>`;
    }
    b.disabled = false; b.textContent = "Relancer la lecture";
  });

  /* =====================================================================
     6. EXPORT EN IMAGE
     ===================================================================== */
  $("#ed-image")?.addEventListener("click", async () => {
    const b = $("#ed-image"); if (b.disabled) return;
    const lib = b.innerHTML; b.disabled = true; b.textContent = "Image en préparation…";
    try {
      const r = await fetch(D.image, { credentials: "same-origin" });
      if (!r.ok) { const j = await r.json().catch(() => ({})); throw new Error(j.erreur || "Image impossible."); }
      const nom = (/filename="([^"]+)"/.exec(r.headers.get("Content-Disposition") || "") || [])[1] || "CV.png";
      const blob = await r.blob();
      const fichier = new File([blob], nom, { type: "image/png" });
      if (navigator.canShare && navigator.canShare({ files: [fichier] }) && matchMedia("(pointer: coarse)").matches) {
        await navigator.share({ files: [fichier], title: nom });          // téléphone : partage direct vers WhatsApp
      } else {
        const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = nom; document.body.appendChild(a); a.click();
        setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 4000);
      }
      dire("Image de la première page prête");
    } catch (err) { dire(err.message); }
    b.disabled = false; b.innerHTML = lib;
  });

  /* =====================================================================
     7. RETOUCHE DE LA PHOTO
     ===================================================================== */
  const dlg = $("#ed-photo-dlg");
  if (dlg) {
    const toile = $("#ed-photo-toile"), ctx = toile.getContext("2d");
    const R = { zoom: 1, x: 0, y: 0, lum: 100, con: 100, sat: 100, forme: "rond" };
    let img = null, glisse = null;
    const dessiner = () => {
      const T = toile.width;
      ctx.clearRect(0, 0, T, T);
      ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, T, T);
      if (!img) return;
      const base = Math.max(T / img.width, T / img.height) * R.zoom;
      const w = img.width * base, h = img.height * base;
      ctx.filter = `brightness(${R.lum}%) contrast(${R.con}%) saturate(${R.sat}%)`;
      ctx.drawImage(img, (T - w) / 2 + R.x, (T - h) / 2 + R.y, w, h);
      ctx.filter = "none";
      toile.style.borderRadius = R.forme === "rond" ? "50%" : "18px";
    };
    const charger = (src) => { const i = new Image(); i.crossOrigin = "anonymous"; i.onload = () => { img = i; Object.assign(R, { zoom: 1, x: 0, y: 0 }); dessiner(); }; i.src = src; };
    $("#ed-photo-ouvrir")?.addEventListener("click", () => { dlg.showModal(); if (!img && donnees.profil?.photo) charger(donnees.profil.photo); });
    $("#ed-photo-fichier").addEventListener("change", (e) => { const f = e.target.files[0]; if (f) charger(URL.createObjectURL(f)); });
    $$("[data-photo-reglage]", dlg).forEach((c) => c.addEventListener("input", () => { R[c.dataset.photoReglage] = +c.value; dessiner(); }));
    $$("[data-photo-forme]", dlg).forEach((b) => b.addEventListener("click", () => { R.forme = b.dataset.photoForme; $$("[data-photo-forme]", dlg).forEach((x) => x.setAttribute("aria-pressed", String(x === b))); dessiner(); }));
    $("#ed-photo-auto").addEventListener("click", () => {
      if (!img) return;                                       // corrige la lumière à partir de la luminosité moyenne
      const t = document.createElement("canvas"); t.width = t.height = 64;
      const c = t.getContext("2d"); c.drawImage(img, 0, 0, 64, 64);
      const px = c.getImageData(0, 0, 64, 64).data; let s = 0;
      for (let i = 0; i < px.length; i += 4) s += 0.2126 * px[i] + 0.7152 * px[i + 1] + 0.0722 * px[i + 2];
      const moy = s / (px.length / 4);
      R.lum = Math.max(80, Math.min(140, Math.round(100 * 135 / Math.max(40, moy)))); R.con = 108; R.sat = 104;
      $$("[data-photo-reglage]", dlg).forEach((x) => { x.value = R[x.dataset.photoReglage]; });
      dessiner();
    });
    toile.addEventListener("pointerdown", (e) => { glisse = { x: e.clientX - R.x, y: e.clientY - R.y }; toile.setPointerCapture(e.pointerId); });
    toile.addEventListener("pointermove", (e) => { if (!glisse) return; const k = toile.width / toile.clientWidth; R.x = (e.clientX - glisse.x) * k; R.y = (e.clientY - glisse.y) * k; dessiner(); });
    toile.addEventListener("pointerup", () => { glisse = null; });
    toile.addEventListener("wheel", (e) => { e.preventDefault(); R.zoom = Math.max(1, Math.min(4, R.zoom - e.deltaY * 0.001)); const z = $("[data-photo-reglage=zoom]", dlg); if (z) z.value = R.zoom; dessiner(); }, { passive: false });
    $$("[data-fermer-photo]", dlg).forEach((b) => b.addEventListener("click", () => dlg.close()));
    $("#ed-photo-enregistrer").addEventListener("click", () => {
      if (!img) return;
      const b = $("#ed-photo-enregistrer"); b.disabled = true; b.textContent = "Enregistrement…";
      toile.toBlob(async (blob) => {
        const fd = new FormData(); fd.append("photo", blob, "photo.jpg");
        try {
          const r = await fetch(D.photo, { method: "POST", body: fd, credentials: "same-origin", headers: { "X-CSRFToken": csrf } });
          const j = await r.json(); if (!j.ok) throw new Error(j.erreur);
          donnees.profil = { ...(donnees.profil || {}), photo: j.url };
          dlg.close(); dire("Photo mise à jour");
          const p = $("[data-reglage=afficher_photo]", racine);
          const photoPossible = ($('[data-modele][aria-pressed="true"]', racine) || {}).dataset?.photo !== "0";
          if (p && photoPossible && !p.disabled && !p.checked) p.checked = true;
          if (!photoPossible) dire("Photo enregistrée. Ce modèle n'affiche pas de photo : choisissez-en un qui la prévoit.");
          enregistrerMaintenant();
        } catch (err) { alert(err.message || "Enregistrement impossible."); }
        b.disabled = false; b.textContent = "Utiliser cette photo";
      }, "image/jpeg", 0.9);
    });
  }
})();
