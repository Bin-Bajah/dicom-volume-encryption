from pathlib import Path
import csv
import shutil
import pandas as pd
import pydicom

PROJECT = Path.cwd()
DOWNLOAD_ROOT = Path(r"C:\IDC\batch_ct")
CANDIDATES = PROJECT / "data/selected/ct_candidates.csv"
RECORD = PROJECT / "data/selected/selected_series.csv"

candidates = pd.read_csv(CANDIDATES)
candidates = candidates[candidates["PatientID"] != "LIDC-IDRI-0001"]
candidates = candidates.sort_values("PatientID").head(9)

with RECORD.open("r", newline="", encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    fields = reader.fieldnames

accepted = 0
rejected = 0

for _, candidate in candidates.iterrows():
    patient = str(candidate["PatientID"])
    expected_uid = str(candidate["SeriesInstanceUID"])
    source = DOWNLOAD_ROOT / patient
    destination = PROJECT / "data/selected" / patient

    print(f"\n{patient}")

    try:
        if not source.exists():
            raise FileNotFoundError(f"Download folder missing: {source}")

        datasets = []

        # Read metadata only. Do not check for PixelData here.
        for path in source.rglob("*"):
            if not path.is_file():
                continue
            try:
                ds = pydicom.dcmread(path, stop_before_pixels=True)
                if hasattr(ds, "SeriesInstanceUID"):
                    datasets.append((path, ds))
            except Exception:
                continue

        if len(datasets) < 16:
            raise ValueError(f"Only {len(datasets)} DICOM headers readable.")

        datasets.sort(key=lambda item: int(item[1].InstanceNumber))
        first = datasets[0][1]

        checks = {
            "PatientID": all(str(ds.PatientID) == patient for _, ds in datasets),
            "Study UID": all(str(ds.StudyInstanceUID) == str(first.StudyInstanceUID) for _, ds in datasets),
            "Series UID": all(str(ds.SeriesInstanceUID) == expected_uid for _, ds in datasets),
            "Unique instances": len({int(ds.InstanceNumber) for _, ds in datasets}) == len(datasets),
            "Rows 512": all(int(ds.Rows) == 512 for _, ds in datasets),
            "Columns 512": all(int(ds.Columns) == 512 for _, ds in datasets),
            "16-bit": all(int(ds.BitsAllocated) == 16 for _, ds in datasets),
            "Single channel": all(int(ds.SamplesPerPixel) == 1 for _, ds in datasets),
            "CT": all(str(ds.Modality) == "CT" for _, ds in datasets),
            "Valid pixel representation": all(int(ds.PixelRepresentation) in (0, 1) for _, ds in datasets),
        }

        failed = [name for name, passed in checks.items() if not passed]
        if failed:
            raise ValueError("Failed checks: " + ", ".join(failed))

        start = (len(datasets) - 16) // 2
        selected = datasets[start:start + 16]

        if destination.exists():
            shutil.rmtree(destination)
        destination.mkdir(parents=True)

        for number, (path, ds) in enumerate(selected, 1):
            shutil.copy2(path, destination / f"slice_{number:02d}.dcm")

        record = {
            "PatientID": patient,
            "StudyInstanceUID": str(first.StudyInstanceUID),
            "SeriesInstanceUID": expected_uid,
            "Modality": "CT",
            "Rows": 512,
            "Columns": 512,
            "BitsAllocated": 16,
            "PixelRepresentation": int(first.PixelRepresentation),
            "TotalInstances": len(datasets),
            "SelectedSlices": 16,
            "FirstInstanceNumber": int(selected[0][1].InstanceNumber),
            "LastInstanceNumber": int(selected[-1][1].InstanceNumber),
            "Source": "IDC v25 / LIDC-IDRI"
        }

        with RECORD.open("a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=fields, extrasaction="ignore").writerow(record)

        accepted += 1
        print(f"ACCEPTED | {len(datasets)} instances | 16 slices saved")

    except Exception as error:
        rejected += 1
        print(f"REJECTED | {error}")

print("\nBATCH COMPLETE")
print(f"New patients accepted: {accepted}")
print(f"Patients rejected: {rejected}")
print(f"Total CT patients selected: {len(list((PROJECT / 'data/selected').glob('LIDC-IDRI-*')))}")
