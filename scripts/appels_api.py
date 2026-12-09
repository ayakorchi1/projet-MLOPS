"""Appelle l'API et affiche les codes HTTP obtenus (blocs I, J, K).

    python scripts/appels_api.py https://localhost:8443 client.pem
    python scripts/appels_api.py http://localhost:8000
"""
import os
import sys

import requests
from dotenv import load_dotenv

load_dotenv(".env")
base = sys.argv[1].rstrip("/")
verify = sys.argv[2] if len(sys.argv) > 2 else True
cle = {"X-API-Key": os.environ["API_KEY"]}
ecole = {"code_commune": "44210101", "adresse": "Avenue Mohammed V"}


def montrer(nom, r):
    print(f"{nom:<38} -> {r.status_code}  {r.text[:110]}")


montrer("GET /health", requests.get(f"{base}/health", verify=verify))
montrer("GET /v1/model-info (bonne cle)", requests.get(f"{base}/v1/model-info", headers=cle, verify=verify))
montrer("POST predict-ecole (bonne cle)", requests.post(f"{base}/v1/predict-ecole", json=ecole, headers=cle, verify=verify))
montrer("POST predict-ecole douar", requests.post(f"{base}/v1/predict-ecole", headers=cle, verify=verify,
                                                 json={"code_commune": "44210101", "adresse": "Douar Ouled Ahmed"}))
montrer("POST predict-ecole SANS cle (401)", requests.post(f"{base}/v1/predict-ecole", json=ecole, verify=verify))
montrer("POST champ inconnu (422)", requests.post(f"{base}/v1/predict-ecole", headers=cle, verify=verify,
                                                 json={**ecole, "milieu": "rural"}))
montrer("POST commune inconnue (404)", requests.post(f"{base}/v1/predict-ecole", headers=cle, verify=verify,
                                                    json={"code_commune": "9999999", "adresse": "Rue 1"}))
codes = [requests.post(f"{base}/v1/predict-ecole", json=ecole, headers=cle, verify=verify).status_code
         for _ in range(25)]
# 2 processus (workers) = 2 compteurs : il faut plus de 2 x 10 appels pour voir des 429
print(f"{'25 appels de suite (limite 10/min)':<38} -> {codes}")
