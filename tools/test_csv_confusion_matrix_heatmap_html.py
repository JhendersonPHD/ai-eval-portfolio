#!/usr/bin/env python3
"""Pins for tools/csv_confusion_matrix_heatmap_html.py (wave 117).

Every law in the tool's LAWS list is pinned here against the REAL CLI output
(subprocess) or the loaded module — never against a re-implementation.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "csv_confusion_matrix_heatmap_html.py"
EXAMPLE = HERE / "csv_confusion_matrix_heatmap_example.csv"

spec = importlib.util.spec_from_file_location("csv_cm_heatmap", TOOL)
MOD = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MOD)


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), *args],
        capture_output=True, text=True, check=False,
        env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"},
    )


def write_csv(tmp_path: Path, text: str, name: str = "m.csv") -> Path:
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def envelope(*args: str) -> dict:
    out = run(*args, "--json")
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.fixture()
def env_row() -> dict:
    return envelope(str(EXAMPLE), "--normalize", "row")


@pytest.fixture()
def page_row() -> str:
    return run(str(EXAMPLE), "--normalize", "row").stdout


# --- CSV LAW ---------------------------------------------------------------

def test_example_parses_in_csv_order():
    parsed = MOD.parse_counts(EXAMPLE)
    assert parsed["labels"] == ["label_a", "label_b", "label_c", "label_d"]
    assert parsed["row_labels"] == parsed["labels"]
    assert parsed["corner"] == "actual"
    assert parsed["counts"] == [[42, 5, 3, 0], [7, 38, 5, 0], [2, 4, 44, 0],
                                [0, 0, 0, 0]]


def test_header_with_one_label(tmp_path):
    out = run(str(write_csv(tmp_path, "actual,a\na,1\n")))
    assert out.returncode == 1 and "cm:label_count_1" in out.stderr


def test_empty_file(tmp_path):
    out = run(str(write_csv(tmp_path, "\n\n")))
    assert out.returncode == 1 and "cm:empty_file" in out.stderr


def test_empty_predicted_label(tmp_path):
    out = run(str(write_csv(tmp_path, "actual,a,\nb,1,2\n")))
    assert out.returncode == 1 and "cm:empty_predicted_label" in out.stderr


def test_duplicate_predicted_label(tmp_path):
    out = run(str(write_csv(tmp_path, "actual,a,a\nb,1,2\n")))
    assert out.returncode == 1 and "cm:duplicate_predicted_label" in out.stderr


@pytest.mark.parametrize("n_labels,expect", [(1, "cm:label_count_1"),
                                             (9, "cm:label_count_9")])
def test_label_count_bounds(tmp_path, n_labels, expect):
    labs = ["c%d" % i for i in range(n_labels)]
    head = "actual," + ",".join(labs)
    body = ["%s,%s" % (name, ",".join(["1"] * max(n_labels, 1))) for name in labs]
    out = run(str(write_csv(tmp_path, "\n".join([head] + body) + "\n")))
    assert out.returncode == 1 and expect in out.stderr


def test_ragged_line(tmp_path):
    out = run(str(write_csv(tmp_path, "actual,a,b\na,1,2\nb,3\n")))
    assert out.returncode == 1 and "cm:ragged_line_3" in out.stderr


def test_empty_actual_label(tmp_path):
    out = run(str(write_csv(tmp_path, "actual,a,b\n,1,2\nb,3,4\n")))
    assert out.returncode == 1 and "cm:empty_actual_label_line_2" in out.stderr


def test_duplicate_actual_label(tmp_path):
    out = run(str(write_csv(tmp_path, "actual,a,b\na,1,2\na,3,4\n")))
    assert out.returncode == 1 and "cm:duplicate_actual_label_a" in out.stderr


@pytest.mark.parametrize("token,expect",
                         [("3.5", "cm:bad_count"), ("-1", "cm:negative_count"),
                          ("x", "cm:bad_count"), ("+3", "cm:bad_count")])
def test_bad_counts(tmp_path, token, expect):
    out = run(str(write_csv(tmp_path, "actual,a,b\na,%s,2\nb,3,4\n" % token)))
    assert out.returncode == 1 and expect in out.stderr


def test_label_set_mismatch(tmp_path):
    out = run(str(write_csv(tmp_path, "actual,a,b\na,1,2\nz,3,4\n")))
    assert out.returncode == 1 and "cm:label_set_mismatch" in out.stderr
    assert "missing_b" in out.stderr and "extra_z" in out.stderr

def test_no_data_rows(tmp_path):
    out = run(str(write_csv(tmp_path, "actual,a,b\n")))
    assert out.returncode == 1 and "cm:no_data_rows" in out.stderr


def test_missing_file(tmp_path):
    out = run(str(tmp_path / "nope.csv"))
    assert out.returncode == 1 and out.stderr.startswith("cm:io")


def test_whitespace_and_blank_lines_tolerated(tmp_path):
    p = write_csv(tmp_path, "actual, a , b \n\na, 1 , 2 \nb, 3 , 4 \n")
    parsed = MOD.parse_counts(p)
    assert parsed["labels"] == ["a", "b"] and parsed["counts"] == [[1, 2], [3, 4]]


def test_label_reordering_is_not_a_mismatch(tmp_path):
    p = write_csv(tmp_path, "actual,b,a\nb,3,4\na,1,2\n")
    parsed = MOD.parse_counts(p)
    assert parsed["labels"] == ["b", "a"]
    assert parsed["counts"] == [[3, 4], [1, 2]]


# --- ORIENTATION LAW + metrics ---------------------------------------------

def test_orientation_and_accuracy(env_row):
    assert env_row["row_totals"] == [50, 50, 50, 0]
    assert env_row["col_totals"] == [51, 47, 52, 0]
    assert env_row["n"] == 150
    assert env_row["trace"] == 124
    assert env_row["accuracy"] == pytest.approx(82.7)
    assert env_row["accuracy_raw"] == pytest.approx(100.0 * 124 / 150)


def test_per_class_metrics_match_hand_computation(env_row):
    a = env_row["per_class"][0]
    assert a["support"] == 50 and a["predicted"] == 51
    assert a["recall"] == pytest.approx(84.0)          # 42/50
    assert a["precision"] == pytest.approx(82.4)       # 42/51
    assert a["f1"] == pytest.approx(83.2)              # harmonic mean
    d = env_row["per_class"][3]
    assert d["support"] == 0 and d["recall"] is None and d["f1"] is None


def test_macro_excludes_the_empty_class(env_row):
    vals = [c["f1_raw"] for c in env_row["per_class"] if c["f1_raw"] is not None]
    assert len(vals) == 3
    assert env_row["macro_f1_raw"] == pytest.approx(sum(vals) / 3)


def test_accuracy_is_mode_invariant():
    accs = set()
    for mode in MOD.MODES:
        accs.add(envelope(str(EXAMPLE), "--normalize", mode)["accuracy_raw"])
    assert len(accs) == 1


# --- NORMALIZATION LAW ------------------------------------------------------

@pytest.mark.parametrize("mode", ["row", "col"])
def test_shares_sum_to_one_hundred_per_line(mode):
    env = envelope(str(EXAMPLE), "--normalize", mode)
    denoms = env["row_totals"] if mode == "row" else env["col_totals"]
    for i in range(len(env["labels"])):
        if not denoms[i]:
            continue
        cells = [c for c in env["cells"]
                 if (c["r"] == i if mode == "row" else c["c"] == i)
                 and c["share_raw"] is not None]
        total = sum(c["share_raw"] for c in cells)
        assert total == pytest.approx(100.0, abs=0.05)


def test_total_shares_sum_to_one_hundred():
    env = envelope(str(EXAMPLE), "--normalize", "total")
    total = sum(c["share_raw"] for c in env["cells"] if c["share_raw"] is not None)
    assert total == pytest.approx(100.0, abs=0.05)


def test_none_mode_has_no_shares():
    env = envelope(str(EXAMPLE), "--normalize", "none")
    assert all(c["share"] is None and c["share_raw"] is None for c in env["cells"])
    assert [c["display"] for c in env["cells"]] == \
        [float(x) for r in env["counts"] for x in r]


def test_rounding_law(env_row):
    for c in env_row["cells"]:
        if c["share"] is None:
            assert c["share_raw"] is None
            continue
        assert c["share"] == round(c["share_raw"], 1)


def test_mode_is_named_everywhere():
    page = run(str(EXAMPLE), "--normalize", "col").stdout
    assert "normalized by <code>col</code>" in page
    assert "share of the column (precision view)" in page
    assert "columns = <b>predicted</b>" in page
    assert "column" in envelope(str(EXAMPLE), "--normalize", "col")["legend_caption"]


def test_bad_mode_is_usage_error():
    out = run(str(EXAMPLE), "--normalize", "diagonal")
    assert out.returncode == 2


# --- ZERO-DENOMINATOR LAW ---------------------------------------------------

def test_zero_row_renders_em_dash(env_row, page_row):
    zero_cells = [c for c in env_row["cells"] if c["r"] == 3]
    assert all(c["share"] is None for c in zero_cells)
    assert page_row.count("\u2014") >= len(zero_cells) + 1


def test_zero_column_renders_em_dash():
    env = envelope(str(EXAMPLE), "--normalize", "col")
    assert all(c["share"] is None for c in env["cells"] if c["c"] == 3)
    assert env["col_totals"][3] == 0


def test_all_zero_matrix_is_rc3(tmp_path):
    out = run(str(write_csv(tmp_path, "actual,a,b\na,0,0\nb,0,0\n")))
    assert out.returncode == 3 and "cm:empty_matrix" in out.stderr


# --- CONTRAST LAW -----------------------------------------------------------

@pytest.mark.parametrize("mode", MOD.MODES)
def test_every_cell_clears_aa(mode):
    env = envelope(str(EXAMPLE), "--normalize", mode)
    assert env["contrast"]["min_ratio_text_vs_cell"] >= 4.5
    for c in env["cells"]:
        assert c["ratio_text_vs_cell"] >= 4.5
        assert c["ratio_text_vs_bg"] >= 4.5


def test_label_colour_is_the_better_candidate():
    env = envelope(str(EXAMPLE), "--normalize", "row")
    for c in env["cells"]:
        light = MOD.contrast(MOD.TEXT_LIGHT, c["fill"])
        dark = MOD.contrast(MOD.TEXT_DARK, c["fill"])
        assert c["text"] == (MOD.TEXT_LIGHT if light >= dark else MOD.TEXT_DARK)


def test_ramp_is_monotone_and_pinned_at_the_ends():
    lums = [MOD.luminance(MOD.ramp(t / 20.0)) for t in range(21)]
    assert all(b >= a - 1e-9 for a, b in zip(lums, lums[1:]))
    assert MOD.ramp(0.0) == MOD.RAMP_LOW and MOD.ramp(1.0) == MOD.RAMP_HIGH
    assert MOD.ramp(-3) == MOD.RAMP_LOW and MOD.ramp(9) == MOD.RAMP_HIGH


def test_non_text_contrast_floor():
    env = envelope(str(EXAMPLE))
    assert env["contrast"]["border_vs_bg"] >= 3.0
    assert env["contrast"]["ramp_high_vs_bg"] >= 3.0


# --- DIAGONAL / MARGINAL / BIN LAWS -----------------------------------------

def test_diagonal_marker_painted_and_named(page_row):
    assert page_row.count('stroke-width="3"') == 5   # 4 diagonal cells + legend key
    assert "inset stroke = correct (on the diagonal)" in page_row


def test_margins_and_footer_painted(page_row):
    assert page_row.count(">50<") >= 3      # three row totals of 50
    assert ">51<" in page_row and ">47<" in page_row and ">52<" in page_row
    assert "n = 150" in page_row and "accuracy = 82.7%" in page_row
    assert "macro F1 = 82.6%" in page_row


def test_bin_law_ranges_and_swatch_colours():
    env = envelope(str(EXAMPLE), "--normalize", "row")
    bins = env["legend_bins"]
    assert len(bins) == MOD.LEGEND_BINS
    assert all("\u2013" in b["label"] for b in bins)
    tops = [float(b["label"].split("\u2013")[1].rstrip("%")) for b in bins]
    assert tops == sorted(tops)
    assert tops[-1] == max(c["display"] for c in env["cells"])
    for b in bins:
        top = float(b["label"].split("\u2013")[1].rstrip("%"))
        assert b["fill"] == MOD.ramp(top / 100.0)


def test_none_mode_bins_tile_the_count_span():
    env = envelope(str(EXAMPLE), "--normalize", "none")
    bins = env["legend_bins"]
    assert int(bins[0]["label"].split("\u2013")[0]) == 0
    assert int(bins[-1]["label"].split("\u2013")[1]) == env["max_cell"]
    assert bins[-1]["fill"] == MOD.RAMP_HIGH


# --- DOCUMENT-ORDER LAW ------------------------------------------------------

def test_labels_keep_csv_order_in_the_picture():
    page = run(str(EXAMPLE)).stdout
    pos = [page.index(">label_%s<" % s) for s in "abcd"]
    assert pos == sorted(pos)


def test_table_headers_keep_csv_order(page_row):
    pos = [page_row.index("<th>label_%s</th>" % s) for s in "abcd"]
    assert pos == sorted(pos)


# --- ACCESSIBILITY LAW -------------------------------------------------------

def test_svg_root_and_first_children(page_row):
    svg = page_row[page_row.index("<svg"):page_row.index("</svg>")]
    assert 'role="img"' in svg and "aria-label=" in svg
    body = svg.split(">", 1)[1]
    assert body.lstrip().startswith("<title>")
    assert body.index("<title>") < body.index("<desc>")


def test_every_cell_has_its_own_title(page_row):
    assert page_row.count("<g><title>actual ") == 16
    assert "actual label_a, predicted label_b: 5" in page_row


def test_data_table_twin_lists_every_cell(page_row):
    assert "42 (84.0%)" in page_row
    assert page_row.count("(84.0%)") >= 1
    assert "row total" in page_row and "col total" in page_row


def test_xml_escaping(tmp_path):
    p = write_csv(tmp_path, "actual,a&b,c\na&b,1,2\nc,3,4\n")
    page = run(str(p)).stdout
    assert "a&amp;b" in page and "<title>a&amp;b</title>" in page


# --- TRAP LAW ----------------------------------------------------------------

def test_small_row_flagged(env_row):
    assert env_row["trap"]["flagged"] is True
    assert env_row["trap"]["small_row_flag"] is True
    assert "under 30" in env_row["trap"]["note"]


def test_balanced_matrix_not_flagged(tmp_path):
    p = write_csv(tmp_path, "actual,a,b\na,60,10\nb,10,60\n")
    env = json.loads(run(str(p), "--json").stdout)
    assert env["trap"]["flagged"] is False
    assert env["trap"]["note"] == MOD.EM_DASH
    assert 'class="flag"' not in run(str(p)).stdout


def test_extreme_imbalance_flagged_with_span(tmp_path):
    rows = ["actual,a,b,c", "a,200,5,5", "b,4,4,4", "c,4,4,4"]
    p = write_csv(tmp_path, "\n".join(rows) + "\n")
    env = json.loads(run(str(p), "--json").stdout)
    assert env["trap"]["flagged"] is True
    assert "span" in env["trap"]["note"]
    assert env["trap"]["imbalance_ratio"] == pytest.approx(210 / 12.0, abs=0.1)


def test_comparison_table_always_present(page_row):
    assert "Same counts, four normalizations" in page_row
    for head in ("row share", "column share", "total share"):
        assert "<th>%s</th>" % head in page_row


# --- PRINT / ZERO-EXTERNAL-REF / DETERMINISM ---------------------------------

@pytest.mark.parametrize("mode", MOD.MODES)
def test_print_block_always(mode):
    page = run(str(EXAMPLE), "--normalize", mode).stdout
    assert "@media print" in page
    assert "body{background:#fff" in page


@pytest.mark.parametrize("mode", MOD.MODES)
def test_zero_external_refs(mode):
    page = run(str(EXAMPLE), "--normalize", mode).stdout
    for token in ("<script", "<link", "src=", "@import", "url(", "xmlns", "http"):
        assert token not in page


def test_determinism_byte_identical(tmp_path):
    run(str(EXAMPLE), "--out", str(tmp_path / "a.html"))
    run(str(EXAMPLE), "--out", str(tmp_path / "b.html"))
    assert (tmp_path / "a.html").read_bytes() == (tmp_path / "b.html").read_bytes()
    run(str(EXAMPLE), "--out", str(tmp_path / "c.html"),
        "--results", str(tmp_path / "c.json"))
    run(str(EXAMPLE), "--out", str(tmp_path / "d.html"),
        "--results", str(tmp_path / "d.json"))
    assert (tmp_path / "c.json").read_bytes() == (tmp_path / "d.json").read_bytes()


def test_stdout_matches_the_file(tmp_path):
    path = tmp_path / "e.html"
    run(str(EXAMPLE), "--out", str(path))
    assert run(str(EXAMPLE)).stdout == path.read_text()


def test_check_mode(tmp_path):
    committed = tmp_path / "c.html"
    assert run(str(EXAMPLE), "--out", str(committed), "--check",
               str(committed)).returncode == 0
    committed.write_text(committed.read_text() + " ")
    out = run(str(EXAMPLE), "--check", str(committed))
    assert out.returncode == 1 and "cm:check_drift" in out.stderr


def test_json_mode_suppresses_html():
    out = run(str(EXAMPLE), "--json")
    assert "<svg" not in out.stdout
    env = json.loads(out.stdout)
    assert env["schema"] == MOD.SCHEMA
    assert env["normalize"] == "row"


def test_laws_and_sources_are_pinned():
    assert len(MOD.LAWS) == 15
    for name in ("CSV LAW", "ORIENTATION LAW", "NORMALIZATION LAW",
                 "ZERO-DENOMINATOR LAW", "CONTRAST LAW", "DIAGONAL LAW",
                 "MARGINAL LAW", "BIN LAW", "DOCUMENT-ORDER LAW",
                 "ACCESSIBILITY LAW", "TRAP LAW", "PRINT LAW",
                 "ZERO-EXTERNAL-REF LAW", "DETERMINISM LAW", "RC LAW"):
        assert any(law.startswith(name) for law in MOD.LAWS)
    assert len(MOD.SOURCES) == 4
    assert all(s.startswith("https://") for s in MOD.SOURCES)


def test_results_envelope_shape(tmp_path):
    res = tmp_path / "r.json"
    run(str(EXAMPLE), "--out", str(tmp_path / "h.html"), "--results", str(res))
    env = json.loads(res.read_text())
    for key in ("schema", "source", "n", "labels", "counts", "row_totals",
                "col_totals", "accuracy", "accuracy_raw", "cells", "per_class",
                "macro_f1_raw", "trap", "contrast", "laws", "sources",
                "legend_bins", "legend_caption", "max_cell", "trace"):
        assert key in env
    assert len(env["cells"]) == 16
    assert not any(k.startswith("_") for k in env)