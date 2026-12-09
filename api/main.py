"""API REST du classifieur d'écoles (FastAPI).

Routes :
  GET  /                   application de test (page web)          ouverte
  GET  /app/...            routes internes de l'application        sans clé côté navigateur, débit limité par adresse IP
  GET  /health             surveillance                              ouverte
  GET  /v1/model-info      version et F1 du modèle en production     clé d'API
  GET  /v1/communes        liste des communes (pour l'application)   clé d'API
  POST /v1/predict         prédiction à partir des variables         clé d'API + débit limité
  POST /v1/predict-ecole   prédiction à partir d'une commune + adresse  clé d'API + débit limité

Sécurité en couches : HTTPS (au lancement), clé d'API (401), validation Pydantic (422),
limite de débit (429), secrets hors du code, erreurs discrètes, journal sans données sensibles.
L'application de test ne demande pas la clé à l'utilisateur : une clé d'API identifie une application,
pas une personne, et une clé tapée dans une page web n'est plus secrète. La page appelle donc les routes
internes /app/..., servies par le même serveur que le modèle (la clé ne transite jamais par le navigateur)
et limitées à 10 appels par minute et par adresse IP. Les routes /v1/... restent réservées aux
applications clientes munies de la clé.
"""
import json
import logging
import os
import secrets
import sys
import time
import uuid
from collections import defaultdict, deque
from pathlib import Path

import joblib
import pandas as pd
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, create_model

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))
from variables import HCP_COLS, construire  # noqa: E402

load_dotenv(RACINE / ".env")
CLE_API = os.environ["API_KEY"]                          # jamais écrite dans le code ni dans l'image
LIMITE = int(os.environ.get("LIMITE_PAR_MINUTE", "10"))  # appels par minute et par clé
DOSSIER = Path(os.environ.get("DOSSIER_MODELE", RACINE / "models"))

modele = joblib.load(DOSSIER / "model.pkl")               # chargé une seule fois, au démarrage
META = json.load(open(DOSSIER / "meta.json"))
FEATURES = META["features"]
COMMUNES = pd.read_csv(DOSSIER / "communes.csv", dtype={"code": str}).set_index("code")
# Écoles connues par commune (suggestions d'adresse) ; facultatif
ECOLES = {}
if (DOSSIER / "ecoles.csv").exists():
    for _code, _groupe in pd.read_csv(DOSSIER / "ecoles.csv", dtype=str).fillna("").groupby("code"):
        ECOLES[_code] = _groupe[["nom", "adresse"]].to_dict("records")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
journal = logging.getLogger("api")

app = FastAPI(title="API écoles rurales", version=str(META["version"]))


# ---------- Validation des entrées (Pydantic) ----------
def _champ(nom):
    if nom.startswith(("mot_", "region_", "adresse_avec")):
        return (int, Field(ge=0, le=1))
    if nom in ("population", "longueur_adresse"):
        return (float, Field(ge=0))
    if nom in ("taille_menage", "pers_par_piece", "fecondite", "age_mariage"):
        return (float, Field(ge=0, le=100))
    return (float, Field(ge=0, le=100))                   # pourcentages


Variables = create_model("Variables", __config__=ConfigDict(extra="forbid"),
                         **{f: _champ(f) for f in FEATURES})


class Ecole(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code_commune: str = Field(min_length=7, max_length=8, pattern=r"^\d+$")
    adresse: str = Field(min_length=3, max_length=200)


# ---------- Sécurité : clé d'API et limite de débit ----------
def verifier_cle(cle: str | None = Header(default=None, alias="X-API-Key")) -> str:
    if not cle or not secrets.compare_digest(cle, CLE_API):
        raise HTTPException(status_code=401, detail="Cle d'API absente ou invalide")
    return cle


_appels: dict[str, deque] = defaultdict(deque)


def _compter_appel(identifiant: str):
    maintenant = time.time()
    fenetre = _appels[identifiant]
    while fenetre and maintenant - fenetre[0] > 60:
        fenetre.popleft()
    if len(fenetre) >= LIMITE:
        raise HTTPException(status_code=429, detail="Trop d'appels : reessayez dans une minute")
    fenetre.append(maintenant)


def limiter_debit(cle: str = Depends(verifier_cle)) -> str:
    _compter_appel(cle)                                     # 10 appels par minute et par clé
    return cle


def limiter_debit_app(request: Request):
    _compter_appel("app:" + (request.client.host if request.client else "inconnu"))  # par adresse IP


# ---------- Journal de chaque requête (sans clé ni adresse) ----------
@app.middleware("http")
async def journaliser(request: Request, call_next):
    rid, debut = uuid.uuid4().hex[:8], time.time()
    try:
        reponse = await call_next(request)
    except Exception:                                      # erreur discrète : pas de trace Python
        journal.exception("id=%s route=%s erreur interne", rid, request.url.path)
        reponse = JSONResponse(status_code=500, content={"detail": "Erreur interne"})
    journal.info("id=%s route=%s code=%s duree_ms=%.1f modele=v%s", rid, request.url.path,
                 reponse.status_code, (time.time() - debut) * 1000, META["version"])
    reponse.headers["X-Request-ID"] = rid
    return reponse


def _predire(X: pd.DataFrame) -> dict:
    proba = float(modele.predict_proba(X[FEATURES])[0, 1])
    return {"rural": int(proba >= 0.5), "probabilite_rural": round(proba, 4),
            "version_modele": META["version"]}


# ---------- Routes ----------
STATIQUE = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIQUE), name="static")
PAGES = {"": "index.html", "predire": "predire.html", "modeles": "modeles.html",
         "explicabilite": "explicabilite.html", "methode": "methode.html"}


@app.get("/", include_in_schema=False)
def application():
    return FileResponse(STATIQUE / "index.html")


def _route_page(fichier: str):
    return lambda: FileResponse(STATIQUE / fichier)


for _nom, _fichier in PAGES.items():
    if _nom:  # une route explicite par page : /health et /docs ne sont jamais masqués
        app.add_api_route(f"/{_nom}", _route_page(_fichier), methods=["GET"], include_in_schema=False)


@app.get("/health")
def health():
    return {"statut": "ok", "modele_charge": modele is not None}


@app.get("/v1/model-info", dependencies=[Depends(verifier_cle)])
def model_info():
    return _infos_modele()


@app.get("/v1/communes", dependencies=[Depends(verifier_cle)])
def communes():
    return _liste_communes()


@app.post("/v1/predict", dependencies=[Depends(limiter_debit)])
def predict(entree: Variables):
    return _predire(pd.DataFrame([entree.model_dump()]))


def _predire_ecole(ecole: Ecole) -> dict:
    if ecole.code_commune not in COMMUNES.index:
        raise HTTPException(status_code=404, detail="Commune inconnue")
    c = COMMUNES.loc[ecole.code_commune]
    ligne = pd.DataFrame([{"AdresseL": ecole.adresse, "LL_REG": c["LL_REG"], **c[HCP_COLS].to_dict()}])
    X = construire(ligne, META["version_donnees"])
    resultat = _predire(X)
    resultat["commune"] = c["LL_COM"]
    resultat["indicateurs"] = {k: float(c[k]) for k in
                               ("population", "eau_courante", "assainissement", "analphabetisme_10p",
                                "ordures_nature", "bois_energie")}
    return resultat


def _infos_modele() -> dict:
    return {k: META[k] for k in ("nom", "version", "run_name", "f1", "version_donnees")} | {
        "nb_variables": len(FEATURES)}


def _liste_communes() -> list:
    c = COMMUNES.reset_index()[["code", "LL_COM", "LL_PROV", "LL_REG"]]
    return c.rename(columns={"LL_COM": "commune", "LL_PROV": "province", "LL_REG": "region"}).to_dict("records")


@app.post("/v1/predict-ecole", dependencies=[Depends(limiter_debit)])
def predict_ecole(ecole: Ecole):
    return _predire_ecole(ecole)


# ---------- Routes internes de l'application de test (pas de clé demandée à l'utilisateur) ----------
@app.get("/app/model-info", include_in_schema=False)
def app_model_info():
    return _infos_modele()


@app.get("/app/communes", include_in_schema=False)
def app_communes():
    return _liste_communes()


@app.get("/app/ecoles/{code_commune}", include_in_schema=False)
def app_ecoles(code_commune: str):
    """Écoles connues de la commune (nom et adresse), pour suggérer l'adresse."""
    return ECOLES.get(code_commune, [])


@app.post("/app/predict-ecole", include_in_schema=False, dependencies=[Depends(limiter_debit_app)])
def app_predict_ecole(ecole: Ecole):
    return _predire_ecole(ecole)


# ---------- Onglets « Modèles » et « Explicabilité » : métriques et graphiques ----------
RAPPORTS = Path(os.environ.get("DOSSIER_RAPPORTS", RACINE / "reports"))
FIGURES = {  # liste blanche : aucun chemin choisi par le navigateur
    "comparaison_modeles": RAPPORTS / "figures" / "comparaison_modeles.png",
    "v1_v2": RAPPORTS / "figures" / "v1_v2.png",
    "matrice_confusion": RAPPORTS / "figures" / "matrice_confusion.png",
    "flaml_recherche": RAPPORTS / "figures" / "flaml_recherche.png",
    "shap_importance": RAPPORTS / "figures" / "shap_importance.png",
    "shap_global": RAPPORTS / "shap_global.png",
    "shap_local": RAPPORTS / "shap_local.png",
}


@app.get("/app/resume", include_in_schema=False)
def app_resume():
    fichier = RAPPORTS / "resume_modeles.json"
    if not fichier.exists():
        raise HTTPException(404, "Résumé absent : lancez python src/figures.py")
    resume = json.load(open(fichier, encoding="utf-8"))
    if (RAPPORTS / "fusion.json").exists():
        resume["fusion"] = json.load(open(RAPPORTS / "fusion.json", encoding="utf-8"))
    resume["figures"] = [nom for nom, chemin in FIGURES.items() if chemin.exists()]
    return resume


@app.get("/app/figures/{nom}", include_in_schema=False)
def app_figure(nom: str):
    chemin = FIGURES.get(nom)
    if chemin is None or not chemin.exists():
        raise HTTPException(404, "Graphique inconnu")
    return FileResponse(chemin, media_type="image/png")
