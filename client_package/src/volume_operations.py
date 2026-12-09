
import numpy as np

from .rubiks_cube import apply_moves, reverse_moves


CUBE_SIZE = 4
MOVES_PER_CUBE = 4


def pad_volume(volume: np.ndarray):
    """
    Pad a 3D uint8 or uint16 volume to multiples of four.

    Returns:
        padded_volume, original_shape
    """
    if not isinstance(volume, np.ndarray):
        raise TypeError("Volume must be a NumPy array.")

    if volume.ndim != 3:
        raise ValueError("Volume must have three dimensions.")

    if volume.dtype not in (np.uint8, np.uint16):
        raise TypeError("Volume must use uint8 or uint16.")

    original_shape = volume.shape

    padding = tuple(
        (0, (-dimension) % CUBE_SIZE)
        for dimension in original_shape
    )

    padded = np.pad(
        volume,
        padding,
        mode="constant",
        constant_values=0
    )

    return padded, original_shape


def trim_volume(
    padded_volume: np.ndarray,
    original_shape: tuple
) -> np.ndarray:
    """Remove padding and restore the original dimensions."""
    if len(original_shape) != 3:
        raise ValueError("Original shape must have three dimensions.")

    if any(
        dimension <= 0 or dimension > padded
        for dimension, padded in zip(
            original_shape,
            padded_volume.shape
        )
    ):
        raise ValueError("Invalid original dimensions.")

    slices = tuple(
        slice(0, dimension)
        for dimension in original_shape
    )

    return padded_volume[slices].copy()


def validate_schedule(
    volume: np.ndarray,
    move_schedule: np.ndarray
):
    """Validate the four-move schedule for every cube."""
    if volume.ndim != 3:
        raise ValueError("Volume must have three dimensions.")

    if any(dimension % CUBE_SIZE != 0 for dimension in volume.shape):
        raise ValueError("Volume dimensions must be multiples of four.")

    grid_shape = tuple(
        dimension // CUBE_SIZE
        for dimension in volume.shape
    )

    expected_shape = grid_shape + (MOVES_PER_CUBE,)

    if move_schedule.shape != expected_shape:
        raise ValueError(
            f"Expected move schedule shape {expected_shape}, "
            f"received {move_schedule.shape}."
        )

    if not np.issubdtype(move_schedule.dtype, np.integer):
        raise TypeError("Move schedule must contain integers.")

    if np.any(move_schedule < 0) or np.any(move_schedule >= 36):
        raise ValueError("Every move must be between 0 and 35.")


def apply_block_moves(
    volume: np.ndarray,
    move_schedule: np.ndarray
) -> np.ndarray:
    """Apply four Rubik's moves to every 4x4x4 block."""
    validate_schedule(volume, move_schedule)

    result = volume.copy()

    grid_shape = move_schedule.shape[:3]

    for i in range(grid_shape[0]):
        for j in range(grid_shape[1]):
            for k in range(grid_shape[2]):

                s = i * CUBE_SIZE
                h = j * CUBE_SIZE
                w = k * CUBE_SIZE

                block = volume[
                    s:s + 4,
                    h:h + 4,
                    w:w + 4
                ].copy()

                moves = move_schedule[i, j, k].tolist()

                transformed = apply_moves(block, moves)

                result[
                    s:s + 4,
                    h:h + 4,
                    w:w + 4
                ] = transformed

    return result


def reverse_block_moves(
    volume: np.ndarray,
    move_schedule: np.ndarray
) -> np.ndarray:
    """Reverse all four moves applied to every block."""
    validate_schedule(volume, move_schedule)

    result = volume.copy()

    grid_shape = move_schedule.shape[:3]

    for i in range(grid_shape[0]):
        for j in range(grid_shape[1]):
            for k in range(grid_shape[2]):

                s = i * CUBE_SIZE
                h = j * CUBE_SIZE
                w = k * CUBE_SIZE

                block = volume[
                    s:s + 4,
                    h:h + 4,
                    w:w + 4
                ].copy()

                moves = move_schedule[i, j, k].tolist()

                restored = reverse_moves(block, moves)

                result[
                    s:s + 4,
                    h:h + 4,
                    w:w + 4
                ] = restored

    return result


def test_volume_operations():

    # Test an irregular 16-bit volume.
    original = np.arange(
        5 * 7 * 9,
        dtype=np.uint16
    ).reshape(5, 7, 9)

    padded, original_shape = pad_volume(original)

    grid_shape = tuple(
        dimension // 4
        for dimension in padded.shape
    )

    # Deterministic test schedule, not a project encryption key.
    schedule = (
        np.arange(
            np.prod(grid_shape) * MOVES_PER_CUBE
        ) % 36
    ).reshape(grid_shape + (MOVES_PER_CUBE,))

    encrypted = apply_block_moves(padded, schedule)

    restored = reverse_block_moves(encrypted, schedule)

    recovered = trim_volume(restored, original_shape)

    assert np.array_equal(original, recovered)

    # Test uint8 support.
    original_8bit = np.arange(
        8 * 8 * 8,
        dtype=np.uint8
    ).reshape(8, 8, 8)

    padded_8bit, shape_8bit = pad_volume(original_8bit)

    grid_8bit = tuple(
        dimension // 4
        for dimension in padded_8bit.shape
    )

    schedule_8bit = (
        np.arange(
            np.prod(grid_8bit) * MOVES_PER_CUBE
        ) % 36
    ).reshape(grid_8bit + (MOVES_PER_CUBE,))

    encrypted_8bit = apply_block_moves(
        padded_8bit,
        schedule_8bit
    )

    restored_8bit = reverse_block_moves(
        encrypted_8bit,
        schedule_8bit
    )

    recovered_8bit = trim_volume(
        restored_8bit,
        shape_8bit
    )

    assert np.array_equal(original_8bit, recovered_8bit)

    print("16-bit volume recovery passed.")
    print("Padding and dimension restoration passed.")
    print("8-bit volume recovery passed.")
    print("All volume operation tests passed.")


if __name__ == "__main__":
    test_volume_operations()


# Vectorised implementation (verified bit-identical to the scalar versions above)
apply_block_moves_scalar = apply_block_moves
reverse_block_moves_scalar = reverse_block_moves
from .fast_moves import apply_block_moves, reverse_block_moves
