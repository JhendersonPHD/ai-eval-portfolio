"""Wave 449: landmark check across the four core showcase pages.

Production gate: scripts/check_showcase_landmarks.py. Fixtures pin each
rule (single focusable main, top-level banner/contentinfo, labelled
unique navs, skip link, header-before-main / footer-after-main);
real-page tests assert the four showcase pages are clean.
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SITE = REPO / "site"
PAGES = [
    "index.html",
    "llm-serving-roofline-lab.html",
    "agent-eval-forensics-lab.html",
    "eval-tier-cards.html",
]

_spec = importlib.util.spec_from_file_location(
    "check_showcase_landmarks", REPO / "scripts" / "check_showcase_landmarks.py"
)
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

GOOD = """<body>
<a href="#main">Skip to content</a>
<nav aria-label="Primary"><a href="index.html">Home</a></nav>
<header><h1>Title</h1></header>
<main id="main" tabindex="-1"><p>Body</p></main>
<footer><p>Footer</p></footer>
</body>"""


def test_clean_page_has_no_issues():
    assert gate.check_page(GOOD) == []


def test_missing_header_and_footer_flagged():
    issues = gate.check_page(
        GOOD.replace("<header><h1>Title</h1></header>", "")
        .replace("<footer><p>Footer</p></footer>", "")
    )
    assert "no header landmark" in issues
    assert "no footer landmark" in issues


def test_nested_header_footer_are_not_banner_or_contentinfo():
    nested = """<body>
<a href="#main">Skip to content</a>
<nav aria-label="Primary"><a href="index.html">Home</a></nav>
<main id="main" tabindex="-1"><header><h1>Title</h1></header>
<p>Body</p><footer><p>Footer</p></footer></main>
</body>"""
    issues = gate.check_page(nested)
    assert any("not a banner landmark" in i for i in issues)
    assert any("not a contentinfo landmark" in i for i in issues)


def test_main_must_be_single_focusable_and_skip_linked():
    issues = gate.check_page(
        GOOD.replace(' tabindex="-1"', "").replace(
            '<a href="#main">Skip to content</a>', ""
        )
    )
    assert 'main lacks tabindex="-1" (skip-link focus target)' in issues
    assert "no skip link to #main before main" in issues
    assert gate.check_page(GOOD + '<main id="second" tabindex="-1"></main>') != []


def test_navs_must_be_labelled_and_unique():
    issues = gate.check_page(
        GOOD.replace(
            '<nav aria-label="Primary">',
            '<nav><a href="index.html">Home</a></nav>'
            '<nav aria-label="Primary">',
        )
    )
    assert "nav without aria-label" in issues
    dup = gate.check_page(
        GOOD.replace(
            '<nav aria-label="Primary"><a href="index.html">Home</a></nav>',
            '<nav aria-label="Primary"><a href="index.html">Home</a></nav>'
            '<nav aria-label="primary"><a href="x.html">X</a></nav>',
        )
    )
    assert "duplicate nav aria-labels" in dup


def test_all_four_showcase_pages_are_landmark_clean():
    for name in PAGES:
        issues = gate.check_page((SITE / name).read_text(encoding="utf-8"))
        assert issues == [], f"{name}: {issues}"


def test_gate_cli_exits_zero_on_showcase_pages():
    result = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "check_showcase_landmarks.py")],
        capture_output=True, text=True, cwd=REPO,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "0 with landmark issues" in result.stdout
