import sys, os, time, shutil, subprocess, threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import pandas as pd, pydicom
import src.build_dataset_d as b
from idc_index import IDCClient

TIMEOUT = 300
b.got["CT"] = len(list((b.OUT / "CT").glob("*.npy"))); b.got["MRI"] = len(list((b.OUT / "MRI").glob("*.npy")))
print("Resuming:", b.got, flush=True)
CODE = "import sys; from idc_index import IDCClient; IDCClient().download_dicom_series(sys.argv[1], sys.argv[2])"

def dl(uid, dest):
    p = subprocess.Popen([sys.executable, "-c", CODE, uid, str(dest)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try: p.wait(timeout=TIMEOUT); return True
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True); return False

def cand(mod, r):
    pid, uid, total = r.PatientID, r.SeriesInstanceUID, int(r.instanceCount)
    if b.got[mod] >= b.NEED or (b.OUT / mod / f"{pid}.npy").exists(): return
    dest = b.TMP / pid; shutil.rmtree(dest, ignore_errors=True); dest.mkdir(parents=True)
    try:
        files = []
        for attempt in range(2):
            ok = dl(uid, dest); files = [p for p in dest.rglob("*") if p.is_file()]
            if len(files) == total: break
            print(f"[{mod}] {pid}: attempt {attempt+1} {'timed out' if not ok else 'incomplete'} ({len(files)}/{total})", flush=True)
        if len(files) != total: print(f"[{mod}] reject {pid}: incomplete", flush=True); return
        dss = [pydicom.dcmread(p) for p in files]
        good = (len({d.SeriesInstanceUID for d in dss}) == 1 and {(int(d.Rows), int(d.Columns), int(d.BitsAllocated)) for d in dss} == {(512, 512, 16)}
                and len({int(d.InstanceNumber) for d in dss}) == len(dss))
        if not good: print(f"[{mod}] reject {pid}: not a consistent 512x512 16-bit series", flush=True); return
        dss.sort(key=lambda d: int(d.InstanceNumber)); s = (len(dss) - 16) // 2
        b.save(mod, pid, uid, str(r.SeriesDescription), total, b.raw_pixels(dss[s:s + 16]), "IDC v25 / " + ("LIDC-IDRI" if mod == "CT" else "Duke-Breast-Cancer-MRI"))
    except Exception as e: print(f"[{mod}] error {pid}: {str(e)[:100]}", flush=True)
    finally: shutil.rmtree(dest, ignore_errors=True)

def lane(mod, df):
    with ThreadPoolExecutor(max_workers=2) as ex:
        for r in df.itertuples(): ex.submit(cand, mod, r)

def beat():
    while True:
        time.sleep(60); print(time.strftime("%H:%M"), "progress CT", b.got["CT"], "/ 40 | MRI", b.got["MRI"], "/ 40", flush=True)

sel = pd.read_csv(ROOT / "data" / "selected" / "selected_series.csv"); sel_ids = set(sel.PatientID)
c = IDCClient()
ct = c.sql_query("SELECT PatientID, SeriesInstanceUID, SeriesDescription, instanceCount FROM index WHERE lower(collection_id) LIKE '%lidc%' AND Modality='CT' AND instanceCount>=64 ORDER BY PatientID, instanceCount")
ct = ct[~ct.PatientID.isin(sel_ids)].drop_duplicates("PatientID").head(100)
mr = c.sql_query("SELECT PatientID, SeriesInstanceUID, SeriesDescription, instanceCount FROM index WHERE lower(collection_id) LIKE '%duke%' AND Modality='MR' AND lower(SeriesDescription) LIKE '%ax%' AND instanceCount BETWEEN 40 AND 200 ORDER BY PatientID")
mr = mr[~mr.PatientID.isin(sel_ids)].copy(); mr["pri"] = (mr.SeriesDescription.str.lower() != "ax t1").astype(int)
mr = mr.sort_values(["pri", "instanceCount"]).drop_duplicates("PatientID").head(200)
print("Candidates: CT", len(ct), "| MRI", len(mr), flush=True)
threading.Thread(target=beat, daemon=True).start()
th = [threading.Thread(target=lane, args=("CT", ct)), threading.Thread(target=lane, args=("MRI", mr))]
[t.start() for t in th]; [t.join() for t in th]
rows = [dict(modality="CT" if r.Modality == "CT" else "MRI", patient=r.PatientID, series_uid=r.SeriesInstanceUID, series_description=getattr(r, "SeriesDescription", ""),
             total_instances=r.TotalInstances, source="Datasets A/B selection", shape="16x64x64", dtype="uint16") for r in sel.itertuples()] + b.records
pd.DataFrame(rows).to_csv(ROOT / "data" / "datasetD_series.csv", index=False)
n_ct, n_mr = len(list((b.OUT / "CT").glob("*.npy"))), len(list((b.OUT / "MRI").glob("*.npy")))
print("FINAL CT:", n_ct, "MRI:", n_mr, flush=True)
if n_ct >= 40 and n_mr >= 40:
    with open(ROOT / "results" / "dataset_d_log.txt", "a") as f: f.write("\nDONE\n")
    sys.exit(0)
sys.exit(1)
