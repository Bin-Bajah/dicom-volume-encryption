param([switch]$AppOnly)
Set-Location $PSScriptRoot
function Fail($m) { Write-Host ""; Write-Host "ERROR: $m" -ForegroundColor Red; exit 1 }
Write-Host "[1/5] Looking for Python 3.12 ..."
$exe = $null; $pre = @()
if (Get-Command py -ErrorAction SilentlyContinue) { & py -3.12 --version *> $null; if ($LASTEXITCODE -eq 0) { $exe = "py"; $pre = @("-3.12") } }
if (-not $exe -and (Get-Command python -ErrorAction SilentlyContinue)) { $v = (& python --version 2>&1) | Out-String; if ($v -match "Python 3\.12") { $exe = "python" } }
if (-not $exe) { Fail "Python 3.12 was not found. Install it from python.org (tick 'Add python.exe to PATH'), then run this script again." }
Write-Host "[2/5] Creating the private environment (.venv) ..."
if (-not (Test-Path ".venv\Scripts\python.exe")) { & $exe @pre -m venv .venv; if ($LASTEXITCODE -ne 0) { Fail "The environment could not be created." } }
$vpy = (Resolve-Path ".venv\Scripts\python.exe").Path
& $vpy -m pip install --upgrade pip
if ($AppOnly) { Write-Host "[3/5] Skipping PyTorch (application-only installation)." }
else {
  Write-Host "[3/5] Installing PyTorch (CPU version) - this is the largest download ..."
  & $vpy -m pip install "torch==2.15.0" --index-url https://download.pytorch.org/whl/cpu
  if ($LASTEXITCODE -ne 0) {
    Write-Host "The pinned version is not available. Trying the latest CPU version ..."
    & $vpy -m pip install torch --index-url https://download.pytorch.org/whl/cpu
    if ($LASTEXITCODE -ne 0) { Fail "PyTorch could not be installed. Run this script again with -AppOnly to install the application only." }
  }
}
Write-Host "[4/5] Installing the libraries ..."
if ($AppOnly) { $req = "requirements_app.txt" }
else { $req = "requirements_install.tmp.txt"; Get-Content requirements.txt | Where-Object { $_ -notmatch "^\s*torch" -and $_.Trim() -ne "" } | Set-Content -Encoding ASCII $req }
& $vpy -m pip install -r $req
if ($LASTEXITCODE -ne 0) { Fail "The libraries could not be installed. Check the internet connection and run this script again." }
if (-not $AppOnly) { Remove-Item $req -ErrorAction SilentlyContinue }
Write-Host "[5/5] Running the self-test ..."
& $vpy selftest.py
if ($LASTEXITCODE -ne 0) { Fail "The self-test failed. See the messages above and the troubleshooting section of the guide." }
Write-Host ""
Write-Host "Installation finished. Start the application with:" -ForegroundColor Green
Write-Host "  powershell -ExecutionPolicy Bypass -File .\run_app.ps1"
