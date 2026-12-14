import os
os.environ["OMP_NUM_THREADS"] = "1"; os.environ["OPENBLAS_NUM_THREADS"] = "1"; os.environ["MKL_NUM_THREADS"] = "1"
import sys, time, platform, secrets, ctypes
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import log_key
import numpy as np, pandas as pd

class MEM(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("a", ctypes.c_ulonglong), ("b", ctypes.c_ulonglong), ("c", ctypes.c_ulonglong), ("d", ctypes.c_ulonglong), ("e", ctypes.c_ulonglong)]
def ram_gb():
    m = MEM(); m.dwLength = ctypes.sizeof(MEM); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return round(m.ullTotalPhys / 2 ** 30, 1)
def cpu_name():
    try:
        import winreg
        return winreg.QueryValueEx(winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"), "ProcessorNameString")[0].strip()
    except Exception: return platform.processor()

from src.dicom_io import load_dicom_series, extract_raw_pixels
from src.encryption import encrypt_volume, decrypt_volume
ids = list(pd.read_csv(ROOT / "data" / "selected" / "selected_series.csv").PatientID)
chosen = [p for p in ids if p.startswith("LIDC")][:2] + [p for p in ids if p.startswith("Breast")][:2]
info = dict(cpu=cpu_name(), logical_cpus=os.cpu_count(), ram_gb=ram_gb(), os=platform.platform(), python=platform.python_version(), numpy=np.__version__, threads="1 (OMP/OPENBLAS/MKL)")
print(info); rows = []
for pid in chosen:
    vol = extract_raw_pixels(load_dicom_series(str(ROOT / "data" / "selected" / pid))); mb = vol.nbytes / 1048576
    K, N = secrets.token_bytes(32), secrets.token_bytes(16); log_key("E7", pid, "volume", K, N)
    c, shp, dty, tag = encrypt_volume(vol, K, N); decrypt_volume(c, K, N, shp, dty, tag)  # warm-up
    te, td = [], []
    for _ in range(10):
        t = time.perf_counter(); c, shp, dty, tag = encrypt_volume(vol, K, N); te.append(time.perf_counter() - t)
        t = time.perf_counter(); r = decrypt_volume(c, K, N, shp, dty, tag); td.append(time.perf_counter() - t)
    assert np.array_equal(r, vol); te, td = np.array(te), np.array(td)
    rows.append(dict(patient=pid, shape=str(vol.shape), volume_mb=round(mb, 3), runs=10, warmup_runs=1,
        enc_s_mean=te.mean(), enc_s_sd=te.std(ddof=1), dec_s_mean=td.mean(), dec_s_sd=td.std(ddof=1),
        enc_mbps_mean=(mb / te).mean(), enc_mbps_sd=(mb / te).std(ddof=1), dec_mbps_mean=(mb / td).mean(), dec_mbps_sd=(mb / td).std(ddof=1), **info))
    print(pid, f"enc {te.mean():.2f}+-{te.std(ddof=1):.2f}s ({(mb/te).mean():.2f} MB/s) | dec {td.mean():.2f}+-{td.std(ddof=1):.2f}s ({(mb/td).mean():.2f} MB/s)", flush=True)
pd.DataFrame(rows).to_csv(ROOT / "results" / "e7_time.csv", index=False); print("E7 saved -> results/e7_time.csv")
