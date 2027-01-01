#!/usr/bin/env python3
"""test_chart_tick_nice_cli.py — behavioural tests for chart_tick_nice_cli.

Offline, stdlib + pytest only, tmp_path-only fixtures. Every test pins an
observable number or an exit code; nothing here asserts on source text.
"""

import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from fractions import Fraction

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import chart_tick_nice_cli as T  # noqa: E402

TOOL = os.path.join(HERE, "chart_tick_nice_cli.py")
SVGNS = "{http://www.w3.org/2000/svg}"
F = Fraction


def run_cli(*argv, stdin=None):
    return subprocess.run([sys.executable, TOOL, *argv], input=stdin,
                          capture_output=True, text=True)


# ------------------------------------------------------------- exact parsing
def test_float_uses_decimal_text_not_binary_expansion():
    # Fraction(0.1) is 3602879701896397/36028797018963968; an axis built on
    # that never lands on a 1-2-5 rung.
    assert T._frac(0.1) == F(1, 10)
    assert T._frac(0.30000000000000004) == F(30000000000000004, 100000000000000000)


def test_fraction_string_bounds_are_exact():
    assert T._frac("1/3") == F(1, 3)
    assert T._frac(" 2.50 ") == F(5, 2)
    assert T._frac("-1e-3") == F(-1, 1000)


@pytest.mark.parametrize("bad", [True, False, None, [], {}, "abc", "", "1/0",
                                 float("nan"), float("inf")])
def test_non_numeric_rejected(bad):
    with pytest.raises(T.InputError):
        T._frac(bad)


# ----------------------------------------------------------------- the ladder
@pytest.mark.parametrize("raw,expected", [
    (F(1), F(1)), (F(11, 10), F(2)), (F(2), F(2)), (F(21, 10), F(5)),
    (F(5), F(5)), (F(51, 10), F(10)), (F(1, 1000), F(1, 1000)),
    (F(1, 500), F(1, 500)), (F(3, 10000), F(5, 10000)),
])
def test_nice_step_pins(raw, expected):
    assert T.nice_step(raw) == expected


def test_nice_step_is_smallest_nice_at_or_above():
    for raw in (F(1, 7), F(3), F(9, 10), F(1234), F(7, 3)):
        step = T.nice_step(raw)
        assert step >= raw
        below = [c for c in T.nice_candidates(raw) if c < step]
        assert all(c < raw for c in below), (raw, step, below)


def test_nice_step_rejects_non_positive():
    for bad in (F(0), F(-1)):
        with pytest.raises(T.InputError):
            T.nice_step(bad)


def test_nice_candidates_are_1_2_5_only_and_sorted():
    cands = T.nice_candidates(F(3, 100))
    assert cands == sorted(set(cands))
    for c in cands:
        mantissa = c / F(10) ** T._floor_log10(c)
        assert mantissa in (F(1), F(2), F(5)), c


def test_floor_log10_boundaries():
    assert T._floor_log10(F(1)) == 0
    assert T._floor_log10(F(999, 1000)) == -1
    assert T._floor_log10(F(1000)) == 3
    assert T._floor_log10(F(1, 1000)) == -3
    with pytest.raises(ValueError):
        T._floor_log10(F(0))


# ----------------------------------------------------------------- tick ranges
def test_tick_range_includes_endpoints_when_on_step():
    assert T._tick_range(F(0), F(1), F(1, 5)) == [F(0), F(1, 5), F(2, 5), F(3, 5),
                                                  F(4, 5), F(1)]


def test_tick_range_stays_inside_domain():
    ticks = T._tick_range(F(1, 3), F(5, 6), F(1, 5))
    assert ticks[0] >= F(1, 3) and ticks[-1] <= F(5, 6)
    assert ticks == [F(2, 5), F(3, 5), F(4, 5)]


def test_tick_range_empty_when_step_exceeds_span():
    assert T._tick_range(F(1, 3), F(1, 2), F(1)) == []


def test_tick_range_negative_domain():
    assert T._tick_range(F(-4), F(12), F(5)) == [F(0), F(5), F(10)]


# ------------------------------------------------------------ compute_ticks
def test_compute_ticks_hand_pinned():
    spec = T.compute_ticks(F(1, 10), F(9, 10), 5)
    assert spec["step"] == F(1, 5)
    assert spec["ticks"] == [F(1, 5), F(2, 5), F(3, 5), F(4, 5)]
    assert spec["labels"] == ["0.2", "0.4", "0.6", "0.8"]
    assert spec["zero_span"] is False
    assert spec["domain_source"] == "data"


def test_compute_ticks_unit_interval():
    spec = T.compute_ticks(F(0), F(1), 5)
    assert spec["ticks"] == [F(0), F(1, 5), F(2, 5), F(3, 5), F(4, 5), F(1)]
    assert spec["labels"][0] == "0" and spec["labels"][-1] == "1"


def test_zero_span_expands_symmetrically_and_flags():
    spec = T.compute_ticks(F(71, 100), F(71, 100), 5)
    assert spec["zero_span"] is True
    assert spec["domain_source"] == "zero-span-expanded"
    assert spec["original_span"] == 0
    assert spec["domain_min"] == F(71, 100) - F(1, 20)
    assert spec["domain_max"] == F(71, 100) + F(1, 20)
    assert len(spec["ticks"]) >= 2
    assert T.audit(spec) == []


def test_zero_span_pad_is_honoured():
    spec = T.compute_ticks(F(1, 2), F(1, 2), 4, zero_span_pad=F(1, 2))
    assert spec["domain_min"] == 0 and spec["domain_max"] == 1


@pytest.mark.parametrize("pad", [F(0), F(-1, 10)])
def test_zero_span_pad_must_be_positive(pad):
    with pytest.raises(T.InputError):
        T.compute_ticks(F(1, 2), F(1, 2), 5, zero_span_pad=pad)


def test_walk_down_guarantees_two_ticks():
    # count=1 asks for a step of the whole span; no multiple of it lands twice.
    spec = T.compute_ticks(F(11, 1000), F(19, 1000), 1)
    assert len(spec["ticks"]) >= 2
    assert T.audit(spec) == []


@pytest.mark.parametrize("count", [0, -1, 2.5, "5"])
def test_count_must_be_a_positive_int(count):
    with pytest.raises(T.InputError):
        T.compute_ticks(F(0), F(1), count)


def test_inverted_domain_rejected():
    with pytest.raises(T.InputError):
        T.compute_ticks(F(1), F(0), 5)


@pytest.mark.parametrize("lo,hi,count", [
    (F(0), F(1), 1), (F(0), F(1), 2), (F(0), F(1), 3), (F(0), F(1), 7),
    (F(0), F(1), 20), (F(1, 3), F(5, 6), 4), (F(-4), F(12), 6),
    (F(999, 1000), F(1), 5), (F(1, 10 ** 6), F(1), 3), (F(-1), F(-1, 2), 5),
    (F(1, 2), F(1, 2), 5), (F(0), F(10 ** 9), 5), (F(1, 7), F(6, 7), 3),
])
def test_laws_hold_across_domains(lo, hi, count):
    spec = T.compute_ticks(lo, hi, count)
    assert T.audit(spec) == []


def test_step_never_exceeds_span_over_two():
    for count in range(1, 12):
        spec = T.compute_ticks(F(1, 3), F(5, 6), count)
        assert spec["step"] <= spec["domain_span"] / 2
        assert len(spec["ticks"]) >= 2


def test_higher_count_never_widens_the_step():
    steps = [T.compute_ticks(F(0), F(1), c)["step"] for c in range(1, 25)]
    assert all(b <= a for a, b in zip(steps, steps[1:]))


def test_labels_are_unique_and_ordered_with_ticks():
    spec = T.compute_ticks(F(-3), F(7), 4)
    assert spec["labels"] == sorted(spec["labels"], key=float)
    assert len(set(spec["labels"])) == len(spec["labels"])


# ------------------------------------------------------------------ labelling
def test_format_tick_uses_exactly_step_decimals():
    assert T.format_tick(F(3, 10), F(1, 10)) == "0.3"
    assert T.format_tick(F(1, 2), F(1, 2)) == "0.5"
    assert T.format_tick(F(1), F(1)) == "1"


def test_format_tick_never_prints_negative_zero():
    assert T.format_tick(F(-1, 1000), F(1, 10)) == "0"


def test_format_tick_thousands_grouping():
    assert T.format_tick(F(1234567), F(1), thousands=True) == "1,234,567"
    # Grouping applies to the integer part only; the step's decimals survive.
    assert T.format_tick(F(1234567, 10), F(1, 10), thousands=True) == "123,456.7"


def test_format_any_prints_ratio_for_non_terminating():
    assert T.format_any(F(1, 3)) == "1/3"
    assert T.format_any(F(5, 6)) == "5/6"
    assert T.format_any(F(71, 100)) == "0.71"


def test_decimals_for_terminates():
    assert T._decimals_for(F(1, 5)) == 1
    assert T._decimals_for(F(1, 8)) == 3
    assert T._decimals_for(F(5)) == 0


# -------------------------------------------------------------------- reading
def test_parse_scores_jsonl_and_aliases():
    text = '{"score":0.5}\n{"value":0.25}\n{"pass_rate":1}\n'
    assert T.parse_scores(text) == ([F(1, 2), F(1, 4), F(1)], 0)


def test_parse_scores_bare_number_array():
    assert T.parse_scores("[0.5, 0.25, 1]") == ([F(1, 2), F(1, 4), F(1)], 0)


def test_parse_scores_wrapper_object():
    assert T.parse_scores('{"rows": [{"score": 1}, {"score": 2}]}') == ([F(1), F(2)], 0)


def test_parse_scores_bare_single_object():
    assert T.parse_scores('{"score": 0.5}') == ([F(1, 2)], 0)


def test_parse_scores_skips_comments_and_blanks():
    assert T.parse_scores('# header\n\n{"score":1}\n\n') == ([F(1)], 0)


def test_parse_scores_reports_line_number():
    with pytest.raises(T.InputError, match="line 2"):
        T.parse_scores('{"score":1}\nnot json\n')


def test_parse_scores_rejects_empty_and_scalar_doc():
    for bad in ("", "   ", "42", '"text"', "[true]", "[]"):
        with pytest.raises(T.InputError):
            T.parse_scores(bad)


def test_parse_scores_rejects_row_without_score_field():
    with pytest.raises(T.InputError, match="no score field"):
        T.parse_scores('[{"model": "x"}]')


def test_parse_scores_unit_suffix_alias():
    # runs/pass-rate-ci-table/result.json spells it pass_rate_pct.
    text = '{"suite": "a", "pass_rate_pct": 72.0}'
    assert T.parse_scores(text) == ([F(72)], 0)


def test_parse_scores_alias_precedence_is_declared_order():
    # score wins over value regardless of the row's key order.
    assert T.parse_scores('{"value": 1, "score": 2}')[0] == [F(2)]


def test_parse_scores_skips_null_and_counts_it():
    text = '{"score": 0.5}\n{"score": null}\n{"score": 0.9}\n'
    assert T.parse_scores(text) == ([F(1, 2), F(9, 10)], 1)


def test_parse_scores_strict_null_raises():
    with pytest.raises(T.InputError, match="null score"):
        T.parse_scores('{"score": null}', strict_null=True)


def test_parse_scores_all_null_is_an_error():
    with pytest.raises(T.InputError, match="null score"):
        T.parse_scores('[{"score": null}, {"score": null}]')


def test_parse_scores_field_selects_exact_key():
    text = '[{"width_pp": 17.3, "pass_rate_pct": 72.0}]'
    assert T.parse_scores(text, field="width_pp") == ([F(173, 10)], 0)


def test_parse_scores_field_absent_raises():
    with pytest.raises(T.InputError, match="is not in the row"):
        T.parse_scores('[{"score": 1}]', field="nope")


# ---------------------------------------------------------------------- audit
def _spec(lo=F(0), hi=F(1), count=5):
    return T.compute_ticks(lo, hi, count)


def test_audit_clean_on_fresh_spec():
    assert T.audit(_spec()) == []


def test_audit_catches_off_step_tick():
    spec = _spec()
    spec["ticks"] = list(spec["ticks"])
    spec["ticks"][1] = spec["ticks"][1] + F(1, 100)
    findings = T.audit(spec)
    assert any(f.startswith("L1") for f in findings)
    assert any(f.startswith("L2") for f in findings)


def test_audit_catches_uneven_gap():
    spec = _spec()
    spec["ticks"] = [F(0), F(1, 4), F(1)]
    spec["labels"] = [T.format_tick(t, spec["step"]) for t in spec["ticks"]]
    assert any(f.startswith("L2") for f in T.audit(spec))


def test_audit_catches_duplicate_labels():
    spec = _spec()
    spec["labels"] = ["0", "0", "0.4", "0.6", "0.8", "1"]
    assert any("duplicate labels" in f for f in T.audit(spec))


def test_audit_catches_tick_outside_domain():
    spec = _spec()
    spec["ticks"] = [F(-1)] + spec["ticks"]
    spec["labels"] = ["-1"] + spec["labels"]
    assert any(f.startswith("L4") for f in T.audit(spec))


def test_audit_catches_single_tick():
    spec = _spec()
    spec["ticks"] = spec["ticks"][:1]
    spec["labels"] = spec["labels"][:1]
    assert any(f.startswith("L5") for f in T.audit(spec))


def test_audit_catches_lying_zero_span_flag():
    spec = _spec()
    spec["zero_span"] = True
    assert any(f.startswith("L6") for f in T.audit(spec))


def test_audit_gates():
    spec = _spec()
    assert any("--max-ticks" in f for f in T.audit(spec, max_ticks=2))
    assert any("--min-ticks" in f for f in T.audit(spec, min_ticks=99))
    assert T.audit(spec, max_ticks=99, min_ticks=2) == []


def test_independent_derivation_agrees_with_primary():
    for lo, hi, count in [(F(0), F(1), 5), (F(1, 3), F(5, 6), 4),
                          (F(-4), F(12), 6), (F(999, 1000), F(1), 5),
                          (F(1, 2), F(1, 2), 5)]:
        pad = T.DEFAULT_ZERO_SPAN_PAD
        spec = T.compute_ticks(lo, hi, count, pad)
        alt = T.independent_ticks(spec["domain_min"], spec["domain_max"], count)
        assert alt == spec["ticks"], (lo, hi, count)


def test_independent_derivation_declines_empty_domain():
    assert T.independent_ticks(F(1), F(1), 5) is None


def test_audit_flags_drift_when_ticks_are_tampered():
    spec = _spec(F(1, 10), F(9, 10), 5)
    spec["ticks"] = [F(1, 5), F(3, 10), F(2, 5), F(3, 5), F(4, 5)]
    assert any(f.startswith("L7") for f in T.audit(spec))


# ------------------------------------------------------------------- renders
def test_to_json_envelope_is_serialisable_and_exact():
    spec = _spec()
    doc = T.to_json(spec, [F(0), F(1)], [])
    text = json.dumps(doc)
    assert json.loads(text)["schema"] == T.SCHEMA
    assert doc["step_exact"] == "1/5"
    assert doc["ticks_exact"][0] == "0"
    assert doc["count"] == len(doc["ticks"]) == len(doc["labels"])


def test_render_text_reports_zero_span_and_step():
    spec = T.compute_ticks(F(1, 2), F(1, 2), 5)
    text = T.render_text(spec, [F(1, 2)], [])
    assert "zero_span=true" in text
    assert "audit: clean" in text


def test_render_markdown_table_lists_every_tick():
    spec = _spec()
    md = T.render_markdown(spec, [F(0), F(1)], [])
    for label in spec["labels"]:
        assert "| %s |" % label in md


def test_render_svg_is_accessible_and_parses():
    spec = _spec()
    root = ET.fromstring(T.render_svg(spec))
    assert root.get("role") == "img"
    assert root.find(SVGNS + "title") is not None
    assert root.find(SVGNS + "desc") is not None
    assert root.get("aria-labelledby") == "axis-title"
    titles = [g.findtext(SVGNS + "title") for g in root.iter(SVGNS + "g")]
    assert titles == spec["labels"]


def test_render_svg_positions_are_monotonic_and_in_frame():
    spec = _spec()
    root = ET.fromstring(T.render_svg(spec))
    xs = [float(t.get("x", "nan")) for t in root.iter(SVGNS + "text")]
    assert xs == sorted(xs)
    assert all(0 <= x <= 720 for x in xs)


# ----------------------------------------------------------------------- CLI
def test_cli_version():
    r = run_cli("--version")
    assert r.returncode == 0
    assert json.loads(r.stdout)["schema"] == T.SCHEMA


def test_cli_scores_clean():
    r = run_cli("--scores", "0.12,0.37,0.71,0.88", "--check")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "audit: clean" in r.stdout


def test_cli_stdin_matches_scores():
    a = run_cli("-", "--json", "--check", stdin='{"score":0.5}\n{"score":0.7}\n')
    b = run_cli("--scores", "0.5,0.7", "--json", "--check")
    assert a.returncode == b.returncode == 0
    assert json.loads(a.stdout)["ticks_exact"] == json.loads(b.stdout)["ticks_exact"]


def test_cli_json_is_the_only_stdout_payload():
    r = run_cli("--scores", "0,1", "--json")
    assert r.returncode == 0
    json.loads(r.stdout)  # would raise if a text report preceded the envelope


def test_cli_quiet_is_silent_on_success():
    r = run_cli("--scores", "0,1", "--quiet")
    assert r.returncode == 0 and r.stdout == ""


def test_cli_max_ticks_gate_returns_1():
    r = run_cli("--scores", "0,1", "--max-ticks", "3")
    assert r.returncode == 1
    assert "--max-ticks" in r.stdout


def test_cli_min_ticks_gate_returns_1():
    r = run_cli("--scores", "0,1", "--min-ticks", "40")
    assert r.returncode == 1


def test_cli_check_turns_findings_into_2():
    r = run_cli("--scores", "0,1", "--max-ticks", "3", "--check")
    assert r.returncode == 2


def test_cli_requires_a_source():
    r = run_cli()
    assert r.returncode == 2 and "error:" in r.stderr


def test_cli_rejects_two_sources():
    r = run_cli("x.json", "--scores", "1")
    assert r.returncode == 2


def test_cli_missing_file_is_2():
    r = run_cli("/nonexistent/scores.jsonl")
    assert r.returncode == 2 and "cannot read" in r.stderr


def test_cli_bad_json_is_2():
    r = run_cli("-", stdin="nope\n")
    assert r.returncode == 2 and "line 1" in r.stderr


def test_cli_empty_scores_flag_is_2():
    r = run_cli("--scores", ",")
    assert r.returncode == 2


def test_cli_zero_span_pad_zero_is_2():
    r = run_cli("--scores", "0.5,0.5", "--zero-span-pad", "0")
    assert r.returncode == 2


def test_cli_protected_out_is_refused_without_writing():
    target = "/home/jonathon/ZWork/w519-tick.txt"
    r = run_cli("--scores", "0,1", "--out", target)
    assert r.returncode == 2 and "protected" in r.stderr
    import os
    assert not os.path.exists(target)


def test_cli_protected_svg_is_refused():
    r = run_cli("--scores", "0,1", "--svg", "/home/jonathon/ZWork/a.svg")
    assert r.returncode == 2


def test_cli_writes_out_and_svg(tmp_path):
    out = tmp_path / "rep.txt"
    svg = tmp_path / "axis.svg"
    r = run_cli("--scores", "0.2,0.8", "--svg", str(svg), "--out", str(out),
                "--check")
    assert r.returncode == 0, r.stderr
    assert "audit: clean" in out.read_text()
    ET.parse(str(svg))


def test_cli_is_deterministic():
    a = run_cli("--scores", "0.1,0.9", "--json")
    b = run_cli("--scores", "0.1,0.9", "--json")
    assert a.stdout == b.stdout


def test_cli_markdown_flag():
    r = run_cli("--scores", "0,1", "--markdown")
    assert r.returncode == 0 and r.stdout.startswith("# Nice axis ticks")


def test_cli_thousands_flag_groups_labels():
    r = run_cli("--min", "0", "--max", "2000000", "--scores", "1",
                "--thousands", "--json")
    assert r.returncode == 0
    assert any("," in label for label in json.loads(r.stdout)["labels"])


def test_cli_domain_override_wins_over_data():
    r = run_cli("--scores", "0.5", "--min", "0", "--max", "10", "--json")
    assert json.loads(r.stdout)["domain"] == {"min": 0.0, "max": 10.0,
                                              "span": 10.0, "source": "data"}


def test_cli_inverted_override_is_2():
    r = run_cli("--scores", "0.5", "--min", "1", "--max", "0")
    assert r.returncode == 2


def test_cli_reads_file(tmp_path):
    p = tmp_path / "s.jsonl"
    p.write_text('{"score":0.4}\n{"score":0.6}\n')
    r = run_cli(str(p), "--check")
    assert r.returncode == 0


def test_cli_null_row_is_skipped_not_zero(tmp_path):
    # A null score must not drag the domain down to 0.
    p = tmp_path / "s.jsonl"
    p.write_text('{"score":0.5}\n{"score":null}\n{"score":0.9}\n')
    r = run_cli(str(p), "--json")
    assert r.returncode == 0
    doc = json.loads(r.stdout)
    assert doc["input"] == {"n": 2, "skipped_nulls": 1, "min": 0.5, "max": 0.9}
    assert doc["domain"]["min"] == 0.5


def test_cli_strict_null_is_2(tmp_path):
    p = tmp_path / "s.jsonl"
    p.write_text('{"score":0.5}\n{"score":null}\n')
    r = run_cli(str(p), "--strict-null")
    assert r.returncode == 2 and "null score" in r.stderr


def test_cli_field_flag(tmp_path):
    p = tmp_path / "s.json"
    p.write_text('[{"width_pp": 17.3, "pass_rate_pct": 72.0},'
                 ' {"width_pp": 5.5, "pass_rate_pct": 99.0}]')
    r = run_cli(str(p), "--field", "width_pp", "--json")
    assert r.returncode == 0
    assert json.loads(r.stdout)["input"]["max"] == 17.3


def test_cli_field_with_scores_is_2():
    r = run_cli("--scores", "1,2", "--field", "score")
    assert r.returncode == 2
