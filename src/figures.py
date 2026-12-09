"""Graphiques et résumé des modèles, pour l'interface, la présentation et le rapport.

Lit les runs MLflow, le modèle @production et les journaux FLAML, puis écrit :
  reports/figures/comparaison_modeles.png   F1, précision, rappel, AUC de chaque modèle (v2)
  reports/figures/v1_v2.png                 F1 avec les écoles seules (v1) puis avec le HCP (v2)
  reports/figures/matrice_confusion.png     erreurs du modèle en production sur le test
  reports/figures/shap_importance.png       importance moyenne |SHAP| (histogramme horizontal)
  reports/figures/flaml_recherche.png       meilleur F1 trouvé par FLAML au fil du temps
  reports/resume_modeles.json               tableau des métriques + modèle choisi et pourquoi
Les graphiques SHAP beeswarm / waterfall restent ceux de src/expliquer.py.
"""
import json
from pathlib import Path

import joblib
import matplotlib
import mlflow
import pandas as pd
from mlflow import MlflowClient
from sklearn.metrics import confusion_matrix

from commun import CIBLE, P, demarrer_mlflow

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

DOSSIER = Path("reports/figures")
BLEU, ORANGE, AQUA, JAUNE = "#257de0", "#f47230", "#00b894", "#f2a600"
TEXTE, TEXTE2, GRILLE = "#191919", "#666666", "#e6e6e6"
METRIQUES = [("f1", "F1", BLEU), ("precision", "Précision", ORANGE), ("rappel", "Rappel", AQUA), ("auc", "AUC", JAUNE)]
NOMS = {"logistique": "Régression logistique", "flaml-30s": "FLAML 30 s", "flaml-90s": "FLAML 90 s"}

plt.rcParams.update({"font.size": 10, "axes.edgecolor": GRILLE, "axes.labelcolor": TEXTE2,
                     "xtick.color": TEXTE2, "ytick.color": TEXTE2, "axes.titlesize": 12,
                     "axes.titleweight": "bold", "axes.titlecolor": TEXTE, "axes.titlelocation": "left",
                     "figure.dpi": 150, "savefig.bbox": "tight"})


LIBELLES = {
    "assainissement": "Raccordement à l'assainissement (%)", "ordures_nature": "Ordures jetées dans la nature (%)",
    "locataires": "Ménages locataires (%)", "niveau_superieur": "Niveau d'études supérieur (%)",
    "aucun_niveau": "Aucun niveau d'études (%)", "proprietaires": "Ménages propriétaires (%)",
    "bac_ordures": "Ordures au bac / camion (%)", "analphabetisme_10p": "Analphabétisme 10 ans et + (%)",
    "eau_courante": "Eau courante (%)", "electricite": "Électricité (%)", "population": "Population",
    "bois_energie": "Cuisine au bois (%)", "appartement": "Appartements (%)", "villa": "Villas (%)",
    "maison_marocaine": "Maisons marocaines (%)", "taille_menage": "Taille moyenne des ménages",
    "piece_eau": "Pièce d'eau dans le logement (%)", "salaries_prive": "Salariés du privé (%)",
    "salaries_public": "Salariés du public (%)", "taux_activite": "Taux d'activité (%)",
    "taux_chomage": "Taux de chômage (%)", "lit_francais": "Sait lire le français (%)",
    "lit_anglais": "Sait lire l'anglais (%)", "fosse_septique": "Fosse septique (%)",
    "aides_familiaux": "Aides familiaux (%)", "independants": "Indépendants (%)",
}


def joli_nom(nom: str) -> str:
    if nom.startswith("foret-"):
        n, p = nom.split("-")[1:3]
        return f"Forêt {n} arbres / prof. {p}"
    return NOMS.get(nom, nom)


def axes_propres(ax, grille="x"):
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)
    ax.grid(axis=grille, color=GRILLE, linewidth=0.8)
    ax.set_axisbelow(True)


def lire_runs() -> pd.DataFrame:
    """Dernier run terminé de chaque modèle, par version de données."""
    client = MlflowClient()
    exp = client.get_experiment_by_name(P["mlflow"]["experience"])
    lignes = []
    for r in client.search_runs([exp.experiment_id], order_by=["attributes.start_time DESC"], max_results=500):
        nom = r.info.run_name or ""
        if r.info.status != "FINISHED" or "_child" in nom or "f1" not in r.data.metrics:
            continue
        if not (nom == "logistique" or nom.startswith(("foret-", "flaml-"))):
            continue
        m = r.data.metrics
        lignes.append({"run": nom, "modele": joli_nom(nom), "version": r.data.tags.get("version_donnees", "?"),
                       "f1": m.get("f1"), "precision": m.get("precision"), "rappel": m.get("rappel"),
                       "auc": m.get("auc"),
                       "duree_s": m.get("duree_entrainement_s", m.get("duree_recherche_s")),
                       "famille": r.data.tags.get("famille", ""), "run_id": r.info.run_id,
                       "debut": r.info.start_time})
    df = pd.DataFrame(lignes).sort_values("debut", ascending=False)
    return df.drop_duplicates(["run", "version"]).reset_index(drop=True)


def fig_comparaison(v2: pd.DataFrame, production: str):
    d = v2.sort_values("f1")
    fig, ax = plt.subplots(figsize=(7.5, 0.55 * len(d) + 1.6))
    for i, (_, r) in enumerate(d.iterrows()):
        ax.plot([min(r[m] for m, _, _ in METRIQUES), 1], [i, i], color=GRILLE, linewidth=1, zorder=1)
        for j, (m, lib, coul) in enumerate(METRIQUES):
            ax.scatter(r[m], i, s=60, color=coul, edgecolor="white", linewidth=1.5, zorder=3,
                       label=lib if i == 0 else None)
    ax.set_yticks(range(len(d)))
    ax.set_yticklabels([f"{m}  (production)" if run == production else m for m, run in zip(d["modele"], d["run"])])
    ax.set_xlim(0.90, 1.001)
    ax.set_xlabel("Score sur le jeu de test (25 % des communes, jamais vues)")
    ax.set_title("Métriques des modèles candidats (données v2)", pad=30)
    ax.legend(ncol=4, loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False, borderaxespad=0.2)
    axes_propres(ax)
    fig.savefig(DOSSIER / "comparaison_modeles.png")
    plt.close(fig)


def fig_v1_v2(runs: pd.DataFrame):
    piv = runs[runs["run"].isin(["logistique", "foret-300-12"])].pivot_table(index="modele", columns="version", values="f1")
    if not {"v1", "v2"} <= set(piv.columns):
        return None
    fig, ax = plt.subplots(figsize=(7, 2.4))
    for i, (modele, r) in enumerate(piv.iterrows()):
        ax.plot([r["v1"], r["v2"]], [i, i], color=GRILLE, linewidth=3, zorder=1)
        ax.scatter(r["v1"], i, s=70, color=ORANGE, zorder=3, label="v1 : écoles seules" if i == 0 else None)
        ax.scatter(r["v2"], i, s=70, color=BLEU, zorder=3, label="v2 : écoles + HCP 2024" if i == 0 else None)
        ax.annotate(f"{r['v1']:.3f}", (r["v1"], i), textcoords="offset points", xytext=(0, 9), ha="center", color=TEXTE2)
        ax.annotate(f"{r['v2']:.3f}", (r["v2"], i), textcoords="offset points", xytext=(0, 9), ha="center", color=TEXTE2)
    ax.set_yticks(range(len(piv)))
    ax.set_yticklabels(piv.index)
    ax.set_ylim(-0.6, len(piv) - 0.3)
    ax.set_xlim(0.89, 1.0)
    ax.set_xlabel("F1 sur le jeu de test")
    ax.set_title("F1 avant et après l'ajout des indicateurs HCP", pad=30)
    ax.legend(ncol=2, loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False, borderaxespad=0.2)
    axes_propres(ax)
    fig.savefig(DOSSIER / "v1_v2.png")
    plt.close(fig)
    return {k: {"v1": round(r["v1"], 4), "v2": round(r["v2"], 4)} for k, r in piv.iterrows()}


def fig_confusion(modele):
    test = pd.read_csv("data/processed/test.csv")
    features = json.load(open("models/meta.json"))["features"]
    pred = modele.predict(test[features])
    cm = confusion_matrix(test[CIBLE], pred)
    fig, ax = plt.subplots(figsize=(4.6, 3.8))
    ax.imshow(cm, cmap="Blues")
    for (i, j), v in pd.DataFrame(cm).stack().items():
        ax.text(j, i, f"{v}", ha="center", va="center", fontsize=14, fontweight="bold",
                color="white" if v > cm.max() / 2 else TEXTE)
    ax.set_xticks([0, 1], ["Prédit urbain", "Prédit rural"])
    ax.set_yticks([0, 1], ["Vrai urbain", "Vrai rural"])
    ax.set_title(f"Matrice de confusion du modèle en production\n({len(test)} écoles de test)")
    for s in ax.spines.values():
        s.set_visible(False)
    fig.savefig(DOSSIER / "matrice_confusion.png")
    plt.close(fig)
    return {"vrais_urbains": int(cm[0, 0]), "faux_ruraux": int(cm[0, 1]),
            "faux_urbains": int(cm[1, 0]), "vrais_ruraux": int(cm[1, 1])}


def fig_shap():
    top = json.load(open("reports/shap.json"))["top_global"]
    s = pd.Series(top).sort_values()
    s.index = [LIBELLES.get(k, k) for k in s.index]
    fig, ax = plt.subplots(figsize=(7, 0.42 * len(s) + 1.2))
    ax.barh(s.index, s.values, color=BLEU, height=0.6)
    for y, v in enumerate(s.values):
        ax.text(v, y, f" {v:.3f}", va="center", color=TEXTE2, fontsize=9)
    ax.set_xlabel("Importance moyenne |valeur SHAP| (effet sur la probabilité « rural »)")
    ax.set_title("Variables qui comptent le plus pour le modèle en production")
    axes_propres(ax)
    fig.savefig(DOSSIER / "shap_importance.png")
    plt.close(fig)


def fig_flaml():
    journal = Path("reports/flaml_90s.log")
    if not journal.exists():
        return None
    essais = []
    for ligne in journal.read_text().splitlines():
        try:
            r = json.loads(ligne)
        except json.JSONDecodeError:
            continue
        if "validation_loss" in r:
            essais.append({"t": r["wall_clock_time"], "f1": 1 - r["validation_loss"], "famille": r.get("learner", "")})
    if not essais:
        return None
    d = pd.DataFrame(essais).sort_values("t")
    d["meilleur"] = d["f1"].cummax()
    fig, ax = plt.subplots(figsize=(7.5, 3.2))
    ax.scatter(d["t"], d["f1"], s=14, color="#b3b3b3", label="Essais FLAML", zorder=2)
    ax.step(d["t"], d["meilleur"], where="post", color=BLEU, linewidth=2, label="Meilleur F1 trouvé", zorder=3)
    ax.set_ylim(max(0.5, d["f1"].min() - 0.02), 1.0)
    ax.set_xlabel("Temps de recherche (secondes)")
    ax.set_ylabel("F1 en validation croisée par commune")
    ax.set_title(f"Recherche FLAML (90 s) : {len(d)} essais enregistrés")
    ax.legend(frameon=False, loc="lower right")
    axes_propres(ax, grille="y")
    fig.savefig(DOSSIER / "flaml_recherche.png")
    plt.close(fig)
    return {"essais": len(d), "familles": d["famille"].value_counts().to_dict(),
            "meilleure_famille": d.loc[d["f1"].idxmax(), "famille"]}


def main():
    DOSSIER.mkdir(parents=True, exist_ok=True)
    demarrer_mlflow()
    runs = lire_runs()
    meta = json.load(open("models/meta.json"))
    v2 = runs[runs["version"] == "v2"].copy()

    fig_comparaison(v2, meta["run_name"])
    gain = fig_v1_v2(runs)
    confusion = fig_confusion(joblib.load("models/model.pkl"))
    fig_shap()
    flaml = fig_flaml()

    meilleur_f1 = v2.sort_values("f1", ascending=False).iloc[0]
    resume = {
        "production": {"run": meta["run_name"], "modele": joli_nom(meta["run_name"]),
                       "version_registre": meta["version"], "f1": round(meta["f1"], 4)},
        "metrique_de_choix": "F1 sur la classe « rural », mesuré sur 25 % des communes jamais vues à l'entraînement",
        "regle_de_choix": ("Parmi les candidats enregistrés au registre (meilleure forêt et meilleure recherche FLAML), "
                           "le meilleur F1 l'emporte ; un écart de moins de 0,01 est considéré comme du bruit et "
                           "départagé par la durée d'entraînement."),
        "meilleur_f1_tous_modeles": {"modele": meilleur_f1["modele"], "f1": round(meilleur_f1["f1"], 4)},
        "modeles": [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items() if k != "debut"}
                    for r in v2.sort_values("f1", ascending=False).to_dict("records")],
        "gain_v1_v2": gain, "matrice_confusion": confusion, "flaml": flaml,
        "shap_top": json.load(open("reports/shap.json"))["top_global"],
    }
    json.dump(resume, open("reports/resume_modeles.json", "w"), indent=2, ensure_ascii=False)
    print(f"Graphiques écrits dans {DOSSIER}/ ; résumé dans reports/resume_modeles.json")


if __name__ == "__main__":
    main()
