import sys, os, shutil, html, subprocess, tempfile, zipfile
from pathlib import Path
ROOT = Path.cwd(); PKG = ROOT / "client_package"
if not (ROOT / "app.py").exists(): sys.exit("Run this from the project folder (the one that contains app.py).")
shutil.rmtree(PKG, ignore_errors=True); PKG.mkdir()
import numpy as np, pandas as pd, pydicom
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import generate_uid, ExplicitVRLittleEndian
def log(m): print(m, flush=True)

log("[1/7] Creating the synthetic demo series ...")
(PKG / "demo").mkdir()
with tempfile.TemporaryDirectory() as td:
    n, size = 20, 128; rng = np.random.default_rng(7); yy, xx = np.mgrid[0:size, 0:size]; study, series, frame = generate_uid(), generate_uid(), generate_uid()
    for s in range(n):
        a = np.full((size, size), -1000.0); a[((xx - 64) / 52) ** 2 + ((yy - 64) / 42) ** 2 < 1] = 40.0
        rr = 8 + 14 * np.sin(np.pi * s / (n - 1)); a[(xx - 50) ** 2 + (yy - 64) ** 2 < rr ** 2] = 300.0; a[((xx - 84) / 12) ** 2 + ((yy - 60) / 18) ** 2 < 1] = -700.0
        arr = np.clip(a + rng.normal(0, 8, a.shape), -1024, 3000).astype(np.int16)
        meta = FileMetaDataset(); meta.MediaStorageSOPClassUID = "1.2.840.10008.5.1.4.1.1.2"; meta.MediaStorageSOPInstanceUID = generate_uid(); meta.TransferSyntaxUID = ExplicitVRLittleEndian
        ds = FileDataset(None, {}, file_meta=meta, preamble=b"\0" * 128); ds.SOPClassUID = meta.MediaStorageSOPClassUID; ds.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
        ds.PatientName = "DEMO^SYNTHETIC"; ds.PatientID = "DEMO-0001"; ds.Modality = "CT"; ds.StudyDescription = "Synthetic demonstration series"
        ds.StudyInstanceUID = study; ds.SeriesInstanceUID = series; ds.FrameOfReferenceUID = frame; ds.SeriesNumber = 1; ds.InstanceNumber = s + 1
        ds.SamplesPerPixel = 1; ds.PhotometricInterpretation = "MONOCHROME2"; ds.Rows = size; ds.Columns = size; ds.BitsAllocated = 16; ds.BitsStored = 16; ds.HighBit = 15; ds.PixelRepresentation = 1
        ds.PixelData = arr.tobytes(); ds["PixelData"].VR = "OW"; pydicom.dcmwrite(str(Path(td) / f"slice_{s + 1:03d}.dcm"), ds, enforce_file_format=True)
    with zipfile.ZipFile(PKG / "demo" / "demo_series.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(Path(td).glob("*.dcm")): z.write(f, f.name)

log("[2/7] Copying code, results and images ...")
IGN = shutil.ignore_patterns("__pycache__", "*.pyc", "*.key", "*.npz", "*.zip", "xplat", "xplat_colab", "dataset_d_*.txt", "prof.out")
for f in ("app.py", "key_management.py"): shutil.copy2(ROOT / f, PKG / f)
for dn in ("src", "experiments", "results", "figures", ".streamlit"):
    if (ROOT / dn).exists(): shutil.copytree(ROOT / dn, PKG / dn, ignore=IGN)
(PKG / "data").mkdir()
shutil.copytree(ROOT / "data" / "selected", PKG / "data" / "selected", ignore=shutil.ignore_patterns("ct_candidates.csv", "first_patient_series.csv", "mri_candidates.csv", "mri_axial_candidates.csv", "selected_series.bak.csv"))
for dn in ("datasetC", "datasetD"): shutil.copytree(ROOT / "data" / dn, PKG / "data" / dn)
if (ROOT / "data" / "datasetD_series.csv").exists(): shutil.copy2(ROOT / "data" / "datasetD_series.csv", PKG / "data" / "datasetD_series.csv")

log("[3/7] Writing requirements, scripts and documents ...")
fr = subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True)
lines = [l.replace("+cpu", "") for l in fr.stdout.splitlines() if l.strip() and not l.startswith("-e ") and " @ " not in l]
(PKG / "requirements.txt").write_text("\n".join(lines) + "\n", encoding="ascii", errors="ignore")
W = lambda name, txt: (PKG / name).write_text(txt.lstrip("\n"), encoding="ascii", errors="replace")
W("requirements_app.txt", """
numpy==2.5.5
pandas==3.1.2
matplotlib==3.11.2
streamlit==1.68.0
pydicom==3.0.2
pylibjpeg==2.1.0
pylibjpeg-libjpeg==2.5.0
pylibjpeg-openjpeg==2.6.0
cryptography==50.0.2
pillow==13.0.0
""")
W("README.md", r'''
# Volumetric Rubik's Cube Encryption for 16-bit DICOM Images

Research prototype that encrypts a volume of consecutive CT or MRI slices as one object (4x4x4 unit cube moves, cube shuffle, key-dependent S-box diffusion, two rounds), protects DICOM headers with AES-256-GCM and the volume with an HMAC-SHA256 tag, and evaluates security with statistical, differential, key, robustness and machine-learning tests.

Passing the tests shows that the implementation works as designed. It is not a proof of cryptographic security.

Installation: see INSTALL_GUIDE.docx (or QUICKSTART.md). Folders: src (code), experiments (E1 to E8 scripts), results (result tables), figures, data (images used), demo (synthetic test series), gallery (image previews). Licences and citations of the images: DATA_LICENSE.md.
''')
W("QUICKSTART.md", r'''
# Quick start

1. Install Python 3.12 (tick "Add python.exe to PATH").
2. Unzip this package to a short folder, for example C:\dicom.
3. In PowerShell, in that folder: powershell -ExecutionPolicy Bypass -File .\install.ps1
4. When ALL CHECKS PASSED appears: powershell -ExecutionPolicy Bypass -File .\run_app.ps1

Use demo\demo_series.zip for a first test (synthetic data). See INSTALL_GUIDE.docx for details.
''')
W("DATA_LICENSE.md", r'''
# Data licences and attribution

The folder data contains a small subset of two public collections of The Cancer Imaging Archive (TCIA), used for non-commercial student research. The images are de-identified. Do not try to identify any participant. Pass these terms on to anyone who receives the data, and do not redistribute the data further.

## LIDC-IDRI (CT)
Licence: Creative Commons Attribution 3.0 Unported (CC BY 3.0).
Data citation: Data from LIDC-IDRI, The Cancer Imaging Archive, https://doi.org/10.7937/K9/TCIA.2015.LO9QL9SX (use the full citation shown on the collection page).
Required acknowledgement: The authors acknowledge the National Cancer Institute and the Foundation for the National Institutes of Health, and their critical role in the creation of the free publicly available LIDC/IDRI Database used in this study.
Publication: Armato et al. (2011). The Lung Image Database Consortium (LIDC) and Image Database Resource Initiative (IDRI). Medical Physics, 38(2), 915-931. https://doi.org/10.1118/1.3528204

## Duke-Breast-Cancer-MRI (MRI)
Licence: Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0). Non-commercial use only, with attribution.
Data citation: Saha et al. (2021). Dynamic contrast-enhanced magnetic resonance images of breast cancer patients with tumor locations [Data set]. The Cancer Imaging Archive. https://doi.org/10.7937/TCIA.e3sv-re93
Publication: Saha et al. (2018). British Journal of Cancer, 119(4), 508-516. https://doi.org/10.1038/s41416-018-0185-8

## The Cancer Imaging Archive
Clark et al. (2013). The Cancer Imaging Archive (TCIA): Maintaining and operating a public information repository. Journal of Digital Imaging, 26(6), 1045-1057. https://doi.org/10.1007/s10278-013-9622-7

## Contents
- data\selected: 10 CT and 10 MRI series, 16 consecutive middle slices each (DICOM, unchanged)
- data\datasetC: 8-bit benchmark arrays derived from them
- data\datasetD: 64 x 64 arrays of 40 CT and 40 MRI patients used for the attack experiments
''')
W("run_app.ps1", r'''
Set-Location $PSScriptRoot
$vpy = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $vpy)) { Write-Host "Run install.ps1 first." -ForegroundColor Red; exit 1 }
& $vpy -m streamlit run app.py
''')
W("install.ps1", r'''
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
''')
W("selftest.py", r'''
import os, sys, secrets, tempfile, zipfile, importlib
from pathlib import Path
ROOT = Path(__file__).resolve().parent
os.chdir(ROOT); sys.path.insert(0, str(ROOT))
fails = []
def check(name, fn):
    try:
        r = fn(); print("OK    " + name + (" (" + str(r) + ")" if r else ""), flush=True)
    except Exception as e:
        fails.append(name); print("FAIL  " + name + ": " + str(e)[:300], flush=True)
def libs():
    for m in ("numpy", "pandas", "matplotlib", "streamlit", "pydicom", "cryptography"): importlib.import_module(m)
    extra = []
    for m in ("skimage", "scipy", "torch"):
        try: importlib.import_module(m)
        except Exception: extra.append(m)
    return "experiment libraries missing: " + ", ".join(extra) if extra else "all libraries present"
def roundtrip():
    import numpy as np
    from src.encryption import encrypt_volume, decrypt_volume
    K, N = secrets.token_bytes(32), secrets.token_bytes(16)
    for dt, mx in ((np.uint16, 65536), (np.uint8, 256)):
        v = np.random.default_rng(1).integers(0, mx, (8, 16, 16), dtype=dt)
        c, s, d, t = encrypt_volume(v, K, N)
        assert np.array_equal(decrypt_volume(c, K, N, s, d, t), v), "round trip differs"
        bad = bytearray(K); bad[0] ^= 1
        try:
            decrypt_volume(c, bytes(bad), N, s, d, t); raise AssertionError("wrong key accepted")
        except ValueError:
            pass
    return "16-bit and 8-bit exact, wrong key rejected"
def demo():
    import numpy as np
    from src.dicom_io import load_dicom_series, select_middle_slices, extract_raw_pixels
    from src.dicom_package import create_package, restore_package
    zp = ROOT / "demo" / "demo_series.zip"
    if not zp.exists(): return "skipped, demo file not found"
    with tempfile.TemporaryDirectory() as td:
        zipfile.ZipFile(zp).extractall(td)
        ds = select_middle_slices(load_dicom_series(td), 16); vol = extract_raw_pixels(ds)
        K, N = secrets.token_bytes(32), secrets.token_bytes(16)
        pkg = Path(td) / "p.npz"; create_package(ds, vol, K, N, pkg)
        v2, h2 = restore_package(pkg, K)
        assert np.array_equal(v2, vol) and len(h2) == 16, "package round trip differs"
        bad = bytearray(K); bad[0] ^= 1
        try:
            restore_package(pkg, bytes(bad)); raise AssertionError("wrong key accepted")
        except ValueError:
            pass
    return "package round trip exact, headers restored, wrong key rejected"
def pages():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file("app.py", default_timeout=120).run(); bad = []
    for p in ["Overview", "1. Key management", "2. Encrypt DICOM series", "3. Decrypt package", "4. Security analysis", "5. Comparison", "6. Export results"]:
        at.sidebar.radio(key="nav").set_value(p).run()
        if at.exception: bad.append(p)
    assert not bad, "pages with errors: " + ", ".join(bad)
    return "7 pages"
check("Libraries", libs); check("Encryption round trip", roundtrip); check("Demo DICOM series", demo); check("Application pages", pages)
print(); print("ALL CHECKS PASSED" if not fails else "SOME CHECKS FAILED: " + ", ".join(fails))
sys.exit(1 if fails else 0)
''')

log("[4/7] Building the image gallery ...")
out = PKG / "gallery"; out.mkdir()
sel = pd.read_csv(ROOT / "data" / "selected" / "selected_series.csv")
def show(a):
    a = a.astype(float); lo, hi = np.percentile(a, [1, 99]); return np.clip((a - lo) / max(hi - lo, 1e-9), 0, 1)
def sheet(slices, titles, cols, path, title, cell=2.0):
    rows = (len(slices) + cols - 1) // cols
    fig, axs = plt.subplots(rows, cols, figsize=(cols * cell, rows * cell + 0.5)); axs = np.atleast_1d(axs).ravel()
    for ax in axs: ax.axis("off")
    for ax, s, t in zip(axs, slices, titles): ax.imshow(show(s), cmap="gray"); ax.set_title(t, fontsize=6, pad=2)
    fig.suptitle(title, fontsize=9); fig.tight_layout(); fig.savefig(path, dpi=110); plt.close(fig)
items = []
for r in sel.itertuples():
    ds = sorted((pydicom.dcmread(str(f)) for f in (ROOT / "data" / "selected" / r.PatientID).iterdir() if f.is_file()), key=lambda d: int(d.InstanceNumber))
    name = f"AB_{r.PatientID}.png"
    sheet([d.pixel_array for d in ds], [f"slice {int(d.InstanceNumber)}" for d in ds], 4, out / name, f"{r.PatientID} ({r.Modality}), 16 consecutive middle slices, {ds[0].Rows} x {ds[0].Columns}")
    items.append(("Datasets A and B: full-resolution slices", name, f"{r.PatientID} ({r.Modality})"))
for mod in ("CT", "MRI"):
    ids = [p for p in sel.PatientID if (p.startswith("LIDC") if mod == "CT" else p.startswith("Breast"))]
    sl, ti = [], []
    for p in ids:
        v = np.load(ROOT / "data" / "datasetC" / f"{p}.npy"); sl += list(v); ti += [f"{p[-8:]} s{k + 1}" for k in range(len(v))]
    name = f"C_{mod}.png"; sheet(sl, ti, 8, out / name, f"Dataset C ({mod}): 8-bit, 256 x 256, 4 middle slices per volume", cell=1.5); items.append(("Dataset C: 8-bit benchmark", name, mod))
    files = sorted((ROOT / "data" / "datasetD" / mod).glob("*.npy")); sl = [np.load(f)[8] for f in files]; ti = [f.stem[-9:] for f in files]
    name = f"D_{mod}.png"; sheet(sl, ti, 8, out / name, f"Dataset D ({mod}): 64 x 64, one slice of each of {len(files)} patients", cell=1.4); items.append(("Dataset D: attack set (one slice per patient)", name, mod))
h = ["<html><head><meta charset='utf-8'><title>Image gallery</title><style>body{font-family:Georgia,serif;max-width:1100px;margin:2rem auto;color:#222}img{max-width:100%;border:1px solid #ccc;margin:.4rem 0}h2{border-bottom:1px solid #ccc}</style></head><body>",
     "<h1>Image gallery</h1><p>Display previews scaled between the 1st and 99th percentile. The data files in the folder data are unchanged. De-identified TCIA data: LIDC-IDRI (CC BY 3.0) and Duke-Breast-Cancer-MRI (CC BY-NC 4.0, non-commercial use only). See DATA_LICENSE.md.</p>"]
cur = None
for sec, name, cap in items:
    if sec != cur: h.append(f"<h2>{html.escape(sec)}</h2>"); cur = sec
    h.append(f"<p>{html.escape(cap)}</p><img src='{name}'>")
h.append("</body></html>"); (out / "index.html").write_text("\n".join(h), encoding="utf-8")

log("[5/7] Adding the installation guide ...")
g = sorted((Path(os.environ.get("USERPROFILE", "")) / "Downloads").glob("INSTALL_GUIDE*.docx"), key=lambda p: p.stat().st_mtime, reverse=True)
if g: shutil.copy2(g[0], PKG / "INSTALL_GUIDE.docx"); log("      guide copied from " + str(g[0]))
else: log("      INSTALL_GUIDE.docx not found in Downloads: download it, copy it into client_package, then zip again.")

log("[6/7] Testing the package from its own folder ...")
tr = subprocess.run([sys.executable, "selftest.py"], cwd=PKG)
log("[7/7] Creating client_package.zip ...")
for p in PKG.rglob("__pycache__"): shutil.rmtree(p, ignore_errors=True)
zp = shutil.make_archive(str(ROOT / "client_package"), "zip", root_dir=PKG)
dic = [f for f in (PKG / "data" / "selected").rglob("*") if f.is_file() and f.suffix.lower() == ".dcm" or (f.is_file() and f.suffix == "" and f.parent != PKG / "data" / "selected")]
log(f"\nclient_package.zip: {Path(zp).stat().st_size / 1e6:,.0f} MB | image files in data\\selected: {len(dic)} | selftest exit code: {tr.returncode}")
log("Top level: " + ", ".join(sorted(p.name for p in PKG.iterdir())))
