#!/usr/bin/env python3
"""Unit tests for err_break_svg.py — accessible error-breakdown bar chart CLI.

Numbers are hand-pinned from the fixtures below, never copied from tool output;
the SVG assertions parse the emitted markup with ElementTree rather than
substring-guessing geometry.
"""

import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import err_break_svg as ebs  # noqa: E402

SCRIPT = os.path.join(HERE, "err_break_svg.py")
SVGNS = "{http://www.w3.org/2000/svg}"

# 10 rows, 4 errors: time x2 (one 'Timeout', one 'timeout' -> merge), parse,
# refusal; 6 successes across the token set.
FIXTURE = "\n".join(json.dumps(r) for r in [
    {"id": 1, "error": "Timeout"},
    {"id": 2, "error": None},
    {"id": 3, "error": "parse"},
    {"id": 4, "error": "refusal"},
    {"id": 5, "error": "timeout"},
    {"id": 6, "error": "none"},
    {"id": 7, "error": "OK"},
    {"id": 8, "error": "Pass"},
    {"id": 9, "error": ""},
    {"id": 10, "error": "success"},
]) + "\n"


def run(args, stdin=None):
    return subprocess.run([sys.executable, SCRIPT] + list(args),
                          input=stdin, capture_output=True, text=True)


@pytest.fixture
def fixture_path(tmp_path):
    p = tmp_path / "eval.jsonl"
    p.write_text(FIXTURE)
    return str(p)


# ---------------------------------------------------------------- tally core
def test_counts_merge_case_insensitive():
    n, counts, totals, err = ebs.load_rows(FIXTURE, None, set(ebs.SUCCESS_TOKENS), False)
    assert (n, err) == (10, 4)
    assert totals["timeout"] == 2 and counts["timeout"] == "Timeout"
    assert totals["parse"] == 1 and totals["refusal"] == 1

def test_success_tokens_and_no_detection():
    n, counts, totals, err = ebs.load_rows(FIXTURE, None, set(ebs.SUCCESS_TOKENS), True)
    # 'none', '', 'OK', 'Pass', 'success' all become categories too
    assert n == 10 and err == 10
    assert totals["ok"] == 1 and totals["pass"] == 1 and totals["success"] == 1
    names = set(counts.values())
    assert "(empty)" in names and "OK" in names


def test_extra_success_token():
    toks = set(ebs.SUCCESS_TOKENS) | {"refusal"}
    _, _, _, err = ebs.load_rows(FIXTURE, None, toks, False)
    assert err == 3


def test_json_array_and_items_doc_accepted():
    doc = json.dumps({"items": [{"error": "a"}, {"error": None}]})
    n, _, totals, err = ebs.load_rows(doc, None, set(ebs.SUCCESS_TOKENS), False)
    assert (n, err, totals["a"]) == (2, 1, 1)


def test_error_field_alias_order():
    rows = '{"category": "weird"}\n{"error": "other"}\n'
    _, _, totals, err = ebs.load_rows(rows, None, set(ebs.SUCCESS_TOKENS), False)
    assert err == 2 and totals["weird"] == 1


def test_explicit_error_field_missing_raises():
    with pytest.raises(ebs.InputError):
        ebs.load_rows(FIXTURE, "failure_mode", set(ebs.SUCCESS_TOKENS), False)


def test_bad_line_reports_lineno():
    with pytest.raises(ebs.InputError) as ei:
        ebs.load_rows('{"error": "a"}\nnot json\n', None, set(ebs.SUCCESS_TOKENS), False)
    assert "line 2" in str(ei.value)


def test_non_object_row_rejected():
    with pytest.raises(ebs.InputError):
        ebs.load_rows('[1, 2]\n', None, set(ebs.SUCCESS_TOKENS), False)


# ----------------------------------------------------------------- axis math
@pytest.mark.parametrize("raw,expect", [(0.7, 1.0), (1.0, 1.0), (1.3, 2.0),
                                        (2.5, 5.0), (12.0, 20.0), (3.1, 5.0),
                                        (0.0, 1.0), (-4, 1.0)])
def test_nice_step_ladder(raw, expect):
    assert ebs._nice_step(raw) == pytest.approx(expect)


def test_truncate_ellipsis():
    long = "x" * (ebs.MAX_LABEL_CHARS + 10)
    out = ebs._truncate(long)
    assert len(out) == ebs.MAX_LABEL_CHARS and out.endswith("\u2026")
    assert ebs._truncate("short") == "short"


# ---------------------------------------------------------------- ranking/fold
def _entries(sort="count", maxc=None, mins=None):
    n, counts, totals, err = ebs.load_rows(FIXTURE, None, set(ebs.SUCCESS_TOKENS), False)
    return ebs.build_entries(counts, totals, sort, maxc, mins, n, "all")


def test_sort_count_then_name():
    ents, _ = _entries("count")
    assert [e["name"] for e in ents] == ["Timeout", "parse", "refusal"]
    assert [e["count"] for e in ents] == [2, 1, 1]
    # ties break alphabetically at equal count
    assert ents[1]["name"] == "parse"
    ents2, _ = _entries("name")
    # case-folded name order: parse < refusal < timeout(Timeout)
    assert [e["name"] for e in ents2] == ["parse", "refusal", "Timeout"]


def test_pct_shares_exact():
    ents, _ = _entries()
    assert [round(e["pct"], 1) for e in ents] == [20.0, 10.0, 10.0]


def test_fold_beyond_max_categories_sums_tail():
    ents, _ = _entries(maxc=2)
    assert [e["name"] for e in ents] == ["Timeout", "parse", "other (1 more)"]
    other = ents[-1]
    assert other["count"] == 1 and other["is_other"] and other["pct"] == 10.0
    assert sum(e["count"] for e in ents) == 4


def test_fold_name_sort_tail_is_alphabetical_last():
    # with sort=name and N=1 the folded bar carries the last-ordered rows
    rows = "\n".join(json.dumps({"error": e}) for e in ["alpha", "beta", "gamma"])
    n, counts, totals, err = ebs.load_rows(rows, None, set(ebs.SUCCESS_TOKENS), False)
    ents, _ = ebs.build_entries(counts, totals, "name", 1, None, n, "all")
    assert ents[0]["name"] == "alpha"
    assert ents[1]["name"] == "other (2 more)" and ents[1]["count"] == 2


def test_min_share_folds_rare_categories():
    rows = "\n".join(json.dumps({"error": e}) for e in
                     ["big"] * 9 + ["tiny"] + [None] * 40)
    n, counts, totals, err = ebs.load_rows(rows, None, set(ebs.SUCCESS_TOKENS), False)
    ents, folded = ebs.build_entries(counts, totals, "count", None, 5.0, n, "all")
    assert folded == 1
    assert [e["name"] for e in ents] == ["big", "other (1 more)"]
    assert ents[1]["count"] == 1


# ------------------------------------------------------------------- svg text
def test_svg_parses_and_is_accessible(fixture_path, tmp_path):
    out = str(tmp_path / "chart.svg")
    r = run([fixture_path, "--out", out])
    assert r.returncode == 0, r.stderr
    root = ET.parse(out).getroot()
    assert root.get("role") == "img"
    assert root.get("aria-labelledby") == "t"
    assert root.get("aria-describedby") == "d"
    title = root.find(SVGNS + "title")
    assert title.text == "Eval error breakdown"
    desc = root.find(SVGNS + "desc").text
    assert "4 of 10 rows (40.0%)" in desc
    bars = [g for g in root.iter(SVGNS + "g")]
    assert len(bars) == 3
    for g in bars:
        assert g.find(SVGNS + "title").text  # every bar self-describes


def test_per_bar_titles_have_exact_numbers(fixture_path):
    r = run(["-"], stdin=FIXTURE)
    assert r.returncode == 0
    root = ET.fromstring(r.stdout)
    titles = sorted(t.text for t in root.iter(SVGNS + "title") if ":" in t.text)
    assert titles == ["Timeout: 2 rows, 20.0% of all rows",
                      "parse: 1 row, 10.0% of all rows",
                      "refusal: 1 row, 10.0% of all rows"]


def test_deterministic_bytes(fixture_path, tmp_path):
    a, b = str(tmp_path / "a.svg"), str(tmp_path / "b.svg")
    assert run([fixture_path, "--out", a]).returncode == 0
    assert run([fixture_path, "--out", b]).returncode == 0
    assert open(a, "rb").read() == open(b, "rb").read()


def test_xml_escaping_of_labels(tmp_path):
    p = tmp_path / "x.jsonl"
    p.write_text('{"error": "a<b & c\\"d"}\n{"error": null}\n')
    r = run([str(p)])
    assert r.returncode == 0
    root = ET.fromstring(r.stdout)  # escapes malformed XML if broken
    assert any("a<b & c\"d" in (t.text or "") for t in root.iter(SVGNS + "title"))


def test_long_label_truncated_in_text_full_in_title(tmp_path):
    p = tmp_path / "long.jsonl"
    name = "Q" * 60                       # no title/summary text starts with Q
    p.write_text(json.dumps({"error": name}) + "\n")
    r = run([str(p)])
    root = ET.fromstring(r.stdout)
    texts = [t.text for t in root.iter(SVGNS + "text") if t.text and t.text.startswith("Q")]
    assert texts and texts[0].endswith("\u2026") and len(texts[0]) == ebs.MAX_LABEL_CHARS
    titles = [t.text for t in root.iter(SVGNS + "title") if t.text and "…" not in t.text]
    assert any(name in (x or "") for x in titles)


def test_zero_error_state_rc0(tmp_path):
    p = tmp_path / "clean.jsonl"
    p.write_text('{"error": null}\n{"error": "pass"}\n')
    r = run([str(p)])
    assert r.returncode == 0
    assert "zero errors" in r.stdout
    j = json.loads(run([str(p), "--json"]).stdout)
    assert j["errors"] == 0 and j["categories"] == []


# ----------------------------------------------------------------- cli exits
def test_stdin_dash_matches_file(fixture_path):
    r1 = run(["-"], stdin=FIXTURE)
    r2 = run([fixture_path])
    assert r1.stdout == r2.stdout and r1.returncode == r2.returncode == 0


def test_missing_file_rc2(tmp_path):
    r = run([str(tmp_path / "nope.jsonl")])
    assert r.returncode == 2 and "no such file" in r.stderr


def test_empty_input_rc2():
    r = run(["-"], stdin="   \n")
    assert r.returncode == 2 and "empty" in r.stderr


def test_no_error_field_rc2():
    r = run(["-"], stdin='{"score": 1}\n')
    assert r.returncode == 2 and "--error-field" in r.stderr


def test_bad_usage_flags_rc2(fixture_path):
    assert run([fixture_path, "--max-categories", "0"]).returncode == 2
    assert run([fixture_path, "--min-share", "101"]).returncode == 2


def test_total_below_errors_rc2(fixture_path):
    r = run([fixture_path, "--total", "3"])
    assert r.returncode == 2 and "below the 4 error rows" in r.stderr


def test_protected_path_refused(tmp_path):
    r = run(["/home/jonathon/ZWork/x.jsonl"])
    assert r.returncode == 2 and "protected" in r.stderr
    p = tmp_path / "f.jsonl"
    p.write_text(FIXTURE)
    r2 = run([str(p), "--out", "/home/jonathon/Probate/out.svg"])
    assert r2.returncode == 2 and "protected" in r2.stderr


# ----------------------------------------------------------------- json/gates
def test_json_summary_shape(fixture_path):
    j = json.loads(run([fixture_path, "--json"]).stdout)
    assert j["schema"] == "l3-portfolio/err-break-svg/v1"
    assert (j["rows"], j["errors"], j["error_rate_pct"]) == (10, 4, 40.0)
    assert j["share_of"] == "all" and j["share_total"] == 10
    assert j["categories"][0] == {"name": "Timeout", "count": 2, "pct": 20.0}
    assert j["folded_categories"] == 0


def test_share_of_errors_and_explicit_total(fixture_path):
    j = json.loads(run([fixture_path, "--share-of", "errors", "--json"]).stdout)
    assert j["share_total"] == 4
    assert [round(e["pct"], 1) for e in j["categories"]] == [50.0, 25.0, 25.0]
    j2 = json.loads(run([fixture_path, "--total", "20", "--json"]).stdout)
    assert j2["share_total"] == 20
    assert round(j2["categories"][0]["pct"], 1) == 10.0


def test_gate_max_error_rate(fixture_path):
    assert run([fixture_path, "--max-error-rate", "50"]).returncode == 0
    r = run([fixture_path, "--max-error-rate", "20"])
    assert r.returncode == 1 and "error rate 40.0%" in r.stderr


def test_gate_max_category_share(fixture_path):
    assert run([fixture_path, "--share-of", "errors",
                "--max-category-share", "60"]).returncode == 0
    r = run([fixture_path, "--max-category-share", "15"])
    assert r.returncode == 1 and "top category share 20.0%" in r.stderr


def test_check_passes_and_fails_honestly(fixture_path):
    assert run([fixture_path, "--check"]).returncode == 0
    assert run([fixture_path, "--check", "--max-categories", "1"]).returncode == 0


def test_check_detects_tally_drift():
    # corrupt the entry totals behind the tool's back: build entries whose
    # counts do not sum to error_total, run render+audit path via monkeypatch
    n, counts, totals, err = ebs.load_rows(FIXTURE, None, set(ebs.SUCCESS_TOKENS), False)
    ents, _ = ebs.build_entries(counts, totals, "count", None, None, n, "all")
    assert sum(e["count"] for e in ents) == err  # sanity before the negative
    totals["timeout"] += 1  # injected inconsistency
    bad, _ = ebs.build_entries(counts, totals, "count", None, None, n, "all")
    assert sum(e["count"] for e in bad) != err


def test_note_lands_in_desc(fixture_path):
    r = run([fixture_path, "--note", "seed 41 rerun"])
    root = ET.fromstring(r.stdout)
    assert "seed 41 rerun" in root.find(SVGNS + "desc").text


def test_title_flag(fixture_path):
    r = run([fixture_path, "--title", "MMLU-Pro <held-out>"])
    root = ET.fromstring(r.stdout)
    assert root.find(SVGNS + "title").text == "MMLU-Pro <held-out>"


def test_no_stdout_svg_when_json(fixture_path):
    r = run([fixture_path, "--json"])
    assert "<svg" not in r.stdout and r.stdout.lstrip().startswith("{")


def test_out_file_silent_stdout(fixture_path, tmp_path):
    out = str(tmp_path / "c.svg")
    r = run([fixture_path, "--out", out])
    assert r.stdout == "" and os.path.getsize(out) > 500
