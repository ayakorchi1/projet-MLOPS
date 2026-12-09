"""Étape DVC « automl » : FLAML cherche la famille et les réglages qui maximisent le F1.

- même découpage que entrainer.py (le test n'est jamais vu pendant la recherche) ;
- validation croisée PAR COMMUNE (split_type="group") pour ne pas tricher ;
- deux budgets de temps, un run MLflow chacun ;
- test de non-régression : le modèle extrait donne le même F1 que l'objet FLAML.
"""
import json
import time

import mlflow
from flaml import AutoML
from mlflow.models import infer_signature
from sklearn.metrics import f1_score

from commun import P, charger, demarrer_mlflow, enregistrer_run, hash_dvc, metriques


def main():
    demarrer_mlflow()
    X_tr, y_tr, X_te, y_te, groupes = charger()
    resultats = {}

    for budget in P["automl"]["budgets"]:
        nom = f"flaml-{budget}s"
        journal = f"reports/flaml_{budget}s.log"
        with mlflow.start_run(run_name=nom) as run:
            automl = AutoML(mlflow_logging=False)  # c'est nous qui traçons dans MLflow (sinon FLAML ferme notre run)
            debut = time.time()
            automl.fit(X_tr, y_tr, task="classification", metric="f1", time_budget=budget,
                       split_type="group", groups=groupes, n_splits=3, seed=P["random_state"],
                       log_file_name=journal, verbose=0,
                       skip_transform=True)     # pas de transformation cachée : le modèle extrait voit les mêmes colonnes
            duree = time.time() - debut

            modele = automl.model.estimator                     # le modèle sous-jacent
            f1_flaml = f1_score(y_te, automl.predict(X_te))
            f1_modele = f1_score(y_te, modele.predict(X_te))
            print(f"{nom} : test de non-régression F1 FLAML = {f1_flaml:.4f} | F1 modèle extrait = {f1_modele:.4f}")
            if abs(f1_flaml - f1_modele) > 1e-6:
                raise SystemExit("Echec du test de non-régression : le modèle extrait ne prédit pas comme FLAML")

            m = metriques(modele, X_te, y_te)
            if m["f1"] > P["seuil_fuite"]:
                print(f"ATTENTION : F1 = {m['f1']:.4f} > {P['seuil_fuite']} -> chercher une fuite de données")

            mlflow.log_params({"outil": "flaml", "budget_s": budget, "famille": automl.best_estimator,
                               **{f"cfg_{k}": v for k, v in automl.best_config.items()}})
            mlflow.log_metrics({**m, "duree_recherche_s": duree})
            mlflow.set_tags({"version_donnees": P["donnees"]["version"], "hash_dvc": hash_dvc(),
                             "famille": automl.best_estimator})
            mlflow.log_artifact(journal)
            signature = infer_signature(X_te, modele.predict_proba(X_te)[:, 1])
            # famille inconnue d'avance (lgbm, xgboost...) : cloudpickle, comme au TP05
            mlflow.sklearn.log_model(modele, name="model", signature=signature, input_example=X_te.head(3),
                                     serialization_format="cloudpickle")

            enregistrer_run(nom, {"run_id": run.info.run_id, "f1": m["f1"], "duree_s": duree,
                                  "famille": automl.best_estimator})
            resultats[nom] = {"famille": automl.best_estimator, "f1": round(m["f1"], 4)}
            print(f"{nom:<12} famille = {automl.best_estimator:<10} F1 = {m['f1']:.4f}")

    json.dump(resultats, open("reports/automl.json", "w"), indent=2)


if __name__ == "__main__":
    main()
