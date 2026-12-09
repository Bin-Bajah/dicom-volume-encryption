import secrets
import tempfile
import numpy as np
from pathlib import Path

from test_dicom_package import make_test_dataset
from dicom_package import create_package, restore_package


def main():
    rng = np.random.default_rng(77)
    volume = rng.integers(
        0, 65536, size=(4, 16, 16), dtype=np.uint16
    )

    datasets = [
        make_test_dataset(i, volume[i])
        for i in range(4)
    ]

    key = secrets.token_bytes(32)
    nonce = secrets.token_bytes(16)

    with tempfile.TemporaryDirectory() as temp:
        package_path = Path(temp) / "integrity_test.npz"

        create_package(
            datasets, volume, key, nonce, package_path
        )

        with np.load(package_path, allow_pickle=False) as data:
            contents = {
                name: data[name].copy()
                for name in data.files
            }

        contents["cipher_volume"].flat[0] ^= np.uint16(1)

        tampered_path = Path(temp) / "tampered.npz"
        np.savez_compressed(tampered_path, **contents)

        try:
            restore_package(tampered_path, key)
        except Exception as error:
            print("Tampering correctly rejected.")
            print("Error:", type(error).__name__)
        else:
            raise AssertionError("Tampered package was accepted.")

    print("\nALL PACKAGE INTEGRITY TESTS PASSED.")


if __name__ == "__main__":
    main()
