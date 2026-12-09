from pathlib import Path
import csv
import shutil
import pandas as pd
import pydicom
from idc_index import IDCClient

PROJECT = Path.cwd()
CANDIDATES = PROJECT / "data" / "selected" / "ct_candidates.csv"
RECORD = PROJECT / "data" / "selected" / "selected_series.csv"
DOWNLOAD_ROOT = Path(r"C:\IDC\batch_ct")

client = IDCClient.client()
candidates = pd.read_csv(CANDIDATES)

# Process the next nine patients in collection order.
candidates = candidates.sort_values("PatientID")
candidates = candidates[
    candidates["PatientID"] != "LIDC-IDRI-0001"
].head(9)

if len(candidates) != 9:
    raise RuntimeError(f"Expected 9 candidates, found {len(candidates)}")

DOWNLOAD_ROOT.mkdir(parents=True, exist_ok=True)

if not RECORD.exists():
    raise RuntimeError("selected_series.csv is missing. Existing selection record was not found.")

with RECORD.open("r", newline="", encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    record_fields = reader.fieldnames
    existing = list(reader)

if not record_fields:
    raise RuntimeError("Selection CSV has no header.")

accepted = 0
rejected = 0

for _, candidate in candidates.iterrows():
    patient = str(candidate["PatientID"])
    uid = str(candidate["SeriesInstanceUID"])
    print(f"\n{'='*65}")
    print("PROCESSING:", patient)

    destination = PROJECT / "data" / "selected" / patient

    if destination.exists() and list(destination.glob("*.dcm")):
        print("SKIPPED: destination already contains DICOM files.")
        continue

    source = DOWNLOAD_ROOT / patient
    source.mkdir(parents=True, exist_ok=True)

    try:
        print("Downloading series...")
        client.download_dicom_series(
            seriesInstanceUID=uid,
            downloadDir=str(source),
            quiet=False,
            show_progress_bar=True
        )

        files = list(source.rglob("*.dcm"))
        if not files:
            files = [
                p for p in source.rglob("*")
                if p.is_file()
            ]

        datasets = []
        for path in files:
            try:
                ds = pydicom.dcmread(path, stop_before_pixels=True)
                if hasattr(ds, "PixelData") or "PixelData" in ds:
                    datasets.append((path, ds))
            except Exception:
                continue

        if len(datasets) < 16:
            raise ValueError(f"Only {len(datasets)} readable DICOM files found.")

        datasets.sort(key=lambda item: int(item[1].InstanceNumber))

        first = datasets[0][1]

        checks = {
            "PatientID": all(str(ds.PatientID) == patient for _, ds in datasets),
            "StudyInstanceUID": len({str(ds.StudyInstanceUID) for _, ds in datasets}) == 1,
            "SeriesInstanceUID": len({str(ds.SeriesInstanceUID) for _, ds in datasets}) == 1,
            "InstanceNumber": len({int(ds.InstanceNumber) for _, ds in datasets}) == len(datasets),
            "Rows": all(int(ds.Rows) == 512 for _, ds in datasets),
            "Columns": all(int(ds.Columns) == 512 for _, ds in datasets),
            "BitsAllocated": all(int(ds.BitsAllocated) == 16 for _, ds in datasets),
            "SamplesPerPixel": all(int(ds.SamplesPerPixel) == 1 for _, ds in datasets),
            "Modality": all(str(ds.Modality) == "CT" for _, ds in datasets),
            "PixelRepresentation": all(int(ds.PixelRepresentation) in (0, 1) for _, ds in datasets),
        }

        for name, passed in checks.items():
            print(f"{name}: {'PASS' if passed else 'FAIL'}")

        if not all(checks.values()):
            raise ValueError("DICOM validation failed.")

        # Select 16 consecutive middle slices.
        start = (len(datasets) - 16) // 2
        selected = datasets[start:start + 16]

        destination.mkdir(parents=True, exist_ok=True)

        for number, (original_path, ds) in enumerate(selected, 1):
            shutil.copy2(
                original_path,
                destination / f"slice_{number:02d}.dcm"
            )

        record = {
            "PatientID": patient,
            "StudyInstanceUID": str(first.StudyInstanceUID),
            "SeriesInstanceUID": str(first.SeriesInstanceUID),
            "Modality": "CT",
            "Rows": int(first.Rows),
            "Columns": int(first.Columns),
            "BitsAllocated": int(first.BitsAllocated),
            "PixelRepresentation": int(first.PixelRepresentation),
            "TotalInstances": len(datasets),
            "SelectedSlices": 16,
            "FirstInstanceNumber": int(selected[0][1].InstanceNumber),
            "LastInstanceNumber": int(selected[-1][1].InstanceNumber),
            "Source": "IDC v25 / LIDC-IDRI"
        }

        with RECORD.open("a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=record_fields,
                extrasaction="ignore"
            )
            writer.writerow(record)

        accepted += 1
        print("ACCEPTED:", patient)
        print("Selected slices: 16")
        print("Saved:", destination)

    except Exception as error:
        rejected += 1
        print("REJECTED:", patient)
        print("Reason:", error)

print("\n" + "="*65)
print("BATCH COMPLETE")
print("New patients accepted:", accepted)
print("Patients rejected:", rejected)
print("Selection record:", RECORD.resolve())
print("Selected patient folders:")

for folder in sorted((PROJECT / "data" / "selected").glob("LIDC-IDRI-*")):
    count = len(list(folder.glob("*.dcm")))
    if count:
        print(f"{folder.name}: {count} slices")
