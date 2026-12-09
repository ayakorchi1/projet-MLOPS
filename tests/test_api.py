"""Tests automatiques de l'API : un test pour le cas normal, un test par erreur attendue.

Prérequis : models/model.pkl, models/meta.json et models/communes.csv (créés par src/promouvoir.py).
    pytest -v
"""
import json
import os
from pathlib import Path

import pandas as pd
import pytest

os.environ["API_KEY"] = "cle-de-test"
os.environ["LIMITE_PAR_MINUTE"] = "1000"

from fastapi.testclient import TestClient  # noqa: E402

from api import main  # noqa: E402

client = TestClient(main.app)
CLE = {"X-API-Key": "cle-de-test"}
COMMUNE = str(pd.read_csv(Path("models/communes.csv"), dtype={"code": str})["code"].iloc[0])
FEATURES = json.load(open("models/meta.json"))["features"]


def une_ligne() -> dict:
    """Une vraie ligne du jeu de test, au format attendu par /v1/predict."""
    test = pd.read_csv("data/processed/test.csv")
    return {k: (int(v) if k.startswith(("mot_", "region_", "adresse_avec")) else float(v))
            for k, v in test[FEATURES].iloc[0].items()}


def test_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["modele_charge"]


def test_application_de_test():
    assert client.get("/").status_code == 200


def test_sans_cle_401():
    assert client.get("/v1/model-info").status_code == 401


def test_mauvaise_cle_401():
    assert client.post("/v1/predict-ecole", headers={"X-API-Key": "fausse"},
                       json={"code_commune": COMMUNE, "adresse": "Douar Ait Ali"}).status_code == 401


def test_model_info():
    r = client.get("/v1/model-info", headers=CLE)
    assert r.status_code == 200 and r.json()["nb_variables"] == len(FEATURES)


def test_predict_ecole():
    r = client.post("/v1/predict-ecole", headers=CLE, json={"code_commune": COMMUNE, "adresse": "Douar Ait Ali"})
    assert r.status_code == 200
    assert 0 <= r.json()["probabilite_rural"] <= 1 and r.json()["rural"] in (0, 1)


def test_predict_variables():
    r = client.post("/v1/predict", headers=CLE, json=une_ligne())
    assert r.status_code == 200


def test_valeur_negative_422():
    ligne = une_ligne()
    ligne["eau_courante"] = -5
    assert client.post("/v1/predict", headers=CLE, json=ligne).status_code == 422


def test_champ_inconnu_422():
    r = client.post("/v1/predict-ecole", headers=CLE,
                    json={"code_commune": COMMUNE, "adresse": "Douar Ait Ali", "milieu": "rural"})
    assert r.status_code == 422


def test_commune_inconnue_404():
    r = client.post("/v1/predict-ecole", headers=CLE, json={"code_commune": "9999999", "adresse": "Douar Ait Ali"})
    assert r.status_code == 404


def test_limite_de_debit_429(monkeypatch):
    monkeypatch.setattr(main, "LIMITE", 3)
    main._appels.clear()
    corps = {"code_commune": COMMUNE, "adresse": "Douar Ait Ali"}
    codes = [client.post("/v1/predict-ecole", headers=CLE, json=corps).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


# ---------- Application de test : routes internes, sans clé côté navigateur ----------
def test_app_sans_cle_200():
    r = client.post("/app/predict-ecole", json={"code_commune": COMMUNE, "adresse": "Douar Ait Ali"})
    assert r.status_code == 200 and r.json()["rural"] in (0, 1)


def test_app_communes():
    r = client.get("/app/communes")
    assert r.status_code == 200 and len(r.json()) > 10


def test_app_limite_par_ip_429(monkeypatch):
    monkeypatch.setattr(main, "LIMITE", 3)
    main._appels.clear()
    corps = {"code_commune": COMMUNE, "adresse": "Douar Ait Ali"}
    codes = [client.post("/app/predict-ecole", json=corps).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


@pytest.fixture(autouse=True)
def remettre_compteur():
    main._appels.clear()
    yield


def test_app_figure_hors_liste_404():
    r = client.get("/app/figures/..%2F.env")
    assert r.status_code == 404


def test_pages_de_l_application():
    for chemin in ["/", "/predire", "/modeles", "/explicabilite", "/methode", "/static/style.css", "/static/app.js"]:
        assert client.get(chemin).status_code == 200, chemin
    assert client.get("/inconnue").status_code == 404


def test_app_ecoles_suggestions():
    code = client.get("/app/communes").json()[0]["code"]
    r = client.get(f"/app/ecoles/{code}")
    assert r.status_code == 200 and isinstance(r.json(), list)
    assert client.get("/app/ecoles/inconnue").json() == []
