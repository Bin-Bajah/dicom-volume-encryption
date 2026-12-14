"""Dataset D reselection (guideline Sec. 3): patients in listed order; skip series with <16 slices or not 512x512 16-bit.
python src/build_dataset_d3.py --plan   : print candidates and reuse status, no download
python src/build_dataset_d3.py          : download/validate, rebuild data/datasetD, write results/datasetD_series.csv
Datasets A/B patients (selected_series.csv) are always included with their selected series."""
import sys, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd, pydicom
from idc_index import IDCClient
import src.build_dataset_d as b
PLAN = "--plan" in sys.argv; NEED = 40
sel = pd.read_csv(ROOT / "data" / "selected" / "selected_series.csv"); c = IDCClient()
Q = ("SELECT PatientID, SeriesInstanceUID, SeriesDescription, SeriesNumber, instanceCount FROM index WHERE {w} "
     "AND instanceCount >= 16 ORDER BY PatientID, SeriesNumber")
cand = {"CT": c.sql_query(Q.format(w="lower(collection_id) LIKE '%lidc%' AND Modality='CT'")),
        "MRI": c.sql_query(Q.format(w="lower(collection_id) LIKE '%duke%' AND Modality='MR' AND lower(SeriesDescription) LIKE '%ax%'"))}
old = ROOT / "results" / "datasetD_series.csv"
O = pd.read_csv(old) if old.exists() else pd.DataFrame(columns=["patient", "series_uid"]); have = dict(zip(O.patient, O.series_uid))
if PLAN:
    for m, mk in (("CT", "LIDC"), ("MRI", "Breast")):
        d = cand[m]; ab = set(sel.PatientID[sel.PatientID.str.startswith(mk)]); first = d.drop_duplicates("PatientID")
        print(m, "patients with candidate series:", len(first), "| A/B:", len(ab))
        print(first.head(NEED + 10).assign(reuse=lambda x: [have.get(p) == u for p, u in zip(x.PatientID, x.SeriesInstanceUID)])[["PatientID", "SeriesDescription", "instanceCount", "reuse"]].to_string(index=False))
    sys.exit(0)

def validate_and_cut(dss):
    ok = len({d.SeriesInstanceUID for d in dss}) == 1 and {(int(d.Rows), int(d.Columns), int(d.BitsAllocated)) for d in dss} == {(512, 512, 16)} and len(dss) >= 16 \
         and len({int(d.InstanceNumber) for d in dss}) == len(dss)
    if not ok: return None
    dss = sorted(dss, key=lambda d: int(d.InstanceNumber)); s = (len(dss) - 16) // 2
    return b.to64(b.raw_pixels(dss[s:s + 16]))

rec, keep = [], {"CT": set(), "MRI": set()}
for m, mk in (("CT", "LIDC"), ("MRI", "Breast")):
    ab = sel[sel.PatientID.str.startswith(mk)].set_index("PatientID"); done = {}
    for pid, r in ab.iterrows(): done[pid] = (r.SeriesInstanceUID, str(r.SeriesDescription), float(r.TotalInstances), "A/B")
    for pid, g in cand[m].groupby("PatientID", sort=True):
        if len(done) >= NEED: break
        if pid in done: continue
        for r in g.itertuples():
            f = b.OUT / m / f"{pid}.npy"
            if have.get(pid) == r.SeriesInstanceUID and f.exists(): done[pid] = (r.SeriesInstanceUID, str(r.SeriesDescription), float(r.instanceCount), "reused"); break
            dest = b.TMP / pid; shutil.rmtree(dest, ignore_errors=True); dest.mkdir(parents=True)
            for _ in range(3):
                c.download_dicom_series(r.SeriesInstanceUID, str(dest)); files = [p for p in dest.rglob("*") if p.is_file()]
                if len(files) == int(r.instanceCount): break
            arr = validate_and_cut([pydicom.dcmread(p) for p in files]) if len(files) == int(r.instanceCount) else None
            shutil.rmtree(dest, ignore_errors=True)
            if arr is None: print("skip", pid, r.SeriesDescription, "(not 512x512 16-bit or incomplete)", flush=True); continue
            np.save(f, arr); done[pid] = (r.SeriesInstanceUID, str(r.SeriesDescription), float(r.instanceCount), "downloaded"); print("saved", m, pid, len(done), "/", NEED, flush=True); break
    for pid, (u, d, n, how) in sorted(done.items()): rec.append(dict(modality=m, patient=pid, series_uid=u, series_description=d, total_instances=n, how=how, shape="16x64x64", dtype="uint16")); keep[m].add(pid)
for m in keep:
    for f in (b.OUT / m).glob("*.npy"):
        if f.stem not in keep[m]: f.unlink()
if old.exists(): shutil.copy(old, old.with_name("datasetD_series_OLD.csv"))
pd.DataFrame(rec).to_csv(old, index=False); print(pd.DataFrame(rec).groupby(["modality", "how"]).size()); print("done -> results/datasetD_series.csv")
