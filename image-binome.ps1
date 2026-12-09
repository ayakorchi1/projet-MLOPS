# ETAPE 10 : image Docker 1.2 pour le binome (journal : logs\etape10.log)
$ErrorActionPreference = "Continue"
$projet = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projet
Start-Transcript -Path "logs\etape10.log" -Force | Out-Null
$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
function N { $exe = $args[0]; $reste = @(); if ($args.Count -gt 1) { $reste = $args[1..($args.Count - 1)] }; Write-Host "#### > $($args -join ' ')"; & $exe @reste 2>&1 | ForEach-Object { Write-Host "$_" } }

if (-not (Get-Process "Docker Desktop" -ErrorAction SilentlyContinue)) { Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe" }
for ($i = 0; $i -lt 40; $i++) { docker info 2>$null | Out-Null; if ($LASTEXITCODE -eq 0) { break }; Start-Sleep 3 }

N docker build -t ecoles-api:1.2 .
if ($LASTEXITCODE -ne 0) { Write-Host "ERREUR : construction de l'image"; Stop-Transcript; exit 1 }

Write-Host "#### TEST de l'image sur le port 8003"
N docker rm -f atlas-test
N docker run -d --name atlas-test -p 8003:8000 -e API_KEY=cle-de-test-locale ecoles-api:1.2
$ok = $false
for ($i = 0; $i -lt 30; $i++) { try { Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8003/health -TimeoutSec 3 | Out-Null; $ok = $true; break } catch { Start-Sleep 2 } }
Write-Host "health :" $ok
foreach ($c in "/", "/predire", "/modeles", "/explicabilite", "/methode", "/static/style.css", "/app/resume", "/app/figures/shap_importance", "/app/figures/comparaison_modeles", "/app/ecoles/44210101") {
    try { $r = Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:8003$c"; Write-Host "$c -> $($r.StatusCode) ($($r.RawContentLength) octets)" } catch { Write-Host "$c -> ERREUR $_" }
}
try {
    $r = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8003/app/predict-ecole -ContentType "application/json" -Body '{"code_commune":"30610307","adresse":"DOUAR AIT HSSINE COMMUNE AIT OUALLAL"}'
    Write-Host "prediction -> rural=$($r.rural) probabilite=$($r.probabilite_rural) commune=$($r.commune)"
} catch { Write-Host "prediction ERREUR $_" }
try { Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8003/v1/model-info | Out-Null; Write-Host "/v1 sans cle -> 200 (ANORMAL)" } catch { Write-Host "/v1 sans cle -> refuse (normal) :" $_.Exception.Response.StatusCode.value__ }
N docker rm -f atlas-test

Write-Host "#### Dossier pour-binome"
New-Item -ItemType Directory pour-binome -Force | Out-Null
N docker save -o pour-binome\atlas-ecoles-1.2.tar ecoles-api:1.2
Push-Location pour-binome
N tar -czf atlas-ecoles-1.2.tar.gz atlas-ecoles-1.2.tar
Remove-Item atlas-ecoles-1.2.tar
Pop-Location
Copy-Item lancer-atlas.bat, LISEZ-MOI.txt pour-binome\ -Force
Get-ChildItem pour-binome | ForEach-Object { Write-Host $_.Name ([math]::Round($_.Length / 1MB, 1)) "Mo" }

Write-Host "#### Git"
N git add Dockerfile .dockerignore .gitignore lancer-atlas.bat LISEZ-MOI.txt image-binome.ps1 10-image-binome.bat
N git commit -q -m "Image Docker 1.2 : application en 5 pages, graphiques et adresses des ecoles ; dossier pour le binome" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -m "Claude-Session: https://claude.ai/code/session_01QoqmxEdvEB4wnh6Cgt9fpq"
N git push origin HEAD
Write-Host "#### FIN"
Stop-Transcript | Out-Null
Start-Process explorer.exe (Join-Path $projet "pour-binome")
