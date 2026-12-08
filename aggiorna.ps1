# Aggiorna la dashboard con un nuovo export di Letterboxd, dall'inizio alla pubblicazione.
#
# Uso (da PowerShell, nella cartella del progetto):
#   .\aggiorna.ps1                      # prende lo ZIP letterboxd-*-utc.zip piu' recente in Download
#   .\aggiorna.ps1 C:\percorso\file.zip # oppure uno ZIP preciso
#
# Se un passo fallisce (test dbt compresi) lo script si ferma e non pubblica niente.

param([string]$Zip)

$ErrorActionPreference = "Continue"   # gli errori dei comandi esterni si controllano con $LASTEXITCODE
$Root = $PSScriptRoot
$Venv = "C:\venvs\letterboxd\Scripts"
$Py   = Join-Path $Venv "python.exe"
$Dbt  = Join-Path $Venv "dbt.exe"

function Step([string]$Name, [scriptblock]$Cmd) {
    Write-Host ""
    Write-Host "== $Name" -ForegroundColor Cyan
    & $Cmd
    if ($LASTEXITCODE -ne 0) {
        Write-Host "ERRORE in '$Name': mi fermo, il sito non viene toccato." -ForegroundColor Red
        Pop-Location -ErrorAction SilentlyContinue
        exit 1
    }
}

if (-not (Test-Path $Py)) {
    Write-Host "Non trovo l'ambiente Python in $Venv" -ForegroundColor Red
    exit 1
}

# 1. ZIP dell'export
if (-not $Zip) {
    $found = Get-ChildItem "$env:USERPROFILE\Downloads" -Filter "letterboxd-*-utc.zip" -ErrorAction SilentlyContinue |
             Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $found) {
        Write-Host "Nessun file letterboxd-*-utc.zip in Download. Scaricalo da Letterboxd: Settings > Data > Export your data." -ForegroundColor Red
        exit 1
    }
    $Zip = $found.FullName
}
Write-Host "Export: $Zip"

# 2. Estrazione nella cartella degli export (accanto al progetto); ingest.py prende il piu' recente
$Name = [IO.Path]::GetFileNameWithoutExtension($Zip)
$Dest = Join-Path (Split-Path $Root -Parent) "exports\$Name"
if (Test-Path $Dest) {
    Write-Host "Gia' estratto in $Dest"
} else {
    Expand-Archive -Path $Zip -DestinationPath $Dest
    Write-Host "Estratto in $Dest"
}

Set-Location $Root

# 3. Pipeline
Step "Ingestione export"          { & $Py pipeline\ingest.py }
Step "ID TMDB da Letterboxd"      { & $Py pipeline\resolve_letterboxd.py }
Step "Arricchimento TMDB"         { & $Py pipeline\enrich_tmdb.py }
Push-Location transform
Step "dbt build (modelli + test)" { & $Dbt build }
Pop-Location
Step "Export JSON e Parquet"      { & $Py pipeline\export.py }

# 4. Pubblicazione: solo i dati della pagina
Write-Host ""
Write-Host "== Pubblicazione" -ForegroundColor Cyan
git add web/data
git diff --cached --quiet
if ($LASTEXITCODE -eq 0) {
    Write-Host "Nessun dato cambiato: niente da pubblicare." -ForegroundColor Yellow
    exit 0
}
$Today = Get-Date -Format "yyyy-MM-dd"
git commit -m "Dati aggiornati al $Today"
git push
if ($LASTEXITCODE -ne 0) {
    Write-Host "Push non riuscito: i dati sono nel commit locale, riprova con 'git push'." -ForegroundColor Red
    exit 1
}
Write-Host ""
Write-Host "Fatto. Tra un paio di minuti: https://cosimode.github.io/letterboxd" -ForegroundColor Green
