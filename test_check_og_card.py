"""FT5 W365 — pins for tools/check_og_card.py.

Validates og:title, og:description, og:image dimensions, and canonical
length in synthetic HTML heads. 17 pins, inline + tmp_path fixtures
only (NO dogfood paths).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOLS = REPO / "tools"
FIXTURE = TOOLS / "check_og_card_example.html"


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, TOOLS / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


AT = _load("check_og_card_w365", "check_og_card.py")


def _card(title=None, desc=None, image=None, width=None, height=None,
          canonical=None):
    """Build a synthetic card page. Line map when all present:
    doctype L1, html L2, head L3, charset L4, title L5, og:title L6,
    og:description L7, og:image L8, width L9, height L10, canonical L11.
    """
    lines = ['<!doctype html>', '<html lang="en">', "<head>",
             '<meta charset="utf-8">', "<title>T</title>"]
    if title is not None:
        lines.append('<meta property="og:title" content="%s">' % title)
    if desc is not None:
        lines.append('<meta property="og:description" content="%s">' % desc)
    if image is not None:
        lines.append('<meta property="og:image" content="%s">' % image)
    if width is not None:
        lines.append('<meta property="og:image:width" content="%s">' % width)
    if height is not None:
        lines.append('<meta property="og:image:height" content="%s">' % height)
    if canonical is not None:
        lines.append('<link rel="canonical" href="%s">' % canonical)
    lines.extend(["</head>", "<body><h1>synthetic</h1></body>", "</html>", ""])
    return "\n".join(lines)


CLEAN = _card(
    title="Confetti Launcher — Case Study 99",
    desc="How a rooftop confetti launcher hit 84.17% first-fire "
         "reliability across 214 launches.",
    image="assets/hero.webp", width="1200", height="630",
    canonical="https://example.com/case-studies/99")


# P1 ---------------------------------------------------------------------------
def test_p1_clean_card_rc0_and_census():
    r = AT.check(CLEAN)
    assert r["rc"] == 0
    assert r["by_law"] == {}
    assert r["advisories"] == []
    assert r["census"] == {"og_title_present": 1, "og_title_len": 33,
                           "og_description_present": 1,
                           "og_description_len": 86,
                           "og_image_present": 1, "og_image_dims_present": 1,
                           "canonical_present": 1, "canonical_len": 35}


# P2 ---------------------------------------------------------------------------
def test_p2_t1_og_title_missing():
    r = AT.check(_card(
        desc="How a rooftop confetti launcher hit 84.17% reliability.",
        image="assets/hero.webp", width="1200", height="630",
        canonical="https://example.com/case-studies/99"))
    assert r["by_law"] == {"og_title_missing": 1}
    assert r["rc"] == 1
    f = r["findings"][0]
    assert f["line"] == 3
    assert f["stat"] == ""
    assert r["census"]["og_title_present"] == 0
    assert r["census"]["og_title_len"] == 0


# P3 ---------------------------------------------------------------------------
def test_p3_t2_og_title_oversized():
    r = AT.check(_card(title="t" * 61,
                       desc="How a rooftop confetti launcher hit 84.17%.",
                       image="assets/hero.webp", width="1200", height="630",
                       canonical="https://example.com/case-studies/99"))
    assert r["by_law"] == {"og_title_oversized": 1}
    assert r["census"]["og_title_len"] == 61
    f = r["findings"][0]
    assert f["line"] == 6
    assert f["stat"] == "t" * 61
    assert "61" in f["detail"]


# P4 ---------------------------------------------------------------------------
def test_p4_d1_og_description_missing():
    r = AT.check(_card(title="Confetti Launcher — Case Study 99",
                       image="assets/hero.webp", width="1200", height="630",
                       canonical="https://example.com/case-studies/99"))
    assert r["by_law"] == {"og_description_missing": 1}
    assert r["census"]["og_description_present"] == 0
    assert r["census"]["og_description_len"] == 0
    assert r["findings"][0]["line"] == 3


# P5 ---------------------------------------------------------------------------
def test_p5_d2_og_description_oversized():
    r = AT.check(_card(title="Confetti Launcher — Case Study 99",
                       desc="d" * 161,
                       image="assets/hero.webp", width="1200", height="630",
                       canonical="https://example.com/case-studies/99"))
    assert r["by_law"] == {"og_description_oversized": 1}
    assert r["census"]["og_description_len"] == 161
    f = r["findings"][0]
    assert f["line"] == 7
    assert f["stat"] == "d" * 161


# P6 ---------------------------------------------------------------------------
def test_p6_i1_og_image_missing():
    r = AT.check(_card(title="Confetti Launcher — Case Study 99",
                       desc="How a rooftop confetti launcher hit 84.17%.",
                       canonical="https://example.com/case-studies/99"))
    assert r["by_law"] == {"og_image_missing": 1}
    assert r["census"]["og_image_present"] == 0
    assert r["census"]["og_image_dims_present"] == 0
    assert r["findings"][0]["line"] == 3


# P7 ---------------------------------------------------------------------------
def test_p7_i2_og_image_dims_missing():
    r = AT.check(_card(title="Confetti Launcher — Case Study 99",
                       desc="How a rooftop confetti launcher hit 84.17%.",
                       image="assets/hero.webp",
                       canonical="https://example.com/case-studies/99"))
    assert r["by_law"] == {"og_image_dims_missing": 1}
    f = r["findings"][0]
    assert f["line"] == 8
    assert f["stat"] == "assets/hero.webp"


# P8 ---------------------------------------------------------------------------
def test_p8_i3_og_image_dims_invalid():
    r = AT.check(_card(title="Confetti Launcher — Case Study 99",
                       desc="How a rooftop confetti launcher hit 84.17%.",
                       image="assets/hero.webp", width="0", height="630",
                       canonical="https://example.com/case-studies/99"))
    assert r["by_law"] == {"og_image_dims_invalid": 1}
    f = r["findings"][0]
    assert f["line"] == 8
    assert f["stat"] == "assets/hero.webp"
    assert "width" in f["detail"]


# P9 ---------------------------------------------------------------------------
def test_p9_i4_og_image_ratio_off():
    r = AT.check(_card(title="Confetti Launcher — Case Study 99",
                       desc="How a rooftop confetti launcher hit 84.17%.",
                       image="assets/square.webp", width="1200",
                       height="1200",
                       canonical="https://example.com/case-studies/99"))
    assert r["by_law"] == {"og_image_ratio_off": 1}
    f = r["findings"][0]
    assert f["line"] == 8
    assert "1.00" in f["detail"]


# P10 -------------------------------------------------------------------------
def test_p10_n1_canonical_missing():
    r = AT.check(_card(title="Confetti Launcher — Case Study 99",
                       desc="How a rooftop confetti launcher hit 84.17%.",
                       image="assets/hero.webp", width="1200", height="630"))
    assert r["by_law"] == {"og_canonical_missing": 1}
    assert r["census"]["canonical_present"] == 0
    assert r["census"]["canonical_len"] == 0
    assert r["findings"][0]["line"] == 3


# P11 -------------------------------------------------------------------------
def test_p11_n2_canonical_not_https():
    r = AT.check(_card(title="Confetti Launcher — Case Study 99",
                       desc="How a rooftop confetti launcher hit 84.17%.",
                       image="assets/hero.webp", width="1200", height="630",
                       canonical="http://example.com/case-studies/99"))
    assert r["by_law"] == {"og_canonical_not_https": 1}
    f = r["findings"][0]
    assert f["line"] == 11
    assert f["stat"] == "http://example.com/case-studies/99"


# P12 -------------------------------------------------------------------------
def test_p12_n3_canonical_oversized():
    url = "https://example.com/" + "y" * 1981
    assert len(url) == 2001
    r = AT.check(_card(title="Confetti Launcher — Case Study 99",
                       desc="How a rooftop confetti launcher hit 84.17%.",
                       image="assets/hero.webp", width="1200", height="630",
                       canonical=url))
    assert r["by_law"] == {"og_canonical_oversized": 1}
    f = r["findings"][0]
    assert len(f["stat"]) == 61
    assert f["stat"].startswith("https://example.com/")
    assert f["stat"].endswith("\u2026")


# P13 -------------------------------------------------------------------------
def test_p13_a1_thin_card_advisory_rc_neutral():
    r = AT.check(_card(title="Card", desc="Short.",
                       image="assets/hero.webp", width="1200", height="630",
                       canonical="https://example.com/case-studies/99"))
    assert r["rc"] == 0
    assert r["findings"] == []
    assert r["by_code"] == {"og_card_thin": 1}
    a = r["advisories"][0]
    assert a["line"] == 6
    assert a["stat"] == ""


# P14 -------------------------------------------------------------------------
def test_p14_a1_not_fired_on_healthy_card():
    r = AT.check(CLEAN)
    assert r["advisories"] == []
    assert r["by_code"] == {}


# P15 -------------------------------------------------------------------------
def test_p15_all_missing_card():
    r = AT.check(_card())
    assert r["rc"] == 1
    assert r["by_law"] == {"og_title_missing": 1,
                           "og_description_missing": 1,
                           "og_image_missing": 1,
                           "og_canonical_missing": 1}
    assert len(r["findings"]) == 4
    assert {f["line"] for f in r["findings"]} == {3}
    assert r["census"] == {"og_title_present": 0, "og_title_len": 0,
                           "og_description_present": 0,
                           "og_description_len": 0,
                           "og_image_present": 0, "og_image_dims_present": 0,
                           "canonical_present": 0, "canonical_len": 0}


# P16 -------------------------------------------------------------------------
def test_p16_fixture_end_to_end():
    r = AT.check(FIXTURE.read_text(encoding="utf-8"))
    assert r["rc"] == 1
    assert r["by_law"] == {"og_title_oversized": 1,
                           "og_image_dims_missing": 1,
                           "og_canonical_not_https": 1}
    assert r["census"] == {"og_title_present": 1, "og_title_len": 74,
                           "og_description_present": 1,
                           "og_description_len": 91,
                           "og_image_present": 1, "og_image_dims_present": 0,
                           "canonical_present": 1, "canonical_len": 34}
    triples = {(f["law"], f["line"], f["stat"]) for f in r["findings"]}
    assert triples == {
        ("og_title_oversized", 6,
         "Case Study 99 — Rooftop Confetti Launcher Telemetry and Wind "
         "Tunnel Report"),
        ("og_image_dims_missing", 8, "assets/og-card.webp"),
        ("og_canonical_not_https", 9, "http://example.com/case-studies/99"),
    }
    assert r["advisories"] == []


# P17 -------------------------------------------------------------------------
def test_p17_main_rc2_json_shape_and_render_md(tmp_path, capsys):
    rc = AT.main([str(tmp_path / "nope.html")])
    assert rc == 2
    assert "check_og_card" in capsys.readouterr().err

    rc = AT.main([str(FIXTURE), "--json", "--quiet"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert set(payload) == {"schema", "census", "findings",
                            "advisories", "by_law", "by_code", "rc"}
    assert payload["schema"] == "l3-portfolio/og-card/v1"

    md = AT.render_md(payload, "check_og_card_example.html")
    assert "Verdict: 3 finding(s), 0 advisory(ies) - rc 1" in md
    assert "og_title_len=74" in md