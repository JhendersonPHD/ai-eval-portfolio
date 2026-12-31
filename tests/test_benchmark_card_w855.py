"""W855: all four benchmark cards carry the same footnote + Expect line.

The updater (ops/update_benchmark_counts.py) is the single source for the
live collect count; this pin guards the other half of the card contract:
the 498 pinned offline subset and the 3-command Expect line must be
identical on every card, so a recruiter sees one number set everywhere.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html"]
FOOT_RE = re.compile(r"(\d[\d,]*)( in tests/ \+ )(\d+)( in matcher-bench/tests, measured )(\d{4}-\d{2}-\d{2})")
EXPECT_RE = re.compile(r"SUMMARY: 3 not-reproducible · 14 reproduced")


def _texts():
    return {p: (ROOT / p).read_text(encoding="utf-8") for p in PAGES}


def test_footnote_count_and_date_identical_across_cards():
    footnotes = set()
    for path, text in _texts().items():
        m = FOOT_RE.search(text)
        assert m, f"no collect footnote on {path}"
        assert m.group(1) != "0" and m.group(3) == "5", f"unexpected counts on {path}: {m.groups()}"
        footnotes.add((m.group(1), m.group(3), m.group(5)))
    assert len(footnotes) == 1, f"cards disagree on footnote: {footnotes}"


def test_expect_line_identical_and_498_pinned_once_per_card():
    for path, text in _texts().items():
        normalized = text.replace("&middot;", "·")
        section = normalized.split('id="audit-90s"', 1)[1].split("</section>", 1)[0]
        assert len(EXPECT_RE.findall(section)) == 1, f"Expect SUMMARY missing/duplicated in audit-90s on {path}"
        assert section.count("498 passed (0 failed, 0 network calls)") == 1, path
        assert "498 is the pinned offline-check subset" in text, path


def test_footnote_region_has_no_l2_leak():
    for path, text in _texts().items():
        m = FOOT_RE.search(text)
        region = text[max(0, m.start() - 200):m.end() + 200]
        assert "GlassThorn" not in region and "L2" not in region, path
