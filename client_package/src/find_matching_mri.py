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
  AND Modality = 'MR'
  AND Rows = 256
  AND Columns = 256
  AND BitsAllocated = 16
  AND instanceCount >= 16
ORDER BY PatientID, SeriesNumber
"""

df = client.sql_query(sql)
print("Matching MRI series:", len(df))
print(df.to_string(index=False))

df.to_csv("data/selected/mri_matching_series.csv", index=False)
print("\nSaved: data/selected/mri_matching_series.csv")
