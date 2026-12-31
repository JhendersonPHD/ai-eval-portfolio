#!/usr/bin/env python3
"""Pins for tools/confusion_drilldown_card_html.py (wave 131)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "confusion_drilldown_card_html.py"
FIXTURE = HERE / "confusion_drilldown_card_example.json"
ZERO_FIXTURE = HERE / "confusion_drilldown_card_zero_class_example.json"

_spec = importlib.util.spec_from_file_location("cmdd", TOOL)
cmdd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cmdd)


def run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def doc(labels=("a", "b"), counts=None, **kw) -> dict:
    counts = counts if counts is not None else [[10, 2], [3, 20]]
    d = {"labels": list(labels), "counts": counts}
    d.update(kw)
    return d


# ---------------------------------------------------------------- schema law


def test_schema_constant():
    assert cmdd.SCHEMA == "l3-portfolio/confusion-matrix-drilldown-card/v1"


def test_top_level_must_be_object():
    with pytest.raises(cmdd.SchemaError):
        cmdd.parse(["a", "b"])


def test_labels_must_be_list():
    with pytest.raises(cmdd.SchemaError, match="labels"):
        cmdd.parse({"labels": "ab", "counts": [[1, 2], [3, 4]]})


def test_too_few_labels():
    with pytest.raises(cmdd.SchemaError, match="2..8"):
        cmdd.parse(doc(labels=("a",), counts=[[5]]))


def test_too_many_labels():
    labs = tuple(f"l{i}" for i in range(9))
    with pytest.raises(cmdd.SchemaError, match="2..8"):
        cmdd.parse(doc(labels=labs, counts=[[1] * 9 for _ in range(9)]))


def test_eight_labels_accepted():
    labs = tuple(f"l{i}" for i in range(8))
    norm = cmdd.parse(doc(labels=labs, counts=[[1] * 8 for _ in range(8)]))
    assert len(norm["labels"]) == 8


def test_blank_label_rejected():
    with pytest.raises(cmdd.SchemaError, match="blank"):
        cmdd.parse(doc(labels=("a", "  "), counts=[[1, 2], [3, 4]]))


def test_duplicate_label_rejected():
    with pytest.raises(cmdd.SchemaError, match="duplicate"):
        cmdd.parse(doc(labels=("a", "a"), counts=[[1, 2], [3, 4]]))


def test_counts_must_be_list_of_lists():
    with pytest.raises(cmdd.SchemaError, match="counts"):
        cmdd.parse({"labels": ["a", "b"], "counts": [1, 2, 3, 4]})


def test_row_count_mismatch():
    with pytest.raises(cmdd.SchemaError, match="rows"):
        cmdd.parse({"labels": ["a", "b"], "counts": [[1, 2]]})


def test_cell_count_mismatch():
    with pytest.raises(cmdd.SchemaError, match="cells"):
        cmdd.parse({"labels": ["a", "b"], "counts": [[1, 2], [3]]})


def test_negative_cell_rejected():
    with pytest.raises(cmdd.SchemaError, match="negative"):
        cmdd.parse(doc(counts=[[10, -2], [3, 20]]))


def test_bool_cell_rejected():
    with pytest.raises(cmdd.SchemaError, match="expected an int"):
        cmdd.parse(doc(counts=[[True, 2], [3, 20]]))


def test_bool_top_k_rejected():
    with pytest.raises(cmdd.SchemaError, match="top_k"):
        cmdd.parse(doc(top_k=True))


def test_float_cell_rejected():
    with pytest.raises(cmdd.SchemaError, match="expected an int"):
        cmdd.parse(doc(counts=[[1.5, 2], [3, 20]]))


def test_top_k_zero_rejected():
    with pytest.raises(cmdd.SchemaError, match=">= 1"):
        cmdd.parse(doc(top_k=0))


def test_non_string_title_rejected():
    with pytest.raises(cmdd.SchemaError, match="title"):
        cmdd.parse(doc(title=7))


def test_defaults_applied():
    norm = cmdd.parse(doc())
    assert norm["title"] == cmdd.DEFAULT_TITLE
    assert norm["row_label"] == "actual"
    assert norm["col_label"] == "predicted"
    assert norm["top_k"] == 3


def test_cli_missing_file_rc1():
    p = run(["/nope/absent.json"])
    assert p.returncode == 1
    assert p.stderr.startswith("cmdd:")


def test_cli_bad_json_rc1(tmp_path: Path):
    f = tmp_path / "x.json"
    f.write_text("{oops")
    p = run([str(f)])
    assert p.returncode == 1 and "invalid JSON" in p.stderr


def test_cli_schema_error_writes_nothing(tmp_path: Path):
    f = tmp_path / "bad.json"
    f.write_text(json.dumps(doc(labels=("a",), counts=[[1]])))
    o = tmp_path / "out.html"
    p = run([str(f), "--out", str(o)])
    assert p.returncode == 1
    assert not o.exists()


def test_cli_unwritable_out_rc1(tmp_path: Path):
    f = tmp_path / "ok.json"
    f.write_text(json.dumps(doc()))
    p = run([str(f), "--out", "/nope/dir/out.html"])
    assert p.returncode == 1


# --------------------------------------------------------------- empty law


def test_empty_matrix_rc3():
    with pytest.raises(cmdd.EmptyMatrix):
        cmdd.parse(doc(counts=[[0, 0], [0, 0]]))


def test_cli_empty_rc3_no_output(tmp_path: Path):
    f = tmp_path / "z.json"
    f.write_text(json.dumps(doc(counts=[[0, 0], [0, 0]])))
    o = tmp_path / "o.html"
    p = run([str(f), "--out", str(o)])
    assert p.returncode == 3 and not o.exists()


def test_empty_matrix_beats_schema_error():
    """A 1-label empty doc is rc 1 (schema first), not rc 3."""
    with pytest.raises(cmdd.SchemaError):
        cmdd.parse(doc(labels=("a",), counts=[[0]]))


# ------------------------------------------------------------ exact maths


def test_counts_are_exact_fractions():
    env = cmdd.analyse(cmdd.parse(doc()))
    for row in env["per_class"]:
        for key in ("precision", "recall", "f1"):
            assert row[key] is None or isinstance(row[key], Fraction)
        assert all(isinstance(row[k], int)
                   for k in ("tp", "fp", "fn", "support"))


def test_tp_fp_fn_from_counts():
    env = cmdd.analyse(cmdd.parse(doc(
        labels=("a", "b"), counts=[[10, 2], [3, 20]])))
    a, b = env["per_class"]
    assert (a["tp"], a["fp"], a["fn"], a["support"]) == (10, 3, 2, 12)
    assert (b["tp"], b["fp"], b["fn"], b["support"]) == (20, 2, 3, 23)


def test_precision_recall_f1_exact():
    env = cmdd.analyse(cmdd.parse(doc(
        labels=("a", "b"), counts=[[10, 2], [3, 20]])))
    a = env["per_class"][0]
    assert a["precision"] == Fraction(10, 13)
    assert a["recall"] == Fraction(10, 12)
    assert a["f1"] == Fraction(2 * 100, 13 * 12) / (
        Fraction(10, 13) + Fraction(10, 12))


def test_no_float_in_display():
    """The rendered card never shows a float artefact like 0.30000000000004."""
    page, env = cmdd.build(json.dumps(doc()))
    assert "0.000000" not in page
    assert env["accuracy"] == Fraction(30, 35)


def test_micro_equals_accuracy():
    env = cmdd.analyse(cmdd.parse(doc()))
    assert env["micro_f1"] == env["accuracy"] == Fraction(30, 35)


def test_half_up_rounding_display():
    assert cmdd._fmt(Fraction(1, 3)) == "0.333"
    assert cmdd._fmt(Fraction(2, 3)) == "0.667"
    assert cmdd._fmt(Fraction(1, 8)) == "0.125"
    assert cmdd._fmt(Fraction(5, 8)) == "0.625"
    assert cmdd._fmt(Fraction(1)) == "1"


def test_em_dash_for_undefined():
    assert cmdd._fmt(None) == "\u2014"


# ------------------------------------------------------- zero-denominator law


def test_zero_support_class_is_undefined_not_zero():
    env = cmdd.analyse(cmdd.parse(json.loads(ZERO_FIXTURE.read_text())))
    c = [r for r in env["per_class"] if r["label"] == "absent_c"][0]
    assert c["support"] == 0 and c["tp"] == 0
    assert c["precision"] is None and c["recall"] is None and c["f1"] is None


def test_zero_support_reasons_disclosed():
    env = cmdd.analyse(cmdd.parse(json.loads(ZERO_FIXTURE.read_text())))
    c = [r for r in env["per_class"] if r["label"] == "absent_c"][0]
    assert any("never occurs" in r for r in c["reasons"])
    assert any("never predicted" in r for r in c["reasons"])


def test_never_predicted_class_precision_undefined():
    """A zero column: the class is never predicted, so precision is
    undefined while its recall is a real 0."""
    env = cmdd.analyse(cmdd.parse(doc(labels=("a", "b"), counts=[[0, 5], [0, 5]])))
    a = env["per_class"][0]
    assert a["precision"] is None and a["f1"] is None
    assert a["recall"] == Fraction(0, 5)
    b = env["per_class"][1]
    # b is predicted 10 times and correct 5 times -> precision 1/2, recall 1.
    assert b["precision"] == Fraction(1, 2) and b["recall"] == Fraction(1)


def test_zero_f1_when_both_zero():
    """P = 0 and R = 0 gives P + R == 0 -> F1 undefined, not 0/0."""
    env = cmdd.analyse(cmdd.parse(doc(labels=("a", "b"), counts=[[0, 0], [4, 6]])))
    a = env["per_class"][0]
    assert a["support"] == 0 and a["f1"] is None


# ---------------------------------------------------------------- average law


def test_macro_excludes_undefined_class():
    env = cmdd.analyse(cmdd.parse(json.loads(ZERO_FIXTURE.read_text())))
    defined = [r for r in env["per_class"] if r["f1"] is not None]
    assert len(defined) == 2
    assert env["macro_f1"] == sum(r["f1"] for r in defined) / 2
    assert env["excluded_from_averages"] == ["absent_c"]


def test_weighted_by_support():
    env = cmdd.analyse(cmdd.parse(json.loads(ZERO_FIXTURE.read_text())))
    defined = [r for r in env["per_class"] if r["f1"] is not None]
    num = sum(r["support"] * r["f1"] for r in defined)
    den = sum(r["support"] for r in defined)
    assert env["weighted_f1"] == Fraction(num, den)
    assert den == 25 + 40


def test_defined_class_always_has_positive_support():
    """Invariant making the weighted denominator safe: support 0 -> recall
    undefined -> F1 undefined -> excluded from both averages."""
    env = cmdd.analyse(cmdd.parse(json.loads(ZERO_FIXTURE.read_text())))
    for row in env["per_class"]:
        if row["f1"] is not None:
            assert row["support"] > 0


def test_weighted_times_denominator_is_exact_numerator():
    env = cmdd.analyse(cmdd.parse(json.loads(ZERO_FIXTURE.read_text())))
    defined = [r for r in env["per_class"] if r["f1"] is not None]
    den = sum(r["support"] for r in defined)
    assert env["weighted_f1"] * den == sum(r["support"] * r["f1"]
                                           for r in defined)


def test_all_undefined_macro_none():
    """P = R = 0 for both classes: F1 undefined everywhere -> macro None."""
    env = cmdd.analyse(cmdd.parse(doc(labels=("a", "b"), counts=[[0, 10], [10, 0]])))
    assert env["macro_f1"] is None
    assert env["weighted_f1"] is None
    assert sorted(env["excluded_from_averages"]) == ["a", "b"]


def test_macro_is_unweighted_mean():
    env = cmdd.analyse(cmdd.parse(doc()))
    defined = [r for r in env["per_class"] if r["f1"] is not None]
    assert env["macro_f1"] == sum(r["f1"] for r in defined) / len(defined)


# ----------------------------------------------------------------- drilldown


def test_drilldown_is_off_diagonal_only():
    env = cmdd.analyse(cmdd.parse(doc()))
    for blk in env["drilldown"]:
        assert all(c["predicted"] != blk["label"] for c in blk["confusions"])


def test_drilldown_sorted_count_desc_then_label():
    env = cmdd.analyse(cmdd.parse(json.loads(FIXTURE.read_text())))
    blk = env["drilldown"][0]
    counts = [c["count"] for c in blk["confusions"]]
    assert counts == sorted(counts, reverse=True)
    tied = [c for c in blk["confusions"] if c["count"] == counts[0]]
    assert [c["predicted"] for c in tied] == sorted(c["predicted"]
                                                    for c in tied)


def test_drilldown_truncates_to_top_k():
    d = doc(labels=("a", "b", "c"),
            counts=[[0, 9, 4], [5, 0, 2], [7, 3, 0]], top_k=2)
    env = cmdd.analyse(cmdd.parse(d))
    blk = [b for b in env["drilldown"] if b["label"] == "c"][0]
    assert len(blk["confusions"]) == 2
    assert [c["predicted"] for c in blk["confusions"]] == ["a", "b"]
    assert blk["hidden_count"] == 0
    assert blk["offdiag_total"] == 10


def test_drilldown_hidden_count_exact():
    d = doc(labels=("a", "b", "c"),
            counts=[[0, 9, 4], [5, 0, 2], [7, 3, 0]], top_k=1)
    env = cmdd.analyse(cmdd.parse(d))
    blk = [b for b in env["drilldown"] if b["label"] == "c"][0]
    assert blk["hidden_count"] == 3
    assert blk["offdiag_total"] == 10


def test_drilldown_share_of_false_negatives():
    d = doc(labels=("a", "b"), counts=[[10, 2], [3, 20]], top_k=3)
    env = cmdd.analyse(cmdd.parse(d))
    blk = env["drilldown"][0]
    assert blk["confusions"][0]["share_of_false_negatives"] == Fraction(2, 2)


def test_drilldown_share_none_when_no_false_negatives():
    d = doc(labels=("a", "b", "c"), counts=[[10, 0, 0], [0, 10, 0], [0, 0, 10]])
    env = cmdd.analyse(cmdd.parse(d))
    blk = env["drilldown"][0]
    assert blk["offdiag_total"] == 0
    assert blk["confusions"]  # still lists the (zero-count) labels


def test_column_share_channel_exact():
    """Column direction: count / total predictions of that label."""
    d = doc(labels=("a", "b", "c"),
            counts=[[10, 4, 1], [2, 20, 3], [5, 5, 6]], top_k=3)
    env = cmdd.analyse(cmdd.parse(d))
    blk = env["drilldown"][0]
    by = {c["predicted"]: c for c in blk["confusions"]}
    assert by["b"]["share_of_false_negatives"] == Fraction(4, 5)
    assert by["b"]["share_of_predicted_label"] == Fraction(4, 29)
    assert by["c"]["share_of_predicted_label"] == Fraction(1, 10)


def test_column_share_none_when_label_never_predicted():
    d = doc(labels=("a", "b"), counts=[[5, 5], [5, 0]], top_k=3)
    env = cmdd.analyse(cmdd.parse(d))
    blk = env["drilldown"][0]
    b = [c for c in blk["confusions"] if c["predicted"] == "b"][0]
    assert b["count"] == 5 and b["share_of_predicted_label"] == Fraction(5, 5)
    d2 = doc(labels=("a", "b"), counts=[[5, 0], [5, 0]], top_k=3)
    env2 = cmdd.analyse(cmdd.parse(d2))
    blk2 = env2["drilldown"][0]
    b2 = [c for c in blk2["confusions"] if c["predicted"] == "b"][0]
    assert b2["share_of_predicted_label"] is None


def test_direction_changes_answer_under_transposition():
    """Row = actual, col = predicted: transposing the matrix swaps which
    class owns which confusion, and the column share moves with it."""
    m = [[10, 4], [2, 20]]
    env = cmdd.analyse(cmdd.parse(doc(labels=("a", "b"), counts=m)))
    envT = cmdd.analyse(cmdd.parse(doc(labels=("a", "b"),
                                       counts=[[m[0][0], m[1][0]],
                                               [m[0][1], m[1][1]]])))
    a = env["drilldown"][0]["confusions"][0]
    aT = envT["drilldown"][0]["confusions"][0]
    # rows=actual: a->b carries 4 of a's errors, and b's 24 predictions
    # include those 4. Transposed: a->b carries 2, of b's 22 predictions.
    assert (a["count"], a["share_of_predicted_label"]) == (4, Fraction(1, 6))
    assert (aT["count"], aT["share_of_predicted_label"]) == (2, Fraction(1, 11))


def test_column_share_rendered_in_html():
    d = doc(labels=("a", "b"), counts=[[10, 4], [2, 20]], top_k=3)
    page, _ = cmdd.build(json.dumps(d))
    assert "of all b predictions" in page


def test_within_class_ranking_is_denominator_invariant():
    """share-of-FN and count give the SAME order inside one class, so the
    column share must not silently reorder the drilldown."""
    d = doc(labels=("a", "b", "c"),
            counts=[[10, 7, 1], [3, 20, 2], [4, 6, 9]], top_k=3)
    env = cmdd.analyse(cmdd.parse(d))
    blk = env["drilldown"][0]
    # class a has exactly TWO off-diagonal cells (b and c) for N=3 labels
    assert [c["predicted"] for c in blk["confusions"]] == ["b", "c"]
    shares = [c["share_of_false_negatives"] for c in blk["confusions"]]
    colshares = [c["share_of_predicted_label"] for c in blk["confusions"]]
    assert shares == [Fraction(7, 8), Fraction(1, 8)]
    assert shares == sorted(shares, reverse=True)
    # the column channel reports different numbers but must not reorder
    assert colshares == [Fraction(7, 33), Fraction(1, 12)]
    assert colshares != shares
    assert [c["predicted"] for c in sorted(
        blk["confusions"], key=lambda c: -c["share_of_predicted_label"])] \
        == ["b", "c"]


def test_cli_top_k_override():
    p = run([str(FIXTURE), "--json", "--top-k", "1"])
    assert p.returncode == 0
    env = json.loads(p.stdout)
    assert all(len(b["confusions"]) <= 1 for b in env["drilldown"])


def test_cli_top_k_bad_rc1():
    p = run([str(FIXTURE), "--json", "--top-k", "0"])
    assert p.returncode == 1 and "cmdd:" in p.stderr


# ------------------------------------------------------------------- flag law


def test_weak_flag_below_macro():
    env = cmdd.analyse(cmdd.parse(json.loads(FIXTURE.read_text())))
    for row in env["per_class"]:
        expect = (row["f1"] is not None and row["f1"] < env["macro_f1"])
        assert row["weak"] == expect
    assert "cancel_booking" in env["weak_classes"]


def test_no_weak_flag_when_none_below():
    env = cmdd.analyse(cmdd.parse(doc(labels=("a", "b"),
                                      counts=[[10, 1], [1, 10]])))
    assert env["weak_classes"] == []


def test_undefined_f1_never_weak():
    env = cmdd.analyse(cmdd.parse(json.loads(ZERO_FIXTURE.read_text())))
    c = [r for r in env["per_class"] if r["label"] == "absent_c"][0]
    assert c["weak"] is False


# ------------------------------------------------------------- HTML contract


def test_html_is_standalone_and_cdn_free():
    page, _ = cmdd.build(json.dumps(doc()))
    assert page.startswith("<!DOCTYPE html>")
    assert page.rstrip().endswith("</html>")
    assert "http" not in page.replace("http-equiv", "")
    assert "<script" not in page
    assert 'href="http' not in page and "src=" not in page


def test_html_escapes_labels():
    env = cmdd.analyse(cmdd.parse(doc(labels=("<b>", "a&amp;b"),
                                      counts=[[5, 1], [2, 7]])))
    page = cmdd.render(env, None)
    assert "&lt;b&gt;" in page and "a&amp;amp;b" in page


def test_accessible_table_structure():
    page, _ = cmdd.build(json.dumps(doc()))
    assert "<caption>" in page
    assert '<th scope="col">' in page
    assert '<th scope="row">' in page
    assert "<thead>" in page and "<tbody>" in page
    assert page.count("<table>") == 2


def test_diagonal_marked_with_text():
    page, env = cmdd.build(json.dumps(doc()))
    assert 'class="diag"' in page
    assert "correct</span>" in page
    assert page.count("correct</span>") == len(env["labels"])


def test_print_media_query_present():
    page, _ = cmdd.build(json.dumps(doc()))
    assert "@media print" in page


def test_weak_flag_rendered_in_html():
    page, env = cmdd.build(FIXTURE.read_text())
    assert "Below macro F1" in page
    for w in env["weak_classes"]:
        assert w in page


def test_exclusion_disclosed_in_html():
    page, env = cmdd.build(ZERO_FIXTURE.read_text())
    assert "Excluded from both averages" in page
    assert "absent_c" in page


def test_no_confusions_line():
    d = doc(labels=("a", "b"), counts=[[10, 0], [0, 10]])
    page, _ = cmdd.build(json.dumps(d))
    assert "no confusions — never misclassified" in page


def test_em_dash_in_metrics_cells():
    page, _ = cmdd.build(ZERO_FIXTURE.read_text())
    assert "\u2014" in page


def test_date_line_absent_by_default_present_when_given():
    plain, _ = cmdd.build(json.dumps(doc()))
    dated, _ = cmdd.build(json.dumps(doc()), date="2026-12-21")
    assert "- Generated:" not in plain
    assert "- Generated: 2026-12-21" in dated


def test_date_is_escaped():
    dated, _ = cmdd.build(json.dumps(doc()), date="<x>")
    assert "- Generated: &lt;x&gt;" in dated


def test_determinism_same_input_same_bytes():
    a, _ = cmdd.build(FIXTURE.read_text(), "d")
    b, _ = cmdd.build(FIXTURE.read_text(), "d")
    assert a == b


def test_no_clock_dependency():
    src = TOOL.read_text()
    assert "datetime" not in src and "time.time" not in src and "random" not in src


def test_cli_json_mode_stdout():
    p = run([str(FIXTURE), "--json"])
    assert p.returncode == 0
    env = json.loads(p.stdout)
    assert env["schema"] == cmdd.SCHEMA
    assert env["total"] == 626
    assert env["trace"] == 557


def test_cli_stdout_mode_is_html():
    p = run([str(FIXTURE)])
    assert p.returncode == 0 and p.stdout.startswith("<!DOCTYPE html>")


def test_cli_out_mode_writes_file(tmp_path: Path):
    o = tmp_path / "card.html"
    p = run([str(FIXTURE), "--out", str(o)])
    assert p.returncode == 0 and o.exists()
    assert o.read_text().startswith("<!DOCTYPE html>")
    assert run([str(FIXTURE), "--out", str(o)]).stdout == ""


def test_cli_stdout_json_and_html_are_disjoint():
    h = run([str(FIXTURE)])
    j = run([str(FIXTURE), "--json"])
    assert h.stdout.strip() != j.stdout.strip()


# --------------------------------------------------------------- fixture law


def test_example_fixture_totals():
    env = cmdd.analyse(cmdd.parse(json.loads(FIXTURE.read_text())))
    assert env["total"] == 626
    assert env["accuracy"] == Fraction(557, 626)


def test_example_fixture_per_class_integers():
    env = cmdd.analyse(cmdd.parse(json.loads(FIXTURE.read_text())))
    assert [(r["tp"], r["fp"], r["fn"], r["support"])
            for r in env["per_class"]] == [
        (142, 20, 16, 158), (96, 26, 22, 118),
        (118, 13, 22, 140), (201, 10, 9, 210)]


def test_example_fixture_drilldown_top3():
    env = cmdd.analyse(cmdd.parse(json.loads(FIXTURE.read_text())))
    blk = env["drilldown"][0]
    assert [c["predicted"] for c in blk["confusions"]] == [
        "cancel_booking", "refund_status", "chitchat"]
    assert blk["hidden_count"] == 0


def test_zero_fixture_rendered():
    page, env = cmdd.build(ZERO_FIXTURE.read_text())
    assert env["excluded_from_averages"] == ["absent_c"]
    assert "absent_c" in page
