"""Wave 390 — snippet command flags validated against live --help."""
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "w390", ROOT / "scripts" / "check_card_command_flags_w390.py")
W = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(W)

TOOL = '''import argparse, sys
ap = argparse.ArgumentParser()
ap.add_argument("--summary", action="store_true")
ap.add_argument("--dry-run", action="store_true")
ap.parse_args()
'''


def _page(cmd: str) -> str:
    return f'<button data-copy-cmd="{cmd}">Copy</button>'


def _root(tmp_path):
    tool = tmp_path / "tool.py"
    tool.write_text(TOOL)
    return tmp_path


def test_good_command_clean(tmp_path):
    assert W.check_page(_page("python3 tool.py --summary&#10;pytest -q"), _root(tmp_path)) == []


def test_unknown_flag_flagged(tmp_path):
    issues = W.check_page(_page("python3 tool.py --summry&#10;pytest -q"), _root(tmp_path))
    assert any("--summry" in i for i in issues), issues


def test_missing_target_flagged(tmp_path):
    issues = W.check_page(_page("python3 gone.py --summary&#10;pytest -q"), _root(tmp_path))
    assert any("target missing" in i for i in issues), issues


def test_no_combined_block(tmp_path):
    assert W.check_page(_page("python3 tool.py --summary"), _root(tmp_path)) == ["no combined data-copy-cmd block"]


def test_real_site_clean():
    rc = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_card_command_flags_w390.py")],
                        capture_output=True, text=True)
    assert rc.returncode == 0, rc.stdout
    assert rc.stdout.count("OK  site/") == 5
