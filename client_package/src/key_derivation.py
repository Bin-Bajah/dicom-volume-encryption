
import hashlib
import numpy as np


KEY_SIZE = 32       # 256 bits
NONCE_SIZE = 16     # 128 bits


def validate_key_nonce(key: bytes, nonce: bytes):
    """Validate the master key and nonce lengths."""
    if not isinstance(key, bytes) or len(key) != KEY_SIZE:
        raise ValueError("Master key must be exactly 32 bytes.")

    if not isinstance(nonce, bytes) or len(nonce) != NONCE_SIZE:
        raise ValueError("Nonce must be exactly 16 bytes.")


def shake_bytes(
    key: bytes,
    nonce: bytes,
    label: bytes,
    length: int
) -> bytes:
    """
    Derive deterministic pseudorandom bytes using SHAKE-256.

    Input:
        Master key || nonce || purpose-specific label
    """
    validate_key_nonce(key, nonce)

    if not isinstance(label, bytes) or not label:
        raise ValueError("A non-empty byte label is required.")

    if not isinstance(length, int) or length < 0:
        raise ValueError("Output length must be a non-negative integer.")

    material = key + nonce + label

    return hashlib.shake_256(material).digest(length)


def derive_cube_permutation(
    key: bytes,
    nonce: bytes,
    cube_count: int
) -> np.ndarray:
    """
    Generate a deterministic permutation of cube positions.

    SHAKE-256 produces 64-bit little-endian values.
    Stable sorting converts them into a permutation.
    """
    if not isinstance(cube_count, int) or cube_count <= 0:
        raise ValueError("Cube count must be a positive integer.")

    label = (
        b"cube-position-permutation-v1"
        + cube_count.to_bytes(8, byteorder="little")
    )

    random_bytes = shake_bytes(
        key,
        nonce,
        label,
        cube_count * 8
    )

    random_values = np.frombuffer(
        random_bytes,
        dtype="<u8"
    )

    permutation = np.argsort(
        random_values,
        kind="stable"
    )

    return permutation.astype(np.int64)


def inverse_permutation(permutation: np.ndarray) -> np.ndarray:
    """Calculate the inverse of a permutation."""
    permutation = np.asarray(permutation)

    if permutation.ndim != 1:
        raise ValueError("Permutation must be one-dimensional.")

    if not np.issubdtype(permutation.dtype, np.integer):
        raise TypeError("Permutation must contain integers.")

    count = len(permutation)

    if count == 0:
        raise ValueError("Permutation cannot be empty.")

    if not np.array_equal(
        np.sort(permutation),
        np.arange(count)
    ):
        raise ValueError("Input is not a valid permutation.")

    inverse = np.empty(count, dtype=np.int64)
    inverse[permutation] = np.arange(count)

    return inverse


def test_key_derivation():
    """Test deterministic derivation and permutation reversal."""

    key = bytes(range(32))
    nonce = bytes(range(16))

    # Same key and nonce must produce the same permutation.
    permutation_1 = derive_cube_permutation(
        key, nonce, 24
    )

    permutation_2 = derive_cube_permutation(
        key, nonce, 24
    )

    assert np.array_equal(
        permutation_1,
        permutation_2
    )

    # The permutation must contain every cube position once.
    assert np.array_equal(
        np.sort(permutation_1),
        np.arange(24)
    )

    # A different nonce should produce a different permutation.
    new_nonce = bytes(reversed(range(16)))

    permutation_3 = derive_cube_permutation(
        key, new_nonce, 24
    )

    assert not np.array_equal(
        permutation_1,
        permutation_3
    )

    # Check inverse permutation.
    inverse = inverse_permutation(permutation_1)

    original = np.arange(24)
    shuffled = original[permutation_1]
    recovered = shuffled[inverse]

    assert np.array_equal(original, recovered)

    print("SHAKE-256 deterministic derivation passed.")
    print("Cube permutation uniqueness passed.")
    print("Nonce variation test passed.")
    print("Inverse permutation test passed.")
    print("All key derivation tests passed.")


if __name__ == "__main__":
    test_key_derivation()
