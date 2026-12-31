"""Wave 355 — collect-count re-stamp parity across the 5 audit-90s pages."""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["site/index.html", "site/proof-matrix.html", "site/recruiter-pack.html",
         "site/eval-reproduction-guide.html", "site/recruiter-benchmark-card.html"]
COUNT_RE = re.compile(r"([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, measured (\d{4}-\d{2}-\d{2})")


def test_all_pages_agree_on_collect_count():
    counts = set()
    for page in PAGES:
        text = (ROOT / page).read_text(encoding="utf-8")
        found = COUNT_RE.findall(text)
        assert found, f"{page}: no collect-count footnote"
        assert len(set(found)) == 1, f"{page}: disagreeing mentions {found}"
        counts.add(found[0])
    assert counts == {("6,171", "5", "2026-12-31")}, counts


def test_json_matches_pages():
    data = json.loads((ROOT / "site/recruiter-benchmark-card.json").read_text())
    assert data["footnote"]["tests_collected"] == 6171
    assert data["footnote"]["matcher_bench_collected"] == 5
    assert data["footnote"]["measured_date"] == "2026-12-31"


def test_no_stale_6107_anywhere():
    for page in PAGES:
        assert "6,107" not in (ROOT / page).read_text(encoding="utf-8"), page
