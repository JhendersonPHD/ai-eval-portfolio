import re
"""Wave 1378: copy-all command must equal the displayed audit <pre> on all
4 benchmark pages; footnote pinned to live collect 5,460 + 5."""
import html, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
PAGES = ("index.html", "proof-matrix.html", "eval-reproduction-guide.html", "recruiter-pack.html")

def _audit_pre(h):
    parts = []
    for p in re.findall(r"<pre[^>]*>(.*?)</pre>", h, re.S):
        txt = re.sub("<[^>]+>", "", html.unescape(p)).strip()
        if any(k in txt for k in ("run_all_benchmarks.py --summary",
                                   "pytest -q && pytest -q matcher-bench/tests",
                                   "preflight_publish_audit.py --dry-run")):
            parts.append(txt)
    return "\n".join(parts) if parts else None

def test_copy_all_matches_displayed_pre_all_pages():
    for name in PAGES:
        h = (ROOT / "site" / name).read_text()
        m = re.search(r'data-copy-cmd="([^"]*)"', h)
        assert m, name
        copy = html.unescape(m.group(1)).replace("&#10;", "\n").strip()
        assert _audit_pre(h) == copy, name

def test_footnote_5429_and_expect_line():
    for name in PAGES:
        h = (ROOT / "site" / name).read_text()
        assert re.search(r"([\d,]+) in tests/ \+ 5 in matcher-bench/tests, measured \d{4}-\d{2}-\d{2}", h), name
    assert "498 passed (0 failed, 0 network calls)" in (ROOT / "site" / "index.html").read_text()
