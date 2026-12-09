from pathlib import Path
from pydicom import dcmread
from idc_index import IDCClient

uid = "1.3.6.1.4.1.14519.5.2.1.6279.6001.179049373636438705059720603192"
output = Path("data/raw/LIDC-IDRI-0001")
output.mkdir(parents=True, exist_ok=True)

client = IDCClient.client()

print("Downloading LIDC-IDRI-0001 CT series...")
client.download_dicom_series(
    seriesInstanceUID=uid,
    downloadDir=str(output),
    quiet=False,
    show_progress_bar=True
)

print("\nInspecting downloaded DICOM headers...")
records = []

for path in output.rglob("*"):
    if not path.is_file():
        continue
    try:
        ds = dcmread(path, stop_before_pixels=True)
        if hasattr(ds, "SOPInstanceUID"):
            records.append({
                "file": path.name,
                "Rows": getattr(ds, "Rows", None),
                "Columns": getattr(ds, "Columns", None),
                "BitsAllocated": getattr(ds, "BitsAllocated", None),
                "BitsStored": getattr(ds, "BitsStored", None),
                "PixelRepresentation": getattr(ds, "PixelRepresentation", None),
                "InstanceNumber": getattr(ds, "InstanceNumber", None)
            })
    except Exception:
        continue

print("\nDICOM instances found:", len(records))
if records:
    for field in ("Rows", "Columns", "BitsAllocated",
                  "BitsStored", "PixelRepresentation"):
        print(field, ":", sorted(set(str(r[field]) for r in records)))

    print("Instance numbers:", min(r["InstanceNumber"] for r in records),
          "to", max(r["InstanceNumber"] for r in records))
