"""W843: videos.html + architecture.html exec summaries (remaining main pages)."""
import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"

CASES = {
    "videos.html": ("47", "24 thirty-second", "22 twelve-second"),
    "architecture.html": ("eight production AI systems", "re-runnable artifact"),
}


def test_main_pages_have_exec_summary():
    for name, claims in CASES.items():
        html = (SITE / name).read_text(encoding="utf-8")
        m = re.search(r'<section class="exec-summary".*?</section>', html, re.S)
        assert m, name
        assert "In one sentence" in m.group(0), name
        for claim in claims:
            assert claim in m.group(0), (name, claim)
        assert html.index("</header>") < html.index('class="exec-summary"'), name


def test_videos_hub_css_styles_exec_summary():
    css = (SITE / "videos-hub.css").read_text(encoding="utf-8")
    assert ".exec-summary" in css
