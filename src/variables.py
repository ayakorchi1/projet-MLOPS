"""Construction des variables : partagée par le pipeline et par l'API (aucun réglage lu ici)."""
import unicodedata

import pandas as pd

# Indicateurs HCP gardés (numéro de colonne du fichier HCP -> nom court).
# Volontairement exclus : « Logement rural » (donne la réponse) et les feuilles Urbain / Rural.
POPULATION = {
    2: "population", 4: "pct_hommes", 6: "age_0_4", 7: "age_5_9", 21: "age_75_plus",
    24: "pct_maries", 27: "age_mariage", 28: "fecondite", 30: "handicap",
    32: "scolarisation_6_11", 34: "analphabetisme_10p", 40: "lit_anglais", 41: "lit_francais",
    42: "aucun_niveau", 47: "niveau_superieur", 49: "tachelhit", 50: "tamazight", 51: "tarifit",
    56: "taux_activite", 57: "taux_chomage", 60: "independants", 61: "salaries_public",
    62: "salaries_prive", 63: "aides_familiaux",
}
MENAGES = {
    4: "taille_menage", 6: "villa", 7: "appartement", 8: "maison_marocaine", 9: "bidonville",
    12: "pers_par_piece", 13: "proprietaires", 14: "locataires", 22: "piece_eau",
    23: "electricite", 24: "eau_courante", 25: "assainissement", 26: "fosse_septique",
    28: "bac_ordures", 30: "ordures_nature", 35: "bois_energie",
}
HCP_COLS = list(POPULATION.values()) + list(MENAGES.values())

# Mots de l'adresse (en français) qui décrivent le lieu, sans citer la commune.
MOTS = {
    "mot_douar": ["douar", "dr "], "mot_rue": ["rue", "zenkat"], "mot_hay": ["hay ", "quartier", "qu "],
    "mot_avenue": ["avenue", "av ", "bd", "boulevard"], "mot_lotissement": ["lotissement", "lot ", "residence"],
    "mot_route": ["route", "km", "piste"], "mot_centre": ["centre", "center"], "mot_cite": ["cite", "secteur"],
}
REGIONS = ["Casablanca-Settat", "Marrakech-Safi", "Fès-Meknès", "Tanger-Tetouan-Al Hoceima",
           "Rabat-Salé-Kénitra", "Souss-Massa", "Oriental", "Drâa-Tafilalet", "Béni Mellal-Khénifra",
           "Guelmim-Oued Noun", "Laayoune-Sakia El Hamra", "Eddakhla-Oued Eddahab"]


def simple(texte) -> str:
    return " " + unicodedata.normalize("NFKD", str(texte)).encode("ascii", "ignore").decode().lower() + " "


def variables_adresse(adresses: pd.Series) -> pd.DataFrame:
    a = adresses.map(simple)
    out = pd.DataFrame({nom: a.map(lambda s, m=mots: int(any(x in s for x in m))) for nom, mots in MOTS.items()})
    out["adresse_avec_numero"] = a.str.contains(r"\d").astype(int)
    out["longueur_adresse"] = a.str.len()
    return out


def construire(df: pd.DataFrame, version: str) -> pd.DataFrame:
    """df doit avoir AdresseL, LL_REG et (pour v2) les colonnes HCP_COLS."""
    X = variables_adresse(df["AdresseL"].reset_index(drop=True))
    for i, r in enumerate(REGIONS):
        X[f"region_{i + 1:02d}"] = (df["LL_REG"].reset_index(drop=True) == r).astype(int)
    if version == "v2":
        X = pd.concat([X, df[HCP_COLS].reset_index(drop=True)], axis=1)
    return X
