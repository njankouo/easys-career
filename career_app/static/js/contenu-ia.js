/* =============================================================================
   Contenu d'exemple et assistant de rédaction (éditeur de CV)
   1. Outils (requêtes, CSRF)
   2. Contenu d'exemple : bandeau, marquage des éléments, garder / effacer
   3. Assistant : titre, résumé, missions, compétences
   S'appuie sur editeur-cv.js sans le modifier : toute valeur posée dans un champ
   déclenche un évènement « input » ou « change », que l'éditeur enregistre.
   ============================================================================= */
(function () {
  "use strict";
  var config = document.getElementById("ci-config");
  var racine = document.getElementById("editeur");
  if (!config || !racine) return;

  /* ---------- 1. Outils ---------- */
  var $ = function (s, r) { return (r || racine).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || racine).querySelectorAll(s)); };
  var jeton = (racine.querySelector("[name=csrfmiddlewaretoken]") || {}).value || "";

  function envoyer(url, donnees) {
    return fetch(url, {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": jeton },
      body: JSON.stringify(donnees)
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (!r.ok || j.ok === false) throw j.erreur ? new Error(j.erreur) : new Error("Le serveur n'a pas répondu. Réessayez.");
        return j;
      });
    });
  }
  function icone(chemin, taille) {
    return '<svg class="' + (taille || "h-3.5 w-3.5") + '" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24" aria-hidden="true">' + chemin + "</svg>";
  }
  var ICONE_IA = icone('<path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/>');
  var ICONE_X = icone('<path d="M6 6l12 12M18 6 6 18"/>', "h-3 w-3");
  function declencher(champ, type) { champ.dispatchEvent(new Event(type || "input", { bubbles: true })); }

  /* ---------- 2. Contenu d'exemple ---------- */
  var etat = JSON.parse((document.getElementById("ci-etat") || {}).textContent || "{}");
  var bandeau = $("#ci-bandeau"), inspiration = $("#ci-inspiration");
  var niveau = "confirme";

  function majBandeau() {
    var total = etat.total || 0;
    bandeau.hidden = !total;
    inspiration.hidden = !!total;
    if (total) {
      bandeau.querySelector(".text-gris").textContent = total + (total > 1 ? " éléments d'exemple à remplacer" : " élément d'exemple à remplacer")
        + " par les vôtres : modifiez, gardez ou effacez.";
    }
  }

  function contient(type, id) { return (etat[type] || []).indexOf(+id) > -1; }

  function marquer() {
    // Expériences : pastille + Garder / Effacer dans la ligne
    $$("#ed-experiences > li[data-id]").forEach(function (li) {
      var ex = contient("experience", li.dataset.id);
      li.classList.toggle("ci-exemple", ex);
      var zone = li.querySelector(".ci-ex-zone");
      if (ex && !zone) {
        zone = document.createElement("span");
        zone.className = "ci-ex-zone ci-ex-actions mt-1 flex items-center";
        zone.innerHTML = '<span class="ci-ex-pastille">Exemple</span>'
          + '<button type="button" data-ci-garder="experience">Garder</button>'
          + '<button type="button" class="ci-effacer" data-ci-effacer="experience">Effacer</button>';
        (li.querySelector(".ed-exp-texte") || li.querySelector(".ed-ligne")).appendChild(zone);
      } else if (!ex && zone) zone.remove();
    });
    // Formations, compétences, certifications : puce en pointillés + croix
    [["formations", "formation"], ["competences", "competence"], ["certifications", "certification"]].forEach(function (p) {
      $$('[data-liste="' + p[0] + '"] .ed-puce').forEach(function (puce) {
        var caseC = puce.querySelector("input");
        var ex = caseC && contient(p[1], caseC.value);
        puce.classList.toggle("ci-exemple", !!ex);
        var x = puce.querySelector(".ci-puce-x");
        if (ex && !x) {
          x = document.createElement("button");
          x.type = "button";
          x.className = "ci-puce-x";
          x.dataset.ciEffacer = p[1];
          x.setAttribute("aria-label", "Effacer cet exemple");
          x.title = "Effacer cet exemple";
          x.innerHTML = ICONE_X;
          puce.appendChild(x);
        } else if (!ex && x) x.remove();
      });
    });
    // Titre et résumé
    ["titre_affiche", "resume_affiche"].forEach(function (champ) {
      var el = $('[data-reglage="' + champ + '"]');
      if (el) el.classList.toggle("ci-champ-exemple", (etat.champs || []).indexOf(champ) > -1);
    });
    majBandeau();
  }

  // Un texte d'exemple retouché par l'utilisateur devient le sien
  ["titre_affiche", "resume_affiche"].forEach(function (champ) {
    var el = $('[data-reglage="' + champ + '"]');
    if (el) el.addEventListener("input", function () {
      var i = (etat.champs || []).indexOf(champ);
      if (i > -1) { etat.champs.splice(i, 1); etat.total--; marquer(); }
    });
  });

  racine.addEventListener("click", function (e) {
    var b = e.target.closest("[data-ci-garder], [data-ci-effacer]");
    if (!b) return;
    e.preventDefault();
    e.stopPropagation();
    var type = b.dataset.ciGarder || b.dataset.ciEffacer;
    var porteur = b.closest("li[data-id]") || b.closest(".ed-puce");
    var id = porteur.dataset.id || porteur.querySelector("input").value;
    var action = b.dataset.ciGarder ? "garder" : "effacer_element";
    b.disabled = true;
    envoyer(config.dataset.urlExemple, { action: action, type: type, id: +id }).then(function (r) {
      etat = r.etat;
      if (action === "effacer_element") {
        porteur.remove();                         // l'élément n'existe plus
        rafraichirApercu();
      }
      marquer();
    }).catch(function (err) { b.disabled = false; alert(err.message); });
  });

  function rafraichirApercu() {
    // L'aperçu de l'éditeur se recharge après chaque enregistrement : on en provoque un
    var champ = $("[data-reglage=titre_interne]") || $("#ed-titre-interne");
    if (champ) declencher(champ, "input");
  }

  $("[data-ci-effacer-tout]").addEventListener("click", function (e) {
    if (!confirm("Effacer tout le contenu d'exemple de ce CV ? Vos propres éléments ne sont pas touchés.")) return;
    e.target.disabled = true;
    envoyer(config.dataset.urlExemple, { action: "effacer" }).then(function () { location.reload(); })
      .catch(function (err) { e.target.disabled = false; alert(err.message); });
  });

  $$(".ci-niveaux button", inspiration).forEach(function (b) {
    b.addEventListener("click", function () {
      niveau = b.dataset.niveau;
      $$(".ci-niveaux button", inspiration).forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); });
    });
  });
  $("[data-ci-remplir]").addEventListener("click", function (e) {
    e.target.disabled = true;
    e.target.textContent = "Remplissage…";
    envoyer(config.dataset.urlExemple, { action: "remplir", niveau: niveau }).then(function () { location.reload(); })
      .catch(function (err) { e.target.disabled = false; e.target.textContent = "Remplir avec l'exemple"; alert(err.message); });
  });

  /* ---------- 3. Assistant ---------- */
  var restant = config.dataset.restant;

  function texteRestant() {
    if (restant === "illimite") return "Propositions illimitées";
    return restant + " proposition" + (+restant > 1 ? "s" : "") + " restante" + (+restant > 1 ? "s" : "") + " ce mois-ci";
  }

  function boutonIA(libelle, quand) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = "ci-lien ci-ia";
    b.innerHTML = ICONE_IA + libelle;
    b.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); quand(b); });
    return b;
  }
  function boutonEffacer(champ) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = "ci-lien";
    b.innerHTML = ICONE_X + "Effacer";
    b.title = "Vider ce champ pour écrire le vôtre";
    b.addEventListener("click", function (e) {
      e.preventDefault(); e.stopPropagation();
      champ.value = "";
      declencher(champ);
      champ.focus();
    });
    return b;
  }

  // Ajoute « Effacer » et le bouton de l'assistant au-dessus d'un champ
  function equiper(champ, libelleIA, action, options) {
    if (!champ || champ.dataset.ciEquipe) return;
    champ.dataset.ciEquipe = "1";
    var label = champ.closest("label");
    var etiquette = label && label.querySelector(".ed-etiquette");
    var barre = document.createElement("span");
    barre.className = "ci-outils";
    barre.appendChild(boutonEffacer(champ));
    barre.appendChild(boutonIA(libelleIA, function (b) { demander(action, champ, b, options || {}); }));
    if (etiquette) {
      var ligne = document.createElement("span");
      ligne.className = "ci-etiquette";
      etiquette.parentNode.insertBefore(ligne, etiquette);
      ligne.appendChild(etiquette);
      ligne.appendChild(barre);
    } else champ.parentNode.insertBefore(barre, champ);
  }

  function panneau(apres) {
    var p = apres.parentNode.querySelector(":scope > .ci-propositions");
    if (!p) {
      p = document.createElement("div");
      p.className = "ci-propositions";
      p.setAttribute("role", "region");
      p.setAttribute("aria-label", "Propositions de l'assistant");
      apres.parentNode.insertBefore(p, apres.nextSibling);
    }
    return p;
  }

  function demander(action, champ, bouton, options) {
    var cible = champ.closest("label") || champ;
    var p = panneau(cible);
    p.innerHTML = '<div class="ci-chargement"><i></i>L\'assistant rédige…</div>';
    bouton.disabled = true;
    var donnees = { action: action, texte: champ.value || "" };
    if (options.experience) donnees.experience = options.experience;
    envoyer(config.dataset.urlAssistant, donnees).then(function (r) {
      if (r.restant !== undefined && r.restant !== null) restant = String(r.restant);
      afficher(p, r, action, champ, bouton, options);
    }).catch(function (err) {
      p.innerHTML = '<p class="ci-erreur">' + err.message + "</p>";
      fermerApres(p, 6000);
    }).then(function () { bouton.disabled = false; });
  }

  function fermerApres(p, ms) { setTimeout(function () { if (p.parentNode) p.remove(); }, ms); }

  function entete(r) {
    return "<header>" + ICONE_IA + '<span class="flex-1">' + (r.source === "ia" ? "Propositions de l'assistant" : "Suggestions automatiques")
      + '</span><button type="button" class="ci-lien" data-ci-fermer aria-label="Fermer les propositions">' + ICONE_X + "</button></header>";
  }
  function pied(r) {
    return "<footer><span class=\"flex-1\">" + texteRestant() + "</span>"
      + '<button type="button" class="ci-lien ci-ia" data-ci-autre>' + ICONE_IA + "Autres propositions</button></footer>";
  }
  function echapper(t) { var d = document.createElement("div"); d.textContent = t; return d.innerHTML; }

  function afficher(p, r, action, champ, bouton, options) {
    var props = r.propositions || [];
    if (!props.length) { p.innerHTML = '<p class="ci-erreur">Aucune proposition pour le moment. Ajoutez quelques informations et réessayez.</p>'; fermerApres(p, 5000); return; }

    if (action === "competences") {
      p.innerHTML = entete(r) + '<div class="ci-puces-ia">' + props.map(function (t) {
        return '<button type="button" aria-pressed="false">' + echapper(t) + "</button>";
      }).join("") + "</div>" + pied(r).replace("<footer>", '<footer><button type="button" class="ci-btn ci-btn-plein" data-ci-ajouter disabled>Ajouter</button>');
      var ajouter = p.querySelector("[data-ci-ajouter]");
      $$(".ci-puces-ia button", p).forEach(function (b) {
        b.addEventListener("click", function () {
          b.setAttribute("aria-pressed", String(b.getAttribute("aria-pressed") !== "true"));
          var n = $$('.ci-puces-ia button[aria-pressed="true"]', p).length;
          ajouter.disabled = !n;
          ajouter.textContent = n ? "Ajouter (" + n + ")" : "Ajouter";
        });
      });
      ajouter.addEventListener("click", function () {
        var noms = $$('.ci-puces-ia button[aria-pressed="true"]', p).map(function (b) { return b.textContent; });
        ajouter.disabled = true;
        envoyer(config.dataset.urlAssistant, { action: "ajouter_competences", noms: noms }).then(function (rep) {
          var liste = $('[data-liste="competences"]');
          (rep.ajoutees || []).forEach(function (c) {
            if (liste.querySelector('input[value="' + c.id + '"]')) { liste.querySelector('input[value="' + c.id + '"]').checked = true; return; }
            var vide = liste.querySelector(".ed-aide"); if (vide) vide.remove();
            var puce = document.createElement("label");
            puce.className = "ed-puce";
            puce.innerHTML = '<input type="checkbox" value="' + c.id + '" checked>' + echapper(c.nom);
            liste.appendChild(puce);
          });
          declencher(liste.querySelector("input") || liste, "change");
          p.remove();
        }).catch(function (err) { ajouter.disabled = false; alert(err.message); });
      });
    } else {
      p.innerHTML = entete(r) + props.map(function (t, i) {
        return '<button type="button" class="ci-proposition" data-i="' + i + '">' + echapper(t) + "<span>Utiliser ce texte</span></button>";
      }).join("") + pied(r);
      $$(".ci-proposition", p).forEach(function (b) {
        b.addEventListener("click", function () {
          champ.value = props[+b.dataset.i];
          declencher(champ);                          // l'éditeur enregistre (et passe l'expérience en « Adaptée »)
          p.remove();
          champ.focus();
        });
      });
    }
    p.querySelector("[data-ci-fermer]").addEventListener("click", function () { p.remove(); bouton.focus(); });
    p.querySelector("[data-ci-autre]").addEventListener("click", function () { demander(action, champ, bouton, options); });
  }

  // Titre et résumé
  equiper($('[data-reglage="titre_affiche"]'), "Proposer", "titre");
  equiper($('[data-reglage="resume_affiche"]'), "Rédiger avec l'IA", "resume");

  // Missions de chaque expérience (panneau « Adapter »)
  $$("#ed-experiences > li[data-id]").forEach(function (li) {
    equiper(li.querySelector('[data-champ="missions"]'), "Réécrire avec l'IA", "missions", { experience: li.dataset.id });
  });

  // Compétences : suggestions à ajouter
  var listeComp = $('[data-liste="competences"]');
  if (listeComp) {
    var carte = listeComp.closest("section");
    var titre = carte && carte.querySelector(".ed-titre");
    if (titre) {
      var ligne = document.createElement("div");
      ligne.className = "ci-etiquette";
      titre.parentNode.insertBefore(ligne, titre);
      ligne.appendChild(titre);
      var bComp = boutonIA("Suggérer", function (b) { demander("competences", listeComp, b, {}); });
      ligne.appendChild(bComp);
    }
  }

  // Après « Remplir avec l'exemple » depuis la galerie : ouvrir l'onglet Contenu
  try {
    if (localStorage.getItem("ec-onglet-apres") === "contenu") {
      localStorage.removeItem("ec-onglet-apres");
      var onglet = document.getElementById("onglet-contenu");
      if (onglet) onglet.click();
    }
  } catch (e) {}

  marquer();
})();
