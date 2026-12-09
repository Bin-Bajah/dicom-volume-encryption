from pathlib import Path
from idc_index import IDCClient

series_uid = (
    "1.3.6.1.4.1.14519.5.2.1.6279.6001."
    "179049373636438705059720603192"
)

download_dir = Path("C:/IDC/LIDC1")
download_dir.mkdir(parents=True, exist_ok=True)

client = IDCClient()

print("Downloading selected LIDC-IDRI CT series...")
print("Destination:", download_dir)

client.download_dicom_series(
    seriesInstanceUID=series_uid,
    downloadDir=str(download_dir),
    quiet=False,
    show_progress_bar=True
)

files = list(download_dir.rglob("*"))
files = [p for p in files if p.is_file()]

print("\nFiles downloaded:", len(files))
print("Total size (MB):", round(sum(p.stat().st_size for p in files) / 1048576, 2))
