from pathlib import Path
import pydicom
from collections import Counter

folder = Path(r"C:\IDC\MRI_TEST")
files = list(folder.rglob("*.dcm"))

print("DICOM files found:", len(files))

if not files:
    raise SystemExit("ERROR: No DICOM files found.")

records = []

for path in files:
    ds = pydicom.dcmread(path, stop_before_pixels=True)
    records.append({
        "Rows": int(ds.Rows),
        "Columns": int(ds.Columns),
        "BitsAllocated": int(ds.BitsAllocated),
        "BitsStored": int(ds.BitsStored),
        "PixelRepresentation": int(ds.PixelRepresentation),
        "Modality": str(ds.Modality),
        "SeriesDescription": str(getattr(ds, "SeriesDescription", "N/A")),
        "PhotometricInterpretation": str(ds.PhotometricInterpretation),
    })

for field in records[0]:
    values = Counter(row[field] for row in records)
    print(f"{field}: {dict(values)}")

print("\nFirst DICOM header:")
print(pydicom.dcmread(files[0], stop_before_pixels=True))
