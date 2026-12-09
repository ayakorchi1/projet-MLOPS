"""Explicabilité du modèle @production avec SHAP, archivée dans MLflow.

- global : graphique beeswarm (quels indicateurs comptent le plus) ;
- local  : graphique waterfall d'une école rurale du test, avec sa phrase d'explication ;
- comparaison avec les coefficients de la régression logistique.
"""
import json

import matplotlib
import mlflow
import numpy as np
import pandas as pd
import shap

from commun import P, charger, demarrer_mlflow

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def explicateur(modele, X_fond):
    if hasattr(modele, "feature_importances_"):          # forêt, LightGBM, XGBoost...
        return shap.TreeExplainer(modele)
    return shap.Explainer(lambda X: modele.predict_proba(X)[:, 1], X_fond)  # autres modèles


def classe_positive(valeurs):
    return valeurs[:, :, 1] if len(valeurs.shape) == 3 else valeurs


def main():
    demarrer_mlflow()
    nom = P["mlflow"]["modele"]
    modele = mlflow.sklearn.load_model(f"models:/{nom}@production")
    X_tr, _, X_te, y_te, _ = charger()
    echantillon = X_te.sample(min(400, len(X_te)), random_state=P["random_state"])

    exp = explicateur(modele, X_tr.sample(200, random_state=P["random_state"]))
    valeurs = classe_positive(exp(echantillon))

    plt.figure()
    shap.plots.beeswarm(valeurs, max_display=12, show=False)
    plt.savefig("reports/shap_global.png", bbox_inches="tight", dpi=120)
    plt.close("all")

    # Une école rurale bien classée, pour l'explication locale
    proba = modele.predict_proba(echantillon)[:, 1]
    i = int(np.argmax(np.where(y_te.loc[echantillon.index] == 1, proba, -1)))
    plt.figure()
    shap.plots.waterfall(valeurs[i], max_display=10, show=False)
    plt.savefig("reports/shap_local.png", bbox_inches="tight", dpi=120)
    plt.close("all")

    contrib = pd.Series(valeurs[i].values, index=echantillon.columns).sort_values(ascending=False)
    top = contrib.head(3).index.tolist()
    phrase = (f"Cette école est classée rurale (probabilité {proba[i]:.2f}) surtout à cause de : "
              + ", ".join(f"{c} = {echantillon.iloc[i][c]:g}" for c in top) + ".")
    importance = pd.Series(np.abs(valeurs.values).mean(axis=0), index=echantillon.columns)
    resume = {"top_global": importance.sort_values(ascending=False).head(8).round(4).to_dict(),
              "explication_locale": phrase}
    json.dump(resume, open("reports/shap.json", "w"), indent=2, ensure_ascii=False)

    with mlflow.start_run(run_name="explications-production"):
        mlflow.set_tag("modele_explique", f"{nom}@production")
        mlflow.log_artifact("reports/shap_global.png")
        mlflow.log_artifact("reports/shap_local.png")
        mlflow.log_artifact("reports/shap.json")
    print(phrase)


if __name__ == "__main__":
    main()
