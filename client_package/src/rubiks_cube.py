
import numpy as np


CUBE_SIZE = 4
TOTAL_MOVES = 36


def decode_move(move: int) -> tuple[int, int, int]:
    """
    Decode a move number into:
    axis, layer, quarter-turns.

    axis:  0 = slices, 1 = rows, 2 = columns
    layer: 0, 1, 2, or 3
    turns: 1 = 90°, 2 = 180°, 3 = 270°
    """
    if not isinstance(move, (int, np.integer)):
        raise TypeError("Move must be an integer.")

    if not 0 <= move < TOTAL_MOVES:
        raise ValueError("Move must be between 0 and 35.")

    axis = move // 12
    layer = (move % 12) // 3
    turns = (move % 3) + 1

    return axis, layer, turns


def rotate_layer(
    cube: np.ndarray,
    axis: int,
    layer: int,
    turns: int
) -> np.ndarray:
    """
    Rotate one 4x4 layer of a 4x4x4 cube.

    The input cube is not modified.
    """
    if not isinstance(cube, np.ndarray):
        raise TypeError("Cube must be a NumPy array.")

    if cube.shape != (4, 4, 4):
        raise ValueError("Cube must have shape (4, 4, 4).")

    if axis not in (0, 1, 2):
        raise ValueError("Axis must be 0, 1, or 2.")

    if layer not in range(4):
        raise ValueError("Layer must be between 0 and 3.")

    if turns not in (1, 2, 3):
        raise ValueError("Turns must be 1, 2, or 3.")

    result = cube.copy()

    # Select the two dimensions forming the rotating plane.
    index = [slice(None)] * 3
    index[axis] = layer
    index = tuple(index)

    # Rotate the selected 4x4 plane.
    result[index] = np.rot90(
        result[index],
        k=turns
    )

    return result


def apply_move(
    cube: np.ndarray,
    move: int,
    inverse: bool = False
) -> np.ndarray:
    """
    Apply one of the 36 defined Rubik's Cube moves.

    If inverse=True, reverse the move.
    """
    axis, layer, turns = decode_move(move)

    if inverse:
        turns = (-turns) % 4

    result = cube.copy()

    if turns == 0:
        return result

    return rotate_layer(
        result,
        axis,
        layer,
        turns
    )


def apply_moves(
    cube: np.ndarray,
    moves: list[int]
) -> np.ndarray:
    """Apply a sequence of moves in their given order."""
    result = cube.copy()

    for move in moves:
        result = apply_move(result, move)

    return result


def reverse_moves(
    cube: np.ndarray,
    moves: list[int]
) -> np.ndarray:
    """Reverse a sequence of moves in reverse order."""
    result = cube.copy()

    for move in reversed(moves):
        result = apply_move(result, move, inverse=True)

    return result


def test_all_moves() -> bool:
    """Test that all 36 moves can be reversed exactly."""
    original = np.arange(
        64,
        dtype=np.uint16
    ).reshape(4, 4, 4)

    for move in range(TOTAL_MOVES):
        encrypted = apply_move(original, move)
        decrypted = apply_move(
            encrypted,
            move,
            inverse=True
        )

        if not np.array_equal(original, decrypted):
            raise AssertionError(
                f"Move {move} failed its inverse test."
            )

    # Test a complete sequence of moves.
    sequence = [
        0, 5, 11, 14, 19, 23,
        26, 31, 34, 8, 17, 29
    ]

    encrypted = apply_moves(original, sequence)
    decrypted = reverse_moves(encrypted, sequence)

    if not np.array_equal(original, decrypted):
        raise AssertionError("Sequence reversal failed.")

    return True


if __name__ == "__main__":
    if test_all_moves():
        print("All 36 individual move tests passed.")
        print("Move sequence reversal passed.")
        print("All tests completed successfully.")
