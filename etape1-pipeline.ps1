# ETAPE 1 : blocs 0.3 a H (MLflow, Git, DVC v1/v2, modeles, FLAML, registre, Prefect, SHAP, tests)
# Journal : logs\etape1.log
$ErrorActionPreference = "Continue"
$projet = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projet
New-Item -ItemType Directory logs -Force | Out-Null
Start-Transcript -Path "logs\etape1.log" -Force | Out-Null
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
& ".venv\Scripts\Activate.ps1"

function N {
    # Lance une commande externe et envoie TOUTE sa sortie (erreurs comprises) dans le journal
    $exe = $args[0]; $reste = @(); if ($args.Count -gt 1) { $reste = $args[1..($args.Count - 1)] }
    & $exe @reste 2>&1 | ForEach-Object { Write-Host "$_" }
}
function Titre($t) { Write-Host "`n===== $t =====" -ForegroundColor Cyan }
function Attendre-Url($url, $secondes) {
    for ($i = 0; $i -lt $secondes; $i += 3) {
        try { Invoke-WebRequest -UseBasicParsing $url -TimeoutSec 3 | Out-Null; return $true } catch { Start-Sleep 3 }
    }
    return $false
}
function Fenetre($titre, $commande) {
    $cmd = "`$host.UI.RawUI.WindowTitle='$titre'; cd '$projet'; .venv\Scripts\Activate.ps1; $commande"
    Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $cmd
}
function Param($ancien, $nouveau) {
    $chemin = Join-Path $projet "params.yaml"
    $texte = [IO.File]::ReadAllText($chemin, [Text.Encoding]::UTF8) -replace $ancien, $nouveau
    [IO.File]::WriteAllText($chemin, $texte, (New-Object Text.UTF8Encoding $false))
}
function Commit($message) { N git add -A; N git commit -q -m $message; N git log --oneline -1 }

Titre "Bloc 0.3 : serveur MLflow"
if (-not (Attendre-Url "http://127.0.0.1:5000" 3)) {
    Fenetre "MLflow (laisser ouvert)" "mlflow server --host 127.0.0.1 --port 5000 --backend-store-uri sqlite:///mlflow.db --default-artifact-root ./mlartifacts"
}
if (Attendre-Url "http://127.0.0.1:5000" 120) { Write-Host "MLflow OK : http://127.0.0.1:5000" } else { Write-Host "ERREUR : MLflow ne repond pas"; Stop-Transcript; Read-Host "Entree"; exit 1 }

Titre "Bloc A : Git"
if (-not (Select-String -Path .gitignore -Pattern "^logs/" -Quiet)) { Add-Content .gitignore "logs/" }
if (-not (git config user.name)) { git config --global user.name "Soukaina" }
if (-not (git config user.email)) { git config --global user.email "soukaina@example.com"; Write-Host "A CHANGER : git config --global user.email <ton email>" }
if (-not (Test-Path .git)) { git init -q; git branch -M main; Commit "Bloc A : structure du projet" }
git status --short | Select-Object -First 5

Titre "Bloc B1 : DVC"
if (-not (Test-Path .dvc)) { dvc init -q }
New-Item -ItemType Directory ..\dvc-stockage -Force | Out-Null
N dvc remote add -d -f stockage ..\dvc-stockage
N dvc add data/raw/ecoles.xlsx data/raw/hcp_rgph2024.xlsx
Commit "Bloc B : donnees suivies par DVC"
N dvc push

Titre "Bloc B3 : donnees v1 (ecoles seules)"
Param "version: v2" "version: v1"
N dvc repro
Get-Content reports/metrics.json
Commit "Donnees v1 : ecoles seules"
N dvc push

Titre "Bloc B3 : donnees v2 (ecoles + HCP)"
Param "version: v1" "version: v2"
N dvc repro
Write-Host "--- dvc metrics diff (v1 -> v2) ---"
N dvc metrics diff
Commit "Donnees v2 : ecoles + HCP"
N dvc push
Write-Host "--- second dvc repro (rien ne doit etre relance) ---"
N dvc repro
Get-Content reports/fusion.json

Titre "Bloc C1 : deux autres forets"
Param "n_estimators: 300" "n_estimators: 500"; Param "max_depth: 12" "max_depth: 16"
N dvc repro entrainer
Param "n_estimators: 500" "n_estimators: 300"; Param "max_depth: 16" "max_depth: 8"
N dvc repro entrainer
Param "max_depth: 8" "max_depth: 12"
N dvc repro entrainer
Commit "Bloc C : trois forets comparees"

Titre "Bloc D : resultats FLAML"
Get-Content reports/automl.json

Titre "Bloc E : registre et alias"
N python src/promouvoir.py
$meta = Get-Content models/meta.json | ConvertFrom-Json
$prod = [int]$meta.version
$autre = if ($prod % 2 -eq 0) { $prod - 1 } else { $prod + 1 }
Write-Host "--- retour arriere : alias sur la version $autre ---"
N python src/promouvoir.py --version $autre
Write-Host "--- retour a la version $prod ---"
N python src/promouvoir.py --version $prod

Titre "Bloc H : SHAP"
N python src/expliquer.py
Get-Content reports/shap.json

Titre "Bloc F : Prefect"
$env:PREFECT_API_URL = "http://127.0.0.1:4200/api"
if (-not (Attendre-Url "http://127.0.0.1:4200/api/health" 3)) { Fenetre "Prefect serveur (laisser ouvert)" "prefect server start" }
if (Attendre-Url "http://127.0.0.1:4200/api/health" 120) {
    prefect config set PREFECT_API_URL=http://127.0.0.1:4200/api | Out-Null
    Write-Host "--- passage complet ---"
    N python flows/pipeline.py --une-fois
    Write-Host "--- echec volontaire : seuil_f1 0.99 ---"
    Param "seuil_f1: 0.80" "seuil_f1: 0.99"
    N python flows/pipeline.py --une-fois
    Param "seuil_f1: 0.99" "seuil_f1: 0.80"
    Write-Host "--- planification cron (fenetre separee) ---"
    Fenetre "Prefect planification (laisser ouvert)" "`$env:PREFECT_API_URL='http://127.0.0.1:4200/api'; python flows/pipeline.py"
} else { Write-Host "ERREUR : Prefect ne repond pas" }

Titre "Tests de l'API (pytest)"
N python -m pytest -v
Commit "Blocs E, F, H : registre, Prefect, SHAP"

Titre "TERMINE"
Write-Host "MLflow : http://127.0.0.1:5000   Prefect : http://127.0.0.1:4200"
Stop-Transcript | Out-Null
Read-Host "Appuyez sur Entree pour fermer"
