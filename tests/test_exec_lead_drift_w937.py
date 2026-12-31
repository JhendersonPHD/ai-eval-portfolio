"""W937: exec-lead drift on two judge-comparison pages.

judge-prompt-variant-comparison.html (40-word first sentence) and
multimodal-judge-comparison.html (35-word first sentence) drifted past
the W915 caps (first <= 30, every sentence <= 35) after W915's six-page
fix. Both Bottom-line leads are split into two sentences, preserving
every number/token. issues_for() also re-verifies mobile table scroll
on both pages (focusable, labelled scroll region before every <table>).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_all_tables_scroll as chk  # noqa: E402

FIXED = [
    ("judge-prompt-variant-comparison.html",
     ["12-18", "kappa 0.969", "0.674", "50 inputs"]),
    ("multimodal-judge-comparison.html",
     ["Pearson r = 0.984", "MAE 0.012", "+0.04", "JoyCaption-Beta"]),
]


def test_fixed_pages_clean_exec_and_tables():
    for name, _tokens in FIXED:
        text = (ROOT / "site" / name).read_text(encoding="utf-8")
        assert chk.issues_for(text, name) == [], name


def test_fixed_pages_preserve_tokens():
    for name, tokens in FIXED:
        text = (ROOT / "site" / name).read_text(encoding="utf-8")
        for token in tokens:
            assert token in text, (name, token)


def test_sitewide_checker_clean():
    assert chk.main() == 0
