"""Wave 321: exec-summary evidence lead + mobile table-scroll CSS."""
import importlib.util, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "check_exec_first_sentence", ROOT / "scripts" / "check_exec_first_sentence.py")
m = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(m)
CSS = (ROOT / "site/style.css").read_text()

def _block(body):
    return f'<section class="exec-summary"><h2>Executive Summary</h2><p>{body}</p></section>'

def test_digit_in_first_sentence_passes():
    assert m.first_sentence_issues(_block("We measured 498 tests passing offline. Details follow.")) == []

def test_digit_in_third_sentence_passes():
    assert m.first_sentence_issues(_block(
        "Bottom line: scores are claims. What: a guide. Evidence: 4 numbers checked.")) == []

def test_digit_only_in_fourth_sentence_fails():
    issues = m.first_sentence_issues(_block(
        "Bottom line: scores are claims. What: a guide. Why: traps hide. Evidence: 4 numbers."))
    assert len(issues) == 1 and "first 3" in issues[0]["reason"]

def test_overlong_first_sentence_fails():
    issues = m.first_sentence_issues(_block("word " * 40 + " 498 tests."))
    assert len(issues) == 1 and "over max" in issues[0]["reason"]

def test_live_site_clean_and_mobile_tw_scrollbar_css():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_exec_first_sentence.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert ".tw::-webkit-scrollbar{height:8px}" in CSS
    assert ".exec-summary{overflow-wrap:anywhere}" in CSS
