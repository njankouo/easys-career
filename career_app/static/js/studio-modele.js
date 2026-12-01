/* Studio des modèles de CV : conception libre d'une structure (lignes, colonnes, blocs, styles).
 *
 *  1. Raccourcis et données
 *  2. Lire et écrire dans la structure
 *  3. Historique (annuler / rétablir)
 *  4. Changements : état, aperçu, historique
 *  5. Contrôles liés à la structure (data-chemin)
 *  6. Réglages des sections (général et section choisie)
 *  7. Constructeur : lignes, colonnes, blocs (glisser-déposer)
 *  8. Aperçu : rafraîchissement, hauteur, clic sur une section
 *  9. Contrôle ATS
 * 10. Gabarits, accords de couleurs, import et export
 * 11. Onglets, vue téléphone
 * 12. Enregistrement
 */
(function () {
  'use strict';

  // ---------- 1. Raccourcis et données ----------
  const form = document.getElementById('studio');
  if (!form) return;
  const $ = (sel, racine = document) => racine.querySelector(sel);
  const $$ = (sel, racine = document) => Array.from(racine.querySelectorAll(sel));

  // Onglets : branchés avant tout le reste, ils marchent même si un autre réglage échoue
  function basculerOnglet(nom) {
    $$('.st-onglet').forEach((o) => o.setAttribute('aria-selected', String(o.dataset.onglet === nom)));
    $$('.st-panneau').forEach((p) => { p.hidden = p.dataset.panneau !== nom; });
  }
  $$('.st-onglet').forEach((o) => o.addEventListener('click', () => basculerOnglet(o.dataset.onglet)));

  // Toute erreur du studio est affichée en haut de la page, au lieu de tout bloquer sans rien dire
  function signalerErreur(e) {
    const zone = document.getElementById('st-erreurs-generales');
    if (zone) {
      zone.hidden = false;
      zone.textContent = `Le studio a rencontré une erreur : ${e && e.message ? e.message : e}. `
        + 'Rechargez la page avec Ctrl+Maj+R ; si le message revient, envoyez-le tel quel.';
    }
    console.error('[studio]', e);
  }
  window.addEventListener('error', (e) => signalerErreur(e.error || e.message));
  window.addEventListener('unhandledrejection', (e) => signalerErreur(e.reason));

  // Page et script doivent être de la même version
  if (!document.getElementById('st-structure') || !document.getElementById('st-reglages')) {
    signalerErreur(new Error("la page du studio n'est pas à jour (studio-modele.html) ou le script est ancien"));
    return;
  }
  try {
  const lire = (id) => JSON.parse(document.getElementById(id).textContent);
  const cloner = (o) => JSON.parse(JSON.stringify(o));

  let st = lire('st-structure');
  const R = lire('st-reglages');
  const GABARITS = lire('st-gabarits');
  const csrf = $('[name=csrfmiddlewaretoken]', form).value;
  const iframe = $('#st-iframe');
  const cadre = $('#st-cadre');
  const boite = $('#st-boite');
  const PAGE = { l: 794, h: 1123 };
  const LIBELLES = R.blocs;
  const ELEMENTS = new Set(R.elements);
  const NIVEAUX = new Set([...R.niveaux, 'centres_interet']);
  let sectionChoisie = $('#st-section-choisie').value;

  const etat = $('#st-etat');
  const etatTexte = $('#st-etat-texte');
  function majEtat(code, texte) { etat.dataset.etat = code; etatTexte.textContent = texte; }

  // ---------- 2. Lire et écrire dans la structure ----------
  const obtenir = (chemin) => chemin.split('.').reduce((o, k) => (o == null ? undefined : o[k]), st);
  function definir(chemin, valeur) {
    const cles = chemin.split('.');
    const derniere = cles.pop();
    cles.reduce((o, k) => (o[k] = o[k] || {}), st)[derniere] = valeur;
  }
  const styleDe = (type) => ({ ...st.defaut_section, ...(st.sections[type] || {}) });
  function ouEst(bloc) {
    for (let li = 0; li < st.lignes.length; li++) {
      for (let ci = 0; ci < st.lignes[li].colonnes.length; ci++) {
        const i = st.lignes[li].colonnes[ci].blocs.indexOf(bloc);
        if (i >= 0) return { li, ci, i };
      }
    }
    return null;
  }
  function retirer(bloc) {
    st.lignes.forEach((l) => l.colonnes.forEach((c) => { c.blocs = c.blocs.filter((b) => b !== bloc); }));
  }
  function deplacer(bloc, li, ci, index) {
    retirer(bloc);
    if (li == null) return;   // vers le plateau : non placé
    const blocs = st.lignes[li].colonnes[ci].blocs;
    blocs.splice(index == null ? blocs.length : Math.min(index, blocs.length), 0, bloc);
  }
  function uneSeuleColonneDefaut(choisie) {
    st.lignes.forEach((l) => l.colonnes.forEach((c) => { c.defaut = c === choisie; }));
  }
  function verifierDefaut() {
    const cols = st.lignes.flatMap((l) => l.colonnes);
    if (!cols.some((c) => c.defaut)) {
      uneSeuleColonneDefaut(cols.reduce((a, c) => (c.blocs.length > a.blocs.length ? c : a), cols[0]));
    }
  }

  // ---------- 3. Historique ----------
  const passe = [];
  const futur = [];
  let instantane = JSON.stringify(st);
  let minuterieHistorique = null;
  function memoriser(immediat) {
    clearTimeout(minuterieHistorique);
    const faire = () => {
      const j = JSON.stringify(st);
      if (j === instantane) return;
      passe.push(instantane);
      if (passe.length > 100) passe.shift();
      futur.length = 0;
      instantane = j;
      majBoutonsHistorique();
    };
    if (immediat) faire(); else minuterieHistorique = setTimeout(faire, 350);
  }
  function majBoutonsHistorique() {
    $('#st-annuler').disabled = !passe.length;
    $('#st-retablir').disabled = !futur.length;
  }
  function voyager(depuis, vers) {
    memoriser(true);
    if (!depuis.length) return;
    vers.push(JSON.stringify(st));
    st = JSON.parse(depuis.pop());
    instantane = JSON.stringify(st);
    majBoutonsHistorique();
    toutAfficher();
    changement({ sansHistorique: true });
  }
  $('#st-annuler').addEventListener('click', () => voyager(passe, futur));
  $('#st-retablir').addEventListener('click', () => voyager(futur, passe));

  // ---------- 4. Changements ----------
  let modifie = false;
  let minuterieApercu = null;
  function marquerModifie() {
    if (!modifie) { modifie = true; majEtat('modifie', 'Modifications non enregistrées'); }
  }
  function changement(options = {}) {
    marquerModifie();
    if (!options.sansHistorique) memoriser();
    clearTimeout(minuterieApercu);
    minuterieApercu = setTimeout(rafraichir, 260);
  }
  window.addEventListener('beforeunload', (e) => { if (modifie) { e.preventDefault(); e.returnValue = ''; } });

  // ---------- 5. Contrôles liés à la structure (data-chemin) ----------
  const PAS = { 'page.taille': 0.5, 'page.interligne': 0.05, 'echelle.titre_pro': 0.5, 'echelle.h2': 0.2,
                'echelle.h3': 0.25, 'page.trait': 0.1, 'page.rayon': 0.5, 'page.espace_sections': 0.5,
                'page.espace_elements': 0.2 };
  const nombreFr = (x) => String(Math.round(x * 100) / 100).replace('.', ',');
  const unite = (chemin) => (chemin === 'page.interligne' ? '' : (chemin.startsWith('echelle.') || chemin === 'page.taille') ? ' pt' : ' mm');

  function melanger(hexa, part) {   // couleur principale mêlée de blanc (aperçu de la teinte « auto »)
    const n = parseInt(hexa.slice(1), 16);
    const m = (c) => Math.round(c * part + 255 * (1 - part));
    return '#' + [n >> 16, (n >> 8) & 255, n & 255].map((c) => m(c).toString(16).padStart(2, '0')).join('');
  }

  function remplirControles() {
    $$('[data-chemin]').forEach((el) => {
      const chemin = el.dataset.chemin;
      const valeur = obtenir(chemin);
      if (el.type === 'radio') el.checked = String(valeur) === el.value;
      else if (el.type === 'checkbox') el.checked = Boolean(valeur);
      else if (el.type === 'range') {
        const b = R.bornes[chemin];
        if (b) { el.min = b[0]; el.max = b[1]; }
        el.step = PAS[chemin] || 1;
        el.value = valeur;
        const sortie = $(`[data-sortie="${chemin}"]`);
        if (sortie) sortie.textContent = nombreFr(Number(valeur)) + unite(chemin);
      } else if (el.type === 'color') {
        el.value = (chemin === 'couleurs.teinte' && !valeur) ? melanger(st.couleurs.principale, 0.08) : (valeur || '#000000').toLowerCase();
      } else if (document.activeElement !== el) {
        el.value = valeur == null ? '' : valeur;
      }
    });
  }

  form.addEventListener('input', (e) => {
    const el = e.target;
    if (el.name === '_vue' || el.type === 'file') return;
    if (el.name === 'exemple') { rafraichir(); return; }
    if (el.dataset.chemin) {
      const chemin = el.dataset.chemin;
      let valeur = el.value;
      if (el.type === 'checkbox') valeur = el.checked;
      else if (el.type === 'range') {
        valeur = Number(el.value);
        const sortie = $(`[data-sortie="${chemin}"]`);
        if (sortie) sortie.textContent = nombreFr(valeur) + unite(chemin);
      } else if (el.type === 'color') valeur = el.value.toUpperCase();
      definir(chemin, valeur);
      if (chemin === 'couleurs.principale' && !st.couleurs.teinte) remplirControles();
      changement();
      return;
    }
    if (el.dataset.sc) { modifierSection(el); return; }
    if (['nom', 'style'].includes(el.name)) { changement({ sansHistorique: true }); return; }
    marquerModifie();   // champs de publication : pas d'aperçu à recalculer
  });
  $('[data-teinte-auto]')?.addEventListener('click', () => { st.couleurs.teinte = ''; remplirControles(); changement(); });

  // ---------- 6. Réglages des sections ----------
  function remplirSections() {
    $$('[data-controles-section]').forEach((bloc) => {
      const portee = bloc.dataset.controlesSection;
      const valeurs = portee === 'defaut' ? st.defaut_section : styleDe(sectionChoisie);
      const propres = portee === 'section' ? (st.sections[sectionChoisie] || {}) : {};
      $$('[data-sc]', bloc).forEach((el) => {
        const v = valeurs[el.dataset.sc];
        if (el.type === 'radio') el.checked = String(v) === el.value;
        else if (el.type === 'checkbox') el.checked = Boolean(v);
        else el.value = v;
      });
      $$('.cs-champ', bloc).forEach((champ) => {
        champ.classList.toggle('modifie', Object.prototype.hasOwnProperty.call(propres, champ.dataset.cle));
        if (portee === 'section') {
          if (champ.dataset.pour === 'elements') champ.hidden = !ELEMENTS.has(sectionChoisie);
          if (champ.dataset.pour === 'niveaux') champ.hidden = !NIVEAUX.has(sectionChoisie);
        }
      });
    });
    remplirEmplacement();
  }

  function modifierSection(el) {
    const cle = el.dataset.sc;
    let valeur = el.type === 'checkbox' ? el.checked : el.value;
    if (cle === 'colonnes') valeur = Number(valeur);
    if (el.dataset.portee === 'defaut') {
      st.defaut_section[cle] = valeur;
    } else {
      const propres = (st.sections[sectionChoisie] = st.sections[sectionChoisie] || {});
      if (valeur === st.defaut_section[cle]) delete propres[cle]; else propres[cle] = valeur;
      if (!Object.keys(propres).length) delete st.sections[sectionChoisie];
    }
    remplirSections();
    changement();
  }
  $$('[data-reinit]').forEach((b) => b.addEventListener('click', (e) => {
    e.preventDefault();
    e.stopPropagation();
    const propres = st.sections[sectionChoisie];
    if (!propres) return;
    delete propres[b.dataset.reinit];
    if (!Object.keys(propres).length) delete st.sections[sectionChoisie];
    remplirSections();
    changement();
  }));
  $('#st-section-reinit').addEventListener('click', () => { delete st.sections[sectionChoisie]; remplirSections(); changement(); });

  function choisirSection(type, ouvrir) {
    sectionChoisie = type;
    $('#st-section-choisie').value = type;
    remplirSections();
    afficherConstructeur();
    marquerSelectionApercu();
    if (ouvrir) ouvrirOnglet('sections');
  }
  $('#st-section-choisie').addEventListener('change', (e) => choisirSection(e.target.value));

  function libelleColonne(li, ci) {
    const l = st.lignes[li];
    const nom = l.colonnes.length === 1 ? 'pleine largeur' : `colonne ${ci + 1} sur ${l.colonnes.length}`;
    return `Ligne ${li + 1}, ${nom}${l.colonnes[ci].defaut ? ' (principale)' : ''}`;
  }
  function remplirEmplacement() {
    const select = $('#st-emplacement');
    const ici = ouEst(sectionChoisie);
    select.innerHTML = '<option value="">Automatique (colonne principale)</option>' + st.lignes.map((l, li) =>
      l.colonnes.map((c, ci) => `<option value="${li}:${ci}">${libelleColonne(li, ci)}</option>`).join('')).join('');
    select.value = ici ? `${ici.li}:${ici.ci}` : '';
  }
  $('#st-emplacement').addEventListener('change', (e) => {
    if (!e.target.value) deplacer(sectionChoisie, null);
    else { const [li, ci] = e.target.value.split(':').map(Number); deplacer(sectionChoisie, li, ci); }
    afficherConstructeur();
    changement();
  });

  // ---------- 7. Constructeur ----------
  const constructeur = $('#st-constructeur');
  const plateau = $('#st-plateau');
  const optionsFond = (v) => R.choix.fond_zone.map(([val, lib]) => `<option value="${val}" ${val === v ? 'selected' : ''}>${lib}</option>`).join('');
  const optionsBordure = (v) => R.choix.bordure.map(([val, lib]) => `<option value="${val}" ${val === v ? 'selected' : ''}>${lib}</option>`).join('');
  const puceBloc = (b) => `<div class="cs-bloc ${b === 'identite' ? 'identite' : ''} ${b === sectionChoisie ? 'choisi' : ''}" draggable="true" data-bloc="${b}" tabindex="0" title="Glisser pour déplacer, cliquer pour régler">
      <svg class="h-3.5 w-3.5 shrink-0 opacity-50" width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="9" cy="7" r="1.5"/><circle cx="15" cy="7" r="1.5"/><circle cx="9" cy="12" r="1.5"/><circle cx="15" cy="12" r="1.5"/><circle cx="9" cy="17" r="1.5"/><circle cx="15" cy="17" r="1.5"/></svg>
      <span>${LIBELLES[b]}</span>
      <button type="button" data-retirer="${b}" aria-label="Retirer ${LIBELLES[b]} de cette colonne">×</button>
    </div>`;

  function afficherConstructeur() {
    constructeur.innerHTML = st.lignes.map((l, li) => `
      <div class="cs-ligne" data-li="${li}">
        <div class="cs-ligne-tete">
          <strong>Ligne ${li + 1}</strong>
          <label class="flex items-center gap-1 text-[11.5px] text-gris">Fond <select class="cs-mini-select" data-ligne="fond">${optionsFond(l.fond)}</select></label>
          <label class="flex items-center gap-1 text-[11.5px] text-gris">Bordure <select class="cs-mini-select" data-ligne="bordure">${optionsBordure(l.bordure)}</select></label>
          <label class="flex items-center gap-1 text-[11.5px] text-gris" title="Espace en haut et en bas de la ligne">↕ <input type="number" min="0" max="22" step="1" class="cs-mini-select w-[52px]" data-ligne="padding_v" value="${l.padding_v}"> mm</label>
          <label class="flex items-center gap-1 text-[11.5px] text-gris" title="La ligne occupe toute la hauteur restante : utile pour une colonne colorée"><input type="checkbox" data-ligne="etirer" ${l.etirer ? 'checked' : ''}> Remplir la page</label>
          <span class="flex items-center">
            <button type="button" class="cs-bouton" data-action="monter" ${li === 0 ? 'disabled' : ''} aria-label="Monter la ligne">↑</button>
            <button type="button" class="cs-bouton" data-action="descendre" ${li === st.lignes.length - 1 ? 'disabled' : ''} aria-label="Descendre la ligne">↓</button>
            <button type="button" class="cs-bouton" data-action="ajouter-col" ${l.colonnes.length >= 3 ? 'disabled' : ''} title="Ajouter une colonne">+ col.</button>
            <button type="button" class="cs-bouton danger" data-action="supprimer" ${st.lignes.length === 1 ? 'disabled' : ''} aria-label="Supprimer la ligne">✕</button>
          </span>
        </div>
        <div class="cs-cols">
          ${l.colonnes.map((c, ci) => `
            <div class="cs-col ${c.defaut ? 'defaut' : ''}" data-ci="${ci}" style="flex:${c.largeur ? `0 0 ${Math.max(28, c.largeur / 210 * 100)}%` : '1 1 0'}">
              <div class="cs-col-tete">
                <input type="number" min="35" max="120" step="1" class="cs-mini-select" data-colonne="largeur" value="${c.largeur || ''}" placeholder="auto" title="Largeur en mm (vide = place restante)" aria-label="Largeur en millimètres">
                <select class="cs-mini-select" data-colonne="fond" aria-label="Fond de la colonne">${optionsFond(c.fond)}</select>
                ${c.defaut ? '<span class="cs-pastille-defaut">principale</span>' : '<button type="button" class="cs-bouton !h-5 !min-w-0 text-[11px]" data-action="defaut" title="Les sections sans place iront ici">Principale ?</button>'}
                ${l.colonnes.length > 1 ? '<button type="button" class="cs-bouton danger ml-auto !h-5" data-action="supprimer-col" aria-label="Supprimer la colonne">✕</button>' : ''}
              </div>
              <div class="cs-blocs" data-depot>${c.blocs.map(puceBloc).join('') || '<p class="cs-vide">Déposez des blocs ici</p>'}</div>
            </div>`).join('')}
        </div>
      </div>`).join('');

    const places = new Set(st.lignes.flatMap((l) => l.colonnes.flatMap((c) => c.blocs)));
    const libres = Object.keys(LIBELLES).filter((b) => !places.has(b));
    plateau.innerHTML = libres.map(puceBloc).join('') || '<p class="cs-vide w-full">Tous les blocs sont placés.</p>';
  }

  // Réglages des lignes et des colonnes
  constructeur.addEventListener('input', (e) => {
    const el = e.target;
    const ligne = el.closest('[data-li]');
    if (!ligne) return;
    const l = st.lignes[+ligne.dataset.li];
    if (el.dataset.ligne) {
      const cle = el.dataset.ligne;
      l[cle] = el.type === 'checkbox' ? el.checked : cle === 'padding_v' ? Math.min(22, Math.max(0, Number(el.value) || 0)) : el.value;
      changement();
    } else if (el.dataset.colonne) {
      const c = l.colonnes[+el.closest('[data-ci]').dataset.ci];
      if (el.dataset.colonne === 'largeur') {
        const v = Number(el.value);
        c.largeur = v ? Math.min(120, Math.max(35, v)) : 0;
        if (l.colonnes.every((x) => x.largeur)) c.largeur = 0;   // une colonne prend toujours la place restante
      } else {
        c.fond = el.value;
      }
      changement();
    }
  });
  constructeur.addEventListener('change', (e) => {
    if (e.target.dataset.colonne === 'largeur') afficherConstructeur();
  });
  constructeur.addEventListener('click', (e) => {
    const bouton = e.target.closest('[data-action]');
    const ligne = e.target.closest('[data-li]');
    if (!bouton || !ligne) return;
    const li = +ligne.dataset.li;
    const l = st.lignes[li];
    const action = bouton.dataset.action;
    if (action === 'monter' || action === 'descendre') {
      const j = action === 'monter' ? li - 1 : li + 1;
      [st.lignes[li], st.lignes[j]] = [st.lignes[j], st.lignes[li]];
    } else if (action === 'supprimer') {
      const blocs = l.colonnes.flatMap((c) => c.blocs);
      st.lignes.splice(li, 1);
      const cible = st.lignes.flatMap((x) => x.colonnes).find((c) => c.defaut) || st.lignes[0].colonnes[0];
      cible.blocs.push(...blocs);
    } else if (action === 'ajouter-col') {
      l.colonnes.push({ largeur: 62, fond: 'aucun', defaut: false, blocs: [] });
    } else if (action === 'supprimer-col') {
      const ci = +bouton.closest('[data-ci]').dataset.ci;
      const [partie] = l.colonnes.splice(ci, 1);
      l.colonnes[Math.max(0, ci - 1)].blocs.push(...partie.blocs);
      if (l.colonnes.every((x) => x.largeur)) l.colonnes[0].largeur = 0;
    } else if (action === 'defaut') {
      uneSeuleColonneDefaut(l.colonnes[+bouton.closest('[data-ci]').dataset.ci]);
    }
    verifierDefaut();
    afficherConstructeur();
    remplirEmplacement();
    changement();
  });
  $$('[data-ajouter-ligne]').forEach((b) => b.addEventListener('click', () => {
    const deux = b.dataset.ajouterLigne === '2';
    st.lignes.push({ fond: 'aucun', padding_v: 6, bordure: 'aucune', etirer: false,
      colonnes: deux ? [{ largeur: 0, fond: 'aucun', defaut: false, blocs: [] }, { largeur: 0, fond: 'aucun', defaut: false, blocs: [] }]
                     : [{ largeur: 0, fond: 'aucun', defaut: false, blocs: [] }] });
    afficherConstructeur();
    remplirEmplacement();
    changement();
  }));

  // Clic sur un bloc : régler sa section ; × : le retirer
  function clicBloc(e) {
    const retirerBouton = e.target.closest('[data-retirer]');
    if (retirerBouton) {
      deplacer(retirerBouton.dataset.retirer, null);
      afficherConstructeur();
      remplirEmplacement();
      changement();
      return;
    }
    const puce = e.target.closest('.cs-bloc');
    if (!puce) return;
    if (puce.dataset.bloc === 'identite') ouvrirOnglet('identite');
    else choisirSection(puce.dataset.bloc, true);
  }
  constructeur.addEventListener('click', clicBloc);
  plateau.addEventListener('click', clicBloc);

  // Glisser-déposer
  let glisse = null;
  function indexDepot(zone, y) {
    const puces = $$('.cs-bloc', zone).filter((p) => p.dataset.bloc !== glisse);
    const i = puces.findIndex((p) => { const r = p.getBoundingClientRect(); return y < r.top + r.height / 2; });
    return i < 0 ? puces.length : i;
  }
  document.addEventListener('dragstart', (e) => {
    const puce = e.target.closest && e.target.closest('.cs-bloc');
    if (!puce || !form.contains(puce)) return;
    glisse = puce.dataset.bloc;
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', glisse);
    requestAnimationFrame(() => puce.classList.add('glisse'));
  });
  document.addEventListener('dragend', () => {
    glisse = null;
    $$('.glisse, .survol').forEach((x) => x.classList.remove('glisse', 'survol'));
  });
  function zoneSous(e) { return e.target.closest && (e.target.closest('.cs-col') || e.target.closest('[data-plateau]')); }
  document.addEventListener('dragover', (e) => {
    if (!glisse) return;
    const zone = zoneSous(e);
    $$('.survol').forEach((x) => { if (x !== zone) x.classList.remove('survol'); });
    if (!zone) return;
    e.preventDefault();
    zone.classList.add('survol');
  });
  document.addEventListener('drop', (e) => {
    if (!glisse) return;
    const zone = zoneSous(e);
    if (!zone) return;
    e.preventDefault();
    if (zone.matches('[data-plateau]')) {
      deplacer(glisse, null);
    } else {
      const li = +zone.closest('[data-li]').dataset.li;
      const ci = +zone.dataset.ci;
      deplacer(glisse, li, ci, indexDepot($('[data-depot]', zone), e.clientY));
    }
    glisse = null;
    afficherConstructeur();
    remplirEmplacement();
    changement();
  });

  // ---------- 8. Aperçu ----------
  let hauteur = PAGE.h;
  function mettreAEchelle() {
    const dispo = boite.parentElement.clientWidth - 2;
    if (dispo <= 0) return;
    const echelle = Math.min(1, dispo / PAGE.l);
    cadre.style.transform = `scale(${echelle})`;
    boite.style.width = `${PAGE.l * echelle}px`;
    boite.style.height = `${hauteur * echelle}px`;
  }
  window.addEventListener('resize', mettreAEchelle);
  function ajusterHauteur() {
    const page = iframe.contentDocument && iframe.contentDocument.querySelector('.page');
    if (!page) return;
    hauteur = Math.max(PAGE.h, Math.ceil(page.getBoundingClientRect().height));
    iframe.style.height = `${hauteur}px`;
    mettreAEchelle();
    const pages = Math.max(1, Math.ceil((hauteur - 4) / PAGE.h));
    $('#st-pages').textContent = `${pages} page${pages > 1 ? 's' : ''}`;
  }

  // Sections cliquables dans l'aperçu
  function brancherApercu() {
    const doc = iframe.contentDocument;
    if (!doc || !doc.head) return;
    const style = doc.createElement('style');
    style.textContent = '[data-section],[data-bloc]{cursor:pointer;outline:1.5px dashed transparent;outline-offset:2px;transition:outline-color .15s}'
      + '[data-section]:hover,[data-bloc]:hover{outline-color:rgba(43,58,103,.55)}'
      + '.st-choisi{outline:2px solid #2B3A67 !important}';
    doc.head.appendChild(style);
    doc.addEventListener('click', (e) => {
      const el = e.target.closest('[data-section],[data-bloc]');
      if (!el) return;
      e.preventDefault();
      if (el.dataset.bloc === 'identite') ouvrirOnglet('identite');
      else choisirSection(el.dataset.section, true);
    });
    marquerSelectionApercu();
  }
  function marquerSelectionApercu() {
    const doc = iframe.contentDocument;
    if (!doc) return;
    $$('.st-choisi', doc).forEach((x) => x.classList.remove('st-choisi'));
    const ongletSections = $('[data-onglet="sections"]').getAttribute('aria-selected') === 'true';
    if (ongletSections) $$(`[data-section="${sectionChoisie}"]`, doc).forEach((x) => x.classList.add('st-choisi'));
  }
  iframe.addEventListener('load', () => {
    ajusterHauteur();
    brancherApercu();
    setTimeout(ajusterHauteur, 700);   // après le chargement des polices
  });

  let requete = 0;
  async function rafraichir(options = {}) {
    const numero = ++requete;
    cadre.classList.add('charge');
    $('#st-charge').classList.remove('hidden');
    const fd = new FormData();
    fd.append('structure', JSON.stringify(st));
    fd.append('nom', form.elements.nom.value);
    fd.append('style', form.elements.style.value);
    fd.append('exemple', (form.querySelector('[name=exemple]:checked') || {}).value || 'confirme');
    try {
      const rep = await fetch(form.dataset.apercu, { method: 'POST', body: fd, headers: { 'X-CSRFToken': csrf, 'X-Requested-With': 'fetch' } });
      if (!rep.ok) throw new Error(rep.status);
      const json = await rep.json();
      if (numero !== requete) return;
      if (options.remplacer) {   // structure importée : on reprend la version vérifiée par le serveur
        st = json.structure;
        memoriser(true);
        toutAfficher();
      }
      iframe.srcdoc = json.html;
      afficherAts(json.ats);
    } catch (e) {
      majEtat('erreur', "L'aperçu n'a pas pu être mis à jour");
    } finally {
      if (numero === requete) { cadre.classList.remove('charge'); $('#st-charge').classList.add('hidden'); }
    }
  }

  // ---------- 9. Contrôle ATS ----------
  const ICONES = {
    ok: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="10" cy="10" r="8"/><path d="m6.5 10.2 2.3 2.3 4.7-4.8"/></svg>',
    attention: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="10" cy="10" r="8"/><path d="M10 6v4.5M10 13.6v.1"/></svg>',
    bloquant: '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="10" cy="10" r="8"/><path d="m7.2 7.2 5.6 5.6m0-5.6-5.6 5.6"/></svg>',
  };
  const ORDRE = { bloquant: 0, attention: 1, ok: 2 };
  function afficherAts(ats) {
    const couleur = ats.bloquant ? '#B5462F' : ats.score >= 85 ? '#1F7A4D' : '#B7832F';
    $('#st-score').textContent = ats.score;
    const jauge = $('#st-jauge');
    jauge.style.width = `${ats.score}%`;
    jauge.style.background = couleur;
    const verdict = $('#st-verdict');
    verdict.style.color = couleur;
    verdict.textContent = ats.bloquant ? 'À corriger avant publication' : ats.score >= 85 ? 'Prêt pour les logiciels de tri' : 'Lisible, avec des réserves';
    $('#st-points').replaceChildren(...[...ats.points].sort((a, b) => ORDRE[a.etat] - ORDRE[b.etat]).map((p) => {
      const li = document.createElement('li');
      li.className = 'st-point';
      li.dataset.etat = p.etat;
      li.innerHTML = `<span class="icone">${ICONES[p.etat]}</span><div><p class="text-[13px] font-medium"></p><p class="detail st-aide"></p></div>`;
      li.querySelector('p').textContent = p.titre;
      li.querySelector('.detail').textContent = p.detail;
      return li;
    }));
  }

  // ---------- 10. Gabarits, accords de couleurs, import et export ----------
  $$('.st-gab').forEach((b) => b.addEventListener('click', () => {
    memoriser(true);
    st = cloner(GABARITS[b.dataset.gabarit]);
    if (b.dataset.style) form.elements.style.value = b.dataset.style;   // catégorie du gabarit (ATS, moderne…)
    $$('.st-gab').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    toutAfficher();
    changement();
  }));
  $$('[data-palette]').forEach((b) => b.addEventListener('click', () => {
    const [c1, c2] = b.dataset.palette.split(',');
    st.couleurs.principale = c1;
    st.couleurs.accent = c2;
    remplirControles();
    changement();
  }));
  $('#st-exporter').addEventListener('click', async () => {
    const texte = JSON.stringify(st, null, 2);
    try { await navigator.clipboard.writeText(texte); majEtat(etat.dataset.etat, 'Structure copiée dans le presse-papiers'); }
    catch (e) { const zone = $('#st-import-texte'); zone.hidden = false; zone.value = texte; zone.select(); }
  });
  $('#st-importer').addEventListener('click', () => {
    const zone = $('#st-import-texte');
    const erreur = $('#st-import-erreur');
    if (zone.hidden || !zone.value.trim()) { zone.hidden = false; zone.focus(); return; }
    try {
      const brute = JSON.parse(zone.value);
      if (!brute || typeof brute !== 'object' || !Array.isArray(brute.lignes)) throw new Error();
      erreur.textContent = '';
      memoriser(true);
      st = brute;
      zone.value = '';
      zone.hidden = true;
      marquerModifie();
      rafraichir({ remplacer: true });
    } catch (e) {
      erreur.textContent = "Ce texte n'est pas une structure de modèle. Copiez-la avec « Copier la structure ».";
    }
  });

  // ---------- 11. Onglets, vue téléphone ----------
  function ouvrirOnglet(nom) {
    basculerOnglet(nom);
    marquerSelectionApercu();
    if (innerWidth < 1024 && form.dataset.vue === 'apercu') {
      form.dataset.vue = 'modifier';
      form.querySelector('[name=_vue][value=modifier]').checked = true;
    }
  }
  $$('.st-onglet').forEach((o) => o.addEventListener('click', () => marquerSelectionApercu()));
  $$('input[name=_vue]').forEach((r) => r.addEventListener('change', () => {
    form.dataset.vue = r.value;
    if (r.value === 'apercu') mettreAEchelle();
  }));

  function toutAfficher() {
    verifierDefaut();
    remplirControles();
    remplirSections();
    afficherConstructeur();
  }

  // ---------- 12. Enregistrement ----------
  const bouton = $('#st-enregistrer');
  const actifMobile = $('.js-actif-mobile');
  const actifBureau = form.elements.actif;
  if (actifMobile) {
    actifMobile.addEventListener('change', () => { actifBureau.checked = actifMobile.checked; marquerModifie(); });
    actifBureau.addEventListener('change', () => { actifMobile.checked = actifBureau.checked; });
  }
  function effacerErreurs() {
    $$('[data-erreur]').forEach((el) => { el.textContent = ''; });
    $('#st-erreurs-generales').hidden = true;
  }
  function afficherErreurs(erreurs) {
    const generales = [];
    Object.entries(erreurs).forEach(([champ, liste]) => {
      const texte = liste.map((e) => e.message).join(' ');
      const zone = $(`[data-erreur="${champ}"]`);
      if (zone) zone.textContent = texte;
      else generales.push(champ === '__all__' ? texte : `${champ} : ${texte}`);
      if (champ === 'slug') ouvrirOnglet('publication');
    });
    if (generales.length) {
      const boiteErreurs = $('#st-erreurs-generales');
      boiteErreurs.textContent = generales.join(' ');
      boiteErreurs.hidden = false;
      boiteErreurs.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }
  async function enregistrer() {
    effacerErreurs();
    if (!form.elements.nom.value.trim()) {
      afficherErreurs({ nom: [{ message: 'Donnez un nom au modèle.' }] });
      form.elements.nom.focus();
      return;
    }
    $('#st-champ-structure').value = JSON.stringify(st);
    bouton.disabled = true;
    $('span', bouton).textContent = 'Enregistrement…';
    try {
      const fd = new FormData(form);
      fd.delete('_vue');
      fd.delete('exemple');
      const rep = await fetch(form.action, { method: 'POST', body: fd, headers: { 'X-CSRFToken': csrf, 'X-Requested-With': 'fetch' } });
      const json = await rep.json();
      if (!json.ok) { afficherErreurs(json.erreurs || {}); majEtat('erreur', 'Non enregistré : voir les messages'); return; }
      modifie = false;
      majEtat('ok', `Enregistré à ${new Date().toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}`);
      form.elements.pk.value = json.pk;
      form.elements.slug.value = json.slug;
      if (form.action !== new URL(json.url, location.href).href) { form.action = json.url; history.replaceState(null, '', json.url); }
      afficherAts(json.ats);
    } catch (e) {
      majEtat('erreur', 'Connexion perdue, réessayez');
    } finally {
      bouton.disabled = false;
      $('span', bouton).textContent = 'Enregistrer';
    }
  }
  form.addEventListener('submit', (e) => { e.preventDefault(); enregistrer(); });
  document.addEventListener('keydown', (e) => {
    const touche = e.key.toLowerCase();
    const dansTexte = ['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName) && document.activeElement.type !== 'range';
    if ((e.ctrlKey || e.metaKey) && touche === 's') { e.preventDefault(); enregistrer(); }
    else if ((e.ctrlKey || e.metaKey) && touche === 'z' && !dansTexte) { e.preventDefault(); voyager(e.shiftKey ? futur : passe, e.shiftKey ? passe : futur); }
    else if ((e.ctrlKey || e.metaKey) && touche === 'y' && !dansTexte) { e.preventDefault(); voyager(futur, passe); }
  });

  // ---------- Démarrage ----------
  toutAfficher();
  afficherAts(lire('st-ats-initial'));
  if (iframe.contentDocument && iframe.contentDocument.readyState === 'complete') { ajusterHauteur(); brancherApercu(); }
  mettreAEchelle();
  } catch (e) {
    signalerErreur(e);
  }
})();
