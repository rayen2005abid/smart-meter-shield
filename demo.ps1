# Lance le démonstrateur complet : API + tableau de bord sur http://127.0.0.1:8000
# Le mode « sans protection » (comparaison avec et sans Shield) est activé pour la démonstration.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path "dashboard\dist\technique.html")) {
    Write-Host "Compilation du tableau de bord..."
    Push-Location dashboard
    npm install --no-audit --no-fund
    npm run build
    Pop-Location
}

$env:SMS_MODE_DEMO = "1"
Write-Host "Plateforme : http://127.0.0.1:8000  (Ctrl+C pour arrêter)"
Write-Host "Vue technique : http://127.0.0.1:8000/technique"
& .\.venv\Scripts\python.exe -m api
