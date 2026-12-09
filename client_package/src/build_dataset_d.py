import sys, os, time, shutil, threading, csv
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd, pydicom
from skimage.transform import resize
from idc_index import IDCClient

OUT = ROOT / "data" / "datasetD"; TMP = Path(r"C:\d"); NEED = 40
for m in ("CT", "MRI"): (OUT / m).mkdir(parents=True, exist_ok=True)
TMP.mkdir(parents=True, exist_ok=True)
lock = threading.Lock(); tl = threading.local(); records = []; got = {"CT": 0, "MRI": 0}

def client():
    if not hasattr(tl, "c"): tl.c = IDCClient()
    return tl.c

def to64(raw):
    return np.stack([np.clip(np.rint(resize(s.astype(np.float64), (64, 64), order=1, anti_aliasing=True, preserve_range=True)), 0, 65535).astype(np.uint16) for s in raw])

def raw_pixels(dss):
    out = []
    for d in dss:
        if d.file_meta.TransferSyntaxUID.is_compressed: d.decompress()
        p = d.pixel_array
        out.append(p.view(np.uint16) if p.dtype == np.int16 else p)
    return np.stack(out)

def save(mod, pid, uid, desc, total, raw, src):
    arr = to64(raw); assert arr.shape == (16, 64, 64)
    with lock:
        if got[mod] >= NEED: return False
        np.save(OUT / mod / f"{pid}.npy", arr); got[mod] += 1
        records.append(dict(modality=mod, patient=pid, series_uid=uid, series_description=desc, total_instances=total, source=src, shape="16x64x64", dtype="uint16"))
        print(f"[{mod}] saved {pid} ({got[mod]}/{NEED}) {desc}", flush=True)
    return True

def try_candidate(mod, pid, uid, desc, total):
    if (OUT / mod / f"{pid}.npy").exists(): return
    if got[mod] >= NEED: return
    dest = TMP / pid; shutil.rmtree(dest, ignore_errors=True); dest.mkdir(parents=True)
    try:
        files = []
        for attempt in range(2):
            try: client().download_dicom_series(uid, str(dest))
            except Exception as e: print("  download error", pid, str(e)[:80], flush=True)
            files = [p for p in dest.rglob("*") if p.is_file()]
            if len(files) == total: break
        if len(files) != total: print(f"[{mod}] reject {pid}: incomplete {len(files)}/{total}", flush=True); return
        dss = [pydicom.dcmread(p) for p in files]
        ok = (len({d.SeriesInstanceUID for d in dss}) == 1 and {(int(d.Rows), int(d.Columns), int(d.BitsAllocated)) for d in dss} == {(512, 512, 16)}
              and len({int(d.InstanceNumber) for d in dss}) == len(dss))
        if not ok: print(f"[{mod}] reject {pid}: not a consistent 512x512 16-bit series", flush=True); return
        dss.sort(key=lambda d: int(d.InstanceNumber)); s = (len(dss) - 16) // 2
        save(mod, pid, uid, desc, total, raw_pixels(dss[s:s + 16]), "IDC v25 / " + ("LIDC-IDRI" if mod == "CT" else "Duke-Breast-Cancer-MRI"))
    except Exception as e: print(f"[{mod}] error {pid}: {str(e)[:100]}", flush=True)
    finally: shutil.rmtree(dest, ignore_errors=True)

def modality_loop(mod, df):
    with ThreadPoolExecutor(max_workers=2) as ex:
        for r in df.itertuples(): ex.submit(try_candidate, mod, r.PatientID, r.SeriesInstanceUID, str(r.SeriesDescription), int(r.instanceCount))

if __name__ == "__main__":
    from src.dicom_io import load_dicom_series, extract_raw_pixels
    sel = pd.read_csv(ROOT / "data" / "selected" / "selected_series.csv"); sel_ids = set(sel.PatientID)
    for r in sel.itertuples():
        mod = "CT" if r.Modality == "CT" else "MRI"
        vol = extract_raw_pixels(load_dicom_series(str(ROOT / "data" / "selected" / r.PatientID)))
        if not (OUT / mod / f"{r.PatientID}.npy").exists():
            save(mod, r.PatientID, r.SeriesInstanceUID, "selected for Datasets A/B", int(r.TotalInstances), vol, "Datasets A/B selection")
    c = IDCClient()
    ct = c.sql_query("SELECT PatientID, SeriesInstanceUID, SeriesDescription, instanceCount FROM index WHERE lower(collection_id) LIKE '%lidc%' AND Modality='CT' AND instanceCount>=64 ORDER BY PatientID, instanceCount")
    ct = ct[~ct.PatientID.isin(sel_ids)].drop_duplicates("PatientID").head(80)
    mr = c.sql_query("SELECT PatientID, SeriesInstanceUID, SeriesDescription, instanceCount FROM index WHERE lower(collection_id) LIKE '%duke%' AND Modality='MR' AND lower(SeriesDescription) LIKE '%ax%' AND instanceCount BETWEEN 40 AND 200 ORDER BY PatientID")
    mr = mr[~mr.PatientID.isin(sel_ids)].copy(); mr["pri"] = (mr.SeriesDescription.str.lower() != "ax t1").astype(int)
    mr = mr.sort_values(["pri", "instanceCount"]).drop_duplicates("PatientID").head(150)
    print("CT candidates:", len(ct), "| MRI candidates:", len(mr), flush=True)
    t = [threading.Thread(target=modality_loop, args=("CT", ct)), threading.Thread(target=modality_loop, args=("MRI", mr))]
    [x.start() for x in t]; [x.join() for x in t]
    pd.DataFrame(records).to_csv(ROOT / "data" / "datasetD_series.csv", index=False)
    print("DONE. CT:", len(list((OUT / "CT").glob("*.npy"))), "MRI:", len(list((OUT / "MRI").glob("*.npy"))), flush=True)
