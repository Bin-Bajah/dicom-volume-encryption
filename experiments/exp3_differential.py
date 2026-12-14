import sys, os, secrets, time, warnings
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import log_key
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
NPCR_MIN, UACI_LO, UACI_HI = 99.9972, 33.2436, 33.4241

def e3_one(pid):
    from src.dicom_io import load_dicom_series, extract_raw_pixels
    from src.encryption import encrypt_volume
    ds = load_dicom_series(str(ROOT / "data" / "selected" / pid)); vol = extract_raw_pixels(ds); S, H, W = vol.shape
    K, N = secrets.token_bytes(32), secrets.token_bytes(16); log_key("E3", pid, "same key+nonce on purpose", K, N)
    c0 = encrypt_volume(vol, K, N)[0]; out = []
    for name, pos in (("first_pixel", (0, 0, 0)), ("centre_pixel_middle_slice", (S // 2, H // 2, W // 2)), ("last_pixel", (S - 1, H - 1, W - 1))):
        v2 = vol.copy(); v2[pos] ^= 1; assert (v2 != vol).sum() == 1
        c1 = encrypt_volume(v2, K, N)[0]
        npcr = np.array([(c0[i] != c1[i]).mean() * 100 for i in range(S)])
        uaci = np.array([(np.abs(c0[i].astype(np.int64) - c1[i].astype(np.int64)) / 65535.0).mean() * 100 for i in range(S)])
        out.append(dict(dataset="A" if ds[0].Modality == "CT" else "B", patient=pid, position=name, same_key_and_nonce="yes (controlled test only)",
            npcr_mean=npcr.mean(), npcr_sd=npcr.std(), uaci_mean=uaci.mean(), uaci_sd=uaci.std(),
            npcr_volume=(c0 != c1).mean() * 100, uaci_volume=(np.abs(c0.astype(np.int64) - c1.astype(np.int64)) / 65535.0).mean() * 100,
            npcr_pass_slices=int((npcr >= NPCR_MIN).sum()), uaci_pass_slices=int(((uaci >= UACI_LO) & (uaci <= UACI_HI)).sum()),
            npcr_pass_mean=bool(npcr.mean() >= NPCR_MIN), uaci_pass_mean=bool(UACI_LO <= uaci.mean() <= UACI_HI)))
    return out

if __name__ == "__main__":
    t0 = time.perf_counter(); pids = list(pd.read_csv(ROOT / "data" / "selected" / "selected_series.csv").PatientID)
    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as ex: rows = [r for g in ex.map(e3_one, pids) for r in g]
    df = pd.DataFrame(rows); df.to_csv(ROOT / "results" / "e3_differential.csv", index=False)
    pd.set_option("display.width", 220)
    print(df.groupby(["dataset", "position"])[["npcr_mean", "npcr_sd", "uaci_mean", "uaci_sd", "npcr_pass_slices", "uaci_pass_slices"]].mean().round(4).to_string())
    print("\nVolumes x positions:", len(df), "| NPCR pass (mean):", int(df.npcr_pass_mean.sum()), "| UACI pass (mean):", int(df.uaci_pass_mean.sum()))
    print("Min NPCR slice-mean:", round(df.npcr_mean.min(), 5), "| UACI range:", round(df.uaci_mean.min(), 4), "-", round(df.uaci_mean.max(), 4))
    print(f"E3 done in {time.perf_counter()-t0:.0f}s -> results/e3_differential.csv")
