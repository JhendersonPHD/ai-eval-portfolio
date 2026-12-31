"""W359 — test suite for tools/check_color_contrast.py (color-contrast CSS
token auditor, schema l3-portfolio/color-contrast/v1). 16 pins P1-P16.
Loader name: check_color_contrast_w359 (unique basename/module discipline)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "check_color_contrast.py"
EXAMPLE = HERE / "tools" / "check_color_contrast_example.css"


def _load():
    spec = importlib.util.spec_from_file_location("check_color_contrast_w359", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["check_color_contrast_w359"] = mod
    spec.loader.exec_module(mod)
    return mod


CC = _load()

FIXTURE = EXAMPLE.read_text(encoding="utf-8")


def line_of(txt: str, needle: str) -> int:
    return 1 + txt[:txt.index(needle)].count("\n")


def anchor_of(txt: str, selector: str, prop_needle: str) -> int:
    """Line of prop_needle inside the `selector { ... }` block."""
    i = txt.index(selector + " {")
    j = txt.index(prop_needle, i)
    return 1 + txt[:j].count("\n")


@pytest.fixture(scope="module")
def result():
    return CC.check(FIXTURE)


def by_law(result, law):
    return [f for f in result["findings"] if f["law"] == law]


def by_code(result, code):
    return [a for a in result["advisories"] if a["law"] == code]


# --- fixture census + laws -------------------------------------------------

def test_p1_schema_and_rc(result):
    assert result["schema"] == "l3-portfolio/color-contrast/v1"
    assert result["rc"] == 1


def test_p2_fixture_census(result):
    assert result["census"] == {
        "tokens_seen": 6,
        "pairs_seen": 4,
        "pairs_computed": 3,
        "aa_pass": 2,
        "aaa_pass": 1,
    }


def test_p3_fixture_law_counts(result):
    assert len(result["findings"]) == 3
    assert result["by_law"] == {
        "pair_below_aa": 1,
        "pair_below_aaa": 1,
        "pair_undefined_var": 1,
    }
    assert len(result["advisories"]) == 1
    assert result["by_code"] == {"pair_passes_aaa": 1}


def test_p4_c1_below_aa_anchors_footer(result):
    fs = by_law(result, "pair_below_aa")
    assert len(fs) == 1
    assert fs[0]["line"] == anchor_of(FIXTURE, ".footer", "background-color:")
    assert ".footer" in fs[0]["detail"]
    assert "3.91:1" in fs[0]["detail"]


def test_p5_c2_below_aaa_anchors_card(result):
    fs = by_law(result, "pair_below_aaa")
    assert len(fs) == 1
    assert fs[0]["line"] == anchor_of(FIXTURE, ".card", "background-color:")
    assert ".card" in fs[0]["detail"]
    assert "6.86:1" in fs[0]["detail"]


def test_p6_c3_undefined_var_anchors_badge_fg(result):
    fs = by_law(result, "pair_undefined_var")
    assert len(fs) == 1
    assert fs[0]["line"] == anchor_of(FIXTURE, ".badge", "color: var")
    assert ".badge" in fs[0]["detail"]
    assert "--fg-ghost" in fs[0]["detail"]


def test_p7_a1_advisory_anchors_page(result):
    advs = by_code(result, "pair_passes_aaa")
    assert len(advs) == 1
    assert advs[0]["line"] == anchor_of(FIXTURE, ".page", "background-color:")
    assert ".page" in advs[0]["detail"]
    assert "16.02:1" in advs[0]["detail"]


def test_p8_forground_only_block_skipped(result):
    assert result["census"]["pairs_seen"] == 4  # .hero excluded
    text = json.dumps(result)
    assert ".hero" not in text


# --- formula units ----------------------------------------------------------

def test_p9_white_on_black_is_21():
    assert CC.contrast_ratio((255, 255, 255), (0, 0, 0)) == pytest.approx(21.0)
    assert CC.luminance((255, 255, 255)) == pytest.approx(1.0)
    assert CC.luminance((0, 0, 0)) == pytest.approx(0.0)


def test_p10_same_color_is_1():
    assert CC.contrast_ratio((12, 34, 56), (12, 34, 56)) == pytest.approx(1.0)


def test_p11_hex3_expansion():
    assert CC.hex_to_rgb("#fff") == (255, 255, 255)
    assert CC.hex_to_rgb("#ffffff") == (255, 255, 255)
    assert CC.hex_to_rgb("#abc8") == (170, 187, 204)  # 4-digit: alpha ignored


def test_p12_hex8_alpha_ignored():
    assert CC.hex_to_rgb("#e6edf380") == CC.hex_to_rgb("#e6edf3")


def test_p13_var_chain_and_cycle_guard():
    chain = (":root {\n  --x: var(--y);\n  --y: #ffffff;\n}\n"
             ".ch { color: var(--x); background-color: #000000; }\n")
    r = CC.check(chain)
    assert r["rc"] == 0
    assert r["census"]["pairs_computed"] == 1
    assert by_code(r, "pair_passes_aaa")  # 21:1 chain-resolved

    cycle = (":root {\n  --a: var(--b);\n  --b: var(--a);\n}\n"
             ".lp { color: var(--a); background-color: #000; }\n")
    r2 = CC.check(cycle)
    assert r2["rc"] == 1
    fs = by_law(r2, "pair_undefined_var")
    assert len(fs) == 1
    assert "--a" in fs[0]["detail"]
    assert "cycle" in fs[0]["detail"]


# --- CLI surface -------------------------------------------------------------

def test_p14_rc_semantics(tmp_path):
    clean = tmp_path / "clean.css"
    clean.write_text(
        ":root { --f: #fff; --b: #000; }\n"
        ".ok { color: var(--f); background-color: var(--b); }\n",
        encoding="utf-8")
    assert CC.main([str(clean), "--json", "--quiet"]) == 0
    assert CC.main([str(EXAMPLE), "--json", "--quiet"]) == 1
    assert CC.main([str(tmp_path / "missing.css"), "--json", "--quiet"]) == 2


def test_p15_json_stdout_keys(result, capsys):
    assert CC.main([str(EXAMPLE), "--json", "--quiet"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert set(out) >= {"schema", "census", "findings", "advisories",
                        "by_law", "by_code", "rc"}
    assert out == result


def test_p16_render_md(result):
    md = CC.render_md(result, "check_color_contrast_example.css")
    assert md.startswith("# Color contrast audit")
    assert "## Findings (laws)" in md
    assert "## Advisories (rc-neutral)" in md
    assert "tokens_seen=6" in md
    assert "Verdict: 3 finding(s), 1 advisory(ies) - rc 1" in md