import sys, os, secrets, time, zlib, copy
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import log_key
import numpy as np, pandas as pd, torch, torch.nn as nn
from torch.utils.data import TensorDataset, DataLoader
from scipy.stats import binomtest
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from src.encryption import encrypt_volume
torch.set_num_threads(4)
D = ROOT / "data" / "datasetD"
ct = {p.stem: np.load(p) for p in sorted((D / "CT").glob("*.npy"))}; mri = {p.stem: np.load(p) for p in sorted((D / "MRI").glob("*.npy"))}
assert len(ct) == 40 and len(mri) == 40 and all(v.shape == (16, 64, 64) and v.dtype == np.uint16 for v in list(ct.values()) + list(mri.values()))
rs = np.random.default_rng(0)  # patient-wise split seed
def split(ids):
    ids = list(ids); rs.shuffle(ids); n = len(ids); a, b = round(0.70 * n), round(0.15 * n); return dict(train=ids[:a], val=ids[a:a + b], test=ids[a + b:])
sp = {"CT": split(ct), "MRI": split(mri)}
for s1 in ("train", "val", "test"):
    for s2 in ("train", "val", "test"):
        if s1 < s2: assert not (set(sp["CT"][s1]) | set(sp["MRI"][s1])) & (set(sp["CT"][s2]) | set(sp["MRI"][s2]))
print("Patient split (CT/MRI each):", {k: len(v) for k, v in sp["CT"].items()}, "- no patient overlap across train/val/test")
cipher, rand = {}, {}; rng_noise = np.random.default_rng(0)  # one stream, drawn in sorted patient order (CT then MRI)
for d in (ct, mri):
    for pid, v in d.items():
        K6, N6 = secrets.token_bytes(32), secrets.token_bytes(16); log_key("E6", pid, "dataset D volume", K6, N6)
        cipher[pid] = encrypt_volume(v, K6, N6)[0]
        rand[pid] = rng_noise.integers(0, 65536, (16, 64, 64), dtype=np.uint16)
def X(vols): return torch.from_numpy((np.concatenate(vols).astype(np.float32) / 65535.0)[:, None])
def make(task):
    out = {}
    for s in ("train", "val", "test"):
        xs, ys = [], []
        if task in ("A", "B"):
            src = (ct, mri) if task == "A" else ({k: cipher[k] for k in ct}, {k: cipher[k] for k in mri})
            for lab, (mod, d) in enumerate((("CT", src[0]), ("MRI", src[1]))):
                for pid in sp[mod][s]: xs.append(d[pid]); ys += [lab] * 16
        else:
            for mod in ("CT", "MRI"):
                for pid in sp[mod][s]: xs += [cipher[pid], rand[pid]]; ys += [1] * 16 + [0] * 16
        out[s] = (X(xs), torch.tensor(ys))
    return out
class CNN(nn.Module):
    def __init__(self):
        super().__init__()
        self.f = nn.Sequential(nn.Conv2d(1, 16, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2), nn.Conv2d(16, 32, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),
                               nn.Conv2d(32, 64, 3, padding=1), nn.ReLU(), nn.AdaptiveAvgPool2d(1), nn.Flatten())
        self.fc = nn.Linear(64, 2)
    def forward(self, x): return self.fc(self.f(x))
def evaluate(m, x, y, lossf):
    m.eval()
    with torch.no_grad(): o = m(x); return lossf(o, y).item(), (o.argmax(1) == y).float().mean().item(), int((o.argmax(1) == y).sum())
rows, curves = [], []
for task, name in (("A", "A_plain_CT_vs_MRI (control)"), ("B", "B_cipher_CT_vs_MRI"), ("C", "C_cipher_vs_uniform_random")):
    data = make(task)
    for seed in range(1, 6):
        torch.manual_seed(seed); np.random.seed(seed); g = torch.Generator().manual_seed(seed)
        m = CNN(); opt = torch.optim.Adam(m.parameters(), lr=0.001); lossf = nn.CrossEntropyLoss()
        dl = DataLoader(TensorDataset(*data["train"]), batch_size=32, shuffle=True, generator=g)
        best, best_state, best_ep, bad, ran = 1e9, None, 0, 0, 0
        for ep in range(1, 51):
            m.train(); tl, nb = 0.0, 0
            for xb, yb in dl:
                opt.zero_grad(); l = lossf(m(xb), yb); l.backward(); opt.step(); tl += l.item(); nb += 1
            vl, va, _ = evaluate(m, *data["val"], lossf); ran = ep
            curves.append(dict(attack=name, seed=seed, epoch=ep, train_loss=tl / nb, val_loss=vl, val_acc=va))
            if vl < best - 1e-9: best, best_state, best_ep, bad = vl, copy.deepcopy(m.state_dict()), ep, 0
            else:
                bad += 1
                if bad >= 5: break
        m.load_state_dict(best_state); _, acc, k = evaluate(m, *data["test"], lossf); n = len(data["test"][1]); p = binomtest(k, n, 0.5).pvalue
        rows.append(dict(attack=name, seed=seed, test_accuracy=acc, test_n=n, correct=k, p_value_vs_chance=p, significantly_above_chance=bool(p < 0.05 and acc > 0.5),
                         epochs_run=ran, best_epoch=best_ep, best_val_loss=best, train_images=len(data["train"][1]), val_images=len(data["val"][1])))
        print(f"{name} seed {seed}: test acc {acc:.4f} ({k}/{n}) p={p:.3g} epochs={ran} best_ep={best_ep}", flush=True)
df = pd.DataFrame(rows); df.to_csv(ROOT / "results" / "e6_attack.csv", index=False); pd.DataFrame(curves).to_csv(ROOT / "results" / "e6_curves.csv", index=False)
s = df.groupby("attack").agg(acc_mean=("test_accuracy", "mean"), acc_sd=("test_accuracy", "std"), seeds_significant=("significantly_above_chance", "sum"), median_p=("p_value_vs_chance", "median"))
print(s.round(4).to_string())
fig, ax = plt.subplots(1, 3, figsize=(15, 4)); cv = pd.DataFrame(curves)
for a, (nm, g) in zip(ax, cv.groupby("attack")):
    for sd, gg in g.groupby("seed"): a.plot(gg.epoch, gg.train_loss, "--", alpha=.5); a.plot(gg.epoch, gg.val_loss, alpha=.8)
    a.set_title(nm, fontsize=9); a.set_xlabel("Epoch"); a.set_ylabel("Loss (dashed = train, solid = validation)")
fig.tight_layout(); fig.savefig(ROOT / "figures" / "e6_training_curves.png", dpi=150)
if s.loc["A_plain_CT_vs_MRI (control)", "acc_mean"] < 0.9: print("WARNING: control attack A is below 90% - check the data pipeline before trusting B and C")
print("saved results/e6_attack.csv, e6_curves.csv, figures/e6_training_curves.png")
