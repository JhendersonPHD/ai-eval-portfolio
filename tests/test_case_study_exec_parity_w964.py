#!/usr/bin/env python3
"""W964: exec Bottom-line <-> Evidence number parity, So-what novelty."""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_case_study_exec_parity import check_page  # noqa: E402

GOOD = """<h2 id="exec">In 15 seconds</h2>
<p>Bottom line: Cache reuse cuts prefill 10.7x on a local pool.</p>
<p>What: A local pool reuses cached prefixes for second turns.</p>
<p>Evidence: Second-turn prefill falls 10.7x with 93.04% cache hits.</p>
<p>Boundary: One private lab fleet, not a data-center claim.</p>
<p>So what: Consumer cards can serve multi-turn traffic cheaply.</p>
<p>Next: <a href="../eval-reproduction-guide.html">Reproduce it.</a></p>
<h2>Next section</h2>"""


def test_good_page_clean():
    assert check_page(GOOD) == []


def test_bottom_line_number_must_reappear_in_evidence():
    bad = GOOD.replace("falls 10.7x with 93.04%", "falls sharply with 93.04%")
    assert "Bottom line and Evidence share no measured number" in check_page(bad)


def test_so_what_must_not_echo_bottom_line():
    bad = GOOD.replace("So what: Consumer cards can serve multi-turn traffic cheaply.",
                       "So what: Cache reuse cuts prefill 10.7x on a local pool.")
    assert "So what repeats a Bottom line sentence" in check_page(bad)


def test_label_order_and_next_link():
    bad = GOOD.replace("What: A local pool", "Evidence: A local pool").replace(
        '<a href="../eval-reproduction-guide.html">Reproduce it.</a>', "Reproduce it.")
    issues = check_page(bad)
    assert any("para 1" in i for i in issues)
    assert "Next paragraph has no link" in issues


def test_real_case_studies_all_clean():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_case_study_exec_parity.py")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count(": OK") == 6
