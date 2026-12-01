/* =============================================================================
   Rubriques du parcours (page Profil) : ajouter, modifier, supprimer
   Tout élément portant l'un de ces attributs ouvre le tiroir :
     data-rubrique-ajouter="experience"                 formulaire vide
     data-rubrique-modifier="experience" data-id="12"   formulaire rempli
     data-rubrique-liste="competence"                   liste complète
   Après un enregistrement, les sections #parcours et #rubriques sont rechargées
   depuis le serveur : l'affichage reste celui des templates.
   ============================================================================= */
(function () {
  "use strict";
  var tiroir = document.getElementById("tiroir-rubrique");
  if (!tiroir) return;
  var contenu = tiroir.querySelector(".rb-contenu");
  var base = tiroir.dataset.urlBase.replace(/experience\/?$/, "");
  var toast = document.querySelector(".rb-toast"), minuterie, modifie = false, dernierDeclencheur = null;

  function url(type, suite) { return base + type + "/" + (suite || ""); }

  /* ---------- Ouverture et chargement ---------- */
  function ouvrir() {
    if (!tiroir.open) {
      if (typeof tiroir.showModal === "function") tiroir.showModal(); else tiroir.setAttribute("open", "");
    }
  }

  function charger(adresse) {
    ouvrir();
    modifie = false;
    contenu.innerHTML = '<p class="rb-attente"><span><i></i>Chargement…</span></p>';
    return fetch(adresse, { credentials: "same-origin", headers: { "X-Requested-With": "XMLHttpRequest" } })
      .then(function (r) { if (!r.ok) throw new Error(); return r.text(); })
      .then(afficher)
      .catch(function () {
        contenu.innerHTML = '<div class="rb-form"><div class="rb-corps"><p class="rb-erreur-generale">La page n\'a pas pu être chargée. Vérifiez votre connexion et réessayez.</p></div>'
          + '<footer class="rb-pied"><button type="button" class="rb-annuler" data-rb-fermer>Fermer</button></footer></div>';
      });
  }

  function afficher(html) {
    contenu.innerHTML = html;
    var form = contenu.querySelector("form.rb-form");
    if (form) brancher(form);
    var cible = contenu.querySelector(".rb-invalide input, .rb-invalide select, .rb-invalide textarea")
      || contenu.querySelector(".rb-corps input:not([type=hidden]), .rb-corps select, .rb-corps textarea, .rb-element");
    if (cible) setTimeout(function () { cible.focus(); }, 40);
  }

  /* ---------- Formulaire ---------- */
  function brancher(form) {
    var grille = form.querySelector(".rb-grille");
    var enCours = form.querySelector('[name="en_cours"]');
    function majEnCours() { if (grille && enCours) grille.classList.toggle("rb-en-cours", enCours.checked); }
    if (enCours) { enCours.addEventListener("change", majEnCours); majEnCours(); }

    form.addEventListener("input", function () { modifie = true; });
    form.addEventListener("change", function () { modifie = true; });

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var bouton = form.querySelector(".rb-enregistrer");
      bouton.disabled = true;
      bouton.textContent = "Enregistrement…";
      fetch(form.action, {
        method: "POST", credentials: "same-origin", body: new FormData(form),
        headers: { "X-Requested-With": "XMLHttpRequest" }
      }).then(function (r) {
        var type = r.headers.get("Content-Type") || "";
        if (type.indexOf("application/json") > -1) return r.json().then(function (j) { return { json: j }; });
        return r.text().then(function (t) { return { html: t, status: r.status }; });
      }).then(function (rep) {
        if (rep.json && rep.json.ok) {
          modifie = false;
          fermer(true);
          annoncer(rep.json.message);
          rafraichir(form.dataset.type, rep.json.id);
        } else if (rep.html && rep.status === 400) {
          afficher(rep.html);                            // le formulaire revient avec les erreurs
          modifie = true;
        } else throw new Error();
      }).catch(function () {
        bouton.disabled = false;
        bouton.textContent = "Réessayer";
        annoncer("L'enregistrement a échoué. Vérifiez votre connexion.");
      });
    });

    var supprimer = form.querySelector("[data-rb-supprimer]");
    if (supprimer) supprimer.addEventListener("click", function () {
      if (!supprimer.classList.contains("rb-confirmer")) {      // premier clic : demander confirmation
        supprimer.classList.add("rb-confirmer");
        supprimer.textContent = "Confirmer la suppression";
        setTimeout(function () {
          if (supprimer.isConnected) { supprimer.classList.remove("rb-confirmer"); supprimer.textContent = "Supprimer"; }
        }, 4000);
        return;
      }
      supprimer.disabled = true;
      var donnees = new FormData();
      donnees.append("csrfmiddlewaretoken", form.querySelector("[name=csrfmiddlewaretoken]").value);
      fetch(supprimer.dataset.rbSupprimer, { method: "POST", credentials: "same-origin", body: donnees })
        .then(function (r) { return r.json(); })
        .then(function (j) {
          if (!j.ok) throw new Error();
          modifie = false;
          fermer(true);
          annoncer(j.message);
          rafraichir(form.dataset.type);
        }).catch(function () { supprimer.disabled = false; annoncer("La suppression a échoué. Réessayez."); });
    });
  }

  /* ---------- Fermeture ---------- */
  function fermer(force) {
    if (!force && modifie && !confirm("Fermer sans enregistrer vos modifications ?")) return false;
    modifie = false;
    if (tiroir.open) tiroir.close();
    if (dernierDeclencheur && dernierDeclencheur.isConnected) dernierDeclencheur.focus({ preventScroll: true });
    return true;
  }
  tiroir.addEventListener("cancel", function (e) { e.preventDefault(); fermer(false); });   // Échap
  tiroir.addEventListener("click", function (e) {
    if (e.target === tiroir) fermer(false);                                                  // clic sur le fond
    if (e.target.closest("[data-rb-fermer]")) fermer(false);
  });

  /* ---------- Mise à jour de la page ---------- */
  function rafraichir(type, id) {
    fetch(location.pathname + location.search, { credentials: "same-origin" })
      .then(function (r) { return r.text(); })
      .then(function (html) {
        var doc = new DOMParser().parseFromString(html, "text/html");
        ["parcours", "rubriques"].forEach(function (cle) {
          var neuf = doc.getElementById(cle), ancien = document.getElementById(cle);
          if (neuf && ancien) ancien.innerHTML = neuf.innerHTML;   // même élément : la navigation du profil continue de le suivre
        });
        if (id) {
          var el = document.querySelector('[data-rubrique-modifier="' + type + '"][data-id="' + id + '"]');
          if (el) { el.classList.add("rb-maj"); el.scrollIntoView({ block: "nearest", behavior: "smooth" }); }
        }
        document.dispatchEvent(new CustomEvent("profil:parcours-maj", { detail: { type: type, id: id } }));
      });
  }

  function annoncer(texte) {
    if (!toast || !texte) return;
    toast.querySelector("span").textContent = texte;
    toast.classList.add("visible");
    clearTimeout(minuterie);
    minuterie = setTimeout(function () { toast.classList.remove("visible"); }, 2800);
  }

  /* ---------- Déclencheurs (délégation : marche aussi après rafraîchissement) ---------- */
  function declencher(el) {
    if (el.dataset.rubriqueAjouter) return charger(url(el.dataset.rubriqueAjouter, "nouveau/"));
    if (el.dataset.rubriqueModifier) return charger(url(el.dataset.rubriqueModifier, el.dataset.id + "/"));
    if (el.dataset.rubriqueListe) return charger(url(el.dataset.rubriqueListe));
  }

  document.addEventListener("click", function (e) {
    var el = e.target.closest("[data-rubrique-ajouter], [data-rubrique-modifier], [data-rubrique-liste]");
    if (!el) return;
    e.preventDefault();
    if (tiroir.open && !tiroir.contains(el) && !fermer(false)) return;
    if (tiroir.contains(el) && modifie && !confirm("Quitter ce formulaire sans enregistrer ?")) return;
    if (!tiroir.contains(el)) dernierDeclencheur = el;
    declencher(el);
  });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Enter" && e.key !== " ") return;
    var el = e.target.closest && e.target.closest("[data-rubrique-modifier]:not(button):not(a)");
    if (!el || el !== e.target) return;
    e.preventDefault();
    dernierDeclencheur = el;
    declencher(el);
  });
})();
