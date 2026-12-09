# Volumetric Rubik's Cube Encryption for 16-bit DICOM Images

A Volumetric Rubik's Cube Encryption Scheme for 16-bit DICOM Medical Images with Machine Learning-Based Security Evaluation.

The system treats consecutive CT or MRI slices as one three-dimensional volume, scrambles it with Rubik's cube rotations, changes pixel values with a key-dependent S-box diffusion stage, encrypts the DICOM header with AES-256-GCM and attaches an HMAC-SHA256 integrity tag. A convolutional neural network is used as an attacker to test whether the cipher images leak information.

The project builds on Kavana, Mahesh and Rajeshwari (2026), DOI 10.26438/ijcse.v14i3.7271, and extends it with native 16-bit DICOM data, multi-slice cubes, a fresh nonce per encryption, header encryption with an integrity tag, machine-learning leakage testing, and comparison with AES-256-GCM and a cross-platform test.

This is a research prototype. Passing its tests shows implementation correctness, not formal cryptographic security. No formal cryptanalysis was performed.

## Design parameters

| Parameter | Value |
|---|---|
| Unit cube | 4 x 4 x 4 pixels |
| Rubik's moves | 36 possible, 4 per cube per round |
| Rounds | 2 (moves, cube shuffle, four-pass diffusion) |
| Master key | 256 bits (`secrets.token_bytes(32)`), stored in a separate `.key` file |
| Nonce | 128 bits, new for every encryption, stored in the package |
| Random numbers | SHAKE-256 over `K || N || label`, integer arithmetic only |
| S-box | Key-dependent permutation of 0 ... 2^b - 1 |
| Header protection | AES-256-GCM |
| Integrity | HMAC-SHA256 |

The key is never stored in the encrypted package or in this repository.

## Requirements

- Windows 11 (also tested on Linux through Google Colab)
- Python 3.12
- About 8 GB RAM and 5 GB free disk space (experiment data excluded)

## Installation (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
```

Install the CPU build of PyTorch first. The remaining versions are pinned in `requirements.txt`.

## Data

Data come from The Cancer Imaging Archive (TCIA) and are used under the TCIA Data Usage Policy. DICOM files are not included in this repository. Copy the required citations from each collection page.

| Dataset | Source | Content |
|---|---|---|
| A: CT | LIDC-IDRI (https://www.cancerimagingarchive.net/collection/lidc-idri/) | 10 patients, 16 middle slices each, 512 x 512, 16-bit |
| B: MRI | Duke-Breast-Cancer-MRI (https://www.cancerimagingarchive.net/collection/duke-breast-cancer-mri/), licence CC BY-NC 4.0 (non-commercial, attribution required) | 10 patients, one axial series each, 16 middle slices, 512 x 512, 16-bit, no resizing or cropping |
| C: 8-bit benchmark | Derived from A and B | 4 middle slices per volume, resized to 256 x 256, scaled to uint8 |
| D: attack set | LIDC-IDRI and Duke-Breast-Cancer-MRI | 40 CT and 40 MRI patients, 16 middle slices each, resized to 64 x 64 |

Duke-Breast-Cancer-MRI replaces TCGA-GBM, which is now under the NIH Controlled Data Access Policy and could not be accessed within the project timeline.

Every selected series is listed in `data/selected/selected_series.csv` and Dataset D patients in `data/datasetD_series.csv`.

### Download

The series are downloaded with `idc-index`:

```powershell
python src\find_duke_mri.py        # search and validate Duke MRI candidates (512 x 512, 16-bit)
python src\finalize_mri2.py        # keep 16 middle slices per series, write selected_series.csv
python src\build_dataset_d2.py     # build Dataset D (40 CT + 40 MRI, 64 x 64, resumable)
```

Windows limits paths to 260 characters and TCIA folder names are long, so the scripts download to short folders (`C:\m`, `C:\d`) first. Only series that are complete, consistent and 512 x 512 with 16 bits allocated are accepted.

## Project structure

| Path | Content |
|---|---|
| `src/` | Encryption modules, DICOM input/output, package format, data scripts |
| `experiments/` | One script per experiment (E1 to E8) |
| `results/` | CSV results of every experiment |
| `figures/` | Charts, histograms, scatter plots and screenshots |
| `data/` | `selected/`, `datasetC/`, `datasetD/` (not uploaded) |
| `legacy/` | Original image-only scripts, kept for reference |
| `app.py` | Streamlit application |
| `requirements.txt` | Pinned library versions |

Main modules in `src/`: `key_derivation`, `rubiks_cube`, `volume_operations`, `fast_moves`, `move_schedule`, `cube_permutation`, `diffusion`, `encryption`, `integrity`, `header_encryption`, `dicom_io`, `dicom_package`, `dicom_restore`.

## Running the experiments

Run from the project root with the virtual environment active. Keys and nonces are random by design. Results are statistically reproducible, not bit-identical between runs.

| Experiment | Command | Output |
|---|---|---|
| E1 Lossless recovery, integrity, DICOM round trip | `python experiments\exp1_lossless.py` | `results\e1_lossless.csv` |
| E2 Histogram, chi-square, entropy, correlation, MSE, PSNR, SSIM | `python experiments\exp2_statistics.py` | `results\e2_statistics.csv`, `figures\e2_*.png` |
| E3 NPCR and UACI at three positions | `python experiments\exp3_differential.py` | `results\e3_differential.csv` |
| E4 Key space and key sensitivity | `python experiments\exp4_key.py` | `results\e4_key.csv` |
| E5 Noise and occlusion robustness | `python experiments\exp5_robustness.py` | `results\e5_robustness.csv` |
| E6 CNN attacks A, B, C (seeds 1-5) | `python experiments\exp6_attack.py` | `results\e6_attack.csv`, `figures\e6_training_curves.png` |
| E7 Timing (10 runs, 1 warm-up, 1 thread) | `python experiments\exp7_time.py` | `results\e7_time.csv` |
| E8 AES-256-GCM comparison | `python experiments\exp8_aes.py` | `results\e8_aes_gcm.csv` |
| E8 8-bit benchmark (Dataset C) | `python experiments\exp8_datasetC.py` | `results\e8_datasetC.csv` |
| E8 Cross-platform | see below | `results\e8_platform.csv` |

Run E7 and the AES timing on an idle machine, and set `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1` and `MKL_NUM_THREADS=1` (the scripts do this before importing NumPy).

Robustness (E5) and key sensitivity (E4) use `decrypt_volume_unverified`, an experiment-only function that skips the integrity check. Normal decryption always verifies integrity first. E3 and E4 deliberately reuse the same key and nonce; this is never done in normal operation.

### Cross-platform test

```powershell
python experiments\exp8_xplat_prepare.py    # creates results\xplat_package.zip
```

Upload the package to Google Colab, run `run_colab.py`, download `colab_out.zip` into the project root, then:

```powershell
python experiments\exp8_xplat_verify.py     # writes results\e8_platform.csv
```

Delete `results\xplat` and `results\xplat_colab` after the test. They contain a test key.

## Streamlit application

```powershell
python -m streamlit run app.py
```

Pages: Overview, Key management, Encrypt DICOM series, Decrypt package, Security analysis, Comparison and Export results.

1. Generate a key and download the `.key` file.
2. Upload a ZIP containing one DICOM series, encrypt it and download the `.npz` package.
3. Upload the package and the key to decrypt. A wrong key or a modified package is rejected by the integrity check.

Decrypted DICOM files can be opened in 3D Slicer or Weasis.

## Security notes

- Keep the `.key` file secret and separate from the package.
- Never reuse a nonce for two different images in normal use.
- Do not commit DICOM files or keys. `.gitignore` excludes them.
- The Duke-Breast-Cancer-MRI licence (CC BY-NC 4.0) allows non-commercial use with attribution.

## Reference

Kavana, Mahesh, & Rajeshwari (2026). A Novel Encryption Approach for Securing Healthcare Data Using Machine Learning Algorithm. DOI 10.26438/ijcse.v14i3.7271.
