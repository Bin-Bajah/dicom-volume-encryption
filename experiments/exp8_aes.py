import os
os.environ["OMP_NUM_THREADS"] = "1"; os.environ["OPENBLAS_NUM_THREADS"] = "1"; os.environ["MKL_NUM_THREADS"] = "1"
import sys, time, secrets, zlib, warnings
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import log_key
import numpy as np, pandas as pd
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
warnings.filterwarnings("ignore")
M, CHI = 65536, 66131.63
NPCR_MIN, UACI_LO, UACI_HI = 99.9972, 33.2436, 33.4241
log = ROOT / "results" / "dataset_d_log.txt"
timing_ok = log.exists() and "DONE" in log.read_text(errors="ignore")
print("AES timing:", "enabled (Dataset D build finished)" if timing_ok else "SKIPPED (Dataset D build still running) - rerun this script after it prints DONE")

def aes(vol, key, nonce):
    ct = AESGCM(key).encrypt(nonce, vol.tobytes(), None)
    return np.frombuffer(ct[:-16], dtype=np.uint16).reshape(vol.shape)
def entropy(a):
    c = np.bincount(a.ravel(), minlength=M); p = c[c > 0] / a.size; return float(-(p * np.log2(p)).sum())
def chi2(a):
    c = np.bincount(a.ravel(), minlength=M).astype(np.float64); e = a.size / M; return float(((c - e) ** 2 / e).sum())
def pcc(a, b): return float(np.corrcoef(a.astype(np.float64), b.astype(np.float64))[0, 1])

from src.dicom_io import load_dicom_series, extract_raw_pixels
ids = list(pd.read_csv(ROOT / "data" / "selected" / "selected_series.csv").PatientID)
timed = [p for p in ids if p.startswith("LIDC")][:2] + [p for p in ids if p.startswith("Breast")][:2]
rows = []
for pid in ids:
    ds = load_dicom_series(str(ROOT / "data" / "selected" / pid)); vol = extract_raw_pixels(ds); S, H, W = vol.shape
    key, nonce = secrets.token_bytes(32), secrets.token_bytes(12); log_key("E8-AES-GCM", pid, "12-byte nonce", key, nonce); rng = np.random.default_rng(0)
    c0 = aes(vol, key, nonce)
    assert AESGCM(key).decrypt(nonce, AESGCM(key).encrypt(nonce, vol.tobytes(), None), None) == vol.tobytes()
    r = dict(dataset="A" if ds[0].Modality == "CT" else "B", patient=pid, method="AES-256-GCM (raw pixel bytes, tag excluded)",
             ent_cipher=np.mean([entropy(c0[i]) for i in range(S)]), chi_pass_slices=int(sum(chi2(c0[i]) < CHI for i in range(S))), slices=S)
    cs = []
    for i in range(S):
        y = rng.integers(0, H, 10000); x = rng.integers(0, W - 1, 10000); cs.append(pcc(c0[i][y, x], c0[i][y, x + 1]))
    r["corr_h_cipher"] = float(np.mean(cs))
    for name, pos in (("first", (0, 0, 0)), ("centre", (S // 2, H // 2, W // 2)), ("last", (S - 1, H - 1, W - 1))):
        v2 = vol.copy(); v2[pos] ^= 1; c1 = aes(v2, key, nonce)
        r[f"npcr_{name}"] = float(np.mean([(c0[i] != c1[i]).mean() * 100 for i in range(S)]))
        r[f"uaci_{name}"] = float(np.mean([(np.abs(c0[i].astype(np.int64) - c1[i].astype(np.int64)) / 65535.0).mean() * 100 for i in range(S)]))
    r["nonce_reuse_note"] = "same key+nonce for both plaintexts in NPCR/UACI test only; prohibited in normal operation"
    if timing_ok and pid in timed:
        mb = vol.nbytes / 1048576; aead = AESGCM(key); aead.encrypt(nonce, vol.tobytes(), None); te, td = [], []
        for _ in range(10):
            t = time.perf_counter(); ct = aead.encrypt(nonce, vol.tobytes(), None); te.append(time.perf_counter() - t)
            t = time.perf_counter(); aead.decrypt(nonce, ct, None); td.append(time.perf_counter() - t)
        te, td = np.array(te), np.array(td)
        r.update(enc_s_mean=te.mean(), enc_s_sd=te.std(ddof=1), dec_s_mean=td.mean(), dec_s_sd=td.std(ddof=1), enc_mbps_mean=(mb / te).mean(), dec_mbps_mean=(mb / td).mean())
    rows.append(r); print(pid, "done", flush=True)
df = pd.DataFrame(rows); df.to_csv(ROOT / "results" / "e8_aes_gcm.csv", index=False); pd.set_option("display.width", 200)
print(df.groupby("dataset")[["ent_cipher", "chi_pass_slices", "corr_h_cipher", "npcr_first", "npcr_centre", "npcr_last", "uaci_first", "uaci_centre", "uaci_last"]].mean().T.round(5).to_string())
print("NPCR pass (>=99.9972):", int((df[["npcr_first", "npcr_centre", "npcr_last"]] >= NPCR_MIN).sum().sum()), "of", 3 * len(df))
if timing_ok: print(df.dropna(subset=["enc_s_mean"])[["patient", "enc_s_mean", "enc_mbps_mean", "dec_s_mean", "dec_mbps_mean"]].round(5).to_string(index=False))
print("saved results/e8_aes_gcm.csv")
