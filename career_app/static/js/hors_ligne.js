/* EasyCareer sur téléphone : application installable, travail hors ligne, partage WhatsApp.
   À inclure dans espace.html :  <script src="{% static 'js/hors_ligne.js' %}" defer></script>

   - Enregistre le service worker (/sw.js) : pages déjà vues et derniers PDF disponibles sans réseau.
   - Les enregistrements automatiques des CV et des lettres faits sans réseau sont gardés sur le
     téléphone (localStorage) puis envoyés, dans l'ordre, dès le retour de la connexion.
   - Bouton « Installer l'application » quand le navigateur le propose.
   - [data-partage-whatsapp] : envoie le PDF par WhatsApp (partage natif du téléphone), sinon lien wa.me.
   - À la déconnexion, le cache de ce téléphone est vidé (téléphone partagé). */
(function () {
  "use strict";
  var CLE = "ec-envois-en-attente", ENREGISTREMENTS = [/\/cv\/\d+\/enregistrer\/?$/, /\/lettres\/\d+\/enregistrer\/?$/];
  var fetchOrigine = window.fetch.bind(window);

  // ---------- Messages (le toast du site s'il existe, sinon un toast discret)
  var zone = null;
  function dire(texte) {
    if (window.ecToast) { window.ecToast(texte); return; }
    if (!zone) {
      zone = document.createElement("div");
      zone.setAttribute("role", "status"); zone.setAttribute("aria-live", "polite");
      zone.style.cssText = "position:fixed;left:50%;bottom:84px;transform:translateX(-50%);z-index:9999;max-width:92vw";
      document.body.appendChild(zone);
    }
    var t = document.createElement("div");
    t.textContent = texte;
    t.style.cssText = "margin-top:8px;padding:11px 16px;border-radius:12px;background:#17262A;color:#fff;font:14px/1.4 system-ui,sans-serif;box-shadow:0 10px 30px -12px rgba(0,0,0,.45)";
    zone.appendChild(t); setTimeout(function () { t.remove(); }, 4200);
  }

  // ---------- File des envois faits hors ligne
  function lire() { try { return JSON.parse(localStorage.getItem(CLE) || "[]"); } catch (e) { return []; } }
  function ecrire(liste) { try { localStorage.setItem(CLE, JSON.stringify(liste)); } catch (e) { /* stockage plein */ } majBandeau(); }
  function estEnregistrement(url, options) {
    if (!options || String(options.method || "GET").toUpperCase() !== "POST" || typeof options.body !== "string") return false;
    var chemin = new URL(url, location.href).pathname;
    return ENREGISTREMENTS.some(function (m) { return m.test(chemin); });
  }
  function enTetes(options) {
    var h = {}, src = options.headers || {};
    if (src instanceof Headers) src.forEach(function (v, k) { h[k] = v; }); else Object.keys(src).forEach(function (k) { h[k] = src[k]; });
    return h;
  }
  function garder(url, options) {
    var liste = lire().filter(function (e) { return e.url !== url; });   // la dernière version de ce document suffit
    liste.push({ url: url, headers: enTetes(options), body: options.body, t: Date.now() });
    ecrire(liste);
    var d = new Date(), hh = String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
    return new Response(JSON.stringify({ ok: true, hors_ligne: true, modifie: hh, message: "Gardé sur ce téléphone" }),
      { status: 200, headers: { "Content-Type": "application/json" } });
  }
  window.fetch = function (ressource, options) {
    var url = typeof ressource === "string" ? ressource : ressource.url;
    if (!estEnregistrement(url, options)) return fetchOrigine(ressource, options);
    if (!navigator.onLine) return Promise.resolve(garder(url, options));
    return fetchOrigine(ressource, options).catch(function (err) {
      if (err && err.name === "AbortError") throw err;
      return garder(url, options);
    });
  };

  var envoiEnCours = false;
  function envoyerEnAttente() {
    var liste = lire();
    if (!liste.length || envoiEnCours || !navigator.onLine) return;
    envoiEnCours = true;
    var envoyes = 0, refuses = 0;
    (function suivant() {
      var e = lire()[0];
      if (!e) { fin(); return; }
      fetchOrigine(e.url, { method: "POST", headers: e.headers, body: e.body, credentials: "same-origin" })
        .then(function (r) {
          if (r.ok) envoyes++; else refuses++;
          ecrire(lire().slice(1));                                       // même refusé : on ne bloque pas la file
          suivant();
        })
        .catch(function () { fin(); });                                // toujours pas de réseau : on réessaiera
    })();
    function fin() {
      envoiEnCours = false;
      if (envoyes) dire(envoyes === 1 ? "Votre modification faite hors ligne a été envoyée." : envoyes + " modifications faites hors ligne ont été envoyées.");
      if (refuses) dire("Une modification n'a pas pu être enregistrée : ouvrez le document pour vérifier.");
    }
  }

  // ---------- Bandeau « hors ligne »
  var bandeau = null;
  function majBandeau() {
    var attente = lire().length, horsLigne = !navigator.onLine;
    if (!horsLigne && !attente) { if (bandeau) bandeau.hidden = true; return; }
    if (!bandeau) {
      bandeau = document.createElement("div");
      bandeau.setAttribute("role", "status"); bandeau.setAttribute("aria-live", "polite");
      bandeau.style.cssText = "position:fixed;left:0;right:0;top:0;z-index:9998;padding:8px 14px;text-align:center;font:500 13.5px/1.4 system-ui,sans-serif;color:#5A3D12;background:#FBEBC8";
      document.body.appendChild(bandeau);
    }
    bandeau.hidden = false;
    bandeau.textContent = horsLigne
      ? "Hors ligne : vous pouvez continuer, vos modifications sont gardées sur ce téléphone" + (attente ? " (" + attente + " en attente)." : ".")
      : attente + " modification" + (attente > 1 ? "s" : "") + " en cours d'envoi…";
  }
  addEventListener("online", function () { majBandeau(); envoyerEnAttente(); });
  addEventListener("offline", majBandeau);

  // ---------- Service worker
  if ("serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost" || location.hostname === "127.0.0.1")) {
    addEventListener("load", function () { navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(function () {}); });
  }

  // ---------- Déconnexion : rien ne reste sur un téléphone partagé
  document.addEventListener("submit", function (e) {
    var action = (e.target.getAttribute("action") || "");
    if (!/logout|deconnexion/.test(action)) return;
    var attente = lire().length;
    if (attente && !confirm(attente + " modification(s) faite(s) hors ligne ne sont pas encore envoyées et seront perdues. Se déconnecter quand même ?")) { e.preventDefault(); return; }
    try { localStorage.removeItem(CLE); } catch (x) { /* rien */ }
    if (navigator.serviceWorker && navigator.serviceWorker.controller) navigator.serviceWorker.controller.postMessage("vider");
  }, true);

  // ---------- « Installer l'application »
  var proposition = null, CLE_REFUS = "ec-installation-refusee";
  addEventListener("beforeinstallprompt", function (e) {
    e.preventDefault(); proposition = e;
    try { if (Date.now() - (+localStorage.getItem(CLE_REFUS) || 0) < 30 * 864e5) return; } catch (x) { /* rien */ }
    var puce = document.createElement("div");
    puce.style.cssText = "position:fixed;left:12px;right:12px;bottom:84px;z-index:9997;display:flex;gap:8px;align-items:center;max-width:420px;margin:0 auto;padding:10px 10px 10px 14px;border-radius:16px;background:#fff;box-shadow:0 14px 40px -16px rgba(0,0,0,.4);font:14px/1.4 system-ui,sans-serif;color:#17262A";
    puce.innerHTML = '<span style="flex:1">Installez EasyCareer sur votre téléphone : plus rapide, même en 3G.</span>' +
      '<button type="button" data-installer style="border:0;border-radius:999px;padding:9px 14px;background:#123F47;color:#fff;font:600 13.5px system-ui,sans-serif;cursor:pointer">Installer</button>' +
      '<button type="button" data-plus-tard aria-label="Plus tard" style="border:0;background:none;padding:8px;font-size:18px;line-height:1;cursor:pointer;color:#5B676A">×</button>';
    document.body.appendChild(puce);
    puce.querySelector("[data-installer]").addEventListener("click", function () {
      puce.remove(); proposition.prompt(); proposition = null;
    });
    puce.querySelector("[data-plus-tard]").addEventListener("click", function () {
      puce.remove(); try { localStorage.setItem(CLE_REFUS, String(Date.now())); } catch (x) { /* rien */ }
    });
  });

  // ---------- Partage WhatsApp en un geste
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-partage-whatsapp]");
    if (!b) return;
    e.preventDefault();
    var fichier = b.dataset.fichier, nom = b.dataset.nom || "document.pdf", texte = b.dataset.texte || "Bonjour, voici mon CV.";
    var etiquette = b.innerHTML; b.disabled = true; b.setAttribute("aria-busy", "true");
    fetchOrigine(fichier, { credentials: "same-origin" })
      .then(function (r) { if (!r.ok) throw new Error("pdf"); return r.blob(); })
      .then(function (blob) {
        var f = new File([blob], nom, { type: "application/pdf" });
        if (navigator.canShare && navigator.canShare({ files: [f] })) {
          return navigator.share({ files: [f], title: nom, text: texte }).catch(function (err) { if (err.name !== "AbortError") throw err; });
        }
        // Ordinateur ou navigateur sans partage de fichier : on télécharge le PDF et on ouvre WhatsApp
        var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = nom; document.body.appendChild(a); a.click(); a.remove();
        window.open("https://wa.me/?text=" + encodeURIComponent(texte + (b.dataset.lien ? " " + b.dataset.lien : " (PDF en pièce jointe)")), "_blank", "noopener");
        dire("PDF téléchargé : joignez-le dans la conversation WhatsApp qui s'ouvre.");
      })
      .catch(function () { dire("Le PDF n'a pas pu être préparé. Vérifiez votre connexion et réessayez."); })
      .finally(function () { b.disabled = false; b.removeAttribute("aria-busy"); b.innerHTML = etiquette; });
  });

  majBandeau();
  if (navigator.onLine) setTimeout(envoyerEnAttente, 1500);
})();
