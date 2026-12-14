import sys, os, secrets, time, zlib, warnings
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import log_key
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")

def psnr_of(mse): return float("inf") if mse == 0 else 10 * np.log10(65535.0 ** 2 / mse)

def e4_one(pid):
    from src.dicom_io import load_dicom_series, extract_raw_pixels
    from src.encryption import encrypt_volume, decrypt_volume_unverified
    ds = load_dicom_series(str(ROOT / "data" / "selected" / pid)); vol = extract_raw_pixels(ds); S = vol.shape[0]
    ds_name = "A" if ds[0].Modality == "CT" else "B"
    K, N = secrets.token_bytes(32), secrets.token_bytes(16); log_key("E4", pid, "base key+nonce (bit-flip keys = K with bit 0/128/255 flipped)", K, N)
    c0, shp, dty, _ = encrypt_volume(vol, K, N); rows = []
    def diff(c1):
        npcr = np.array([(c0[i] != c1[i]).mean() * 100 for i in range(S)])
        uaci = np.array([(np.abs(c0[i].astype(np.int64) - c1[i].astype(np.int64)) / 65535.0).mean() * 100 for i in range(S)])
        return npcr, uaci
    for bit in (0, 128, 255):
        Kf = bytearray(K); Kf[bit // 8] ^= 1 << (bit % 8); Kf = bytes(Kf)
        c1 = encrypt_volume(vol, Kf, N)[0]; npcr, uaci = diff(c1)
        dec = decrypt_volume_unverified(c0, Kf, N, shp, dty)
        mse = float(np.mean((vol.astype(np.float64) - dec.astype(np.float64)) ** 2))
        rows.append(dict(dataset=ds_name, patient=pid, test="key_bit_flip", bit_flipped=bit, npcr_mean=npcr.mean(), npcr_sd=npcr.std(),
            uaci_mean=uaci.mean(), uaci_sd=uaci.std(), wrongkey_decrypt_mse=mse, wrongkey_decrypt_psnr=psnr_of(mse),
            wrongkey_recovered_exactly=bool(np.array_equal(dec, vol)), integrity_bypassed_for_experiment=True))
    N2 = secrets.token_bytes(16); log_key("E4", pid, "fresh nonce, same key", K, N2); c2 = encrypt_volume(vol, K, N2)[0]; npcr, uaci = diff(c2)
    rows.append(dict(dataset=ds_name, patient=pid, test="fresh_nonce_same_key", bit_flipped=-1, npcr_mean=npcr.mean(), npcr_sd=npcr.std(),
        uaci_mean=uaci.mean(), uaci_sd=uaci.std(), identical_ciphertext=bool(np.array_equal(c0, c2))))
    return rows

if __name__ == "__main__":
    t0 = time.perf_counter(); pids = list(pd.read_csv(ROOT / "data" / "selected" / "selected_series.csv").PatientID)
    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as ex: rows = [r for g in ex.map(e4_one, pids) for r in g]
    df = pd.DataFrame(rows)
    df.insert(2, "key_space", "2^256 (about 1.16e77); public nonce excluded")
    df.to_csv(ROOT / "results" / "e4_key.csv", index=False); pd.set_option("display.width", 200)
    print(df.groupby(["dataset", "test", "bit_flipped"])[["npcr_mean", "uaci_mean", "wrongkey_decrypt_psnr"]].mean().round(4).to_string())
    print("Any wrong-key exact recovery:", bool(df.wrongkey_recovered_exactly.fillna(False).any()), "| any identical ciphertext under fresh nonce:", bool(df.identical_ciphertext.fillna(False).any()))
    print(f"E4 done in {time.perf_counter()-t0:.0f}s -> results/e4_key.csv")
