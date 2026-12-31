"""Wave W2755 — theme contrast matrix SVG CLI: law + mutant pins.

The CLI reads a synthetic theme palette (named hex colours) and renders the
WCAG 2.2 contrast-RATIO MATRIX (fg x bg, every ordered pair) as an
accessible dark-theme SVG with per-cell ratio text and AA / AAA /
LARGE-AA / NONE badge chips, plus a results.json envelope.

These pins fence: the luminance maths against published reference ratios,
the unrounded-threshold law (4.4999 fails AA, 4.5 passes), the badge
boundary law, the SYMMETRY law (ratio(a,b) == ratio(b,a)), the parse law
(3- and 6-digit hex accept; alpha / names / bad lengths are violations,
fail-closed), the duplicate-name FIRST-wins law, the SELF-CONTRAST law
(the dark panel and its text pass AA themselves), the DIRECT-LABEL law
(every cell prints its ratio), the BADGE law (one literal chip per cell),
the ZERO-EXTERNAL law (http only inside the xmlns URI), the accessibility
law (role=img, aria-label, title, desc, per-cell tooltips), the rc law
(0 clean / 2 violations / 1 IO-CLI), the determinism law (byte-identical
re-render), and the results envelope shape.

Offline and deterministic: stdlib only, no network, no browser, tiny fixtures.
"""

from __future__ import annotations

import importlib.util
import json
import xml.etree.ElementTree as ET
from pathlib import Path

_REPO = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "theme_contrast_matrix_pins_mod",
    _REPO / "tools" / "theme_contrast_matrix_svg.py")
assert _SPEC is not None and _SPEC.loader is not None
MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(MOD)

EXAMPLE = _REPO / "tools" / "theme_contrast_matrix_example.json"


def _run(tmp: Path, doc, *extra) -> tuple[int, str, dict]:
    inp = tmp / "in.json"
    inp.write_text(json.dumps(doc), encoding="utf-8")
    svg_out = tmp / "out.svg"
    json_out = tmp / "out.json"
    rc = MOD.main(["--input", str(inp), "--out-svg", str(svg_out),
                   "--out-json", str(json_out), *extra])
    results = json.loads(json_out.read_text()) if json_out.exists() else {}
    return rc, svg_out.read_text() if svg_out.exists() else "", results


PALETTE = {"title": "T", "colors": [
    {"name": "bg", "hex": "#0d1b2a"},
    {"name": "fg", "hex": "#e6edf3"},
    {"name": "mid", "hex": "#8fa3b8"},
]}


# ---------------------------------------------------------------- P1 maths

def test_p1_luminance_reference_ratios():
    """Published WCAG reference ratios, exact to 2 decimals."""
    assert MOD.contrast_ratio((0, 0, 0), (255, 255, 255)) == MOD.contrast_ratio(
        (255, 255, 255), (0, 0, 0))
    r = MOD.contrast_ratio((0, 0, 0), (255, 255, 255))
    assert abs(r - 21.0) < 1e-9
    # #767676 on white is the canonical 4.54:1 AA-boundary pair.
    assert abs(MOD.contrast_ratio((0x76,) * 3, (255, 255, 255)) - 4.54) < 0.005
    assert MOD.relative_luminance((0, 0, 0)) == 0.0
    assert abs(MOD.relative_luminance((255, 255, 255)) - 1.0) < 1e-9


def test_p2_unrounded_threshold_law():
    """SC 1.4.3: thresholds judge the UNROUNDED ratio."""
    # 4.4999 must fail AA; 4.5 must pass; 6.999 fails AAA; 7.0 passes.
    assert MOD.badge_for(4.4999) == "LARGE-AA"
    assert MOD.badge_for(4.5) == "AA"
    assert MOD.badge_for(6.9999) == "AA"
    assert MOD.badge_for(7.0) == "AAA"
    assert MOD.badge_for(2.9999) == "NONE"
    assert MOD.badge_for(3.0) == "LARGE-AA"


def test_p3_symmetry_law():
    """ratio(a, b) == ratio(b, a) for every ordered pair of the example."""
    doc = json.loads(EXAMPLE.read_text())
    colors, violations = MOD.load_palette(doc)
    assert not violations
    for a in colors:
        for b in colors:
            assert MOD.contrast_ratio(a["rgb"], b["rgb"]) == \
                MOD.contrast_ratio(b["rgb"], a["rgb"])


# ---------------------------------------------------------------- P4 parse

def test_p4_hex_parse_accept_law():
    assert MOD.parse_hex("#0d1b2a") == (13, 27, 42)
    assert MOD.parse_hex("#ABC") == (170, 187, 204)   # 3-digit expand
    assert MOD.parse_hex("#abcdef") == (171, 205, 239)


def test_p5_hex_parse_reject_law():
    assert MOD.parse_hex("0d1b2a") is None          # no hash
    assert MOD.parse_hex("#0d1b") is None           # 4-digit
    assert MOD.parse_hex("#0d1b2a3f") is None       # alpha channel
    assert MOD.parse_hex("red") is None             # named colour
    assert MOD.parse_hex("") is None
    assert MOD.parse_hex(None) is None


# ------------------------------------------------------------- P6 palette

def test_p6_load_palette_first_appearance_and_duplicates():
    doc = {"colors": [
        {"name": "a", "hex": "#ffffff"},
        {"name": "a", "hex": "#000000"},   # duplicate: FIRST wins
        {"name": "b", "hex": "#zzz"},      # bad hex
        {"name": "", "hex": "#ffffff"},    # bad name
        "not-an-object",
    ]}
    colors, violations = MOD.load_palette(doc)
    assert [c["name"] for c in colors] == ["a"]
    assert colors[0]["hex"] == "#ffffff"
    kinds = sorted(v["kind"] for v in violations)
    assert kinds == ["bad_hex", "bad_name", "bad_record", "duplicate_name"]


def test_p7_bad_document_and_empty_colors():
    colors, violations = MOD.load_palette({"colors": []})
    assert not colors and violations[0]["kind"] == "bad_colors"
    colors, violations = MOD.load_palette(["list-not-object"])
    assert not colors and violations[0]["kind"] == "bad_document"
    colors, violations = MOD.load_palette({"colors": [{"name": "x"}]})
    assert not colors and violations[0]["kind"] == "bad_hex"


# ---------------------------------------------------------------- P8 rc law

def test_p8_rc_law(tmp_path):
    # clean render -> 0
    rc, _, _ = _run(tmp_path, PALETTE)
    assert rc == 0
    # a violation inside an otherwise-renderable palette -> 2, SVG still written
    doc = {"colors": [{"name": "bg", "hex": "#0d1b2a"},
                      {"name": "fg", "hex": "oops"}]}
    rc, svg, res = _run(tmp_path, doc)
    assert rc == 2 and svg and res is not None
    # missing input -> 1
    assert MOD.main(["--input", str(tmp_path / "nope.json"),
                     "--out-svg", str(tmp_path / "o.svg")]) == 1
    # malformed JSON -> 1
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert MOD.main(["--input", str(bad),
                     "--out-svg", str(tmp_path / "o.svg")]) == 1


# ---------------------------------------------------------------- P9 SVG laws

def _parse(svg: str) -> ET.Element:
    return ET.fromstring(svg)


def test_p9_accessibility_laws(tmp_path):
    _, svg, _ = _run(tmp_path, PALETTE)
    root = _parse(svg)
    ns = "{http://www.w3.org/2000/svg}"
    assert root.tag == f"{ns}svg"
    assert root.get("role") == "img"
    label = root.get("aria-label") or ""
    assert label and "matrix" in label
    titles = root.findall(f"{ns}title")
    descs = root.findall(f"{ns}desc")
    assert titles and titles[0].text and descs and len(descs[0].text or "") > 40
    # per-cell tooltips: 3x3 = 9 cell <title>s beyond the chart title
    cell_titles = [t for t in root.iter(f"{ns}title")
                   if t.text and "on" in t.text and ":1" in t.text]
    assert len(cell_titles) == 9


def test_p10_direct_label_and_badge_laws(tmp_path):
    _, svg, res = _run(tmp_path, PALETTE)
    root = _parse(svg)
    ns = "{http://www.w3.org/2000/svg}"
    texts = [t.text or "" for t in root.iter(f"{ns}text")]
    # Every cell's ratio appears as literal text (direct-label law).
    for row in res["matrix"]:
        for cell in row:
            assert f"{cell['ratio']:.2f}:1" in texts
    # Badge law: every cell carries exactly one literal badge chip whose
    # text equals the envelope's badge for that cell (BADGE law: the chip
    # is literal text, never colour-only; a 3x3 need not show all four).
    badges = {"AAA", "AA", "LARGE-AA", "NONE"}
    chip_texts = [t.strip() for t in texts if t.strip() in badges]
    assert len(chip_texts) == 9
    expected = sorted(c["badge"] for row in res["matrix"] for c in row)
    assert sorted(chip_texts) == expected


def test_p11_zero_external_law(tmp_path):
    _, svg, _ = _run(tmp_path, PALETTE)
    # http appears ONLY inside the xmlns namespace URI.
    stripped = svg.replace('xmlns="http://www.w3.org/2000/svg"', "")
    assert "http://" not in stripped and "https://" not in stripped


def test_p12_self_contrast_law(tmp_path):
    """The dark panel and its text must pass AA themselves."""
    rc, _, res = _run(tmp_path, PALETTE)
    assert rc == 0
    sc = res["self_contrast"]
    assert sc["ratio"] >= 4.5 and sc["badge"] in ("AA", "AAA")


# ---------------------------------------------------------------- P13 envelope

def test_p13_results_envelope_shape(tmp_path):
    _, _, res = _run(tmp_path, PALETTE)
    assert res["schema"] == "l3-portfolio/theme-contrast-results/v1"
    assert [c["name"] for c in res["colors"]] == ["bg", "fg", "mid"]
    assert len(res["matrix"]) == 3 and all(len(r) == 3 for r in res["matrix"])
    # Diagonal law: fg == bg -> 1.0, NONE.
    assert res["matrix"][0][0]["ratio"] == 1.0
    assert res["matrix"][0][0]["badge"] == "NONE"
    total = sum(res["badge_counts"].values())
    assert total == 9
    # Envelope is pure JSON (no tuples / sets leaked).
    assert json.loads(json.dumps(res)) == res


# ---------------------------------------------------------------- P14 determinism

def test_p14_determinism_law(tmp_path):
    """Same input -> byte-identical artefacts (no clock, order preserved)."""
    doc = json.loads(EXAMPLE.read_text())
    rc1, svg1, res1 = _run(tmp_path, doc)
    svg2_path = tmp_path / "again.svg"
    json2_path = tmp_path / "again.json"
    inp = tmp_path / "in.json"
    inp.write_text(json.dumps(doc), encoding="utf-8")
    rc2 = MOD.main(["--input", str(inp), "--out-svg", str(svg2_path),
                    "--out-json", str(json2_path)])
    assert rc1 == rc2 == 0
    assert svg1 == svg2_path.read_text()
    assert res1 == json.loads(json2_path.read_text())


def test_p15_example_dogfood(tmp_path):
    """The committed example renders clean and passes its own laws."""
    doc = json.loads(EXAMPLE.read_text())
    rc, _svg, res = _run(tmp_path, doc)
    assert rc == 0
    assert res["violations"] == []
    assert len(res["colors"]) == 9
    assert res["title"].startswith("Portfolio dark theme")
    # fg (#e6edf3) on bg (#0d1b2a) is the headline pair: AAA.
    names = [c["name"] for c in res["colors"]]
    i = names.index("fg")
    j = names.index("bg")
    assert res["matrix"][i][j]["badge"] == "AAA"