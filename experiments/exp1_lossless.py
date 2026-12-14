import sys, os, secrets, hashlib, tempfile, time, copy
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import log_key
import numpy as np, pandas as pd, pydicom
from skimage.metrics import structural_similarity as ssim_fn

def u16(a):
    a = np.ascontiguousarray(a)
    return a.view(np.uint16) if a.dtype == np.int16 else a

def run_one(pid):
    from src.dicom_io import load_dicom_series, extract_raw_pixels
    from src.dicom_package import create_package, restore_package
    from src.dicom_restore import restore_dicom_series
    folder = ROOT / "data" / "selected" / pid
    ds = load_dicom_series(str(folder))
    vol = extract_raw_pixels(ds)
    orig_native = np.stack([d.pixel_array for d in ds])
    key, nonce = secrets.token_bytes(32), secrets.token_bytes(16); log_key("E1", pid, "volume", key, nonce)
    r = dict(patient=pid, modality=ds[0].Modality, slices=len(ds), shape=str(orig_native.shape), dtype=str(orig_native.dtype))
    with tempfile.TemporaryDirectory() as td:
        td = Path(td); pkg = td / "p.npz"
        t = time.perf_counter(); create_package(ds, vol, key, nonce, pkg); r["encrypt_s"] = round(time.perf_counter() - t, 3)
        r["package_mb"] = round(pkg.stat().st_size / 1e6, 2)
        t = time.perf_counter(); v2, h2 = restore_package(pkg, key)
        out = td / "out"; files = restore_dicom_series(v2, h2, out); r["restore_s"] = round(time.perf_counter() - t, 3)
        r["integrity_verified"] = True
        rds = [pydicom.dcmread(str(f)) for f in sorted(out.glob("*.dcm"))]
        rest_native = np.stack([d.pixel_array for d in rds])
        r["orig_sha256"] = hashlib.sha256(np.ascontiguousarray(orig_native).tobytes()).hexdigest()
        r["restored_sha256"] = hashlib.sha256(np.ascontiguousarray(rest_native).tobytes()).hexdigest()
        r["hash_match"] = r["orig_sha256"] == r["restored_sha256"] and orig_native.dtype == rest_native.dtype
        a, b = u16(orig_native).astype(np.float64), u16(rest_native).astype(np.float64)
        mse = float(np.mean((a - b) ** 2)); r["mse"] = mse
        r["psnr"] = float("inf") if mse == 0 else 10 * np.log10(65535.0 ** 2 / mse)
        r["ssim"] = float(np.mean([ssim_fn(a[i], b[i], data_range=65535.0) for i in range(a.shape[0])]))
        keys = ["PatientID","StudyInstanceUID","SeriesInstanceUID","SOPInstanceUID","InstanceNumber","Modality","Rows","Columns","BitsAllocated","PixelRepresentation"]
        r["header_match"] = all(str(d0.get(k)) == str(d1.get(k)) for d0, d1 in zip(ds, rds) for k in keys)
        bad = bytearray(key); bad[0] ^= 1
        try: restore_package(pkg, bytes(bad)); r["wrong_key_rejected"] = False; r["wrong_key_msg"] = ""
        except Exception as e: r["wrong_key_rejected"] = True; r["wrong_key_msg"] = str(e)[:60]
        with np.load(pkg, allow_pickle=False) as z: arrs = {k: z[k].copy() for k in z.files}
        cv = arrs["cipher_volume"]; cv.flat[cv.size // 2] ^= 1
        bad_pkg = td / "t.npz"; np.savez_compressed(bad_pkg, **arrs)
        try: restore_package(bad_pkg, key); r["tamper_rejected"] = False
        except Exception: r["tamper_rejected"] = True
    return r

if __name__ == "__main__":
    df = pd.read_csv(ROOT / "data" / "selected" / "selected_series.csv")
    pids = list(df.PatientID)
    t0 = time.perf_counter(); res = []
    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as ex:
        for r in ex.map(run_one, pids):
            res.append(r); print(r["patient"], "hash_match", r["hash_match"], "mse", r["mse"], "ssim", round(r["ssim"], 6), "wrongkey", r["wrong_key_rejected"], "tamper", r["tamper_rejected"], flush=True)
    out = pd.DataFrame(res); out.insert(0, "dataset", ["A" if m == "CT" else "B" for m in out.modality])
    out.to_csv(ROOT / "results" / "e1_lossless.csv", index=False)
    print("\nVolumes:", len(out), "| hash match:", int(out.hash_match.sum()), "| MSE==0:", int((out.mse == 0).sum()), "| SSIM==1:", int((out.ssim == 1).sum()))
    print("Header match:", int(out.header_match.sum()), "| wrong key rejected:", int(out.wrong_key_rejected.sum()), "| tamper rejected:", int(out.tamper_rejected.sum()))
    print("Mean encrypt s:", round(out.encrypt_s.mean(), 2), "| mean restore s:", round(out.restore_s.mean(), 2), "| total s:", round(time.perf_counter() - t0, 1))
    print("E1 PASSED" if (out.hash_match.all() and out.header_match.all() and out.wrong_key_rejected.all() and out.tamper_rejected.all() and (out.mse == 0).all()) else "E1 HAS FAILURES - see CSV")
