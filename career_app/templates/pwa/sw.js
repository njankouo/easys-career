/* EasyCareer : service worker (servi par career_app/views_pwa.py, version {{ version }}).
   - Fichiers statiques : depuis le cache d'abord (rapide en 3G), mis à jour en arrière-plan.
   - Pages : réseau d'abord ; sans réseau, la dernière version vue sur ce téléphone, sinon la page « hors ligne ».
   - PDF de CV et de lettres : réseau d'abord, le dernier téléchargé reste lisible hors ligne.
   - Jamais en cache : envois de formulaires (POST), administration, studios, paiements. */
const VERSION = "ec-{{ version }}";
const STATIQUE = "{{ statique }}";
const HORS_LIGNE = "/hors-ligne/";
const A_EVITER = [/^\/admin\//, /^\/studio\//, /^\/espace-administrateur\//, /^\/premium\//, /^\/logout\//, /^\/connexion\//, /^\/sw\.js$/];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll([HORS_LIGNE])).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((cles) => Promise.all(cles.filter((k) => k !== VERSION).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener("message", (e) => {
  if (e.data === "vider") e.waitUntil(caches.keys().then((cles) => Promise.all(cles.map((k) => caches.delete(k)))));
});

function garder(requete, reponse) {
  if (reponse && reponse.ok && reponse.type === "basic") {
    const copie = reponse.clone();
    caches.open(VERSION).then((c) => c.put(requete, copie));
  }
  return reponse;
}

self.addEventListener("fetch", (e) => {
  const r = e.request;
  if (r.method !== "GET") return;
  const url = new URL(r.url);
  if (url.origin !== location.origin || A_EVITER.some((m) => m.test(url.pathname))) return;

  if (url.pathname.startsWith(STATIQUE)) {
    e.respondWith(caches.match(r).then((enCache) => {
      const reseau = fetch(r).then((rep) => garder(r, rep)).catch(() => enCache);
      return enCache || reseau;
    }));
    return;
  }
  if (r.mode === "navigate" || /\/pdf\/?$/.test(url.pathname) || (r.headers.get("accept") || "").includes("text/html")) {
    e.respondWith(fetch(r).then((rep) => garder(r, rep)).catch(() =>
      caches.match(r).then((enCache) => enCache || (r.mode === "navigate" ? caches.match(HORS_LIGNE) : Response.error()))));
  }
});
