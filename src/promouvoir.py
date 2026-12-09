"""Registre MLflow : enregistre les candidats, pose l'alias @production, exporte le modèle pour l'API.

Règle de choix : meilleur F1 ; si deux modèles sont à moins de 0,01 (du bruit), on prend le plus rapide.
Usage :
    python src/promouvoir.py                 # choisit et promeut automatiquement
    python src/promouvoir.py --version 1     # retour arrière : remet l'alias sur la version 1
"""
import argparse
import json
from pathlib import Path

import joblib
import mlflow
from mlflow import MlflowClient

from commun import P, demarrer_mlflow
from exporter_ecoles import exporter as exporter_ecoles


def exporter(nom_modele: str, client: MlflowClient):
    """Copie le modèle @production dans models/ pour l'API et l'image Docker."""
    v = client.get_model_version_by_alias(nom_modele, "production")
    modele = mlflow.sklearn.load_model(f"models:/{nom_modele}@production")
    features = json.load(open("data/processed/features.json"))["features"]
    run = client.get_run(v.run_id)
    Path("models").mkdir(exist_ok=True)
    joblib.dump(modele, "models/model.pkl")
    json.dump({"nom": nom_modele, "version": v.version, "run_id": v.run_id,
               "run_name": run.info.run_name, "f1": run.data.metrics.get("f1"),
               "version_donnees": P["donnees"]["version"], "features": features},
              open("models/meta.json", "w"), indent=2)
    # Table des communes : l'application de test retrouve les indicateurs d'une commune
    Path("models/communes.csv").write_bytes(Path("data/processed/communes.csv").read_bytes())
    exporter_ecoles()  # adresses des écoles connues, pour les suggestions de l'application
    print(f"@production = {nom_modele} v{v.version} ({run.info.run_name}), exporté dans models/")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", help="version à remettre en production (retour arrière)")
    args = parser.parse_args()

    demarrer_mlflow()
    client = MlflowClient()
    nom_modele = P["mlflow"]["modele"]

    if args.version:
        client.set_registered_model_alias(nom_modele, "production", args.version)
        exporter(nom_modele, client)
        return

    runs = json.load(open("reports/runs.json"))
    # Candidats : la forêt manuelle et la meilleure recherche FLAML
    foret = max((k for k in runs if k.startswith("foret")), key=lambda k: runs[k]["f1"])
    flaml = max((k for k in runs if k.startswith("flaml")), key=lambda k: runs[k]["f1"])
    candidats = [foret, flaml]

    versions = {}
    for nom in candidats:
        mv = mlflow.register_model(f"runs:/{runs[nom]['run_id']}/model", nom_modele)
        client.set_model_version_tag(nom_modele, mv.version, "candidat", nom)
        versions[nom] = mv.version

    meilleur = max(candidats, key=lambda k: runs[k]["f1"])
    autre = [k for k in candidats if k != meilleur][0]
    if runs[meilleur]["f1"] - runs[autre]["f1"] < 0.01 and runs[autre]["duree_s"] < runs[meilleur]["duree_s"]:
        meilleur = autre  # écart = bruit : on garde le plus simple / rapide

    client.set_registered_model_alias(nom_modele, "production", versions[meilleur])
    exporter(nom_modele, client)


if __name__ == "__main__":
    main()
