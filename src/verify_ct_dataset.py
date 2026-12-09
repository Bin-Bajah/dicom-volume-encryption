from pathlib import Path
import csv
import numpy as np
import pydicom

root = Path("data/selected")
patients = sorted(root.glob("LIDC-IDRI-*"))
total = 0
errors = []

for folder in patients:
    files = sorted(folder.glob("*.dcm"))

    if len(files) != 16:
        errors.append(f"{folder.name}: expected 16 files, found {len(files)}")
        continue

    for path in files:
        try:
            ds = pydicom.dcmread(path)
            pixels = ds.pixel_array

            if pixels.shape != (512, 512):
                raise ValueError(f"Unexpected shape: {pixels.shape}")
            if pixels.dtype not in (np.dtype("int16"), np.dtype("uint16")):
                raise ValueError(f"Unexpected dtype: {pixels.dtype}")
            if int(ds.BitsAllocated) != 16:
                raise ValueError("BitsAllocated is not 16")

            total += 1

        except Exception as e:
            errors.append(f"{path}: {e}")

with open(root / "selected_series.csv", newline="", encoding="utf-8-sig") as f:
    records = list(csv.DictReader(f))

print("Patient folders:", len(patients))
print("Selection records:", len(records))
print("Successfully decoded slices:", total)
print("Errors:", len(errors))

for error in errors:
    print("ERROR:", error)

if len(patients) == 10 and len(records) == 10 and total == 160 and not errors:
    print("\nCT DATASET VALIDATION PASSED.")
else:
    print("\nCT DATASET VALIDATION FAILED.")
