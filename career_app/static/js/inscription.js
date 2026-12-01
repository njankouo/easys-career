/* ==========================================================================
   inscription.js — inscription en 3 étapes (EasyCareer)
   1. vous        : prénom, nom, e-mail, téléphone
   2. situation   : situation, pays, ville, poste visé  -> POST « inscription-user »
   3. code        : code reçu par e-mail                -> POST « verification-code »
   Puis l'écran « bienvenue ».

   Les adresses viennent du HTML (data-url, data-renvoi) : aucune URL n'est écrite ici.
   getData() (liste des villes) vient de fetch-inscription.js.
   ========================================================================== */
(function () {
  "use strict";

  /* ---------- 1. Raccourcis ---------- */
  const $ = (id) => document.getElementById(id);
  const reduit = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const montrerEl = (el, oui = true) => el.classList.toggle("hidden", !oui);

  const champs = {
    prenom: $("prenom"), nom: $("nom"), email: $("email"),
    tel: $("telephone"), indicatif: $("indicatif"),
    pays: $("pays"), ville: $("ville"), poste: $("poste_vise"),
    conditions: $("accepte_conditions"),
  };
  const formInscription = $("form-inscription");
  const formCode = $("form-code");

  /* ---------- 2. Réglages ---------- */
  const PALETTES = [
    ["#123F47", "#1E5560", "#DCEAE9", "#F0D9B5"], ["#8E3A2A", "#A8503D", "#F5E1D9", "#FFD0B8"],
    ["#284F38", "#386A4C", "#DEE9DF", "#EDE3AE"], ["#222B45", "#323E66", "#E1E4F0", "#E2BF74"],
    ["#46284B", "#5E3A64", "#EEDFEF", "#F6C9A0"], ["#1F2E5C", "#2E4280", "#DFE5F5", "#B9D3F2"],
  ];
  // Indicatif -> [modèle d'écriture, longueurs acceptées]. Pays absent : 6 à 12 chiffres.
  const TELEPHONES = {
    "+237": ["6 99 00 00 00", [9]], "+225": ["07 00 00 00 00", [10]], "+221": ["77 000 00 00", [9]],
    "+243": ["812 345 678", [9]], "+241": ["06 00 00 00", [8, 9]], "+242": ["06 000 0000", [9]],
    "+229": ["01 00 00 00 00", [8, 10]], "+228": ["90 00 00 00", [8]], "+223": ["70 00 00 00", [8]],
    "+226": ["70 00 00 00", [8]], "+235": ["60 00 00 00", [8]], "+33": ["6 00 00 00 00", [9]],
  };
  const DEPARTS = {
    etudiant: { nom: "Premier emploi", detail: "Formation, stages et projets d'école passent devant", rubriques: ["Formation", "Stages et projets"] },
    recherche: { nom: "Expérience chiffrée", detail: "Vos réalisations mises en avant, une page", rubriques: ["Expérience", "Formation"] },
    en_poste: { nom: "Évolution", detail: "Résumé chiffré et responsabilités en tête", rubriques: ["Résumé chiffré", "Expérience"] },
    concours: { nom: "Concours et fonction publique", detail: "État civil, diplômes et rubriques attendues", rubriques: ["État civil", "Diplômes"] },
  };
  const DOMAINES = ["gmail.com", "yahoo.fr", "yahoo.com", "outlook.com", "outlook.fr", "hotmail.com", "hotmail.fr", "live.fr", "icloud.com", "ymail.com"];
  const MESSAGERIES = [
    [/gmail|googlemail/, "https://mail.google.com", "Ouvrir Gmail"],
    [/outlook|hotmail|live|msn/, "https://outlook.live.com", "Ouvrir Outlook"],
    [/yahoo|ymail/, "https://mail.yahoo.com", "Ouvrir Yahoo Mail"],
  ];

  // Couleur choisie dans l'espace, si elle existe
  try {
    const p = PALETTES[+localStorage.getItem("ec-couleur")];
    if (p) ["--a", "--a2", "--as", "--hl"].forEach((k, i) => document.documentElement.style.setProperty(k, p[i]));
  } catch (e) { /* stockage indisponible : couleurs par défaut */ }

  /* ---------- 3. Étapes ---------- */
  const ETAPES = ["vous", "situation", "code", "bienvenue"];
  const LIBELLES = { vous: "Étape 1 sur 3 · vous", situation: "Étape 2 sur 3 · votre situation", code: "Étape 3 sur 3 · le code reçu", bienvenue: "Compte créé" };
  let courante = "vous";

  function montrer(nom) {
    const recule = ETAPES.indexOf(nom) < ETAPES.indexOf(courante);
    ETAPES.forEach((e) => $(`etape-${e}`).classList.remove("active", "retour"));
    const section = $(`etape-${nom}`);
    section.classList.add("active");
    if (recule) section.classList.add("retour");
    courante = nom;

    const n = Math.min(ETAPES.indexOf(nom), 2);
    document.querySelectorAll("#indicateur .pas").forEach((p, i) => { p.style.background = i <= n ? "var(--a)" : ""; });
    $("libelle-etape").textContent = LIBELLES[nom];
    section.querySelector("h1").focus({ preventScroll: true });
    scrollTo({ top: 0, behavior: reduit ? "auto" : "smooth" });
  }

  /* ---------- 4. Validation ---------- */
  const valide = {
    nom: (v) => v.trim().length >= 2 && /^[\p{L}][\p{L}\s'’.-]*$/u.test(v.trim()),
    email: (v) => /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v.trim()),
  };

  // Affiche (ou efface, si texte est vide) l'erreur d'un champ. Renvoie true si le champ est bon.
  function erreur(champ, idErreur, texte = "") {
    const boite = champ.closest(".champ"), p = $(idErreur);
    p.textContent = texte;
    montrerEl(p, !!texte);
    champ.toggleAttribute("aria-invalid", !!texte);
    boite?.classList.toggle("invalide", !!texte);
    if (texte) boite?.classList.remove("valide");
    return !texte;
  }
  const marquer = (champ, ok) => champ.closest(".champ")?.classList.toggle("valide", ok);

  /* ---------- 5. Téléphone ---------- */
  const chiffres = (v) => v.replace(/\D/g, "");
  const indicatif = () => "+" + chiffres(champs.indicatif.value || "");
  const modeleTel = () => (TELEPHONES[indicatif()] || ["000 000 000 000"])[0];
  const longueurOk = (n) => (TELEPHONES[indicatif()] ? TELEPHONES[indicatif()][1].includes(n) : n >= 6 && n <= 12);

  function formaterTel() {
    const c = chiffres(champs.tel.value).slice(0, 12), modele = modeleTel();
    let sortie = "", k = 0;
    for (const ch of modele) {
      if (k >= c.length) break;
      sortie += ch === " " ? " " : c[k++];
    }
    champs.tel.value = sortie + c.slice(k);
    return c.length;
  }

  /* ---------- 6. Suggestion d'adresse (faute de frappe dans le domaine) ---------- */
  function distance(a, b) {
    const d = Array.from({ length: a.length + 1 }, (_, i) => [i]);
    for (let j = 1; j <= b.length; j++) d[0][j] = j;
    for (let i = 1; i <= a.length; i++)
      for (let j = 1; j <= b.length; j++)
        d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    return d[a.length][b.length];
  }

  function proposer() {
    const zone = $("suggestion-email"), v = champs.email.value.trim().toLowerCase(), at = v.lastIndexOf("@");
    montrerEl(zone, false);
    const domaine = at > 0 ? v.slice(at + 1) : "";
    if (!domaine || DOMAINES.includes(domaine)) return;

    const meilleur = DOMAINES.map((d) => [d, distance(domaine, d)]).filter(([, n]) => n < 3).sort((x, y) => x[1] - y[1])[0];
    if (!meilleur) return;
    const corrige = v.slice(0, at + 1) + meilleur[0];
    zone.innerHTML = 'Vouliez-vous dire <span class="font-medium text-encre"></span> ? <button type="button" class="ml-1 font-medium underline underline-offset-4" style="color:var(--a)">Corriger</button>';
    zone.querySelector("span").textContent = corrige;
    zone.querySelector("button").addEventListener("click", () => {
      champs.email.value = corrige;
      champs.email.dispatchEvent(new Event("input"));
      montrerEl(zone, false);
      champs.email.focus();
    });
    montrerEl(zone);
  }

  /* ---------- 7. Échanges avec Django ---------- */
  // Envoie un formulaire et renvoie toujours un objet JSON, même si le serveur répond 400 ou 500.
  async function envoyer(url, donnees) {
    try {
      const r = await fetch(url, { method: "POST", body: donnees, headers: { "X-Requested-With": "fetch" } });
      return await r.json().catch(() => ({
        ok: false,
        erreur: r.status >= 500 ? "Le service est momentanément indisponible. Réessayez dans un instant." : "Une erreur est survenue. Rechargez la page et réessayez.",
      }));
    } catch (e) {
      return { ok: false, erreur: "Connexion impossible. Vérifiez votre réseau, puis réessayez." };
    }
  }

  // Bouton en attente : roue qui tourne et texte provisoire
  function attente(btn, oui, texte) {
    btn.disabled = oui;
    btn.querySelector(".tourne")?.classList.toggle("hidden", !oui);
    btn.querySelector("span").textContent = texte;
  }

  /* ---------- 8. Étape 1 : vous ---------- */
  function validerEtape1() {
    const { prenom, nom, email, tel } = champs;
    const resultats = [
      [prenom, erreur(prenom, "erreur-prenom", !prenom.value.trim() ? "Indiquez votre prénom." : !valide.nom(prenom.value) ? "Utilisez uniquement des lettres, espaces, tirets ou apostrophes." : "")],
      [nom, erreur(nom, "erreur-nom", !nom.value.trim() ? "Indiquez votre nom." : !valide.nom(nom.value) ? "Utilisez uniquement des lettres, espaces, tirets ou apostrophes." : "")],
      [email, erreur(email, "erreur-email", !email.value.trim() ? "Indiquez votre adresse e-mail : votre code y sera envoyé." : !valide.email(email.value) ? "Cette adresse ne semble pas complète. Exemple : vous@exemple.cm" : "")],
      [tel, erreur(tel, "erreur-tel", tel.value && !longueurOk(chiffres(tel.value).length) ? `Ce numéro ne semble pas complet. Exemple : ${modeleTel()}` : "")],
    ];
    const premierFaux = resultats.find(([, ok]) => !ok);
    if (premierFaux) premierFaux[0].focus();
    return !premierFaux;
  }

  /* ---------- 9. Étape 2 : situation et envoi ---------- */
  const situationChoisie = () => document.querySelector('input[name="situation"]:checked')?.value;

  function validerEtape2() {
    const situation = situationChoisie();
    if (!situation) {
      $("erreur-situation").textContent = "Choisissez la situation qui vous ressemble le plus. Vous pourrez la changer ensuite.";
      montrerEl($("erreur-situation"));
    }
    if (!champs.conditions.checked) {
      $("erreur-conditions").textContent = "Acceptez les conditions pour créer votre compte.";
      montrerEl($("erreur-conditions"));
      champs.conditions.classList.add("invalide");
    }
    if (!situation) document.querySelector('input[name="situation"]').focus();
    else if (!champs.conditions.checked) champs.conditions.focus();
    return !!situation && champs.conditions.checked;
  }

  // Les champs de l'étape 1 voyagent dans des champs cachés du formulaire final
  function recopierEtape1() {
    $("c-prenom").value = champs.prenom.value.trim();
    $("c-nom").value = champs.nom.value.trim();
    $("c-email").value = champs.email.value.trim();
    $("c-indicatif").value = champs.tel.value ? champs.indicatif.value : "";
    $("c-telephone").value = chiffres(champs.tel.value);
  }

  // Erreurs renvoyées par Django champ par champ ({ champs: { email: "…" } })
  function afficherErreursServeur(rep) {
    const liste = rep.champs || {};
    const etape1 = { prenom: "erreur-prenom", nom: "erreur-nom", email: "erreur-email", telephone: "erreur-tel" };
    const surEtape1 = Object.keys(liste).filter((k) => etape1[k]);
    if (surEtape1.length) {
      montrer("vous");
      surEtape1.forEach((k) => erreur(k === "telephone" ? champs.tel : champs[k], etape1[k], liste[k]));
      (surEtape1[0] === "telephone" ? champs.tel : champs[surEtape1[0]]).focus();
      return;
    }
    if (liste.situation) { $("erreur-situation").textContent = liste.situation; montrerEl($("erreur-situation")); }
    const autre = Object.entries(liste).find(([k]) => k !== "situation")?.[1];
    const texte = autre || (!liste.situation && (rep.erreur || "Le compte n'a pas pu être créé. Réessayez."));
    if (texte) { $("erreur-conditions").textContent = texte; montrerEl($("erreur-conditions")); }
  }

  function preparerEtapeCode() {
    const adresse = champs.email.value.trim();
    $("email-affiche").textContent = adresse;
    const domaine = (adresse.split("@")[1] || "").toLowerCase();
    const messagerie = MESSAGERIES.find(([motif]) => motif.test(domaine));
    const lien = $("lien-messagerie");
    montrerEl(lien, !!messagerie);
    if (messagerie) { lien.href = messagerie[1]; lien.textContent = messagerie[2]; }

    const fin = new Date(Date.now() + 10 * 60 * 1000);
    $("validite-code").textContent = `Code valable jusqu'à ${fin.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" }).replace(":", " h ")}`;
    montrer("code");
    viderCases();
    setTimeout(() => cases[0].focus(), 60);
    lancerCompte();
  }

  async function creerCompte() {
    recopierEtape1();
    const btn = $("btn-inscription");
    attente(btn, true, "Création du compte…");
    const rep = await envoyer(formInscription.dataset.url, new FormData(formInscription));
    attente(btn, false, "Créer mon compte");

    if (rep.code === "existe") {          // adresse déjà inscrite : la fenêtre « Se connecter » s'ouvre
      montrer("vous");
      if (typeof ouvrirModalCompteExistant === "function") ouvrirModalCompteExistant(champs.email.value.trim().toLowerCase());
      return;
    }
    if (!rep.ok) return afficherErreursServeur(rep);
    preparerEtapeCode();
  }

  /* ---------- 10. Étape 3 : le code ---------- */
  const cases = [...document.querySelectorAll(".case")];
  const zoneCases = $("cases"), btnCode = $("btn-code"), errCode = $("erreur-code");
  const codeSaisi = () => cases.map((c) => c.value).join("");
  let verificationEnCours = false, minuterie = null;

  function majCases() {
    cases.forEach((c) => c.classList.toggle("remplie", !!c.value));
    $("code").value = codeSaisi();
    btnCode.disabled = codeSaisi().length !== 6;
    zoneCases.classList.remove("erreur");
    montrerEl(errCode, false);
    if (codeSaisi().length === 6) verifier();
  }
  function viderCases() { cases.forEach((c) => { c.value = ""; }); majCases(); }
  function remplirDepuis(i, texte) {
    const ch = chiffres(texte).slice(0, 6 - i).split("");
    ch.forEach((x, k) => { cases[i + k].value = x; });
    cases[Math.min(i + ch.length, 5)].focus();
    majCases();
  }
  function codeRefuse(message) {
    zoneCases.classList.add("erreur");
    errCode.textContent = message;
    montrerEl(errCode);
    cases.forEach((c) => { c.value = ""; c.classList.remove("remplie"); });
    $("code").value = "";
    btnCode.disabled = true;
    setTimeout(() => cases[0].focus(), 50);
  }

  async function verifier() {
    if (verificationEnCours) return;
    verificationEnCours = true;
    attente(btnCode, true, "Vérification…");
    const donnees = new FormData(formCode);
    donnees.set("code", codeSaisi());
    const rep = await envoyer(formCode.dataset.url, donnees);
    attente(btnCode, false, "Confirmer");
    verificationEnCours = false;

    if (!rep.ok) {
      const reste = rep.essais_restants;
      const suite = typeof reste === "number" ? (reste ? ` Il vous reste ${reste} essai${reste > 1 ? "s" : ""}.` : " Demandez un nouveau code.") : "";
      return codeRefuse((rep.erreur || "Ce code n'est pas le bon.") + suite);
    }
    clearInterval(minuterie);
    afficherBienvenue(rep.redirection);
  }

  // Compte à rebours avant de pouvoir redemander un code
  function lancerCompte() {
    let reste = 59;
    montrerEl($("renvoi-attente")); montrerEl($("renvoyer"), false);
    $("compte").textContent = "0:59";
    clearInterval(minuterie);
    minuterie = setInterval(() => {
      reste -= 1;
      $("compte").textContent = `0:${String(reste).padStart(2, "0")}`;
      if (reste <= 0) { clearInterval(minuterie); montrerEl($("renvoi-attente"), false); montrerEl($("renvoyer")); }
    }, 1000);
  }

  async function renvoyerCode() {
    const b = $("renvoyer");
    b.disabled = true; b.textContent = "Envoi…";
    const donnees = new FormData(formCode);
    donnees.set("email", champs.email.value.trim());
    const rep = await envoyer(formCode.dataset.renvoi, donnees);
    if (!rep.ok) {
      b.disabled = false; b.textContent = "Renvoyer le code";
      errCode.textContent = rep.erreur || "Le code n'a pas pu être renvoyé.";
      return montrerEl(errCode);
    }
    b.textContent = "Code renvoyé";
    setTimeout(() => { b.disabled = false; b.textContent = "Renvoyer le code"; lancerCompte(); viderCases(); cases[0].focus(); }, 900);
  }

  /* ---------- 11. Bienvenue ---------- */
  function afficherBienvenue(redirection) {
    $("prenom-bienvenue").textContent = champs.prenom.value.trim().split(" ")[0];
    const depart = DEPARTS[situationChoisie()];
    if (depart) $("depart-cv-texte").textContent = `Départ « ${depart.nom} » : ${depart.detail.toLowerCase()}`;
    if (redirection) document.querySelectorAll("#etape-bienvenue a").forEach((a) => { a.href = redirection; });
    montrer("bienvenue");
  }

  /* ---------- 12. Aperçu du CV (panneau de gauche) ---------- */
  const texteChoisi = (sel) => (sel && sel.value ? sel.selectedOptions[0].textContent.trim() : "");

  // Écrit le texte (ou le texte d'attente) et bascule les classes « vide »
  function remplace(el, texte, vide, classes) {
    const nouveau = texte || vide;
    if (el.textContent !== nouveau) {
      el.textContent = nouveau;
      if (texte) { el.classList.remove("apparait"); void el.offsetWidth; el.classList.add("apparait"); }
    }
    classes.forEach(([c, siVide]) => el.classList.toggle(c, siVide ? !texte : !!texte));
  }

  function majApercu() {
    const p = champs.prenom.value.trim(), n = champs.nom.value.trim(), complet = [p, n].filter(Boolean).join(" ");
    const situation = situationChoisie(), depart = DEPARTS[situation];

    remplace($("ap-nom"), complet, "Votre prénom et nom", [["text-white/40", true], ["text-white", false]]);
    $("ap-initiales").textContent = ((p[0] || "") + (n[0] || "")).toUpperCase() || "?";
    remplace($("ap-poste"), champs.poste.value.trim(), "Le poste que vous visez", [["text-white/45", true], ["text-white/80", false]]);
    remplace($("ap-email"), champs.email.value.trim(), "vous@exemple.cm", [["vide", true]]);
    remplace($("ap-tel"), champs.tel.value ? `${indicatif()} ${champs.tel.value}` : "", "+237 6 00 00 00 00", [["vide", true]]);

    const paysVisible = courante !== "vous" || champs.pays.dataset.touche;
    const lieu = [texteChoisi(champs.ville), paysVisible ? texteChoisi(champs.pays) : ""].filter(Boolean).join(", ");
    remplace($("ap-lieu"), lieu, "Ville, pays", [["vide", true]]);

    $("ap-slug").textContent = complet
      ? complet.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "")
      : "vous";

    montrerEl($("ap-depart"), !!depart);
    if (depart) $("ap-depart-texte").textContent = depart.nom;
    [$("ap-titre-1").textContent, $("ap-titre-2").textContent] = depart ? depart.rubriques : ["Expérience", "Formation"];

    const points = [valide.nom(p), valide.nom(n), valide.email(champs.email.value), !!champs.tel.value, !!situation, !!champs.ville.value, !!champs.poste.value.trim()];
    const pct = Math.round((points.filter(Boolean).length / points.length) * 100);
    $("ap-progression").style.width = pct + "%";
    $("ap-pourcent").textContent = `Profil à ${pct} %`;
  }

  // Recharge la liste des villes du pays (getData vient de fetch-inscription.js)
  function majVilles() { if (typeof getData === "function") getData(champs.pays); }

  /* ---------- 13. Branchements ---------- */
  champs.prenom.addEventListener("input", () => { erreur(champs.prenom, "erreur-prenom"); marquer(champs.prenom, valide.nom(champs.prenom.value)); majApercu(); });
  champs.nom.addEventListener("input", () => { erreur(champs.nom, "erreur-nom"); marquer(champs.nom, valide.nom(champs.nom.value)); majApercu(); });
  champs.email.addEventListener("input", () => {
    erreur(champs.email, "erreur-email");
    marquer(champs.email, valide.email(champs.email.value));
    majApercu();
    if (!$("suggestion-email").classList.contains("hidden")) proposer();
  });
  champs.email.addEventListener("blur", proposer);

  champs.tel.placeholder = modeleTel();
  champs.tel.addEventListener("input", () => {
    const n = formaterTel();
    erreur(champs.tel, "erreur-tel");
    marquer(champs.tel, longueurOk(n));
    majApercu();
  });
  champs.indicatif.addEventListener("change", () => {
    champs.tel.placeholder = modeleTel();
    champs.tel.dispatchEvent(new Event("input"));
    // Le pays de l'étape 2 suit l'indicatif, tant que la personne ne l'a pas choisi elle-même
    const paysIndicatif = champs.indicatif.selectedOptions[0]?.dataset.pays;
    if (!champs.pays.dataset.touche && paysIndicatif) { champs.pays.value = paysIndicatif; majVilles(); }
  });

  champs.pays.addEventListener("change", () => { champs.pays.dataset.touche = "1"; majApercu(); });
  champs.ville.addEventListener("change", () => { champs.ville.dataset.choisie = champs.ville.value; majApercu(); });
  champs.poste.addEventListener("input", majApercu);
  document.querySelectorAll('input[name="situation"]').forEach((r) => r.addEventListener("change", () => { montrerEl($("erreur-situation"), false); majApercu(); }));
  champs.conditions.addEventListener("change", () => { champs.conditions.classList.remove("invalide"); montrerEl($("erreur-conditions"), false); });

  $("form-vous").addEventListener("submit", (e) => {
    e.preventDefault();
    if (!validerEtape1()) return;
    $("prenom-titre").textContent = `${champs.prenom.value.trim().split(" ")[0]} ?`;
    montrer("situation");
  });
  $("retour-vous").addEventListener("click", () => montrer("vous"));
  formInscription.addEventListener("submit", (e) => { e.preventDefault(); if (validerEtape2()) creerCompte(); });
  $("modifier-email").addEventListener("click", () => { clearInterval(minuterie); montrer("vous"); champs.email.focus(); champs.email.select(); });

  cases.forEach((c, i) => {
    c.addEventListener("input", () => {
      const v = chiffres(c.value);
      if (v.length > 1) { c.value = ""; return remplirDepuis(i, v); }
      c.value = v;
      if (v && i < 5) cases[i + 1].focus();
      majCases();
    });
    c.addEventListener("keydown", (e) => {
      if (e.key === "Backspace" && !c.value && i > 0) { e.preventDefault(); cases[i - 1].value = ""; cases[i - 1].focus(); majCases(); }
      if (e.key === "ArrowLeft" && i > 0) cases[i - 1].focus();
      if (e.key === "ArrowRight" && i < 5) cases[i + 1].focus();
    });
    c.addEventListener("paste", (e) => { e.preventDefault(); remplirDepuis(i, (e.clipboardData || window.clipboardData).getData("text")); });
    c.addEventListener("focus", () => c.select());
  });
  formCode.addEventListener("submit", (e) => { e.preventDefault(); if (codeSaisi().length === 6) verifier(); });
  $("renvoyer").addEventListener("click", renvoyerCode);

  // Adresse transmise par la page de connexion (?email=…) : pré-remplie pour gagner du temps
  const emailUrl = new URLSearchParams(location.search).get("email");
  if (emailUrl && !champs.email.value) { champs.email.value = emailUrl; champs.email.dispatchEvent(new Event("input")); }

  majApercu();
})();