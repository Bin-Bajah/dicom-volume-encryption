import sys, time, secrets
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
p = ROOT / "src" / "volume_operations.py"; t = p.read_text(encoding="utf-8")
if "fast_moves" not in t:
    t += "\n\n# Vectorised implementation (verified bit-identical to the scalar versions above)\napply_block_moves_scalar = apply_block_moves\nreverse_block_moves_scalar = reverse_block_moves\nfrom .fast_moves import apply_block_moves, reverse_block_moves\n"
    p.write_text(t, encoding="utf-8"); print("PATCHED volume_operations.py")
p = ROOT / "src" / "encryption.py"; t = p.read_text(encoding="utf-8")
if "decrypt_volume_unverified" not in t:
    t += '''

def decrypt_volume_unverified(encrypted_volume, key, nonce, original_shape, original_dtype):
    """EXPERIMENT-ONLY path: decrypts WITHOUT integrity verification (key sensitivity and robustness tests)."""
    validate_key_nonce(key, nonce)
    restored = encrypted_volume.copy()
    for round_number in reversed(range(2)):
        restored = decrypt_round(restored, key, nonce, round_number)
    return trim_volume(restored, original_shape)
'''
    p.write_text(t, encoding="utf-8"); print("PATCHED encryption.py (unverified path added)")
import numpy as np
import src.volume_operations as vo
from src.encryption import encrypt_volume, decrypt_volume, decrypt_volume_unverified
rng = np.random.default_rng(3)
for shp, dt, mx in (((8, 12, 16), np.uint16, 65536), ((16, 64, 64), np.uint16, 65536), ((8, 8, 8), np.uint8, 256)):
    v = rng.integers(0, mx, shp, dtype=dt); g = tuple(d // 4 for d in shp)
    sch = rng.integers(0, 36, (*g, 4)).astype(np.int16)
    a, b = vo.apply_block_moves(v, sch), vo.apply_block_moves_scalar(v, sch)
    c, d = vo.reverse_block_moves(v, sch), vo.reverse_block_moves_scalar(v, sch)
    assert a.dtype == v.dtype and np.array_equal(a, b) and np.array_equal(c, d) and np.array_equal(vo.reverse_block_moves(a, sch), v)
    print("FAST == SCALAR (apply + reverse + inverse):", shp, np.dtype(dt).name)
K, N = secrets.token_bytes(32), secrets.token_bytes(16)
v = np.random.default_rng(1).integers(0, 65536, (16, 512, 512), dtype=np.uint16)
t0 = time.perf_counter(); c, shp, dty, tag = encrypt_volume(v, K, N); te = time.perf_counter() - t0
t0 = time.perf_counter(); r = decrypt_volume(c, K, N, shp, dty, tag); td = time.perf_counter() - t0
assert np.array_equal(r, v) and np.array_equal(decrypt_volume_unverified(c, K, N, shp, dty), v)
print(f"16x512x512 uint16: encrypt {te:.2f}s, decrypt {td:.2f}s (was ~27s); exact recovery OK")
