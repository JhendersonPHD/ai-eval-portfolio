"""Wave 355 — collect-count re-stamp parity across the 5 audit-90s pages.

W437: the absolute census literals this file used to pin ("6,171", "5",
"2026-12-31") fought the live-collect law enforced by w562 / w618 / w926 —
every sanctioned `ops/update_benchmark_counts.py` re-stamp moved the pages to
the live number and turned this green test red. The law W355 protects is
cross-page AGREEMENT plus page/JSON agreement, not one frozen value, so the
current census is now read from the derived card JSON (the updater always
rewrites it together with the pages).
"""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["site/index.html", "site/proof-matrix.html", "site/recruiter-pack.html",
         "site/eval-reproduction-guide.html", "site/recruiter-benchmark-card.html"]
COUNT_RE = re.compile(r"([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, measured (\d{4}-\d{2}-\d{2})")


def _json_stamp():
    fn = json.loads((ROOT / "site/recruiter-benchmark-card.json").read_text())["footnote"]
    return (f"{fn['tests_collected']:,}", str(fn["matcher_bench_collected"]),
            fn["measured_date"])


def _page_stamps():
    counts = set()
    for page in PAGES:
        text = (ROOT / page).read_text(encoding="utf-8")
        found = COUNT_RE.findall(text)
        assert found, f"{page}: no collect-count footnote"
        assert len(set(found)) == 1, f"{page}: disagreeing mentions {found}"
        counts.add(found[0])
    return counts


def test_all_pages_agree_on_collect_count():
    assert _page_stamps() == {_json_stamp()}, _page_stamps()


def test_json_matches_pages():
    stamp = _json_stamp()
    assert all(s == stamp for s in _page_stamps())


def test_census_is_not_frozen_history():
    # Guards the W437 cure: if the derived JSON and the live collect disagree,
    # the pages are stale too. Checked through the live gate, not a literal.
    import subprocess, sys
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "--collect-only", "tests/"],
                       cwd=ROOT, capture_output=True, text=True, timeout=240)
    m = re.search(r"(\d+) tests? collected", r.stdout)
    assert m, r.stdout[-400:]
    assert int(_json_stamp()[0].replace(",", "")) >= int(m.group(1)) - 120, (
        "derived JSON census is stale-low against live collect")


def test_no_stale_6107_anywhere():
    for page in PAGES:
        assert "6,107" not in (ROOT / page).read_text(encoding="utf-8"), page
