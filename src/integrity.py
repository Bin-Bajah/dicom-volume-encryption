import hashlib
import hmac
import struct
import numpy as np

from .key_derivation import shake_bytes, validate_key_nonce


def derive_integrity_key(key, nonce):
    validate_key_nonce(key, nonce)
    return shake_bytes(key, nonce, b"integrity-hmac-sha256-v1", 32)


def calculate_integrity_tag(
    cipher_volume, key, nonce, original_shape, original_dtype
):
    validate_key_nonce(key, nonce)

    if not isinstance(cipher_volume, np.ndarray):
        raise TypeError("Cipher volume must be a NumPy array.")

    if cipher_volume.ndim != 3:
        raise ValueError("Cipher volume must be three-dimensional.")

    if cipher_volume.dtype not in (np.uint8, np.uint16):
        raise TypeError("Cipher volume must use uint8 or uint16.")

    if len(original_shape) != 3:
        raise ValueError("Original shape must have three dimensions.")

    shape_data = struct.pack("<3Q", *[int(x) for x in original_shape])
    cipher_shape_data = struct.pack(
        "<3Q", *[int(x) for x in cipher_volume.shape]
    )

    original_dtype_data = np.dtype(original_dtype).str.encode("ascii")
    cipher_dtype_data = cipher_volume.dtype.str.encode("ascii")

    metadata = (
        b"VOLUMETRIC-RUBIKS-INTEGRITY-V1"
        + nonce
        + shape_data
        + cipher_shape_data
        + struct.pack("<I", len(original_dtype_data))
        + original_dtype_data
        + struct.pack("<I", len(cipher_dtype_data))
        + cipher_dtype_data
    )

    cipher_bytes = np.ascontiguousarray(cipher_volume).tobytes()
    integrity_key = derive_integrity_key(key, nonce)

    return hmac.new(
        integrity_key, metadata + cipher_bytes, hashlib.sha256
    ).digest()


def verify_integrity(
    cipher_volume, key, nonce, original_shape,
    original_dtype, supplied_tag
):
    if not isinstance(supplied_tag, bytes):
        raise TypeError("Integrity tag must be bytes.")

    expected_tag = calculate_integrity_tag(
        cipher_volume, key, nonce, original_shape, original_dtype
    )

    if not hmac.compare_digest(expected_tag, supplied_tag):
        raise ValueError(
            "INTEGRITY VERIFICATION FAILED: "
            "Wrong key or encrypted data/metadata was modified."
        )

    return True


def test_integrity():
    key = bytes(range(32))
    nonce = bytes(range(16))

    original = np.arange(512, dtype=np.uint16).reshape(8, 8, 8)
    shape = original.shape
    dtype = original.dtype

    tag = calculate_integrity_tag(
        original, key, nonce, shape, dtype
    )

    assert len(tag) == 32
    assert verify_integrity(
        original, key, nonce, shape, dtype, tag
    )
    print("Correct key verification passed.")

    wrong_key = bytes([255] * 32)
    try:
        verify_integrity(
            original, wrong_key, nonce, shape, dtype, tag
        )
        raise AssertionError("Wrong key was accepted.")
    except ValueError:
        print("Wrong key rejection passed.")

    modified = original.copy()
    modified[0, 0, 0] ^= 1

    try:
        verify_integrity(
            modified, key, nonce, shape, dtype, tag
        )
        raise AssertionError("Modified ciphertext was accepted.")
    except ValueError:
        print("Modified ciphertext rejection passed.")

    try:
        verify_integrity(
            original, key, nonce, (4, 8, 8), dtype, tag
        )
        raise AssertionError("Modified metadata was accepted.")
    except ValueError:
        print("Modified metadata rejection passed.")

    print("All integrity tests passed.")


if __name__ == "__main__":
    test_integrity()
