#!/usr/bin/env python3
"""Pins for tools/csv_reliability_curve_html.py (wave 110).

Behavioural invariants only: CSV laws, the calibration statistics, the
zero-CDN law, the accessibility structure, the paint order, the
rounding single-source-of-truth, and determinism. No source-text pins.
"""
from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import csv_reliability_curve_html as crc  # noqa: E402

TOOL = Path(__file__).resolve().parent / "csv_reliability_curve_html.py"
EXAMPLE = Path(__file__).resolve().parent / "csv_reliability_curve_example.csv"

HEADER = ["bin", "mean_confidence", "observed_accuracy", "n_samples"]


def write_csv(tmp_path: Path, rows, header=HEADER, name="b.csv") -> Path:
    p = tmp_path / name
    with p.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        for r in rows:
            w.writerow(r)
    return p


def run(argv):
    return subprocess.run([sys.executable, str(TOOL), *argv],
                          capture_output=True, text=True)


# --------------------------------------------------------------- CSV law
def test_example_fixture_parses_ten_bins():
    rows, errors = crc.read_csv(EXAMPLE)
    assert errors == []
    assert len(rows) == 10
    assert [r["bin"] for r in rows][0] == "b00-10"
    assert sum(r["n_samples"] for r in rows) == 925


def test_header_is_order_and_case_insensitive(tmp_path):
    p = write_csv(tmp_path, [["10", "0.5", "x", "0.5"]],
                  header=["N_Samples", "Observed_Accuracy", "BIN",
                          "mean_confidence"])
    rows, errors = crc.read_csv(p)
    assert errors == []
    assert rows == [{"bin": "x", "mean_confidence": 0.5,
                     "observed_accuracy": 0.5, "n_samples": 10}]


def test_header_whitespace_is_stripped(tmp_path):
    p = write_csv(tmp_path, [["x", "0.5", "0.5", "10"]],
                  header=["  bin ", " mean_confidence", "observed_accuracy ",
                          "n_samples  "])
    assert crc.read_csv(p)[1] == []


@pytest.mark.parametrize("header", [
    ["bin", "mean_confidence", "observed_accuracy"],          # missing col
    ["bin", "mean_confidence", "observed_accuracy", "n_samples", "extra"],
    ["bin", "bin", "mean_confidence", "observed_accuracy", "n_samples"],
])
def test_bad_header_is_rejected(tmp_path, header):
    p = write_csv(tmp_path, [["x", "0.5", "0.5", "10"]], header=header)
    rows, errors = crc.read_csv(p)
    assert rows == []
    assert len(errors) == 1
    assert "header must contain exactly" in errors[0]


def test_header_only_csv_is_valid_and_empty(tmp_path):
    p = write_csv(tmp_path, [])
    rows, errors = crc.read_csv(p)
    assert rows == [] and errors == []


def test_empty_file_is_an_error(tmp_path):
    p = tmp_path / "empty.csv"
    p.write_text("", encoding="utf-8")
    assert "empty CSV" in crc.read_csv(p)[1][0]


def test_bom_is_tolerated(tmp_path):
    p = tmp_path / "bom.csv"
    p.write_bytes(b"\xef\xbb\xbf" + ",".join(HEADER).encode() + b"\nx,0.5,0.5,10\n")
    rows, errors = crc.read_csv(p)
    assert errors == [] and len(rows) == 1


def test_non_utf8_is_rejected(tmp_path):
    p = tmp_path / "latin.csv"
    p.write_bytes(b"bin,mean_confidence,observed_accuracy,n_samples\n\xff,0.5,0.5,10\n")
    assert "non-UTF-8" in crc.read_csv(p)[1][0]


def test_missing_file_is_rejected(tmp_path):
    assert "not a file" in crc.read_csv(tmp_path / "nope.csv")[1][0]


@pytest.mark.parametrize("row,needle", [
    (["", "0.5", "0.5", "10"], "empty bin label"),
    (["x", "abc", "0.5", "10"], "not a plain float"),
    (["x", "0.5", "abc", "10"], "not a plain float"),
    (["x", "1.5", "0.5", "10"], "outside [0, 1]"),
    (["x", "-0.1", "0.5", "10"], "outside [0, 1]"),
    (["x", "0.5", "1.2", "10"], "outside [0, 1]"),
    (["x", "nan", "0.5", "10"], "not finite"),
    (["x", "0.5", "inf", "10"], "not finite"),
    (["x", "0.5", "0.5", "0"], "positive integer"),
    (["x", "0.5", "0.5", "-3"], "positive integer"),
    (["x", "0.5", "0.5", "40.0"], "positive integer"),
    (["x", "0.5", "0.5", "4e1"], "positive integer"),
    (["x", "0.5", "0.5", "+5"], "positive integer"),
    (["x", "0.5", "0.5", "10.5"], "positive integer"),
    (["x", "0.5", "0.5", "abc"], "positive integer"),
])
def test_row_law_violations_carry_the_data_row_number(tmp_path, row, needle):
    p = write_csv(tmp_path, [["ok", "0.5", "0.5", "10"], row])
    rows, errors = crc.read_csv(p)
    assert rows == [{"bin": "ok", "mean_confidence": 0.5,
                     "observed_accuracy": 0.5, "n_samples": 10}]
    assert len(errors) == 1
    assert errors[0].startswith("row 2:")
    assert needle in errors[0]


def test_short_data_row_reads_missing_cells_as_empty(tmp_path):
    p = write_csv(tmp_path, [["x", "0.5", "0.5"]])
    errors = crc.read_csv(p)[1]
    assert len(errors) == 1 and "n_samples" in errors[0]


def test_duplicate_bin_label_is_rejected(tmp_path):
    p = write_csv(tmp_path, [["x", "0.5", "0.5", "10"],
                             ["x", "0.6", "0.6", "20"]])
    errors = crc.read_csv(p)[1]
    assert len(errors) == 1 and "duplicate bin 'x'" in errors[0]


def test_duplicate_case_differs_only_if_label_differs(tmp_path):
    """Bin labels are case-SENSITIVE: 'X' and 'x' are two bins (law)."""
    p = write_csv(tmp_path, [["X", "0.5", "0.5", "10"],
                             ["x", "0.6", "0.6", "20"]])
    assert crc.read_csv(p)[1] == []


def test_boundary_values_zero_and_one_are_legal(tmp_path):
    p = write_csv(tmp_path, [["lo", "0", "0", "1"], ["hi", "1", "1", "1"]])
    rows, errors = crc.read_csv(p)
    assert errors == []
    assert rows[0]["mean_confidence"] == 0.0
    assert rows[1]["observed_accuracy"] == 1.0


def test_non_ascii_digit_n_samples_is_rejected(tmp_path):
    """'²' isdigit() but not isdecimal(): int() would raise ValueError."""
    p = write_csv(tmp_path, [["x", "0.5", "0.5", "²"]])
    rows, errors = crc.read_csv(p)
    assert rows == [] and len(errors) == 1


# ------------------------------------------------------- calibration law
def _bins(specs):
    return [{"bin": b, "mean_confidence": c, "observed_accuracy": a,
             "n_samples": n} for b, c, a, n in specs]


def test_gap_is_accuracy_minus_confidence_and_direction_follows():
    env = crc.calibrate(_bins([("u", 0.4, 0.6, 10), ("o", 0.8, 0.5, 10),
                               ("c", 0.3, 0.3, 10)]))
    got = {b["bin"]: (b["gap"], b["direction"]) for b in env["bins"]}
    assert got["u"] == (0.2, "underconfident")
    assert got["o"] == (-0.3, "overconfident")
    assert got["c"] == (0.0, "calibrated")


def test_ece_is_sample_weighted_l1():
    env = crc.calibrate(_bins([("a", 0.5, 0.4, 75), ("b", 0.9, 0.5, 25)]))
    # 0.75*0.1 + 0.25*0.4 = 0.075 + 0.1 = 0.175
    assert env["ece"] == pytest.approx(0.175)


def test_mce_is_max_abs_gap():
    env = crc.calibrate(_bins([("a", 0.5, 0.4, 75), ("b", 0.9, 0.5, 25)]))
    assert env["mce"] == pytest.approx(0.4)


def test_ece_never_exceeds_mce_and_mce_never_exceeds_one():
    env = crc.calibrate(_bins([("a", 0.0, 1.0, 5), ("b", 0.5, 0.5, 5)]))
    assert env["ece"] <= env["mce"] <= 1.0


def test_perfect_calibration_gives_zero_ece_and_mce():
    env = crc.calibrate(_bins([("a", 0.2, 0.2, 10), ("b", 0.9, 0.9, 10)]))
    assert env["ece"] == 0.0 and env["mce"] == 0.0


def test_weighted_means_are_sample_weighted_not_unweighted():
    env = crc.calibrate(_bins([("a", 0.0, 0.0, 90), ("b", 1.0, 1.0, 10)]))
    assert env["weighted_mean_confidence"] == pytest.approx(0.1)
    assert env["weighted_observed_accuracy"] == pytest.approx(0.1)


def test_weights_sum_to_one():
    env = crc.calibrate(crc.read_csv(EXAMPLE)[0])
    assert sum(b["weight"] for b in env["bins"]) == pytest.approx(1.0)


def test_max_abs_gap_bin_names_the_largest_gap():
    env = crc.calibrate(_bins([("a", 0.5, 0.4, 10), ("b", 0.9, 0.5, 10)]))
    assert env["max_abs_gap_bin"] == "b"


def test_max_abs_gap_tie_resolves_to_first_document_order():
    env = crc.calibrate(_bins([("first", 0.5, 0.4, 10),
                               ("second", 0.7, 0.6, 10)]))
    assert env["max_abs_gap_bin"] == "first"


def test_empty_bins_yield_none_statistics_not_zeros():
    env = crc.calibrate([])
    assert env["n_bins"] == 0 and env["n_samples"] == 0
    for key in ("ece", "mce", "weighted_mean_confidence",
                "weighted_observed_accuracy", "max_abs_gap_bin"):
        assert env[key] is None


def test_envelope_schema_is_the_declared_constant():
    assert crc.calibrate([])["schema"] == "l3-portfolio/csv-reliability-curve/v1"


def test_direction_of_sign_convention():
    assert crc.direction_of(0.01) == "underconfident"
    assert crc.direction_of(-0.01) == "overconfident"
    assert crc.direction_of(0.0) == "calibrated"


def test_dominant_direction_is_weight_majority():
    bins = crc.calibrate(_bins([("a", 0.5, 0.4, 90), ("b", 0.5, 0.6, 10)]))["bins"]
    assert crc.dominant_direction(bins) == "overconfident"


def test_dominant_direction_of_no_bins():
    assert crc.dominant_direction([]) == "no bins"


# ------------------------------------------------------------ HTML laws
@pytest.fixture()
def doc():
    env = crc.calibrate(crc.read_csv(EXAMPLE)[0])
    return crc.render(env, crc.DEFAULT_TITLE, 640, 520)


def test_zero_cdn_law(doc):
    for token in ("<link", "src=", "@import", "<script",
                  "http://", "https://", "xmlns"):
        assert token not in doc, f"forbidden token {token!r} present"


def test_document_is_a_complete_html_page(doc):
    assert doc.startswith("<!DOCTYPE html>")
    assert '<html lang="en">' in doc
    assert "<main>" in doc and "</html>" in doc


def test_svg_is_aria_labelled_with_title_and_desc(doc):
    assert 'role="img"' in doc
    assert "aria-label=" in doc
    assert "<desc>" in doc and "</desc>" in doc
    assert "<title>" in doc


def test_table_fallback_carries_scope_headers_and_caption(doc):
    assert "<caption>" in doc
    assert doc.count('scope="col"') == 7
    assert doc.count('scope="row"') == 10


def test_figcaption_reports_bins_samples_ece_mce(doc):
    cap = doc.split("<figcaption>")[1].split("</figcaption>")[0]
    assert "10 bins" in cap and "925 samples" in cap
    assert "ECE 0.1166" in cap and "MCE 0.1800" in cap
    assert "overconfident" in cap


def test_both_axes_are_the_fixed_unit_square(doc):
    assert doc.count('<line class="crc-grid"') == 10
    for v in ("0", "0.25", "0.5", "0.75", "1"):
        assert f">{v}</text>" in doc


def test_diagonal_runs_corner_to_corner(doc):
    # x1/y1 = (0,0) bottom-left, x2/y2 = (1,1) top-right in plot space
    assert ('<line class="crc-diag" x1="64.00" y1="464.00" '
            'x2="616.00" y2="36.00"/>') in doc


def test_one_gap_connector_per_bin(doc):
    assert doc.count('class="crc-gap-over"') == 10
    assert doc.count('class="crc-gap-under"') == 0


def test_one_marker_per_bin_with_a_tooltip(doc):
    assert doc.count('class="crc-pt-over"') == 10
    # 12 = head <title> + svg root <title> + 10 marker <title> children.
    assert doc.count("<title>") == 12


def test_polyline_present_for_two_or_more_bins(doc):
    assert '<polyline class="crc-line"' in doc


def test_polyline_absent_for_one_bin():
    env = crc.calibrate(_bins([("only", 0.5, 0.4, 10)]))
    doc = crc.render(env, crc.DEFAULT_TITLE, 640, 520)
    assert "<polyline" not in doc
    assert doc.count('class="crc-pt-over"') == 1


def test_paint_order_grid_before_axis_before_diagonal_before_markers(doc):
    """Paint order is read on the ELEMENTS, not on the first textual
    mention: the <style> block declares every class up front, so
    doc.index('crc-pt-over') would find the CSS rule, not the marker."""
    svg = doc[doc.index("<svg"):doc.index("</svg>")]
    body = svg[svg.index("</style>"):]          # skip the class declarations
    order = ["crc-grid", "crc-axis", "crc-diag", "crc-gap-over",
             "crc-line", "crc-pt-over"]
    positions = [body.index(tok) for tok in order]
    assert positions == sorted(positions), dict(zip(order, positions))


def test_gap_connector_spans_from_diagonal_to_marker(doc):
    """Connector for a bin must run (conf, conf) -> (conf, acc), so its
    x1 == x2 and its length is the |gap| — the visible gap is geometry,
    never a colour alone."""
    import re
    conn = re.search(r'<line class="crc-gap-over" x1="([\d.]+)" '
                     r'y1="([\d.]+)" x2="([\d.]+)" y2="([\d.]+)"/>', doc)
    x1, y1, x2, y2 = (float(g) for g in conn.groups())
    assert x1 == x2
    assert y2 > y1            # overconfident: accuracy below the diagonal


def test_markers_are_sorted_by_confidence_ascending():
    """Unsorted input must still render an x-ascending polyline."""
    env = crc.calibrate(_bins([("hi", 0.9, 0.5, 10), ("lo", 0.1, 0.05, 10)]))
    doc = crc.render(env, crc.DEFAULT_TITLE, 640, 520)
    import re
    pts = re.search(r'points="([^"]+)"', doc).group(1).split()
    xs = [float(p.split(",")[0]) for p in pts]
    assert xs == sorted(xs)


def test_html_is_escaped_in_labels_and_title():
    env = crc.calibrate(_bins([("<b>&x", 0.5, 0.4, 10)]))
    doc = crc.render(env, "T <i>", 640, 520)
    assert "&lt;b&gt;&amp;x" in doc
    assert "T &lt;i&gt;" in doc
    assert "<b>&x" not in doc


def test_displayed_numbers_come_from_the_envelope(doc):
    env = crc.calibrate(crc.read_csv(EXAMPLE)[0])
    for b in env["bins"]:
        assert f"<td>{b['gap']:.4f}</td>" in doc
        assert f"<td>{b['mean_confidence']:.2f}</td>" in doc


def test_contrast_pairs_clear_wcag_aa():
    """Recompute every declared text/fill pair against both surfaces."""
    def lum(hexcol):
        def f(c):
            return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

        r, g, b = (int(hexcol[i:i + 2], 16) / 255 for i in (1, 3, 5))
        return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)

    def ratio(a, b):
        la, lb = sorted((lum(a), lum(b)), reverse=True)
        return (la + 0.05) / (lb + 0.05)

    for surface in (crc.BG, crc.PANEL):
        for fg in (crc.TEXT, crc.MUTED, crc.UNDER, crc.OVER,
                   crc.EXACT, crc.ACCENT):
            assert ratio(fg, surface) >= 4.5, (fg, surface)


# ------------------------------------------------------------------- CLI
def test_cli_renders_to_stdout_with_rc_0():
    proc = run([str(EXAMPLE)])
    assert proc.returncode == 0
    assert proc.stdout.startswith("<!DOCTYPE html>")


def test_cli_json_payload_shape():
    proc = run([str(EXAMPLE), "--json"])
    assert proc.returncode == 0
    payload = json.loads(proc.stdout)
    assert payload["n_bins"] == 10 and payload["n_samples"] == 925
    assert payload["ece"] == pytest.approx(0.116595)
    assert set(payload["bins"][0]) == {
        "bin", "mean_confidence", "observed_accuracy", "n_samples",
        "weight", "gap", "direction"}


def test_cli_json_csv_field_is_the_basename_only(tmp_path):
    """Relocatable-envelope law: an absolute path must never be
    committed into the artefact."""
    copied = tmp_path / "moved.csv"
    copied.write_bytes(EXAMPLE.read_bytes())
    proc = run([str(copied), "--json"])
    payload = json.loads(proc.stdout)
    assert payload["csv"] == "moved.csv"
    assert "/" not in payload["csv"]


def test_cli_is_byte_identical_regardless_of_input_location(tmp_path):
    copied = tmp_path / "moved.csv"
    copied.write_bytes(EXAMPLE.read_bytes())
    a = run([str(EXAMPLE), "--out", str(tmp_path / "a.html")])
    b = run([str(copied), "--out", str(tmp_path / "b.html")])
    assert a.returncode == b.returncode == 0
    assert (tmp_path / "a.html").read_bytes() == (tmp_path / "b.html").read_bytes()


def test_cli_is_deterministic_across_runs(tmp_path):
    out = tmp_path / "d.html"
    run([str(EXAMPLE), "--out", str(out)])
    first = out.read_bytes()
    run([str(EXAMPLE), "--out", str(out)])
    assert out.read_bytes() == first


def test_cli_out_creates_parent_directories(tmp_path):
    out = tmp_path / "deep" / "nested" / "p.html"
    assert run([str(EXAMPLE), "--out", str(out)]).returncode == 0
    assert out.is_file()


def test_cli_title_override(tmp_path):
    out = tmp_path / "t.html"
    run([str(EXAMPLE), "--title", "Custom & title", "--out", str(out)])
    assert "Custom &amp; title" in out.read_text()


def test_cli_rc_1_on_csv_law_violation(tmp_path):
    p = write_csv(tmp_path, [["x", "2.0", "0.5", "10"]])
    proc = run([str(p)])
    assert proc.returncode == 1
    assert "outside [0, 1]" in proc.stderr


def test_cli_rc_1_on_missing_file(tmp_path):
    proc = run([str(tmp_path / "nope.csv")])
    assert proc.returncode == 1 and "not a file" in proc.stderr


def test_cli_rc_2_on_bad_flag():
    proc = run([str(EXAMPLE), "--nope"])
    assert proc.returncode == 2


def test_cli_header_only_csv_renders_an_empty_curve(tmp_path):
    p = write_csv(tmp_path, [])
    proc = run([str(p), "--json"])
    assert proc.returncode == 0
    payload = json.loads(proc.stdout)
    assert payload["n_bins"] == 0 and payload["ece"] is None
    assert '<polyline' not in run([str(p)]).stdout


def test_render_never_leaks_the_input_path(tmp_path):
    copied = tmp_path / "moved.csv"
    copied.write_bytes(EXAMPLE.read_bytes())
    doc = run([str(copied)]).stdout
    assert str(tmp_path) not in doc
    assert "/home/" not in doc
