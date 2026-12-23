"""FT5 W364 — pins for tools/check_alt_text_quality.py.

Flags missing, generic, or overly verbose alt attributes in synthetic
HTML pages. 17 pins, inline + tmp_path fixtures only (NO dogfood
paths).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOLS = REPO / "tools"
FIXTURE = TOOLS / "check_alt_text_quality_example.html"


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, TOOLS / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


AT = _load("check_alt_text_quality_w364", "check_alt_text_quality.py")


def _line_of(text, needle):
    for i, ln in enumerate(text.splitlines(), 1):
        if needle in ln:
            return i
    raise AssertionError("needle not found: %r" % needle)


# --- fixtures (inline, synthetic) --------------------------------------------

CLEAN = """<html><body>
<img src="hero.webp" alt="Confetti launcher firing on a rooftop rig">
<img src="deco.webp" alt="">
</body></html>
"""

MISSING = """<html><body>
<img src="a.webp">
</body></html>
"""

WHITESPACE = """<html><body>
<img src="a.webp" alt="   ">
</body></html>
"""

GENERIC = """<html><body>
<img src="a.webp" alt="Photo">
<img src="b.webp" alt="Image.">
</body></html>
"""

FILENAME = """<html><body>
<img src="a.webp" alt="hero-banner.png">
</body></html>
"""

OVERSIZE = '<img src="a.webp" alt="%s">\n'

PREFIX = """<html><body>
<img src="a.webp" alt="Image of a rocket launching">
</body></html>
"""

ALL_DECORATIVE = """<html><body>
<img src="a.webp" alt="">
<img src="b.webp" alt="">
</body></html>
"""

MULTI_LAW = """<html><body>
<img src="a.webp" alt="Photo of hero-banner.png">
</body></html>
"""

IN_SCRIPT = """<html><body>
<img src="real.webp" alt="A real descriptive alt text">
<script>
var tpl = "<img src='never.webp' alt='inside script'>";
</script>
</body></html>
"""


# P1 ---------------------------------------------------------------------------
def test_p1_clean_page_rc0_and_census():
    r = AT.check(CLEAN)
    assert r["rc"] == 0
    assert r["by_law"] == {}
    assert r["by_code"] == {}
    assert r["census"] == {"alt_elements": 2, "alt_descriptive": 1,
                           "alt_decorative": 1, "alt_missing": 0,
                           "alt_whitespace_only": 0, "alt_generic": 0,
                           "alt_filename": 0, "alt_oversized": 0,
                           "alt_redundant_prefix": 0}


# P2 ---------------------------------------------------------------------------
def test_p2_m1_alt_missing():
    r = AT.check(MISSING)
    assert r["by_law"] == {"alt_missing": 1}
    assert r["rc"] == 1
    f = r["findings"][0]
    assert f["line"] == 2
    assert f["stat"] == ""
    assert r["census"]["alt_missing"] == 1


# P3 ---------------------------------------------------------------------------
def test_p3_m2_alt_whitespace_only():
    r = AT.check(WHITESPACE)
    assert r["by_law"] == {"alt_whitespace_only": 1}
    f = r["findings"][0]
    assert f["line"] == 2
    assert r["census"]["alt_whitespace_only"] == 1
    assert r["census"]["alt_decorative"] == 0


# P4 ---------------------------------------------------------------------------
def test_p4_g1_alt_generic_case_and_punct_normalized():
    r = AT.check(GENERIC)
    assert r["by_law"] == {"alt_generic": 2}
    assert r["census"]["alt_generic"] == 2
    assert r["census"]["alt_descriptive"] == 2


# P5 ---------------------------------------------------------------------------
def test_p5_g2_alt_filename():
    r = AT.check(FILENAME)
    assert r["by_law"] == {"alt_filename": 1}
    f = r["findings"][0]
    assert f["stat"] == "hero-banner.png"
    assert r["census"]["alt_filename"] == 1


# P6 ---------------------------------------------------------------------------
def test_p6_v1_oversize_boundary_125_vs_126():
    at_125 = AT.check(OVERSIZE % ("x" * 125))
    assert at_125["rc"] == 0
    assert at_125["census"]["alt_oversized"] == 0
    at_126 = AT.check(OVERSIZE % ("x" * 126))
    assert at_126["by_law"] == {"alt_oversized": 1}
    assert "126" in at_126["findings"][0]["detail"]


# P7 ---------------------------------------------------------------------------
def test_p7_r1_redundant_prefix():
    r = AT.check(PREFIX)
    assert r["by_law"] == {"alt_redundant_prefix": 1}
    f = r["findings"][0]
    assert f["stat"] == "Image of a rocket launching"
    assert r["census"]["alt_redundant_prefix"] == 1


# P8 ---------------------------------------------------------------------------
def test_p8_decorative_empty_alt_census_only():
    r = AT.check(CLEAN)
    assert r["census"]["alt_decorative"] == 1
    assert r["findings"] == []
    assert r["rc"] == 0


# P9 ---------------------------------------------------------------------------
def test_p9_a1_no_descriptive_advisory_rc_neutral():
    r = AT.check(ALL_DECORATIVE)
    assert r["rc"] == 0
    assert r["findings"] == []
    assert r["by_code"] == {"alt_no_descriptive": 1}
    a = r["advisories"][0]
    assert a["line"] == 2
    assert a["stat"] == ""


# P10 --------------------------------------------------------------------------
def test_p10_a1_not_fired_when_descriptive_present():
    r = AT.check(CLEAN)
    assert r["advisories"] == []
    assert r["by_code"] == {}


# P11 --------------------------------------------------------------------------
def test_p11_multi_law_same_line():
    r = AT.check(MULTI_LAW)
    assert r["by_law"] == {"alt_filename": 1, "alt_redundant_prefix": 1}
    assert len(r["findings"]) == 2
    assert {f["line"] for f in r["findings"]} == {2}


# P12 --------------------------------------------------------------------------
def test_p12_line_numbers_exact():
    txt = GENERIC
    r = AT.check(txt)
    for f in r["findings"]:
        assert f["line"] == _line_of(txt, "img src=") + (
            0 if f["stat"] == "Photo" else 1)


# P13 --------------------------------------------------------------------------
def test_p13_script_content_excluded():
    r = AT.check(IN_SCRIPT)
    assert r["census"]["alt_elements"] == 1
    assert r["rc"] == 0


# P14 --------------------------------------------------------------------------
def test_p14_fixture_end_to_end():
    txt = FIXTURE.read_text(encoding="utf-8")
    r = AT.check(txt)
    assert r["rc"] == 1
    assert r["by_law"] == {"alt_filename": 2, "alt_generic": 1,
                           "alt_missing": 1, "alt_oversized": 1,
                           "alt_redundant_prefix": 2,
                           "alt_whitespace_only": 1}
    assert r["census"] == {"alt_elements": 9, "alt_descriptive": 6,
                           "alt_decorative": 1, "alt_missing": 1,
                           "alt_whitespace_only": 1, "alt_generic": 1,
                           "alt_filename": 2, "alt_oversized": 1,
                           "alt_redundant_prefix": 2}
    pairs = {(f["law"], f["stat"]) for f in r["findings"]
             if f["law"] != "alt_oversized"}
    assert pairs == {("alt_missing", ""),
                     ("alt_whitespace_only", ""),
                     ("alt_generic", "Photo"),
                     ("alt_filename", "hero-banner.png"),
                     ("alt_filename", "Photo of hero-banner.png"),
                     ("alt_redundant_prefix", "Image of a rocket launching"),
                     ("alt_redundant_prefix", "Photo of hero-banner.png")}
    over = [f for f in r["findings"] if f["law"] == "alt_oversized"]
    assert len(over) == 1
    assert over[0]["stat"].startswith("A photograph showing")
    assert over[0]["stat"].endswith("\u2026")
    assert len(over[0]["stat"]) == 41


# P15 --------------------------------------------------------------------------
def test_p15_main_rc2_missing_file(tmp_path, capsys):
    rc = AT.main([str(tmp_path / "nope.html")])
    assert rc == 2
    assert "check_alt_text_quality" in capsys.readouterr().err


# P16 --------------------------------------------------------------------------
def test_p16_json_flag_shape(tmp_path, capsys):
    rc = AT.main([str(FIXTURE), "--json", "--quiet"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert set(payload) == {"schema", "census", "findings",
                            "advisories", "by_law", "by_code", "rc"}
    assert payload["schema"] == "l3-portfolio/alt-text-quality/v1"


# P17 --------------------------------------------------------------------------
def test_p17_render_md_verdict_and_census():
    r = AT.check(FIXTURE.read_text(encoding="utf-8"))
    md = AT.render_md(r, "check_alt_text_quality_example.html")
    assert "Verdict: 8 finding(s), 0 advisory(ies) - rc 1" in md
    assert "Census: alt_elements=9" in md
    assert "alt_descriptive=6" in md