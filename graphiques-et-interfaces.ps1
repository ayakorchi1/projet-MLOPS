# ETAPE 7 : graphiques des modeles + interfaces MLflow, Prefect, Docker Desktop et application
# Journal : logs\etape7.log
$ErrorActionPreference = "Continue"
$projet = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projet
New-Item -ItemType Directory logs -Force | Out-Null
Start-Transcript -Path "logs\etape7.log" -Force | Out-Null
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
& ".venv\Scripts\Activate.ps1"

function N {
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

Titre "1. Interface MLflow (port 5000)"
if (-not (Attendre-Url "http://127.0.0.1:5000" 3)) {
    Fenetre "MLflow (laisser ouvert)" "mlflow server --host 127.0.0.1 --port 5000 --backend-store-uri sqlite:///mlflow.db --default-artifact-root ./mlartifacts"
}
if (Attendre-Url "http://127.0.0.1:5000" 120) { Write-Host "MLflow OK : http://127.0.0.1:5000" } else { Write-Host "ERREUR : MLflow ne repond pas" }

Titre "2. Graphiques des modeles et resume (src/figures.py)"
N python src/figures.py
N python -c "import json; r=json.load(open('reports/resume_modeles.json',encoding='utf-8')); print(json.dumps({k:r[k] for k in ['production','meilleur_f1_tous_modeles','gain_v1_v2','matrice_confusion','flaml']},ensure_ascii=False,indent=1)); [print(m['modele'],m['version'],m['f1'],m['precision'],m['rappel'],m['auc'],m['duree_s']) for m in r['modeles']]"
Get-ChildItem reports\figures | ForEach-Object { Write-Host $_.Name $_.Length }

Titre "3. Tests de l'API (dont les nouvelles routes)"
N python -m pytest -q tests/test_api.py

Titre "4. Interface Prefect (port 4200)"
if (-not (Attendre-Url "http://127.0.0.1:4200/api/health" 3)) { Fenetre "Prefect serveur (laisser ouvert)" "prefect server start" }
if (Attendre-Url "http://127.0.0.1:4200/api/health" 90) { Write-Host "Prefect OK : http://127.0.0.1:4200" } else { Write-Host "ERREUR : Prefect ne repond pas" }

Titre "5. Application de test (port 8002) relancee avec les nouveaux onglets"
Get-NetTCPConnection -LocalPort 8002 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
Start-Sleep 2
Fenetre "Application de test - port 8002 (laisser ouvert)" "uvicorn api.main:app --port 8002"
if (Attendre-Url "http://127.0.0.1:8002/health" 60) {
    Write-Host "Application OK : http://localhost:8002/"
    try { $r = Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:8002/app/resume"; Write-Host "/app/resume ->" $r.StatusCode } catch { Write-Host "/app/resume ERREUR" $_ }
    try { $r = Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:8002/app/figures/shap_importance"; Write-Host "/app/figures/shap_importance ->" $r.StatusCode $r.RawContentLength "octets" } catch { Write-Host "figure ERREUR" $_ }
} else { Write-Host "ERREUR : l'application ne repond pas" }

Titre "6. Docker Desktop"
if (-not (Get-Process "Docker Desktop" -ErrorAction SilentlyContinue)) { Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe" }
for ($i = 0; $i -lt 40; $i++) { docker info 2>$null | Out-Null; if ($LASTEXITCODE -eq 0) { break }; Start-Sleep 3 }
N docker images ecoles-api
N docker ps -a --format "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"

Titre "7. Git : commit et push"
N git add src/figures.py api/main.py api/static/index.html tests/test_api.py reports/figures reports/resume_modeles.json graphiques-et-interfaces.ps1 7-graphiques-et-interfaces.bat
N git commit -q -m "Graphiques des modeles et onglets Modeles / Explicabilite dans l'interface" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -m "Claude-Session: https://claude.ai/code/session_01QoqmxEdvEB4wnh6Cgt9fpq"
N git log --oneline -1
N git push origin HEAD

Titre "8. Ouverture des interfaces dans le navigateur"
Start-Process "http://127.0.0.1:5000/"
Start-Process "http://127.0.0.1:4200/runs"
Start-Process "http://localhost:8002/"
Write-Host "`nTermine. Journal : logs\etape7.log"
Stop-Transcript | Out-Null
Start-Sleep 5
