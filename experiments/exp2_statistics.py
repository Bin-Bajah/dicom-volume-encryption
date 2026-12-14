import sys, os, secrets, warnings, zlib
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import log_key
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
N_PAIRS, CHI_CRIT, BITS = 10000, 66131.63, 16
M = 1 << BITS

def entropy(a):
    c = np.bincount(a.ravel(), minlength=M); p = c[c > 0] / a.size
    return float(-(p * np.log2(p)).sum())

def chi2(a):
    c = np.bincount(a.ravel(), minlength=M).astype(np.float64); e = a.size / M
    return float(((c - e) ** 2 / e).sum())

def pcc(a, b):
    a = a.astype(np.float64); b = b.astype(np.float64)
    if a.std() == 0 or b.std() == 0: return np.nan
    return float(np.corrcoef(a, b)[0, 1])

def pairs(shape2d, rng, kind):
    H, W = shape2d
    if kind == "h": y = rng.integers(0, H, N_PAIRS); x = rng.integers(0, W - 1, N_PAIRS); return y, x, y, x + 1
    if kind == "v": y = rng.integers(0, H - 1, N_PAIRS); x = rng.integers(0, W, N_PAIRS); return y, x, y + 1, x
    y = rng.integers(0, H - 1, N_PAIRS); x = rng.integers(0, W - 1, N_PAIRS); return y, x, y + 1, x + 1

def e2_one(pid):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    from skimage.metrics import structural_similarity as ssim_fn
    from src.dicom_io import load_dicom_series, extract_raw_pixels
    from src.encryption import encrypt_volume, decrypt_volume
    ds = load_dicom_series(str(ROOT / "data" / "selected" / pid)); vol = extract_raw_pixels(ds)
    K, N = secrets.token_bytes(32), secrets.token_bytes(16); log_key("E2", pid, "volume", K, N)
    cv, shp, dty, tag = encrypt_volume(vol, K, N); dec = decrypt_volume(cv, K, N, shp, dty, tag)
    assert cv.shape == vol.shape
    rng = np.random.default_rng(0); S = vol.shape[0]
    rnd = np.random.default_rng(0).integers(0, M, vol.shape, dtype=np.uint16)
    r = dict(dataset="A" if ds[0].Modality == "CT" else "B", patient=pid, modality=ds[0].Modality, shape=str(vol.shape), key_nonce="fresh random per volume")
    def ms(name, arr):
        r[name] = float(np.nanmean(arr)); r[name + "_sd"] = float(np.nanstd(arr))
    ms("ent_plain", [entropy(vol[i]) for i in range(S)]); ms("ent_cipher", [entropy(cv[i]) for i in range(S)]); ms("ent_rand", [entropy(rnd[i]) for i in range(S)])
    ms("chi_plain", [chi2(vol[i]) for i in range(S)]); cc = [chi2(cv[i]) for i in range(S)]; ms("chi_cipher", cc); r["chi_pass_slices"] = int(sum(c < CHI_CRIT for c in cc))
    store = {}
    for kind in "hvd":
        pl, ci = [], []
        for i in range(S):
            y0, x0, y1, x1 = pairs(vol.shape[1:], rng, kind)
            pl.append(pcc(vol[i][y0, x0], vol[i][y1, x1])); ci.append(pcc(cv[i][y0, x0], cv[i][y1, x1]))
            if kind == "h" and i == S // 2: store = dict(px=vol[i][y0, x0], py=vol[i][y1, x1], cx=cv[i][y0, x0], cy=cv[i][y1, x1])
        ms(f"corr_{kind}_plain", pl); ms(f"corr_{kind}_cipher", ci)
    z = rng.integers(0, S - 1, N_PAIRS); y = rng.integers(0, vol.shape[1], N_PAIRS); x = rng.integers(0, vol.shape[2], N_PAIRS)
    r["corr_inter_plain"] = pcc(vol[z, y, x], vol[z + 1, y, x]); r["corr_inter_cipher"] = pcc(cv[z, y, x], cv[z + 1, y, x])
    for tag_, other in (("pc", cv), ("pd", dec)):
        mse, psnr, ss = [], [], []
        for i in range(S):
            a, b = vol[i].astype(np.float64), other[i].astype(np.float64); m = float(np.mean((a - b) ** 2)); mse.append(m)
            psnr.append(float("inf") if m == 0 else 10 * np.log10(65535.0 ** 2 / m)); ss.append(ssim_fn(a, b, data_range=65535.0))
        ms("mse_" + tag_, mse); ms("psnr_" + tag_, psnr); ms("ssim_" + tag_, ss)
    if pid in ("LIDC-IDRI-0001", "Breast_MRI_002"):
        m = S // 2; fig, ax = plt.subplots(2, 2, figsize=(10, 8))
        ax[0, 0].imshow(vol[m], cmap="gray"); ax[0, 0].set_title("Plain slice"); ax[0, 1].imshow(cv[m], cmap="gray"); ax[0, 1].set_title("Cipher slice")
        ax[1, 0].hist(vol[m].ravel(), bins=256, color="tab:blue"); ax[1, 0].set_title("Plain histogram"); ax[1, 1].hist(cv[m].ravel(), bins=256, color="tab:red"); ax[1, 1].set_title("Cipher histogram")
        for a_ in ax[0]: a_.axis("off")
        fig.tight_layout(); fig.savefig(ROOT / "figures" / f"e2_hist_{pid}.png", dpi=150); plt.close(fig)
        fig, ax = plt.subplots(1, 2, figsize=(10, 4.5))
        ax[0].scatter(store["px"], store["py"], s=1); ax[0].set_title("Plain: horizontal adjacent pixels"); ax[1].scatter(store["cx"], store["cy"], s=1, color="tab:red"); ax[1].set_title("Cipher: horizontal adjacent pixels")
        for a_ in ax: a_.set_xlabel("Pixel (x, y)"); a_.set_ylabel("Pixel (x+1, y)")
        fig.tight_layout(); fig.savefig(ROOT / "figures" / f"e2_scatter_{pid}.png", dpi=150); plt.close(fig)
    return r

if __name__ == "__main__":
    import time; t0 = time.perf_counter()
    pids = list(pd.read_csv(ROOT / "data" / "selected" / "selected_series.csv").PatientID)
    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as ex: rows = list(ex.map(e2_one, pids))
    df = pd.DataFrame(rows); df.to_csv(ROOT / "results" / "e2_statistics.csv", index=False)
    num = df.select_dtypes("number").columns; summ = df.groupby("dataset")[num].agg(["mean", "std"]); summ.to_csv(ROOT / "results" / "e2_summary.csv")
    cols = ["ent_plain","ent_cipher","ent_rand","chi_plain","chi_cipher","chi_pass_slices","corr_h_plain","corr_h_cipher","corr_v_cipher","corr_d_cipher","corr_inter_plain","corr_inter_cipher","mse_pc","psnr_pc","ssim_pc","mse_pd","psnr_pd","ssim_pd"]
    pd.set_option("display.width", 200); print("E2 summary (mean across volumes; A = CT, B = MRI):"); print(df.groupby("dataset")[cols].mean().T.round(4).to_string())
    print("\nE2 across-volume std:"); print(df.groupby("dataset")[["ent_cipher","chi_cipher","corr_h_cipher","corr_inter_cipher","ssim_pc"]].std().T.round(5).to_string())
    print(f"\nE2 done in {time.perf_counter()-t0:.0f}s -> results/e2_statistics.csv, e2_summary.csv, figures/e2_*.png")

