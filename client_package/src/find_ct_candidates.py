from idc_index import IDCClient
from pathlib import Path

client = IDCClient.client()

sql = """
SELECT
    PatientID,
    StudyInstanceUID,
    SeriesInstanceUID,
    Modality,
    BodyPartExamined,
    SeriesDescription,
    SeriesNumber,
    instanceCount,
    PixelRepresentation,
    TransferSyntaxUID,
    PhotometricInterpretation,
    series_size_MB
FROM index
WHERE collection_id = 'lidc_idri'
  AND Modality = 'CT'
  AND instanceCount >= 16
ORDER BY PatientID, SeriesNumber
"""

df = client.sql_query(sql)

if df.empty:
    raise RuntimeError("IDC returned no qualifying CT candidates.")

# Exclude the patient already selected.
df = df[df["PatientID"] != "LIDC-IDRI-0001"].copy()

# Keep one candidate series per patient, in collection order.
df = df.drop_duplicates(subset=["PatientID"], keep="first")

output = Path("data/selected/ct_candidates.csv")
output.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(output, index=False)

print("Eligible CT patients:", len(df))
print("\nFirst 20 candidate series:")
print(df.head(20).to_string(index=False))
print("\nFull candidate list saved to:", output.resolve())
