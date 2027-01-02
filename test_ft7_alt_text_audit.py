import pytest

from ft7_alt_text_audit import (
    AltTextError,
    audit_alt_text,
    check_alt_text,
    is_alt_text_ok,
    render_markdown,
)

GOOD = '<img src="chart.png" alt="Eval accuracy by model, 2026 benchmark run">'
BAD = ('<img src="hero.png">'
       '<img src="img/rag-chart.png" alt="rag-chart.png">'
       '<img src="photo.jpg" alt="Image of a dashboard screenshot">'
       '<img src="deco.png" alt="" aria-hidden="true">')


def test_good_alt_passes():
    assert check_alt_text("Eval accuracy by model, 2026 benchmark run", "chart.png") == []
    assert is_alt_text_ok(GOOD)
    report = audit_alt_text(GOOD)
    assert report["ok"] and report["counts"] == {"images": 1, "with_issues": 0}


def test_missing_filename_redundant_and_decorative():
    report = audit_alt_text(BAD)
    kinds = [i["kind"] for i in report["issues"]]
    assert kinds == ["missing", "filename", "redundant"]
    assert report["counts"] == {"images": 4, "with_issues": 3}
    assert report["images"][3]["issues"] == []  # decorative empty alt ok
    assert not report["ok"]


def test_length_and_extension_rules():
    assert [i["kind"] for i in check_alt_text("x" * 126, "a.png")] == ["too_long"]
    assert [i["kind"] for i in check_alt_text("short", "a.png")] == ["too_short"]
    assert [i["kind"] for i in check_alt_text("see chart.webp", "a.png")] == ["filename"]
    assert [i["kind"] for i in check_alt_text("chart", "img/chart.png")] == ["filename", "too_short"]
    assert [i["kind"] for i in check_alt_text("", "a.png")] == ["empty"]
    assert check_alt_text("", "a.png", decorative=True) == []


def test_render_and_errors():
    md = render_markdown(audit_alt_text(BAD))
    assert "[FAIL] line 1: hero.png" in md and "alt attribute missing" in md
    assert "[OK] line 1: deco.png" in md
    with pytest.raises(AltTextError):
        audit_alt_text("  ")
