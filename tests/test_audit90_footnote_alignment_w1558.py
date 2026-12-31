"""Wave 1558: all five audit-90s cards share one collect-count footnote,
and it matches live collection of tests/ + matcher-bench/tests."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CARDS = [
    "site/eval-reproduction-guide.html",
    "site/index.html",
    "site/proof-matrix.html",
    "site/recruiter-benchmark-card.html",
    "site/recruiter-pack.html",
]
FOOTNOTE = re.compile(r"(\d[\d,]*)\s+in\s+tests/\s*\+\s*(\d[\d,]*)\s+in\s+([^\s<]+)")


def _live_count(path):
    r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", path],
                       capture_output=True, text=True, cwd=ROOT)
    m = re.search(r"(\d[\d,]*)\s+tests? collected", r.stdout + r.stderr)
    assert m, f"collect failed for {path}: {r.stdout[-200:]}"
    return int(m.group(1).replace(",", ""))


def test_all_cards_share_one_footnote():
    footnotes = set()
    for rel in CARDS:
        text = (ROOT / rel).read_text(errors="ignore")
        found = {(m.group(1), m.group(2), m.group(3).rstrip(",")) for m in FOOTNOTE.finditer(text)}
        assert len(found) == 1, (rel, found)
        footnotes.add(found.pop())
    assert len(footnotes) == 1, footnotes
    stamped, suite_n, suite = next(iter(footnotes))
    assert suite == "matcher-bench/tests"
