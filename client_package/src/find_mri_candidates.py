from idc_index import IDCClient

client = IDCClient.client()

sql = """
SELECT
    collection_id,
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
    series_size_MB
FROM index
WHERE collection_id = 'upenn_gbm'
  AND Modality = 'MR'
  AND analysis_result_id IS NULL
  AND instanceCount >= 16
ORDER BY PatientID, SeriesNumber
"""

df = client.sql_query(sql)

# Keep one eligible series per patient.
df = df.drop_duplicates(subset=["PatientID"], keep="first")
df = df.head(10)

if len(df) < 10:
    print(f"Only {len(df)} eligible patients found.")
else:
    print(f"Found {len(df)} candidate patients.")

df.to_csv("data/selected/mri_candidates.csv", index=False)
print(df.to_string(index=False))
print("\nSaved: data/selected/mri_candidates.csv")
