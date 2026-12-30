"""Wave 334 — card footnote must equal a live collect, not a memory.

Runs `pytest --collect-only` on tests/ and matcher-bench/tests and
compares against the JSON footnote and the HTML card. Catches the
drift that needed manual re-stamps in W330/W333/W926. This file is
excluded from its own tests/ collect so the count is stable.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "site/recruiter-benchmark-card.json").read_text(encoding="utf-8"))
HTML = (ROOT / "site/recruiter-benchmark-card.html").read_text(encoding="utf-8")


def _collect(target):
    args = [sys.executable, "-m", "pytest", target, "--collect-only", "-q"]
    if target == "tests/":
        args.append("--ignore=tests/test_benchmark_card_live_collect_w334.py")
    r = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=180)
    m = re.search(r"(\d+) tests? collected", r.stdout)
    assert m, f"no collect count for {target}: {r.stdout[-200:]} {r.stderr[-200:]}"
    return int(m.group(1))


def test_json_footnote_matches_live_collect():
    assert DATA["footnote"]["tests_collected"] == _collect("tests/")
    assert DATA["footnote"]["matcher_bench_collected"] == _collect("matcher-bench/tests")


def test_html_mentions_live_collect():
    n = _collect("tests/")
    assert f"{n:,} in tests/ + 5 in matcher-bench/tests" in HTML
