# Lance Lumen : installe si besoin, compile l'interface, démarre le serveur sur http://localhost:8000
# Usage : .\start.ps1          (production : interface servie par FastAPI)
#         .\start.ps1 -Dev     (développement : Vite sur :5173 + API avec rechargement)
param([switch]$Dev)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$back = Join-Path $root "backend"
$front = Join-Path $root "frontend"
$py = Join-Path $back ".venv\Scripts\python.exe"

# Variables d'environnement depuis .env
$envFile = Join-Path $root ".env"
if (Test-Path $envFile) {
    Get-Content $envFile | Where-Object { $_ -match '^\s*([A-Z_]+)\s*=\s*(.*)$' } | ForEach-Object {
        [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2].Trim(), "Process")
    }
}

if (-not (Test-Path $py)) {
    Write-Host "Création de l'environnement Python..." -ForegroundColor Cyan
    python -m venv (Join-Path $back ".venv")
    & $py -m pip install -q -r (Join-Path $back "requirements.txt")
}

$needNode = $Dev -or -not (Test-Path (Join-Path $front "dist\index.html"))
if ($needNode -and -not (Test-Path (Join-Path $front "node_modules"))) {
    Write-Host "Installation des dépendances de l'interface..." -ForegroundColor Cyan
    Push-Location $front; npm install; Pop-Location
}

if ($Dev) {
    Start-Process -FilePath $py -ArgumentList "-m", "uvicorn", "app.main:app", "--port", "8000", "--reload" -WorkingDirectory $back
    Push-Location $front; npm run dev; Pop-Location
    exit
}

if (-not (Test-Path (Join-Path $front "dist\index.html"))) {
    Write-Host "Compilation de l'interface..." -ForegroundColor Cyan
    Push-Location $front; npm run build; Pop-Location
}

Write-Host "Lumen démarre sur http://localhost:8000" -ForegroundColor Green
Start-Process "http://localhost:8000"
Push-Location $back
& $py -m uvicorn app.main:app --port 8000
Pop-Location
