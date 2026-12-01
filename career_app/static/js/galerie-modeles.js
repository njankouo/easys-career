/* =============================================================================
   Galerie des modèles de CV (éditeur utilisateur)
   1. Contenu des vignettes (mon CV / exemple)
   2. Filtres, recherche, tri
   3. Ouverture / fermeture
   4. Choisir un modèle (réutilise le bouton .ed-modele existant de l'éditeur)
   5. Aperçu en grand (précédent / suivant, flèches du clavier)
   ============================================================================= */
(function () {
  "use strict";
  var dlg = document.getElementById("ed-galerie");
  if (!dlg) return;

  var $ = function (s, r) { return (r || dlg).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || dlg).querySelectorAll(s)); };
  var memo = {
    lire: function (c) { try { return localStorage.getItem(c); } catch (e) { return null; } },
    ecrire: function (c, v) { try { localStorage.setItem(c, v); } catch (e) {} }
  };
  var cartes = $$(".ga-carte"), grille = $(".ga-grille"), vide = $(".ga-vide"), apercu = $(".ga-apercu");
  var etat = { filtre: "tous", texte: "", tri: "ordre", courant: null };

  /* ---------- 1. Contenu des vignettes ---------- */
  function parametres(mode, frais) {
    if (mode === "cv") return "cv=" + dlg.dataset.cv + (frais ? "&v=" + Date.now() : "");
    return "niveau=" + (selNiveau ? selNiveau.value : "confirme");
  }
  var selNiveau = $("#ga-niveau");
  var mode = memo.lire("ec-galerie-contenu") || (dlg.dataset.cvRempli === "1" ? "cv" : "exemple");
  var niveauMemo = memo.lire("ec-galerie-niveau");
  if (selNiveau && niveauMemo) selNiveau.value = niveauMemo;
  if (selNiveau) selNiveau.hidden = mode !== "exemple";
  if (window.ECVignettes) window.ECVignettes.contenu = parametres(mode, false);
  if (selNiveau) selNiveau.addEventListener("change", function () {
    memo.ecrire("ec-galerie-niveau", selNiveau.value);
    if (window.ECVignettes) window.ECVignettes.recharger(parametres(mode, false));
    if (!apercu.hidden && etat.courant) montrerApercu(etat.courant);
  });
  $$("input[name=ga-contenu]").forEach(function (r) {
    r.checked = r.value === mode;
    r.addEventListener("change", function () {
      mode = r.value;
      memo.ecrire("ec-galerie-contenu", mode);
      if (selNiveau) selNiveau.hidden = mode !== "exemple";
      if (window.ECVignettes) window.ECVignettes.recharger(parametres(mode, true));
      if (!apercu.hidden && etat.courant) montrerApercu(etat.courant);
    });
  });

  /* ---------- 2. Filtres, recherche, tri ---------- */
  function sansAccents(t) { return t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase(); }
  cartes.forEach(function (c) { c._texte = sansAccents(c.dataset.nom); c._mots = c.dataset.filtres.split(" "); });

  $$(".ga-filtre").forEach(function (b) {
    var f = b.dataset.filtre;
    var n = f === "tous" ? cartes.length : cartes.filter(function (c) { return c._mots.indexOf(f) > -1; }).length;
    $(".ga-nb", b).textContent = n;
    if (!n) b.setAttribute("data-vide", "");
    b.addEventListener("click", function () { etat.filtre = f; appliquer(); });
  });
  $("#ga-recherche").addEventListener("input", function (e) { etat.texte = sansAccents(e.target.value.trim()); appliquer(); });
  $("#ga-tri").addEventListener("change", function (e) { etat.tri = e.target.value; appliquer(); });
  $("[data-retirer-filtres]").addEventListener("click", function () {
    etat.filtre = "tous"; etat.texte = ""; $("#ga-recherche").value = ""; appliquer();
  });

  function visibles() { return cartes.filter(function (c) { return !c.hidden; }); }

  function appliquer() {
    $$(".ga-filtre").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.filtre === etat.filtre)); });
    var n = 0;
    cartes.forEach(function (c) {
      var ok = (etat.filtre === "tous" || c._mots.indexOf(etat.filtre) > -1) && (!etat.texte || c._texte.indexOf(etat.texte) > -1);
      c.hidden = !ok;
      if (ok) n++;
    });
    var tries = cartes.slice().sort(function (a, b) {
      if (etat.tri === "ats") return b.dataset.ats - a.dataset.ats || a.dataset.ordre - b.dataset.ordre;
      if (etat.tri === "nom") return $(".ga-nom", a).textContent.localeCompare($(".ga-nom", b).textContent, "fr");
      return a.dataset.ordre - b.dataset.ordre;
    });
    tries.forEach(function (c) { grille.appendChild(c); });
    vide.hidden = n > 0;
    $("#ga-compte").textContent = n;
  }

  /* ---------- 3. Ouverture / fermeture ---------- */
  function modeleActuel() { var c = document.querySelector("[data-reglage=modele]"); return c ? c.value : ""; }
  function marquerActuel() {
    var pk = modeleActuel();
    cartes.forEach(function (c) { c.toggleAttribute("data-actuel", c.dataset.pk === pk); });
  }

  function ouvrir() {
    marquerActuel();
    fermerApercu();
    if (mode === "cv" && window.ECVignettes) window.ECVignettes.recharger(parametres("cv", true));   // contenu à jour
    if (typeof dlg.showModal === "function") dlg.showModal(); else dlg.setAttribute("open", "");
    var actuelle = $(".ga-carte[data-actuel]");
    if (actuelle) actuelle.scrollIntoView({ block: "center" });
    setTimeout(function () { $("#ga-recherche").focus({ preventScroll: true }); }, 60);
  }
  function fermer() { if (dlg.open) dlg.close(); }

  document.addEventListener("click", function (e) {
    if (e.target.closest("[data-ouvre-galerie]")) { e.preventDefault(); ouvrir(); }
  });
  $("[data-ferme-galerie]").addEventListener("click", fermer);
  dlg.addEventListener("click", function (e) { if (e.target === dlg) fermer(); });   // clic sur le fond
  dlg.addEventListener("cancel", function (e) {                                       // Échap : d'abord la feuille, puis l'aperçu
    if (!choix.hidden) { e.preventDefault(); fermerChoix(); }
    else if (!apercu.hidden) { e.preventDefault(); fermerApercu(); }
  });

  /* ---------- 4. Choisir un modèle ---------- */
  var toast = document.querySelector(".ga-toast"), minuterie;
  function annoncer(texte) {
    if (!toast) return;
    toast.querySelector("span").textContent = texte;
    toast.classList.add("visible");
    clearTimeout(minuterie);
    minuterie = setTimeout(function () { toast.classList.remove("visible"); }, 2600);
  }

  function appliquerModele(carte) {
    var pk = carte.dataset.pk;
    var bouton = document.querySelector('#ed-modeles [data-modele="' + pk + '"]');
    if (bouton) {
      bouton.click();                         // même traitement qu'un clic dans la liste de l'éditeur
      bouton.scrollIntoView({ block: "nearest" });
    } else {
      var champ = document.querySelector("[data-reglage=modele]");
      if (champ) { champ.value = pk; champ.dispatchEvent(new Event("change", { bubbles: true })); }
    }
    marquerActuel();
    fermer();
    annoncer("Modèle « " + $(".ga-nom", carte).textContent.trim() + " » appliqué à votre CV");
  }

  /* ---------- 4 bis. Garder son contenu ou partir de l'exemple ---------- */
  var choix = $(".ga-choix"), carteChoisie = null;

  function utiliser(carte) {
    carteChoisie = carte;
    $(".ga-choix-nom", choix).textContent = "« " + $(".ga-nom", carte).textContent.trim() + " »";
    var defaut = dlg.dataset.cvRempli === "1" ? "mien" : "exemple";
    $$("input[name=ga-depart]", choix).forEach(function (r) { r.checked = r.value === defaut; });
    var niv = selNiveau ? selNiveau.value : "confirme";
    $$("input[name=ga-depart-niveau]", choix).forEach(function (r) { r.checked = r.value === niv; });
    $(".ga-choix-erreur", choix).hidden = true;
    choix.hidden = false;
    var coche = $("input[name=ga-depart]:checked", choix);
    if (coche) coche.focus({ preventScroll: true });
  }
  function fermerChoix() { choix.hidden = true; carteChoisie = null; }

  $$(".ga-option", choix).forEach(function (opt) {
    opt.addEventListener("click", function (e) {
      if (e.target.closest(".ga-choix-niveaux")) { $("input[name=ga-depart]", opt).checked = true; return; }
      $("input[name=ga-depart]", opt).checked = true;
    });
  });
  choix.addEventListener("click", function (e) { if (e.target === choix) fermerChoix(); });
  $("[data-choix-annuler]", choix).addEventListener("click", fermerChoix);

  function attendreEnregistrement() {          // l'éditeur enregistre en différé : on attend qu'il ait fini
    return new Promise(function (ok) {
      var debut = Date.now();
      (function verifier() {
        var e = document.getElementById("ed-etat");
        if (!e || e.dataset.etat === "ok" || Date.now() - debut > 4000) ok(); else setTimeout(verifier, 150);
      })();
    });
  }

  $("[data-choix-valider]", choix).addEventListener("click", function () {
    var carte = carteChoisie, depart = ($("input[name=ga-depart]:checked", choix) || {}).value;
    if (!carte) return;
    if (depart !== "exemple") { fermerChoix(); appliquerModele(carte); return; }
    var bouton = this, erreur = $(".ga-choix-erreur", choix);
    var niv = ($("input[name=ga-depart-niveau]:checked", choix) || {}).value || "confirme";
    var jeton = (document.querySelector("[name=csrfmiddlewaretoken]") || {}).value || "";
    bouton.disabled = true;
    bouton.textContent = "Préparation du CV…";
    attendreEnregistrement().then(function () {
      return fetch(dlg.dataset.urlExemple, {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": jeton },
        body: JSON.stringify({ action: "remplir", modele: +carte.dataset.pk, niveau: niv })
      });
    }).then(function (r) {
      if (!r.ok) throw new Error();
      memo.ecrire("ec-onglet-apres", "contenu");
      location.reload();
    }).catch(function () {
      bouton.disabled = false;
      bouton.textContent = "Appliquer le modèle";
      erreur.textContent = "Le CV n'a pas pu être rempli. Vérifiez votre connexion et réessayez.";
      erreur.hidden = false;
    });
  });

  grille.addEventListener("click", function (e) {
    var carte = e.target.closest(".ga-carte");
    if (!carte) return;
    if (e.target.closest("[data-utiliser]")) utiliser(carte);
    else if (e.target.closest("[data-voir]") || e.target.closest(".ga-page")) montrerApercu(carte);
  });

  /* ---------- 5. Aperçu en grand ---------- */
  var pageApercu = $("[data-vignette-apercu]");

  function montrerApercu(carte) {
    etat.courant = carte;
    var score = +carte.dataset.ats, niveau = $(".ga-score", carte).dataset.niveau;
    $(".ga-a-nom").textContent = $(".ga-nom", carte).textContent;
    $(".ga-a-style").textContent = $(".ga-style", carte).textContent;
    $(".ga-a-premium").hidden = !$(".ga-etiquette", carte);
    var detail = $("template.ga-detail", carte).content;
    $(".ga-a-desc").textContent = (detail.querySelector(".ga-d-desc") || {}).textContent || "";
    var cible = $(".ga-a-points");
    cible.innerHTML = "";
    Array.prototype.forEach.call(detail.querySelector(".ga-d-points").children, function (li) { cible.appendChild(li.cloneNode(true)); });
    $(".ga-a-score").textContent = score;
    $(".ga-a-anneau").dataset.niveau = niveau;
    $(".ga-a-arc").setAttribute("stroke-dasharray", (score * 0.9425).toFixed(1) + " 95");
    $(".ga-a-verdict").textContent = niveau === "bon" ? "Lu sans difficulté. Idéal pour les candidatures en ligne."
      : niveau === "moyen" ? "Lisible, avec quelques points à surveiller." : "Déconseillé pour les candidatures en ligne.";
    $(".ga-a-utiliser").textContent = carte.hasAttribute("data-actuel") ? "Modèle déjà utilisé" : "Utiliser ce modèle";
    $(".ga-a-utiliser").disabled = carte.hasAttribute("data-actuel");
    $(".ga-a-utiliser").style.opacity = carte.hasAttribute("data-actuel") ? ".55" : "";

    // Vrai rendu en grand (même adresse que la vignette de la carte)
    pageApercu.dataset.vignette = $(".ga-page", carte).dataset.vignette;
    pageApercu.querySelectorAll("iframe").forEach(function (f) { f.remove(); });
    pageApercu.removeAttribute("data-vg-ok");
    apercu.hidden = false;
    if (window.ECVignettes) { window.ECVignettes.brancher(apercu); window.ECVignettes.charger(pageApercu); }
    $(".ga-apercu-scene").scrollTop = 0;

    var liste = visibles(), i = liste.indexOf(carte);
    $("[data-precedent]").disabled = i <= 0;
    $("[data-suivant]").disabled = i < 0 || i >= liste.length - 1;
    $("[data-retour]").focus({ preventScroll: true });
  }

  function fermerApercu() {
    if (apercu.hidden) return;
    apercu.hidden = true;
    if (etat.courant) { var b = $("[data-voir]", etat.courant); if (b) b.focus({ preventScroll: true }); }
  }

  function voisin(sens) {
    var liste = visibles(), i = liste.indexOf(etat.courant) + sens;
    if (liste[i]) montrerApercu(liste[i]);
  }

  $("[data-retour]").addEventListener("click", fermerApercu);
  $("[data-precedent]").addEventListener("click", function () { voisin(-1); });
  $("[data-suivant]").addEventListener("click", function () { voisin(1); });
  $(".ga-a-utiliser").addEventListener("click", function () { if (etat.courant) utiliser(etat.courant); });
  dlg.addEventListener("keydown", function (e) {
    if (apercu.hidden || e.target.matches("input, select, textarea")) return;
    if (e.key === "ArrowLeft") { e.preventDefault(); voisin(-1); }
    if (e.key === "ArrowRight") { e.preventDefault(); voisin(1); }
  });

  appliquer();

  // Ouverture directe depuis le tableau de bord (lien « Modèles » : …/cv/editeur/#modeles)
  if (location.hash === "#modeles") {
    history.replaceState(null, "", location.pathname + location.search);
    setTimeout(ouvrir, 250);
  }
})();
