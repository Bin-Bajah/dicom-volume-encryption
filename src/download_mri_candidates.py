from pathlib import Path
from idc_index import IDCClient

client = IDCClient.client()

sql = """
SELECT
    PatientID,
    StudyInstanceUID,
    SeriesInstanceUID,
    SeriesDescription,
    SeriesNumber,
    instanceCount,
    series_size_MB
FROM index
WHERE collection_id = 'upenn_gbm'
  AND analysis_result_id IS NULL
  AND Modality = 'MR'
  AND instanceCount >= 16
  AND SeriesDescription ILIKE '%axial%'
  AND SeriesDescription ILIKE '%flair%'
ORDER BY PatientID, CAST(SeriesNumber AS INTEGER)
"""

df = client.sql_query(sql)
df = df.drop_duplicates(subset=["PatientID"], keep="first").head(10)

print("Candidate patients:", len(df))
print(df[["PatientID", "SeriesDescription", "instanceCount", "series_size_MB"]].to_string(index=False))

if df.empty:
    raise SystemExit("No axial FLAIR candidates found.")

df.to_csv("data/selected/mri_axial_candidates.csv", index=False)

root = Path(r"C:\IDC\MRI_CANDIDATES")
root.mkdir(parents=True, exist_ok=True)

for _, row in df.iterrows():
    folder = root / str(row["PatientID"])
    folder.mkdir(parents=True, exist_ok=True)

    print(f"\nDownloading {row['PatientID']}...")
    client.download_dicom_series(
        str(row["SeriesInstanceUID"]),
        str(folder),
        quiet=False,
        show_progress_bar=True
    )

print("\nCandidate MRI downloads finished.")
