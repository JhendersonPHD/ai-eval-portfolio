"""W914: standalone recruiter-benchmark-card Expect/Footnote proximity.

The four audit-90s cards require every Expect line within 1200 chars
after a <pre> and a dated Footnote within 8000; the standalone card
only checked presence. W914 adds the same proximity laws (and a
single-<pre> law) to check_recruiter_benchmark_card.py.
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_recruiter_benchmark_card as chk  # noqa: E402

PAGE = (ROOT / "site" / "recruiter-benchmark-card.html").read_text(encoding="utf-8")
REF = (ROOT / "site" / "index.html").read_text(encoding="utf-8")


def test_real_card_clean():
    assert chk.check_page(PAGE, REF) == []


def test_expect_moved_to_footer_flagged():
    # Move the Expect paragraph far past the 1200-char window.
    start = PAGE.index("<p>Expect:")
    end = PAGE.index("</p>", start) + 4
    moved = PAGE[:start] + PAGE[end:] + "\n" + PAGE[start:end]
    issues = chk.check_page(moved, REF)
    assert any("within 1200 chars" in i for i in issues), issues


def test_second_pre_flagged():
    issues = chk.check_page(PAGE + "<pre><code>pytest -q</code></pre>", REF)
    assert any("exactly one <pre>" in i for i in issues), issues


def test_footnote_moved_far_flagged():
    # Page tail is <8000 chars, so pad >8000 chars between <pre> and Footnote.
    start = PAGE.index("<p>Footnote:")
    moved = PAGE[:start] + "<p>" + "x" * 9000 + "</p>\n" + PAGE[start:]
    issues = chk.check_page(moved, REF)
    assert any("Footnote within 8000" in i for i in issues), issues


def test_cli_rc_zero():
    assert chk.main(["--root", str(ROOT)]) == 0
