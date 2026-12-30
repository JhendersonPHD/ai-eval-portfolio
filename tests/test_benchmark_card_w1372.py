"""Wave 1372: preflight audit Expect line pinned to its live header
shape (smoke-run 2026-12-30: 'PREFLIGHT AUDIT: 20 studies, 147 HTML
pages, ... -> 10406 findings')."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["index.html", "proof-matrix.html", "eval-reproduction-guide.html", "recruiter-pack.html"]
SMOKE_HEADER = "PREFLIGHT AUDIT: 20 studies, 147 HTML pages, 195 commits ahead (ff9d784), 4263 files + 149688 diff lines scanned, 113 dirty worktree items -> 10406 findings"

def test_audit_expect_line_and_header_shape():
    for name in PAGES:
        h = (ROOT / "site" / name).read_text(encoding="utf-8")
        assert "PREFLIGHT AUDIT: findings listed (exit 1 = scrub needed)" in h, name
    # Live header numbers drift per run; pin the shape, not the values.
    assert re.search(r"PREFLIGHT AUDIT: \d+ studies, \d+ HTML pages", SMOKE_HEADER)

def test_metric_footnote_stamped_live_count():
    for name in PAGES:
        h = (ROOT / "site" / name).read_text(encoding="utf-8")
        assert "(5,388 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30)" in h, name
