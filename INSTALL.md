# Installation (repository)

DICOM volume encryption with a Rubik's-cube scheme. Windows 11, PowerShell, Python 3.12.10 (3.12 required).

## 1. Clone

```powershell
git clone https://github.com/Bin-Bajah/dicom-volume-encryption.git
cd dicom-volume-encryption
```

## 2. Environment

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

`requirements.txt` includes the CPU build of PyTorch (about 1 GB download). Use a short path, outside OneDrive.

## 3. Start the application

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

It opens at http://localhost:8501. If the port is busy, add `--server.port 8502`.

## 4. First test

1. Key Management: generate a key and download it. Keep it; it is the only way to decrypt.
2. Encrypt: upload a ZIP with one DICOM series (at least 16 slices, 16-bit) and download the `.npz` package.
3. Decrypt: upload the package and the key, optionally the original ZIP for the SHA-256 check, and download the restored ZIP.

Nothing is saved on disk by the application. The key, package and restored ZIP are browser downloads. A wrong key must give an integrity error. Passing tests do not prove security.

## 5. Data download (optional)

The thesis data are public, de-identified TCIA images: LIDC-IDRI (CT) and Duke-Breast-Cancer-MRI (MRI). They are not stored in this repository. Citations and terms are in `DATA_LICENSE.md`. Use the data for non-commercial research only and do not try to identify any participant.

Both scripts use the `idc-index` package (`from idc_index import IDCClient`). It is pinned in `requirements.txt` (`idc-index==0.13.5`, `idc-index-data==25.0.5`), so `pip install -r requirements.txt` already installs it.

Run all commands from the project root, with the virtual environment active.

### 5.1 MRI (Dataset D)

Preview the candidate patients without downloading:

```powershell
python src/build_dataset_d3.py --plan
```

Download, validate, and rebuild `data/datasetD`:

```powershell
python src/build_dataset_d3.py
```

This writes `results/datasetD_series.csv`. Series with fewer than 16 slices, or that are not 512x512 16-bit, are skipped. The script also needs `selected_series.csv` (the Dataset A/B patients), which it always includes.

### 5.2 CT

```powershell
python src/download_select_ct.py
```

Raw downloads go to `C:\IDC\batch_ct`. The script processes the next nine patients in collection order and prints the number accepted and rejected.

### 5.3 Notes

- Downloads can be large and slow. Run them on a stable connection.
- Raw downloads are excluded from git (`data/raw` in `.gitignore`).
- Not verified: the final folder layout under `data\`. Confirm after one clean run.

## 6. Repeating the experiments (optional)

Run from the project root, in this order. Each writes a result file into `results`. Keys are random, so numbers differ slightly between runs.

```powershell
foreach ($e in "exp1_lossless","exp2_statistics","exp3_differential","exp4_key","exp5_robustness","exp6_attack","exp7_time","exp8_aes","exp8_datasetC") { .\.venv\Scripts\python.exe "experiments\$e.py" }
python pool_slices.py
```

E6 is the longest run. Close other programs during E7 (timing). Keys and nonces are logged to `results\keys_nonces.csv`, which is private and not in git.
