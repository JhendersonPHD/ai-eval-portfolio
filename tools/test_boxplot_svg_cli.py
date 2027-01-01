import argparse
import gzip
import json
import re
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import boxplot_svg_cli as B  # noqa: E402
from boxplot_svg_cli import InputError  # noqa: E402

CLI = str(Path(__file__).parent / "boxplot_svg_cli.py")


def run(*argv, stdin: str | None = None):
    return subprocess.run([sys.executable, CLI, *argv], input=stdin,
                          capture_output=True, text=True)


# ------------------------------------------------------------ quantiles ----
def test_quantile_edges():
    assert B.quantile_linear([1.0], 0.0) == 1.0
    assert B.quantile_linear([1.0], 1.0) == 1.0
    assert B.quantile_linear([1.0, 2.0], 0.25) == 1.25


def test_quantile_is_linear_interpolation_law():
    s = [1.0, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    assert B.quantile_linear(s, 0.5) == 5.5
    assert B.quantile_linear(s, 0.25) == 3.25
    assert B.quantile_linear(s, 0.75) == 7.75
    assert B.quantile_linear(s, 0.1) == 1.9


def test_quantile_monotone():
    s = [0.1, 0.2, 0.25, 0.5, 0.9]
    qs = [B.quantile_linear(s, q) for q in (0.0, 0.25, 0.5, 0.75, 1.0)]
    assert qs == sorted(qs)


# ------------------------------------------------------------ five_number --
def test_five_number_one_to_ten():
    st = B.five_number([float(v) for v in range(1, 11)], 1.5)
    assert st["n"] == 10 and st["mean"] == 5.5
    assert st["q1"] == 3.25 and st["median"] == 5.5 and st["q3"] == 7.75
    assert st["iqr"] == 4.5
    assert st["whisker_lo"] == 1.0 and st["whisker_hi"] == 10.0
    assert st["fence_lo"] == pytest.approx(-3.5)
    assert st["fence_hi"] == pytest.approx(14.5)
    assert st["outliers"] == [] and st["farouts"] == []
    assert st["derived"] is True


def test_five_number_four_values():
    st = B.five_number([1.0, 2.0, 3.0, 4.0], 1.5)
    assert st["q1"] == 1.75 and st["median"] == 2.5 and st["q3"] == 3.25
    assert st["whisker_lo"] == 1.0 and st["whisker_hi"] == 4.0
    assert st["outliers"] == []


def test_five_number_outlier_and_farout_split():
    st = B.five_number([10.0, 11, 12, 13, 14, 15, 16, 17, 18, 100], 1.5)
    assert st["q1"] == 12.25 and st["q3"] == 16.75
    assert st["fence_lo"] == pytest.approx(5.5)
    assert st["fence_hi"] == pytest.approx(23.5)
    assert st["outliers"] == [100.0] and st["farouts"] == [100.0]
    # Tukey adjacent values, never the fence itself.
    assert st["whisker_lo"] == 10.0 and st["whisker_hi"] == 18.0


def test_five_number_inner_vs_far_band():
    # 30 sits past the 1.5-IQR fence but inside the 3-IQR far fence.
    st = B.five_number([10.0, 11, 12, 13, 14, 15, 16, 17, 18, 30], 1.5)
    assert st["outliers"] == [30.0]
    assert st["farouts"] == []


def test_five_number_zero_iqr_no_outliers():
    st = B.five_number([5.0] * 7, 1.5)
    assert st["iqr"] == 0.0 and st["outliers"] == []
    assert st["whisker_lo"] == 5.0 and st["whisker_hi"] == 5.0


def test_five_number_single_value():
    st = B.five_number([0.5], 1.5)
    assert st["n"] == 1 and st["median"] == 0.5 and st["outliers"] == []


def test_five_number_wider_whis_swallows_outlier():
    st = B.five_number([float(v) for v in range(1, 11)], 3.0)
    assert st["fence_hi"] == pytest.approx(21.25)
    assert st["outliers"] == []


# --------------------------------------------------------------- parsing ---
def test_bare_numeric_list_is_one_series():
    series, title, _ = B.parse_document("[0.1, 0.2, 0.9, 0.4]", None, None,
                                        1.5, 0.0, 1.0)
    assert len(series) == 1 and series[0]["name"] == "all"
    assert series[0]["stats"]["n"] == 4 and title == ""


def test_bool_rejected_in_bare_list():
    with pytest.raises(InputError, match="record\\[0\\]"):
        B.parse_document("[true, false, true]", None, None, 1.5, 0.0, 1.0)


def test_nan_and_inf_rejected():
    for bad in ("NaN", "Infinity"):
        with pytest.raises(InputError):
            B.parse_document(f'[{{"name":"a","scores":[{bad}]}}]',
                             None, None, 1.5, 0.0, 1.0)


def test_domain_rejection_names_the_series():
    with pytest.raises(InputError, match="series\\[0\\] \\(big\\).*outside domain"):
        B.parse_document('[{"name":"big","scores":[0.1,0.2,1.7,0.4]}]',
                         None, None, 1.5, 0.0, 1.0)


def test_object_wrappers_all_inner_keys():
    for key in ("series", "data", "rows", "records"):
        doc = json.dumps({"title": "T", key: [
            {"name": "a", "scores": [0.1, 0.2, 0.5]},
            {"name": "b", "scores": [0.3, 0.4]}]})
        series, title, _ = B.parse_document(doc, None, None, 1.5, 0.0, 1.0)
        assert title == "T" and [s["name"] for s in series] == ["a", "b"]


def test_single_bare_series_object():
    series, _, _ = B.parse_document('{"name":"solo","scores":[0.1,0.2,0.3]}',
                                    None, None, 1.5, 0.0, 1.0)
    assert series[0]["name"] == "solo"


def test_object_domain_travels_in_meta():
    _, _, meta = B.parse_document(
        '{"domain":[0,100],"series":[{"name":"a","scores":[1,2,3]},'
        '{"name":"b","scores":[4,5]}]}', None, None, 1.5, 0.0, 1.0)
    assert meta["domain"] == [0.0, 100.0]


def test_bad_domain_shape_rejected():
    with pytest.raises(InputError, match="domain must be"):
        B.parse_document('{"domain":[1,2,3],"series":[{"name":"a",'
                         '"scores":[0.1]}]}', None, None, 1.5, 0.0, 1.0)


def test_jsonl_with_brace_led_lines_and_comments():
    text = ('{"model":"a","score":0.1}\n'
            '{"model":"a","score":0.9}\n'
            "# comment\n"
            '{"model":"b","score":0.4}\n')
    series, _, _ = B.parse_document(text, None, None, 1.5, 0.0, 1.0)
    assert [s["name"] for s in series] == ["a", "b"]
    assert series[0]["stats"]["n"] == 2


def test_jsonl_bad_line_is_law_violation():
    with pytest.raises(InputError, match="jsonl line 2"):
        B.parse_document('{"score":0.1}\n{broken\n', None, None, 1.5,
                         0.0, 1.0)


def test_garbage_input_rejected():
    with pytest.raises(InputError):
        B.parse_document("not json at all", None, None, 1.5, 0.0, 1.0)


def test_group_records_explicit_fields():
    recs = [{"model": "a", "pass_rate": 0.1}, {"model": "a", "pass_rate": 0.9},
            {"model": "b", "pass_rate": 0.5}, {"model": "b", "pass_rate": 0.2}]
    got = B.group_records(recs, "model", "pass_rate")
    assert got == [{"name": "a", "scores": [0.1, 0.9]},
                   {"name": "b", "scores": [0.5, 0.2]}]


def test_group_records_default_keys_and_ungrouped():
    recs = [{"model": "a", "score": 0.5}, {"model": "b", "score": 0.2}]
    assert [g["name"] for g in B.group_records(recs, None, None)] == ["a", "b"]
    assert B.group_records([{"score": 0.1}, {"score": 0.2}], None, None) == \
        [{"name": "all", "scores": [0.1, 0.2]}]


def test_group_records_missing_value_and_bad_rows():
    with pytest.raises(InputError, match="no score field"):
        B.group_records([{"model": "a"}], "model", None)
    with pytest.raises(InputError, match="expected an object"):
        B.group_records([3.5], None, None)
    with pytest.raises(InputError, match="empty group label"):
        B.group_records([{"group": "  ", "score": 0.1}], None, None)


# ------------------------------------------------------------ summary path -
def test_summary_series_fields_and_flags():
    doc = json.dumps([
        {"name": "x", "q1": 0.4, "median": 0.5, "q3": 0.6,
         "whisker_lo": 0.2, "whisker_hi": 0.8, "min": 0.05, "max": 0.95,
         "outliers": [0.05, 0.95], "n": 40},
        {"name": "y", "scores": [0.1, 0.2, 0.3, 0.9, 0.5, 0.6, 0.4]},
    ])
    series, _, _ = B.parse_document(doc, None, None, 1.5, 0.0, 1.0)
    st = series[0]["stats"]
    assert st["derived"] is False and st["n"] == 40
    assert st["whisker_lo"] == 0.2 and st["whisker_hi"] == 0.8
    assert st["min"] == 0.05 and st["max"] == 0.95
    assert st["outliers"] == [0.05, 0.95] and st["farouts"] == []
    assert st["mean"] == 0.5          # median stand-in when no mean given


def test_summary_mean_override():
    series, _, _ = B.parse_document(
        '[{"name":"x","mean":0.42,"q1":0.4,"median":0.5,"q3":0.6},'
        '{"name":"y","scores":[0.1,0.2]}]', None, None, 1.5, 0.0, 1.0)
    assert series[0]["stats"]["mean"] == 0.42


def test_summary_unordered_rejected():
    with pytest.raises(InputError, match="summaries not ordered"):
        B.parse_document('[{"name":"x","q1":0.6,"median":0.5,"q3":0.4},'
                         '{"name":"y","scores":[0.1,0.2]}]', None, None,
                         1.5, 0.0, 1.0)


def test_summary_whisker_outside_box_rejected():
    with pytest.raises(InputError, match="whisker_lo .* above q1"):
        B.parse_document('[{"name":"x","q1":0.4,"median":0.5,"q3":0.6,'
                         '"whisker_lo":0.45},{"name":"y","scores":[0.1]}]',
                         None, None, 1.5, 0.0, 1.0)


def test_summary_extreme_breaching_fence_must_be_listed():
    doc = json.dumps([
        {"name": "x", "q1": 0.4, "median": 0.5, "q3": 0.6, "min": 0.05,
         "max": 0.95},
        {"name": "y", "scores": [0.1, 0.2]}])
    with pytest.raises(InputError, match="breaches the fence but"):
        B.parse_document(doc, None, None, 1.5, 0.0, 1.0)


def test_summary_listed_outlier_must_breach_fence():
    doc = json.dumps([
        {"name": "x", "q1": 0.4, "median": 0.5, "q3": 0.6, "min": 0.2,
         "max": 0.8, "outliers": [0.45]},
        {"name": "y", "scores": [0.1, 0.2]}])
    with pytest.raises(InputError, match="inside the fences"):
        B.parse_document(doc, None, None, 1.5, 0.0, 1.0)


def test_summary_min_above_whisker_rejected():
    doc = json.dumps([
        {"name": "x", "q1": 0.4, "median": 0.5, "q3": 0.6, "whisker_lo": 0.3,
         "min": 0.35},
        {"name": "y", "scores": [0.1, 0.2]}])
    with pytest.raises(InputError, match="above whisker_lo"):
        B.parse_document(doc, None, None, 1.5, 0.0, 1.0)


def test_summary_farout_band_computed():
    doc = json.dumps([
        {"name": "x", "q1": 12.25, "median": 14.0, "q3": 16.75, "min": 10.0,
         "max": 100.0, "whisker_lo": 10.0, "whisker_hi": 18.0,
         "outliers": [100.0], "n": 10},
        {"name": "y", "scores": [11, 12, 13]}])
    series, _, _ = B.parse_document(doc, None, None, 1.5, 0.0, 200.0)
    assert series[0]["stats"]["farouts"] == [100.0]


# ------------------------------------------------------------- validation --
def test_validate_drops_empty_derived_keeps_summary():
    derived_empty = {"name": "e", "stats": dict(
        B.five_number([0.1, 0.2], 1.5), n=0, derived=True)}
    summary = {"name": "s", "stats": {
        "n": 0, "min": 0.0, "max": 1.0, "q1": 0.25, "median": 0.5, "q3": 0.75,
        "iqr": 0.5, "mean": 0.5, "whisker_lo": 0.1, "whisker_hi": 0.9,
        "fence_lo": -0.5, "fence_hi": 1.5, "outliers": [], "farouts": [],
        "derived": False}}
    keep = B.validate_series([derived_empty, summary])
    assert [s["name"] for s in keep] == ["s"]


def test_duplicate_names_rejected():
    a = {"name": "d", "stats": B.five_number([0.1, 0.2], 1.5)}
    b = {"name": "d", "stats": B.five_number([0.3, 0.4], 1.5)}
    with pytest.raises(InputError, match="duplicate series name"):
        B.validate_series([a, b])


def test_series_count_ceiling():
    many = [{"name": f"s{i}", "stats": B.five_number([0.1, 0.2], 1.5)}
            for i in range(B.MAX_SERIES + 1)]
    with pytest.raises(InputError, match="exceeds the compact limit"):
        B.validate_series(many)


def test_name_length_cap():
    with pytest.raises(InputError, match="name longer than"):
        B.parse_document('[{"name":"' + "n" * 49 + '","scores":[0.1]}]',
                         None, None, 1.5, 0.0, 1.0)


def test_missing_name_rejected():
    with pytest.raises(InputError, match="missing series name"):
        B.parse_document('[{"scores":[0.1]}]', None, None, 1.5, 0.0, 1.0)


def test_series_count_floor_via_cli():
    r = run("--json", "--quiet", stdin='[{"name":"solo","scores":[0.1,0.2]}]')
    assert r.returncode == 2 and "at least 2 series" in r.stderr


# ---------------------------------------------------------------- loading --
def test_load_text_plain_and_gzip(tmp_path):
    payload = json.dumps([{"name": "a", "scores": [0.1, 0.2, 0.3]}])
    (tmp_path / "p.json").write_text(payload, encoding="utf-8")
    (tmp_path / "p.json.gz").write_bytes(gzip.compress(payload.encode()))
    assert json.loads(B.load_text(str(tmp_path / "p.json"))) == \
        json.loads(B.load_text(str(tmp_path / "p.json.gz")))


def test_load_text_missing_file():
    with pytest.raises(InputError, match="input not found"):
        B.load_text("/nonexistent/dir/x.json")


def test_stdin_dash_reads_pipe():
    doc = json.dumps([{"name": "a", "scores": [0.1, 0.2, 0.5, 0.4]},
                      {"name": "b", "scores": [0.3, 0.6, 0.7, 0.9]}])
    r = run("-", stdin=doc)
    assert r.returncode == 0 and r.stdout.lstrip().startswith("<?xml") \
        and "<svg" in r.stdout


# -------------------------------------------------------------- protection -
def test_is_protected_pins():
    assert B.is_protected("/home/jonathon/ZWork/x.svg")
    assert B.is_protected("/home/jonathon/Probate/a")
    assert B.is_protected("/mnt/backup/x")
    assert B.is_protected("koopa:/mnt/backup/b")
    assert B.is_protected("~/ZWork/x")
    assert B.is_protected("/home/jonathon/Probate/../ZWork/y")   # traversal
    assert not B.is_protected("/tmp/ok.svg")
    assert not B.is_protected("../escape.svg")
    assert not B.is_protected("/home/jonathon/ZWorkbench/x.svg")


def test_cli_refuses_protected_out(tmp_path):
    target = "/home/jonathon/ZWork/bp_never_written.svg"
    r = run("--demo", "--out", target)
    assert r.returncode == 2 and "protected archive" in r.stderr
    assert not Path(target).exists()


# ------------------------------------------------------------------ census -
def _demo_series():
    text = json.dumps({"title": B.DEMO_TITLE, "series": B.DEMO})
    series, title, _ = B.parse_document(text, None, None, 1.5, 0.0, 1.0)
    return series, title


def test_census_encode_decode_roundtrip():
    series, title = _demo_series()
    cen = B.census_payload(series, title, [0.0, 1.0], 1.5)
    assert B.census_decode(B.census_encode(cen)) == cen


def test_census_decode_garbage_and_wrong_kind():
    assert B.census_decode("not base64 !!") is None
    bogus = B.census_encode({"kind": "histogram"})
    assert B.census_decode(bogus) is None


def test_census_encode_deterministic():
    series, title = _demo_series()
    cen = B.census_payload(series, title, [0.0, 1.0], 1.5)
    assert B.census_encode(cen) == B.census_encode(cen)
    assert len(B.census_sha(cen)) == 16
    # census_sha is a digest, not a base64 prefix: every small gzip payload
    # shares its first 16 chars, so a prefix would make --check vacuous
    assert not B.census_sha(cen).startswith("H4sI")
    other = B.census_payload(*_demo_series()[:1], "other title", [0.0, 1.0], 1.5)
    assert B.census_sha(cen) != B.census_sha(other)


def test_svg_carries_extractable_census():
    series, title = _demo_series()
    cen = B.census_payload(series, title, [0.0, 1.0], 1.5)
    svg = B.build_svg(series, title, cen, "score")
    assert B.extract_census(svg) == cen


# --------------------------------------------------------------------- svg -
def test_svg_is_wellformed_and_accessible():
    series, title = _demo_series()
    cen = B.census_payload(series, title, [0.0, 1.0], 1.5)
    svg = B.build_svg(series, title, cen, "score")
    root = ElementTree.fromstring(svg)
    assert root.get("role") == "img"
    assert root.get("aria-labelledby")
    tags = [el.tag.split("}")[-1] for el in root.iter()]
    assert "title" in tags and "desc" in tags
    assert tags.count("g") >= len(cen["series"]) + 1
    assert "<script" not in svg


def test_self_audit_clean_on_own_output():
    series, title = _demo_series()
    cen = B.census_payload(series, title, [0.0, 1.0], 1.5)
    svg = B.build_svg(series, title, cen, "score")
    assert B.self_audit(svg, cen) == []


def test_self_audit_flags_script_and_dot_mismatch():
    series, title = _demo_series()
    cen = B.census_payload(series, title, [0.0, 1.0], 1.5)
    svg = B.build_svg(series, title, cen, "score")
    injected = svg.replace("</svg>", "<script>x</script></svg>")
    assert B.self_audit(injected, cen) == ["<script> present"]
    n_dots = sum(len(row[11]) for row in cen["series"])
    assert n_dots >= 1
    dropped = re.sub(r"<circle[^>]*>.*?</circle>", "", svg, count=1,
                     flags=re.S)
    assert B.self_audit(dropped, cen) == \
        [f"outlier dots {n_dots - 1} != census outliers {n_dots}"]


def test_outlier_dot_count_matches_census():
    doc = json.dumps([
        {"name": "a", "scores": [10.0, 11, 12, 13, 14, 15, 16, 17, 18, 100]},
        {"name": "b", "scores": [10, 11, 12, 13, 14, 15, 16, 17, 18]}])
    series, title, _ = B.parse_document(doc, None, None, 1.5, 0.0, 200.0)
    cen = B.census_payload(series, title, [0.0, 200.0], 1.5)
    svg = B.build_svg(series, title, cen, "score")
    assert svg.count("<circle") == 1
    assert "#ff4d4d" in svg            # farout colour present
    assert B.self_audit(svg, cen) == []


def test_unknown_n_renders_question_mark():
    doc = json.dumps([
        {"name": "x", "q1": 0.4, "median": 0.5, "q3": 0.6,
         "whisker_lo": 0.2, "whisker_hi": 0.8},
        {"name": "y", "scores": [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7]}])
    series, title, _ = B.parse_document(doc, None, None, 1.5, 0.0, 1.0)
    cen = B.census_payload(series, title, [0.0, 1.0], 1.5)
    svg = B.build_svg(series, title, cen, "score")
    assert "n=?" in svg and "n=7" in svg


# ------------------------------------------------------------- colour maths --
def test_hex_and_luminance():
    assert B.hex_to_rgb("#abc") == (0xAA, 0xBB, 0xCC)
    assert B.hex_to_rgb("#161b22") == (0x16, 0x1B, 0x22)
    with pytest.raises(ValueError):
        B.hex_to_rgb("#12345")
    assert B.relative_luminance((255, 255, 255)) == pytest.approx(1.0)
    assert B.relative_luminance((0, 0, 0)) == 0.0


def test_contrast_ratio_pins():
    assert B.contrast_ratio(B.INK, B.PANEL) == pytest.approx(16.016, abs=0.01)
    assert B.contrast_ratio(B.FILLS[0], B.PANEL) == pytest.approx(9.433,
                                                                  abs=0.01)
    assert B.contrast_ratio(B.PANEL, B.PANEL) == 1.0


def test_contrast_audit_demo_passes_default_floor():
    series, _ = _demo_series()
    con = B.contrast_audit(series, B.DEFAULT_MIN_CONTRAST)
    assert con["failures"] == []
    assert con["min_observed"] >= B.DEFAULT_MIN_CONTRAST


# ------------------------------------------------------------- formatting ---
def test_fmt_pins():
    assert B.fmt(0.123456) == "0.123"
    assert B.fmt(1234.5) == "1.23e+03"
    assert B.fmt(0.000123) == "0.000123"
    assert B.fmt(None) == "-"
    assert B.fmt(5.0) == "5"


def test_esc_and_truncate():
    assert "&lt;" in B.esc("<x") and "&amp;" in B.esc("a&b")
    assert B.truncate("exactly15chr!ab", 14) == "exactly15chr!\u2026"
    assert len(B.truncate("exactly15chr!ab", 14)) == 14
    assert B.truncate("short") == "short"


def test_ticks():
    assert B.nice_step(0.155) == 0.2
    assert B.make_ticks(0.0, 1.0) == [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
    assert B.make_ticks(0.13, 0.91) == [0.2, 0.4, 0.6, 0.8]


def test_markdown_table_shape():
    series, _ = _demo_series()
    md = B.markdown_table(series, "Title Here")
    lines = md.splitlines()
    assert lines[0] == "## Title Here"
    assert lines[2].startswith("| series | n | min |")
    body = [ln for ln in lines if ln.startswith("| baseline-7b")]
    assert body and "| outliers |" in lines[2]


# ------------------------------------------------------------------ gates ---
def _ns(**kw):
    base = dict(min_spread=None, max_iqr=None, max_outlier_rate=None,
                min_median_gap=None, max_median_spread=None,
                require_no_farouts=False, min_n=5)
    base.update(kw)
    return argparse.Namespace(**base)


def _two_series():
    return [{"name": "a", "stats": B.five_number([0.1, 0.2, 0.3, 0.4, 0.5],
                                                 1.5)},
            {"name": "b", "stats": B.five_number([0.9, 0.8, 0.7, 0.6, 0.5],
                                                 1.5)}]


def test_gates_pass_and_fail():
    assert B.run_gates(_two_series(), _ns()) == ([], [])
    gates, _ = B.run_gates(_two_series(), _ns(min_spread=1.0,
                                              min_median_gap=0.5))
    names = {g["gate"] for g in gates}
    assert names == {"min_spread", "min_median_gap"}
    assert all(g["got"] == pytest.approx(0.4) for g in gates)


def test_gate_iqr_outlier_rate_farout_and_min_n():
    wild = [{"name": "w", "stats": B.five_number(
        [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 5.0], 1.5)}]
    gates, _ = B.run_gates(wild, _ns(max_iqr=0.2, max_outlier_rate=0.1))
    assert {g["gate"] for g in gates} == {"max_iqr", "max_outlier_rate"}
    flat = [{"name": "x", "stats": {
        "n": 2, "min": 0.0, "max": 1.5, "q1": 0.0, "median": 0.0, "q3": 0.0,
        "iqr": 0.0, "mean": 0.3, "whisker_lo": 0.0, "whisker_hi": 0.0,
        "fence_lo": -0.5, "fence_hi": 0.5, "outliers": [1.5], "farouts": [1.5],
        "derived": True}}]
    gates, laws = B.run_gates(flat, _ns(require_no_farouts=True))
    assert gates == [{"gate": "require_no_farouts", "series": "x", "got": 1}]
    assert laws == [{"law": "min_n", "series": "x", "n": 2, "need": 5}]


def test_min_n_law_only_for_derived_series():
    summary = {"name": "s", "stats": dict(
        B.five_number([0.1], 1.5), n=0, derived=False)}
    _, laws = B.run_gates([summary], _ns(min_n=5))
    assert laws == []


def test_max_median_spread_gate():
    gates, _ = B.run_gates(_two_series(), _ns(max_median_spread=0.1))
    assert gates[0]["gate"] == "max_median_spread"


# ------------------------------------------------------------- CLI surface --
def test_cli_demo_json_envelope():
    r = run("--demo", "--json", "--quiet")
    assert r.returncode == 0
    env = json.loads(r.stdout)
    assert env["schema"] == "l3-portfolio/boxplot-svg/v1"
    assert env["totals"] == {"series": 3, "values": 58, "outliers": 2,
                             "farouts": 1}
    assert env["gates"] == [] and env["contrast"]["failures"] == []
    assert len(env["census_sha"]) == 16


def test_cli_deterministic_bytes(tmp_path):
    a = tmp_path / "a.svg"
    b = tmp_path / "b.svg"
    assert run("--demo", "--out", str(a), "--quiet").returncode == 0
    assert run("--demo", "--out", str(b), "--quiet").returncode == 0
    assert a.read_bytes() == b.read_bytes()


def test_cli_check_roundtrip_and_drift(tmp_path):
    svg = tmp_path / "demo.svg"
    assert run("--demo", "--out", str(svg), "--quiet").returncode == 0
    ok = run("--demo", "--check", str(svg))
    assert ok.returncode == 0 and "census matches" in ok.stdout
    drift = run("--demo", "--title", "Different Tale", "--check", str(svg))
    assert drift.returncode == 2 and "DRIFT" in drift.stderr


def test_cli_check_missing_or_censusless(tmp_path):
    assert run("--demo", "--check", str(tmp_path / "nope.svg")).returncode == 2
    bare = tmp_path / "bare.svg"
    bare.write_text("<svg/>", encoding="utf-8")
    r = run("--demo", "--check", str(bare))
    assert r.returncode == 2 and "census" in r.stderr


def test_cli_check_needs_input():
    r = run("--check", "whatever.svg")
    assert r.returncode == 2 and "needs the input" in r.stderr


def test_cli_refuses_conflicting_overwrite(tmp_path):
    svg = tmp_path / "out.svg"
    assert run("--demo", "--out", str(svg), "--quiet").returncode == 0
    r = run("--demo", "--title", "Changed", "--out", str(svg))
    assert r.returncode == 2 and "different" in r.stderr
    assert "census" in r.stderr


def test_cli_gate_failure_rc1():
    r = run("--demo", "--json", "--quiet", "--min-spread", "0.9")
    assert r.returncode == 1
    env = json.loads(r.stdout)
    assert [g["gate"] for g in env["gates"]] == ["min_spread"]


def test_cli_contrast_rc4_blocks_write(tmp_path):
    svg = tmp_path / "never.svg"
    r = run("--demo", "--json", "--quiet", "--min-contrast", "21",
            "--out", str(svg))
    assert r.returncode == 4
    assert not svg.exists()


def test_cli_rc3_nothing_scoreable(tmp_path):
    src = tmp_path / "empty.json"
    src.write_text(json.dumps([{"name": "a", "scores": []},
                               {"name": "b", "scores": []}]),
                   encoding="utf-8")
    out = tmp_path / "x.svg"
    r = run(str(src), "--out", str(out))
    assert r.returncode == 3 and "nothing scoreable" in r.stderr
    assert not out.exists()


def test_cli_drops_empty_series_keeps_rest(tmp_path):
    src = tmp_path / "part.json"
    src.write_text(json.dumps([
        {"name": "a", "scores": [0.1, 0.2, 0.9, 0.4, 0.5, 0.6, 0.3, 0.7]},
        {"name": "gone", "scores": []},
        {"name": "c", "scores": [0.2, 0.3, 0.4]}]), encoding="utf-8")
    r = run(str(src), "--json", "--quiet")
    assert r.returncode == 0
    env = json.loads(r.stdout)
    assert [s["name"] for s in env["series"]] == ["a", "c"]


def test_cli_group_by_flat_records():
    doc = json.dumps([{"model": "a", "pass_rate": 0.1},
                      {"model": "a", "pass_rate": 0.9},
                      {"model": "b", "pass_rate": 0.5},
                      {"model": "b", "pass_rate": 0.2}])
    r = run("--json", "--quiet", "--group-by", "model",
            "--value-field", "pass_rate", stdin=doc)
    assert r.returncode == 0
    env = json.loads(r.stdout)
    assert [s["name"] for s in env["series"]] == ["a", "b"]


def test_cli_json_stdout_is_pure_json():
    r = run("--demo", "--json")
    assert r.returncode == 0
    env = json.loads(r.stdout)          # raises if stdout has chatter
    assert env["title"] == B.DEMO_TITLE


def test_cli_markdown_and_quiet(tmp_path):
    r = run("--demo", "--markdown", "--quiet")
    assert r.returncode == 0
    assert "| series | n | min |" in r.stdout
    q = run("--demo", "--out", str(tmp_path / "q.svg"), "--quiet")
    assert q.returncode == 0 and q.stdout == ""


def test_cli_version():
    r = run("--version")
    assert r.returncode == 0
    assert json.loads(r.stdout)["schema"] == "l3-portfolio/boxplot-svg/v1"


def test_cli_domain_and_unit(tmp_path):
    doc = json.dumps({"domain": [-10, 10], "series": [
        {"name": "a", "scores": [-5, -1, 3, 6]},
        {"name": "b", "scores": [0, 2, 8]}]})
    svg = tmp_path / "d.svg"
    r = run("--json", "--quiet", "--unit", "ms", "--out", str(svg), stdin=doc)
    assert r.returncode == 0
    env = json.loads(r.stdout)
    assert env["domain"] == [-10.0, 10.0]
    assert "(ms)" in svg.read_text(encoding="utf-8")


def test_cli_off_domain_names_series():
    doc = json.dumps([{"name": "big", "scores": [0.1, 0.2, 1.7]},
                      {"name": "ok", "scores": [0.1, 0.2]}])
    r = run("--json", "--quiet", stdin=doc)
    assert r.returncode == 2
    assert "big" in r.stderr and "outside domain" in r.stderr


def test_cli_missing_file():
    r = run("/nonexistent/dir/x.json")
    assert r.returncode == 2 and "input not found" in r.stderr


def test_cli_whis_shifts_summary(tmp_path):
    doc = json.dumps([
        {"name": "a", "scores": [10.0, 11, 12, 13, 14, 15, 16, 17, 18, 30]},
        {"name": "b", "scores": [10, 11, 12, 13, 14, 15, 16, 17, 18, 19]}])
    w15 = json.loads(run("--json", "--quiet", "--domain", "0,200",
                         stdin=doc).stdout)
    w30 = json.loads(run("--json", "--quiet", "--domain", "0,200",
                         "--whis", "3", stdin=doc).stdout)
    assert w15["totals"]["outliers"] == 1
    assert w30["totals"]["outliers"] == 0
    assert w15["census_sha"] != w30["census_sha"]


# ------------------------------------------------------------- air-gap ------
def test_no_lane_leakage_in_source():
    src = Path(CLI).read_text(encoding="utf-8").lower()
    for token in ("glassthorn", "l2-glassthorn", "minimax", "adult",
                  "192.168."):
        assert token not in src, token


def test_no_wall_clock_in_source():
    src = Path(CLI).read_text(encoding="utf-8")
    for token in ("datetime", "time.time", "import random"):
        assert token not in src, token
