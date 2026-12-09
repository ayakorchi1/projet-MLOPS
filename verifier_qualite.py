"""Règle de qualité (quality gate) : utilisée par Prefect et par GitHub Actions.

Code de sortie 1 si le F1 est sous le seuil, ou s'il est si haut qu'on soupçonne une fuite.
"""
import json
import os
import sys

import yaml

P = yaml.safe_load(open("params.yaml"))
seuil = float(os.environ.get("SEUIL_F1", P["seuil_f1"]))   # la CI peut utiliser un seuil plus bas
f1 = json.load(open("reports/metrics.json"))["f1"]

if f1 < seuil:
    print(f"Erreur qualite : F1 = {f1:.3f} | seuil = {seuil}")
    sys.exit(1)
if f1 > P["seuil_fuite"]:
    print(f"Erreur qualite : F1 = {f1:.3f} > {P['seuil_fuite']} : fuite de donnees probable")
    sys.exit(1)
print(f"Qualite OK : F1 = {f1:.3f} (seuil {seuil})")
