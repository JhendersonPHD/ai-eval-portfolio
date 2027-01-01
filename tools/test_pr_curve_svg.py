"""Unit tests for tools/pr_curve_svg.py — pinned AP values, CSV contract,
accessibility structure, determinism, gates, and error exits."""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import pr_curve_svg as pcs  # noqa: E402

NS = "{http://www.w3.org/2000/svg}"


def _pairs(scores_labels):
    return [(float(s), int(y)) for s, y in scores_labels]


@pytest.fixture()
def a_csv(tmp_path):
    f = tmp_path / "modelA.csv"
    f.write_text("score,label\n0.9,1\n0.8,0\n0.6,1\n0.4,1\n")
    return str(f)


@pytest.fixture()
def b_csv(tmp_path):
    f = tmp_path / "modelB.csv"
    f.write_text("score,label\n0.5,yes\n0.5,no\n0.5,no\n")
    return str(f)


# ---------------------------------------------------------------- AP math
def test_ap_hand_pinned_no_ties():
    # positive-rank precisions 1, 2/3, 3/4 -> AP = 29/36
    pairs = _pairs([(0.9, 1), (0.8, 0), (0.6, 1), (0.4, 1)])
    _, ap, prev, n_pos, n = pcs.curve_points(pairs)
    assert ap == pytest.approx(29 / 36)
    assert ap == pytest.approx(pcs.mean_precision_at_rank(pairs))
    assert (prev, n_pos, n) == (0.75, 3, 4)


def test_ap_all_tied_equals_prevalence():
    pairs = _pairs([(0.5, 1), (0.5, 0), (0.5, 0)])
    _, ap, prev, _, _ = pcs.curve_points(pairs)
    assert ap == pytest.approx(prev) == pytest.approx(1 / 3)
    assert ap == pytest.approx(pcs.mean_precision_at_rank(pairs))


def test_ap_perfect_and_worst():
    perfect = _pairs([(0.9, 1), (0.8, 1), (0.2, 0), (0.1, 0)])
    _, ap, _, _, _ = pcs.curve_points(perfect)
    assert ap == pytest.approx(1.0)
    worst = _pairs([(0.9, 0), (0.8, 0), (0.2, 1), (0.1, 1)])
    _, ap_w, _, _, _ = pcs.curve_points(worst)
    assert ap_w == pytest.approx(5 / 12)  # (1/3 + 1/2) / 2
    assert ap_w == pytest.approx(pcs.mean_precision_at_rank(worst))


def test_ap_mixed_ties_both_derivations_agree():
    pairs = _pairs([(0.9, 1), (0.7, 0), (0.7, 1), (0.5, 1), (0.5, 0), (0.1, 0)])
    _, ap, _, _, _ = pcs.curve_points(pairs)
    # run ends give positive-rank precisions 1/1, 2/3, 3/5
    assert ap == pytest.approx((1.0 + 2 / 3 + 3 / 5) / 3)
    assert ap == pytest.approx(pcs.mean_precision_at_rank(pairs))


def test_curve_endpoints_and_monotonicity():
    pairs = _pairs([(0.9, 1), (0.8, 0), (0.6, 1), (0.4, 1)])
    points, _, prev, _, _ = pcs.curve_points(pairs)
    assert points[0] == (0.0, 1.0)
    assert points[-1][0] == pytest.approx(1.0)
    assert points[-1][1] == pytest.approx(prev)
    recalls = [r for r, _ in points]
    assert recalls == sorted(recalls)


def test_all_positive_runs_collapse_to_prevalence():
    # trailing all-negative run must still land the curve on (1, prevalence)
    pairs = _pairs([(0.9, 1), (0.1, 0), (0.05, 0)])
    points, ap, prev, _, _ = pcs.curve_points(pairs)
    assert points[-1] == (pytest.approx(1.0), pytest.approx(prev))
    assert ap == pytest.approx(pcs.mean_precision_at_rank(pairs))


def test_no_positives_raises():
    with pytest.raises(pcs.InputError, match="no positive"):
        pcs.curve_points(_pairs([(0.9, 0), (0.1, 0)]))


def test_all_positives_allowed_ap_one():
    pairs = _pairs([(0.9, 1), (0.8, 1)])
    _, ap, prev, n_pos, n = pcs.curve_points(pairs)
    assert (ap, prev, n_pos, n) == (1.0, 1.0, 2, 2)


# ---------------------------------------------------------------- CSV contract
def test_load_header_and_no_header():
    a = pcs.load_csv("score,label\n0.9,1\n0.1,0\n", "x.csv", set())
    b = pcs.load_csv("0.9,1\n0.1,0\n", "y.csv", set())
    assert a == b == [(0.9, 1), (0.1, 0)]


def test_load_semicolon_and_tab_delimiters():
    semi = pcs.load_csv("score;label\n0.9;1\n0.1;0\n", "s.csv", set())
    tabs = pcs.load_csv("score\tlabel\n0.9\t1\n0.1\t0\n", "t.csv", set())
    assert semi == tabs == [(0.9, 1), (0.1, 0)]


def test_load_column_aliases():
    rows = pcs.load_csv("model,probability,truth\nm,0.5,yes\nm,0.2,\n", "a.csv", set())
    assert rows == [(0.5, 1), (0.2, 0)]


def test_load_extra_columns_ignored():
    rows = pcs.load_csv("id,score,label,note\n7,0.9,1,fast\n8,0.1,0,slow\n", "e.csv", set())
    assert rows == [(0.9, 1), (0.1, 0)]


def test_truthy_token_variants():
    for tok in ("1", "true", "TRUE", "yes", "Yes", "pos", "positive", "pass", "+"):
        rows = pcs.load_csv("score,label\n0.9,%s\n0.1,no\n" % tok, "z.csv", set())
        assert rows[0][1] == 1, tok


def test_positive_flag_extends_tokens():
    rows = pcs.load_csv("score,label\n0.9,HIT\n0.1,miss\n", "z.csv", {"hit"})
    assert rows == [(0.9, 1), (0.1, 0)]


def test_blank_lines_and_trailing_newline_ok():
    rows = pcs.load_csv("0.9,1\n\n0.1,0\n\n", "b.csv", set())
    assert rows == [(0.9, 1), (0.1, 0)]


def test_no_header_numeric_first_row_kept():
    rows = pcs.load_csv("0.9,1\n0.1,0\n", "n.csv", set())
    assert len(rows) == 2


def test_error_empty_file():
    with pytest.raises(pcs.InputError, match="empty"):
        pcs.load_csv("   \n", "e.csv", set())


def test_error_header_only():
    with pytest.raises(pcs.InputError, match="header only"):
        pcs.load_csv("score,label\n", "h.csv", set())


def test_error_bad_score_reports_line_number():
    with pytest.raises(pcs.InputError, match="line 3"):
        pcs.load_csv("score,label\n0.9,1\noops,0\n", "bad.csv", set())


def test_error_non_finite_score():
    with pytest.raises(pcs.InputError, match="finite"):
        pcs.load_csv("score,label\ninf,1\n0.1,0\n", "i.csv", set())


def test_error_short_row():
    with pytest.raises(pcs.InputError, match=">=2 columns"):
        pcs.load_csv("0.9,1\n0.8\n", "s.csv", set())


def test_error_half_named_header():
    with pytest.raises(pcs.InputError, match="not both"):
        pcs.load_csv("score,model\n0.9,m1\n", "m.csv", set())


# ---------------------------------------------------------------- CLI exits
def test_cli_happy_stdout_svg(a_csv, capsys):
    assert pcs.main([a_csv]) == 0
    out = capsys.readouterr().out
    assert out.startswith("<svg") and out.rstrip().endswith("</svg>")


def test_cli_out_file_and_quiet(a_csv, capsys, tmp_path):
    svg = tmp_path / "pr.svg"
    assert pcs.main([a_csv, "--out", str(svg)]) == 0
    assert svg.read_text().startswith("<svg")
    assert capsys.readouterr().out == ""


def test_cli_missing_file_rc2(capsys):
    assert pcs.main(["/nonexistent/w513.csv"]) == 2
    assert "no such file" in capsys.readouterr().err


def test_cli_no_positives_rc2(capsys, tmp_path):
    f = tmp_path / "np.csv"
    f.write_text("score,label\n0.9,0\n0.1,0\n")
    assert pcs.main([str(f)]) == 2
    assert "no positive" in capsys.readouterr().err


def test_cli_protected_input_rc2(capsys):
    assert pcs.main(["/home/jonathon/ZWork/secret.csv"]) == 2
    assert "protected" in capsys.readouterr().err


def test_cli_protected_out_rc2(a_csv, capsys):
    assert pcs.main([a_csv, "--out", "/home/jonathon/ZWork/x.svg"]) == 2
    assert "protected" in capsys.readouterr().err


def test_cli_stdin_dash(monkeypatch, capsys):
    import io
    monkeypatch.setattr(sys, "stdin", io.StringIO("score,label\n0.9,1\n0.1,0\n"))
    assert pcs.main(["-", "--json"]) == 0
    body = json.loads(capsys.readouterr().out)
    assert body["series"][0]["name"] == "stdin"


def test_cli_double_stdin_rc2(capsys):
    assert pcs.main(["-", "-"]) == 2
    assert "only once" in capsys.readouterr().err


def test_cli_bad_baseline_rc2(a_csv, capsys):
    assert pcs.main([a_csv, "--baseline", "wat"]) == 2


def test_cli_baseline_out_of_range_rc2(a_csv, capsys):
    assert pcs.main([a_csv, "--baseline", "1.5"]) == 2


def test_cli_bad_decimate_rc2(a_csv, capsys):
    assert pcs.main([a_csv, "--decimate", "0"]) == 2


# ---------------------------------------------------------------- gates
def test_min_auc_gate_pass_and_fail(a_csv, capsys, tmp_path):
    out = str(tmp_path / "g.svg")
    assert pcs.main([a_csv, "--min-auc", "0.8", "--out", out]) == 0
    assert pcs.main([a_csv, "--min-auc", "0.9", "--out", out]) == 1
    assert "gate" in capsys.readouterr().err


def test_min_auc_multi_series_worst_wins(a_csv, b_csv, tmp_path):
    # modelB AP=1/3 drags the worst series below 0.5
    assert pcs.main([a_csv, b_csv, "--min-auc", "0.5",
                     "--out", str(tmp_path / "g2.svg")]) == 1


# ---------------------------------------------------------------- JSON
def test_json_shape_and_values(a_csv, capsys):
    assert pcs.main([a_csv, "--json"]) == 0
    body = json.loads(capsys.readouterr().out)
    assert body["schema"] == "l3-portfolio/pr-curve-svg/v1"
    assert body["version"] == pcs.VERSION
    s = body["series"][0]
    assert s["name"] == "modelA" and s["ap"] == pytest.approx(29 / 36, abs=1e-6)
    assert s["n_pos"] == 3 and s["n"] == 4 and s["prevalence"] == 0.75
    assert s["points"] == 5


def test_json_multi_series_names(a_csv, b_csv, capsys):
    assert pcs.main([a_csv, b_csv, "--json", "--name", "alpha", "--name", "beta"]) == 0
    body = json.loads(capsys.readouterr().out)
    assert [s["name"] for s in body["series"]] == ["alpha", "beta"]


# ---------------------------------------------------------------- SVG structure
def _svg_of(argv, capsys):
    assert pcs.main(argv) == 0
    return capsys.readouterr().out


def test_svg_a11y_wiring(a_csv, capsys):
    svg = _svg_of([a_csv], capsys)
    root = ET.fromstring(svg)
    assert root.get("role") == "img"
    assert root.get("aria-labelledby") == "t" and root.get("aria-describedby") == "d"
    assert root.find(NS + "title").text == "Precision-recall curves"
    desc = root.find(NS + "desc").text
    assert "AP 0.806" in desc and "3 positives" in desc and "4 rows" in desc


def test_svg_legend_and_curve_titles(a_csv, b_csv, capsys):
    svg = _svg_of([a_csv, b_csv], capsys)
    assert "modelA AP=0.806" in svg and "modelB AP=0.333" in svg
    root = ET.fromstring(svg)
    groups = list(root.iter(NS + "g"))
    assert len(groups) == 2
    assert all(g.find(NS + "title") is not None for g in groups)
    colors = [p.get("stroke") for p in root.iter(NS + "path")]
    assert colors == list(pcs.OKABE_ITO[:2])


def test_svg_baseline_modes(a_csv, capsys):
    auto = _svg_of([a_csv], capsys)
    assert "prevalence 0.750" in auto
    none = _svg_of([a_csv, "--baseline", "none"], capsys)
    assert "prevalence 0.750" not in none and "baseline 0.500" not in none
    val = _svg_of([a_csv, "--baseline", "0.5"], capsys)
    assert "baseline 0.500" in val


def test_svg_custom_title_note(a_csv, capsys):
    svg = _svg_of([a_csv, "--title", "Retrieval eval", "--note", "k=1000 corpus"], capsys)
    root = ET.fromstring(svg)
    assert root.find(NS + "title").text == "Retrieval eval"
    assert "k=1000 corpus" in root.find(NS + "desc").text


def test_svg_escaping_of_names(tmp_path, capsys):
    nasty = tmp_path / "n.csv"
    nasty.write_text("score,label\n0.9,1\n0.1,0\n")
    svg = _svg_of([str(nasty), "--name", 'a&b<c>"d'], capsys)
    assert "a&amp;b&lt;c&gt;&quot;d" in svg
    ET.fromstring(svg)  # still well-formed


def test_svg_deterministic_bytes(a_csv, b_csv, tmp_path):
    s1 = tmp_path / "one.svg"
    s2 = tmp_path / "two.svg"
    assert pcs.main([a_csv, b_csv, "--out", str(s1)]) == 0
    assert pcs.main([a_csv, b_csv, "--out", str(s2)]) == 0
    assert s1.read_bytes() == s2.read_bytes()


def test_decimate_reduces_vertices_keeps_axis_start(tmp_path, capsys):
    big = tmp_path / "big.csv"
    n = 41
    lines = ["score,label"]
    for i in range(n):
        lines.append("%.6f,%d" % (1 - i / n, 1 if i % 2 else 0))
    big.write_text("\n".join(lines) + "\n")
    full = _svg_of([str(big)], capsys)
    dec = _svg_of([str(big), "--decimate", "5"], capsys)
    assert full.count("M ") == dec.count("M ") == 1
    assert dec.count("L ") < full.count("L ")
    assert full.split('d="M ')[1].split()[0] == dec.split('d="M ')[1].split()[0] == "64.00"


# ---------------------------------------------------------------- --check
def test_check_passes(a_csv, b_csv, tmp_path):
    assert pcs.main([a_csv, b_csv, "--check", "--out", str(tmp_path / "c.svg")]) == 0


def test_check_catches_ap_drift(a_csv, monkeypatch, capsys, tmp_path):
    orig = pcs.curve_points

    def drift(pairs):
        pts, ap, prev, npos, n = orig(pairs)
        return pts, ap + 0.05, prev, npos, n

    monkeypatch.setattr(pcs, "curve_points", drift)
    assert pcs.main([a_csv, "--check", "--out", str(tmp_path / "d.svg")]) == 2
    assert "step-area AP" in capsys.readouterr().err


def test_check_catches_malformed_svg(a_csv, monkeypatch, capsys, tmp_path):
    orig = pcs.render_svg

    def broken(*a, **k):
        svg, s = orig(*a, **k)
        return svg.replace("</svg>", "", 1), s

    monkeypatch.setattr(pcs, "render_svg", broken)
    assert pcs.main([a_csv, "--check", "--out", str(tmp_path / "e.svg")]) == 2
    assert "not well-formed" in capsys.readouterr().err
