import sys, copy, secrets, tempfile, inspect
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd, pydicom

p = ROOT / "src" / "move_schedule.py"; s = p.read_text(encoding="utf-8")
if "rubiks-move-schedule-v1" in s:
    a = 'b"rubiks-move-schedule-v1"'; b = '+ cube_count.to_bytes(8, "little")'
    assert s.count(a) == 1 and s.count(b) == 1, "unexpected move_schedule.py layout"
    s = s.replace(a, 'b"rubiks-move-schedule-v2"').replace(b, '+ b"".join(int(x).to_bytes(8, "little") for x in grid_shape)')
    p.write_text(s, encoding="utf-8"); print("PATCHED move_schedule.py (label v2, full grid shape)")
else:
    print("move_schedule.py already patched")

from src.move_schedule import derive_move_schedule, test_move_schedule
from src.diffusion import derive_sbox, run_tests as diff_tests
from src.header_encryption import derive_header_nonce
from src.encryption import encrypt_volume, decrypt_volume
from src.dicom_io import load_dicom_series, extract_raw_pixels, serialize_dicom_header, deserialize_dicom_header
from src.dicom_restore import restore_dicom_series

K, N = secrets.token_bytes(32), secrets.token_bytes(16)
test_move_schedule(); diff_tests()
a = derive_move_schedule(K, N, (4, 8, 2), 0); b = derive_move_schedule(K, N, (8, 4, 2), 0)
assert a.shape == (4, 8, 2, 4) and b.shape == (8, 4, 2, 4) and not np.array_equal(a.ravel(), b.ravel())
print("AUDIT move schedule: full grid shape bound into derivation: OK")
for bits in (8, 16):
    sb, inv = derive_sbox(K, N, bits)
    assert np.array_equal(np.sort(sb), np.arange(1 << bits)) and np.array_equal(inv[sb], np.arange(1 << bits))
print("AUDIT S-box bijective with correct inverse (8 and 16 bit): OK")
assert len({derive_header_nonce(K, N, i) for i in range(5000)}) == 5000
print("AUDIT per-slice header GCM nonces unique over 5000 slices: OK")
for dt, mx in ((np.uint8, 256), (np.uint16, 65536)):
    v = np.random.default_rng(5).integers(0, mx, (5, 7, 9), dtype=dt)
    c, shp, dty, tag = encrypt_volume(v, K, N)
    r = decrypt_volume(c, K, N, shp, dty, tag)
    assert np.array_equal(r, v) and r.dtype == v.dtype
print("AUDIT encrypt/decrypt round trip after patch (uint8, uint16, irregular shape): OK")

df = pd.read_csv(ROOT / "data" / "selected" / "selected_series.csv"); diffs = {}
for pid in df.PatientID:
    ds = load_dicom_series(str(ROOT / "data" / "selected" / pid)); vol = extract_raw_pixels(ds); hdrs = []
    for d in ds:
        h = copy.deepcopy(d)
        if "PixelData" in h: del h.PixelData
        hdrs.append(deserialize_dicom_header(serialize_dicom_header(h)))
    with tempfile.TemporaryDirectory() as td:
        files = sorted(restore_dicom_series(vol, hdrs, td))
        for d, f in zip(ds, files):
            r = pydicom.dcmread(str(f))
            for el in d:
                if el.tag == 0x7FE00010: continue
                kw = el.keyword or str(el.tag)
                if el.tag not in r: diffs.setdefault((kw, "MISSING"), []).append(pid); continue
                try: same = (r[el.tag].value == el.value)
                except Exception: same = False
                if not same: diffs.setdefault((kw, str(el.value)[:30] + " -> " + str(r[el.tag].value)[:30]), []).append(pid)
            for el in r:
                if el.tag != 0x7FE00010 and el.tag not in d: diffs.setdefault((el.keyword or str(el.tag), "ADDED"), []).append(pid)
if not diffs: print("AUDIT header restoration: every element identical except PixelData: OK")
else:
    print("AUDIT header restoration: DIFFERENCES FOUND")
    for (kw, chg), pids in sorted(diffs.items())[:40]: print("  HEADER DIFF", kw, "|", chg, "| patients:", len(set(pids)))

import src.rubiks_cube as rc, src.volume_operations as vo, src.cube_permutation as cp, src.encryption as en
print("=" * 30, "SOURCES")
for f in (rc.rotate_layer, rc.apply_move, rc.apply_moves, rc.reverse_moves, vo.apply_block_moves, vo.reverse_block_moves, cp._volume_to_blocks, cp._blocks_to_volume, cp.permute_cube_positions, en.decrypt_volume):
    print(inspect.getsource(f))
