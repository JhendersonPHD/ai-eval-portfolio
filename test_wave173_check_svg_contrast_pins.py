"""Wave 173 (2026-12-21): `scripts/check_svg_contrast.py` law + mutant pins.

The CLI judges every portfolio SVG on four accessibility laws:

  A1 viewBox present and parsable; A2 non-empty <title>; A3 non-empty <desc>;
  A4 foreground/background WCAG contrast (text 4.5:1 AA, shape fills 3.0:1
  under --all-fills, AAA 7.0:1 advisory), with the background resolved as
  covering rect -> root style -> #ffffff.

These pins fence the luminance maths against published reference ratios, the
color parser's accept/skip law, each A-law violation mutant, the
covering-rect background detection, the gradient SKIP-vs-violation split, the
exit-code law (0 clean / 2 violations / 1 usage-IO-malformed), JSON output,
the read-only law, the --all-fills threshold split, and the live-corpus
invariant (every shipped site SVG parses and declares a viewBox).

Offline and deterministic: stdlib only, no network, no browser, tiny fixtures.
"""

from __future__ import annotations

import importlib.util
import json
import xml.etree.ElementTree as ET
from pathlib import Path

_REPO = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "check_svg_contrast_pins_mod", _REPO / "scripts" / "check_svg_contrast.py")
MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(MOD)

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)


def _svg(viewbox='viewBox="0 0 100 40"', title="<title>Chart</title>",
         desc="<desc>A chart.</desc>",
         bg='<rect x="0" y="0" width="100" height="40" fill="#ffffff"/>',
         text='<text x="10" y="25" fill="#111111">value</text>',
         extra=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" {viewbox}>'
            f"{title}{desc}{bg}{text}{extra}</svg>")


def _run(tmp, *args):
    return MOD.main(["--root", str(tmp), *args])


def test_t1_contrast_formula_reference_ratios() -> None:
    assert abs(MOD.contrast_ratio(WHITE, BLACK) - 21.0) < 1e-9
    assert abs(MOD.contrast_ratio(WHITE, WHITE) - 1.0) < 1e-9
    # #767676 on white is the canonical WCAG AA boundary colour (>= 4.5).
    assert MOD.contrast_ratio((0x76, 0x76, 0x76), WHITE) >= 4.5
    # one step darker fails: #777777 on white ~ 4.48 < 4.5.
    assert MOD.contrast_ratio((0x77, 0x77, 0x77), WHITE) < 4.5
    # luminance order: white > mid gray > black.
    assert MOD.rel_luminance(WHITE) > MOD.rel_luminance((128, 128, 128)) > MOD.rel_luminance(BLACK)


def test_t2_parse_color_accept_and_skip_law() -> None:
    assert MOD.parse_color("#fff") == (255, 255, 255)
    assert MOD.parse_color("#FFFFFF") == WHITE
    assert MOD.parse_color("rgb(1, 2, 3)") == (1, 2, 3)
    assert MOD.parse_color("black") == BLACK
    assert MOD.parse_color("white") == WHITE
    assert MOD.parse_color("rgba(1, 2, 3, 0.5)") is None   # translucent -> skip
    assert MOD.parse_color("url(#grad)") is None
    assert MOD.parse_color("none") is None
    assert MOD.parse_color(None) is None
    assert MOD.parse_color("not-a-color") is None
    assert MOD.parse_color("#12345") is None


def test_t3_clean_svg_passes(tmp_path: Path) -> None:
    (tmp_path / "good.svg").write_text(_svg(), encoding="utf-8")
    assert _run(tmp_path) == 0
    res = MOD.check_svg(tmp_path / "good.svg")
    assert res["verdict"] == "PASS"
    assert res["title"] == "Chart" and res["desc"] == "A chart."
    assert res["viewBox"] == [0.0, 0.0, 100.0, 40.0]
    assert res["background"]["source"] == "covering-rect"


def test_t4_each_missing_part_is_a_violation(tmp_path: Path) -> None:
    for name, kw, law in (("no-title.svg", {"title": ""}, "A2"),
                          ("no-desc.svg", {"desc": ""}, "A3"),
                          ("no-viewbox.svg", {"viewbox": ""}, "A1")):
        (tmp_path / name).write_text(_svg(**kw), encoding="utf-8")
        res = MOD.check_svg(tmp_path / name)
        assert res["verdict"] == "FAIL", name
        assert any(v.startswith(law) for v in res["violations"]), (name, res["violations"])
    assert _run(tmp_path) == 2


def test_t5_low_contrast_text_fails_at_aa(tmp_path: Path) -> None:
    (tmp_path / "low.svg").write_text(
        _svg(text='<text x="10" y="25" fill="#777777">value</text>'), encoding="utf-8")
    res = MOD.check_svg(tmp_path / "low.svg")
    c = res["contrasts"][0]
    assert c["ratio"] < 4.5 and c["grade"] == "below-AA" and c["verdict"] == "FAIL"
    assert _run(tmp_path) == 2


def test_t6_covering_rect_background_is_detected(tmp_path: Path) -> None:
    (tmp_path / "dark.svg").write_text(_svg(
        bg='<rect x="0" y="0" width="100" height="40" fill="#101418"/>',
        text='<text x="10" y="25" fill="#f5f5f5">value</text>'), encoding="utf-8")
    res = MOD.check_svg(tmp_path / "dark.svg")
    assert res["background"] == {"rgb": (0x10, 0x14, 0x18), "source": "covering-rect"}
    assert res["contrasts"][0]["verdict"] == "PASS"
    assert _run(tmp_path) == 0


def test_t7_non_solid_paint_is_skip_not_violation(tmp_path: Path) -> None:
    (tmp_path / "grad.svg").write_text(_svg(
        text='<text x="10" y="25" fill="url(#g)">value</text>',
        extra='<defs><linearGradient id="g"><stop stop-color="#111"/></linearGradient></defs>'),
        encoding="utf-8")
    res = MOD.check_svg(tmp_path / "grad.svg")
    assert res["verdict"] == "PASS"
    assert res["violations"] == []
    assert len(res["skipped"]) == 1 and res["skipped"][0]["reason"] == "non-solid paint"
    assert _run(tmp_path) == 0


def test_t8_json_output_schema(tmp_path: Path, capsys) -> None:
    (tmp_path / "good.svg").write_text(_svg(), encoding="utf-8")
    assert _run(tmp_path, "--json") == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc["schema"] == 1
    assert doc["summary"]["files"] == 1 and doc["summary"]["pass"] == 1
    assert doc["files"][0]["verdict"] == "PASS"


def test_t9_read_only_law(tmp_path: Path) -> None:
    (tmp_path / "good.svg").write_text(_svg(), encoding="utf-8")
    before = sorted(p.name for p in tmp_path.iterdir())
    _run(tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == before


def test_t10_all_fills_uses_non_text_threshold(tmp_path: Path) -> None:
    (tmp_path / "shape.svg").write_text(_svg(
        extra='<rect x="5" y="5" width="90" height="30" fill="#999999"/>'),
        encoding="utf-8")
    # default (text-only): the 2.85:1 shape is out of scope -> clean.
    assert MOD.check_svg(tmp_path / "shape.svg")["verdict"] == "PASS"
    assert _run(tmp_path) == 0
    # --all-fills: shape fills judged at 3.0:1 -> violation.
    res = MOD.check_svg(tmp_path / "shape.svg", all_fills=True)
    assert res["verdict"] == "FAIL"
    assert any(v.startswith("A4 rect") for v in res["violations"])
    assert _run(tmp_path, "--all-fills") == 2


def test_t11_malformed_svg_is_error_exit_1(tmp_path: Path) -> None:
    (tmp_path / "bad.svg").write_text("<svg><text></svg>", encoding="utf-8")
    assert MOD.check_svg(tmp_path / "bad.svg")["verdict"] == "ERROR"
    assert _run(tmp_path) == 1


def test_t12_live_corpus_viewBox_invariant() -> None:
    svgs = list(MOD.iter_svgs(_REPO / "site"))
    assert len(svgs) >= 14
    for p in svgs:
        root_el = ET.parse(p).getroot()
        assert MOD._viewbox(root_el) is not None, p



def test_t13_style_fill_is_judged_like_attribute_fill(tmp_path: Path) -> None:
    (tmp_path / "style-pass.svg").write_text(_svg(
        text='<text x="10" y="25" style="font-size: 10px; fill: #111111">v</text>'),
        encoding="utf-8")
    (tmp_path / "style-fail.svg").write_text(_svg(
        text='<text x="10" y="25" style="font-size: 10px; fill: #777777">v</text>'),
        encoding="utf-8")
    assert MOD.check_svg(tmp_path / "style-pass.svg")["verdict"] == "PASS"
    res = MOD.check_svg(tmp_path / "style-fail.svg")
    assert res["verdict"] == "FAIL"
    assert res["contrasts"][0]["fg"] == (0x77, 0x77, 0x77)
    assert _run(tmp_path) == 2


def test_t14_background_override_law(tmp_path: Path) -> None:
    # Dark-palette text fails the #ffffff fallback but passes the declared
    # dark panel background - the live charts' real situation.
    (tmp_path / "dark.svg").write_text(_svg(
        text='<text x="10" y="25" style="font-size: 10px; fill: #98a6bc">v</text>'),
        encoding="utf-8")
    p = tmp_path / "dark.svg"
    assert MOD.check_svg(p)["verdict"] == "FAIL"
    ok = MOD.check_svg(p, cli_bg=(0x14, 0x19, 0x22))
    assert ok["verdict"] == "PASS"
    assert ok["background"]["source"] == "cli-override"
    assert tuple(ok["background"]["rgb"]) == (0x14, 0x19, 0x22)