import re
from pathlib import Path
p = Path("app.py"); s = p.read_text(encoding="utf-8")
CSS = """st.markdown(\"\"\"
<style>
html, body, [class*="css"] { font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; }
.block-container { padding-top: 2rem; max-width: 1150px; }
section[data-testid="stSidebar"] { border-right: 1px solid #e5e5e5; }
.brand { font-size: 1.1rem; font-weight: 600; color: #111; }
.brand-sub { color: #777; font-size: .78rem; margin-bottom: .8rem; }
.hero { padding: 0 0 1rem 0; border-bottom: 1px solid #e5e5e5; margin-bottom: 1.4rem; }
.hero h1 { margin: 0; font-size: 1.6rem; font-weight: 600; color: #111; }
.hero p { margin: .35rem 0 0 0; color: #666; font-size: .92rem; }
.kpi { border: 1px solid #e5e5e5; border-radius: 4px; padding: .8rem 1rem; height: 100%; background: #fff; }
.kl { color: #777; font-size: .72rem; text-transform: uppercase; letter-spacing: .06em; }
.kv { color: #111; font-size: 1.5rem; font-weight: 600; line-height: 1.3; }
.ks { color: #777; font-size: .76rem; }
.step { display: inline-block; border: 1px solid #d4d4d4; color: #222; padding: .35rem .7rem; border-radius: 3px; font-size: .8rem; margin: .2rem .1rem; background: #fff; }
.arrow { color: #999; margin: 0 .1rem; }
.pill-ok { border: 1px solid #1a7f37; color: #1a7f37; padding: .05rem .55rem; border-radius: 3px; font-size: .74rem; }
.pill-wait { border: 1px solid #9a6700; color: #9a6700; padding: .05rem .55rem; border-radius: 3px; font-size: .74rem; }
.note { border-left: 3px solid #bbb; padding: .5rem .9rem; color: #444; font-size: .88rem; margin: .7rem 0; background: #fafafa; }
.warn { border-left: 3px solid #9a6700; padding: .5rem .9rem; color: #444; font-size: .88rem; margin: .7rem 0; background: #fafafa; }
h2, h3 { color: #111; font-weight: 600; }
</style>
\"\"\", unsafe_allow_html=True)"""
s, n = re.subn(r'st\.markdown\("""\n<style>.*?</style>\n""", unsafe_allow_html=True\)', lambda m: CSS, s, count=1, flags=re.S)
assert n == 1, "style block not found"
s = s.replace('page_icon="\U0001F9CA"', 'page_icon=None')
s = re.sub('[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]\\s?', '', s)
for a, b in (("#1d2a52", "#e5e5e5"), ("color:#22d3ee;font-weight:700", "color:#111;font-weight:600"), ("color:#dbe4ff", "color:#333")):
    s = s.replace(a, b)
p.write_text(s, encoding="utf-8"); print("app.py restyled")
