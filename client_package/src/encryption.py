import numpy as np

from .key_derivation import validate_key_nonce, shake_bytes
from .volume_operations import (
    pad_volume,
    trim_volume,
    apply_block_moves,
    reverse_block_moves,
)
from .cube_permutation import permute_cube_positions
from .move_schedule import derive_move_schedule
from .diffusion import diffuse_volume
from .integrity import calculate_integrity_tag, verify_integrity


def encrypt_round(volume, key, nonce, round_number):
    grid_shape = tuple(dimension // 4 for dimension in volume.shape)

    schedule = derive_move_schedule(
        key, nonce, grid_shape, round_number
    )

    moved = apply_block_moves(volume, schedule)
    shuffled = permute_cube_positions(moved, key, nonce)

    diffusion_key = shake_bytes(
        key, nonce,
        b"round-diffusion-key-v1" + round_number.to_bytes(4, "little"),
        32,
    )

    return diffuse_volume(
        shuffled, diffusion_key, nonce, decrypt=False
    )


def decrypt_round(volume, key, nonce, round_number):
    diffusion_key = shake_bytes(
        key, nonce,
        b"round-diffusion-key-v1" + round_number.to_bytes(4, "little"),
        32,
    )

    undiffused = diffuse_volume(
        volume, diffusion_key, nonce, decrypt=True
    )

    unshuffled = permute_cube_positions(
        undiffused, key, nonce, inverse=True
    )

    grid_shape = tuple(dimension // 4 for dimension in volume.shape)

    schedule = derive_move_schedule(
        key, nonce, grid_shape, round_number
    )

    return reverse_block_moves(unshuffled, schedule)


def encrypt_volume(volume, key, nonce):
    validate_key_nonce(key, nonce)

    if not isinstance(volume, np.ndarray):
        raise TypeError("Volume must be a NumPy array.")

    if volume.ndim != 3:
        raise ValueError("Volume must be three-dimensional.")

    if volume.dtype not in (np.uint8, np.uint16):
        raise TypeError("Volume must have uint8 or uint16 dtype.")

    padded, original_shape = pad_volume(volume)
    encrypted = padded.copy()

    for round_number in range(2):
        encrypted = encrypt_round(
            encrypted, key, nonce, round_number
        )

    tag = calculate_integrity_tag(
        encrypted, key, nonce, original_shape, volume.dtype
    )

    return encrypted, original_shape, volume.dtype, tag


def decrypt_volume(
    encrypted_volume, key, nonce,
    original_shape, original_dtype, integrity_tag
):
    validate_key_nonce(key, nonce)

    # Authentication must succeed before any decryption operation.
    verify_integrity(
        encrypted_volume,
        key,
        nonce,
        original_shape,
        original_dtype,
        integrity_tag,
    )

    restored = encrypted_volume.copy()

    for round_number in reversed(range(2)):
        restored = decrypt_round(
            restored, key, nonce, round_number
        )

    return trim_volume(restored, original_shape)


def test_encryption():
    key = bytes(range(32))
    nonce = bytes(range(16))

    for dtype in (np.uint8, np.uint16):
        original = np.arange(
            8 * 8 * 8, dtype=np.uint16
        ).reshape(8, 8, 8)

        if dtype == np.uint8:
            original = (original % 256).astype(np.uint8)

        encrypted, shape, original_dtype, tag = encrypt_volume(
            original, key, nonce
        )

        decrypted = decrypt_volume(
            encrypted, key, nonce,
            shape, original_dtype, tag
        )

        assert np.array_equal(original, decrypted)
        assert decrypted.dtype == original.dtype

        print(f"{dtype} authenticated recovery passed.")

        # Test that a modified encrypted volume is rejected.
        modified = encrypted.copy()
        modified[0, 0, 0] ^= 1

        try:
            decrypt_volume(
                modified, key, nonce,
                shape, original_dtype, tag
            )
            raise AssertionError("Modified data was accepted.")
        except ValueError:
            print(f"{dtype} tamper rejection passed.")

    print("All authenticated encryption integration tests passed.")


if __name__ == "__main__":
    test_encryption()


def decrypt_volume_unverified(encrypted_volume, key, nonce, original_shape, original_dtype):
    """EXPERIMENT-ONLY path: decrypts WITHOUT integrity verification (key sensitivity and robustness tests)."""
    validate_key_nonce(key, nonce)
    restored = encrypted_volume.copy()
    for round_number in reversed(range(2)):
        restored = decrypt_round(restored, key, nonce, round_number)
    return trim_volume(restored, original_shape)
