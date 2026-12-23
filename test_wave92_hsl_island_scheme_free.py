"""Wave 92: the hub HSL island keeps provenance scheme-free; the demo keeps links.

Fix contract: render_island(..., scheme_free=True) strips "https?://" from the
embedded provenance JSON and swaps anchors for visible <span class="h3sl-cite">
text, restoring test_wave374's hub zero-CDN law (zero "http" body hits) without
losing reader-facing citation text; the standalone demo page keeps its four
full <a href="https://..."> provenance anchors and visible labels.
"""
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
HUB = REPO / "site" / "oss-tools-hub.html"
DEMO = REPO / "site" / "h3-seam-lipsync-explorer.html"
BUILDER = REPO / "scripts" / "build_h3_seam_lipsync_card.py"


def _island():
    src = HUB.read_text(encoding="utf-8")
    return src[src.index("<!-- HSL-ISLAND:BEGIN -->"):
               src.index("<!-- HSL-ISLAND:END -->") + len("<!-- HSL-ISLAND:END -->")]


def test_hub_body_is_zero_cdn():
    body = HUB.read_text(encoding="utf-8").split("</head>", 1)[1]
    stripped = re.sub(r'href="[^"]*\.html"', "", body)
    assert "http" not in stripped


def test_island_carries_visible_scheme_free_cites():
    isl = _island()
    assert "h3sl-cite" in isl
    assert "arxiv.org/abs/2008.10010" in isl  # citation text kept, scheme gone
    assert "https://arxiv.org" not in isl
    assert isl.count("<a ") == 1  # only the local standalone-explorer link


def test_demo_keeps_full_provenance_anchors():
    demo = DEMO.read_text(encoding="utf-8")
    for url in ("https://arxiv.org/abs/2008.10010",
                "https://arxiv.org/abs/2202.06198",
                "https://www.mathworks.com/help/matlab/ref/xcorr.html",
                "https://aiunderstanding.org/learn/temporal-consistency-and-flicker-in-ai-video"):
        assert f'href="{url}"' in demo


def test_field_anchor_survives_sibling_card_rewrite():
    # W390 rewrote the hub card line (hook:/walk:); anchor must stay prefix-stable
    sys.path.insert(0, str(BUILDER.parent))
    import importlib
    mod = importlib.import_module(BUILDER.stem)
    line = next(l for l in HUB.read_text(encoding="utf-8").splitlines(keepends=True)
                if 'id:"h3-video-eval"' in l)
    assert line.startswith(mod.FIELD_ANCHOR)
    assert subprocess.run([sys.executable, str(BUILDER), "--check"],
                          capture_output=True, text=True).returncode == 0
