/* ==========================================================================
   editeur-cv.js — éditeur de CV (cv/editeur-cv.html)
   Chaque modification est enregistrée automatiquement (POST JSON sur data-enregistrer),
   puis l'aperçu (iframe sur data-apercu) est rechargé à la même position.
   ========================================================================== */
(function () {
  "use strict";

  const racine = document.getElementById("editeur");
  if (!racine) return;
  const $ = (sel, r = document) => r.querySelector(sel);
  const $$ = (sel, r = document) => [...r.querySelectorAll(sel)];
  const reduit = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const csrf = $("input[name=csrfmiddlewaretoken]", racine)?.value || "";

  /* ---------- 1. Lire l'état complet de l'éditeur ---------- */
  function lireReglages() {
    const r = {};
    $$("[data-reglage]", racine).forEach((el) => {
      const cle = el.dataset.reglage;
      if (el.type === "radio") { if (el.checked) r[cle] = el.value; }
      else if (el.type === "checkbox") r[cle] = el.checked;
      else r[cle] = el.value;
    });
    return r;
  }

  function lireEtat() {
    return {
      reglages: lireReglages(),
      sections: $$("#ed-sections > li").map((li) => ({
        id: +li.dataset.id,
        visible: li.dataset.visible === "1",
        titre: $("[data-champ=titre]", li).value.trim(),
      })),
      experiences: $$("#ed-experiences > li[data-id]").map((li) => ({
        id: +li.dataset.id,
        dans_cv: $(".ed-case", li).checked,
        poste: $("[data-champ=poste]", li).value.trim(),
        missions: $("[data-champ=missions]", li).value.trim(),
      })),
      formations: idsCoches("formations"),
      competences: idsCoches("competences"),
      certifications: idsCoches("certifications"),
    };
  }
  const idsCoches = (nom) => $$(`[data-liste="${nom}"] input:checked`, racine).map((i) => +i.value);

  /* ---------- 2. Enregistrement automatique ---------- */
  const etat = $("#ed-etat"), etatTexte = $("#ed-etat-texte");
  let minuterie = null, enVol = false, aRefaire = false;

  function afficherEtat(type, texte) { etat.dataset.etat = type; etatTexte.textContent = texte; }

  function programmer(delai = 650) {
    afficherEtat("attente", "Modifications en cours…");
    clearTimeout(minuterie);
    minuterie = setTimeout(enregistrer, delai);
  }

  async function enregistrer() {
    if (enVol) { aRefaire = true; return; }   // une seule requête à la fois, la dernière gagne
    enVol = true;
    afficherEtat("attente", "Enregistrement…");
    try {
      const r = await fetch(racine.dataset.enregistrer, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrf, "X-Requested-With": "fetch" },
        body: JSON.stringify(lireEtat()),
      });
      const rep = await r.json().catch(() => ({ ok: false }));
      if (rep.ok) {
        afficherEtat("ok", `Enregistré à ${rep.modifie.replace(":", " h ")}`);
        rechargerApercu();
      } else {
        const premier = rep.champs ? Object.values(rep.champs)[0] : rep.erreur;
        afficherEtat("erreur", premier || "Non enregistré. Vérifiez vos réglages.");
      }
    } catch (e) {
      afficherEtat("erreur", "Hors ligne : vos modifications seront enregistrées au retour du réseau.");
      addEventListener("online", () => programmer(0), { once: true });
    }
    enVol = false;
    if (aRefaire) { aRefaire = false; enregistrer(); }
  }

  // Ne pas perdre une modification si l'on quitte la page juste après
  addEventListener("beforeunload", (e) => {
    if (etat.dataset.etat === "attente") { e.preventDefault(); e.returnValue = ""; }
  });

  /* ---------- 3. Aperçu : page A4 mise à l'échelle ---------- */
  const iframe = $("#ed-iframe"), cadre = $("#ed-cadre"), enveloppe = $("#ed-enveloppe"), zone = $("#ed-scene-zone");
  const LARGEUR_PX = { a4: 794, lettre: 816 };   // 210 mm et 8,5 pouces à 96 ppp
  const HAUTEUR_PAGE_PX = { a4: 1123, lettre: 1056 };
  let zoom = null; // null = ajusté à la largeur

  function formatPage() { return lireReglages().taille_page || racine.dataset.format || "a4"; }

  function mettreAEchelle() {
    const largeur = LARGEUR_PX[formatPage()] || 794;
    const doc = iframe.contentDocument;
    const hauteur = doc ? Math.max(doc.documentElement.scrollHeight, HAUTEUR_PAGE_PX[formatPage()]) : HAUTEUR_PAGE_PX.a4;
    iframe.style.width = largeur + "px";
    iframe.style.height = hauteur + "px";
    const ajuste = Math.min(1, (zone.clientWidth - 2) / largeur);
    const echelle = zoom ?? ajuste;
    cadre.style.transform = `scale(${echelle})`;
    enveloppe.style.width = largeur * echelle + "px";
    enveloppe.style.height = hauteur * echelle + "px";
    $("#ed-zoom-valeur").textContent = Math.round(echelle * 100) + " %";
    const pages = Math.ceil((hauteur - 4) / HAUTEUR_PAGE_PX[formatPage()]);
    $("#ed-pages").textContent = `· ${pages} page${pages > 1 ? "s" : ""}${pages > 1 ? " (la densité « Compacte » peut aider)" : ""}`;
  }

  function rechargerApercu() {
    const defilement = zone.scrollTop;
    cadre.classList.add("charge");
    iframe.addEventListener("load", () => {
      mettreAEchelle();
      zone.scrollTop = defilement;
      cadre.classList.remove("charge");
    }, { once: true });
    iframe.contentWindow.location.replace(racine.dataset.apercu + "?t=" + Date.now());
  }

  iframe.addEventListener("load", mettreAEchelle);
  addEventListener("resize", mettreAEchelle);
  $("#ed-zoom-plus").addEventListener("click", () => { zoom = Math.min(1.5, (zoom ?? currentScale()) + 0.1); mettreAEchelle(); });
  $("#ed-zoom-moins").addEventListener("click", () => { zoom = Math.max(0.3, (zoom ?? currentScale()) - 0.1); mettreAEchelle(); });
  $("#ed-zoom-ajuster").addEventListener("click", () => { zoom = null; mettreAEchelle(); });
  function currentScale() { return parseFloat(cadre.style.transform.replace(/[^\d.]/g, "")) || 1; }

  // PDF : produit par le serveur avec WeasyPrint (même rendu que l'aperçu), puis téléchargé
  const attendre = (ms) => new Promise((ok) => setTimeout(ok, ms));
  $("#ed-pdf").addEventListener("click", async () => {
    const bouton = $("#ed-pdf");
    if (bouton.disabled) return;
    const libelle = bouton.innerHTML;
    bouton.disabled = true;
    bouton.innerHTML = '<svg class="h-4 w-4 tourne" viewBox="0 0 24 24" fill="none" aria-hidden="true" style="animation:tourne .8s linear infinite"><circle cx="12" cy="12" r="9" stroke="currentColor" stroke-opacity=".3" stroke-width="2.5"/><path d="M21 12a9 9 0 0 0-9-9" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/></svg>Préparation du PDF…';
    try {
      // Les dernières modifications d'abord : le PDF doit être celui que l'on voit
      if (etat.dataset.etat === "attente") { clearTimeout(minuterie); await enregistrer(); }
      for (let i = 0; i < 40 && enVol; i++) await attendre(150);
      const r = await fetch(racine.dataset.pdf, { credentials: "same-origin" });
      if (!r.ok) throw new Error(await r.text());
      const nom = (/filename="([^"]+)"/.exec(r.headers.get("Content-Disposition") || "") || [])[1] || "CV.pdf";
      const lien = document.createElement("a");
      lien.href = URL.createObjectURL(await r.blob());
      lien.download = nom;
      document.body.appendChild(lien);
      lien.click();
      setTimeout(() => { URL.revokeObjectURL(lien.href); lien.remove(); }, 4000);
      afficherEtat("ok", "PDF téléchargé : " + nom);
    } catch (e) {
      afficherEtat("erreur", "Le PDF n'a pas pu être créé. Réessayez dans un instant.");
    }
    bouton.disabled = false;
    bouton.innerHTML = libelle;
  });

  /* ---------- 4. Onglets et vue téléphone ---------- */
  const onglets = $$("[role=tab]", racine);
  function choisirOnglet(o) {
    onglets.forEach((x) => {
      const actif = x === o;
      x.setAttribute("aria-selected", String(actif));
      $("#" + x.getAttribute("aria-controls")).hidden = !actif;
    });
  }
  onglets.forEach((o) => o.addEventListener("click", () => choisirOnglet(o)));
  $$("input[name=ed-vue]").forEach((r) => r.addEventListener("change", () => {
    racine.dataset.vue = r.value;
    if (r.value === "apercu") requestAnimationFrame(mettreAEchelle);
  }));

  /* ---------- 5. Listes déplaçables (sections, expériences) ---------- */
  function rendreTriable(liste) {
    let glisse = null;
    liste.addEventListener("dragstart", (e) => {
      const poignee = e.target.closest(".ed-poignee");
      if (!poignee) return;
      glisse = poignee.closest("li");
      glisse.querySelector(".ed-ligne")?.classList.add("glisse");
      glisse.classList.add("glisse");
      e.dataTransfer.effectAllowed = "move";
      e.dataTransfer.setDragImage(glisse, 20, 20);
    });
    liste.addEventListener("dragover", (e) => {
      if (!glisse) return;
      e.preventDefault();
      let cible = e.target.closest("li");
      while (cible && cible.parentElement !== liste) cible = cible.parentElement.closest("li");
      if (!cible || cible === glisse) return;
      const r = cible.getBoundingClientRect();
      liste.insertBefore(glisse, e.clientY < r.top + r.height / 2 ? cible : cible.nextSibling);
    });
    liste.addEventListener("dragend", () => {
      if (!glisse) return;
      glisse.classList.remove("glisse");
      glisse.querySelector(".ed-ligne")?.classList.remove("glisse");
      glisse = null;
      programmer(200);
    });
  }
  rendreTriable($("#ed-sections"));
  rendreTriable($("#ed-experiences"));

  // Bouton « monter » (clavier et tactile)
  $("#ed-sections").addEventListener("click", (e) => {
    const b = e.target.closest(".ed-monter");
    if (!b) return;
    const li = b.closest("li"), avant = li.previousElementSibling;
    if (avant) { li.parentNode.insertBefore(li, avant); b.focus(); programmer(200); }
  });

  // Œil : afficher / masquer une section
  $("#ed-sections").addEventListener("click", (e) => {
    const b = e.target.closest(".ed-oeil");
    if (!b) return;
    const li = b.closest("li"), visible = li.dataset.visible !== "1";
    li.dataset.visible = visible ? "1" : "0";
    li.classList.toggle("ed-masquee", !visible);
    b.setAttribute("aria-pressed", String(visible));
    programmer(200);
  });

  /* ---------- 6. Expériences : sélection et réécriture ---------- */
  function majNbExperiences() {
    const toutes = $$("#ed-experiences .ed-case"), cochees = toutes.filter((c) => c.checked).length;
    const n = $("#ed-nb-exp");
    if (n) n.textContent = toutes.length ? `${cochees} sur ${toutes.length}` : "0";
  }
  $("#ed-experiences").addEventListener("click", (e) => {
    const b = e.target.closest(".ed-ouvrir");
    if (!b) return;
    const zoneAdapter = b.closest("li").querySelector(".ed-adapter");
    zoneAdapter.hidden = !zoneAdapter.hidden;
    b.setAttribute("aria-expanded", String(!zoneAdapter.hidden));
    if (!zoneAdapter.hidden) zoneAdapter.querySelector("input").focus();
  });
  $("#ed-experiences").addEventListener("input", (e) => {
    const li = e.target.closest("li[data-id]");
    if (!li || !e.target.dataset.champ) return;
    const adaptee = !!($("[data-champ=poste]", li).value.trim() || $("[data-champ=missions]", li).value.trim());
    const b = $(".ed-ouvrir", li);
    b.textContent = adaptee ? "Adaptée" : "Adapter";
    b.classList.toggle("text-ok", adaptee);
    b.classList.toggle("text-gris", !adaptee);
  });

  /* ---------- 7. Style : modèle, couleurs, taille ---------- */
  $("#ed-modeles")?.addEventListener("click", (e) => {
    const b = e.target.closest("[data-modele]");
    if (!b) return;
    $$("[data-modele]", racine).forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    $("[data-reglage=modele]", racine).value = b.dataset.modele;
    // Photo possible ou non selon le modèle
    const photo = $("[data-reglage=afficher_photo]", racine), photoOk = b.dataset.photo === "1";
    photo.disabled = !photoOk;
    if (!photoOk) photo.checked = false;
    $("#ed-photo-aide").classList.toggle("hidden", photoOk);
    programmer(100);
  });

  $$("[data-couleurs]", racine).forEach((groupe) => {
    const champ = $(`[data-reglage="${groupe.dataset.couleurs}"]`, racine);
    const choisir = (valeur) => {
      champ.value = valeur;
      $$(".ed-pastille", groupe).forEach((p) => p.setAttribute("aria-pressed", String(!!valeur && p.dataset.valeur.toLowerCase() === valeur.toLowerCase())));
      programmer(250);
    };
    groupe.addEventListener("click", (e) => {
      const b = e.target.closest(".ed-pastille, .ed-defaut");
      if (b) choisir(b.dataset.valeur);
    });
    $("input[type=color]", groupe).addEventListener("input", (e) => choisir(e.target.value));
    // État initial des pastilles
    $$(".ed-pastille", groupe).forEach((p) => p.setAttribute("aria-pressed", String(!!champ.value && p.dataset.valeur.toLowerCase() === champ.value.toLowerCase())));
  });

  const glissiere = $("[data-reglage=taille_texte]", racine);
  const majTaille = () => { $("#ed-taille-valeur").textContent = String(glissiere.value).replace(".", ",") + " pt"; };
  glissiere.addEventListener("input", majTaille);
  majTaille();

  /* ---------- 8. Résumé : compteur ---------- */
  const resume = $("[data-reglage=resume_affiche]", racine);
  const majCompte = () => { $("#ed-compte-resume").textContent = resume.value.trim().length; };
  resume.addEventListener("input", majCompte);
  majCompte();

  /* ---------- 9. Toute saisie déclenche l'enregistrement ---------- */
  const reglagesPanneaux = $(".ed-volet-reglages", racine);
  reglagesPanneaux.addEventListener("input", (e) => {
    if (e.target.type === "color" || e.target.name === "ed-vue") return;   // déjà traité
    if (e.target.matches("input[type=checkbox], input[type=radio], select, input[type=range]")) return;   // voir « change »
    programmer(800);   // texte : on attend la fin de la frappe
  });
  reglagesPanneaux.addEventListener("change", (e) => {
    if (e.target.name === "ed-vue" || e.target.type === "color") return;
    if (e.target.classList.contains("ed-case")) majNbExperiences();
    if (e.target.matches("input[type=checkbox], input[type=radio], select, input[type=range]")) programmer(150);
  });
  // Nom du CV et langue sont dans la barre d'outils
  $("#ed-titre-interne").addEventListener("input", () => programmer(900));
  $("[data-reglage=langue]", racine).addEventListener("change", () => programmer(100));

  majNbExperiences();
})();
