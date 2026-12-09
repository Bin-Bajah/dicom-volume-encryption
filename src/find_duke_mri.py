import shutil, csv
from pathlib import Path
import pydicom
from idc_index import IDCClient

KNOWN = {"Breast_MRI_%03d" % n for n in (1,2,3,4,5,6,9,10,11,12,13)}
OUT = Path(r"C:\m"); OUT.mkdir(parents=True, exist_ok=True)

client = IDCClient()
q = """
SELECT PatientID, SeriesInstanceUID, Modality, SeriesDescription, instanceCount
FROM index
WHERE lower(collection_id) LIKE '%duke%' AND Modality = 'MR'
  AND lower(SeriesDescription) LIKE '%ax%'
  AND instanceCount BETWEEN 40 AND 200
ORDER BY PatientID
"""
df = client.sql_query(q)
df = df[~df.PatientID.isin(KNOWN)]
print("Candidate series:", len(df), "| patients:", df.PatientID.nunique())
print(df.drop_duplicates("SeriesDescription")[["SeriesDescription","instanceCount"]].head(15).to_string(index=False))

accepted, tried = [], set()
for _, r in df.iterrows():
    if len(accepted) == 2: break
    if r.PatientID in tried or r.PatientID in {a["PatientID"] for a in accepted}: continue
    tried.add(r.PatientID)
    dest = OUT / r.PatientID
    if dest.exists(): shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    print(f"\nTrying {r.PatientID} | {r.SeriesDescription} | expected {r.instanceCount}")
    try:
        client.download_dicom_series(r.SeriesInstanceUID, str(dest))
    except Exception as e:
        print("  download error:", e); continue
    files = [p for p in dest.rglob("*") if p.is_file()]
    try:
        hs = [pydicom.dcmread(p, stop_before_pixels=True) for p in files]
        dims = {(int(h.Rows), int(h.Columns), int(h.BitsAllocated)) for h in hs}
        uids = {h.SeriesInstanceUID for h in hs}
        ok = (len(files) == int(r.instanceCount) and dims == {(512,512,16)} and uids == {r.SeriesInstanceUID})
        print(f"  files={len(files)} dims={dims} -> {'ACCEPT' if ok else 'reject'}")
    except Exception as e:
        print("  header error:", e); continue
    if ok:
        accepted.append(dict(PatientID=r.PatientID, SeriesInstanceUID=r.SeriesInstanceUID,
            Modality=r.Modality, SeriesDescription=r.SeriesDescription,
            files=len(files), rows=512, cols=512, bits=16, path=str(dest)))
        sel = Path('data/selected')/r.PatientID; sel.mkdir(parents=True, exist_ok=True)
        [shutil.copy2(p, sel/p.name) for p in files]
    else:
        shutil.rmtree(dest, ignore_errors=True)

print("\nACCEPTED:", len(accepted))
for a in accepted: print(a)
if accepted:
    with open("data/mri_new_accepted.csv","w",newline="") as f:
        w = csv.DictWriter(f, fieldnames=accepted[0].keys()); w.writeheader(); w.writerows(accepted)

