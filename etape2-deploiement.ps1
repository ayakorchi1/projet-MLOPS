# ETAPE 2 : blocs I a K (API HTTPS + application de test, Docker, Kubernetes avec kind)
# Prerequis : etape 1 terminee (models\model.pkl existe). Journal : logs\etape2.log
$ErrorActionPreference = "Continue"
$projet = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projet
New-Item -ItemType Directory logs -Force | Out-Null
Start-Transcript -Path "logs\etape2.log" -Force | Out-Null
$env:PYTHONUTF8 = "1"
# PATH de Windows (kind, kubectl) PUIS le Python du projet en premier
$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User") + ";" + $env:Path
& ".venv\Scripts\Activate.ps1"
$env:API_KEY = ((Get-Content .env | Select-String "^API_KEY=").ToString().Split("=", 2))[1]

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

if (-not (Test-Path models\model.pkl)) { Write-Host "ERREUR : lancez d'abord l'etape 1"; Stop-Transcript; Read-Host "Entree"; exit 1 }

Titre "Complement bloc E : retour arriere dans le registre"
N python src/promouvoir.py --version 2
N python src/promouvoir.py --version 1

Titre "Tests de l'API (pytest)"
N python -m pytest -v

Titre "Bloc I : API en HTTPS"
if (-not (Test-Path server.pem)) { python -m trustme }
$cmd = "`$host.UI.RawUI.WindowTitle='API HTTPS (laisser ouvert)'; cd '$projet'; .venv\Scripts\Activate.ps1; uvicorn api.main:app --port 8443 --workers 2 --ssl-keyfile server.key --ssl-certfile server.pem"
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $cmd
Start-Sleep 12
N python scripts/appels_api.py https://localhost:8443 client.pem
Write-Host "Application de test : https://localhost:8443/  (cle d'API dans le fichier .env)"

Titre "Bloc J : Docker"
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Demarrage de Docker Desktop..."
    Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"
    for ($i = 0; $i -lt 60; $i++) { Start-Sleep 5; docker info *> $null; if ($LASTEXITCODE -eq 0) { break } }
}
docker info *> $null
if ($LASTEXITCODE -ne 0) { Write-Host "ERREUR : Docker ne demarre pas"; Stop-Transcript; Read-Host "Entree"; exit 1 }
N docker build -t ecoles-api:1.0 .
docker rm -f ecoles-api *> $null
N docker run -d --name ecoles-api -p 8001:8000 -e API_KEY=$env:API_KEY ecoles-api:1.0
if (Attendre-Url "http://localhost:8001/health" 60) {
    N python scripts/appels_api.py http://localhost:8001
    Write-Host "--- utilisateur dans le conteneur ---"; docker exec ecoles-api whoami
    Write-Host "--- cle dans l'historique de l'image ? (rien = bien) ---"; docker history --no-trunc ecoles-api:1.0 | Select-String $env:API_KEY
    N docker logs --tail 8 ecoles-api
} else { Write-Host "ERREUR : le conteneur ne repond pas"; docker logs ecoles-api }
docker rm -f ecoles-api | Out-Null

Titre "Bloc K : Kubernetes avec kind"
$clusters = kind get clusters 2>$null
if (-not ($clusters -match "tp-mlops")) { kind create cluster --name tp-mlops }
N kind load docker-image ecoles-api:1.0 --name tp-mlops
kubectl delete secret api-secret --ignore-not-found | Out-Null
N kubectl create secret generic api-secret --from-literal=API_KEY=$env:API_KEY
N kubectl apply -f k8s/
N kubectl rollout status deployment/ecoles-api --timeout=180s
N kubectl get pods -o wide

Write-Host "--- auto-reparation : suppression d'un pod ---"
$pod = (kubectl get pods -l app=ecoles-api -o name | Select-Object -First 1)
N kubectl delete $pod
Start-Sleep 15
N kubectl get pods

Write-Host "--- mise a l'echelle : 4 pods ---"
N kubectl scale deployment ecoles-api --replicas=4
N kubectl rollout status deployment/ecoles-api --timeout=180s
N kubectl get pods

Write-Host "--- mise a jour progressive vers 1.1 ---"
N docker tag ecoles-api:1.0 ecoles-api:1.1
N kind load docker-image ecoles-api:1.1 --name tp-mlops
N kubectl set image deployment/ecoles-api api=ecoles-api:1.1
N kubectl rollout status deployment/ecoles-api --timeout=180s
N kubectl rollout history deployment/ecoles-api

Write-Host "--- retour arriere ---"
N kubectl rollout undo deployment/ecoles-api
N kubectl rollout status deployment/ecoles-api --timeout=180s
N kubectl get deployment ecoles-api -o wide

Write-Host "--- appel par le Service ---"
$pf = Start-Process kubectl -ArgumentList "port-forward", "service/ecoles-api", "8081:80" -PassThru -WindowStyle Hidden
Start-Sleep 6
N python scripts/appels_api.py http://localhost:8081
Stop-Process -Id $pf.Id -ErrorAction SilentlyContinue

N git add -A; git commit -q -m "Blocs I, J, K : API, Docker, Kubernetes"; git log --oneline -1

Titre "TERMINE"
Write-Host "Le cluster tp-mlops tourne toujours (pour vos captures). Pour le supprimer : kind delete cluster --name tp-mlops"
Write-Host "Application dans le cluster : kubectl port-forward service/ecoles-api 8081:80  puis http://localhost:8081/"
Stop-Transcript | Out-Null
Read-Host "Appuyez sur Entree pour fermer"
