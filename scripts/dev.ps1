# Prepara e inicia o AcessaSUS no Windows (desenvolvimento com SQLite).
#   powershell -ExecutionPolicy Bypass -File scripts\dev.ps1            # instala, migra, cria dados de exemplo e sobe o servidor
#   powershell -ExecutionPolicy Bypass -File scripts\dev.ps1 -SemDemo   # sem recriar os dados de exemplo
#   powershell -ExecutionPolicy Bypass -File scripts\dev.ps1 -Testes    # roda lint e testes em vez de subir o servidor
param([switch]$SemDemo, [switch]$Testes)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    $python = if (Get-Command py -ErrorAction SilentlyContinue) { "py" } else { "python" }
    Write-Host "Criando ambiente virtual (.venv)..."
    & $python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Falha ao criar o ambiente virtual. Instale o Python 3.12+ (python.org)." }
}
$py = ".\.venv\Scripts\python.exe"

Write-Host "Instalando dependências..."
& $py -m pip install --disable-pip-version-check -q -r requirements-dev.txt
if ($LASTEXITCODE -ne 0) { throw "Falha ao instalar as dependências." }

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Arquivo .env criado a partir de .env.example (edite-o para configurar o e-mail)."
}

if ($Testes) {
    & ".\.venv\Scripts\ruff.exe" check .
    & ".\.venv\Scripts\ruff.exe" format --check .
    & $py -m pytest -m "not e2e"
    exit $LASTEXITCODE
}

& $py manage.py migrate
if ($LASTEXITCODE -ne 0) { throw "Falha nas migrações." }
if (-not $SemDemo) { & $py manage.py seed_demo }
Write-Host ""
Write-Host "Abra http://localhost:8000  (auditora@exemplo.org / gestor@exemplo.org, senha Demo@AcessaSUS2026)"
& $py manage.py runserver
