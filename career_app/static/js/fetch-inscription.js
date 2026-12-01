// fetch-inscription.js : villes du pays choisi (django-cities-light)
// Appelée par onchange="getData(this)" sur la liste des pays, et au chargement pour le pays par défaut.

let requeteVilles = null;

async function getData(selectPays) {
  const ville = document.getElementById("ville");
  if (!selectPays || !ville) return;

  const paysId = selectPays.value;
  const precedente = ville.dataset.choisie || "";
  ville.innerHTML = "";

  if (!paysId) {
    ville.add(new Option("Choisissez d'abord un pays", ""));
    ville.disabled = true;
    ville.dispatchEvent(new Event("change", { bubbles: true }));
    return;
  }

  ville.add(new Option("Chargement des villes…", ""));
  ville.disabled = true;

  // Une seule requête à la fois : si on change vite de pays, l'ancienne est abandonnée
  if (requeteVilles) requeteVilles.abort();
  requeteVilles = new AbortController();

  try {
    const url = `${selectPays.dataset.citiesUrl}?pays=${encodeURIComponent(paysId)}`;
    const reponse = await fetch(url, { headers: { "X-Requested-With": "fetch" }, signal: requeteVilles.signal });
    if (!reponse.ok) throw new Error(reponse.status);
    const donnees = await reponse.json();
    // Accepte une liste, ou { villes: [...] }, ou { cities: [...] } ; chaque ville avec id et name (ou nom)
    const villes = Array.isArray(donnees) ? donnees : donnees.villes || donnees.cities || [];

    ville.innerHTML = "";
    ville.add(new Option(villes.length ? "Choisir une ville" : "Aucune ville pour ce pays", ""));
    villes.forEach((v) => ville.add(new Option(v.name || v.nom, v.id)));
    ville.disabled = !villes.length;
    if (precedente && [...ville.options].some((o) => o.value === precedente)) ville.value = precedente;
  } catch (err) {
    if (err.name === "AbortError") return;
    ville.innerHTML = "";
    ville.add(new Option("Villes indisponibles, réessayez", ""));
    ville.disabled = false;
  }
  ville.dispatchEvent(new Event("change", { bubbles: true }));
}

// Pays déjà sélectionné au chargement (le Cameroun par défaut) : on charge ses villes
document.addEventListener("DOMContentLoaded", () => {
  const pays = document.getElementById("pays");
  if (pays && pays.value) getData(pays);
});