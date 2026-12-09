import sys, json, secrets, hashlib, zipfile, platform
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from src.dicom_io import load_dicom_series, extract_raw_pixels
from src.encryption import encrypt_volume
X = ROOT/"results"/"xplat"; X.mkdir(parents=True, exist_ok=True)
sha = lambda a: hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
key, nonce = secrets.token_bytes(32), secrets.token_bytes(16)
man = dict(key=key.hex(), nonce=nonce.hex(), note="test key/nonce for cross-platform check only", windows=dict(os=platform.platform(), python=platform.python_version(), numpy=np.__version__), volumes={})
for pid in pd.read_csv(ROOT/"data"/"selected"/"selected_series.csv").PatientID:
    vol = extract_raw_pixels(load_dicom_series(str(ROOT/"data"/"selected"/pid)))
    c, shp, dty, tag = encrypt_volume(vol, key, nonce)
    np.savez_compressed(X/f"{pid}.npz", vol=vol, cipher=c, tag=np.frombuffer(tag, np.uint8), shape=np.array(shp))
    man["volumes"][pid] = dict(vol_sha=sha(vol), cipher_sha=sha(c), tag=tag.hex())
    print(pid, flush=True)
json.dump(man, open(X/"manifest.json", "w"), indent=1)
COLAB = r"""
import sys, json, hashlib, secrets, platform, shutil
from pathlib import Path
sys.path.insert(0, ".")
import numpy as np
from src.encryption import encrypt_volume, decrypt_volume
sha = lambda a: hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
man = json.load(open("manifest.json")); key = bytes.fromhex(man["key"]); nonce = bytes.fromhex(man["nonce"])
ckey, cnonce = secrets.token_bytes(32), secrets.token_bytes(16)
out = Path("colab_out"); out.mkdir(exist_ok=True)
res = dict(platform=dict(os=platform.platform(), python=platform.python_version(), numpy=np.__version__), key=ckey.hex(), nonce=cnonce.hex(), volumes={})
for pid, m in man["volumes"].items():
    z = np.load(f"xplat/{pid}.npz", allow_pickle=False); vol = z["vol"]; shp = tuple(int(x) for x in z["shape"])
    c, s, d, tag = encrypt_volume(vol, key, nonce)
    dec = decrypt_volume(z["cipher"], key, nonce, shp, np.dtype("uint16"), z["tag"].tobytes())
    c2, s2, d2, tag2 = encrypt_volume(vol, ckey, cnonce)
    np.savez_compressed(out/f"{pid}.npz", cipher=c2, tag=np.frombuffer(tag2, np.uint8), shape=np.array(s2))
    res["volumes"][pid] = dict(colab_cipher_sha=sha(c), cipher_match=sha(c) == m["cipher_sha"], tag_match=tag.hex() == m["tag"], win_to_colab_decrypt_ok=sha(dec) == m["vol_sha"])
    print(pid, res["volumes"][pid], flush=True)
json.dump(res, open(out/"colab_results.json", "w"), indent=1)
shutil.make_archive("colab_out", "zip", "colab_out")
v = res["volumes"].values(); print("cipher match", sum(x["cipher_match"] for x in v), "/ 20 | tag match", sum(x["tag_match"] for x in v), "/ 20 | win->colab decrypt", sum(x["win_to_colab_decrypt_ok"] for x in v), "/ 20")
"""
(ROOT/"results"/"run_colab.py").write_text(COLAB)
with zipfile.ZipFile(ROOT/"results"/"xplat_package.zip", "w", zipfile.ZIP_DEFLATED) as zf:
    for p in (ROOT/"src").glob("*.py"): zf.write(p, "src/"+p.name)
    for p in X.glob("*.npz"): zf.write(p, "xplat/"+p.name)
    zf.write(X/"manifest.json", "manifest.json"); zf.write(ROOT/"results"/"run_colab.py", "run_colab.py")
print("Package ready: results\\xplat_package.zip")
