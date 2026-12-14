"""Pool per-slice statistics across volumes. Usage: python pool_slices.py results 0
Arg 2 = ddof for the pooled slice SD (0 = population SD over all slices).
Per-volume CSVs hold mean and SD over the slices of that volume (ddof=0).
Pooled mean = mean of volume means (equal slice counts).
Pooled variance = total variance over all slices from per-volume mean/SD."""
import sys, ast
import numpy as np, pandas as pd

d = sys.argv[1] if len(sys.argv) > 1 else "results"
ddof = int(sys.argv[2]) if len(sys.argv) > 2 else 0

def pool(g, n_col, pairs):
    out = {"n_volumes": len(g), "n_slices": int(g[n_col].sum())}
    n = g[n_col].to_numpy(float)
    for m, s in pairs:
        mu = g[m].to_numpy(float); sd = g[s].to_numpy(float)
        ok = ~(np.isnan(mu) | np.isnan(sd))
        if not ok.any():
            out[m] = np.nan; out[s] = np.nan; continue
        n_, mu, sd = n[ok], mu[ok], sd[ok]
        N = n_.sum(); gm = (n_ * mu).sum() / N
        ss = (n_ * (sd**2 * 1.0)).sum() + (n_ * (mu - gm) ** 2).sum()  # sums of squares (ddof=0 inputs)
        out[m] = gm
        out[s] = np.sqrt(ss / (N - ddof))
    return pd.Series(out)

e2 = pd.read_csv(f"{d}/e2_statistics.csv")
e2["n_slices"] = e2["shape"].apply(lambda s: ast.literal_eval(s)[0])
pairs = [(c[:-3], c) for c in e2.columns if c.endswith("_sd") and c[:-3] in e2.columns]
# per-volume-only metrics (inter-slice corr, pass counts) are summarised by mean/SD across volumes
e2p = e2.groupby(["dataset", "modality"]).apply(lambda g: pool(g, "n_slices", pairs), include_groups=False)
e2p.to_csv(f"{d}/e2_pooled.csv")

e3 = pd.read_csv(f"{d}/e3_differential.csv").merge(e2[["patient", "n_slices"]], on="patient", how="left")
p3 = [("npcr_mean", "npcr_sd"), ("uaci_mean", "uaci_sd")]
e3p = e3.groupby(["dataset", "position"]).apply(lambda g: pool(g, "n_slices", p3), include_groups=False)
e3p["npcr_pass_slices_total"] = e3.groupby(["dataset", "position"])["npcr_pass_slices"].sum()
e3p["uaci_pass_slices_total"] = e3.groupby(["dataset", "position"])["uaci_pass_slices"].sum()
e3p.to_csv(f"{d}/e3_pooled.csv")
print("wrote", f"{d}/e2_pooled.csv", f"{d}/e3_pooled.csv")
