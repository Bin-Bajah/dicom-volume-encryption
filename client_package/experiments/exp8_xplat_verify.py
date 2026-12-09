import sys, json, hashlib, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from src.encryption import decrypt_volume
sha = lambda a: hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
D = ROOT/"results"/"xplat_colab"; zipfile.ZipFile(ROOT/"colab_out.zip").extractall(D)
res = json.load(open(D/"colab_results.json")); man = json.load(open(ROOT/"results"/"xplat"/"manifest.json"))
key, nonce = bytes.fromhex(res["key"]), bytes.fromhex(res["nonce"]); rows = []
for pid, r in res["volumes"].items():
    z = np.load(D/f"{pid}.npz", allow_pickle=False)
    dec = decrypt_volume(z["cipher"], key, nonce, tuple(int(x) for x in z["shape"]), np.dtype("uint16"), z["tag"].tobytes())
    rows.append(dict(patient=pid, same_key_nonce_cipher_hash_match=r["cipher_match"], integrity_tag_match=r["tag_match"], windows_to_colab_decrypt_ok=r["win_to_colab_decrypt_ok"],
        colab_to_windows_decrypt_ok=sha(dec) == man["volumes"][pid]["vol_sha"], windows=str(man["windows"]), colab=str(res["platform"])))
df = pd.DataFrame(rows); df.to_csv(ROOT/"results"/"e8_platform.csv", index=False)
print(df.drop(columns=["windows", "colab"]).iloc[:, 1:].sum().to_string(), "\nof", len(df), "\nWindows:", man["windows"], "\nColab:", res["platform"])
