"""Offline tests for the tool-calling schema-repair & retry-cost benchmark.

Every assertion re-derives from the fixture and operators in
``tools/tool_schema_eval.py`` or from the committed ``results.json``.
No network, no credentials, no wall-clock, no randomness.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BENCH_PATH = REPO / "tools" / "tool_schema_eval.py"
RESULTS = HERE / "results.json"
CHART = HERE / "schema_repair_chart.svg"


def _load_bench():
    spec = importlib.util.spec_from_file_location("tool_schema_eval", BENCH_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["tool_schema_eval"] = mod
    spec.loader.exec_module(mod)
    return mod


B = _load_bench()


def _results() -> dict:
    return json.loads(RESULTS.read_text(encoding="utf-8"))


# --- determinism / committed artifacts -------------------------------------

def test_committed_results_match_in_process_rebuild() -> None:
    assert B.build_results() == _results()


def test_double_build_is_byte_identical() -> None:
    a = json.dumps(B.build_results(), sort_keys=True)
    b = json.dumps(B.build_results(), sort_keys=True)
    assert hashlib.sha256(a.encode()).hexdigest() == hashlib.sha256(b.encode()).hexdigest()


def test_committed_chart_matches_renderer() -> None:
    assert CHART.read_text(encoding="utf-8") == B.render_chart_svg(B.build_results())


def test_check_mode_reports_no_drift() -> None:
    assert B.main(["--check"]) == 0


def test_config_sha256_covers_the_pinned_config() -> None:
    r = _results()
    payload = json.dumps(B.benchmark_config(), sort_keys=True,
                         separators=(",", ":"), ensure_ascii=False)
    assert r["config_sha256"] == hashlib.sha256(payload.encode()).hexdigest()


def test_no_wall_clock_network_or_randomness() -> None:
    src = BENCH_PATH.read_text(encoding="utf-8")
    for banned in ("import time", "import socket", "import urllib",
                   "import requests", "datetime.now", "import random"):
        assert banned not in src, banned


# --- fixture invariants ----------------------------------------------------

def test_fixture_census_matches_results() -> None:
    c = _results()["dataset_census"]
    assert c["cases"] == len(B.CASES)
    assert c["tools"] == len(B.TOOLS)
    assert c["corruption_classes"] == len(B.CORRUPTION_CLASSES)
    assert sum(c["cases_by_class"].values()) == c["cases"]


def test_case_ids_are_unique_and_tools_are_declared() -> None:
    ids = [c["case_id"] for c in B.CASES]
    assert len(ids) == len(set(ids))
    for c in B.CASES:
        assert c["tool"] in B.TOOLS, c["case_id"]
        assert c["corruption_class"] in B.CORRUPTION_CLASSES, c["case_id"]


def test_expected_arguments_satisfy_their_own_schema() -> None:
    """Every ground-truth argument object must itself validate, or the
    fixture's notion of 'repaired' would be unreachable."""
    for c in B.CASES:
        if c["expected"] is not None:
            assert B.validate(c["expected"], c["tool"]) == [], c["case_id"]


def test_retry_outputs_satisfy_their_own_schema() -> None:
    for c in B.CASES:
        if c["retry_rounds"]:
            obj = json.loads(c["retry_output"])
            assert B.validate(obj, c["tool"]) == [], c["case_id"]


def test_a_case_without_an_expected_object_is_not_locally_repaired() -> None:
    for row in _results()["rows"]:
        case = next(c for c in B.CASES if c["case_id"] == row["case_id"])
        if case["expected"] is None:
            assert row["locally_repaired"] is False, row["case_id"]
            assert row["semantic_match"] is False, row["case_id"]


def test_fixture_keeps_its_three_failure_modes() -> None:
    """The benchmark measures nothing unless all three outcomes exist:
    locally repaired, retry-rescuable, and unrecoverable."""
    rows = _results()["rows"]
    assert any(r["locally_repaired"] for r in rows)
    assert any(r["retry_rounds"] > 0 for r in rows)
    assert any(not r["locally_repaired"] and r["retry_rounds"] == 0 for r in rows)


def test_fixture_keeps_a_schema_valid_but_wrong_answer() -> None:
    """A silent semantic error must stay in the fixture: a validator
    cannot see it, so it is the case no repair and no retry fixes."""
    rows = _results()["rows"]
    silent = [r for r in rows if r["schema_valid"] and not r["semantic_match"]]
    assert silent, "fixture lost its schema-valid-but-wrong case"


# --- repair operators ------------------------------------------------------

def test_operators_are_pure_and_idempotent_on_clean_json() -> None:
    clean = '{"a": 1, "b": "x"}'
    for name, fn in B.OPERATORS:
        assert fn(clean) == clean, name


def test_every_operator_is_a_string_to_string_function() -> None:
    for name, fn in B.OPERATORS:
        out = fn('{"a": 1}')
        assert isinstance(out, str), name


def test_repair_reports_only_operators_that_changed_the_text() -> None:
    rep = B.repair('{"city": "Oslo", "unit": "c"}')
    assert rep["applied"] == []
    assert rep["parsed"] is True


def test_truncated_output_is_closed_by_balancing_braces() -> None:
    rep = B.repair('{"account_id": "ACC-4410", "amount": 250.0')
    assert "balance_braces" in rep["applied"]
    assert rep["parsed"] is True


def test_json_string_is_unwrapped_before_extraction() -> None:
    """An escaped object has no literal braces to scan; extraction first
    would leave the escapes intact and the parse would fail."""
    rep = B.repair('"{\\"query\\": \\"raft leader election\\", \\"top_k\\": 5}"')
    assert rep["applied"][0] == "unwrap_json_string"
    assert rep["parsed"] is True
    assert rep["object"] == {"query": "raft leader election", "top_k": 5}


def test_prose_before_the_object_is_discarded() -> None:
    rep = B.repair('Sure! Here it is:\n{"query": "a", "top_k": 5}')
    assert "extract_object" in rep["applied"]
    assert rep["object"] == {"query": "a", "top_k": 5}


def test_braces_inside_strings_do_not_confuse_extraction() -> None:
    rep = B.repair('note: {"title": "a } b", "priority": 2}')
    assert rep["object"] == {"title": "a } b", "priority": 2}


def test_single_quote_operator_refuses_mixed_quotes() -> None:
    """Rewriting quotes in a string that already uses doubles would
    corrupt the values; the operator must leave it alone."""
    assert B.op_single_quotes('{"a": "it\'s"}') == '{"a": "it\'s"}'
    assert B.op_single_quotes("{'a': 'b'}") == '{"a": "b"}'


def test_python_literals_are_translated() -> None:
    assert B.op_python_literals('{"a": True, "b": False, "c": None}') == \
        '{"a": true, "b": false, "c": null}'


def test_comment_stripper_ignores_comment_markers_inside_strings() -> None:
    assert B.op_strip_comments('{"url": "http://x/y", "k": 1}') == \
        '{"url": "http://x/y", "k": 1}'
    assert B.op_strip_comments('{"k": 1 // drop\n}') == '{"k": 1 \n}'


# --- strict parsing --------------------------------------------------------

def test_duplicate_key_is_a_parse_failure_not_a_silent_last_wins() -> None:
    rep = B.repair('{"a": 1, "a": 2}')
    assert rep["parsed"] is False
    assert "duplicate key" in rep["parse_error"]


def test_nan_and_infinity_are_rejected() -> None:
    for literal in ("NaN", "Infinity"):
        rep = B.repair('{"amount": %s}' % literal)
        assert rep["parsed"] is False, literal


def test_top_level_must_be_an_object() -> None:
    assert B.repair("[1, 2]")["parsed"] is False


# --- schema validation -----------------------------------------------------

def test_missing_required_argument_is_reported() -> None:
    assert B.validate({"city": "Oslo"}, "get_weather") == ["missing required unit"]


def test_undeclared_argument_is_reported() -> None:
    errors = B.validate({"city": "Oslo", "unit": "c", "nope": 1}, "get_weather")
    assert errors == ["undeclared arg nope"]


def test_enum_violation_is_reported() -> None:
    errors = B.validate({"city": "Oslo", "unit": "kelvin"}, "get_weather")
    assert errors == ["unit='kelvin' not in ['c', 'f']"]


def test_bool_is_not_an_integer() -> None:
    errors = B.validate({"query": "a", "top_k": True}, "search_docs")
    assert errors == ["top_k must be integer"]


def test_null_is_not_an_array() -> None:
    errors = B.validate({"title": "t", "priority": 1, "labels": None}, "create_ticket")
    assert errors == ["labels must be array"]


def test_validate_is_order_independent() -> None:
    a = B.validate({"title": "t", "priority": 1, "z": 1, "y": 2}, "create_ticket")
    b = B.validate({"y": 2, "z": 1, "priority": 1, "title": "t"}, "create_ticket")
    assert a == b


def test_coercion_only_touches_declared_numeric_and_boolean_fields() -> None:
    obj, notes = B.coerce({"query": "5", "top_k": "7"}, "search_docs")
    assert obj == {"query": "5", "top_k": 7}
    assert notes == ["top_k: str->integer"]


def test_coercion_refuses_a_non_integral_float_for_an_integer_field() -> None:
    obj, notes = B.coerce({"query": "a", "top_k": "2.5"}, "search_docs")
    assert obj["top_k"] == "2.5"
    assert notes == []
    assert B.validate(obj, "search_docs") == ["top_k must be integer"]


def test_coercion_leaves_an_enum_string_alone() -> None:
    obj, notes = B.coerce({"account_id": "A", "amount": 1, "currency": "1"}, "transfer_funds")
    assert obj["currency"] == "1"
    assert notes == []


# --- scoring ---------------------------------------------------------------

def test_locally_repaired_is_exact_argument_equality_not_schema_validity() -> None:
    rows = {r["case_id"]: r for r in _results()["rows"]}
    for row in rows.values():
        if row["locally_repaired"]:
            assert row["schema_valid"] is True
            assert row["semantic_match"] is True
        if row["schema_valid"] and not row["semantic_match"]:
            assert row["locally_repaired"] is False


def test_semantic_match_never_true_without_an_expected_object() -> None:
    for r in _results()["rows"]:
        case = next(c for c in B.CASES if c["case_id"] == r["case_id"])
        if case["expected"] is None:
            assert r["semantic_match"] is False


def test_rates_are_consistent_with_the_rows() -> None:
    r = _results()
    rows = r["rows"]
    n = len(rows)
    assert r["headline"]["parse_recovery_rate"] == round(
        sum(1 for x in rows if x["parse_ok"]) / n, 4)
    assert r["headline"]["schema_valid_rate"] == round(
        sum(1 for x in rows if x["schema_valid"]) / n, 4)
    assert r["headline"]["local_repair_rate"] == round(
        sum(1 for x in rows if x["locally_repaired"]) / n, 4)
    assert r["headline"]["locally_repaired"] == sum(
        1 for x in rows if x["locally_repaired"])


def test_by_class_counts_partition_the_cases() -> None:
    for cls, rec in _results()["by_class"].items():
        members = [r for r in _results()["rows"] if r["corruption_class"] == cls]
        assert rec["cases"] == len(members)
        assert rec["parse_ok"] == sum(1 for r in members if r["parse_ok"])
        assert rec["schema_valid"] == sum(1 for r in members if r["schema_valid"])
        assert rec["locally_repaired"] == sum(1 for r in members if r["locally_repaired"])
        assert rec["retry_rescuable"] == sum(1 for r in members if r["retry_rounds"] > 0)
        assert rec["locally_repaired"] + rec["retry_rescuable"] <= rec["cases"]


def test_operator_hits_count_only_applied_operators() -> None:
    rows = _results()["rows"]
    for name in B.OPERATORS and [n for n, _ in B.OPERATORS]:
        assert _results()["operator_hits"][name] == sum(
            1 for r in rows if name in r["operators_applied"])


# --- retry cost ------------------------------------------------------------

def test_zero_retry_budget_costs_nothing_and_resolves_only_local_repairs() -> None:
    b = _results()["retry_budgets"][0]
    assert b["max_retries"] == 0
    assert b["overhead_tokens"] == 0
    assert b["retry_attempts"] == 0
    assert b["resolved"] == _results()["headline"]["locally_repaired"]


def test_resolved_never_decreases_and_overhead_never_decreases() -> None:
    budgets = _results()["retry_budgets"]
    assert [b["max_retries"] for b in budgets] == B.MAX_RETRIES_GRID
    assert [b["resolved"] for b in budgets] == sorted(b["resolved"] for b in budgets)
    assert [b["overhead_tokens"] for b in budgets] == sorted(
        b["overhead_tokens"] for b in budgets)


def test_every_case_is_accounted_for_exactly_once_per_budget() -> None:
    for b in _results()["retry_budgets"]:
        assert len(b["cases"]) == len(B.CASES)
        assert b["resolved"] + b["unresolved"] == len(B.CASES)
        assert sum(1 for c in b["cases"] if c["resolved"]) == b["resolved"]
        assert sum(c["overhead_tokens"] for c in b["cases"]) == b["overhead_tokens"]
        assert sum(c["attempts"] for c in b["cases"]) == b["retry_attempts"]


def test_a_case_needing_more_rounds_than_the_budget_stays_unresolved() -> None:
    """c12 needs two rounds, so a one-round budget must not resolve it —
    the budget is a cap on attempts, not a wish."""
    one = next(b for b in _results()["retry_budgets"] if b["max_retries"] == 1)
    c12 = next(c for c in one["cases"] if c["case_id"] == "c12")
    assert c12["resolved"] is False
    assert c12["overhead_tokens"] == 0
    two = next(b for b in _results()["retry_budgets"] if b["max_retries"] == 2)
    assert next(c for c in two["cases"] if c["case_id"] == "c12")["resolved"] is True


def test_extra_budget_beyond_the_needed_rounds_buys_nothing() -> None:
    last = _results()["retry_budgets"][-1]
    prev = _results()["retry_budgets"][-2]
    assert last["resolved"] == prev["resolved"]
    assert last["overhead_tokens"] == prev["overhead_tokens"]


def test_tokens_per_resolved_case_matches_its_definition() -> None:
    for b in _results()["retry_budgets"]:
        expected = round(b["overhead_tokens"] / b["resolved"], 2) if b["resolved"] else 0.0
        assert b["tokens_per_resolved_case"] == expected


def test_retry_overhead_includes_both_prompt_and_completion() -> None:
    b = next(x for x in _results()["retry_budgets"] if x["max_retries"] == 1)
    for case_row, case in zip(b["cases"], B.CASES):
        if case_row["path"] != "model_retry":
            continue
        error = "; ".join(
            next(r for r in _results()["rows"]
                 if r["case_id"] == case["case_id"])["schema_errors"])
        want = (B.retry_prompt_tokens(case, error)
                + B.tokens(case["retry_output"])) * case["retry_rounds"]
        assert case_row["overhead_tokens"] == want, case["case_id"]


def test_unrecoverable_cases_are_exactly_the_ones_with_no_path() -> None:
    r = _results()
    last = r["retry_budgets"][-1]
    want = sorted(c["case_id"] for c in last["cases"] if not c["resolved"])
    assert r["headline"]["unrecoverable_cases"] == want
    assert want, "a benchmark where every case is recoverable measures no ceiling"


def test_token_model_is_ceil_chars_over_four() -> None:
    assert B.tokens("") == 0
    assert B.tokens("abc") == 1
    assert B.tokens("abcd") == 1
    assert B.tokens("abcde") == 2


# --- chart -----------------------------------------------------------------

def test_chart_is_accessible_svg() -> None:
    svg = CHART.read_text(encoding="utf-8")
    assert svg.startswith("<svg")
    assert 'role="img"' in svg
    assert 'aria-labelledby="tool-schema-repair-title tool-schema-repair-desc"' in svg
    assert '<title id="tool-schema-repair-title">' in svg
    assert '<desc id="tool-schema-repair-desc">' in svg


def test_chart_is_well_formed_and_dark() -> None:
    svg = CHART.read_text(encoding="utf-8")
    ET.fromstring(svg)
    assert f'fill="{B.BG}"' in svg
    assert B.TEXT in svg and B.MUTED in svg
    assert not re.search(r"#[fF]{6}\b", svg), "pure white on dark background"


def test_chart_draws_one_bar_segment_per_outcome_and_one_point_per_budget() -> None:
    svg = CHART.read_text(encoding="utf-8")
    by_class = _results()["by_class"]
    segments = sum(1 for rec in by_class.values()
                   if rec["locally_repaired"] > 0) \
        + sum(1 for rec in by_class.values() if rec["retry_rescuable"] > 0) \
        + sum(1 for rec in by_class.values()
              if rec["cases"] - rec["locally_repaired"] - rec["retry_rescuable"] > 0)
    assert svg.count("<rect ") == segments + 1 + 2 + 3  # bars + bg + panels + legend
    assert svg.count("<circle ") == len(B.MAX_RETRIES_GRID)


def test_chart_escapes_ampersands() -> None:
    svg = CHART.read_text(encoding="utf-8")
    assert "&amp;" in svg
    assert " & " not in svg
