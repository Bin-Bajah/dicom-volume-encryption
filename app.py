import io, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import streamlit as st
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
RES, FIG = ROOT / "results", ROOT / "figures"
NAVY, TEAL, RED, GREY = "#1F3A5F", "#2A7F7A", "#B3261E", "#6B7785"
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "font.size": 9, "axes.titleweight": "bold", "axes.titlesize": 10})

st.set_page_config(page_title="DICOM Volume Encryption", layout="wide")
st.markdown("""

<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

.stApp {
    background: #ffffff;
    color: #1e293b;
}

.block-container {
    padding-top: 1.5rem;
    max-width: 1250px;
}

section[data-testid="stSidebar"] {
    background: #f8fafc;
    border-right: 1px solid #e2e8f0;
}

section[data-testid="stSidebar"] * {
    color: #1e293b;
}

.brand {
    font-size: 1.4rem;
    font-weight: 800;
    color: #2563eb;
}

.brand-sub {
    color: #64748b;
    font-size: .78rem;
    margin-bottom: .6rem;
}

.hero {
    padding: 1.7rem 2rem;
    border-radius: 16px;
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    margin-bottom: 1.2rem;
}

.hero h1 {
    margin: 0;
    font-size: 2rem;
    font-weight: 800;
    color: #0f172a;
}

.hero p {
    margin: .4rem 0 0 0;
    color: #64748b;
    font-size: .98rem;
}

.kpi {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
    padding: 1rem 1.1rem;
    height: 100%;
    transition: .2s;
}

.kpi:hover {
    border-color: #93c5fd;
    transform: translateY(-2px);
}

.kl {
    color: #64748b;
    font-size: .74rem;
    text-transform: uppercase;
    letter-spacing: .08em;
}

.kv {
    color: #0f172a;
    font-size: 1.7rem;
    font-weight: 800;
    line-height: 1.25;
}

.ks {
    color: #2563eb;
    font-size: .78rem;
}

.step {
    display: inline-block;
    background: #f1f5f9;
    border: 1px solid #e2e8f0;
    color: #334155;
    padding: .45rem .8rem;
    border-radius: 10px;
    font-size: .82rem;
    margin: .2rem .1rem;
}

.arrow {
    color: #2563eb;
    font-weight: 800;
    margin: 0 .1rem;
}

.pill-ok {
    background: #dcfce7;
    color: #166534;
    padding: .15rem .6rem;
    border-radius: 999px;
    font-size: .75rem;
    font-weight: 600;
}

.pill-wait {
    background: #fef3c7;
    color: #92400e;
    padding: .15rem .6rem;
    border-radius: 999px;
    font-size: .75rem;
    font-weight: 600;
}

.note {
    background: #eff6ff;
    border-left: 4px solid #3b82f6;
    padding: .8rem 1rem;
    border-radius: 8px;
    color: #334155;
    font-size: .9rem;
    margin: .6rem 0;
}

.warn {
    background: #fffbeb;
    border-left: 4px solid #f59e0b;
    padding: .8rem 1rem;
    border-radius: 8px;
    color: #92400e;
    font-size: .9rem;
    margin: .6rem 0;
}

h2, h3 {
    color: #0f172a;
}

div[data-testid="stTabs"] button {
    font-weight: 600;
}

[data-testid="stDataFrame"] {
    border: 1px solid #e2e8f0;
    border-radius: 10px;
}

.stDownloadButton button {
    border-radius: 8px;
}
</style>

""", unsafe_allow_html=True)

for _n, _m in (("render_key_management", ("key_management", "render")), ("render_encrypt_page", ("src.encrypt_page", "render")), ("render_decrypt_page", ("src.decrypt_page", "render"))):
    try:
        globals()[_n] = getattr(__import__(_m[0], fromlist=["x"]), _m[1])
    except Exception as e:
        globals()[_n] = None
        globals()[_n + "_err"] = str(e)

@st.cache_data
def read_csv_cached(path):
    return pd.read_csv(path)

def need(name):
    p = RES / name
    if not p.exists():
        st.error(f"Missing file: results/{name}. Run the matching experiment first.")
        return None
    return read_csv_cached(str(p))

def fmt(x, d=4):
    try: return f"{float(x):.{d}f}"
    except Exception: return "-"

def hero(t, s): st.markdown(f'<div class="hero"><h1>{t}</h1><p>{s}</p></div>', unsafe_allow_html=True)
def note(t): st.markdown(f'<div class="note">{t}</div>', unsafe_allow_html=True)
def bypass(): st.markdown('<div class="bypass"><b>Experiment-only path.</b> Integrity verification was bypassed for this test only. Normal decryption always verifies integrity first.</div>', unsafe_allow_html=True)
def show(fig): st.pyplot(fig); plt.close(fig)

def grouped(labels, series, ylabel, title, colors, log=False, figsize=(8, 3.8)):
    fig, ax = plt.subplots(figsize=figsize); n = len(series); w = 0.8 / n; x = np.arange(len(labels))
    for k, (nm, vals) in enumerate(series.items()):
        b = ax.bar(x + (k - (n - 1) / 2) * w, vals, w, label=nm, color=colors[k])
        for r, v in zip(b, vals): ax.text(r.get_x() + r.get_width() / 2, r.get_height(), f"{v:.3g}", ha="center", va="bottom", fontsize=7)
    if log: ax.set_yscale("log")
    ax.set_xticks(x); ax.set_xticklabels(labels, rotation=15, ha="right"); ax.set_ylabel(ylabel); ax.set_title(title)
    ax.legend(frameon=False); ax.grid(axis="y", alpha=.25); fig.tight_layout(); return fig

# ------------------------------------------------------------------ pages
def page_overview():
    hero("DICOM Volume Encryption", "Volumetric Rubik's Cube encryption for 16-bit CT and MRI volumes, with encrypted headers, integrity protection and machine-learning leakage testing.")
    e1, e2, e3, e7 = (need(f) for f in ("e1_lossless.csv", "e2_statistics.csv", "e3_differential.csv", "e7_time.csv"))
    c = st.columns(5)
    c[0].metric("Volumes tested", len(e1) if e1 is not None else "-", "10 CT + 10 MRI")
    c[1].metric("Lossless recovery", f"{int(e1.hash_match.sum())}/{len(e1)}" if e1 is not None else "-", "SHA-256 identical")
    c[2].metric("Cipher entropy", fmt(e2.ent_cipher.mean(), 3) if e2 is not None else "-", "random baseline 15.808")
    c[3].metric("NPCR (%)", fmt(e3.npcr_mean.mean(), 4) if e3 is not None else "-", "threshold 99.9972")
    c[4].metric("Encrypt time (s)", fmt(e7.enc_s_mean.mean(), 2) if e7 is not None else "-", "16x512x512, 1 thread")
    st.subheader("Pipeline")
    st.markdown("DICOM series, pad to multiples of 4, four Rubik moves per 4x4x4 cube, cube-position shuffle, four-pass S-box diffusion, repeated for two rounds, then HMAC-SHA256 integrity tag and AES-256-GCM header encryption, stored as one `.npz` package.")
    st.subheader("Experiment status")
    items = [("E1", "Lossless recovery and integrity", "e1_lossless.csv"), ("E2", "Statistical analysis", "e2_statistics.csv"), ("E3", "Differential analysis", "e3_differential.csv"),
             ("E4", "Key analysis", "e4_key.csv"), ("E5", "Robustness", "e5_robustness.csv"), ("E6", "Machine-learning attacks", "e6_attack.csv"), ("E7", "Timing", "e7_time.csv"),
             ("E8", "AES-256-GCM comparison", "e8_aes_gcm.csv"), ("E8", "8-bit benchmark (Dataset C)", "e8_datasetC.csv"), ("E8", "Cross-platform", "e8_platform.csv")]
    st.dataframe(pd.DataFrame([{"Experiment": k, "Description": d, "Status": "complete" if (RES / f).exists() else "pending"} for k, d, f in items]), hide_index=True, use_container_width=True)
    pd_ = pd.DataFrame([{"Experiment": "E8", "Description": "Published-study comparison", "Status": "awaiting source verification"}])
    st.dataframe(pd_, hide_index=True, use_container_width=True)
    note("Passing tests show implementation correctness. They do not prove cryptographic security.")

def wrap(fn, name):
    if fn is None: st.error(f"This page could not be loaded: {globals().get(name + '_err', 'unknown error')}")
    else: fn()

def page_key():
    hero("1. Key management", "Generate, save and load the 256-bit master key. Keep it separate from the encrypted package.")
    wrap(render_key_management, "render_key_management")

def page_encrypt():
    hero("2. Encrypt DICOM series", "Upload a ZIP containing one DICOM series. Sixteen middle slices are encrypted with a fresh nonce.")
    wrap(render_encrypt_page, "render_encrypt_page")

def page_decrypt():
    hero("3. Decrypt package", "Integrity is verified before anything is decrypted. Wrong keys and modified packages are rejected.")
    wrap(render_decrypt_page, "render_decrypt_page")

def page_security():
    hero("4. Security analysis", "All values are read from the experiment result files.")
    t = st.tabs(["E1 Lossless", "E2 Statistics", "E3 Differential", "E4 Key", "E5 Robustness", "E6 ML attacks", "E7 Timing"])
    with t[0]:
        d = need("e1_lossless.csv")
        if d is not None:
            c = st.columns(4)
            c[0].metric("Hash match", f"{int(d.hash_match.sum())}/{len(d)}"); c[1].metric("MSE = 0", f"{int((d.mse == 0).sum())}/{len(d)}", "PSNR inf, SSIM 1")
            c[2].metric("Wrong key rejected", f"{int(d.wrong_key_rejected.sum())}/{len(d)}"); c[3].metric("Tamper rejected", f"{int(d.tamper_rejected.sum())}/{len(d)}")
            st.dataframe(d[["dataset", "patient", "modality", "shape", "hash_match", "mse", "psnr", "ssim", "header_match", "wrong_key_rejected", "tamper_rejected", "encrypt_s", "restore_s"]], hide_index=True, use_container_width=True)
    with t[1]:
        d = need("e2_statistics.csv")
        if d is not None:
            g = d.groupby("dataset")[["ent_plain", "ent_cipher", "ent_rand"]].mean()
            show(grouped(["CT (A)", "MRI (B)"], {"Plain": g.ent_plain.tolist(), "Cipher": g.ent_cipher.tolist(), "Random baseline": g.ent_rand.tolist()}, "Entropy (bits)", "Mean entropy per dataset", [GREY, NAVY, TEAL], figsize=(6, 3.4)))
            cols = [c for c in ["ent_plain", "ent_cipher", "ent_rand", "chi_plain", "chi_cipher", "chi_pass_slices", "corr_h_plain", "corr_h_cipher", "corr_v_cipher", "corr_d_cipher", "corr_inter_plain", "corr_inter_cipher", "mse_pc", "psnr_pc", "ssim_pc", "mse_pd", "psnr_pd", "ssim_pd"] if c in d]
            st.dataframe(d.groupby("dataset")[cols].mean().T.rename(columns={"A": "CT (A)", "B": "MRI (B)"}), use_container_width=True)
            note("Chi-square critical value (16-bit, 512x512): 66,131.63. About 5% of truly random slices exceed it, so roughly 15 of 16 passing is expected.")
            pics = sorted(FIG.glob("e2_*.png"))
            if pics:
                pick = st.selectbox("Figure", [p.name for p in pics]); st.image(str(FIG / pick), use_container_width=True)
    with t[2]:
        d = need("e3_differential.csv")
        if d is not None:
            c = st.columns(3)
            c[0].metric("NPCR pass", f"{int(d.npcr_pass_mean.sum())}/{len(d)}", ">= 99.9972%"); c[1].metric("UACI pass", f"{int(d.uaci_pass_mean.sum())}/{len(d)}", "33.2436-33.4241%"); c[2].metric("Mean NPCR (%)", fmt(d.npcr_mean.mean(), 4))
            st.dataframe(d.groupby(["dataset", "position"])[["npcr_mean", "npcr_sd", "uaci_mean", "uaci_sd"]].mean().round(4), use_container_width=True)
            note("Controlled test: the same key and nonce were used for both plaintexts. Nonce reuse is forbidden in normal operation.")
    with t[3]:
        bypass(); d = need("e4_key.csv")
        if d is not None:
            st.markdown("Key space: **2^256**. The public nonce is not part of the key space.")
            st.dataframe(d.groupby(["dataset", "test", "bit_flipped"])[["npcr_mean", "uaci_mean", "wrongkey_decrypt_psnr"]].mean().round(4), use_container_width=True)
    with t[4]:
        bypass(); d = need("e5_robustness.csv")
        if d is not None:
            d["case"] = d.attack.str.replace("_", " ") + " " + d.parameter.str.split(" (", regex=False).str[0]
            p = d.pivot_table(index="case", columns="dataset", values="psnr_mean", sort=False)
            show(grouped(list(p.index), {"CT (A)": p["A"].tolist(), "MRI (B)": p["B"].tolist()}, "PSNR after decryption (dB)", "Recovery quality after ciphertext damage", [NAVY, TEAL]))
            st.dataframe(d.groupby(["case", "dataset"], sort=False)[["psnr_mean", "ssim_mean"]].mean().round(4), use_container_width=True)
            note("The scheme does not tolerate ciphertext damage: chained diffusion spreads errors. Damaged packages are rejected by the integrity check.")
    with t[5]:
        d = need("e6_attack.csv")
        if d is not None:
            s = d.groupby("attack").agg(accuracy_mean=("test_accuracy", "mean"), accuracy_sd=("test_accuracy", "std"), seeds_significant=("significantly_above_chance", "sum"), median_p=("p_value_vs_chance", "median"))
            fig, ax = plt.subplots(figsize=(7, 2.8)); ax.barh([i.replace("_", " ") for i in s.index], s.accuracy_mean, xerr=s.accuracy_sd.fillna(0), color=[TEAL, NAVY, NAVY][:len(s)] if len(s) == 3 else NAVY)
            ax.axvline(0.5, color=RED, ls="--", lw=1); ax.set_xlim(0, 1.05); ax.set_xlabel("Test accuracy (dashed line = chance, 0.5)"); ax.invert_yaxis(); fig.tight_layout(); show(fig)
            st.dataframe(s.round(4), use_container_width=True)
            if (FIG / "e6_training_curves.png").exists(): st.image(str(FIG / "e6_training_curves.png"), use_container_width=True)
            note("The control (plain CT vs MRI) is classified perfectly, so the pipeline works. For encrypted data the classifier stayed at chance. This is empirical evidence of no detectable leakage by this model, not proof of security.")
    with t[6]:
        d = need("e7_time.csv")
        if d is not None:
            c = st.columns(3)
            c[0].metric("Encrypt", fmt(d.enc_s_mean.mean(), 2) + " s", fmt(d.enc_mbps_mean.mean(), 2) + " MB/s"); c[1].metric("Decrypt", fmt(d.dec_s_mean.mean(), 2) + " s", fmt(d.dec_mbps_mean.mean(), 2) + " MB/s"); c[2].metric("Volume", fmt(d.volume_mb.mean(), 1) + " MB", "16x512x512 uint16")
            show(grouped(d.patient.tolist(), {"Encrypt": d.enc_s_mean.tolist(), "Decrypt": d.dec_s_mean.tolist()}, "Seconds", "Mean time per volume (10 runs)", [NAVY, TEAL], figsize=(7, 3.4)))
            r = d.iloc[0]; st.caption(f"{r.cpu} | {r.logical_cpus} logical CPUs | {r.ram_gb} GB RAM | {r.os} | Python {r.python} | NumPy {r.numpy} | 10 runs after 1 warm-up, single thread")

def page_comparison():
    hero("5. Comparison", "Proposed scheme versus AES-256-GCM, the 8-bit benchmark and cross-platform reproducibility.")
    t = st.tabs(["AES-256-GCM", "8-bit benchmark", "Published studies", "Cross-platform"])
    with t[0]:
        e2, e3, e7, a = (need(f) for f in ("e2_statistics.csv", "e3_differential.csv", "e7_time.csv", "e8_aes_gcm.csv"))
        if all(x is not None for x in (e2, e3, e7, a)):
            rows = [("Cipher entropy (16-bit)", fmt(e2.ent_cipher.mean(), 4), fmt(a.ent_cipher.mean(), 4)), ("Horizontal correlation", fmt(e2.corr_h_cipher.mean(), 5), fmt(a.corr_h_cipher.mean(), 5)),
                    ("NPCR (%), 1-bit change", fmt(e3.npcr_mean.mean(), 4), fmt(a[["npcr_first", "npcr_centre", "npcr_last"]].mean().mean(), 5)), ("UACI (%), 1-bit change", fmt(e3.uaci_mean.mean(), 4), fmt(a[["uaci_first", "uaci_centre", "uaci_last"]].mean().mean(), 5))]
            if "enc_s_mean" in a and a.enc_s_mean.notna().any():
                rows += [("Encrypt time (s)", fmt(e7.enc_s_mean.mean(), 3), fmt(a.enc_s_mean.mean(), 4)), ("Encrypt throughput (MB/s)", fmt(e7.enc_mbps_mean.mean(), 2), fmt(a.enc_mbps_mean.mean(), 1))]
            st.dataframe(pd.DataFrame(rows, columns=["Metric", "Proposed scheme", "AES-256-GCM"]), hide_index=True, use_container_width=True)
            note("AES-GCM is far faster. Its NPCR and UACI were measured with the same key and nonce (stream mode), where one plaintext bit changes one ciphertext bit. This is a property of the mode, not a weakness of AES, and nonce reuse is prohibited in practice.")
    with t[1]:
        d = need("e8_datasetC.csv")
        if d is not None:
            c = [x for x in ["ent_plain", "ent_cipher", "chi_cipher", "chi_pass_slices", "corr_h_cipher", "npcr_first", "npcr_centre", "npcr_last", "uaci_first", "uaci_centre", "uaci_last"] if x in d]
            st.dataframe(d.groupby("dataset")[c].mean().T.rename(columns={"A": "CT (A)", "B": "MRI (B)"}).round(4), use_container_width=True)
            note("Dataset C: 4 middle slices per volume, resized 512 to 256, scaled to uint8. Ideals: entropy 8, NPCR 99.6094%, UACI 33.4635% (acceptance 33.2824-33.6447%), chi-square critical value 293.25.")
    with t[2]:
        st.markdown("Values copied from the tables of each study, with the table and page. A range is the lowest and highest value over the images the study reports.")
        rows = [
            ["Kavana et al. (2026)", "7.9989", "99.6089", "33.4598", "1.8107", "> 2^128", "Table 7 (Proposed System), p. 11", "Same values as the X-ray 512x512 rows of Tables 2, 3 and 6. Dataset and implementation not named. Time equals the Husamuldeen et al. 512x512 time."],
            ["Wu & Wang (2025)", "7.9968-7.9976", "99.6002-99.6358", "33.4185-33.5656", "not read (layout of Table 3 unclear)", "2^256", "Tables 7 and 4, pp. 20 and 17; Sec. 5.2, p. 16", "Three 256x256x3 images, ILG-IES. NPCR and UACI are from the key sensitivity test (Table 4)."],
            ["Belazi et al. (2019)", "7.999324", "99.617340", "33.475593", "not reported in seconds (O(124MN))", ">= 2^716", "Tables 5 and 7, pp. 36674 and 36676; Sec. IV-A, p. 36672; Table 13, p. 36678", "Mean over the test images, 512x512. The conclusion (p. 36679) gives 99.6179, 33.4784 and 7.9993."],
            ["Talhaoui et al. (2025)", "7.9989-7.9999", "> 99.61 (text only)", "about 33.47 (text only)", "0.0383 (512x512, MATLAB)", "about 2^(616 x T) as printed, T rounds", "Table 4, p. 242:15; Table 6, p. 242:19; Conclusion, p. 242:21; Sec. 4.4, p. 242:16", "16 MedPix images. NPCR and UACI are in Figures 8 and 9 only. The conclusion gives 287 Mbps for 512x512; Table 6 gives 52.22 Mbps."],
            ["Husamuldeen et al. (2025)", "7.9995-7.9999", "99.6024-99.6162", "28.8845-39.4001", "1.8107 (512x512), 0.7914 (256x256)", "2^133120 (128x128 images)", "Table 5, p. 295; Table 2, p. 291; Table 1, p. 291", "Logistic + ResNet-18, four sample images. UACI values are far from 33.4635."],
        ]
        base = pd.DataFrame(rows, columns=["Study", "Entropy", "NPCR %", "UACI %", "Time (s)", "Key space", "Source (table, page)", "Note"])
        st.dataframe(base, hide_index=True, use_container_width=True)
        st.download_button("Download table (CSV)", base.to_csv(index=False).encode(), "e8_compare.csv", "text/csv")
        st.caption("Values were checked against the source papers. The studies differ in images, image size, hardware and software, so the comparison is an indication and not a controlled test.")
    with t[3]:
        d = need("e8_platform.csv")
        if d is not None:
            c = st.columns(4)
            for col, k, lab in zip(c, ["same_key_nonce_cipher_hash_match", "integrity_tag_match", "windows_to_colab_decrypt_ok", "colab_to_windows_decrypt_ok"], ["Cipher hash match", "Integrity tag match", "Windows to Colab decrypt", "Colab to Windows decrypt"]):
                col.metric(lab, f"{int(d[k].sum())}/{len(d)}")
            st.caption(f"Windows: {d.windows.iloc[0]}  |  Colab: {d.colab.iloc[0]}")
            st.dataframe(d.drop(columns=["windows", "colab"]), hide_index=True, use_container_width=True)

def page_export():
    hero("6. Export results", "Download experiment data and figures for the thesis.")
    files = sorted(RES.glob("*.csv"))
    if not files: return st.info("No result files found.")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files: z.write(p, "results/" + p.name)
        for p in sorted(FIG.glob("*.png")): z.write(p, "figures/" + p.name)
    st.download_button("Download everything (ZIP: CSV files and figures)", buf.getvalue(), "dicom_encryption_results.zip", "application/zip", type="primary")
    a, b = st.tabs(["Result tables (CSV)", "Figures (PNG)"])
    with a:
        cols = st.columns(3)
        for i, p in enumerate(files):
            with cols[i % 3]: st.download_button(p.name, p.read_bytes(), p.name, "text/csv", key="dl_" + p.name)
    with b:
        cols = st.columns(3)
        for i, p in enumerate(sorted(FIG.glob("*.png"))):
            with cols[i % 3]: st.download_button(p.name, p.read_bytes(), p.name, "image/png", key="dlf_" + p.name)

PAGES = {"Overview": page_overview, "1. Key management": page_key, "2. Encrypt DICOM series": page_encrypt, "3. Decrypt package": page_decrypt,
         "4. Security analysis": page_security, "5. Comparison": page_comparison, "6. Export results": page_export}
st.sidebar.markdown("### Modules")
choice = st.sidebar.radio("Go to", list(PAGES), key="nav", label_visibility="collapsed")
_req = ["e1_lossless.csv", "e2_statistics.csv", "e3_differential.csv", "e4_key.csv", "e5_robustness.csv", "e6_attack.csv", "e7_time.csv", "e8_aes_gcm.csv", "e8_datasetC.csv", "e8_platform.csv"]
st.sidebar.caption(f"Result files found: {sum((RES / f).exists() for f in _req)} of {len(_req)}")
st.sidebar.caption("256-bit key, 128-bit nonce, SHAKE-256, AES-256-GCM headers, HMAC-SHA256.")
PAGES[choice]()

