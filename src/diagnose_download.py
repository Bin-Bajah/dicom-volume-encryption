from pathlib import Path
import pydicom

root = Path("data/raw/LIDC-IDRI-0001")
files = [p for p in root.rglob("*") if p.is_file()]

print("Files found:", len(files))

for path in files[:5]:
    print("\nFile:", path)
    print("Size:", path.stat().st_size, "bytes")
    try:
        ds = pydicom.dcmread(path, stop_before_pixels=True, force=True)
        for field in ("PatientID", "Modality", "Rows", "Columns",
                      "BitsAllocated", "BitsStored", "PixelRepresentation",
                      "InstanceNumber"):
            print(f"{field}: {getattr(ds, field, 'MISSING')}")
    except Exception as e:
        print("READ ERROR:", repr(e))
