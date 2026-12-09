
import numpy as np

from .key_derivation import derive_cube_permutation


CUBE_SIZE = 4


def _volume_to_blocks(volume: np.ndarray):
    """Convert a padded volume into an ordered array of 4x4x4 cubes."""
    if not isinstance(volume, np.ndarray) or volume.ndim != 3:
        raise ValueError("Volume must be a 3D NumPy array.")

    if any(dimension % 4 != 0 for dimension in volume.shape):
        raise ValueError("All volume dimensions must be multiples of four.")

    gs, gh, gw = (
        dimension // 4 for dimension in volume.shape
    )

    blocks = (
        volume
        .reshape(gs, 4, gh, 4, gw, 4)
        .transpose(0, 2, 4, 1, 3, 5)
        .reshape(-1, 4, 4, 4)
    )

    return blocks, (gs, gh, gw)


def _blocks_to_volume(blocks: np.ndarray, grid_shape: tuple):
    """Reconstruct a 3D volume from ordered 4x4x4 cubes."""
    gs, gh, gw = grid_shape

    return (
        blocks
        .reshape(gs, gh, gw, 4, 4, 4)
        .transpose(0, 3, 1, 4, 2, 5)
        .reshape(gs * 4, gh * 4, gw * 4)
    )


def permute_cube_positions(
    volume: np.ndarray,
    key: bytes,
    nonce: bytes,
    inverse: bool = False
) -> np.ndarray:
    """
    Shuffle all 4x4x4 cube positions using SHAKE-256.

    inverse=False: original positions -> shuffled positions
    inverse=True: shuffled positions -> original positions
    """
    blocks, grid_shape = _volume_to_blocks(volume)

    permutation = derive_cube_permutation(
        key,
        nonce,
        len(blocks)
    )

    if inverse:
        restored = np.empty_like(blocks)
        restored[permutation] = blocks
        output_blocks = restored
    else:
        output_blocks = blocks[permutation]

    return _blocks_to_volume(
        output_blocks,
        grid_shape
    )


def test_cube_permutation():
    """Test permutation and exact volume recovery."""

    original = np.arange(
        8 * 12 * 16,
        dtype=np.uint16
    ).reshape(8, 12, 16)

    key = bytes(range(32))
    nonce = bytes(range(16))

    shuffled = permute_cube_positions(
        original,
        key,
        nonce
    )

    recovered = permute_cube_positions(
        shuffled,
        key,
        nonce,
        inverse=True
    )

    assert np.array_equal(original, recovered)

    assert shuffled.shape == original.shape
    assert shuffled.dtype == original.dtype

    assert not np.array_equal(original, shuffled)

    print("Cube position shuffling passed.")
    print("Volume shape preservation passed.")
    print("16-bit data type preservation passed.")
    print("Inverse permutation recovery passed.")
    print("All cube permutation tests passed.")


if __name__ == "__main__":
    test_cube_permutation()
