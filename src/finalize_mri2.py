import sys, os, shutil, inspect
sys.path.insert(0, os.getcwd())
from pathlib import Path
import pandas as pd, pydicom
from idc_index import IDCClient

UIDS = {
"Breast_MRI_002":("1.3.6.1.4.1.14519.5.2.1.160280964313719412347933524460119440797",60),
"Breast_MRI_003":("1.3.6.1.4.1.14519.5.2.1.120546057728988236134163519484179686304",64),
"Breast_MRI_006":("1.3.6.1.4.1.14519.5.2.1.77239217135883077075665681905518143781",53),
"Breast_MRI_009":("1.3.6.1.4.1.14519.5.2.1.251278780808070078945367311884869895549",58),
"Breast_MRI_010":("1.3.6.1.4.1.14519.5.2.1.205593909207177724024202824767527122923",52),
"Breast_MRI_011":("1.3.6.1.4.1.14519.5.2.1.98500941403747407567817544031584023120",62),
"Breast_MRI_012":("1.3.6.1.4.1.14519.5.2.1.337630326176345823763914530122678097773",70),
"Breast_MRI_013":("1.3.6.1.4.1.14519.5.2.1.16128797447370070686008081089623841554",60),
"Breast_MRI_016":(None,164),
"Breast_MRI_020":(None,174)}
client = IDCClient(); SEL = Path("data/selected"); rows = []
for pid,(uid,total) in UIDS.items():
    dest = SEL/pid
    if uid:
        tmp = Path(r"C:\m")/pid; ok = False
        for attempt in range(3):
            shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
            client.download_dicom_series(uid, str(tmp))
            files = [p for p in tmp.rglob("*") if p.is_file()]
            if len(files) == total: ok = True; break
            print(pid, "attempt", attempt+1, "got", len(files), "expected", total)
        if not ok: print("FAILED", pid); continue
        hs = sorted(((int(pydicom.dcmread(p,stop_before_pixels=True).InstanceNumber),p) for p in files))
        n = len(hs); s = (n-16)//2
        shutil.rmtree(dest, ignore_errors=True); dest.mkdir(parents=True)
        for _,p in hs[s:s+16]: shutil.copy2(p, dest/p.name)
    fs = [p for p in dest.glob("*") if p.is_file()]
    dss = sorted((pydicom.dcmread(p,stop_before_pixels=True) for p in fs), key=lambda d:int(d.InstanceNumber))
    assert len(dss)==16 and {(int(d.Rows),int(d.Columns),int(d.BitsAllocated)) for d in dss}=={(512,512,16)} and len({d.SeriesInstanceUID for d in dss})==1, pid
    d0 = dss[0]
    rows.append(dict(PatientID=pid, StudyInstanceUID=d0.StudyInstanceUID, SeriesInstanceUID=d0.SeriesInstanceUID,
        Modality=d0.Modality, Rows=512, Columns=512, BitsAllocated=16, PixelRepresentation=int(d0.PixelRepresentation),
        TotalInstances=total, SelectedSlices=16, FirstInstanceNumber=int(dss[0].InstanceNumber),
        LastInstanceNumber=int(dss[-1].InstanceNumber), Source="IDC v25 / Duke-Breast-Cancer-MRI",
        SeriesDescription=str(d0.get("SeriesDescription",""))))
    print("OK", pid, total, "files; kept instances", rows[-1]["FirstInstanceNumber"], "-", rows[-1]["LastInstanceNumber"], "|", rows[-1]["SeriesDescription"])
f = SEL/"selected_series.csv"
df = pd.read_csv(f); df = df[~df.PatientID.astype(str).str.startswith("Breast_MRI")]
df = pd.concat([df, pd.DataFrame(rows).sort_values("PatientID")], ignore_index=True)
df.to_csv(f, index=False)
print("\nCSV rows:", len(df), "| CT:", (df.Modality=="CT").sum(), "| MR:", (df.Modality=="MR").sum())
print("MR patients:", sorted(df[df.Modality=="MR"].PatientID))
print("\n--- SIGNATURES ---")
for mod,names in {"src.dicom_package":["create_package","load_package","restore_package"],
  "src.dicom_io":["load_dicom_series","select_middle_slices","extract_raw_pixels","validate_dicom_series","get_original_pixel_dtype"],
  "src.dicom_restore":["restore_dicom_series"],"src.encryption":["encrypt_volume","decrypt_volume"]}.items():
    try:
        m = __import__(mod, fromlist=["x"])
        for n in names: print(mod+"."+n, inspect.signature(getattr(m,n)))
    except Exception as e: print(mod, "ERR", e)
