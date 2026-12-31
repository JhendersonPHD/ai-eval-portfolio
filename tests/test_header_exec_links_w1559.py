"""Wave 1559: exec-summary links on the remaining header pages.

These pages have a single </header> before id="exec-summary"; the link
sits directly after </header>, immediately before the summary.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = [
    "site/architecture.html",
    "site/h3-clip-showcase.html",
    "site/index.html",
    "site/jepa-vs-llm-eval-translation-matrix.html",
    "site/playground.html",
    "site/proof-matrix.html",
    "site/recruiter-pack.html",
    "site/videos.html",
]


def test_header_exec_link_before_summary():
    for rel in PAGES:
        text = (ROOT / rel).read_text(errors="ignore")
        assert 'id="exec-summary"' in text, rel
        assert text.count('href="#exec-summary"') == 1, rel
        assert text.index('</header>') < text.index('href="#exec-summary"'), rel
        assert text.index('href="#exec-summary"') < text.index('id="exec-summary"'), rel
