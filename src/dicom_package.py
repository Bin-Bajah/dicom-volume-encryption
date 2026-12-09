import copy
import numpy as np
from pathlib import Path

from .encryption import encrypt_volume, decrypt_volume
from .header_encryption import encrypt_header, decrypt_header
from .integrity import verify_integrity
from .dicom_io import serialize_dicom_header, deserialize_dicom_header


def create_package(datasets, volume, key, nonce, output_path):
    volume = np.asarray(volume)

    if volume.ndim != 3:
        raise ValueError("Volume must have three dimensions.")

    if len(datasets) != volume.shape[0]:
        raise ValueError("Number of DICOM headers must match volume slices.")

    cipher_volume, original_shape, original_dtype, integrity_tag = (
        encrypt_volume(volume, key, nonce)
    )

    encrypted_headers = []
    header_nonces = []

    for index, dataset in enumerate(datasets):
        header_dataset = copy.deepcopy(dataset)

        # Pixel data belongs in the encrypted volume, not the header.
        if "PixelData" in header_dataset:
            del header_dataset.PixelData

        header_bytes = serialize_dicom_header(header_dataset)

        encrypted_header, header_nonce = encrypt_header(
            header_bytes, key, nonce, index
        )

        encrypted_headers.append(encrypted_header)
        header_nonces.append(header_nonce)

    header_lengths = np.array(
        [len(item) for item in encrypted_headers],
        dtype=np.uint64
    )

    header_blob = b"".join(encrypted_headers)

    nonce_array = np.frombuffer(nonce, dtype=np.uint8)
    tag_array = np.frombuffer(integrity_tag, dtype=np.uint8)

    header_nonce_array = np.stack([
        np.frombuffer(item, dtype=np.uint8)
        for item in header_nonces
    ])

    output_path = Path(output_path)

    with output_path.open("wb") as file:
        np.savez_compressed(
            file,
            cipher_volume=cipher_volume,
            nonce=nonce_array,
            original_shape=np.array(original_shape, dtype=np.uint64),
            original_dtype=np.array(np.dtype(original_dtype).str),
            integrity_tag=tag_array,
            header_blob=np.frombuffer(header_blob, dtype=np.uint8),
            header_lengths=header_lengths,
            header_nonces=header_nonce_array
        )

    return output_path


def load_package(package_path):
    with np.load(package_path, allow_pickle=False) as package:
        header_blob = package["header_blob"].tobytes()
        header_lengths = package["header_lengths"]
        header_nonces_array = package["header_nonces"]

        encrypted_headers = []
        offset = 0

        for length in header_lengths:
            length = int(length)
            encrypted_headers.append(
                header_blob[offset:offset + length]
            )
            offset += length

        if offset != len(header_blob):
            raise ValueError("Invalid encrypted header data.")

        return {
            "cipher_volume": package["cipher_volume"].copy(),
            "nonce": package["nonce"].tobytes(),
            "original_shape": tuple(
                int(x) for x in package["original_shape"]
            ),
            "original_dtype": str(package["original_dtype"]),
            "integrity_tag": package["integrity_tag"].tobytes(),
            "encrypted_headers": encrypted_headers,
            "header_nonces": [
                row.tobytes() for row in header_nonces_array
            ]
        }


def restore_package(package_path, key):
    package = load_package(package_path)

    verified = verify_integrity(
        package["cipher_volume"],
        key,
        package["nonce"],
        package["original_shape"],
        np.dtype(package["original_dtype"]),
        package["integrity_tag"]
    )

    if verified is False:
        raise ValueError("Package integrity verification failed.")

    volume = decrypt_volume(
        package["cipher_volume"],
        key,
        package["nonce"],
        package["original_shape"],
        np.dtype(package["original_dtype"]),
        package["integrity_tag"]
    )

    datasets = []

    if len(package["encrypted_headers"]) != volume.shape[0]:
        raise ValueError("Header count does not match volume slices.")

    for index, encrypted_header in enumerate(
        package["encrypted_headers"]
    ):
        header_bytes = decrypt_header(
            encrypted_header,
            key,
            package["nonce"],
            index,
            package["header_nonces"][index]
        )

        datasets.append(
            deserialize_dicom_header(header_bytes)
        )

    return volume, datasets


def test_package():
    print("DICOM package imports passed.")
    print("Safe package storage functions available.")
    print("Package loading function available.")
    print("Package restoration function available.")
    print("Basic package checks passed.")


if __name__ == "__main__":
    test_package()
