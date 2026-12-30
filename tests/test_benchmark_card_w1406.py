"""Wave 1406 (shape-pinned W406): benchmark card alignment — pages were
re-stamped to 5,585 by a parallel wave while the W1400/W1395 pins still
said 5,564, and W406 moved them to 5,599. Exact-count literals go stale
on every sanctioned sync (whack-a-mole), so pin the SHAPE: count +
measured-date captured from the footnote, equal across all 4 pages,
above the monotonic floor, fresh against UTC today, and the 498
verified-date locked to the measured-date (W289 law). Known-stale
counts may not reappear."""
import re
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
PAGES = ("index.html", "proof-matrix.html", "eval-reproduction-guide.html", "recruiter-pack.html")
SNIPPET = ('python3 run_all_benchmarks.py --summary&#10;pytest -q &amp;&amp; pytest -q matcher-bench/tests'
           '&#10;python3 ../build/preflight_publish_audit.py --dry-run')
FOOT_RE = re.compile(r"([\d,]+) in tests/ \+ 5 in matcher-bench/tests, measured (\d{4}-\d{2}-\d{2})")
VER_RE = re.compile(r"498 is the pinned offline-check subset verified (\d{4}-\d{2}-\d{2})")
TODAY = datetime.now(timezone.utc).date()


def test_pages_aligned_on_live_count_snippet_and_expect():
    stamps = set()
    for name in PAGES:
        h = (ROOT / "site" / name).read_text()
        m = FOOT_RE.search(h)
        assert m, name
        count, measured = m.group(1), datetime.strptime(m.group(2), "%Y-%m-%d").date()
        assert int(count.replace(",", "")) >= 5552, (name, count)
        assert abs((TODAY - measured).days) <= 1, (name, measured)
        v = VER_RE.search(h)
        assert v and v.group(1) == measured.isoformat(), (name, "verified != measured")
        stamps.add((count, measured.isoformat()))
        assert "5,585 in tests/" not in h and "5,564 in tests/" not in h and "5,545 in tests/" not in h, name
        assert "498 passed (0 failed, 0 network calls)" in h, name
        assert "SUMMARY: 3 not-reproducible" in h, name
        assert SNIPPET in h, name
    assert len(stamps) == 1, stamps
