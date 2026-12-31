"""Wave 300: standalone recruiter benchmark card stays in lockstep."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_recruiter_benchmark_card import check_page  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site/recruiter-benchmark-card.html").read_text(encoding="utf-8")
REF = (ROOT / "site/index.html").read_text(encoding="utf-8")


def test_card_page_aligned_with_index():
    assert check_page(PAGE, REF) == []


def test_footnote_drift_flagged():
    import re as _re
    m = _re.search(r"(\d[\d,]*) in tests/", PAGE)
    assert m, "no collect-count footnote in card page"
    drifted = PAGE.replace(m.group(1) + " in tests/", "9,999 in tests/")
    assert any("footnote" in i for i in check_page(drifted, REF))


def test_missing_link_and_heading_skip_flagged():
    broken = PAGE.replace('href="proof-matrix.html#audit-90s"', 'href="proof-matrix.html"')
    broken = broken.replace('<h2 id="exec">In 15 seconds</h2>',
                            '<h3 id="exec">In 15 seconds</h3>')
    issues = check_page(broken, REF)
    assert any("proof-matrix" in i for i in issues)
    assert any("skip" in i for i in issues)
