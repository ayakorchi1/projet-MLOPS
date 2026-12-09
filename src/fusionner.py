"""Étape DVC « fusionner » : relie chaque école à sa commune dans le recensement HCP 2024.

Entrées : data/raw/ecoles.xlsx (data.gov.ma) et data/raw/hcp_rgph2024.xlsx (HCP).
Sortie  : data/interim/ecoles_hcp.csv (une ligne par école, indicateurs de sa commune)
          reports/fusion.json (taux d'appariement, pour le README).
"""
import difflib
import json
import re
import unicodedata
from pathlib import Path

import pandas as pd
import yaml

P = yaml.safe_load(open("params.yaml"))

from variables import MENAGES, POPULATION


def norm(texte: str) -> str:
    """Nom simplifié : sans accents, sans « Commune de », sans (Mun.) / (Arrond.)."""
    s = unicodedata.normalize("NFKD", str(texte)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\((mun\.|arrond\.)\)\s*$", "", s)
    s = re.sub(r"^(prefecture|province)\s*(de\s+l'|de\s+la\s+|des\s+|du\s+|de\s+|d'|:)?\s*", "", s)
    s = re.sub(r"^(commune|arrondissement)\s+(de\s+l'|de\s+la\s+|des\s+|du\s+|de\s+|d')", "", s)
    return re.sub(r"[^a-z0-9]", "", s)


def lire_hcp(fichier: str) -> pd.DataFrame:
    pop = pd.read_excel(fichier, sheet_name="Population", header=None, skiprows=3)
    men = pd.read_excel(fichier, sheet_name="Ménages", header=None, skiprows=2)
    pop = pop[pop[0].notna()].copy()
    men = men[men[0].notna()].copy()
    pop["code"] = pop[0].astype("int64").astype(str)
    men["code"] = men[0].astype("int64").astype(str)

    # La province d'une commune est la dernière ligne « Province / Préfecture » au-dessus d'elle.
    province, provinces = None, []
    for code, nom in zip(pop["code"], pop[1]):
        if len(code) in (4, 5) or str(nom).startswith(("Province", "Préfecture")):
            province = norm(nom)
        provinces.append(province)
    pop["province"] = provinces

    base = pop[["code", 1, "province"] + list(POPULATION)].rename(columns={1: "nom_hcp", **POPULATION})
    base = base.merge(men[["code"] + list(MENAGES)].rename(columns=MENAGES), on="code", how="left")
    base = base[base["code"].str.len() >= 7].copy()           # communes et arrondissements
    for col in list(POPULATION.values()) + list(MENAGES.values()):
        base[col] = pd.to_numeric(base[col], errors="coerce")  # « … » -> valeur manquante
    base["cle"] = base["nom_hcp"].map(norm)
    return base


def apparier(ecoles: pd.DataFrame, hcp: pd.DataFrame) -> pd.Series:
    """Code HCP de la commune de chaque école : même nom dans la même province, sinon nom le plus proche."""
    provinces_hcp = sorted(hcp["province"].dropna().unique())
    codes = []
    for com, prov in zip(ecoles["LL_COM"], ecoles["LL_PROV"]):
        cle, p = norm(com), norm(prov)
        proche = difflib.get_close_matches(p, provinces_hcp, n=1, cutoff=0.5)
        candidats = hcp[hcp["province"] == proche[0]] if proche else hcp
        exact = candidats[candidats["cle"] == cle]
        if exact.empty:
            exact = hcp[hcp["cle"] == cle] if (hcp["cle"] == cle).sum() == 1 else exact
        if exact.empty:
            m = difflib.get_close_matches(cle, candidats["cle"].tolist(), n=1, cutoff=0.75)
            exact = candidats[candidats["cle"] == m[0]] if m else exact
        codes.append(exact["code"].iloc[0] if not exact.empty else None)
    return pd.Series(codes, index=ecoles.index)


def main():
    ecoles = pd.read_excel(P["donnees"]["ecoles"])
    hcp = lire_hcp(P["donnees"]["hcp"])

    # Cible : (Mun.) ou (Arrond.) = commune urbaine ; sans suffixe = commune rurale.
    ecoles[P["cible"]] = (~ecoles["LL_COM"].str.contains(r"\((?:Mun\.|Arrond\.)\)\s*$")).astype(int)
    ecoles["code"] = apparier(ecoles, hcp)

    fusion = ecoles.merge(hcp.drop(columns=["cle", "province"]), on="code", how="left")
    Path("data/interim").mkdir(parents=True, exist_ok=True)
    fusion.to_csv("data/interim/ecoles_hcp.csv", index=False)

    taux = float(fusion["code"].notna().mean())
    Path("reports").mkdir(exist_ok=True)
    json.dump({"ecoles": len(fusion), "appariees": int(fusion["code"].notna().sum()),
               "taux_appariement": round(taux, 4),
               "part_rural": round(float(fusion[P["cible"]].mean()), 4)},
              open("reports/fusion.json", "w"), indent=2)
    print(f"{len(fusion)} écoles, {taux:.1%} reliées à une commune HCP")


if __name__ == "__main__":
    main()
