import sys, os, secrets, time, zlib, warnings
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import log_key
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")

def e5_one(pid):
    from skimage.metrics import structural_similarity as ssim_fn
    from src.dicom_io import load_dicom_series, extract_raw_pixels
    from src.encryption import encrypt_volume, decrypt_volume_unverified
    ds = load_dicom_series(str(ROOT / "data" / "selected" / pid)); vol = extract_raw_pixels(ds); S, H, W = vol.shape
    K, N = secrets.token_bytes(32), secrets.token_bytes(16); log_key("E5", pid, "volume", K, N); rng = np.random.default_rng(0)
    c0, shp, dty, _ = encrypt_volume(vol, K, N); rows = []
    def measure(name, param, cd):
        dec = decrypt_volume_unverified(cd, K, N, shp, dty); ps, ss = [], []
        for i in range(S):
            a, b = vol[i].astype(np.float64), dec[i].astype(np.float64); m = float(np.mean((a - b) ** 2))
            ps.append(float("inf") if m == 0 else 10 * np.log10(65535.0 ** 2 / m)); ss.append(ssim_fn(a, b, data_range=65535.0))
        rows.append(dict(dataset="A" if ds[0].Modality == "CT" else "B", patient=pid, attack=name, parameter=param,
            psnr_mean=float(np.mean(ps)), psnr_sd=float(np.std(ps)), ssim_mean=float(np.mean(ss)), ssim_sd=float(np.std(ss)),
            mse_volume=float(np.mean((vol.astype(np.float64) - dec.astype(np.float64)) ** 2)), integrity_bypassed_for_experiment=True))
    for rate in (0.001, 0.01, 0.05):
        cd = c0.copy(); n = int(round(rate * cd.size)); idx = rng.choice(cd.size, n, replace=False)
        cd.reshape(-1)[idx] = rng.choice(np.array([0, 65535], dtype=np.uint16), n); measure("salt_and_pepper", f"{rate*100:g}%", cd)
    for frac, side in (("1/16", H // 4), ("1/4", H // 2)):
        cd = c0.copy()
        for i in range(S):
            y, x = int(rng.integers(0, H - side + 1)), int(rng.integers(0, W - side + 1)); cd[i, y:y + side, x:x + side] = 0
        measure("block_occlusion", f"{frac} of slice ({side}x{side}, set to 0)", cd)
    return rows

if __name__ == "__main__":
    t0 = time.perf_counter(); pids = list(pd.read_csv(ROOT / "data" / "selected" / "selected_series.csv").PatientID)
    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as ex: rows = [r for g in ex.map(e5_one, pids) for r in g]
    df = pd.DataFrame(rows); df.to_csv(ROOT / "results" / "e5_robustness.csv", index=False); pd.set_option("display.width", 200)
    print(df.groupby(["dataset", "attack", "parameter"])[["psnr_mean", "ssim_mean"]].mean().round(4).to_string())
    print(f"E5 done in {time.perf_counter()-t0:.0f}s -> results/e5_robustness.csv")
