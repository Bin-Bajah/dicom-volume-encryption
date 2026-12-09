import secrets
import numpy as np
from pathlib import Path
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import (
    ExplicitVRLittleEndian,
    SecondaryCaptureImageStorage,
    generate_uid
)

from dicom_package import create_package, load_package, restore_package


def make_test_dataset(index, pixels):
    file_meta = FileMetaDataset()
    file_meta.MediaStorageSOPClassUID = SecondaryCaptureImageStorage
    file_meta.MediaStorageSOPInstanceUID = generate_uid()
    file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
    file_meta.ImplementationClassUID = generate_uid()

    ds = FileDataset(
        None, {}, file_meta=file_meta, preamble=b"\0" * 128
    )

    ds.SOPClassUID = SecondaryCaptureImageStorage
    ds.SOPInstanceUID = file_meta.MediaStorageSOPInstanceUID
    ds.StudyInstanceUID = generate_uid()
    ds.SeriesInstanceUID = generate_uid()
    ds.Modality = "OT"
    ds.PatientName = "TEST^PATIENT"
    ds.PatientID = "TEST001"
    ds.InstanceNumber = index + 1

    ds.Rows, ds.Columns = pixels.shape
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.BitsAllocated = 16
    ds.BitsStored = 16
    ds.HighBit = 15
    ds.PixelRepresentation = 0
    ds.PixelData = pixels.tobytes()

    return ds


def main():
    rng = np.random.default_rng(42)
    original = rng.integers(
        0, 65536, size=(4, 16, 16), dtype=np.uint16
    )

    datasets = [
        make_test_dataset(i, original[i])
        for i in range(4)
    ]

    key = secrets.token_bytes(32)
    nonce = secrets.token_bytes(16)

    output = Path("results/test_dicom_package.npz")
    output.parent.mkdir(exist_ok=True)

    create_package(datasets, original, key, nonce, output)
    print("Package creation passed.")

    loaded = load_package(output)
    assert loaded["cipher_volume"].shape == original.shape
    assert len(loaded["encrypted_headers"]) == 4
    print("Package loading passed.")

    recovered, headers = restore_package(output, key)

    assert np.array_equal(original, recovered)
    print("Exact 16-bit volume recovery passed.")

    assert len(headers) == 4
    assert str(headers[0].PatientName) == "TEST^PATIENT"
    assert str(headers[0].PatientID) == "TEST001"
    print("Encrypted DICOM header recovery passed.")

    package_bytes = output.read_bytes()
    assert b"TEST^PATIENT" not in package_bytes
    assert b"TEST001" not in package_bytes
    print("Patient metadata confidentiality check passed.")

    print("\nALL DICOM PACKAGE ROUND-TRIP TESTS PASSED.")


if __name__ == "__main__":
    main()
