import os
os.environ["OMP_NUM_THREADS"]="1"; os.environ["OPENBLAS_NUM_THREADS"]="1"; os.environ["MKL_NUM_THREADS"]="1"
import sys, time, secrets, zlib
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import log_key
import numpy as np, pandas as pd
from skimage.transform import resize
from src.dicom_io import load_dicom_series
from src.encryption import encrypt_volume, decrypt_volume
OUT = ROOT/"data"/"datasetC"; OUT.mkdir(parents=True, exist_ok=True)
def to8(x):
    x = x.astype(np.float64); lo, hi = x.min(), x.max()
    return np.zeros(x.shape, np.uint8) if hi == lo else np.rint(255*(x-lo)/(hi-lo)).astype(np.uint8)
def ent(a): c=np.bincount(a.ravel(),minlength=256); p=c[c>0]/a.size; return float(-(p*np.log2(p)).sum())
def chi(a): c=np.bincount(a.ravel(),minlength=256).astype(float); e=a.size/256; return float(((c-e)**2/e).sum())
rows=[]
for pid in pd.read_csv(ROOT/"data"/"selected"/"selected_series.csv").PatientID:
    ds = load_dicom_series(str(ROOT/"data"/"selected"/pid))[6:10]
    vol = np.stack([to8(resize(d.pixel_array.astype(np.float64),(256,256),order=1,anti_aliasing=True,preserve_range=True)) for d in ds])
    assert vol.shape==(4,256,256) and vol.dtype==np.uint8
    np.save(OUT/f"{pid}.npy", vol)
    K,N = secrets.token_bytes(32), secrets.token_bytes(16); log_key("E8-DatasetC", pid, "volume", K, N); rng=np.random.default_rng(0)
    c0,shp,dty,tag = encrypt_volume(vol,K,N); assert np.array_equal(decrypt_volume(c0,K,N,shp,dty,tag),vol)
    r=dict(dataset="A" if ds[0].Modality=="CT" else "B", patient=pid, shape="4x256x256 uint8", ent_plain=np.mean([ent(v) for v in vol]), ent_cipher=np.mean([ent(c0[i]) for i in range(4)]),
           chi_cipher=np.mean([chi(c0[i]) for i in range(4)]), chi_pass_slices=int(sum(chi(c0[i])<293.25 for i in range(4))))
    cs=[]
    for i in range(4):
        y=rng.integers(0,256,10000); x=rng.integers(0,255,10000); cs.append(np.corrcoef(c0[i][y,x].astype(float),c0[i][y,x+1].astype(float))[0,1])
    r["corr_h_cipher"]=float(np.mean(cs))
    for nm,pos in (("first",(0,0,0)),("centre",(2,128,128)),("last",(3,255,255))):
        v2=vol.copy(); v2[pos]^=1; c1=encrypt_volume(v2,K,N)[0]
        r[f"npcr_{nm}"]=float(np.mean([(c0[i]!=c1[i]).mean()*100 for i in range(4)]))
        r[f"uaci_{nm}"]=float(np.mean([(np.abs(c0[i].astype(int)-c1[i].astype(int))/255).mean()*100 for i in range(4)]))
    if pid in ("LIDC-IDRI-0001","Breast_MRI_002"):
        encrypt_volume(vol,K,N); t=[]
        for _ in range(10): s=time.perf_counter(); encrypt_volume(vol,K,N); t.append(time.perf_counter()-s)
        r["enc_s_mean"]=np.mean(t); r["enc_s_sd"]=np.std(t,ddof=1)
    rows.append(r); print(pid,"ok",flush=True)
df=pd.DataFrame(rows); df.to_csv(ROOT/"results"/"e8_datasetC.csv",index=False)
print(df.groupby("dataset")[["ent_plain","ent_cipher","chi_cipher","chi_pass_slices","corr_h_cipher","npcr_first","npcr_centre","npcr_last","uaci_first","uaci_centre","uaci_last"]].mean().T.round(4).to_string())
print(df.dropna(subset=["enc_s_mean"])[["patient","enc_s_mean","enc_s_sd"]].round(4).to_string(index=False))
print("8-bit ideals: entropy 8, NPCR 99.6094, UACI 33.4635 (acceptance 33.2824-33.6447), chi-square critical 293.25")
