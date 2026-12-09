from pathlib import Path
import csv
import shutil
import pydicom

source = Path(r"C:\IDC\LIDC1")
destination = Path("data/selected/LIDC-IDRI-0001")
files = list(source.rglob("*.dcm"))

if len(files) != 133:
    raise RuntimeError(f"Expected 133 DICOM files, found {len(files)}")

datasets = []
for path in files:
    ds = pydicom.dcmread(path, stop_before_pixels=True)
    datasets.append((path, ds))

datasets.sort(key=lambda item: int(item[1].InstanceNumber))

fields = ["PatientID", "StudyInstanceUID", "SeriesInstanceUID",
          "Rows", "Columns", "BitsAllocated", "BitsStored",
          "PixelRepresentation", "Modality"]

for field in fields:
    values = {str(getattr(ds, field, "MISSING")) for _, ds in datasets}
    print(f"{field}: {', '.join(sorted(values))}")

instances = [int(ds.InstanceNumber) for _, ds in datasets]
print("Total instances:", len(datasets))
print("Unique instance numbers:", len(set(instances)))
print("Instance range:", min(instances), "to", max(instances))

valid = (
    len({ds.SeriesInstanceUID for _, ds in datasets}) == 1
    and len({ds.StudyInstanceUID for _, ds in datasets}) == 1
    and len(set(instances)) == len(instances)
    and all(
        int(ds.Rows) == 512
        and int(ds.Columns) == 512
        and int(ds.BitsAllocated) == 16
        and int(ds.SamplesPerPixel) == 1
        for _, ds in datasets
    )
)

if not valid:
    raise RuntimeError("SERIES REJECTED: it does not meet all required criteria.")

start = (len(datasets) - 16) // 2
selected = datasets[start:start + 16]

destination.mkdir(parents=True, exist_ok=True)

for index, (original_path, ds) in enumerate(selected, 1):
    target = destination / f"slice_{index:02d}.dcm"
    shutil.copy2(original_path, target)

first = selected[0][1]
record = {
    "PatientID": str(first.PatientID),
    "StudyInstanceUID": str(first.StudyInstanceUID),
    "SeriesInstanceUID": str(first.SeriesInstanceUID),
    "Modality": str(first.Modality),
    "Rows": int(first.Rows),
    "Columns": int(first.Columns),
    "BitsAllocated": int(first.BitsAllocated),
    "PixelRepresentation": int(first.PixelRepresentation),
    "TotalInstances": len(datasets),
    "SelectedSlices": len(selected),
    "FirstInstanceNumber": int(selected[0][1].InstanceNumber),
    "LastInstanceNumber": int(selected[-1][1].InstanceNumber),
    "Source": "IDC v25 / LIDC-IDRI"
}

csv_path = Path("data/selected/selected_series.csv")
csv_path.parent.mkdir(parents=True, exist_ok=True)

write_header = not csv_path.exists()
with csv_path.open("a", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=record.keys())
    if write_header:
        writer.writeheader()
    writer.writerow(record)

print("\nSERIES ACCEPTED.")
print("Selected middle slices:", len(selected))
print("Saved to:", destination.resolve())
print("Selection record:", csv_path.resolve())
