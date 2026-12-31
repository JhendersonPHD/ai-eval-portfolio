"""Wave 394 — exec-summary Bottom-line digit lead."""
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "w394", ROOT / "scripts" / "check_exec_bottom_line_digit_w394.py")
W = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(W)


def _page(body: str) -> str:
    return f'<section class="exec-summary">{body}</section>'


def test_good_exec_clean():
    assert W.check_page(_page("<p>Bottom line: 36 case studies, every number re-runnable offline in minutes.</p>")) == []


def test_no_digit_in_first_30_flagged():
    assert any("digit" in i for i in W.check_page(_page("<p>Bottom line: everything here is verifiable and trustworthy and reproducible.</p>")))


def test_missing_bottom_line_flagged():
    assert any("Bottom line" in i for i in W.check_page(_page("<p>36 studies prove the claims offline.</p>")))


def test_overlong_flagged():
    body = "<p>Bottom line: 36 studies. " + "word " * 260 + "</p>"
    assert any("> 250" in i for i in W.check_page(_page(body)))


def test_real_site_clean():
    rc = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_exec_bottom_line_digit_w394.py")],
                        capture_output=True, text=True)
    assert rc.returncode == 0, rc.stdout
    assert rc.stdout.count("OK  site/") == 5
