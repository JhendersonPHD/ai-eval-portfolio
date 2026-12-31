"""W885: pages quoting the bare-pytest collect count must quote the live count."""
import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _live_count(path):
    out = subprocess.run([sys.executable, "-m", "pytest", str(path), "-q", "--collect-only"],
                         capture_output=True, text=True, cwd=ROOT, timeout=300).stdout
    m = re.search(r"(\d+) tests? collected", out)
    assert m, f"no collect count for {path}: {out[-200:]}"
    return int(m.group(1))


def test_collect_counts_match_live():
    live = _live_count(ROOT / "tests")
    assert live > 5000
    pages = [p for p in (ROOT / "site").glob("*.html")
             if "in tests/ + 5 in matcher-bench/tests" in p.read_text(encoding="utf-8", errors="ignore")]
    assert pages, "no page quotes the collect count"
    for page in pages:
        html = page.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"([\d,]+) in tests/ \+ 5 in matcher-bench/tests", html):
            assert int(m.group(1).replace(",", "")) == live, f"{page.name}: {m.group(1)} != live {live}"
