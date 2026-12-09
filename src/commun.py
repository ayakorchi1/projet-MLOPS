"""Fonctions partagées par les scripts d'entraînement."""
import json
import os
from pathlib import Path

import mlflow
import pandas as pd
import yaml
from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score

P = yaml.safe_load(open("params.yaml"))
CIBLE = P["cible"]


def charger():
    tr = pd.read_csv("data/processed/train.csv")
    te = pd.read_csv("data/processed/test.csv")
    X_tr, X_te = tr.drop(columns=[CIBLE, "commune"]), te.drop(columns=[CIBLE, "commune"])
    return X_tr, tr[CIBLE], X_te, te[CIBLE], tr["commune"]


def metriques(modele, X, y) -> dict:
    pred = modele.predict(X)
    proba = modele.predict_proba(X)[:, 1]
    return {"f1": f1_score(y, pred), "precision": precision_score(y, pred),
            "rappel": recall_score(y, pred), "auc": roc_auc_score(y, proba)}


def hash_dvc() -> str:
    """Empreinte DVC des données brutes : relie chaque run à sa version de données."""
    morceaux = []
    for f in sorted(Path("data/raw").glob("*.dvc")):
        morceaux.append(yaml.safe_load(open(f))["outs"][0]["md5"][:8])
    return "-".join(morceaux) or "non-suivi"


def demarrer_mlflow():
    # Le serveur du cours (http://127.0.0.1:5000) sauf si MLFLOW_TRACKING_URI est défini (ex. la CI)
    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", P["mlflow"]["tracking_uri"]))
    mlflow.set_experiment(P["mlflow"]["experience"])


def enregistrer_run(nom: str, info: dict):
    """Garde l'identifiant de chaque run dans reports/runs.json (lu par promouvoir.py)."""
    chemin = Path("reports/runs.json")
    runs = json.load(open(chemin)) if chemin.exists() else {}
    runs[nom] = info
    json.dump(runs, open(chemin, "w"), indent=2)
