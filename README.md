# Projet MLOps – École rurale ou urbaine ?

Prédire si une école publique primaire marocaine est en **milieu rural** à partir du profil
socio-économique de sa commune (recensement HCP 2024) et des mots de son adresse.
Le projet reprend toutes les techniques des TP1 à TP09, de Git à Kubernetes, et fournit une
**application de test** dans le navigateur.

| | |
|---|---|
| Données 1 | Liste des établissements publics primaires, juillet 2026 (data.gov.ma) : 7 963 écoles |
| Données 2 | Indicateurs démographiques et socioéconomiques RGPH 2024 par commune (HCP) : 1 734 communes |
| Cible | `rural` = 1 si la commune n'est ni une municipalité (Mun.) ni un arrondissement (Arrond.) |
| Métrique | F1 sur la classe « rural » |
| Découpage | 75 % / 25 % **par commune** (toutes les écoles d'une commune du même côté) |

Mesuré pendant la préparation (forêt 300/12) : F1 ≈ 0,92 avec les écoles seules (v1) et ≈ 0,98
avec les indicateurs HCP (v2). Vos valeurs exactes sortiront de MLflow.

Toutes les commandes sont pour **Windows PowerShell** (comme le TP09). Linux / macOS :
`source .venv/bin/activate`, `curl` au lieu de `curl.exe`, `export VAR=...` au lieu de `$env:VAR = "..."`.

---

## Bloc 0 – Environnement et serveur MLflow (10 min)
```powershell
cd $HOME\Documents\mlops-workspace\projet-mlops
py -3.13 -m venv --prompt mlops .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env          # puis mettez une vraie clé dans .env
$env:API_KEY = (Get-Content .env | Select-String "API_KEY").ToString().Split("=")[1]
```
Terminal 2 (laissez-le ouvert tout le projet) :
```powershell
.venv\Scripts\Activate.ps1
mlflow server --host 127.0.0.1 --port 5000 `
  --backend-store-uri sqlite:///mlflow.db `
  --default-artifact-root ./mlartifacts
```

## Bloc A – Git et GitHub (5 min)
```powershell
git init
git add .
git commit -m "Bloc A : structure du projet"
git checkout -b feature/donnees
```
Une branche par bloc, un commit par bloc. Erreur déjà poussée : `git revert <id>`.

## Bloc B – DVC : données versionnées et pipeline (15 min)
```powershell
dvc init
New-Item -ItemType Directory ..\dvc-stockage -Force
dvc remote add -d stockage ..\dvc-stockage
dvc add data/raw/ecoles.xlsx data/raw/hcp_rgph2024.xlsx
git add data/raw/ecoles.xlsx.dvc data/raw/hcp_rgph2024.xlsx.dvc data/raw/.gitignore .dvc/config .dvcignore
git commit -m "Bloc B : donnees suivies par DVC"
dvc push
```
Version **v1** (écoles seules) : dans `params.yaml`, mettez `version: v1`, puis :
```powershell
dvc repro
git add -A; git commit -m "Donnees v1 : ecoles seules"; dvc push
```
Version **v2** (écoles + HCP) : remettez `version: v2`, puis :
```powershell
dvc repro
dvc metrics diff           # gain de F1 entre v1 et v2
git add -A; git commit -m "Donnees v2 : ecoles + HCP"; dvc push
dvc repro                  # « Data and pipelines are up to date » : rien n'est relancé
dvc dag                    # le graphe du pipeline
```
Pipeline (`dvc.yaml`) : **fusionner** (98,9 % des écoles reliées à leur commune HCP) →
**preparer** (variables, retrait des fuites, découpage par commune) → **entrainer** → **automl**.

## Bloc C – MLflow : suivi des expériences (inclus dans `dvc repro`)
`src/entrainer.py` trace une **régression logistique** et une **forêt réglée à la main**
(`params.yaml`, format skops comme au TP2). Chaque run garde paramètres, F1, précision, rappel, AUC,
le hash DVC des données et le modèle avec sa **signature**. Interface : http://127.0.0.1:5000.
Trois forêts à comparer : changez `foret` dans `params.yaml` et relancez `dvc repro`.

## Bloc D – AutoML avec FLAML (inclus dans `dvc repro`)
`src/automl.py` lance deux recherches (30 s et 90 s) avec une validation croisée **par commune**,
vérifie le **test de non-régression** et signale un F1 au-dessus de `seuil_fuite`.
Format cloudpickle (comme au TP05). Résultats : `reports/automl.json` et MLflow.

## Bloc E – Registre MLflow et alias (5 min)
```powershell
python src/promouvoir.py               # enregistre forêt + FLAML, alias @production sur le meilleur
python src/promouvoir.py --version 1   # retour arrière : l'alias revient sur la version 1
python src/promouvoir.py --version 2   # et on revient
```
Règle : meilleur F1 ; écart < 0,01 = bruit, on garde le plus rapide. Le modèle @production est exporté
dans `models/` pour l'API.

## Bloc F – Prefect (10 min)
```powershell
prefect server start                     # terminal 3, interface http://127.0.0.1:4200
python flows/pipeline.py --une-fois      # un passage complet
python flows/pipeline.py                 # planification cron : chaque lundi à 6 h
```
Flow : vérifier les données → `dvc repro` (retries=2) → **règle de qualité** → promouvoir → expliquer.
Échec volontaire : `seuil_f1: 0.99` dans `params.yaml`, relancez : le flow s'arrête, rien n'est promu.

## Bloc G – GitHub Actions (10 min)
Publiez le dépôt sur GitHub. `.github/workflows/ci.yml` se lance à chaque push : il recrée les données
depuis `tests/data/` (2 500 écoles), lance `dvc repro`, la règle de qualité, la promotion et `pytest`.
Cassez un test exprès, poussez (rouge), puis `git revert` (vert).

## Bloc H – SHAP et Model Card (10 min)
```powershell
python src/expliquer.py
```
`reports/shap_global.png` (beeswarm), `reports/shap_local.png` (waterfall d'une école) et la phrase
d'explication (`reports/shap.json`), archivés dans MLflow. Complétez `MODEL_CARD.md`.

## Bloc I – API sécurisée + application de test (15 min)
```powershell
python -m trustme                                     # server.pem, server.key, client.pem
uvicorn api.main:app --port 8443 --workers 2 --ssl-keyfile server.key --ssl-certfile server.pem
```
- **Application de test** : https://localhost:8443/ (acceptez le certificat de test), entrez la clé.
- Documentation interactive : https://localhost:8443/docs
```powershell
curl.exe --cacert client.pem https://localhost:8443/health
curl.exe --cacert client.pem -H "X-API-Key: $env:API_KEY" -H "Content-Type: application/json" `
  -d '{\"code_commune\": \"44210101\", \"adresse\": \"Avenue Mohammed V\"}' https://localhost:8443/v1/predict-ecole
pytest -v
```
Codes à montrer : 200, 401 (sans clé), 422 (valeur invalide, champ inconnu), 404 (commune inconnue),
429 (plus de 10 appels par minute).

## Bloc J – Docker (10 min)
```powershell
docker build -t ecoles-api:1.0 .
docker run -d --name ecoles-api -p 8000:8000 -e API_KEY=$env:API_KEY ecoles-api:1.0
curl.exe http://localhost:8000/health                 # application : http://localhost:8000/
docker logs ecoles-api
docker exec ecoles-api whoami                         # app (pas root)
docker history ecoles-api:1.0 | Select-String API_KEY # ne doit rien afficher
docker rm -f ecoles-api
```

## Bloc K – Kubernetes avec kind (15 min)
```powershell
kind create cluster --name tp-mlops
kind load docker-image ecoles-api:1.0 --name tp-mlops
kubectl create secret generic api-secret --from-literal=API_KEY=$env:API_KEY
kubectl apply -f k8s/
kubectl get pods                                      # 2 pods Running
kubectl port-forward service/ecoles-api 8080:80       # application : http://localhost:8080/
kubectl delete pod <nom-d-un-pod>                     # auto-réparation
kubectl scale deployment ecoles-api --replicas=4      # mise à l'échelle
docker build -t ecoles-api:1.1 .; kind load docker-image ecoles-api:1.1 --name tp-mlops
kubectl set image deployment/ecoles-api api=ecoles-api:1.1
kubectl rollout status deployment/ecoles-api          # mise à jour progressive
kubectl rollout undo deployment/ecoles-api            # retour arrière
kind delete cluster --name tp-mlops                   # à la fin
```

---

## Pièges traités (à expliquer dans le rapport)
1. **Fuites directes retirées** : nom de commune, suffixe (Mun./Arrond.), province, « Logement rural », feuilles Urbain/Rural du HCP.
2. **Fuite par les valeurs manquantes** : les 90 écoles sans commune HCP étaient presque toutes urbaines ; elles sont retirées.
3. **Découpage par commune** (GroupShuffleSplit, et `split_type="group"` dans FLAML) : sinon le modèle reconnaît la commune.
4. **Score très haut** (F1 ≈ 0,98 en v2) : SHAP montre qu'aucune variable ne domine seule (les indicateurs se recoupent). Pas une fuite, mais vérifié.

## Arborescence
```
src/variables.py   variables partagées (pipeline + API)   src/fusionner.py   écoles + HCP
src/preparer.py    fuites, v1/v2, découpage par commune    src/entrainer.py   logistique + forêt (MLflow)
src/automl.py      FLAML                                   src/promouvoir.py  registre, alias, export
src/expliquer.py   SHAP                                    flows/pipeline.py  Prefect
api/main.py        API sécurisée                           api/static/        application de test
tests/test_api.py  tests pytest                            k8s/               Deployment + Service
```
