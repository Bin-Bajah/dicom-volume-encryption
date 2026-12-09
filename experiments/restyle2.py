import re
from pathlib import Path
p = Path("app.py"); s = p.read_text(encoding="utf-8")

NEWCSS = '''st.markdown("""
<style>
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
.block-container {padding-top: 1.3rem; padding-bottom: 2rem; max-width: 1250px;}
.hero {background: linear-gradient(120deg, #1F4E79 0%, #2A9D8F 100%); color: #FFFFFF; padding: 1.3rem 1.6rem; border-radius: 14px; margin-bottom: 1.1rem;}
.hero h1 {color: #FFFFFF; font-size: 1.55rem; margin: 0 0 0.3rem 0; padding: 0; font-weight: 700;}
.hero p {margin: 0; opacity: 0.93; font-size: 0.95rem;}
div[data-testid="stMetric"] {background: #FFFFFF; border: 1px solid #DDE5EF; border-radius: 12px; padding: 0.75rem 1rem; box-shadow: 0 1px 3px rgba(31, 78, 121, 0.08);}
div[data-testid="stMetricLabel"] p {font-size: 0.8rem; color: #6B7785;}
.note {background: #EAF4F2; border-left: 6px solid #2A9D8F; padding: 0.7rem 1rem; border-radius: 8px; margin: 0.5rem 0 1rem 0; color: #14423C; font-size: .9rem;}
.bypass {background: #FDECEA; border-left: 6px solid #D62828; padding: 0.8rem 1.1rem; border-radius: 8px; color: #7A1111; margin: 0.6rem 0 1rem 0; font-size: .9rem;}
section[data-testid="stSidebar"] {border-right: 1px solid #DDE5EF;}
h2, h3 {color: #1F4E79;}
</style>
""", unsafe_allow_html=True)'''
s, n = re.subn(r'st\.markdown\("""\n<style>.*?</style>\n""", unsafe_allow_html=True\)', lambda m: NEWCSS, s, count=1, flags=re.S); assert n == 1, "css"
s, n = re.subn(r'NAVY, TEAL, RED, GREY = [^\n]+', 'NAVY, TEAL, RED, GREY = "#1F4E79", "#2A9D8F", "#D62828", "#6B7785"', s, count=1); assert n == 1, "colors"

NEWOV = '''def page_overview():
    hero("DICOM Volume Encryption", "Volumetric Rubik's Cube encryption for 16-bit CT and MRI volumes, with encrypted headers, integrity protection and machine-learning leakage testing.")
    e1, e2, e3, e6, e7 = (need(f) for f in ("e1_lossless.csv", "e2_statistics.csv", "e3_differential.csv", "e6_attack.csv", "e7_time.csv"))
    if any(x is None for x in (e1, e2, e3, e6, e7)):
        return
    c = st.columns(4)
    c[0].metric("Volumes tested", len(e1))
    c[1].metric("CT volumes (Dataset A)", int((e1.dataset == "A").sum()))
    c[2].metric("MRI volumes (Dataset B)", int((e1.dataset == "B").sum()))
    c[3].metric("Slices per volume", int(e1.slices.iloc[0]))
    c = st.columns(4)
    c[0].metric("Lossless recovery", f"{int(e1.hash_match.sum())}/{len(e1)}")
    c[1].metric("Cipher entropy (bits)", fmt(e2.ent_cipher.mean(), 3))
    c[2].metric("NPCR (%)", fmt(e3.npcr_mean.mean(), 4))
    c[3].metric("Encrypt time (s)", fmt(e7.enc_s_mean.mean(), 2))
    left, right = st.columns([3, 2])
    with left:
        st.subheader("Checks passed")
        items = [("Lossless recovery (SHA-256)", e1.hash_match.mean() * 100), ("Wrong key rejected", e1.wrong_key_rejected.mean() * 100),
                 ("Modified package rejected", e1.tamper_rejected.mean() * 100), ("NPCR threshold (E3)", e3.npcr_pass_mean.mean() * 100),
                 ("UACI interval (E3)", e3.uaci_pass_mean.mean() * 100)]
        fig, ax = plt.subplots(figsize=(7, 3.2))
        bars = ax.barh([a for a, _ in items], [b for _, b in items], color=TEAL)
        for bar, (_, v) in zip(bars, items):
            ax.text(min(v, 100) - 1, bar.get_y() + bar.get_height() / 2, f"{v:.0f}%", va="center", ha="right", color="white", fontsize=9, fontweight="bold")
        ax.set_xlim(0, 105); ax.set_xlabel("Share of tests passed (%)"); ax.set_title("Implementation and differential checks")
        ax.invert_yaxis(); ax.grid(axis="x", alpha=0.25); fig.tight_layout(); show(fig)
    with right:
        st.subheader("How the scheme works")
        st.markdown("1. Read the DICOM series and keep 16 middle slices.\\n2. Pad to multiples of 4 and cut into 4x4x4 cubes.\\n3. Apply four Rubik moves to every cube, then shuffle cube positions.\\n4. Diffuse with a key-dependent S-box in four chained passes.\\n5. Repeat for two rounds.\\n6. Add an HMAC-SHA256 tag and encrypt every DICOM header with AES-256-GCM.")
        st.subheader("Key findings")
        a = e6[e6.attack.str.startswith("A")]; b = e6[e6.attack.str.startswith("B")]; cc = e6[e6.attack.str.startswith("C")]
        st.markdown(f"- Exact recovery on {int(e1.hash_match.sum())} of {len(e1)} volumes.\\n"
                    f"- Cipher entropy {e2.ent_cipher.mean():.3f} bits, equal to the random baseline {e2.ent_rand.mean():.3f}.\\n"
                    f"- NPCR and UACI pass in {int(e3.npcr_pass_mean.sum())} and {int(e3.uaci_pass_mean.sum())} of {len(e3)} tests.\\n"
                    f"- ML control accuracy {a.test_accuracy.mean():.2f}; encrypted data {b.test_accuracy.mean():.2f} and {cc.test_accuracy.mean():.2f} (chance 0.50).\\n"
                    "- Damaged ciphertext is not recoverable, so damaged packages are rejected.")
    st.subheader("Experiment status")
    items = [("E1", "Lossless recovery and integrity", "e1_lossless.csv"), ("E2", "Statistical analysis", "e2_statistics.csv"), ("E3", "Differential analysis", "e3_differential.csv"),
             ("E4", "Key analysis", "e4_key.csv"), ("E5", "Robustness", "e5_robustness.csv"), ("E6", "Machine-learning attacks", "e6_attack.csv"), ("E7", "Timing", "e7_time.csv"),
             ("E8", "AES-256-GCM comparison", "e8_aes_gcm.csv"), ("E8", "8-bit benchmark (Dataset C)", "e8_datasetC.csv"), ("E8", "Cross-platform", "e8_platform.csv")]
    rows = [{"Experiment": k, "Description": d, "Status": "complete" if (RES / f).exists() else "pending"} for k, d, f in items]
    rows.append({"Experiment": "E8", "Description": "Published-study comparison", "Status": "awaiting source verification"})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    note("Passing tests show implementation correctness. They do not prove cryptographic security.")
'''
s, n = re.subn(r'def page_overview\(\):.*?(?=\ndef wrap)', lambda m: NEWOV, s, count=1, flags=re.S); assert n == 1, "overview"
p.write_text(s, encoding="utf-8"); print("app.py restyled")
