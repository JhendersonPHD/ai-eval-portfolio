#!/usr/bin/env python3
"""W970: every pb-cmp before/after chart number appears in Evidence."""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_case_study_exec_chart_parity_w970 import check_page  # noqa: E402


def _page(evidence_nums: str, chart_nums: str) -> str:
    return (f'<h2 id="exec">Exec</h2>'
            f'<p><strong>Evidence:</strong> Measured {evidence_nums}.</p>'
            f'<svg class="pb-cmp" role="img" aria-label="Before versus after: {chart_nums}"></svg>'
            f'<h2>Next</h2>')


def test_chart_number_in_evidence_passes():
    assert check_page(_page("19.8 GiB to 970 MiB", "19.8 GiB versus 970 MiB")) == []


def test_chart_number_missing_flagged():
    assert check_page(_page("1,234.9 tokens/s", "19.8 GiB versus 970 MiB"))


def test_real_case_studies_all_clean():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_case_study_exec_chart_parity_w970.py")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count(": OK") == 6
