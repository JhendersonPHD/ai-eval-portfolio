"""Wave 196 pins — case-study print layout + <=160-char synced meta descriptions."""
import re
from pathlib import Path

ROOT = Path(__file__).parent
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
PAGES = ["agent-zombie-trace-walkthrough.html", "cua-ruler-bench-walkthrough.html",
         "h3-video-eval-walkthrough.html", "jepa-occlusion-probe-walkthrough.html",
         "judge-drift-check-walkthrough.html", "kv-slo-simulator.html",
         "mcp-firewall-scan-walkthrough.html", "rag-injection-fuzz-walkthrough.html"]

def test_meta_descriptions_short_and_synced():
    for f in PAGES:
        t = (ROOT / "site" / f).read_text(encoding="utf-8")
        d = re.search(r'<meta name="description" content="([^"]*)"', t).group(1)
        o = re.search(r'<meta property="og:description" content="([^"]*)"', t).group(1)
        assert 40 <= len(d) <= 160, f"{f}: {len(d)}"
        assert d == o, f"{f}: desc/og mismatch"
        assert "GlassThorn" not in d and "http" not in d, f"{f}: air-gap"

def test_walkthrough_print_block():
    m = re.search(r"@media print\{\n", CSS)
    tail = CSS.rsplit("@media print{", 1)[1]
    assert ".wt-fambtn,.wt-scanbtn{display:none!important}" in tail
    assert ".wt-step{break-inside:avoid" in tail
    assert "section{break-inside:auto}" in tail
    assert "@page{size:letter" in CSS  # diff
