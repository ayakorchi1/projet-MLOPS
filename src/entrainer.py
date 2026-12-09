"""Étape DVC « entrainer » : deux modèles de référence suivis dans MLflow.

1. Régression logistique : simple et lisible (point de comparaison).
2. Forêt aléatoire réglée à la main (n_estimators, max_depth dans params.yaml).
Sortie DVC : reports/metrics.json (F1 de la forêt, comparé par `dvc metrics diff`).
"""
import json
import time

import mlflow
from mlflow.models import infer_signature
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from commun import P, charger, demarrer_mlflow, enregistrer_run, hash_dvc, metriques


def entrainer(nom, modele, params, X_tr, y_tr, X_te, y_te, format_modele):
    with mlflow.start_run(run_name=nom) as run:
        debut = time.time()
        modele.fit(X_tr, y_tr)
        duree = time.time() - debut
        m = metriques(modele, X_te, y_te)
        mlflow.log_params(params)
        mlflow.log_metrics({**m, "duree_entrainement_s": duree})
        mlflow.set_tags({"version_donnees": P["donnees"]["version"], "hash_dvc": hash_dvc(),
                         "famille": nom.split("-")[0], "auteur": "projet-mlops"})
        signature = infer_signature(X_te, modele.predict_proba(X_te)[:, 1])
        mlflow.sklearn.log_model(modele, name="model", signature=signature, input_example=X_te.head(3),
                                 **format_modele)
        enregistrer_run(nom, {"run_id": run.info.run_id, "f1": m["f1"], "duree_s": duree})
        print(f"{nom:<22} F1 = {m['f1']:.4f}  AUC = {m['auc']:.4f}  ({duree:.1f} s)")
        return m


def main():
    demarrer_mlflow()
    X_tr, y_tr, X_te, y_te, _ = charger()

    lp = P["logistique"]
    logit = make_pipeline(StandardScaler(), LogisticRegression(C=lp["C"], max_iter=lp["max_iter"]))
    # Pipeline (normalisation + logistique) : cloudpickle, comme le modèle AutoML du TP05
    m_logit = entrainer("logistique", logit, lp, X_tr, y_tr, X_te, y_te,
                        {"serialization_format": "cloudpickle"})

    fp = P["foret"]
    foret = RandomForestClassifier(n_estimators=fp["n_estimators"], max_depth=fp["max_depth"],
                                   random_state=P["random_state"], n_jobs=-1)
    # Forêt : format skops, comme au TP2 (seul type à autoriser explicitement : l'arbre)
    m_foret = entrainer(f"foret-{fp['n_estimators']}-{fp['max_depth']}", foret, fp, X_tr, y_tr, X_te, y_te,
                        {"skops_trusted_types": ["sklearn.tree._tree.Tree"]})

    json.dump({"f1": round(m_foret["f1"], 4), "f1_logistique": round(m_logit["f1"], 4),
               "auc": round(m_foret["auc"], 4)}, open("reports/metrics.json", "w"), indent=2)


if __name__ == "__main__":
    main()
