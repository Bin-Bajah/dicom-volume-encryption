
import numpy as np

from .key_derivation import shake_bytes, validate_key_nonce


def get_bit_depth(volume):
    if volume.dtype == np.uint8:
        return 8
    if volume.dtype == np.uint16:
        return 16
    raise TypeError("Volume must have dtype uint8 or uint16.")


def derive_sbox(key, nonce, bits):
    """Create a deterministic, key-dependent substitution table."""
    size = 1 << bits

    random_bytes = shake_bytes(
        key,
        nonce,
        b"diffusion-sbox-v1",
        size * 8
    )

    random_values = np.frombuffer(random_bytes, dtype="<u8")
    sbox = np.argsort(random_values, kind="stable").astype(
        np.uint16 if bits == 16 else np.uint8
    )

    inverse = np.empty(size, dtype=sbox.dtype)
    inverse[sbox] = np.arange(size, dtype=sbox.dtype)

    return sbox, inverse


def derive_key_stream(key, nonce, label, shape, bits):
    """Generate a deterministic key stream for one diffusion pass."""
    count = int(np.prod(shape))
    bytes_per_value = bits // 8

    random_bytes = shake_bytes(
        key,
        nonce,
        label,
        count * bytes_per_value
    )

    dtype = "<u2" if bits == 16 else "u1"
    return np.frombuffer(random_bytes, dtype=dtype).reshape(shape)


def transform_pass(matrix, key_stream, sbox, inverse_sbox,
                   bits, direction, decrypt=False):
    """Apply or reverse one chained diffusion pass."""
    mask = (1 << bits) - 1
    result = np.empty_like(matrix)

    line_count, line_length = matrix.shape
    previous = np.zeros(line_count, dtype=np.uint32)

    if direction == "forward":
        positions = range(line_length)
    elif direction == "backward":
        positions = range(line_length - 1, -1, -1)
    else:
        raise ValueError("Direction must be forward or backward.")

    for position in positions:
        current = matrix[:, position].astype(np.uint32)
        key_values = key_stream[:, position].astype(np.uint32)

        if not decrypt:
            indexes = (current + previous) & mask
            transformed = (
                sbox[indexes].astype(np.uint32) ^ key_values
            )
            result[:, position] = transformed.astype(matrix.dtype)
            previous = transformed
        else:
            cipher_value = current
            substituted = inverse_sbox[
                (cipher_value ^ key_values).astype(np.int64)
            ].astype(np.uint32)

            plain_value = (substituted - previous) & mask
            result[:, position] = plain_value.astype(matrix.dtype)
            previous = cipher_value

    return result


def diffuse_volume(volume, key, nonce, decrypt=False):
    """
    Apply four chained diffusion passes to a 3D uint8 or uint16 volume.

    Encryption order:
        1. Rows forward
        2. Rows backward
        3. Columns forward
        4. Columns backward

    Decryption reverses that order.
    """
    validate_key_nonce(key, nonce)

    if not isinstance(volume, np.ndarray) or volume.ndim != 3:
        raise ValueError("Volume must be a 3D NumPy array.")

    bits = get_bit_depth(volume)

    if any(dimension <= 0 for dimension in volume.shape):
        raise ValueError("Volume dimensions must be positive.")

    mask = (1 << bits) - 1
    if np.any(volume > mask):
        raise ValueError("Volume contains values outside its bit depth.")

    original_shape = volume.shape
    matrix = np.ascontiguousarray(
        volume.reshape(original_shape[0] * original_shape[1],
                       original_shape[2])
    )

    sbox, inverse_sbox = derive_sbox(key, nonce, bits)

    passes = [
        ("rows-forward", "rows", "forward"),
        ("rows-backward", "rows", "backward"),
        ("columns-forward", "columns", "forward"),
        ("columns-backward", "columns", "backward"),
    ]

    if decrypt:
        passes.reverse()

    for label, orientation, direction in passes:
        key_stream = derive_key_stream(
            key,
            nonce,
            ("diffusion-" + label + "-v1").encode("ascii"),
            matrix.shape,
            bits
        )

        if orientation == "columns":
            working = matrix.T
            working_key = key_stream.T
        else:
            working = matrix
            working_key = key_stream

        transformed = transform_pass(
            working,
            working_key,
            sbox,
            inverse_sbox,
            bits,
            direction,
            decrypt=decrypt
        )

        if orientation == "columns":
            matrix = np.ascontiguousarray(transformed.T)
        else:
            matrix = transformed

    return matrix.reshape(original_shape)


def run_tests():
    key = bytes(range(32))
    nonce = bytes(range(16))

    # Test 16-bit data.
    volume16 = np.random.default_rng(10).integers(
        0, 65536, size=(8, 12, 16), dtype=np.uint16
    )

    encrypted16 = diffuse_volume(volume16, key, nonce)
    decrypted16 = diffuse_volume(
        encrypted16, key, nonce, decrypt=True
    )

    assert encrypted16.dtype == np.uint16
    assert encrypted16.shape == volume16.shape
    assert np.array_equal(volume16, decrypted16)
    assert not np.array_equal(volume16, encrypted16)

    print("16-bit diffusion and exact recovery passed.")

    # Test 8-bit data.
    volume8 = np.random.default_rng(20).integers(
        0, 256, size=(8, 12, 16), dtype=np.uint8
    )

    encrypted8 = diffuse_volume(volume8, key, nonce)
    decrypted8 = diffuse_volume(
        encrypted8, key, nonce, decrypt=True
    )

    assert encrypted8.dtype == np.uint8
    assert encrypted8.shape == volume8.shape
    assert np.array_equal(volume8, decrypted8)
    assert not np.array_equal(volume8, encrypted8)

    print("8-bit diffusion and exact recovery passed.")

    # Verify that a different key changes the ciphertext.
    another_key = bytes(reversed(range(32)))
    different_cipher = diffuse_volume(volume16, another_key, nonce)

    assert not np.array_equal(encrypted16, different_cipher)

    print("Key variation test passed.")
    print("All diffusion tests passed.")


if __name__ == "__main__":
    run_tests()
