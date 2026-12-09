import secrets
import tempfile
import numpy as np
import pydicom

from pathlib import Path
from test_dicom_package import make_test_dataset
from dicom_package import create_package, restore_package
from dicom_restore import restore_dicom_series


def main():
    rng = np.random.default_rng(123)

    original = rng.integers(
        0, 65536, size=(4, 16, 16), dtype=np.uint16
    )

    datasets = [
        make_test_dataset(i, original[i])
        for i in range(4)
    ]

    key = secrets.token_bytes(32)
    nonce = secrets.token_bytes(16)

    with tempfile.TemporaryDirectory() as temp:
        package_path = Path(temp) / "test_package.npz"
        output_folder = Path(temp) / "restored_dicom"

        create_package(datasets, original, key, nonce, package_path)

        recovered_volume, recovered_headers = restore_package(
            package_path, key
        )

        output_files = restore_dicom_series(
            recovered_volume,
            recovered_headers,
            output_folder,
            "uint16"
        )

        assert len(output_files) == 4
        print("DICOM files written successfully.")

        for index, file_path in enumerate(output_files):
            restored_ds = pydicom.dcmread(file_path)
            restored_pixels = restored_ds.pixel_array

            assert np.array_equal(
                restored_pixels, original[index]
            ), f"Pixel mismatch in slice {index + 1}"

        print("All reconstructed DICOM pixel arrays match.")
        print("DICOM file reading and decoding passed.")
        print("\nALL DICOM RESTORATION TESTS PASSED.")


if __name__ == "__main__":
    main()
