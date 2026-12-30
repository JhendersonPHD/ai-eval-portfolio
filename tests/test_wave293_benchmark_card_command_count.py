"""Wave 293: '3 Commands' heading/label must match exactly 3 command lines."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_benchmark_card import check_page  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html"]


def test_all_cards_have_three_command_lines():
    for page in PAGES:
        issues, _ = check_page((ROOT / page).read_text(encoding="utf-8"))
        assert not any("3 commands" in i or "3 Commands" in i or "all 3" in i
                       for i in issues), (page, issues)


def test_fourth_command_line_flagged():
    card = ('<section id="audit-90s"><h2>3 Commands</h2>'
            '<button data-copy-cmd="a&#10;b&#10;c&#10;d" data-copy-label="all 3 verification commands"></button>'
            '<pre>a\nb\nc\nd</pre><p>Expect: SUMMARY: x</p>'
            '<p>Footnote: 1 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30; '
            '498 is the pinned offline-check subset verified 2026-12-30</p>'
            '<p>Expect: 498 passed (0 failed, 0 network calls)</p></section><section id="next"></section>')
    issues, _ = check_page(card)
    assert any("has 4 command lines" in i for i in issues), issues


def test_missing_copy_label_flagged():
    card = ('<section id="audit-90s"><h2>3 Commands</h2>'
            '<button data-copy-cmd="a&#10;b&#10;c"></button>'
            '<pre>a\nb\nc</pre><p>Expect: SUMMARY: x</p>'
            '<p>Footnote: 1 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30; '
            '498 is the pinned offline-check subset verified 2026-12-30</p>'
            '<p>Expect: 498 passed (0 failed, 0 network calls)</p></section><section id="next"></section>')
    issues, _ = check_page(card)
    assert any("all 3 verification commands" in i for i in issues), issues
