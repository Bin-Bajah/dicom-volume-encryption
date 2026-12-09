import secrets
import tempfile
import numpy as np
import pydicom

from pathlib import Path

from test_dicom_package import make_test_dataset
from dicom_package import create_package, restore_package
from dicom_restore import restore_dicom_series, infer_original_pixel_dtype


def main():
    rng = np.random.default_rng(2026)

    original = rng.integers(
        -1024, 3072, size=(4, 16, 16), dtype=np.int16
    )

    datasets = []

    for i in range(4):
        ds = make_test_dataset(i, original[i].view(np.uint16))
        ds.PixelRepresentation = 1
        datasets.append(ds)

    key = secrets.token_bytes(32)
    nonce = secrets.token_bytes(16)

    with tempfile.TemporaryDirectory() as temp:
        package = Path(temp) / "signed_test.npz"
        output = Path(temp) / "restored"

        create_package(
            datasets,
            original.view(np.uint16),
            key,
            nonce,
            package
        )

        volume, headers = restore_package(package, key)

        detected_dtype = infer_original_pixel_dtype(headers)

        assert detected_dtype == np.dtype(np.int16)

        files = restore_dicom_series(
            volume,
            headers,
            output
        )

        for i, file in enumerate(files):
            restored = pydicom.dcmread(file)
            pixels = restored.pixel_array

            assert pixels.dtype == np.int16
            assert np.array_equal(pixels, original[i])

        print("Signed dtype detected automatically from decrypted headers.")
        print("Negative CT pixel values preserved.")
        print("No manual dtype argument required.")
        print("All signed pixel arrays match exactly.")
        print("\nALL AUTOMATIC SIGNED 16-BIT TESTS PASSED.")


if __name__ == "__main__":
    main()
