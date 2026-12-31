#!/usr/bin/env python3
"""W968: data-long-table iff >=10 body rows; every .tw has aria-label."""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_case_study_long_table_threshold_w968 import check_page  # noqa: E402


def _page(rows: int, flagged: bool, label: bool = True) -> str:
    attrs = ' tabindex="0" role="region"'
    if label:
        attrs += ' aria-label="Scrollable data table: X"'
    if flagged:
        attrs += ' data-long-table="1"'
    body = "<tr><th>h</th></tr>" + "".join(f"<tr><td>{i}</td></tr>" for i in range(rows))
    return f'<div class="tw"{attrs}><table>{body}</table></div>'


def test_threshold_exact_at_ten():
    assert check_page(_page(10, True)) == []
    assert check_page(_page(9, False)) == []
    assert "missing data-long-table" in check_page(_page(10, False))[0]
    assert "over-flagged" in check_page(_page(9, True))[0]


def test_aria_label_required():
    assert "missing aria-label" in check_page(_page(3, False, label=False))[0]


def test_real_case_studies_all_clean():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_case_study_long_table_threshold_w968.py")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count(": OK") == 6
