from idc_index import IDCClient

client = IDCClient.client()

series_uid = "1.3.6.1.4.1.14519.5.2.1.72111832425535404540752357374191117693"

client.download_dicom_series(
    series_uid,
    r"C:\IDC\MRI_TEST",
    quiet=False,
    show_progress_bar=True
)

print("\nMRI test download finished.")
