# ETAPE 8 : nouvelle application en plusieurs pages (tests, relance sur le port 8002, commit et push)
# Journal : logs\etape8.log
$ErrorActionPreference = "Continue"
$projet = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projet
Start-Transcript -Path "logs\etape8.log" -Force | Out-Null
$env:PYTHONUTF8 = "1"
$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
& ".venv\Scripts\Activate.ps1"
function N { $exe = $args[0]; $reste = @(); if ($args.Count -gt 1) { $reste = $args[1..($args.Count - 1)] }; & $exe @reste 2>&1 | ForEach-Object { Write-Host "$_" } }
function Attendre-Url($url, $secondes) { for ($i = 0; $i -lt $secondes; $i += 3) { try { Invoke-WebRequest -UseBasicParsing $url -TimeoutSec 3 | Out-Null; return $true } catch { Start-Sleep 3 } }; return $false }

Write-Host "===== Adresses des ecoles (models/ecoles.csv) ====="
N python src/exporter_ecoles.py
Write-Host "===== Tests ====="
N python -m pytest -q tests/test_api.py

Write-Host "===== Relance de l'application (port 8002) ====="
Get-NetTCPConnection -LocalPort 8002 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
Start-Sleep 2
$cmd = "`$host.UI.RawUI.WindowTitle='Atlas des ecoles - port 8002 (laisser ouvert)'; cd '$projet'; .venv\Scripts\Activate.ps1; uvicorn api.main:app --port 8002"
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $cmd
if (Attendre-Url "http://127.0.0.1:8002/health" 60) {
    foreach ($c in "/", "/predire", "/modeles", "/explicabilite", "/methode", "/static/style.css", "/health", "/app/ecoles/44210101") {
        try { $r = Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:8002$c"; Write-Host "$c -> $($r.StatusCode)" } catch { Write-Host "$c -> ERREUR $_" }
    }
} else { Write-Host "ERREUR : l'application ne repond pas" }

Write-Host "===== Git ====="
N git add api tests src/exporter_ecoles.py src/promouvoir.py site-pages.ps1 8-site-pages.bat
N git commit -q -m "Suggestions des adresses des ecoles de la commune choisie" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -m "Claude-Session: https://claude.ai/code/session_01QoqmxEdvEB4wnh6Cgt9fpq"
N git log --oneline -1
N git push origin HEAD
Start-Process "http://localhost:8002/"
Write-Host "Termine."
Stop-Transcript | Out-Null
Start-Sleep 4
