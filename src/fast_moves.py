import numpy as np
from .rubiks_cube import decode_move

def _to_blocks(volume):
    gs, gh, gw = (d // 4 for d in volume.shape)
    b = volume.reshape(gs, 4, gh, 4, gw, 4).transpose(0, 2, 4, 1, 3, 5).reshape(-1, 4, 4, 4)
    return np.array(b, order="C", copy=True), (gs, gh, gw)

def _from_blocks(blocks, grid):
    gs, gh, gw = grid
    out = blocks.reshape(gs, gh, gw, 4, 4, 4).transpose(0, 3, 1, 4, 2, 5).reshape(gs * 4, gh * 4, gw * 4)
    return np.array(out, order="C", copy=True)

def _step(blocks, moves, inverse):
    for m in np.unique(moves):
        axis, layer, turns = decode_move(int(m))
        if inverse:
            turns = (-turns) % 4
        if turns == 0:
            continue
        idx = np.nonzero(moves == m)[0]
        sub = blocks[idx]
        sl = [slice(None)] * 4
        sl[axis + 1] = layer
        sl = tuple(sl)
        sub[sl] = np.rot90(sub[sl], k=turns, axes=(1, 2)).copy()
        blocks[idx] = sub

def apply_block_moves(volume, move_schedule):
    from .volume_operations import validate_schedule
    validate_schedule(volume, move_schedule)
    blocks, grid = _to_blocks(volume)
    sched = np.asarray(move_schedule).reshape(-1, 4)
    for step in range(4):
        _step(blocks, sched[:, step], False)
    return _from_blocks(blocks, grid)

def reverse_block_moves(volume, move_schedule):
    from .volume_operations import validate_schedule
    validate_schedule(volume, move_schedule)
    blocks, grid = _to_blocks(volume)
    sched = np.asarray(move_schedule).reshape(-1, 4)
    for step in reversed(range(4)):
        _step(blocks, sched[:, step], True)
    return _from_blocks(blocks, grid)
