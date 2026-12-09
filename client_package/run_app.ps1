Set-Location $PSScriptRoot
$vpy = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $vpy)) { Write-Host "Run install.ps1 first." -ForegroundColor Red; exit 1 }
& $vpy -m streamlit run app.py
