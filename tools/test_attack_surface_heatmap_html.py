"""Wave 95 pins — tools/attack_surface_heatmap_html.py (JSON -> accessible
dark-theme HTML coverage heatmap table).

Laws pinned: count-matrix sparse zero-cell; duplicate first-wins; violation
kinds (bad_record / bad_count / bad_axis / empty_input) sorted by
(kind, category, layer); bool-is-not-int; first-appearance axis order with
explicit-axis-first; ramp + flat-range 0.5 + luminance text flip; row-relative
coverage classes (none / thin / partial / solid) at the 0.25 and 0.5 edges;
GAP law (argmax row total, argmin count inside that row, first wins ties);
totals (row / column / grand); document law (caption, th scope col+row,
role=status summary, per-cell title + aria-label, count printed in EVERY cell
including 0, zero-external, escapes); determinism; CLI rc 0/1/2 and
--json/--out/--title; leak law.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

from attack_surface_heatmap_html import (
    CLASSES,
    DEFAULT_TITLE,
    PARTIAL_BELOW,
    SCHEMA,
    THIN_BELOW,
    build_report,
    coverage_class,
    heat_color,
    order_axes,
    parse_input,
    rel_luminance,
    text_color_for,
)

TOOL = Path(__file__).with_name("attack_surface_heatmap_html.py")
EXAMPLE = Path(__file__).with_name("attack_surface_heatmap_example.json")

DOC = {
    "categories": ["a", "b"],
    "layers": ["x", "y"],
    "tests": [
        {"category": "a", "layer": "x", "count": 4},
        {"category": "a", "layer": "y", "count": 4},
        {"category": "b", "layer": "x", "count": 2},
    ],
}


class Cap(HTMLParser):
    """Collect per-context facts. Depth tracked per tag class so nested
    <title> in head never collides with a cell (wave-93 lesson)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags: list[str] = []
        self.attrs: list[dict] = []
        self.text_by_tag: dict[str, list[str]] = {}
        self._stack: list[str] = []
        self.table_stack: list[dict] = []
        self.cells: list[dict] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append(tag)
        self.attrs.append(a)
        self._stack.append(tag)
        if tag == "table":
            self.table_stack.append(a)
        if tag in ("td", "th"):
            self.cells.append({"tag": tag, "attrs": a, "text": ""})

    def handle_endtag(self, tag):
        if self._stack:
            self._stack.pop()
        if tag == "table" and self.table_stack:
            self.table_stack.pop()
        if tag in ("td", "th"):
            for cell in reversed(self.cells):
                if not cell.get("closed"):
                    cell["closed"] = True
                    break

    def handle_data(self, data):
        for cell in self.cells:
            if not cell.get("closed"):
                cell["text"] += data
        if self._stack:
            self.text_by_tag.setdefault(self._stack[-1], []).append(data)


def render(doc, title=None):
    return build_report(doc, title)


# ------------------------------------------------------------------ parsing


def test_parse_accepts_the_bundled_example():
    valid, cats, layers, viol = parse_input(json.loads(EXAMPLE.read_text()))
    assert viol == []
    assert len(valid) == 17
    assert cats[:2] == ["prompt_injection", "jailbreak"]
    assert layers[:2] == ["input_filter", "system_prompt"]


def test_sparse_pair_is_a_zero_cell_not_a_violation():
    _, env, rc = render(DOC)
    assert rc == 0
    assert env["violations"] == []
    row_b = [r for r in env["rows"] if r["category"] == "b"][0]
    assert row_b["counts"] == [2, 0]
    assert row_b["total"] == 2
    assert row_b["classes"][1] == "none"


def test_duplicate_pair_first_wins():
    doc = {"tests": [
        {"category": "a", "layer": "x", "count": 3},
        {"category": "a", "layer": "x", "count": 99},
    ]}
    _, env, rc = render(doc)
    assert env["rows"][0]["counts"] == [3]
    assert [v["kind"] for v in env["violations"]] == ["duplicate"]
    assert rc == 2


@pytest.mark.parametrize("bad", [True, False, -1, 1.5, "3", None])
def test_bad_count_rejected(bad):
    doc = {"tests": [{"category": "a", "layer": "x", "count": bad}]}
    _, env, rc = render(doc)
    assert rc == 2
    kinds = [v["kind"] for v in env["violations"]]
    assert kinds[0] == "bad_count"
    # a rejected count leaves no valid entry, so empty_input fires too
    assert kinds == ["bad_count", "empty_input"]


def test_zero_count_is_valid():
    _, env, rc = render({"tests": [{"category": "a", "layer": "x",
                                    "count": 0}]})
    assert rc == 0
    assert env["rows"][0]["counts"] == [0]
    assert env["max_count"] == 0


@pytest.mark.parametrize("rec", [
    "not-an-object", 42, None, {},
    {"category": "a"}, {"layer": "x"}, {"category": "", "layer": "x",
                                        "count": 1},
    {"category": "a", "layer": "", "count": 1},
    {"category": "a", "layer": "x"},
])
def test_bad_record_rejected(rec):
    _, env, rc = render({"tests": [rec]})
    assert rc == 2
    assert "bad_record" in [v["kind"] for v in env["violations"]]


def test_bad_axis_rejected():
    for key in ("categories", "layers"):
        doc = {"tests": [{"category": "a", "layer": "x", "count": 1}],
               key: "not-a-list"}
        _, env, _ = render(doc)
        assert "bad_axis" in [v["kind"] for v in env["violations"]]


def test_root_not_object_is_bad_json():
    _, env, rc = render([1, 2, 3])
    assert rc == 2
    assert env["violations"][0]["kind"] == "bad_json"


def test_empty_input_fails_closed():
    _, env, rc = render({"tests": []})
    assert rc == 2
    assert [v["kind"] for v in env["violations"]] == ["empty_input"]
    assert env["rows"] == [] and env["gap"] is None


def test_violations_sorted_by_kind_category_layer():
    doc = {"tests": [
        {"category": "z", "layer": "q", "count": -1},
        {"category": "a", "layer": "q", "count": -2},
        {"category": "a", "layer": "b", "count": 1},
        {"category": "a", "layer": "b", "count": 1},
        {"category": "m", "layer": "q", "count": 1},
    ]}
    _, env, _ = render(doc)
    keys = [(v["kind"], v["category"], v["layer"]) for v in env["violations"]]
    assert keys == sorted(keys)
    assert keys.count(("bad_count", "a", "q")) == 1
    assert keys.count(("bad_count", "z", "q")) == 1
    assert ("duplicate", "a", "b") in keys


# ------------------------------------------------------------------- axes


def test_explicit_axis_first_then_first_appearance_overflow():
    valid = [{"category": "b", "layer": "y", "count": 1},
             {"category": "a", "layer": "x", "count": 1},
             {"category": "c", "layer": "z", "count": 1}]
    cats, layers = order_axes(valid, ["a"], ["x"])
    assert cats == ["a", "b", "c"]
    assert layers == ["x", "y", "z"]


def test_axis_order_is_deterministic_without_explicit_axis():
    valid, _, _, _ = parse_input({"tests": DOC["tests"]})
    cats, layers = order_axes(valid, [], [])
    assert cats == ["a", "b"] and layers == ["x", "y"]


def test_explicit_axis_deduped():
    valid = [{"category": "a", "layer": "x", "count": 1}]
    cats, _ = order_axes(valid, ["a", "a", "a"], [])
    assert cats == ["a"]


# ------------------------------------------------------------------- ramp


def test_heat_color_endpoints_and_clamp():
    assert heat_color(0.0) == "#0d1b2a"
    assert heat_color(1.0) == "#ff9e00"
    assert heat_color(-5.0) == "#0d1b2a"
    assert heat_color(9.0) == "#ff9e00"


def test_heat_color_is_monotone_in_each_channel():
    seen = [heat_color(i / 20) for i in range(21)]
    for ch in range(3):
        vals = [int(h[1 + 2 * ch:3 + 2 * ch], 16) for h in seen]
        # the ramp runs navy -> amber, so the RED channel rises; green and
        # blue fall from the amber end. Each channel must be monotone (in its
        # own direction) and the direction is fixed by LOW/HIGH.
        mono_up = all(b >= a for a, b in zip(vals, vals[1:]))
        mono_dn = all(b <= a for a, b in zip(vals, vals[1:]))
        assert mono_up or mono_dn
    reds = [int(h[1:3], 16) for h in seen]
    blues = [int(h[5:7], 16) for h in seen]
    assert reds[0] < reds[-1]
    assert blues[0] > blues[-1]


def test_text_flip_law():
    assert text_color_for("#0d1b2a") == "#e6e7e3"
    assert rel_luminance("#ff9e00") > 0.35
    assert text_color_for("#ff9e00") == "#0d1b2a"


def test_flat_range_law_when_max_is_zero():
    text, env, rc = render({"tests": [{"category": "a", "layer": "x",
                                       "count": 0}]})
    assert rc == 0
    assert env["max_count"] == 0
    assert heat_color(0.5) in text


# ------------------------------------------------------- coverage classes


@pytest.mark.parametrize("count,total,expected", [
    (0, 10, "none"),
    (0, 0, "none"),
    (1, 4, "partial"),       # share exactly 0.25 -> partial (thin is < 0.25)
    (2, 4, "solid"),         # share exactly 0.5  -> solid (partial is < 0.5)
    (1, 5, "thin"),           # share exactly 0.2 -> thin
    (1, 2, "solid"),
    (1, 3, "partial"),        # 0.333
    (1, 8, "thin"),           # 0.125
    (3, 8, "partial"),        # 0.375
    (7, 8, "solid"),
])
def test_coverage_class_edges(count, total, expected):
    assert coverage_class(count, total) == expected


def test_coverage_class_is_row_relative_not_global():
    """A 3-test cell is `solid` in a 4-test row and `thin` in a 40-test row —
    the class MUST follow the row total, not the global max."""
    assert coverage_class(3, 4) == "solid"
    assert coverage_class(3, 40) == "thin"


def test_class_thresholds_are_the_published_constants():
    assert (THIN_BELOW, PARTIAL_BELOW) == (0.25, 0.5)
    assert CLASSES == ("none", "thin", "partial", "solid")


def test_every_rendered_class_is_a_known_class():
    _, env, _ = render(json.loads(EXAMPLE.read_text()))
    for row in env["rows"]:
        assert set(row["classes"]) <= set(CLASSES)


# ---------------------------------------------------------------- totals


def test_totals_law():
    _, env, _ = render(DOC)
    assert [r["total"] for r in env["rows"]] == [8, 2]
    assert env["column_totals"] == [6, 4]
    assert env["grand_total"] == 10
    assert env["total_count"] == env["grand_total"]
    assert env["n_tests"] == 3


def test_max_cell_law():
    _, env, _ = render(DOC)
    assert env["max_count"] == 4
    assert env["max_cell"] == {"category": "a", "layer": "x"}


def test_gap_law_on_example():
    _, env, _ = render(json.loads(EXAMPLE.read_text()))
    assert env["gap"] == {"category": "prompt_injection",
                          "layer": "runtime_monitor",
                          "count": 2, "row_total": 45}


def test_gap_law_first_wins_ties():
    doc = {"tests": [
        {"category": "a", "layer": "x", "count": 2},
        {"category": "a", "layer": "y", "count": 2},
        {"category": "b", "layer": "x", "count": 5},
    ]}
    _, env, _ = render(doc)
    # row totals tie at 4 vs 5? no: a=4, b=5 -> b wins; within b the min is
    # the zero cell at layer y, first-wins on ties within a row.
    assert env["gap"]["category"] == "b"
    assert env["gap"]["layer"] == "y"
    assert env["gap"]["count"] == 0


def test_gap_tie_on_row_total_picks_first_row():
    doc = {"tests": [
        {"category": "a", "layer": "x", "count": 1},
        {"category": "a", "layer": "y", "count": 4},
        {"category": "b", "layer": "x", "count": 4},
        {"category": "b", "layer": "y", "count": 1},
    ]}
    _, env, _ = render(doc)
    assert env["gap"] == {"category": "a", "layer": "x", "count": 1,
                          "row_total": 5}


# -------------------------------------------------------------- document


def test_document_structure():
    text, env, _ = render(DOC)
    cap = Cap()
    cap.feed(text)
    assert "table" in cap.tags and "caption" in cap.tags
    assert "thead" in cap.tags and "tbody" in cap.tags and "tfoot" in cap.tags
    scope_col = [a for a in cap.attrs if a.get("scope") == "col"]
    scope_row = [a for a in cap.attrs if a.get("scope") == "row"]
    assert len(scope_col) == 3 + 1        # category stub + 2 layers + total
    assert len(scope_row) == 3            # 2 body rows + tfoot stub
    assert text.count('role="status"') == 1
    assert "<!DOCTYPE html>" in text
    assert 'lang="en"' in text


def test_every_cell_prints_its_count_including_zero():
    text, _, _ = render(DOC)
    cap = Cap()
    cap.feed(text)
    tds = [c for c in cap.cells if c["tag"] == "td"]
    body = [c["text"] for c in tds if c["attrs"].get("class") != "total"]
    assert body == ["4", "4", "2", "0"]


def test_zero_cell_gets_the_zero_class():
    text, _, _ = render(DOC)
    assert re.search(r'<td class="none zero"', text)


def test_cells_carry_title_and_aria_label_with_class_word():
    text, _, _ = render(DOC)
    cap = Cap()
    cap.feed(text)
    tds = [c for c in cap.cells
           if c["tag"] == "td" and c["attrs"].get("class") != "total"]
    assert len(tds) == 4
    for cell in tds:
        assert "tests" in cell["attrs"]["title"]
        assert "coverage" in cell["attrs"]["aria-label"]
        assert any(k in cell["attrs"]["aria-label"] for k in CLASSES)


def test_zero_external_law():
    text, _, _ = render(json.loads(EXAMPLE.read_text()))
    assert "http://" not in text and "https://" not in text
    assert "<script" not in text
    assert "<link" not in text
    assert "src=" not in text
    assert "<style>" in text


def test_dark_theme_palette_present():
    text, _, _ = render(DOC)
    assert "#0d1b2a" in text and "#161b22" in text and "#e6e7e3" in text


def test_all_text_is_escaped():
    doc = {"tests": [{"category": "<script>x</script>", "layer": "a&b",
                      "count": 1}]}
    text, _, _ = render(doc)
    assert "<script>x</script>" not in text
    assert "&lt;script&gt;" in text
    assert "a&amp;b" in text


def test_title_override_wins_over_document_title():
    _, env, _ = render(DOC, title="OVERRIDE")
    assert env["title"] == "OVERRIDE"
    _, env2, _ = render(DOC)
    assert env2["title"] == DEFAULT_TITLE
    _, env3, _ = render({**DOC, "title": "FROM DOC"})
    assert env3["title"] == "FROM DOC"


def test_table_aria_label_carries_the_summary():
    text, env, _ = render(DOC)
    m = re.search(r'<table aria-label="([^"]+)"', text)
    assert m and "2 attack categories by 2 defense layers" in m.group(1)
    assert "10 tests total" in m.group(1)


def test_gap_named_in_the_status_summary():
    text, _, _ = render(json.loads(EXAMPLE.read_text()))
    m = re.search(r'<p class="summary" role="status">(.*?)</p>', text)
    assert m and "prompt_injection" in m.group(1)
    assert "runtime_monitor" in m.group(1)


def test_empty_render_still_a_valid_document():
    text, env, rc = render({"tests": []})
    assert rc == 2
    assert "<table" in text and "</table>" in text
    assert "no valid coverage entries" in text
    assert env["schema"] == SCHEMA


def test_determinism_byte_identical():
    a, _, _ = render(json.loads(EXAMPLE.read_text()))
    b, _, _ = render(json.loads(EXAMPLE.read_text()))
    assert a == b


def test_leak_law_input_is_repo_relative():
    _, env, _ = build_report(json.loads(EXAMPLE.read_text()),
                             source_path=EXAMPLE)
    assert env["input"] == "tools/attack_surface_heatmap_example.json"
    assert "/home/" not in env["input"]


# --------------------------------------------------------------------- CLI


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def test_cli_rc_zero_and_writes_two_artefacts(tmp_path):
    p = run("--out", str(tmp_path))
    assert p.returncode == 0
    assert (tmp_path / "heatmap.html").exists()
    assert (tmp_path / "results.json").exists()


def test_cli_rc_one_on_unreadable(tmp_path):
    p = run(str(tmp_path / "nope.json"), "--out", str(tmp_path))
    assert p.returncode == 1


def test_cli_rc_one_on_bad_json(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    p = run(str(bad), "--out", str(tmp_path / "o"))
    assert p.returncode == 1


def test_cli_rc_two_on_violations(tmp_path):
    doc = tmp_path / "v.json"
    doc.write_text(json.dumps({"tests": [{"category": "a", "layer": "x",
                                          "count": -1}]}), encoding="utf-8")
    p = run(str(doc), "--out", str(tmp_path / "o"))
    assert p.returncode == 2


def test_cli_json_stdout_equals_written_envelope(tmp_path):
    p = run("--out", str(tmp_path), "--json")
    assert p.returncode == 0
    on_disk = (tmp_path / "results.json").read_text()
    assert json.loads(p.stdout) == json.loads(on_disk)


def test_cli_title_override(tmp_path):
    p = run("--out", str(tmp_path), "--title", "T-CLI", "--json")
    assert json.loads(p.stdout)["title"] == "T-CLI"


def test_cli_rerun_is_byte_identical(tmp_path):
    run("--out", str(tmp_path))
    first = (tmp_path / "heatmap.html").read_bytes()
    run("--out", str(tmp_path))
    assert (tmp_path / "heatmap.html").read_bytes() == first
