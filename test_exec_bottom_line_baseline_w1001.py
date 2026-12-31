"""Wave 1001: Bottom-line BASELINE ratchet is tight.

9 stale entries (actual 19-32 words vs caps 38-53, plus deleted
site/audit.html) were pruned; only grounding-pareto-frontier (36)
remains. Pin: every BASELINE entry exists on disk and its cap equals
the measured word count — no slack, no dead entries.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
from check_exec_bottom_line_length import BASELINE, bottom_line_words  # noqa: E402

ROOT = Path(__file__).resolve().parent


def test_baseline_entries_exist_and_are_tight():
    assert BASELINE, "expected at least one over-cap page"
    for rel, cap in BASELINE.items():
        page = ROOT / rel
        assert page.is_file(), f"BASELINE entry missing on disk: {rel}"
        assert bottom_line_words(page.read_text()) == cap, (
            f"{rel}: cap {cap} != measured {bottom_line_words(page.read_text())}")


def test_no_over_cap_page_missing_from_baseline():
    import subprocess
    res = subprocess.run(
        [sys.executable, "scripts/check_exec_bottom_line_length.py"],
        cwd=str(ROOT), capture_output=True, text=True)
    assert res.returncode == 0, res.stdout + res.stderr
