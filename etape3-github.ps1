# ETAPE 3 : Model Card, verification Prefect, publication GitHub (bloc G) et demonstration CI rouge puis verte
# Journal : logs\etape3.log
$ErrorActionPreference = "Continue"
$projet = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projet
New-Item -ItemType Directory logs -Force | Out-Null
Start-Transcript -Path "logs\etape3.log" -Force | Out-Null
$env:PYTHONUTF8 = "1"
$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User") + ";" + $env:Path
& ".venv\Scripts\Activate.ps1"

function N {
    $exe = $args[0]; $reste = @(); if ($args.Count -gt 1) { $reste = $args[1..($args.Count - 1)] }
    & $exe @reste 2>&1 | ForEach-Object { Write-Host "$_" }
}
function Titre($t) { Write-Host "`n===== $t =====" -ForegroundColor Cyan }

Titre "Verification Prefect : derniers runs du flow"
$env:PREFECT_API_URL = "http://127.0.0.1:4200/api"
N prefect flow-run ls --limit 10

Titre "Model Card et .gitignore"
if (-not (Select-String -Path .gitignore -Pattern "^\.pytest_cache" -Quiet)) { Add-Content .gitignore ".pytest_cache/" }
N git rm -r -q --cached .pytest_cache
N git add -A
N git commit -q -m "Model Card completee avec les resultats"
N git log --oneline -3

Titre "Bloc G1 : publication sur GitHub"
$url = "https://github.com/ayakorchi1/projet-MLOPS.git"
git remote get-url origin *> $null
if ($LASTEXITCODE -eq 0) { N git remote set-url origin $url } else { N git remote add origin $url }
N git branch -M main
N git fetch origin
git rev-parse --verify origin/main *> $null
if ($LASTEXITCODE -eq 0) {
    Write-Host "Le depot GitHub contient deja des commits : fusion (nos fichiers gardent la priorite)"
    N git pull origin main --allow-unrelated-histories --no-edit -X ours
}
N git push -u origin main
if ($LASTEXITCODE -ne 0) { Write-Host "ERREUR : push refuse (connexion GitHub ?)"; Stop-Transcript; Read-Host "Entree"; exit 1 }

Titre "Bloc G2 : test casse expres -> CI rouge"
$chemin = Join-Path $projet "tests\test_api.py"
$texte = [IO.File]::ReadAllText($chemin)
[IO.File]::WriteAllText($chemin, $texte.Replace("assert codes == [200, 200, 200, 429]", "assert codes == [200, 200, 429, 429]"))
N git commit -q -am "Demo CI : test de limite de debit casse expres"
N git push
Start-Sleep 20

Titre "Bloc G2 : git revert -> CI verte"
N git revert --no-edit HEAD
N git push
N git log --oneline -6

Titre "TERMINE"
Write-Host "Onglet Actions : https://github.com/ayakorchi1/projet-MLOPS/actions"
Stop-Transcript | Out-Null
Read-Host "Appuyez sur Entree pour fermer"
