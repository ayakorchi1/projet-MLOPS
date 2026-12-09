"""Liste des écoles connues par commune (nom + adresse), pour les suggestions d'adresse de l'application.

Écrit models/ecoles.csv à partir de data/interim/ecoles_hcp.csv (sortie de l'étape « fusionner »).
Seules les écoles rattachées à une commune du recensement sont gardées.
"""
from pathlib import Path

import pandas as pd


def exporter(source="data/interim/ecoles_hcp.csv", cible="models/ecoles.csv"):
    df = pd.read_csv(source, usecols=["code", "NOM_ETABL", "AdresseL"]).dropna(subset=["code"])
    df["code"] = df["code"].astype(float).astype(int).astype(str)
    df = df.rename(columns={"NOM_ETABL": "nom", "AdresseL": "adresse"})
    df["nom"] = df["nom"].fillna("").str.strip()
    df["adresse"] = df["adresse"].fillna("").str.strip()
    df = df[df["adresse"] != ""].drop_duplicates(["code", "adresse"]).sort_values(["code", "adresse"])
    Path(cible).parent.mkdir(exist_ok=True)
    df[["code", "nom", "adresse"]].to_csv(cible, index=False)
    print(f"{len(df)} adresses d'écoles exportées dans {cible}")


if __name__ == "__main__":
    exporter()
