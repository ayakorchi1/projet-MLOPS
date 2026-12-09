# ETAPE 9 : sorties de commandes pour le rapport (journal : logs\etape9.log)
$ErrorActionPreference = "Continue"
$projet = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projet
Start-Transcript -Path "logs\etape9.log" -Force | Out-Null
$env:PYTHONUTF8 = "1"
$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
& ".venv\Scripts\Activate.ps1"
function N { $exe = $args[0]; $reste = @(); if ($args.Count -gt 1) { $reste = $args[1..($args.Count - 1)] }; Write-Host "#### > $($args -join ' ')"; & $exe @reste 2>&1 | ForEach-Object { Write-Host "$_" } }
N git log --oneline
N dvc dag
N dvc status
N dvc metrics show
N python -m pytest -v -p no:cacheprovider tests/test_api.py
N docker images ecoles-api
N kubectl config current-context
N kubectl get deployment ecoles-api -o wide
N kubectl get pods -l app=ecoles-api -o wide
N kubectl get service ecoles-api
N kubectl rollout history deployment/ecoles-api
N git add api/static/index.html sorties-terminal.ps1 9-sorties-terminal.bat
N git commit -q -m "Titre de l'accueil : espace insecable avant le point d'interrogation" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -m "Claude-Session: https://claude.ai/code/session_01QoqmxEdvEB4wnh6Cgt9fpq"
N git push origin HEAD
Write-Host "#### FIN"
Stop-Transcript | Out-Null
