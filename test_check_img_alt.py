import importlib.util
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "cia", pathlib.Path(__file__).parent / "scripts" / "check_img_alt.py")
CIA = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CIA)

GOOD = ('<img src="runs/x/chart.png" '
        'alt="Cohen kappa by prompt variant, measured 2026-12-31">'
        '<img src="data:image/svg+xml,xxx" alt="" aria-hidden="true">')


def test_good_and_decorative():
    assert CIA.check_text(GOOD) == []


def test_missing_and_empty_alt():
    assert CIA.check_text('<img src="a.png">') == [
        "line 1: <img> a.png missing alt"]
    assert CIA.check_text('<img src="a.png" alt="">') == [
        "line 1: <img> a.png empty alt"]


def test_generic_filename_extension():
    text = ('<img src="runs/kappa-chart.png" alt="chart">'
            '<img src="runs/kappa-chart.png" alt="kappa chart">'
            '<img src="runs/other.png" alt="other.png">')
    issues = CIA.check_text(text)
    assert any("generic alt 'chart'" in i for i in issues)
    assert any("filename alt 'kappa chart'" in i for i in issues)
    assert any("alt has extension 'other.png'" in i for i in issues)


def test_airgap_and_duplicate():
    text = ('<img src="a.png" alt="ZWork fleet screenshot">'
            '<img src="b.png" alt="Cohen kappa by prompt variant">'
            '<img src="c.png" alt="Cohen kappa by prompt variant">')
    issues = CIA.check_text(text)
    assert any("air-gap leak" in i for i in issues)
    assert any("duplicate alt" in i for i in issues)

def test_too_long_and_missing_src():
    assert CIA.check_text('<img src="a.png" alt="' + "x " * 70 + '">', max_alt_len=100)[0].startswith(
        "line 1: <img> a.png alt 139 chars > 100")
    assert CIA.check_text('<img alt="Something descriptive here">') == [
        "line 1: <img> missing src"]


def test_main_live_site():
    assert CIA.main([]) == 0


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
