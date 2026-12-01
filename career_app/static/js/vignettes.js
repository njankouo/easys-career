/* =============================================================================
   Vignettes des modèles de CV
   Tout élément [data-vignette="<url>"] reçoit le vrai rendu du modèle dans une
   iframe réduite à sa largeur. Chargement paresseux (quand la carte approche
   de l'écran). Utilisé dans le studio (équipe) et dans l'éditeur (utilisateur) :
   les deux affichent donc exactement le même rendu.

   window.ECVignettes.contenu  : paramètres ajoutés à l'URL (ex. "cv=12" ou "niveau=senior")
   window.ECVignettes.recharger(contenu) : change le contenu de toutes les vignettes
   window.ECVignettes.charger(el)        : (re)charge une vignette précise
   ============================================================================= */
(function () {
  "use strict";
  var LARGEUR_PAGE = 794;   // 210 mm à 96 ppp

  var redim = new ResizeObserver(function (entrees) {
    entrees.forEach(function (e) {
      if (e.contentRect.width) e.target.style.setProperty("--k", (e.contentRect.width / LARGEUR_PAGE).toFixed(4));
    });
  });

  var visible = "IntersectionObserver" in window ? new IntersectionObserver(function (entrees) {
    entrees.forEach(function (e) {
      if (e.isIntersecting) { visible.unobserve(e.target); charger(e.target); }
    });
  }, { rootMargin: "400px" }) : null;

  function url(el) {
    var base = el.dataset.vignette, c = window.ECVignettes.contenu;
    return c ? base + (base.indexOf("?") > -1 ? "&" : "?") + c : base;
  }

  function charger(el) {
    var cadre = el.querySelector(":scope > iframe.vg-cadre");
    if (!cadre) {
      cadre = document.createElement("iframe");
      cadre.className = "vg-cadre";
      cadre.tabIndex = -1;
      cadre.title = "";
      cadre.setAttribute("aria-hidden", "true");
      cadre.setAttribute("scrolling", "no");
      el.appendChild(cadre);
    }
    var cible = url(el);
    if (cadre.dataset.src === cible) return;
    cadre.dataset.src = cible;
    el.classList.remove("pret");
    el.classList.add("charge");
    cadre.onload = function () { el.classList.remove("charge"); el.classList.add("pret"); };
    cadre.src = cible;
  }

  function brancher(racine) {
    (racine || document).querySelectorAll("[data-vignette]").forEach(function (el) {
      if (el.hasAttribute("data-vg-ok")) return;
      el.setAttribute("data-vg-ok", "");
      el.classList.add("vg");
      redim.observe(el);
      if (visible) visible.observe(el); else charger(el);
    });
  }

  window.ECVignettes = {
    contenu: "",
    brancher: brancher,
    charger: charger,
    recharger: function (contenu) {
      this.contenu = contenu;
      document.querySelectorAll("[data-vg-ok]").forEach(function (el) {
        if (el.querySelector(":scope > iframe.vg-cadre")) charger(el);   // les autres se chargeront en arrivant à l'écran
      });
    }
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function () { brancher(); });
  else brancher();
})();
