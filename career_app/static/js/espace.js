/* =============================================================================
   Espace utilisateur : ce qui rend l'interface vivante
   1. Barre latérale : rail replié qui se déplie au survol, épinglable
   2. Survol qui glisse d'un lien à l'autre
   3. Liens « bientôt »
   4. Palette de recherche (Ctrl K)
   5. Le vrai CV du bandeau suit le pointeur
   6. Ombre de la barre du haut au défilement
   S'ajoute au script de espace.html sans le modifier.
   ============================================================================= */
(function () {
  "use strict";
  var body = document.body;
  var barre = document.getElementById("laterale");
  var memo = {
    lire: function (c) { try { return localStorage.getItem(c); } catch (e) { return null; } },
    ecrire: function (c, v) { try { localStorage.setItem(c, v); } catch (e) {} }
  };
  var calme = matchMedia("(prefers-reduced-motion: reduce)").matches;
  var survolPossible = matchMedia("(hover: hover) and (pointer: fine)").matches;

  function annoncer(texte) {
    var zone = document.getElementById("zone-toasts");
    if (!zone) return;
    var t = document.createElement("div");
    t.className = "toast pointer-events-auto flex items-center gap-4 rounded-full bg-encre py-2.5 pl-5 pr-2.5 text-sm text-white shadow-feuille";
    t.innerHTML = "<span></span><span class=\"w-1\"></span>";
    t.firstChild.textContent = texte;
    zone.appendChild(t);
    requestAnimationFrame(function () { t.classList.add("visible"); });
    setTimeout(function () { t.classList.remove("visible"); setTimeout(function () { t.remove(); }, 400); }, 3200);
  }

  /* ---------- 1. Barre latérale ---------- */
  if (barre) {
    // Nouvelle règle : repliée par défaut. Un ancien réglage « dépliée » ne s'impose plus une seule fois.
    if (!memo.lire("ec-barre-v2")) {
      memo.ecrire("ec-barre-v2", "1");
      memo.ecrire("ec-replie", "1");
      body.classList.add("replie");
    }
    var ouvrir, fermer;
    function deplier() {
      clearTimeout(fermer);
      if (!body.classList.contains("replie") || innerWidth < 1024) return;
      ouvrir = setTimeout(function () { body.classList.add("survol-lat"); }, 90);
    }
    function replier(delai) {
      clearTimeout(ouvrir);
      fermer = setTimeout(function () { body.classList.remove("survol-lat"); }, delai);
    }
    if (survolPossible) {
      barre.addEventListener("mouseenter", deplier);
      barre.addEventListener("mouseleave", function () { replier(220); });
    }
    barre.addEventListener("focusin", function () { if (body.classList.contains("replie")) { clearTimeout(fermer); body.classList.add("survol-lat"); } });
    barre.addEventListener("focusout", function (e) { if (!barre.contains(e.relatedTarget)) replier(0); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && body.classList.contains("survol-lat")) replier(0); });

    // Épingler : la barre reste ouverte (même réglage que le bouton « Déplier » existant)
    var epingler = document.getElementById("epingler");
    if (epingler) epingler.addEventListener("click", function () {
      body.classList.remove("survol-lat");
      body.classList.remove("replie");
      memo.ecrire("ec-replie", "0");
      annoncer("La barre reste ouverte. Le bouton à côté la replie.");
    });
    var boutonReplier = document.getElementById("replier");
    if (boutonReplier) boutonReplier.addEventListener("click", function () { body.classList.remove("survol-lat"); replier(0); });

    /* ---------- 2. Survol qui glisse ---------- */
    var nav = barre.querySelector("nav");
    if (nav && !calme) {
      var glisseur = document.createElement("span");
      glisseur.className = "glisseur";
      glisseur.setAttribute("aria-hidden", "true");
      nav.insertBefore(glisseur, nav.firstChild);
      nav.classList.add("avec-glisseur");
      nav.addEventListener("mouseover", function (e) {
        var lien = e.target.closest(".lien-lat");
        if (!lien || lien.getAttribute("aria-current") === "page") { glisseur.style.opacity = "0"; return; }
        glisseur.style.width = lien.offsetWidth + "px";
        glisseur.style.height = lien.offsetHeight + "px";
        glisseur.style.transform = "translate(" + lien.offsetLeft + "px," + lien.offsetTop + "px)";
        glisseur.style.opacity = "1";
      });
      nav.addEventListener("mouseleave", function () { glisseur.style.opacity = "0"; });
    }
  }

  /* ---------- 3. Liens « bientôt » (ceux qui ont reçu une vraie adresse, data-lien, deviennent de vrais liens) ---------- */
  document.querySelectorAll("[data-lien]").forEach(function (a) { a.setAttribute("href", a.dataset.lien); });
  document.addEventListener("click", function (e) {
    var el = e.target.closest("[data-bientot]");
    if (!el || el.hasAttribute("data-lien")) return;
    e.preventDefault();
    annoncer(el.dataset.bientot + " arrive bientôt. Votre CV, lui, est prêt à être travaillé.");
  });

  /* ---------- 4. Palette de recherche ---------- */
  var palette = document.getElementById("palette");
  if (palette) {
    var champ = document.getElementById("pa-recherche"), liste = document.getElementById("pa-liste");
    var icones = {
      page: '<path d="M4 6h16M4 12h16M4 18h10"/>',
      cv: '<rect x="5" y="3" width="14" height="18" rx="3"/><circle cx="12" cy="9" r="2.2"/><path d="M9 15h6M10 18h4"/>',
      lettre: '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="m4 7.5 8 5.5 8-5.5"/>',
      action: '<path d="M12 5v14M5 12h14"/>',
      couleur: '<circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 0 0 18"/>',
      sortie: '<path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3"/><path d="M10 17l-5-5 5-5M5 12h11"/>'
    };
    var elements = [], visibles = [], choisi = 0;

    function construire() {
      elements = [];
      var vus = {};
      document.querySelectorAll("#laterale nav a[href]").forEach(function (a) {
        var href = a.getAttribute("href"), nom = a.getAttribute("aria-label") || a.textContent.trim();
        if (!href || href === "#" || vus[href]) return;
        vus[href] = 1;
        elements.push({ groupe: "Aller à", titre: nom, ic: "page", url: href });
      });
      var d = palette.dataset;
      elements.push({ groupe: "Aller à", titre: "Mon profil", sous: "Identité, coordonnées, parcours", ic: "page", url: d.parcours.split("#")[0] });
      if (d.studio) elements.push({ groupe: "Aller à", titre: "Studio des modèles", sous: "Équipe", ic: "page", url: d.studio });
      var donnees = document.getElementById("donnees-documents");
      if (donnees) {
        try {
          JSON.parse(donnees.textContent).forEach(function (doc) {
            elements.push({ groupe: "Vos documents", titre: doc.titre, sous: doc.detail, ic: doc.type === "lettre" ? "lettre" : "cv", url: doc.url });
          });
        } catch (e) {}
      }
      elements.push({ groupe: "Actions", titre: "Créer un CV", ic: "action", url: d.nouveauCv });
      elements.push({ groupe: "Actions", titre: "Choisir un modèle", sous: "La galerie des modèles", ic: "action", url: d.modeles });
      elements.push({ groupe: "Actions", titre: "Compléter mon parcours", sous: "Expériences, formations, compétences…", ic: "action", url: d.parcours });
      elements.push({ groupe: "Actions", titre: "Adapter mon CV à une offre", ic: "action", url: d.adapter });
      if (d.lettre) elements.push({ groupe: "Actions", titre: "Écrire une lettre de motivation", sous: "Offre, spontanée, stage, relance, remerciement", ic: "lettre", url: d.lettre });
      if (d.importer) elements.push({ groupe: "Actions", titre: "Importer ou faire corriger mon CV", sous: "Note, corrections, parcours rempli", ic: "action", url: d.importer });
      document.querySelectorAll("#choix-couleur button").forEach(function (b) {
        elements.push({ groupe: "Couleur de l'espace", titre: b.getAttribute("aria-label"), ic: "couleur", agir: function () { b.click(); } });
      });
      var sortie = document.querySelector('form[action*="logout"]');
      if (sortie) elements.push({ groupe: "Compte", titre: "Se déconnecter", ic: "sortie", agir: function () { sortie.submit(); } });
    }

    function plat(t) { return (t || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase(); }
    function echapper(t) { var x = document.createElement("span"); x.textContent = t || ""; return x.innerHTML; }
    function souligner(titre, q) {
      if (!q) return echapper(titre);
      var i = plat(titre).indexOf(q);
      if (i < 0) return echapper(titre);
      return echapper(titre.slice(0, i)) + "<mark>" + echapper(titre.slice(i, i + q.length)) + "</mark>" + echapper(titre.slice(i + q.length));
    }

    function afficher() {
      var q = plat(champ.value.trim());
      visibles = elements.filter(function (el) { return !q || plat(el.titre + " " + (el.sous || "") + " " + el.groupe).indexOf(q) > -1; });
      if (!visibles.length) { liste.innerHTML = '<p class="pa-vide">Rien ne correspond à « ' + echapper(champ.value) + " ».</p>"; return; }
      var html = "", groupe = "";
      visibles.forEach(function (el, i) {
        if (el.groupe !== groupe) { groupe = el.groupe; html += '<p class="pa-groupe">' + echapper(groupe) + "</p>"; }
        html += '<div class="pa-item" role="option" id="pa-' + i + '" data-i="' + i + '" aria-selected="' + (i === choisi) + '">'
          + '<span class="pa-ic"><svg fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24" aria-hidden="true">' + icones[el.ic] + "</svg></span>"
          + '<span class="min-w-0"><span class="block truncate text-[14.5px]">' + souligner(el.titre, q) + "</span>"
          + (el.sous ? '<span class="pa-sous truncate">' + echapper(el.sous) + "</span>" : "") + "</span></div>";
      });
      liste.innerHTML = html;
      champ.setAttribute("aria-activedescendant", "pa-" + choisi);
    }

    function selectionner(i) {
      if (!visibles.length) return;
      choisi = (i + visibles.length) % visibles.length;
      liste.querySelectorAll(".pa-item").forEach(function (el) { el.setAttribute("aria-selected", String(+el.dataset.i === choisi)); });
      var el = document.getElementById("pa-" + choisi);
      if (el) el.scrollIntoView({ block: "nearest" });
      champ.setAttribute("aria-activedescendant", "pa-" + choisi);
    }

    function lancer(i) {
      var el = visibles[i];
      if (!el) return;
      palette.close();
      if (el.agir) el.agir(); else location.href = el.url;
    }

    function ouvrirPalette() {
      if (palette.open) return;
      construire();
      champ.value = "";
      choisi = 0;
      afficher();
      palette.showModal();
      champ.focus();
    }

    champ.addEventListener("input", function () { choisi = 0; afficher(); });
    champ.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") { e.preventDefault(); selectionner(choisi + 1); }
      else if (e.key === "ArrowUp") { e.preventDefault(); selectionner(choisi - 1); }
      else if (e.key === "Enter") { e.preventDefault(); lancer(choisi); }
    });
    liste.addEventListener("mousemove", function (e) { var it = e.target.closest(".pa-item"); if (it && +it.dataset.i !== choisi) selectionner(+it.dataset.i); });
    liste.addEventListener("click", function (e) { var it = e.target.closest(".pa-item"); if (it) lancer(+it.dataset.i); });
    palette.addEventListener("click", function (e) { if (e.target === palette) palette.close(); });

    var recherche = document.getElementById("recherche");
    if (recherche) {
      recherche.setAttribute("readonly", "");                       // la saisie se fait dans la palette
      recherche.addEventListener("focus", function () { recherche.blur(); ouvrirPalette(); });
      recherche.addEventListener("click", ouvrirPalette);
    }
    document.addEventListener("click", function (e) { if (e.target.closest("[data-ouvre-palette]")) ouvrirPalette(); });
    document.addEventListener("keydown", function (e) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); ouvrirPalette(); }
      else if (e.key === "/" && !/input|textarea|select/i.test(document.activeElement.tagName) && !document.activeElement.isContentEditable) { e.preventDefault(); ouvrirPalette(); }
    });
  }

  /* ---------- 5. Le vrai CV du bandeau suit le pointeur ---------- */
  var cv = document.querySelector(".cv-vivant");
  if (cv && !calme && survolPossible) {
    var scene = cv.closest(".couleur") || cv, image = null;
    scene.addEventListener("pointermove", function (e) {
      if (image) return;
      image = requestAnimationFrame(function () {
        image = null;
        var r = cv.getBoundingClientRect();
        var x = Math.max(-1, Math.min(1, (e.clientX - (r.left + r.width / 2)) / (r.width * 1.6)));
        var y = Math.max(-1, Math.min(1, (e.clientY - (r.top + r.height / 2)) / (r.height * 1.2)));
        cv.classList.add("suit");
        cv.style.setProperty("--ry", (-9 + x * 14).toFixed(2) + "deg");
        cv.style.setProperty("--rx", (3 - y * 10).toFixed(2) + "deg");
        cv.style.setProperty("--mx", (50 + x * 45).toFixed(1) + "%");
        cv.style.setProperty("--my", (40 + y * 40).toFixed(1) + "%");
      });
    });
    scene.addEventListener("pointerleave", function () {
      cv.classList.remove("suit");
      ["--rx", "--ry", "--mx", "--my"].forEach(function (p) { cv.style.removeProperty(p); });
    });
  }

  /* ---------- 7. « Une nouvelle offre ? » : la vraie analyse (remplace la simulation) ---------- */
  var btnAdapter = document.getElementById("btn-adapter");
  if (btnAdapter && btnAdapter.dataset.url) {
    document.addEventListener("click", function (e) {
      if (!e.target.closest("#btn-adapter")) return;
      e.stopPropagation();                                 // la simulation du tableau de bord ne s'exécute pas
      e.preventDefault();
      var offre = document.getElementById("offre"), choix = btnAdapter.closest("#adapter").querySelector("select");
      if (!offre.value.trim() || offre.value.trim().length < 80) {
        offre.focus();
        annoncer("Collez le texte complet de l'annonce : au moins quelques lignes.");
        return;
      }
      var rond = btnAdapter.querySelector(".tourne"), lib = btnAdapter.querySelector("span");
      rond.classList.remove("hidden"); lib.textContent = "Analyse de l'offre…"; btnAdapter.disabled = true;
      var jeton = (document.querySelector("[name=csrfmiddlewaretoken]") || {}).value || "";
      fetch(btnAdapter.dataset.url, {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": jeton },
        body: JSON.stringify({ texte: offre.value, cv: choix ? choix.value : "" })
      }).then(function (r) { return r.json().then(function (j) { if (!r.ok || !j.ok) throw new Error(j.erreur); return j; }); })
        .then(function (j) { location.href = j.url; })
        .catch(function (err) {
          rond.classList.add("hidden"); lib.textContent = "Adapter mon CV et ma lettre"; btnAdapter.disabled = false;
          annoncer(err.message || "L'analyse a échoué. Réessayez.");
        });
    }, true);
  }

  /* ---------- 6. Ombre de la barre du haut ---------- */
  var entete = document.querySelector("#contenu > header");
  if (entete) {
    var majOmbre = function () { entete.classList.toggle("defile", scrollY > 8); };
    addEventListener("scroll", majOmbre, { passive: true });
    majOmbre();
  }
})();

/* ---------- 1 bis. Barre latérale : défilement soigné et position gardée ----------
   S'ajoute au reste sans rien modifier. */
(function () {
  "use strict";
  var barre = document.getElementById("laterale");
  var nav = barre && barre.querySelector("nav");
  if (!nav) return;
  var CLE = "ec-lat-defil";

  // Repère de défilement, posé dans la barre (hors de la zone qui défile)
  var repere = document.createElement("div");
  repere.className = "lat-repere";
  repere.setAttribute("aria-hidden", "true");
  repere.appendChild(document.createElement("span"));
  nav.parentNode.appendChild(repere);
  var curseur = repere.firstChild, finActif = null, prevu = false;

  function maj() {
    prevu = false;
    var max = nav.scrollHeight - nav.clientHeight, y = nav.scrollTop;
    nav.classList.toggle("lat-reste-haut", y > 2);
    nav.classList.toggle("lat-reste-bas", max - y > 2);
    repere.classList.toggle("utile", max > 2);
    if (max <= 2) return;
    var parent = nav.parentNode.getBoundingClientRect(), r = nav.getBoundingClientRect();
    var h = r.height - 16, hc = Math.max(28, h * nav.clientHeight / nav.scrollHeight);
    repere.style.top = (r.top - parent.top + 8) + "px";
    repere.style.height = h + "px";
    curseur.style.height = hc + "px";
    curseur.style.transform = "translateY(" + ((h - hc) * y / max) + "px)";
  }
  function planifier() { if (!prevu) { prevu = true; requestAnimationFrame(maj); } }

  // Le survol qui glisse suit le lien réellement sous le pointeur
  function recaler() {
    var survole = nav.querySelector(".lien-lat:hover");
    if (survole) survole.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
  }

  nav.addEventListener("scroll", function () {
    planifier();
    repere.classList.add("actif");
    clearTimeout(finActif);
    finActif = setTimeout(function () { repere.classList.remove("actif"); recaler(); }, 500);
    try { sessionStorage.setItem(CLE, String(Math.round(nav.scrollTop))); } catch (e) {}
  }, { passive: true });
  barre.addEventListener("transitionend", function (e) { if (e.target === barre && e.propertyName === "width") { maj(); recaler(); } });
  addEventListener("resize", planifier);
  if (window.ResizeObserver) new ResizeObserver(planifier).observe(nav);
  new MutationObserver(planifier).observe(document.body, { attributes: true, attributeFilter: ["class"] });

  // D'une page à l'autre : même position, et la page en cours toujours visible
  try { var garde = +sessionStorage.getItem(CLE); if (garde) nav.scrollTop = garde; } catch (e) {}
  var actif = nav.querySelector('[aria-current="page"]');
  if (actif) {
    var a = actif.getBoundingClientRect(), n = nav.getBoundingClientRect();
    var marge = 36;   // au-delà du bord estompé
    if (a.top < n.top + marge) nav.scrollTop -= (n.top + marge - a.top);
    else if (a.bottom > n.bottom - marge) nav.scrollTop += (a.bottom - n.bottom + marge);
  }
  maj();
})();

/* ---------- 1 ter. « Améliorer un document » du tableau de bord : le fichier part vraiment à la relecture ---------- */
(function () {
  "use strict";
  var champ = document.getElementById("depot");
  if (!champ || !champ.dataset.envoi) return;
  champ.addEventListener("change", function () {
    var f = champ.files[0];
    if (!f || !/\.(pdf|docx)$/i.test(f.name) || f.size > 5 * 1024 * 1024) {
      if (f && /\.doc$/i.test(f.name)) setTimeout(function () { alert("Les anciens fichiers Word (.doc) ne sont pas lus : enregistrez-le en .docx ou en PDF."); }, 50);
      return;                                     // le script de la page a déjà affiché le message utile
    }
    var jeton = (document.querySelector("[name=csrfmiddlewaretoken]") || {}).value || (document.cookie.match(/csrftoken=([^;]+)/) || [])[1] || "";
    var voile = document.createElement("div");
    voile.setAttribute("role", "status");
    voile.style.cssText = "position:fixed;inset:0;z-index:80;display:grid;place-items:center;background:rgba(18,32,36,.5);backdrop-filter:blur(3px)";
    voile.innerHTML = '<div style="width:min(400px,calc(100vw - 32px));border-radius:26px;background:#FFFDF9;padding:26px;text-align:center">' +
      '<div class="tourne" style="width:34px;height:34px;margin:0 auto 12px;border-radius:999px;border:3px solid var(--as);border-top-color:var(--a)"></div>' +
      '<p style="font-size:19px;font-weight:600">Relecture de votre CV</p><p style="margin-top:4px;font-size:13.5px;color:#6B7476">Environ une minute. Ne fermez pas la page.</p></div>';
    document.body.appendChild(voile);
    var fd = new FormData(); fd.append("fichier", f);
    fetch(champ.dataset.envoi, { method: "POST", body: fd, credentials: "same-origin", headers: { "X-CSRFToken": jeton } })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { if (!r.ok || !j.ok) throw new Error(j.erreur || "La relecture a échoué. Réessayez."); return j; }); })
      .then(function (j) { location.href = j.url; })
      .catch(function (err) { voile.remove(); alert(err.message); });
    champ.value = "";
  });
})();

/* ---------- 1 quater. Accord avant l'envoi d'un document à l'IA ----------
   Les routes de l'assistant répondent 428 tant que l'accord n'est pas donné : on affiche la fenêtre,
   on enregistre l'accord, puis on relance la demande d'origine, sans rien changer aux pages. */
(function () {
  "use strict";
  var urls = document.getElementById("ec-urls");
  if (!urls || !window.fetch || window.__ecFetchConsentement) return;
  window.__ecFetchConsentement = true;
  var fetchOrigine = window.fetch.bind(window), enCours = null;
  var jeton = function () { return (document.querySelector("[name=csrfmiddlewaretoken]") || {}).value || (document.cookie.match(/csrftoken=([^;]+)/) || [])[1] || ""; };

  function demanderAccord() {
    if (enCours) return enCours;
    enCours = new Promise(function (resoudre) {
      var d = document.createElement("dialog");
      d.setAttribute("aria-labelledby", "ec-accord-titre");
      d.style.cssText = "width:min(520px,calc(100vw - 24px));border:0;border-radius:26px;padding:0;background:#FFFDF9;color:#17262A;box-shadow:0 40px 90px -30px rgba(0,0,0,.5)";
      d.innerHTML = '<div style="padding:24px 24px 20px">' +
        '<h2 id="ec-accord-titre" style="font-size:21px;font-weight:600;line-height:1.25">Avant d\'utiliser l\'assistant</h2>' +
        '<p style="margin-top:10px;font-size:14.5px;line-height:1.6">Pour analyser ou rédiger, le document concerné (CV, lettre ou annonce) est envoyé à <b>Anthropic</b>, aux États-Unis, qui fournit l\'IA. Il ne sert pas à entraîner ses modèles.</p>' +
        '<p style="margin-top:8px;font-size:14.5px;line-height:1.6">Vous pouvez retirer cet accord à tout moment dans Paramètres. Sans lui, tout le reste d\'EasyCareer fonctionne.</p>' +
        '<p style="margin-top:8px;font-size:13.5px"><a href="' + urls.dataset.confidentialite + '" target="_blank" style="color:var(--a);text-decoration:underline">Lire la politique de confidentialité</a></p>' +
        '<div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:20px">' +
        '<button type="button" data-oui style="border-radius:999px;padding:11px 20px;font-size:14.5px;font-weight:500;color:#fff;background:var(--a)">J\'accepte et je continue</button>' +
        '<button type="button" data-non style="border-radius:999px;padding:11px 18px;font-size:14.5px;border:1px solid #E2DCD1">Pas maintenant</button></div></div>';
      document.body.appendChild(d);
      var fin = function (oui) { d.close(); d.remove(); enCours = null; resoudre(oui); };
      d.querySelector("[data-non]").addEventListener("click", function () { fin(false); });
      d.addEventListener("cancel", function (e) { e.preventDefault(); fin(false); });
      d.querySelector("[data-oui]").addEventListener("click", function () {
        this.disabled = true;
        fetchOrigine(urls.dataset.consentement, { method: "POST", credentials: "same-origin",
          headers: { "Content-Type": "application/json", "X-CSRFToken": jeton() }, body: JSON.stringify({ type: "ia", accepte: true }) })
          .then(function (r) { fin(r.ok); }, function () { fin(false); });
      });
      d.showModal();
      d.querySelector("[data-oui]").focus();
    });
    return enCours;
  }

  window.fetch = function (ressource, options) {
    return fetchOrigine(ressource, options).then(function (r) {
      if (r.status !== 428 || r.headers.get("X-Consentement") !== "ia") return r;
      return demanderAccord().then(function (oui) { return oui ? fetchOrigine(ressource, options) : r; });
    });
  };
})();

/* ---------- 1 quinquies. Menu des documents : partager, dupliquer, supprimer ; notifications lues ---------- */
(function () {
  "use strict";
  var dire = function (t) { (window.ecToast || alert)(t); };
  var jeton = function () { return (document.querySelector("[name=csrfmiddlewaretoken]") || {}).value || (document.cookie.match(/csrftoken=([^;]+)/) || [])[1] || ""; };
  function poster(url, corps) {
    return fetch(url, { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json", "X-CSRFToken": jeton() }, body: JSON.stringify(corps || {}) })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { if (!r.ok || !j.ok) throw new Error(j.erreur || "L'action n'a pas abouti."); return j; }); });
  }
  function fermerMenus() { document.body.click(); }
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-partager], [data-dupliquer-doc], [data-supprimer-doc], [data-lire-notifs]");
    if (!b) return;
    if (b.hasAttribute("data-partager")) {
      fermerMenus();
      poster(b.dataset.partager).then(function (j) {
        var copier = navigator.clipboard ? navigator.clipboard.writeText(j.url) : Promise.reject();
        copier.then(function () { dire(j.message); }, function () { prompt("Copiez ce lien de partage :", j.url); });
      }).catch(function (err) { dire(err.message); });
    } else if (b.hasAttribute("data-dupliquer-doc")) {
      if (!b.dataset.dupliquerDoc || b.dataset.dupliquerDoc === "#") return;
      fermerMenus(); dire("Copie en cours…");
      poster(b.dataset.dupliquerDoc).then(function (j) { location.href = j.url; }).catch(function (err) { dire(err.message); });
    } else if (b.hasAttribute("data-supprimer-doc")) {
      if (!b.dataset.supprimerDoc || b.dataset.supprimerDoc === "#") return;
      fermerMenus();
      if (!confirm("Supprimer définitivement « " + b.dataset.titre + " » ? Cette action ne peut pas être annulée.")) return;
      var carte = b.closest("li");
      poster(b.dataset.supprimerDoc).then(function (j) {
        if (carte) { carte.style.transition = "opacity .25s, transform .25s"; carte.style.opacity = "0"; carte.style.transform = "scale(.96)"; setTimeout(function () { carte.remove(); }, 260); }
        dire(j.message || "Document supprimé");
      }).catch(function (err) { dire(err.message); });
    } else if (b.hasAttribute("data-lire-notifs")) {
      poster(b.dataset.lireNotifs).then(function () {
        document.querySelectorAll('[data-ouvre="menu-notifs"] .si-existant').forEach(function (p) { p.remove(); });
        document.querySelectorAll("#menu-notifs li span[style*='background']").forEach(function (p) { p.removeAttribute("style"); });
      }).catch(function () {});
    }
  }, true);   // phase de capture : les menus arrêtent la propagation des clics
})();
