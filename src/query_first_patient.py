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
    PhotometricInterpretation,
    series_size_MB
FROM index
WHERE collection_id = 'lidc_idri'
  AND PatientID = 'LIDC-IDRI-0001'
  AND Modality = 'CT'
ORDER BY SeriesNumber
"""

df = client.sql_query(sql)

if df.empty:
    print("No matching CT series found.")
else:
    print(df.to_string(index=False))
    df.to_csv("data/selected/first_patient_series.csv", index=False)
    print("\nSaved to data/selected/first_patient_series.csv")
