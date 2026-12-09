import os, sys, secrets, tempfile, zipfile, importlib
from pathlib import Path
ROOT = Path(__file__).resolve().parent
os.chdir(ROOT); sys.path.insert(0, str(ROOT))
fails = []
def check(name, fn):
    try:
        r = fn(); print("OK    " + name + (" (" + str(r) + ")" if r else ""), flush=True)
    except Exception as e:
        fails.append(name); print("FAIL  " + name + ": " + str(e)[:300], flush=True)
def libs():
    for m in ("numpy", "pandas", "matplotlib", "streamlit", "pydicom", "cryptography"): importlib.import_module(m)
    extra = []
    for m in ("skimage", "scipy", "torch"):
        try: importlib.import_module(m)
        except Exception: extra.append(m)
    return "experiment libraries missing: " + ", ".join(extra) if extra else "all libraries present"
def roundtrip():
    import numpy as np
    from src.encryption import encrypt_volume, decrypt_volume
    K, N = secrets.token_bytes(32), secrets.token_bytes(16)
    for dt, mx in ((np.uint16, 65536), (np.uint8, 256)):
        v = np.random.default_rng(1).integers(0, mx, (8, 16, 16), dtype=dt)
        c, s, d, t = encrypt_volume(v, K, N)
        assert np.array_equal(decrypt_volume(c, K, N, s, d, t), v), "round trip differs"
        bad = bytearray(K); bad[0] ^= 1
        try:
            decrypt_volume(c, bytes(bad), N, s, d, t); raise AssertionError("wrong key accepted")
        except ValueError:
            pass
    return "16-bit and 8-bit exact, wrong key rejected"
def demo():
    import numpy as np
    from src.dicom_io import load_dicom_series, select_middle_slices, extract_raw_pixels
    from src.dicom_package import create_package, restore_package
    zp = ROOT / "demo" / "demo_series.zip"
    if not zp.exists(): return "skipped, demo file not found"
    with tempfile.TemporaryDirectory() as td:
        zipfile.ZipFile(zp).extractall(td)
        ds = select_middle_slices(load_dicom_series(td), 16); vol = extract_raw_pixels(ds)
        K, N = secrets.token_bytes(32), secrets.token_bytes(16)
        pkg = Path(td) / "p.npz"; create_package(ds, vol, K, N, pkg)
        v2, h2 = restore_package(pkg, K)
        assert np.array_equal(v2, vol) and len(h2) == 16, "package round trip differs"
        bad = bytearray(K); bad[0] ^= 1
        try:
            restore_package(pkg, bytes(bad)); raise AssertionError("wrong key accepted")
        except ValueError:
            pass
    return "package round trip exact, headers restored, wrong key rejected"
def pages():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file("app.py", default_timeout=120).run(); bad = []
    for p in ["Overview", "1. Key management", "2. Encrypt DICOM series", "3. Decrypt package", "4. Security analysis", "5. Comparison", "6. Export results"]:
        at.sidebar.radio(key="nav").set_value(p).run()
        if at.exception: bad.append(p)
    assert not bad, "pages with errors: " + ", ".join(bad)
    return "7 pages"
check("Libraries", libs); check("Encryption round trip", roundtrip); check("Demo DICOM series", demo); check("Application pages", pages)
print(); print("ALL CHECKS PASSED" if not fails else "SOME CHECKS FAILED: " + ", ".join(fails))
sys.exit(1 if fails else 0)
