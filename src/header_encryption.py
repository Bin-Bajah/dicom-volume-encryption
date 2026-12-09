import hmac

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from .key_derivation import shake_bytes, validate_key_nonce


def derive_header_key(key, nonce):
    validate_key_nonce(key, nonce)

    return shake_bytes(
        key,
        nonce,
        b"header",
        32,
    )


def derive_header_nonce(key, nonce, slice_index):
    validate_key_nonce(key, nonce)

    if not isinstance(slice_index, int) or slice_index < 0:
        raise ValueError("Slice index must be a non-negative integer.")

    return shake_bytes(
        key,
        nonce,
        b"header-gcm-nonce-v1"
        + slice_index.to_bytes(8, "little"),
        12,
    )


def encrypt_header(header_data, key, nonce, slice_index):
    if not isinstance(header_data, bytes):
        raise TypeError("Header data must be bytes.")

    header_key = derive_header_key(key, nonce)

    header_nonce = derive_header_nonce(
        key, nonce, slice_index
    )

    aad = (
        b"DICOM-HEADER-AES256-GCM-V1"
        + slice_index.to_bytes(8, "little")
    )

    encrypted_header = AESGCM(header_key).encrypt(
        header_nonce,
        header_data,
        aad,
    )

    return encrypted_header, header_nonce


def decrypt_header(
    encrypted_header, key, nonce, slice_index, header_nonce
):
    if not isinstance(encrypted_header, bytes):
        raise TypeError("Encrypted header must be bytes.")

    if not isinstance(header_nonce, bytes) or len(header_nonce) != 12:
        raise ValueError("Header nonce must be exactly 12 bytes.")

    expected_nonce = derive_header_nonce(
        key, nonce, slice_index
    )

    if not hmac.compare_digest(header_nonce, expected_nonce):
        raise ValueError("Header nonce verification failed.")

    header_key = derive_header_key(key, nonce)

    aad = (
        b"DICOM-HEADER-AES256-GCM-V1"
        + slice_index.to_bytes(8, "little")
    )

    try:
        return AESGCM(header_key).decrypt(
            header_nonce,
            encrypted_header,
            aad,
        )
    except Exception as error:
        raise ValueError(
            "Header authentication failed: wrong key or modified data."
        ) from error


def test_header_encryption():
    key = bytes(range(32))
    nonce = bytes(range(16))

    header = (
        b"PatientName=Test^Patient;"
        b"PatientID=12345;"
        b"StudyDate=20261202;"
        b"Modality=CT"
    )

    encrypted, header_nonce = encrypt_header(
        header, key, nonce, 0
    )

    decrypted = decrypt_header(
        encrypted, key, nonce, 0, header_nonce
    )

    assert decrypted == header
    print("Header encryption and recovery passed.")

    second_ciphertext, second_nonce = encrypt_header(
        header, key, nonce, 1
    )

    assert second_nonce != header_nonce
    assert second_ciphertext != encrypted
    print("Per-slice nonce uniqueness passed.")

    wrong_key = bytes([255] * 32)

    try:
        decrypt_header(
            encrypted, wrong_key, nonce, 0, header_nonce
        )
        raise AssertionError("Wrong key was accepted.")
    except ValueError:
        print("Wrong key rejection passed.")

    modified = bytearray(encrypted)
    modified[0] ^= 1

    try:
        decrypt_header(
            bytes(modified), key, nonce, 0, header_nonce
        )
        raise AssertionError("Modified header was accepted.")
    except ValueError:
        print("Modified header rejection passed.")

    try:
        decrypt_header(
            encrypted, key, nonce, 1, header_nonce
        )
        raise AssertionError("Incorrect slice index was accepted.")
    except ValueError:
        print("Slice index verification passed.")

    print("All header encryption tests passed.")


if __name__ == "__main__":
    test_header_encryption()
