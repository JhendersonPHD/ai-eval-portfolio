"""Wave-274 behavior tests for tools/pipeline_architecture_svg.py.

Importlib unique-spec + tmp_path convention (w269/w272 precedent): the tool
is loaded by path, every fixture is a tmp_path JSON, and the shipped example
drift law compares a fresh CLI render against the committed
runs/pipeline-architecture/pipeline_architecture.svg bytes.

Pin map:
  L1  rc0 + root accessibility (role/aria-labelledby/title/desc first two)
      + default stage order law
  L1b --title override law
  L2  escaping law (raw &amp;/&lt; in source, exact round-trip via ET)
  L3  house dark palette law (exact hexes painted)
  L4  crisp integer geometry + canvas width/height law + viewBox identity
  L5  arrow law: exactly n-1 crisp connector lines + n-1 right-pointing heads
  L6  per-stage <g><title> law + painted labels/notes law
  L7  validation rc1 law (parametrized) + IO laws
  L8  determinism (byte-identical) + --out == stdout identity
  L9  --json payload law (schema/ids/size/sha256)
  L10 scripts/check_svg_contrast.py integration (0 violations)
  L11 shipped example renders + dogfood artifact drift law
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "pipeline_architecture_svg", HERE / "tools" / "pipeline_architecture_svg.py")
pa = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(pa)

NS = "{http://www.w3.org/2000/svg}"

FIXTURE = {"title": "AI eval pipeline", "subtitle": "offline + reproducible",
           "stages": [
               {"id": "ingest", "label": "Ingest", "note": "load datasets"},
               {"id": "eval", "label": "Eval", "note": "run harnesses"},
               {"id": "judge", "label": "Judge", "note": "calibrate"},
               {"id": "gate", "label": "Gate", "note": "quality gates"},
               {"id": "report", "label": "Report", "note": "publish"}]}

DOGFOOD = HERE / "runs" / "pipeline-architecture" / "pipeline_architecture.svg"


def _write(tmp_path, doc=FIXTURE, name="pa.json"):
    p = tmp_path / name
    p.write_text(json.dumps(doc), encoding="utf-8")
    return str(p)


def _svg(tmp_path, *extra, doc=FIXTURE, name="pa.json"):
    out = tmp_path / "out.svg"
    rc = pa.main([_write(tmp_path, doc, name), "--out", str(out), *extra])
    return rc, out.read_text(encoding="utf-8")


def _root(svg):
    return ET.fromstring(svg)


# --- L1: rc 0, root accessibility, default stage order ----------------------

def test_l1_rc0_root_accessibility_and_default_order(tmp_path):
    rc, svg = _svg(tmp_path)
    assert rc == 0
    root = _root(svg)
    assert root.tag == f"{NS}svg"
    assert root.get("role") == "img"
    labelled = root.get("aria-labelledby").split()
    assert labelled == ["pa-title", "pa-desc"]
    kids = list(root)
    assert kids[0].tag == f"{NS}title" and kids[0].get("id") == "pa-title"
    assert kids[1].tag == f"{NS}desc" and kids[1].get("id") == "pa-desc"
    assert kids[0].text == "AI eval pipeline"
    assert "Ingest -> Eval -> Judge -> Gate -> Report" in kids[1].text
    # L1 default law: no stages key -> mission pipeline, in order.
    rc2, svg2 = _svg(tmp_path, doc={"title": "T"}, name="d.json")
    assert rc2 == 0
    root2 = _root(svg2)
    ids = [g.get("data-stage-id") for g in root2.iter(f"{NS}g")
           if g.get("class") == "stage"]
    assert ids == ["ingest", "eval", "judge", "gate", "report"]
    labels = [t.text for t in root2.iter(f"{NS}text")
              if t.get("font-size") == "16"]
    assert labels == ["Ingest", "Eval", "Judge", "Gate", "Report"]
    # empty stages list takes the same default law
    rc3, _ = _svg(tmp_path, doc={"stages": []}, name="e.json")
    assert rc3 == 0


def test_l1b_title_override_law(tmp_path):
    rc, svg = _svg(tmp_path, "--title", "Custom headline")
    assert rc == 0
    root = _root(svg)
    assert root.find(f"{NS}title").text == "Custom headline"
    painted = [t.text for t in root.iter(f"{NS}text")
               if t.get("font-size") == "20"]
    assert painted == ["Custom headline"]


# --- L2: escaping law ---------------------------------------------------------

def test_l2_escaping_law(tmp_path):
    doc = {"stages": [{"label": 'R & "Eval" <v2>', "note": "a < b & c > d"}]}
    rc, svg = _svg(tmp_path, doc=doc)
    assert rc == 0
    assert 'R &amp; &quot;Eval&quot; &lt;v2&gt;' in svg   # raw source escaped
    assert "a &lt; b &amp; c &gt; d" in svg
    root = _root(svg)                                   # exact round-trip
    titles = [t.text for g in root.iter(f"{NS}g")
              if g.get("class") == "stage" for t in g.iter(f"{NS}title")]
    assert titles == ['R & "Eval" <v2> — a < b & c > d']


# --- L3: palette law ------------------------------------------------------------

def test_l3_house_dark_palette_hexes(tmp_path):
    rc, svg = _svg(tmp_path)
    assert rc == 0
    for hex_ in (pa.BG, pa.PANEL, pa.BORDER, pa.TEXT, pa.MUTED, pa.ACCENT,
                 pa.GOOD):
        assert hex_ in svg, hex_
    root = _root(svg)
    bg = root.find(f"{NS}rect")
    assert bg.get("fill") == pa.BG                      # full-canvas bg first
    boxes = [r for r in root.iter(f"{NS}rect")
             if r.get("stroke") == pa.BORDER]
    assert len(boxes) == 5 and all(b.get("fill") == pa.PANEL for b in boxes)
    # final stage top bar is GOOD (output), earlier stages ACCENT
    tops = [r for r in root.iter(f"{NS}rect") if r.get("height") == "4"]
    assert [t.get("fill") for t in tops] == [pa.ACCENT] * 4 + [pa.GOOD]


# --- L4: crisp integer geometry + canvas law -----------------------------------

def test_l4_integer_geometry_and_canvas_law(tmp_path):
    rc, svg = _svg(tmp_path)
    assert rc == 0
    root = _root(svg)
    for el in root.iter():
        if el.tag == f"{NS}rect":
            for a in ("x", "y", "width", "height"):
                v = el.get(a)
                assert v is not None and v.lstrip("-").isdigit(), (a, v)
        elif el.tag == f"{NS}line":
            for a in ("x1", "y1", "x2", "y2"):
                assert el.get(a).lstrip("-").isdigit(), (a, el.get(a))
        elif el.tag == f"{NS}text":
            for a in ("x", "y"):
                assert el.get(a).lstrip("-").isdigit(), (a, el.get(a))
        elif el.tag == f"{NS}polygon":
            for pair in el.get("points").split():
                x, y = pair.split(",")
                assert x.lstrip("-").isdigit() and y.lstrip("-").isdigit()
    n = 5
    w = 2 * pa.MARGIN + n * pa.BOX_W + (n - 1) * pa.GAP
    h = pa.HEADER_H + pa.BOX_H + pa.MARGIN
    assert (w, h) == pa.canvas_size(n)
    assert root.get("width") == str(w) and root.get("height") == str(h)
    assert root.get("viewBox") == f"0 0 {w} {h}"
    xs = sorted(int(r.get("x")) for r in root.iter(f"{NS}rect")
                if r.get("stroke") == pa.BORDER)
    assert xs == [pa.MARGIN + i * (pa.BOX_W + pa.GAP) for i in range(n)]


# --- L5: arrow law -----------------------------------------------------------------

def test_l5_arrow_law_n_minus_1_crisp_connectors(tmp_path):
    rc, svg = _svg(tmp_path)
    assert rc == 0
    root = _root(svg)
    lines = [el for el in root.iter(f"{NS}line")
             if el.get("class") == "connector-line"]
    heads = [el for el in root.iter(f"{NS}polygon")
             if el.get("class") == "connector-head"]
    assert len(lines) == 4 and len(heads) == 4
    cy = pa.HEADER_H + pa.BOX_H // 2
    for i, (ln, hd) in enumerate(zip(lines, heads)):
        assert (ln.get("y1"), ln.get("y2")) == (str(cy), str(cy))
        assert ln.get("shape-rendering") == "crispEdges"
        assert hd.get("shape-rendering") == "crispEdges"
        base = pa.stage_x(i + 1) - 16
        tip = pa.stage_x(i + 1) - 6
        assert ln.get("x2") == str(base)                 # line stops at head
        pts = [tuple(map(int, p.split(","))) for p in hd.get("points").split()]
        assert pts[0] == (tip, cy)                       # tip 6px inside edge
        assert pts[1][0] == base and pts[2][0] == base   # right-pointing head
        assert pts[0][0] > pts[1][0]


# --- L6: per-stage accessibility + painted content ----------------------------------

def test_l6_stage_group_titles_and_painted_text(tmp_path):
    rc, svg = _svg(tmp_path)
    assert rc == 0
    root = _root(svg)
    gs = [g for g in root.iter(f"{NS}g") if g.get("class") == "stage"]
    assert len(gs) == 5
    for g, st in zip(gs, FIXTURE["stages"]):
        t = g.find(f"{NS}title")
        assert t is not None and t.text == f'{st["label"]} — {st["note"]}'
    painted = {t.text for t in root.iter(f"{NS}text")}
    for st in FIXTURE["stages"]:
        assert st["label"] in painted
        assert st["note"] in painted
    # no-note stage: title is the bare label
    rc2, svg2 = _svg(tmp_path, doc={"stages": [{"label": "Solo"}]},
                     name="solo.json")
    assert rc2 == 0
    g2 = [g for g in _root(svg2).iter(f"{NS}g") if g.get("class") == "stage"]
    assert g2[0].find(f"{NS}title").text == "Solo"


# --- L7: validation rc1 law (parametrized) ------------------------------------------

BAD_DOCS = [
    pytest.param([1, 2], id="root-list"),
    pytest.param({"stages": "x"}, id="stages-not-list"),
    pytest.param({"stages": [5]}, id="stage-not-object"),
    pytest.param({"stages": [{"id": "a"}]}, id="missing-label"),
    pytest.param({"stages": [{"label": "  "}]}, id="blank-label"),
    pytest.param({"stages": [{"id": "a", "label": "A"},
                             {"id": "a", "label": "B"}]}, id="dup-id"),
    pytest.param({"stages": [{"label": "A", "note": 5}]}, id="bad-note-type"),
    pytest.param({"title": 7}, id="bad-title-type"),
    pytest.param({"subtitle": 7}, id="bad-subtitle-type"),
]


@pytest.mark.parametrize("doc", BAD_DOCS)
def test_l7_validation_rc1(tmp_path, doc):
    assert pa.main([_write(tmp_path, doc)]) == 1


def test_l7b_io_laws(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert pa.main([str(bad)]) == 1                       # malformed JSON
    assert pa.main([str(tmp_path / "nope.json")]) == 1    # missing file
    assert pa.main([str(tmp_path)]) == 1                  # directory read


# --- L8: determinism + --out identity -------------------------------------------------

def test_l8_determinism_and_out_identity(tmp_path, capsys):
    rc1, svg1 = _svg(tmp_path)
    out2 = tmp_path / "out2.svg"
    rc2 = pa.main([_write(tmp_path), "--out", str(out2)])
    assert (rc1, rc2) == (0, 0)
    assert out2.read_text(encoding="utf-8") == svg1      # byte-identical
    pa.main([_write(tmp_path)])                          # stdout path
    assert capsys.readouterr().out == svg1               # --out == stdout


# --- L9: --json payload law ---------------------------------------------------------------

def test_l9_json_payload_law(tmp_path, capsys):
    rc = pa.main([_write(tmp_path), "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == "l3-portfolio/pipeline-architecture/v1"
    assert payload["title"] == "AI eval pipeline"
    assert payload["stage_count"] == 5
    assert [s["id"] for s in payload["stages"]] == \
        ["ingest", "eval", "judge", "gate", "report"]
    w, h = pa.canvas_size(5)
    assert (payload["width"], payload["height"]) == (w, h)
    svg, _w, _h = pa.render("AI eval pipeline", "offline + reproducible",
                            pa.validate(FIXTURE)[2])
    assert payload["svg_sha256"] == \
        hashlib.sha256(svg.encode("utf-8")).hexdigest()


# --- L10: check_svg_contrast.py integration -------------------------------------------------

def test_l10_check_svg_contrast_integration(tmp_path):
    rc, svg = _svg(tmp_path)
    assert rc == 0
    d = tmp_path / "svgs"
    d.mkdir()
    (d / "pa.svg").write_text(svg, encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(HERE / "scripts" / "check_svg_contrast.py"),
         "--root", str(d), "--json"],
        capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    report = json.loads(proc.stdout)
    assert report["summary"]["violations"] == 0, report


# --- L11: shipped example + dogfood artifact drift law ----------------------------------------

def test_l11_example_renders_and_dogfood_drift_law():
    example = HERE / "tools" / "pipeline_architecture_example.json"
    assert example.exists()
    assert DOGFOOD.exists(), "dogfood artifact missing — regenerate it"
    proc = subprocess.run(
        [sys.executable, str(HERE / "tools" / "pipeline_architecture_svg.py"),
         str(example)],
        capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == DOGFOOD.read_text(encoding="utf-8")  # drift law
    root = ET.fromstring(proc.stdout)
    ids = [g.get("data-stage-id") for g in root.iter(f"{NS}g")
           if g.get("class") == "stage"]
    assert ids == ["ingest", "eval", "judge", "gate", "report"]