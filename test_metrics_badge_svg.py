"""Wave-269 behavior tests for tools/metrics_badge_svg.py
(l3-portfolio/ai-eval-portfolio).

Convention per w294/w299/w301: root-level test file, importlib unique-spec,
tmp_path fixtures only, no live-census pin (anti-busywork gate).
Laws pinned: schema law (label/value/variant/note validation, rc 1);
empty law (rc 2 + placeholder badge); accessibility law (root <title> +
<desc> first two children, role="img", aria-label, --title override law,
per-badge <title> "LABEL: VALUE"); note law (note only inside per-badge
<title>); obsidian palette law (exact hexes); contrast law (WCAG ratio of
every variant text color vs panel >= 4.5, ratios in --json); crisp law
(integer coords, shape-rendering="crispEdges", fixed 44px badge height,
8px margin, 10px gap); width law (monotone in text length, deterministic
heuristic); number law (%g formatting); determinism (byte-identical);
rc law; --json payload; integration: output passes
scripts/check_svg_contrast.py (viewBox + title + desc + AA contrast).
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "metrics_badge_svg", HERE / "tools" / "metrics_badge_svg.py")
mb = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mb)

FIXTURE = {"title": "Eval results", "badges": [
    {"label": "Judge agreement", "value": "+18.4 pts", "variant": "ok",
     "note": "calibrated judge vs golden labels"},
    {"label": "Golden set", "value": 1240, "variant": "accent"},
    {"label": "p95 latency", "value": "412 ms", "variant": "warn"},
    {"label": "Cost delta", "value": -63, "variant": "neutral"},
]}


def _write(tmp_path, doc=FIXTURE, name="metrics.json"):
    p = tmp_path / name
    p.write_text(json.dumps(doc), encoding="utf-8")
    return str(p)


def _svg(tmp_path, *extra, doc=FIXTURE):
    out = tmp_path / "out.svg"
    rc = mb.main([_write(tmp_path, doc), "--out", str(out), *extra])
    return rc, out.read_text(encoding="utf-8")


# --- L1: rc 0, parseable, root accessibility ------------------------------

def test_l1_rc0_root_accessibility_and_order(tmp_path):
    rc, svg = _svg(tmp_path)
    assert rc == 0
    root = ET.fromstring(svg)
    assert root.tag == "{http://www.w3.org/2000/svg}svg"
    assert root.get("role") == "img"
    assert root.get("aria-label") == "Eval results"
    children = list(root)
    # <title> and <desc> must be the first two children (check_svg_contrast A2/A3)
    assert children[0].tag == "{http://www.w3.org/2000/svg}title"
    assert children[1].tag == "{http://www.w3.org/2000/svg}desc"
    assert children[0].text == "Eval results"
    assert "4 metric badges" in (children[1].text or "")
    # badge groups in input order
    groups = [c for c in children if c.tag.endswith("}g")]
    assert len(groups) == 4
    titles = [g.find("{http://www.w3.org/2000/svg}title").text for g in groups]
    assert titles[0].startswith("Judge agreement: +18.4 pts")
    assert titles[3] == "Cost delta: -63"


def test_l1b_title_override_law(tmp_path):
    rc, svg = _svg(tmp_path, "--title", "Custom headline")
    assert rc == 0
    root = ET.fromstring(svg)
    assert root.get("aria-label") == "Custom headline"
    assert list(root)[0].text == "Custom headline"


# --- L2: escaping + note law -----------------------------------------------

def test_l2_escaping_and_note_law(tmp_path):
    doc = {"badges": [{"label": 'A & B <"x">', "value": "50% & 50%",
                       "variant": "ok", "note": "note with <angle> & 'quote'"}]}
    rc, svg = _svg(tmp_path, doc=doc)
    assert rc == 0
    root = ET.fromstring(svg)  # parses => well-formed escaped XML
    texts = [t.text for t in root.iter() if t.tag.endswith("}text")]
    assert 'A & B <"x">' in texts
    assert "50% & 50%" in texts
    # note law: note text NEVER painted, only inside the per-badge <title>
    assert not any("note with" in (t or "") for t in texts)
    badge_title = next(t for g in root.iter() if g.tag.endswith("}g")
                       for t in g.iter() if t.tag.endswith("}title")).text
    assert "note with <angle> & 'quote'" in badge_title
    assert badge_title.startswith('A & B <"x">: 50% & 50%')


# --- L3: obsidian palette + contrast law ------------------------------------

def test_l3_palette_hexes_and_contrast_ratio(tmp_path):
    rc, svg = _svg(tmp_path)
    assert rc == 0
    for hexed in ("#07090e", "#0e131c", "#263042", "#b9c5d8",
                  "#3ee0a8", "#3ad6f2", "#f7b955", "#eef2f8"):
        assert hexed in svg, "palette color %s missing" % hexed
    # every painted text color vs the badge panel passes SC 1.4.3 AA
    for variant, color in mb.VALUE_COLORS.items():
        ratio = mb.wcag_ratio(color, mb.PANEL)
        assert ratio >= 4.5, "%s contrast %.2f < 4.5" % (variant, ratio)
    assert mb.wcag_ratio(mb.LABEL_FG, mb.PANEL) >= 4.5
    # known-value sanity: white on near-black is ~19:1
    assert mb.wcag_ratio("#ffffff", "#000000") == pytest.approx(21.0, abs=0.01)


# --- L4: crisp geometry law -------------------------------------------------

def test_l4_crisp_integer_geometry_and_layout(tmp_path):
    rc, svg = _svg(tmp_path)
    assert rc == 0
    assert svg.count('shape-rendering="crispEdges"') == 4
    # every coordinate-ish attribute is an integer
    for attr in re.findall(r'\b(?:x|y|width|height)="([^"]+)"', svg):
        assert re.fullmatch(r"-?\d+", attr), "non-integer coord %r" % attr
    for attr in re.findall(r'translate\(([^)]*)\)', svg):
        a, b = attr.split(",")
        assert re.fullmatch(r"-?\d+", a) and re.fullmatch(r"-?\d+", b)
    root = ET.fromstring(svg)
    vb = [int(v) for v in root.get("viewBox").split()]
    assert vb[2] == int(root.get("width")) and vb[3] == int(root.get("height"))
    assert vb[3] == mb.BADGE_H + 2 * mb.MARGIN  # fixed 44px badge height
    # layout law: badge i starts at MARGIN + sum(prev widths + GAP);
    # gap between consecutive badges is exactly GAP
    xs = [int(m) for m in re.findall(r'translate\((\d+),', svg)]
    widths = [int(m) for m in re.findall(
        r'<rect x="0" y="0" width="(\d+)" height="\d+" rx="9"', svg)]
    assert xs[0] == mb.MARGIN
    for i in range(1, len(xs)):
        assert xs[i] - (xs[i - 1] + widths[i - 1]) == mb.GAP
    total = mb.MARGIN + sum(widths) + mb.GAP * (len(widths) - 1) + mb.MARGIN
    assert vb[2] == total


# --- L5: width law -----------------------------------------------------------

def test_l5_width_monotone_in_text_length(tmp_path):
    doc = {"badges": [
        {"label": "short", "value": "1", "variant": "neutral"},
        {"label": "a much longer label here", "value": "1",
         "variant": "neutral"},
    ]}
    rc, svg = _svg(tmp_path, doc=doc)
    assert rc == 0
    widths = [int(m) for m in re.findall(
        r'<rect x="0" y="0" width="(\d+)" height="\d+" rx="9"', svg)]
    assert widths[0] < widths[1]          # monotone in longest string
    assert widths[0] >= mb.MIN_BADGE_W    # floor
    assert widths[0] == mb.badge_width(doc["badges"][0])
    # heuristic is deterministic and character-proportional
    assert mb.text_width("aaaa", 10) == mb.text_width("aaaa", 10)
    assert mb.text_width("aaaaaaaaaa", 10) > mb.text_width("aa", 10)


# --- L6: empty law + rc law ---------------------------------------------------

def test_l6_empty_law_rc2_placeholder(tmp_path):
    rc, svg = _svg(tmp_path, doc={"badges": []})
    assert rc == 2
    root = ET.fromstring(svg)
    assert list(root)[0].text == "Metric badges: 0"
    assert "No metric badges provided" in list(root)[1].text
    texts = [t.text for t in root.iter() if t.tag.endswith("}text")]
    assert "no metrics" in texts and "\u2014" in texts


def test_l6b_missing_badges_key_defaults_empty_rc2(tmp_path):
    rc, svg = _svg(tmp_path, doc={"title": "T"})
    assert rc == 2
    ET.fromstring(svg)


# --- L7: validation laws (rc 1) ----------------------------------------------

@pytest.mark.parametrize("bad_badge", [
    {"value": "1"},                                   # missing label
    {"label": "   ", "value": "1"},                   # blank label
    {"label": "L", "value": True},                    # bool rejected
    {"label": "L", "value": "1", "variant": "gold"},  # bad variant
    {"label": "L", "value": "1", "note": 7},          # bad note type
    "not-an-object",                                  # non-object badge
])
def test_l7_badge_validation_rc1(tmp_path, bad_badge):
    rc = mb.main([_write(tmp_path, doc={"badges": [bad_badge]})])
    assert rc == 1


def test_l7b_top_level_and_io_laws(tmp_path):
    p = tmp_path / "list.json"
    p.write_text("[]", encoding="utf-8")
    assert mb.main([str(p)]) == 1                     # top level not object
    assert mb.main([str(tmp_path / "missing.json")]) == 1  # IO error
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert mb.main([str(bad)]) == 1                   # JSONDecodeError
    badt = tmp_path / "badtitle.json"
    badt.write_text(json.dumps({"title": 5, "badges": []}), encoding="utf-8")
    assert mb.main([str(badt)]) == 1                  # non-string title


# --- L8: number law + determinism + --json ------------------------------------

def test_l8_number_law_g_formatting(tmp_path):
    doc = {"badges": [
        {"label": "int", "value": 412},
        {"label": "float", "value": 18.4},
        {"label": "neg", "value": -63},
    ]}
    rc, svg = _svg(tmp_path, doc=doc)
    assert rc == 0
    root = ET.fromstring(svg)
    texts = [t.text for t in root.iter() if t.tag.endswith("}text")]
    assert "412" in texts and "18.4" in texts and "-63" in texts
    assert mb.format_value(412) == "412"
    assert mb.format_value(18.4) == "18.4"


def test_l8b_determinism_and_out_identity(tmp_path):
    rc1, svg1 = _svg(tmp_path)
    rc2, svg2 = _svg(tmp_path)
    assert rc1 == rc2 == 0 and svg1 == svg2          # byte-identical
    out = tmp_path / "stdout.svg"
    assert mb.main([_write(tmp_path), "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == svg1   # --out == stdout dump


def test_l8c_json_payload(tmp_path):
    p = _write(tmp_path)
    assert mb.main([p, "--json"]) == 0
    # payload laws verified directly (no stdout capture needed)
    doc = mb.load_badges(p)
    payload = mb.json_payload(p, doc, None)
    assert payload["count"] == 4 and payload["title"] == "Eval results"
    assert [b["label"] for b in payload["badges"]] == [
        "Judge agreement", "Golden set", "p95 latency", "Cost delta"]
    assert all(r >= 4.5 for r in payload["contrast"].values())
    assert set(payload["contrast"]) == {"ok", "accent", "warn", "neutral"}
    assert payload["height"] == 60


# --- L9: integration — output passes scripts/check_svg_contrast.py ------------

def test_l9_check_svg_contrast_integration(tmp_path):
    rc, svg = _svg(tmp_path)
    assert rc == 0
    d = tmp_path / "svgs"
    d.mkdir()
    (d / "badge.svg").write_text(svg, encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(HERE / "scripts" / "check_svg_contrast.py"),
         "--root", str(d), "--json"],
        capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    report = json.loads(proc.stdout)
    assert report["summary"]["violations"] == 0, report
