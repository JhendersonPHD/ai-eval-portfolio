"""W1008: digit in FIRST exec sentence (not first 3) + every table captioned."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_exec_first_sentence_digit_w1008 as w1008  # noqa: E402


def test_digit_in_second_sentence_only_is_flagged():
    html = ('<section class="exec-summary"><p><strong>Bottom line:</strong> '
            'Scores do not transfer on faith. On 100 examples they moved 17 points.</p></section>')
    issues = w1008.first_sentence_digit_issues(html)
    assert len(issues) == 1 and issues[0]["reason"] == "no digit in first sentence"


def test_digit_in_first_sentence_passes():
    html = ('<section class="exec-summary"><p><strong>Bottom line:</strong> '
            'We replayed one trace and found 9 defects in 9 steps.</p></section>')
    assert w1008.first_sentence_digit_issues(html) == []


def test_table_without_caption_flagged():
    assert w1008.table_caption_issues("<table><thead></thead></table>") == [0]
    assert w1008.table_caption_issues("<table><caption>X</caption><thead></thead></table>") == []


def test_live_site_clean():
    rc = subprocess.run([sys.executable, "scripts/check_exec_first_sentence_digit_w1008.py"],
                        cwd=ROOT, capture_output=True, text=True)
    assert rc.returncode == 0, rc.stdout
    assert "0 issue(s)" in rc.stdout


def test_kappa_js_template_has_caption():
    text = (ROOT / "site/kappa-calculator.html").read_text(encoding="utf-8")
    assert '<caption>Confusion matrix summary by rater pair</caption>' in text
