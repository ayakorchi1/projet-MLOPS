"""Étape DVC « preparer » : variables, retrait des fuites, découpage par commune.

v1 = écoles seules (région + mots de l'adresse) ; v2 = v1 + indicateurs HCP de la commune.
Sorties : data/processed/train.csv, data/processed/test.csv, data/processed/features.json
"""
import json
from pathlib import Path

import pandas as pd
import yaml
from sklearn.model_selection import GroupShuffleSplit

from variables import HCP_COLS, construire

P = yaml.safe_load(open("params.yaml"))
CIBLE = P["cible"]


def main():
    df = pd.read_csv("data/interim/ecoles_hcp.csv")
    # Les écoles sans commune HCP sont presque toutes urbaines : les garder créerait une fuite
    # (« valeur manquante » = urbain). On les retire, et on le dit dans la Model Card.
    df = df[df["code"].notna()].reset_index(drop=True)
    df["code"] = df["code"].astype("int64").astype(str)
    df[HCP_COLS] = df[HCP_COLS].fillna(df[HCP_COLS].median())

    X = construire(df, P["donnees"]["version"])
    y = df[CIBLE]
    groupes = df["code"].astype(str)  # toutes les écoles d'une commune restent du même côté

    split = GroupShuffleSplit(n_splits=1, test_size=P["test_size"], random_state=P["random_state"])
    i_train, i_test = next(split.split(X, y, groupes))

    Path("data/processed").mkdir(parents=True, exist_ok=True)
    for nom, idx in [("train", i_train), ("test", i_test)]:
        part = X.iloc[idx].copy()
        part[CIBLE] = y.iloc[idx].values
        part["commune"] = groupes.iloc[idx].values
        part.to_csv(f"data/processed/{nom}.csv", index=False)
    json.dump({"version": P["donnees"]["version"], "features": list(X.columns)},
              open("data/processed/features.json", "w"), indent=2)

    # Table des communes pour l'application de test (choisir une commune -> ses indicateurs)
    communes = df.drop_duplicates("code")[["code", "LL_COM", "LL_PROV", "LL_REG"] + HCP_COLS]
    communes.to_csv("data/processed/communes.csv", index=False)
    print(f"{len(i_train)} écoles d'entraînement, {len(i_test)} de test, {X.shape[1]} variables ({P['donnees']['version']})")


if __name__ == "__main__":
    main()
