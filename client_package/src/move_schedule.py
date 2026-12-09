
import numpy as np

from .key_derivation import shake_bytes, validate_key_nonce

TOTAL_MOVES = 36
MOVES_PER_CUBE = 4


def derive_move_schedule(key, nonce, grid_shape, round_number):
    validate_key_nonce(key, nonce)

    if len(grid_shape) != 3 or any(
        not isinstance(x, (int, np.integer)) or x <= 0
        for x in grid_shape
    ):
        raise ValueError("Grid shape must contain three positive integers.")

    if round_number not in (0, 1):
        raise ValueError("Round number must be 0 or 1.")

    cube_count = int(np.prod(grid_shape))

    label = (
        b"rubiks-move-schedule-v2"
        + round_number.to_bytes(4, "little")
        + b"".join(int(x).to_bytes(8, "little") for x in grid_shape)
    )

    byte_count = cube_count * MOVES_PER_CUBE * 8

    random_bytes = shake_bytes(
        key, nonce, label, byte_count
    )

    random_values = np.frombuffer(
        random_bytes, dtype="<u8"
    )

    moves = (
        random_values % TOTAL_MOVES
    ).astype(np.int16)

    return moves.reshape(
        *grid_shape, MOVES_PER_CUBE
    )


def test_move_schedule():
    key = bytes(range(32))
    nonce = bytes(range(16))

    grid_shape = (2, 3, 4)

    first = derive_move_schedule(
        key, nonce, grid_shape, 0
    )
    repeated = derive_move_schedule(
        key, nonce, grid_shape, 0
    )
    second_round = derive_move_schedule(
        key, nonce, grid_shape, 1
    )

    assert first.shape == (2, 3, 4, 4)
    assert np.array_equal(first, repeated)
    assert np.all((first >= 0) & (first < 36))
    assert not np.array_equal(first, second_round)

    print("Move schedule shape passed.")
    print("Deterministic schedule test passed.")
    print("Move range validation passed.")
    print("Round separation test passed.")
    print("All move schedule tests passed.")


if __name__ == "__main__":
    test_move_schedule()
