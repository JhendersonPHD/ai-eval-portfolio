"""Pins for tools/confusion_matrix_svg.py (wave 57, mm2_visual_media_qa).

Behavioural laws only — no source-text anchors, no copies of implementation.
Every pin re-derives its expectation from the input document or from the
rendered SVG's own geometry, so a re-implementation that keeps the contract
stays green.

The contrast pins are the ones that matter: the sibling gate
`scripts/check_svg_contrast.py` judges text against the PAGE background only,
so a dark-on-light-cell chart passes it while failing SC 1.4.3 in the image.
These pins compute text-vs-CELL contrast from the rendered SVG's own
`fill` attributes and would catch exactly that defect.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "confusion_matrix_svg.py"
SVG_NS = "{http://www.w3.org/2000/svg}"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cm = _load("confusion_matrix_svg", TOOL)


def _write(tmp_path: Path, doc) -> Path:
    p = tmp_path / "counts.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    return p


def _demo() -> dict:
    return {
        "title": "Judge vs human gold — support verdict",
        "row_label": "gold",
        "col_label": "judge",
        "labels": ["supported", "unsupported", "abstain"],
        "counts": [[412, 38, 11], [27, 189, 9], [6, 14, 31]],
    }


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), *args],
        capture_output=True, text=True, check=False,
    )


def _svg(doc, tmp_path: Path) -> str:
    return cm.build(str(_write(tmp_path, doc)))[2]


def _cells(root):
    """Cell groups = <g> elements owning a CELL-sized rect."""
    for g in root.iter(SVG_NS + "g"):
        rects = [r for r in g.findall(SVG_NS + "rect")
                 if r.get("width") == str(cm.CELL)
                 and r.get("height") == str(cm.CELL)]
        if rects:
            yield g, rects[0]


# --- schema law -----------------------------------------------------------
@pytest.mark.parametrize("mutate,msg", [
    (lambda d: d.update(labels=["a"]), "labels must hold 2..8 classes"),
    (lambda d: d.update(labels=["a", "a"]), "labels must be unique"),
    (lambda d: d.update(labels=["a", ""]), "non-empty string"),
    # shape breaks vs value breaks hit different messages: the outer N x N
    # check fires on a wrong row COUNT, the per-row check on a wrong row WIDTH
    (lambda d: d.update(counts=[[1, 2], [3, 4]]), "N x N"),
    (lambda d: d.update(counts=[[1, 2, 3], [3, 4], [5, 6, 7]]), "exactly N ints"),
    (lambda d: d.update(counts=[[1, 2, 3], [3, -1, 5], [5, 6, 7]]),
     "non-negative"),
    (lambda d: d.update(counts=[[1, 2, 3], [3, True, 5], [5, 6, 7]]),
     "no bool"),
    (lambda d: d.update(title=7), "title must be a string"),
    (lambda d: d.update(row_label=["x"]), "row_label must be a string"),
])
def test_schema_breaks_rejected(tmp_path, mutate, msg):
    doc = _demo()
    mutate(doc)
    with pytest.raises(ValueError) as exc:
        cm.build(str(_write(tmp_path, doc)))
    assert msg in str(exc.value)


def test_oversized_matrix_rejected(tmp_path):
    doc = {"labels": [str(i) for i in range(9)],
           "counts": [[0] * 9 for _ in range(9)]}
    with pytest.raises(ValueError, match="2..8 classes"):
        cm.build(str(_write(tmp_path, doc)))


def test_labels_list_is_required(tmp_path):
    with pytest.raises(ValueError, match="labels must be a list"):
        cm.build(str(_write(tmp_path, {"counts": [[1, 0], [0, 1]]})))


# --- empty law ------------------------------------------------------------
def test_zero_grand_total_is_rc3_and_writes_nothing(tmp_path):
    p = _write(tmp_path, {"labels": ["a", "b"], "counts": [[0, 0], [0, 0]]})
    out = tmp_path / "m.svg"
    r = _run("--input", str(p), "--out", str(out))
    assert r.returncode == 3
    assert "empty" in r.stderr
    assert not out.exists()


# --- orientation / arithmetic law ----------------------------------------
def test_rows_are_actual_and_accuracy_is_trace_over_total(tmp_path):
    doc, a, _ = cm.build(str(_write(tmp_path, _demo())))
    assert a["row_totals"] == [461, 225, 51]
    assert a["col_totals"] == [445, 241, 51]
    assert a["total"] == 737
    assert a["correct"] == 412 + 189 + 31
    assert a["accuracy"] == pytest.approx(632 / 737)
    # orientation: rows are ACTUAL, so row share uses the row total
    cell = next(c for c in a["cells"] if (c["r"], c["c"]) == (0, 1))
    assert cell["row_share"] == pytest.approx(38 / 461)


def test_off_diagonal_cell_share_is_of_its_own_row(tmp_path):
    _, a, _ = cm.build(str(_write(tmp_path, _demo())))
    cell = next(c for c in a["cells"] if (c["r"], c["c"]) == (2, 1))
    assert cell["row_share"] == pytest.approx(14 / 51)
    # the same count read as a COLUMN share would be a different number
    assert cell["row_share"] != pytest.approx(14 / 241)


# --- cell text law -------------------------------------------------------
def test_every_cell_prints_count_and_row_percentage(tmp_path):
    root = ET.fromstring(_svg(_demo(), tmp_path))
    texts = {g.find(SVG_NS + "title").text: [
        t.text for t in g.findall(SVG_NS + "text")]
        for g, _ in _cells(root)}
    assert len(texts) == 9
    assert texts["gold supported, judge supported: 412 (89.4% of row)"] == [
        "412", "89.4%"]
    assert texts["gold abstain, judge abstain: 31 (60.8% of row)"] == [
        "31", "60.8%"]


def test_empty_row_prints_em_dash_not_a_percentage(tmp_path):
    """A zero-total row has no denominator, so it must print an em dash — a
    "0.0%" there would claim a share of nothing. A zero cell inside a
    NON-empty row still prints a real 0.0%."""
    doc = {"labels": ["a", "b"], "counts": [[5, 0], [0, 0]]}
    root = ET.fromstring(_svg(doc, tmp_path))
    texts = {g.find(SVG_NS + "title").text: [t.text for t in g.findall(SVG_NS + "text")]
             for g, _ in _cells(root)}
    for col in ("a", "b"):
        key = f"actual b, predicted {col}: 0 (\u2014 of row)"
        assert texts[key] == ["0", "\u2014"], key     # em dash, never "0.0%"
    assert texts["actual a, predicted b: 0 (0.0% of row)"][1] == "0.0%"


def test_percentage_has_one_decimal_and_is_a_share_of_row(tmp_path):
    _, a, svg = cm.build(str(_write(tmp_path, _demo())))
    for cell in a["cells"]:
        if cell["row_share"] is None:
            continue
        want = f"{cell['row_share'] * 100:.1f}%"
        assert f">{want}</text>" in svg


# --- colour + contrast law ----------------------------------------------
def test_ramp_is_monotone_in_luminance_and_tracks_the_count(tmp_path):
    _, a, _ = cm.build(str(_write(tmp_path, _demo())))
    by_count = sorted(a["cells"], key=lambda c: c["count"])
    lums = [cm.rel_lum(c["fill"]) for c in by_count]
    assert all(lums[i] <= lums[i + 1] + 1e-9 for i in range(len(lums) - 1))
    # the ramp is a function of the count, so two cells with the same count
    # share a fill and a strictly larger count never gets a darker fill
    assert len({c["fill"] for c in a["cells"]}) > 1
    assert by_count[0]["fill"] != by_count[-1]["fill"]


def test_max_cell_gets_ramp_high_and_zero_gets_ramp_low(tmp_path):
    _, a, _ = cm.build(str(_write(tmp_path, _demo())))
    assert next(c for c in a["cells"]
                if c["count"] == a["max_cell"])["fill"] == cm.RAMP_HIGH
    # a matrix with a real zero cell
    _, a2, _ = cm.build(str(_write(
        tmp_path, {"labels": ["a", "b"], "counts": [[0, 3], [1, 2]]})))
    assert next(c for c in a2["cells"] if c["count"] == 0)["fill"] == cm.RAMP_LOW
    assert next(c for c in a2["cells"] if c["count"] == 3)["fill"] == cm.RAMP_HIGH


def test_label_contrast_is_measured_against_the_cell_not_the_page(tmp_path):
    """The defect the sibling gate cannot see: text judged against the page
    background instead of the cell fill. Re-derive from the rendered SVG."""
    root = ET.fromstring(_svg(_demo(), tmp_path))
    checked = 0
    for g, rect in _cells(root):
        fill = rect.get("fill")
        for t in g.findall(SVG_NS + "text"):
            assert cm.wcag_ratio(t.get("fill"), fill) >= 4.5, (fill, t.text)
            checked += 1
    assert checked == 18          # 9 cells x (count + percentage)


def test_every_painted_text_passes_the_page_gate_too(tmp_path):
    root = ET.fromstring(_svg(_demo(), tmp_path))
    for t in root.iter(SVG_NS + "text"):
        assert cm.wcag_ratio(t.get("fill"), cm.BG) >= 4.5, t.text


def test_cell_border_meets_non_text_contrast(tmp_path):
    root = ET.fromstring(_svg(_demo(), tmp_path))
    for _, rect in _cells(root):
        assert cm.wcag_ratio(rect.get("stroke"), cm.BG) >= 3.0


def test_dark_on_light_cell_would_be_chosen_when_it_wins(tmp_path):
    """pick_text must pick the better candidate, not always the light one."""
    assert cm.pick_text("#ffffff")[0] == cm.TEXT_DARK
    assert cm.pick_text(cm.RAMP_LOW)[0] == cm.TEXT_LIGHT
    # and the winner really is the higher ratio
    for fill in ("#ffffff", "#162030", cm.RAMP_HIGH, "#8a8a8a"):
        colour, ratio = cm.pick_text(fill)
        other = cm.TEXT_DARK if colour == cm.TEXT_LIGHT else cm.TEXT_LIGHT
        assert ratio >= cm.wcag_ratio(other, fill)


def test_a_palette_that_breaks_cell_contrast_refuses_to_emit(tmp_path, monkeypatch):
    """A light cell fill forces dark text, which then fails the page law the
    sibling gate enforces — so the tool refuses rather than shipping an SVG
    that passes its own cell check and fails `check_svg_contrast.py`."""
    monkeypatch.setattr(cm, "RAMP_HIGH", "#f0f4f8")
    with pytest.raises(ValueError, match="below 4.5"):
        cm.build(str(_write(tmp_path, _demo())))


def test_emitted_charts_never_need_dark_text_on_a_light_cell(tmp_path):
    """The invariant that keeps both contrast laws satisfiable at once: every
    emitted cell is dark enough that TEXT_LIGHT wins, so no chart relies on
    the dark-on-light branch the page gate would fail."""
    for doc in (_demo(), {"labels": ["a", "b"], "counts": [[0, 3], [1, 2]]}):
        _, a, _ = cm.build(str(_write(tmp_path, doc)))
        assert {c["text"] for c in a["cells"]} == {cm.TEXT_LIGHT}


def test_contrast_payload_reports_the_minimum_ratios(tmp_path):
    doc, a, svg = cm.build(str(_write(tmp_path, _demo())))
    p = cm.payload("counts.json", doc, a, svg)
    assert p["contrast"]["min_ratio_text_vs_cell"] >= 4.5
    assert p["contrast"]["min_ratio_text_vs_bg"] >= 4.5
    assert p["contrast"]["border_vs_bg"] >= 3.0
    assert p["contrast"]["min_ratio_text_vs_cell"] == min(
        c["ratio_text_vs_cell"] for c in p["cells"])


# --- diagonal law --------------------------------------------------------
def test_diagonal_cells_carry_the_amber_frame_and_others_do_not(tmp_path):
    doc = _demo()
    root = ET.fromstring(_svg(doc, tmp_path))
    n = len(doc["labels"])
    cells = list(_cells(root))
    assert len(cells) == n * n
    for g, _rect in cells:
        # the cell's own <title> names its row and column label, so the
        # diagonal test needs no coordinate arithmetic
        title = g.find(SVG_NS + "title").text
        row_lab = title.split(f"{doc['row_label']} ", 1)[1].split(",", 1)[0]
        col_lab = title.split(f"{doc['col_label']} ", 1)[1].split(":", 1)[0]
        frames = [r for r in g.findall(SVG_NS + "rect")
                  if r.get("stroke") == cm.DIAG]
        assert len(frames) == (1 if row_lab == col_lab else 0)


def test_legend_names_the_diagonal_marker_in_words(tmp_path):
    svg = _svg(_demo(), tmp_path)
    assert "amber frame = gold equals judge (correct)" in svg


# --- accessibility law ---------------------------------------------------
def test_root_has_title_desc_role_and_aria_label(tmp_path):
    doc = _demo()
    root = ET.fromstring(_svg(doc, tmp_path))
    assert root.get("role") == "img"
    assert root.get("aria-label") == doc["title"]
    kids = list(root)
    assert kids[0].tag == SVG_NS + "title"
    assert kids[1].tag == SVG_NS + "desc"
    assert kids[0].text == doc["title"]
    assert "737" in kids[1].text and "85.8" in kids[1].text
    viewbox = [float(v) for v in root.get("viewBox").split()]
    assert len(viewbox) == 4 and viewbox[2] > 0 and viewbox[3] > 0


def test_every_cell_group_has_its_own_title(tmp_path):
    root = ET.fromstring(_svg(_demo(), tmp_path))
    titles = [g.find(SVG_NS + "title").text for g, _ in _cells(root)]
    assert len(titles) == len(set(titles)) == 9
    assert "gold abstain, judge supported: 6 (11.8% of row)" in titles


def test_escaping_of_hostile_labels(tmp_path):
    doc = {"labels": ["<script>", 'a"b'], "counts": [[1, 0], [0, 1]],
           "title": "</svg><img src=x>"}
    svg = _svg(doc, tmp_path)
    root = ET.fromstring(svg)              # would raise on unescaped markup
    assert root.get("aria-label") == "</svg><img src=x>"
    assert "<script>" not in svg
    assert 'a"b' in svg.replace("&quot;", '"')


def test_check_svg_charts_gate_is_clean(tmp_path):
    """The sibling gate's own scan_text on our output: no violation."""
    gate = _load("check_svg_charts", ROOT / "scripts" / "check_svg_charts.py")
    assert gate.scan_text(_svg(_demo(), tmp_path), "matrix.svg") == []


# --- marginal / label / legend laws -------------------------------------
def test_marginals_print_row_totals_column_totals_and_n(tmp_path):
    svg = _svg(_demo(), tmp_path)
    assert ">461</text>" in svg and ">225</text>" in svg and ">51</text>" in svg
    assert ">445</text>" in svg and ">241</text>" in svg
    assert ">737</text>" in svg                      # grand total cell
    assert "n = 737" in svg and "85.8%" in svg and "(632/737)" in svg


def test_long_labels_truncate_painted_text_but_keep_full_name_in_title(tmp_path):
    long = "a-very-long-class-name-that-overflows"
    doc = {"labels": [long, "b"], "counts": [[1, 0], [0, 1]]}
    root = ET.fromstring(_svg(doc, tmp_path))
    titles = [t.text for t in root.iter(SVG_NS + "title")]
    assert any(long in t for t in titles)           # full name preserved
    painted = [t.text for t in root.iter(SVG_NS + "text")]
    assert long not in painted                       # never painted in full
    assert any(p.endswith("\u2026") for p in painted)


@pytest.mark.parametrize("max_cell", [0, 1, 3, 4, 5, 7, 412, 737])
def test_count_bins_tile_without_gap_or_overlap(max_cell):
    bins = cm.count_bins(max_cell)
    assert bins[0][0] == 0
    assert bins[-1][1] == max_cell
    assert all(lo <= hi for lo, hi in bins)
    assert all(bins[i + 1][0] == bins[i][1] + 1 for i in range(len(bins) - 1))
    assert len(bins) <= min(cm.LEGEND_BINS, max_cell + 1)
    assert sum(hi - lo + 1 for lo, hi in bins) == max_cell + 1


def test_legend_names_integer_ranges_not_just_the_ends(tmp_path):
    """A gradient legend with no numbers is a named anti-pattern."""
    svg = _svg(_demo(), tmp_path)
    for lo, hi in cm.count_bins(412):
        label = cm._bin_label(lo, hi)
        assert f">{label}</text>" in svg
    assert "binned" in svg


def test_legend_swatches_are_the_ramp_colour_of_each_bin_maximum(tmp_path):
    """Each swatch must be a colour the ramp really produces at that bin's
    largest count — not an invented key colour."""
    _, a, svg = cm.build(str(_write(tmp_path, _demo())))
    root = ET.fromstring(svg)
    swatches = [r.get("fill") for r in root.iter(SVG_NS + "rect")
                if r.get("width") == str(cm.LEGEND_SWATCH_W)]
    assert swatches == [cm.ramp_color(hi / a["max_cell"]) for _lo, hi in a["bins"]]
    # the top bin's swatch is the chart's own maximum-cell fill
    assert swatches[-1] == cm.RAMP_HIGH
    # and no swatch is brighter than the ramp's own high stop
    assert all(cm.rel_lum(f) <= cm.rel_lum(cm.RAMP_HIGH) + 1e-9 for f in swatches)


def test_legend_sits_below_the_cell_block(tmp_path):
    root = ET.fromstring(_svg(_demo(), tmp_path))
    cell_bottom = max(int(r.get("y")) + cm.CELL for _, r in _cells(root))
    legend_y = [int(r.get("y")) for r in root.iter(SVG_NS + "rect")
                if r.get("width") == str(cm.LEGEND_SWATCH_W)]
    assert legend_y and min(legend_y) > cell_bottom


def test_no_text_runs_past_the_viewbox(tmp_path):
    """Conservative width heuristic: painted text must fit the canvas."""
    for doc in (_demo(), {"labels": ["a", "b"], "counts": [[0, 1], [1, 0]]},
                {"labels": ["x" * 40, "y"], "counts": [[9, 1], [1, 9]]}):
        root = ET.fromstring(_svg(doc, tmp_path))
        width = float(root.get("width"))
        for t in root.iter(SVG_NS + "text"):
            anchor = t.get("text-anchor", "start")
            x = float(t.get("x"))
            est = cm._text_w(t.text or "", int(t.get("font-size")))
            right = x + est if anchor == "start" else (
                x + est / 2 if anchor == "middle" else x)
            assert right <= width, (t.text, right, width)


# --- determinism / CLI law ----------------------------------------------
def test_render_is_byte_identical_across_runs_and_processes(tmp_path):
    """No timestamps, no dict-order dependence, no hash-seed dependence."""
    p = _write(tmp_path, _demo())
    a, b = tmp_path / "a.svg", tmp_path / "b.svg"
    assert _run("--input", str(p), "--out", str(a)).returncode == 0
    assert _run("--input", str(p), "--out", str(b)).returncode == 0
    assert a.read_bytes() == b.read_bytes() == cm.build(str(p))[2].encode()


def test_cli_writes_checks_and_reports_drift(tmp_path):
    p = _write(tmp_path, _demo())
    out = tmp_path / "matrix.svg"
    assert _run("--input", str(p), "--out", str(out)).returncode == 0
    assert out.read_text(encoding="utf-8").startswith("<svg")
    assert _run("--input", str(p), "--check", str(out)).returncode == 0
    out.write_text(out.read_text(encoding="utf-8") + "<!-- drift -->",
                   encoding="utf-8")
    r = _run("--input", str(p), "--check", str(out))
    assert r.returncode == 1 and "drift" in r.stderr


def test_cli_json_payload_suppresses_the_svg_dump(tmp_path):
    p = _write(tmp_path, _demo())
    r = _run("--input", str(p), "--json")
    assert r.returncode == 0
    payload = json.loads(r.stdout)
    assert payload["schema"] == "l3-portfolio/confusion-matrix/v1"
    assert payload["n"] == 737 and payload["labels"] == _demo()["labels"]
    # the canvas is sized to the painted content, so width is independent of
    # height; the viewBox must agree with both
    assert payload["width"] > 0 and payload["height"] > 0
    root = ET.fromstring(_svg(_demo(), tmp_path))
    assert root.get("width") == str(payload["width"])
    assert root.get("height") == str(payload["height"])
    assert root.get("viewBox") == f"0 0 {payload['width']} {payload['height']}"
    assert len(payload["cells"]) == 9


def test_cli_requires_input_and_reports_missing_file(tmp_path):
    assert _run().returncode == 2
    r = _run("--input", str(tmp_path / "nope.json"))
    assert r.returncode == 1 and "error" in r.stderr


def test_cli_rejects_malformed_json(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("{not json", encoding="utf-8")
    assert _run("--input", str(p)).returncode == 1
