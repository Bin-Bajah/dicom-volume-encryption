import shutil, glob
from pathlib import Path
import pandas as pd, pydicom
rows = {"Breast_MRI_016":("1.3.6.1.4.1.14519.5.2.1.103064840040667989334356668943770689774","Ph3/ax dyn"),
        "Breast_MRI_020":("1.3.6.1.4.1.14519.5.2.1.159561191546145302296008878388940519491","Ph3/ax 3d dyn")}
new = []
for pid,(uid,desc) in rows.items():
    d = Path("data/selected")/pid
    fs = sorted(((int(pydicom.dcmread(p,stop_before_pixels=True).InstanceNumber),p) for p in d.glob("*") if p.is_file()))
    n = len(fs); s = (n-16)//2
    for i,(_,p) in enumerate(fs):
        if not (s <= i < s+16): p.unlink()
    print(pid, "total", n, "-> kept", len(list(d.glob('*'))), "(instances", fs[s][0], "to", fs[s+15][0], ")")
    new.append(dict(pid=pid,uid=uid,desc=desc,n=n,first=fs[s][0],last=fs[s+15][0]))
cands = [p for p in Path(".").rglob("selected_series.csv") if ".venv" not in p.parts]
print("CSV:", cands)
f = cands[0]; shutil.copy2(f, f.with_suffix(".bak.csv"))
df = pd.read_csv(f); print("Columns:", list(df.columns)); print(df.tail(3).to_string())
def val(col, r):
    c = col.lower().replace("_","").replace(" ","")
    if "uid" in c: return r["uid"]
    if "patient" in c: return r["pid"]
    if "modal" in c: return "MR"
    if "desc" in c: return r["desc"]
    if c in ("files","filecount","numfiles","nfiles","slices","totalfiles"): return r["n"]
    if c in ("rows","height"): return 512
    if c in ("columns","cols","width"): return 512
    if "bit" in c: return 16
    if "dataset" in c: return "B"
    if "collection" in c or "source" in c: return "Duke-Breast-Cancer-MRI"
    if "first" in c or "start" in c: return r["first"]
    if "last" in c or "end" in c: return r["last"]
    if "select" in c or "note" in c: return "16 consecutive middle slices by InstanceNumber; 512x512 16-bit; no resize"
    return ""
add = pd.DataFrame([{c: val(c,r) for c in df.columns} for r in new])
df = pd.concat([df, add], ignore_index=True); df.to_csv(f, index=False)
print("CSV rows now:", len(df))
print("\nSELECTED FOLDERS:")
for d in sorted(Path("data/selected").iterdir()): print(" ", d.name, len([p for p in d.rglob('*') if p.is_file()]))
print("\nOTHER Breast_MRI folders:", [str(p) for p in Path("data").rglob("Breast_MRI_0*") if p.is_dir() and "selected" not in p.parts][:20])
