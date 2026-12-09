// Atlas des écoles : comportements de chaque page (les appels passent par les routes /app, sans clé dans le navigateur)
const $ = (id) => document.getElementById(id);
const page = document.body.dataset.page;
const nombre = (v, d = 3) => Number(v).toLocaleString("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d });
const echapper = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

const MESSAGES = {
  404: "Cette commune n'est pas connue du modèle. Choisissez-la dans la liste proposée.",
  422: "La commune ou l'adresse n'est pas valide. Vérifiez les deux champs.",
  429: "Trop de demandes en une minute. Réessayez dans un instant.",
};

async function appeler(chemin, options = {}) {
  const r = await fetch(chemin, { ...options, headers: { "Content-Type": "application/json" } });
  const corps = await r.json().catch(() => ({}));
  if (!r.ok) {
    const detail = typeof corps.detail === "string" ? corps.detail : null;
    throw new Error((chemin === "/app/resume" && detail) || MESSAGES[r.status] || `Le serveur a répondu ${r.status}.`);
  }
  return corps;
}

// Pied de page : modèle en service, sur toutes les pages
appeler("/app/model-info")
  .then((m) => { $("version-modele").textContent = `Modèle en service : ${m.run_name}, version ${m.version} du registre`; })
  .catch(() => {});

const nomCommune = (c) => `${c.commune} (${c.province.replace(/^.*?:\s*/, "")})`;

// ---------- Accueil ----------
async function accueil() {
  try {
    const communes = await appeler("/app/communes");
    $("c-communes").textContent = communes.length.toLocaleString("fr-FR");
    const r = await appeler("/app/resume");
    const cm = r.matrice_confusion;
    const total = cm.vrais_urbains + cm.faux_ruraux + cm.faux_urbains + cm.vrais_ruraux;
    $("c-justes").textContent = `${nombre((cm.vrais_urbains + cm.vrais_ruraux) / total * 100, 1)} %`;
    if (r.fusion) $("c-ecoles").textContent = r.fusion.ecoles.toLocaleString("fr-FR");
  } catch { $("c-justes").textContent = "indisponible"; }
}

// ---------- Tester une école ----------
const LIBELLES = {
  population: ["Population", (v) => Math.round(v).toLocaleString("fr-FR")],
  eau_courante: ["Ménages raccordés à l'eau courante", (v) => `${nombre(v, 1)} %`],
  assainissement: ["Ménages raccordés à l'assainissement", (v) => `${nombre(v, 1)} %`],
  analphabetisme_10p: ["Analphabétisme des 10 ans et plus", (v) => `${nombre(v, 1)} %`],
  ordures_nature: ["Ménages qui jettent les ordures dans la nature", (v) => `${nombre(v, 1)} %`],
  bois_energie: ["Ménages qui cuisinent au bois", (v) => `${nombre(v, 1)} %`],
};

async function predire() {
  let communes = [];
  try {
    communes = await appeler("/app/communes");
    $("liste-communes").innerHTML = communes.map((c) => `<option value="${echapper(nomCommune(c))}">`).join("");
    $("aide-commune").textContent = `${communes.length.toLocaleString("fr-FR")} communes disponibles`;
    ["commune", "adresse", "predire"].forEach((id) => ($(id).disabled = false));
  } catch (e) { $("aide-commune").textContent = e.message; $("aide-commune").classList.add("erreur"); }

  // Suggestions d'adresse : les écoles connues de la commune choisie
  let ecoles = [], communeChargee = null;
  const chargerEcoles = async () => {
    const choisie = communes.find((c) => nomCommune(c) === $("commune").value);
    if (!choisie || choisie.code === communeChargee) return;
    communeChargee = choisie.code;
    try { ecoles = await appeler(`/app/ecoles/${encodeURIComponent(choisie.code)}`); } catch { ecoles = []; }
    $("liste-adresses").innerHTML = ecoles.map((e) => `<option value="${echapper(e.adresse)}" label="${echapper(e.nom)}">`).join("");
    $("aide-adresse").textContent = ecoles.length
      ? `${ecoles.length} école${ecoles.length > 1 ? "s" : ""} connue${ecoles.length > 1 ? "s" : ""} dans cette commune : choisissez une adresse ou tapez-en une autre.`
      : "Aucune école connue dans cette commune : tapez une adresse.";
    $("adresse").placeholder = ecoles.length ? "Commencez à taper ou choisissez dans la liste" : "Par exemple : Douar Ait Ali";
  };
  $("commune").addEventListener("input", chargerEcoles);
  $("commune").addEventListener("change", chargerEcoles);

  document.querySelectorAll(".exemples button").forEach((b) => (b.onclick = () => { $("adresse").value = b.textContent; $("adresse").focus(); }));

  $("formulaire").onsubmit = async (ev) => {
    ev.preventDefault();
    const choisie = communes.find((c) => nomCommune(c) === $("commune").value);
    $("etat").classList.remove("erreur");
    if (!choisie) { $("etat").textContent = MESSAGES[404]; $("etat").classList.add("erreur"); return; }
    $("etat").textContent = "Calcul en cours";
    $("predire").disabled = true;
    try {
      const r = await appeler("/app/predict-ecole", {
        method: "POST", body: JSON.stringify({ code_commune: String(choisie.code), adresse: $("adresse").value }),
      });
      const rural = r.rural === 1;
      const tampon = $("tampon");
      tampon.className = `tampon ${rural ? "rural" : "urbain"}`;
      tampon.innerHTML = `${rural ? "RURAL" : "URBAIN"}<small>probabilité ${nombre(rural ? r.probabilite_rural * 100 : (1 - r.probabilite_rural) * 100, 0)} %</small>`;
      const adresse = $("adresse").value.trim();
      const connue = ecoles.find((e) => e.adresse === adresse);
      $("fiche-titre").textContent = connue && connue.nom ? connue.nom : (adresse || "École sans adresse saisie");
      $("fiche-lieu").textContent = connue && connue.nom ? `${adresse}, ${nomCommune(choisie)}` : nomCommune(choisie);
      $("curseur").style.left = `${r.probabilite_rural * 100}%`;
      $("proba").textContent = `probabilité d'être rurale : ${nombre(r.probabilite_rural * 100, 1)} %`;
      $("indicateurs").innerHTML = Object.entries(r.indicateurs)
        .map(([k, v]) => { const [lib, f] = LIBELLES[k] || [k, (x) => x]; return `<tr><td>${lib}</td><td class="n">${f(v)}</td></tr>`; })
        .join("");
      const fiche = $("fiche");
      fiche.hidden = false;
      fiche.classList.remove("vient"); void fiche.offsetWidth; fiche.classList.add("vient");
      fiche.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "nearest" });
      $("etat").textContent = "";
    } catch (e) { $("etat").textContent = e.message; $("etat").classList.add("erreur"); }
    finally { $("predire").disabled = false; }
  };
}

// ---------- Modèles ----------
async function modeles() {
  try {
    const r = await appeler("/app/resume");
    const p = r.production, m = r.meilleur_f1_tous_modeles;
    $("resume-choix").textContent = `Le modèle en service est la ${p.modele.toLowerCase()} (F1 ${nombre(p.f1)}). `
      + `${r.modeles.length} modèles ont été entraînés et comparés dans MLflow sur les mêmes données.`;
    $("table-modeles").innerHTML = `<thead><tr><th>Modèle</th><th class="n">F1</th><th class="n">Précision</th>
      <th class="n">Rappel</th><th class="n">AUC</th><th class="n">Entraînement</th></tr></thead><tbody>`
      + r.modeles.map((x) => `<tr class="${x.run === p.run ? "retenu" : ""}"><td>${echapper(x.modele)}${x.run === p.run ? " (en service)" : ""}</td>
        <td class="n">${nombre(x.f1)}</td><td class="n">${nombre(x.precision)}</td><td class="n">${nombre(x.rappel)}</td>
        <td class="n">${nombre(x.auc)}</td><td class="n">${x.duree_s == null ? "" : nombre(x.duree_s, 1) + " s"}</td></tr>`).join("")
      + "</tbody>";
    $("regle").innerHTML = `<p>La mesure de choix est le ${echapper(r.metrique_de_choix)}.</p>
      <p>${echapper(r.regle_de_choix)}</p>
      <p>Le meilleur F1 de tous les modèles revient à la ${echapper(m.modele.toLowerCase())} (${nombre(m.f1)}). Elle ne faisait pas partie
      des candidats comparés par la règle ; l'écart avec le modèle en service reste sous le seuil de 0,01.</p>`;
  } catch (e) { $("resume-choix").textContent = e.message; $("resume-choix").classList.add("erreur"); }
}

// ---------- Données et méthode ----------
async function methode() {
  try {
    const r = await appeler("/app/resume");
    const f = r.fusion;
    if (f) $("fusion").textContent = `Sur ${f.ecoles.toLocaleString("fr-FR")} écoles, ${f.appariees.toLocaleString("fr-FR")} ont été rattachées à leur commune du recensement `
      + `(${nombre(f.taux_appariement * 100, 1)} %), par province puis par ressemblance des noms. ${nombre(f.part_rural * 100, 0)} % des écoles sont en milieu rural.`;
  } catch { $("fusion").textContent = ""; }
}

// Images absentes : on les remplace par une phrase utile
document.querySelectorAll(".figure img").forEach((img) => img.addEventListener("error", () => {
  const p = document.createElement("p");
  p.className = "note erreur";
  p.textContent = "Graphique absent. Lancez 7-graphiques-et-interfaces.bat pour le produire.";
  img.replaceWith(p);
}));

({ accueil, predire, modeles, methode }[page] || (() => {}))();
