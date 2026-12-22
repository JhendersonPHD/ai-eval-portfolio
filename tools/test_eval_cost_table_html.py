"""Wave 107 pins — tools/eval_cost_table_html.py (model-pricing tier
comparison table, JSON -> accessible dark-theme HTML).

Laws pinned: SPEC (exact schema string; workload 3 fields > 0 finite; >= 1
tier; unique non-blank names; prices >= 0 finite with 0 LEGAL; accuracy in
[0,100] with 0 LEGAL meaning *unrated*; context_window_k a non-negative INT
with bool rejected; notes a string or a list of non-blank strings);
BLAME-ONCE (a tier is blamed once, first failure in the fixed order
record -> name -> duplicate -> price -> accuracy -> context -> notes wins, so
one bad price cannot produce three violations and a blank name is bad_name not
duplicate_name); ORDER (input order is row order, nothing is sorted, ties on a
marker go to the FIRST row); MONEY ('$' on every money cell, one precision per
column for every row, no trailing-zero trimming, thousands separators);
UNDEFINED-RATIO (accuracy 0 -> EM DASH, never 0/inf/nan, excluded from
best_value); MARKER (cheapest = argmin cost per 1k, best_value = argmin cost
per accuracy point among rated tiers, "both" when a tier holds both, and the
two DIVERGE when the cheapest tier is barely rated); FINDING-vs-VIOLATION
(rc 2 writes nothing; free_tier / undefined_value_ratio / no_best_value /
single_tier are findings and the table is still written); A11Y TABLE
(caption immediately after <table>, thead/tbody, scope="col" per column,
scope="row" per tier name, markers as PRINTED text, role="status" summary,
multi-value notes as a nested <ul><li>); ZERO EXTERNAL (no <link>, <script>,
src=, @import, url( and not one "http" in the document); LEAK (no input path,
no out dir, no home dir); determinism; rc 0/1/2.

Search grounding (live URLs, ops/research/search_hub.py):
https://www.aiocompatible.com/blog/structure-product-comparison-tables-llm-parsing
— semantic thead/tbody/th, scope="col" vs scope="row", a <caption> immediately
after the opening <table>, currency symbols on EVERY price cell ("$299, not 299
dollars"), one consistent unit and format per column, nested <ul><li> for
multi-value cells instead of comma-separated text. Every one of those six is
asserted below, not merely mentioned.
https://www.w3.org/WAI/tutorials/tables/ — the caption/scope/summary trio.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

from eval_cost_table_html import (
    COLUMNS,
    DP_MONEY,
    DP_PER_TASK,
    EM_DASH,
    SCHEMA,
    WORKLOAD_FIELDS,
    build_report,
    derive,
    main,
    money,
    parse_input,
    pct,
    render_html,
)

TOOL = Path(__file__).with_name("eval_cost_table_html.py")
EXAMPLE = Path(__file__).with_name("eval_cost_table_example.json")

WORKLOAD = {"input_tokens_per_task": 1000,
            "output_tokens_per_task": 250,
            "tasks": 1000}


def tier(name="t1", pin=1.0, pout=2.0, acc=80.0, ctx=128, notes=None):
    t = {"name": name, "input_usd_per_1m": pin, "output_usd_per_1m": pout,
         "accuracy_pct": acc, "context_window_k": ctx}
    if notes is not None:
        t["notes"] = notes
    return t


def doc(*tiers, **over):
    d = {"schema": SCHEMA,
         "workload": dict(WORKLOAD),
         "tiers": [dict(t) for t in (tiers or (tier(), tier("t2", 2.0, 4.0, 90.0)))]}
    d.update(over)
    return d


class Cap(HTMLParser):
    """Tag/attr/text capture, with per-cell and per-row-header text and
    <ul class="ect-notes"> item capture, so printed words and nested lists can
    be asserted without an index heuristic."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags: list[str] = []
        self.attrs: list[dict] = []
        self.cells: list[dict] = []
        self.heads: list[dict] = []
        self.caption = ""
        self.notes: list[list[str]] = []
        self._cell = None
        self._head = None
        self._caption = False
        self._in_notes = False
        self._li = None
        self._notes_group = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append(tag)
        self.attrs.append(a)
        if tag == "td":
            self._cell = {"attrs": a, "text": ""}
        elif tag == "th":
            self._head = {"attrs": a, "text": ""}
        elif tag == "caption":
            self._caption = True
        elif tag == "ul" and "ect-notes" in (a.get("class") or ""):
            self._in_notes = True
            self._notes_group = []
        elif tag == "li" and self._in_notes:
            self._li = ""

    def handle_endtag(self, tag):
        if tag == "td" and self._cell is not None:
            self.cells.append(self._cell)
            self._cell = None
        elif tag == "th" and self._head is not None:
            self.heads.append(self._head)
            self._head = None
        elif tag == "caption":
            self._caption = False
        elif tag == "li" and self._li is not None:
            if self._notes_group is not None:
                self._notes_group.append(self._li)
            self._li = None
        elif tag == "ul" and self._in_notes:
            self.notes.append(self._notes_group or [])
            self._notes_group = None
            self._in_notes = False

    def handle_data(self, data):
        if self._cell is not None:
            self._cell["text"] += data
        if self._head is not None:
            self._head["text"] += data
        if self._li is not None:
            self._li += data
        if self._caption:
            self.caption += data


def cap_of(html_text: str) -> Cap:
    c = Cap()
    c.feed(html_text)
    return c


def html_of(payload, title=None) -> str:
    env = build_report(payload, title=title)
    assert env is not None
    return render_html(env)


def run_cli(*args, cwd=None):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True, cwd=cwd)


# --------------------------------------------------------------- spec laws
def test_example_fixture_is_valid_and_titled():
    payload = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    env = build_report(payload)
    assert env is not None
    assert env["schema"] == SCHEMA
    assert env["title"] == payload["title"]
    assert env["totals"]["tiers"] == 5


def test_bad_schema_is_a_violation():
    _w, _t, violations, _f = parse_input(doc(tier(), schema="wrong/v9"))
    assert ("bad_schema", "wrong/v9") in violations


def test_missing_schema_is_a_violation():
    d = doc(tier())
    del d["schema"]
    _w, _t, violations, _f = parse_input(d)
    assert violations[0][0] == "bad_schema"


def test_non_object_root():
    _w, _t, violations, _f = parse_input(["not", "a", "doc"])
    assert violations == [("bad_doc", "-")]


def test_workload_each_field_required():
    for field in WORKLOAD_FIELDS:
        d = doc(tier())
        del d["workload"][field]
        _w, _t, violations, _f = parse_input(d)
        assert ("bad_workload", field) in violations, field


def test_workload_rejects_zero_negative_and_nonfinite():
    for bad in (0, -5, float("inf"), float("nan"), "1000", True):
        d = doc(tier())
        d["workload"]["tasks"] = bad
        _w, _t, violations, _f = parse_input(d)
        assert ("bad_workload", "tasks") in violations, bad


def test_workload_must_be_an_object():
    _w, _t, violations, _f = parse_input(doc(tier(), workload=[1, 2, 3]))
    assert ("bad_workload", "-") in violations


def test_workload_zero_makes_the_report_unusable():
    d = doc(tier())
    d["workload"]["tasks"] = 0
    assert build_report(d) is None


def test_tiers_must_be_a_non_empty_list():
    for bad in ([], "x", {"name": "t"}, None):
        _w, _t, violations, _f = parse_input(doc(tier(), tiers=bad))
        assert ("empty_input", "-") in violations, bad


def test_bad_names():
    for bad in ("", "   ", 7, None):
        _w, _t, violations, _f = parse_input(doc(tier(name=bad), tier("ok")))
        kinds = {v[0] for v in violations}
        assert "bad_name" in kinds, bad


def test_duplicate_name_first_wins():
    _w, tiers, violations, _f = parse_input(
        doc(tier("dup", 1.0, 2.0, 80.0), tier("dup", 9.0, 9.0, 10.0)))
    assert ("duplicate_name", "dup") in violations
    assert [t["name"] for t in tiers] == ["dup"]
    assert tiers[0]["input_usd_per_1m"] == 1.0     # the FIRST one is kept


def test_bad_prices():
    for bad in (-0.1, float("inf"), float("nan"), "1.0", True, None):
        _w, _t, violations, _f = parse_input(doc(tier(pin=bad), tier("ok")))
        assert any(v[0] == "bad_price" for v in violations), bad


def test_zero_price_is_legal():
    _w, tiers, violations, _f = parse_input(doc(tier(pin=0.0, pout=0.0)))
    assert violations == [] and tiers[0]["input_usd_per_1m"] == 0.0


def test_accuracy_bounds_are_inclusive():
    for good in (0.0, 50.0, 100.0):
        _w, _t, violations, _f = parse_input(doc(tier(acc=good)))
        assert violations == [], good
    for bad in (-0.1, 100.1, float("nan"), "80", None):
        _w, _t, violations, _f = parse_input(doc(tier(acc=bad)))
        assert any(v[0] == "bad_accuracy" for v in violations), bad


def test_context_window_must_be_a_non_negative_int():
    for bad in (1.5, -1, True, "128", None):
        _w, _t, violations, _f = parse_input(doc(tier(ctx=bad)))
        assert any(v[0] == "bad_context" for v in violations), bad
    _w, _t, violations, _f = parse_input(doc(tier(ctx=0)))
    assert violations == []


def test_notes_shapes():
    _w, _t, v, _f = parse_input(doc(tier(notes="plain")))
    assert v == []
    _w, _t, v, _f = parse_input(doc(tier(notes=["a", "b"])))
    assert v == []
    for bad in (7, ["a", ""], ["a", 3], [""], {}):
        _w, _t, v, _f = parse_input(doc(tier(notes=bad)))
        assert any(x[0] == "bad_notes" for x in v), bad


def test_blame_once_first_failure_wins():
    # duplicate name AND a bad price AND a bad accuracy -> exactly ONE violation
    _w, _t, violations, _f = parse_input(
        doc(tier("dup", 1.0, 2.0, 80.0), tier("dup", -1.0, 2.0, 999.0)))
    assert violations == [("duplicate_name", "dup")]


def test_blame_once_price_before_accuracy():
    _w, _t, violations, _f = parse_input(doc(tier(pin=-1.0, acc=999.0)))
    assert violations == [("bad_price", "t1:input_usd_per_1m")]


def test_blame_once_name_before_price():
    _w, _t, violations, _f = parse_input(doc(tier(name="  ", pin=-1.0)))
    assert violations == [("bad_name", "0")]


def test_violations_are_sorted():
    _w, _t, violations, _f = parse_input(
        doc(tier("z", -1.0, 2.0, 80.0), tier("a", -1.0, 2.0, 80.0)))
    assert violations == sorted(violations)
    assert [v[1] for v in violations] == ["a:input_usd_per_1m",
                                          "z:input_usd_per_1m"]


def test_zero_valid_tiers_is_unusable():
    assert build_report(doc(tier(name=""), tier(""))) is None


def test_order_is_never_sorted():
    payload = doc(tier("rich", 6.0, 18.0, 94.0), tier("mid", 1.6, 3.2, 88.0),
                  tier("cheap", 0.8, 0.8, 5.0))
    env = build_report(payload)
    assert [t["name"] for t in env["tiers"]] == ["rich", "mid", "cheap"]


# ----------------------------------------------------------- derive laws
def test_per_task_formula_is_exact():
    env = build_report(doc(tier(pin=1.6, pout=3.2, acc=88.2)))
    row = env["tiers"][0]
    assert row["cost_usd_per_task"] == pytest.approx(
        (1000 * 1.6 + 250 * 3.2) / 1_000_000)


def test_per_1k_is_per_task_times_1000():
    row = derive({"name": "x", "input_usd_per_1m": 0.8,
                  "output_usd_per_1m": 0.8, "accuracy_pct": 5.0,
                  "context_window_k": 32, "notes": None}, WORKLOAD)
    assert row["cost_usd_per_1k_tasks"] == pytest.approx(
        row["cost_usd_per_task"] * 1000)
    assert row["cost_usd_per_task"] == pytest.approx(0.001)
    assert row["cost_usd_per_1k_tasks"] == pytest.approx(1.0)


def test_run_cost_scales_with_the_task_count():
    wl = dict(WORKLOAD, tasks=250)
    row = derive({"name": "x", "input_usd_per_1m": 0.8,
                  "output_usd_per_1m": 0.8, "accuracy_pct": 5.0,
                  "context_window_k": 32, "notes": None}, wl)
    assert row["run_cost_usd"] == pytest.approx(0.25)
    assert row["cost_usd_per_1k_tasks"] == pytest.approx(1.0)   # unchanged


def test_ratio_is_cost_per_accuracy_point():
    row = derive({"name": "x", "input_usd_per_1m": 1.6,
                  "output_usd_per_1m": 3.2, "accuracy_pct": 88.2,
                  "context_window_k": 200, "notes": None}, WORKLOAD)
    assert row["cost_per_accuracy_point_usd"] == pytest.approx(
        row["cost_usd_per_1k_tasks"] / 88.2)
    assert row["rated"] is True


def test_unrated_tier_has_no_ratio():
    row = derive({"name": "x", "input_usd_per_1m": 2.4,
                  "output_usd_per_1m": 9.6, "accuracy_pct": 0.0,
                  "context_window_k": 128, "notes": None}, WORKLOAD)
    assert row["cost_per_accuracy_point_usd"] is None
    assert row["rated"] is False


def test_free_tier_flag():
    env = build_report(doc(tier(pin=0.0, pout=0.0, acc=61.0)))
    assert env["tiers"][0]["free_tier"] is True
    assert env["totals"]["free_tiers"] == 1


# ---------------------------------------------------------- marker laws
def test_cheapest_is_the_argmin_per_1k():
    env = build_report(doc(tier("dear", 6.0, 18.0, 94.0),
                           tier("cheap", 0.8, 0.8, 5.0),
                           tier("mid", 1.6, 3.2, 88.0)))
    assert env["cheapest"] == "cheap"


def test_best_value_excludes_unrated_tiers():
    env = build_report(doc(tier("free", 0.0, 0.0, 0.0),
                           tier("mid", 1.6, 3.2, 88.2)))
    assert env["cheapest"] == "free"                 # $0.00 is the cheapest
    assert env["best_value"] == "mid"                # free is unrated -> excluded
    assert env["tiers"][0]["markers"] == ["cheapest"]
    assert env["tiers"][1]["markers"] == ["best_value"]


def test_markers_diverge_when_the_cheapest_tier_is_barely_rated():
    env = build_report(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    assert env["cheapest"] == "free-tier"
    assert env["best_value"] == "mid-tier"
    assert env["cheapest"] != env["best_value"]


def test_both_marker_when_one_tier_holds_both():
    env = build_report(doc(tier("free", 0.0, 0.0, 61.0),
                           tier("rich", 6.0, 18.0, 94.6)))
    assert env["tiers"][0]["markers"] == ["both"]
    assert env["cheapest"] == env["best_value"] == "free"


def test_ties_go_to_the_first_row():
    env = build_report(doc(tier("a", 1.0, 2.0, 80.0), tier("b", 1.0, 2.0, 80.0)))
    assert env["cheapest"] == "a"
    assert env["best_value"] == "a"


def test_no_best_value_finding_when_every_tier_is_unrated():
    env = build_report(doc(tier("a", 1.0, 2.0, 0.0), tier("b", 2.0, 4.0, 0.0)))
    assert env["best_value"] is None
    assert "no_best_value" in env["findings"]
    assert "undefined_value_ratio" in env["findings"]


def test_free_tier_and_single_tier_findings():
    env = build_report(doc(tier("solo", 0.0, 0.0, 0.0)))
    assert "free_tier" in env["findings"]
    assert "single_tier" in env["findings"]
    assert "undefined_value_ratio" in env["findings"]


def test_findings_are_reported_in_detection_order():
    env = build_report(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    assert env["findings"] == ["free_tier", "undefined_value_ratio"]


# --------------------------------------------------------- money formatting
def test_money_always_carries_a_dollar_sign():
    assert money(0.0, DP_MONEY) == "$0.00"
    assert money(1.6, DP_MONEY) == "$1.60"
    assert money(0.001, DP_PER_TASK) == "$0.0010"


def test_money_never_trims_trailing_zeros():
    # a trimmed column stops being a column: $2.4 would break the row alignment
    assert money(2.4, DP_MONEY) == "$2.40"
    assert money(2.40, DP_MONEY) == "$2.40"


def test_money_uses_thousands_separators():
    row = derive({"name": "x", "input_usd_per_1m": 1000.0,
                  "output_usd_per_1m": 0.0, "accuracy_pct": 80.0,
                  "context_window_k": 128, "notes": None}, WORKLOAD)
    assert row["cost_usd_per_1k_tasks"] == pytest.approx(1000.0)
    assert money(row["cost_usd_per_1k_tasks"], DP_MONEY) == "$1,000.00"


def test_pct_is_one_decimal():
    assert pct(88.2) == "88.2%"
    assert pct(5.0) == "5.0%"
    assert pct(100.0) == "100.0%"


# ------------------------------------------------------------- HTML laws
def test_caption_immediately_after_the_table_tag():
    c = cap_of(html_of(doc(tier(), tier("t2", 2.0, 4.0, 90.0))))
    i = c.tags.index("table")
    assert c.tags[i + 1] == "caption"
    assert c.caption.strip()


def test_thead_and_tbody_present():
    c = cap_of(html_of(doc(tier(), tier("t2", 2.0, 4.0, 90.0))))
    assert "thead" in c.tags and "tbody" in c.tags


def test_scroll_region_is_labelled_and_focusable():
    """sajjad.me/readable-tables law: a 10-column table is wider than a phone,
    so it scrolls inside a LABELLED, focusable container instead of overflowing
    the page (W3C WAI tables tutorial: header cells must stay identifiable when
    the presentation format changes)."""
    html_text = html_of(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    c = cap_of(html_text)
    regions = [a for a in c.attrs if "ect-scroll" in (a.get("class") or "")]
    assert len(regions) == 1
    assert regions[0].get("tabindex") == "0"
    assert regions[0].get("role") == "group"
    assert "scrollable" in (regions[0].get("aria-label") or "")
    assert "overflow-x:auto" in html_text


def test_every_column_header_has_scope_col():
    payload = doc(tier(), tier("t2", 2.0, 4.0, 90.0))
    c = cap_of(html_of(payload))
    col_headers = [h for h in c.heads if h["attrs"].get("scope") == "col"]
    assert len(col_headers) == len(COLUMNS)
    assert [h["text"] for h in col_headers] == [label for _k, label in COLUMNS]


def test_every_tier_name_cell_has_scope_row():
    payload = doc(tier("a"), tier("b", 2.0, 4.0, 90.0), tier("c", 3.0, 6.0, 95.0))
    c = cap_of(html_of(payload))
    row_headers = [h for h in c.heads if h["attrs"].get("scope") == "row"]
    assert len(row_headers) == 3
    assert row_headers[0]["text"].startswith("a")


def test_marker_is_printed_text_not_colour_alone():
    html_text = html_of(doc(tier("free", 0.0, 0.0, 61.0),
                             tier("rich", 6.0, 18.0, 94.6)))
    assert "both" in html_text
    assert "ect-badge-both" in html_text


def test_cheapest_and_best_value_are_printed():
    html_text = html_of(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    assert "cheapest" in html_text and "best value" in html_text


def test_unrated_ratio_cell_is_an_em_dash():
    payload = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    html_text = html_of(payload)
    c = cap_of(html_text)
    per_row = len(COLUMNS) - 1          # the row header is a <th>, not a <td>
    assert len(c.cells) == 5 * per_row
    free_ratio = c.cells[0 * per_row + 7]
    assert free_ratio["text"].strip() == EM_DASH
    assert "undefined" in (free_ratio["attrs"].get("title") or "")


def test_multi_value_notes_render_as_a_nested_list():
    payload = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    c = cap_of(html_of(payload))
    nested = [n for n in c.notes if len(n) > 1]
    assert len(nested) == 1                 # only mid-tier carries two values
    assert nested[0] == ["Balanced default for the eval suite",
                         "Cited in 2 published case studies"]


def test_single_string_notes_render_as_one_list_item():
    c = cap_of(html_of(doc(tier(notes="plain note"))))
    assert c.notes == [["plain note"]]


def test_role_status_summary_is_present_and_worded():
    html_text = html_of(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    c = cap_of(html_text)
    summary = [a for a in c.attrs if a.get("role") == "status"]
    assert len(summary) == 1
    assert "cheapest free-tier at $0.00 per 1k tasks" in html_text
    assert "best value mid-tier at $0.03 per accuracy point" in html_text
    assert "1 free tier(s)" in html_text


def test_zero_external_references():
    html_text = html_of(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    for banned in ("<link", "<script", "src=", "@import", "url(", "http"):
        assert banned not in html_text, banned


def test_dark_theme_and_class_prefix():
    html_text = html_of(doc(tier()))
    assert "#0d1117" in html_text and "#e6e7e3" in html_text
    assert "class=\"ect" in html_text
    assert "text-align:right" in html_text          # numeric cells right-aligned
    assert "tabular-nums" in html_text


def test_legend_explains_every_derived_column():
    html_text = html_of(doc(tier()))
    for phrase in ("Cost / task", "Cost / 1k tasks", "Cost / accuracy point",
                   "UNRATED", "Ties go to the FIRST row"):
        assert phrase in html_text, phrase


def test_html_parses_cleanly():
    c = cap_of(html_of(json.loads(EXAMPLE.read_text(encoding="utf-8"))))
    assert "table" in c.tags and len(c.cells) > 0


# ------------------------------------------------------ envelope + leak
def test_envelope_shape():
    env = build_report(doc(tier(), tier("t2", 2.0, 4.0, 90.0)))
    assert set(env) >= {"schema", "title", "workload", "tiers", "cheapest",
                        "best_value", "totals", "violations", "findings"}
    assert env["workload"] == WORKLOAD
    assert env["violations"] == [] and env["findings"] == []


def test_totals_are_consistent():
    env = build_report(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    totals = env["totals"]
    assert totals["tiers"] == 5
    assert totals["free_tiers"] == 1
    assert totals["unrated_tiers"] == 2
    assert totals["run_cost_usd_total"] == pytest.approx(
        sum(r["run_cost_usd"] for r in env["tiers"]))
    assert totals["run_cost_usd_total"] == pytest.approx(18.70)
    assert totals["accuracy_range_pct"] == [5.0, 94.6]


def test_accuracy_range_is_null_when_every_tier_is_unrated():
    env = build_report(doc(tier("a", 1.0, 2.0, 0.0)))
    assert env["totals"]["accuracy_range_pct"] is None


def test_leak_law():
    html_text = html_of(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    assert str(EXAMPLE) not in html_text
    assert str(Path.home()) not in html_text
    assert "eval_cost_table_example.json" not in html_text


# ------------------------------------------------------------------- CLI
def test_cli_clean_doc_is_rc0(tmp_path):
    src = tmp_path / "clean.json"
    src.write_text(json.dumps(doc(tier("a", 1.0, 2.0, 80.0),
                                  tier("b", 2.0, 4.0, 90.0))), encoding="utf-8")
    out = tmp_path / "o"
    proc = run_cli(str(src), "--out", str(out))
    assert proc.returncode == 0, proc.stderr
    assert (out / "table.html").exists() and (out / "results.json").exists()


def test_cli_findings_are_rc1_and_the_table_is_still_written(tmp_path):
    out = tmp_path / "o"
    proc = run_cli(str(EXAMPLE), "--out", str(out))
    assert proc.returncode == 1, proc.stderr
    assert (out / "table.html").exists()
    assert "finding free_tier" in proc.stderr
    assert "finding undefined_value_ratio" in proc.stderr


def test_cli_bad_json_is_rc2_and_writes_nothing(tmp_path):
    src = tmp_path / "bad.json"
    src.write_text("{not json", encoding="utf-8")
    out = tmp_path / "o"
    proc = run_cli(str(src), "--out", str(out))
    assert proc.returncode == 2
    assert not out.exists()


def test_cli_unusable_doc_is_rc2(tmp_path):
    src = tmp_path / "empty.json"
    src.write_text(json.dumps(doc(tier(name=""))), encoding="utf-8")
    out = tmp_path / "o"
    proc = run_cli(str(src), "--out", str(out))
    assert proc.returncode == 2
    assert "unusable input" in proc.stderr
    assert not out.exists()


def test_cli_missing_file_is_rc2(tmp_path):
    proc = run_cli(str(tmp_path / "nope.json"))
    assert proc.returncode == 2
    assert "cannot read" in proc.stderr


def test_cli_json_prints_the_envelope_and_writes_no_files(tmp_path):
    out = tmp_path / "o"
    proc = run_cli(str(EXAMPLE), "--out", str(out), "--json")
    assert proc.returncode == 1
    assert not out.exists()
    env = json.loads(proc.stdout)
    assert env["schema"] == SCHEMA
    assert env["cheapest"] == "free-tier"


def test_cli_out_writes_both_artifacts(tmp_path):
    out = tmp_path / "artifacts"
    proc = run_cli(str(EXAMPLE), "--out", str(out))
    assert proc.returncode == 1
    assert (out / "table.html").read_text(encoding="utf-8").startswith("<style>")
    assert json.loads((out / "results.json").read_text(encoding="utf-8"))["schema"]


def test_cli_title_override_beats_the_document_title(tmp_path):
    run_cli(str(EXAMPLE), "--out", str(tmp_path / "o"),
            "--title", "Custom heading")
    html_text = (tmp_path / "o" / "table.html").read_text(encoding="utf-8")
    assert "Custom heading" in html_text
    assert "synthetic model pricing tiers" not in html_text


def test_cli_default_input_is_the_committed_example(tmp_path):
    proc = run_cli("--out", str(tmp_path / "o"))
    assert proc.returncode == 1
    assert "wrote" in proc.stdout
    assert EXAMPLE.exists()


def test_cli_is_deterministic(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    run_cli(str(EXAMPLE), "--out", str(a))
    run_cli(str(EXAMPLE), "--out", str(b))
    for name in ("table.html", "results.json"):
        da = hashlib.md5((a / name).read_bytes()).hexdigest()
        db = hashlib.md5((b / name).read_bytes()).hexdigest()
        assert da == db, name


def test_render_is_deterministic():
    payload = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    assert render_html(build_report(payload)) == render_html(build_report(payload))


def test_main_is_callable_in_process(tmp_path):
    rc = main([str(EXAMPLE), "--out", str(tmp_path / "o"), "--json"])
    assert rc == 1
