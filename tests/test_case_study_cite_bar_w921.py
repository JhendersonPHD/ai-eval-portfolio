"""W921: every case study carries a Copy Executive Summary cite-bar.

Distinct from W876 (table wraps), W906 (exec order), W861 (Next links):
the cite-bar is the mobile tap target for the 2-line citation. Before
W921, CS 25 and CS 26 had only the JS handler — no button, no fallback.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_case_study_cite_bar as chk  # noqa: E402

CS_DIR = ROOT / "site" / "case-studies"
PAGES = {p.stem: p.read_text(encoding="utf-8") for p in sorted(CS_DIR.glob("*.html"))}


def test_all_six_pages_clean():
    assert len(PAGES) == 6
    for slug, text in PAGES.items():
        assert chk.check_page(text, slug) == [], slug


def test_cli_rc_zero():
    assert chk.main(["--root", str(ROOT)]) == 0


def test_missing_button_and_fallback_flagged():
    text = PAGES["qwen4-3toad-mtp-cache-agent914"]
    assert any("cite-btn" in i for i in chk.check_page(text.replace('class="btn cite-btn"', 'class="btn"'), "qwen4-3toad-mtp-cache-agent914"))
    assert any("cite-pre" in i for i in chk.check_page(re.sub(r'<pre class="cite-pre">.*?</pre>', "", text, flags=re.S), "qwen4-3toad-mtp-cache-agent914"))


def test_data_cite_fallback_parity_and_url():
    for slug, text in PAGES.items():
        btn = chk.BTN_RE.search(text).group(1)
        pre = chk.PRE_RE.search(text).group(1)
        assert __import__("html").unescape(btn) == __import__("html").unescape(pre).strip()
        assert f"https://jonathonhendersonphd.com/case-studies/{slug}.html" in btn


def test_cite_button_meets_44px_target():
    css = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
    assert re.search(r"\.cite-btn\{[^}]*min-height:44px", css)
