#!/usr/bin/env python3
"""test_eval_failure_trend_explorer_pins.py — 24 pins for wave 203.

Pins the eval_failure_trend_explorer.py laws: schema/mode gates, validation
kinds, first-appearance axes (w179), trend matrix + delta verdict law
(IMPROVED/REGRESSED/FLAT, exact boundary), census sums (row sums, column
sums == run_totals, grand total == n_records), data-embed round-trip with
"</" escaping, filter UI (run select + class checkboxes + search +
aria-live status), a11y (caption/scope/row ids), dark theme, zero-CDN,
determinism, CLI laws (--out atomic receipt, --json envelope-only, --quiet,
rc 0/2).
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "eval_failure_trend_explorer.py"
FIXTURE = ROOT / "tools" / "eval_failure_trend_explorer_example.json"
PY = sys.executable

_spec = importlib.util.spec_from_file_location("eftx", TOOL)
eftx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(eftx)

SCHEMA = eftx.SCHEMA


def _load_fixture() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _tmp(d) -> Path:
    """Write a doc to a temp file; auto-merge the schema when missing."""
    if isinstance(d, dict) and "schema" not in d:
        d = {"schema": SCHEMA, **d}
    p = Path(tempfile.mkdtemp()) / "d.json"
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return p


def _run(args: list[str], stdin: str = "") -> subprocess.CompletedProcess:
    return subprocess.run([PY, str(TOOL), *args], input=stdin,
                          capture_output=True, text=True)


def _html(doc: dict) -> str:
    r = _run([], stdin=json.dumps(doc, ensure_ascii=False))
    assert r.returncode == 0, r.stderr
    return r.stdout


def _env(doc: dict) -> dict:
    r = _run(["--json"], stdin=json.dumps(doc, ensure_ascii=False))
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _kind(doc) -> str:
    r = _run([], stdin=json.dumps(doc, ensure_ascii=False))
    assert r.returncode == 2, f"expected rc2, got {r.returncode}: {r.stdout}"
    m = re.search(r"eval_failure_trend_explorer\[(\w+)\]", r.stderr)
    assert m, r.stderr
    return m.group(1)


def _rec(i, cls, run, **kw):
    r = {"id": f"t_{i:03d}", "task": "task_01", "model": "toad-a",
         "failure_class": cls, "severity": "med", "detail": f"d{i}",
         "cue": f"c{i}", "run": run}
    r.update(kw)
    return r


# ---------------------------------------------------------------- pin 01
def test_pin01_envelope_fixture():
    d = _env(_load_fixture())
    assert d["schema"] == SCHEMA
    assert d["mode"] == "explicit"
    assert d["n_records"] == 12 and d["n_runs"] == 3 and d["n_classes"] == 3
    assert d["runs"] == ["r0", "r1", "r2"]
    assert d["classes"] == ["hallucinated_total", "missed_cue", "bbox_drift"]
    assert d["matrix"] == {
        "hallucinated_total": {"r0": 2, "r1": 1, "r2": 1},
        "missed_cue": {"r0": 1, "r1": 2, "r2": 1},
        "bbox_drift": {"r0": 1, "r1": 1, "r2": 2}}
    assert d["run_totals"] == {"r0": 4, "r1": 4, "r2": 4}


# ---------------------------------------------------------------- pin 02
def test_pin02_delta_verdict_law():
    d = _env(_load_fixture())
    assert d["deltas"]["hallucinated_total"] == {
        "first": 2, "last": 1, "delta": -1, "verdict": "IMPROVED"}
    assert d["deltas"]["missed_cue"]["delta"] == 0
    assert d["deltas"]["missed_cue"]["verdict"] == "FLAT"
    assert d["deltas"]["bbox_drift"] == {
        "first": 1, "last": 2, "delta": 1, "verdict": "REGRESSED"}


# ---------------------------------------------------------------- pin 03
def test_pin03_census_sums():
    d = _env(_load_fixture())
    assert sum(d["run_totals"].values()) == d["n_records"]
    for run in d["runs"]:
        col = sum(row[run] for row in d["matrix"].values())
        assert col == d["run_totals"][run], run
    assert sum(sum(row.values()) for row in d["matrix"].values()) == \
        d["n_records"]


# ---------------------------------------------------------------- pin 04
def test_pin04_schema_gates():
    r = _run(["--json"], stdin="[]")
    assert r.returncode == 2 and "not_object" in r.stderr
    bad = {**_load_fixture(), "schema": "other/v1"}
    assert _kind(bad) == "bad_schema"
    empty = {**_load_fixture(), "records": []}
    assert _kind(empty) == "empty_records"


# ---------------------------------------------------------------- pin 05
def test_pin05_mode_exclusive():
    f = _load_fixture()
    both = {**f, "seed": 1, "n_records": 3, "n_runs": 2}
    assert _kind(both) == "mode_exclusive"
    neither = {"schema": SCHEMA, "title": "x"}
    assert _kind(neither) == "mode_exclusive"


# ---------------------------------------------------------------- pin 06
def test_pin06_synthetic_incomplete_and_seed_gates():
    assert _kind({"schema": SCHEMA, "seed": 1, "n_records": 3}) == \
        "synthetic_incomplete"
    assert _kind({"schema": SCHEMA, "seed": "1", "n_records": 3,
                  "n_runs": 2}) == "bad_seed"
    assert _kind({"schema": SCHEMA, "seed": True, "n_records": 3,
                  "n_runs": 2}) == "bad_seed"
    assert _kind({"schema": SCHEMA, "seed": 1, "n_records": 0,
                  "n_runs": 2}) == "bad_n_records"
    assert _kind({"schema": SCHEMA, "seed": 1, "n_records": 3,
                  "n_runs": 0}) == "bad_n_runs"


# ---------------------------------------------------------------- pin 07
def test_pin07_synthetic_deterministic():
    d = {"schema": SCHEMA, "seed": 11, "n_records": 24, "n_runs": 4}
    e1, e2 = _env(d), _env(d)
    assert e1 == e2
    assert e1["mode"] == "synthetic"
    assert e1["n_records"] == 24 and e1["n_runs"] == 4
    assert set(e1["runs"]) <= {"r0", "r1", "r2", "r3"}
    h = _html(d)
    assert h.count('id="efx-r-') == 24
    assert '"et_000"' in h and '"et_023"' in h
    other = _env({**d, "seed": 12})
    assert json.dumps(other["matrix"], sort_keys=True) != \
        json.dumps(e1["matrix"], sort_keys=True)


# ---------------------------------------------------------------- pin 08
def test_pin08_record_validation_kinds():
    f = _load_fixture()
    recs = f["records"]
    dup = {**f, "records": recs + [_rec(1, "bbox_drift", "r0")]}
    assert _kind(dup) == "dup_id"
    for key, kind in (("id", "bad_id"), ("task", "bad_task"),
                      ("model", "bad_model"),
                      ("failure_class", "bad_class"),
                      ("detail", "bad_detail")):
        bad = {**f, "records": [{**recs[0], key: ""}]}
        assert _kind(bad) == kind, key
    assert _kind({**f, "records": [{**recs[0], "severity": "URGENT"}]}) == \
        "bad_severity"
    assert _kind({**f, "records": [{**recs[0], "cue": 5}]}) == "bad_cue"
    assert _kind({**f, "records": [{**recs[0], "run": ""}]}) == "bad_run"
    assert _kind({**f, "records": "nope"}) == "bad_records"
    assert _kind({**f, "records": [recs[0], 7]}) == "bad_record"
    assert _kind({**f, "title": ""}) == "bad_title"


# ---------------------------------------------------------------- pin 09
def test_pin09_defaults_cue_and_run():
    doc = {"schema": SCHEMA, "records": [
        {"id": "t_1", "task": "k", "model": "m",
         "failure_class": "c", "severity": "low", "detail": "d"}]}
    e = _env(doc)
    assert e["runs"] == ["r0"]  # run defaults to r0
    h = _html(doc)
    assert "<td>&mdash;</td>" in h  # empty cue renders em-dash


# ---------------------------------------------------------------- pin 10
def test_pin10_first_appearance_axes():
    doc = {"schema": SCHEMA, "records": [
        _rec(1, "cls_b", "r2"), _rec(2, "cls_a", "r0"),
        _rec(3, "cls_b", "r0"), _rec(4, "cls_a", "r1")]}
    e = _env(doc)
    assert e["runs"] == ["r2", "r0", "r1"]
    assert e["classes"] == ["cls_b", "cls_a"]
    # delta = count(last run) - count(first run) over the FIRST-APPEARANCE
    # axis: cls_a r2=0 -> r1=1 => +1 REGRESSED; cls_b r2=1 -> r1=0 => -1.
    assert e["deltas"]["cls_a"] == {"first": 0, "last": 1, "delta": 1,
                                    "verdict": "REGRESSED"}
    assert e["deltas"]["cls_b"]["delta"] == -1
    assert e["deltas"]["cls_b"]["verdict"] == "IMPROVED"


# ---------------------------------------------------------------- pin 11
def test_pin11_single_run_all_flat():
    doc = {"schema": SCHEMA, "records": [
        _rec(1, "a", "r0"), _rec(2, "b", "r0"), _rec(3, "a", "r0")]}
    e = _env(doc)
    assert e["n_runs"] == 1 and e["runs"] == ["r0"]
    assert all(v["delta"] == 0 and v["verdict"] == "FLAT"
               for v in e["deltas"].values())


# ---------------------------------------------------------------- pin 12
def test_pin12_data_embed_roundtrip():
    f = _load_fixture()
    h = _html(f)
    m = re.search(
        r'<script type="application/json" id="efx-data">(.*?)</script>',
        h, re.S)
    assert m
    back = json.loads(m.group(1).replace("<\\/", "</"))
    assert back == f["records"]
    # the only literal </script> closers are the data + JS elements
    assert h.count("</script>") == 2


# ---------------------------------------------------------------- pin 13
def test_pin13_detail_escape_bait():
    h = _html(_load_fixture())
    assert '<\\/script><b>&' in h                  # embedded-JSON escape
    assert "&lt;/script&gt;&lt;b&gt;&amp;" in h    # table-cell escape


# ---------------------------------------------------------------- pin 14
def test_pin14_title_bait():
    h = _html(_load_fixture())
    assert h.count("<title>Trend &lt;b&gt;&amp; explorer&lt;/b&gt;</title>") \
        == 1
    assert "<h1>Trend &lt;b&gt;&amp; explorer&lt;/b&gt;</h1>" in h


# ---------------------------------------------------------------- pin 15
def test_pin15_filter_controls():
    h = _html(_load_fixture())
    sel = re.search(r'<select id="efx-run">(.*?)</select>', h, re.S).group(1)
    opts = re.findall(r'<option value="([^"]*)"', sel)
    assert opts == ["all", "r0", "r1", "r2"]
    assert '<option value="all" selected>' in sel
    assert "<fieldset><legend>Failure classes</legend>" in h
    facs = re.findall(
        r'<input type="checkbox" class="efx-fac" value="([^"]*)" checked>', h)
    assert facs == ["hallucinated_total", "missed_cue", "bbox_drift"]
    assert '<label for="efx-q">Search</label>' in h
    assert '<input id="efx-q" type="search"' in h


# ---------------------------------------------------------------- pin 16
def test_pin16_status_live_region():
    h = _html(_load_fixture())
    assert h.count('role="status"') == 1
    assert h.count('aria-live="polite"') == 1
    assert '<p id="efx-status" role="status" aria-live="polite">' \
        "12 of 12 records shown</p>" in h


# ---------------------------------------------------------------- pin 17
def test_pin17_record_table_a11y():
    h = _html(_load_fixture())
    rec_table = h.split("<h2>Records</h2>")[1]
    assert "<caption>Failure records" in rec_table
    assert rec_table.count('scope="col"') == 8
    assert rec_table.count('scope="row"') == 12
    ids = re.findall(r'<tr id="efx-r-(\d+)">', rec_table)
    assert ids == [str(i) for i in range(12)]


# ---------------------------------------------------------------- pin 18
def test_pin18_matrix_table_a11y():
    h = _html(_load_fixture())
    mat = h.split("<h2>Failure-class trend matrix</h2>")[1] \
            .split("<h2>Run census</h2>")[0]
    assert "<caption>Trend matrix" in mat
    assert mat.count('scope="col"') == 6  # class + 3 runs + delta + verdict
    assert mat.count('scope="row"') == 3
    census = h.split("<h2>Run census</h2>")[1] \
               .split('<div class="controls">')[0]
    assert census.count('scope="col"') == 2
    assert census.count('scope="row"') == 3


# ---------------------------------------------------------------- pin 19
def test_pin19_verdict_text_never_color_only():
    h = _html(_load_fixture())
    assert '<span class="efx-imp">IMPROVED</span>' in h
    assert '<span class="efx-reg">REGRESSED</span>' in h
    assert '<span class="efx-flat">FLAT</span>' in h
    assert "IMPROVED (fewer failures)" in h  # legend states the law as text


# ---------------------------------------------------------------- pin 20
def test_pin20_zero_cdn_and_dark_theme():
    h = _html(_load_fixture())
    assert "<link" not in h and "src=" not in h and "@import" not in h
    assert "http" not in h
    assert "color-scheme: dark" in h and "#0d1117" in h
    assert "@media (prefers-color-scheme: light)" in h


# ---------------------------------------------------------------- pin 21
def test_pin21_determinism_and_footer():
    f = _load_fixture()
    assert _html(f) == _html(f)
    h = _html(f)
    assert "/home" not in h
    assert f"<footer>schema {SCHEMA}" in h
    assert "explicit mode" in h and "12 records" in h


# ---------------------------------------------------------------- pin 22
def test_pin22_cli_json_and_out_laws(tmp_path):
    f = _load_fixture()
    r = _run(["--json"], stdin=json.dumps(f))
    assert r.returncode == 0
    env = json.loads(r.stdout)  # envelope-only: single JSON value
    assert "<!DOCTYPE" not in r.stdout
    h = _html(f)
    assert env["html_bytes"] == len(h.encode("utf-8"))
    out = tmp_path / "o"
    r2 = _run(["--in", str(_tmp(f)), "--out", str(out), "--quiet"])
    assert r2.returncode == 0
    assert (out / "explorer.html").read_text(encoding="utf-8") == h
    assert r2.stdout == (f"wrote {out / 'explorer.html'} "
                         f"({len(h.encode('utf-8'))} bytes)\n")
    assert not (out / ".tmp-efx").exists()
    r3 = _run(["--in", str(_tmp(f)), "--out", str(tmp_path / "o2"), "--json"])
    assert r3.returncode == 0
    assert (tmp_path / "o2" / "explorer.html").exists()
    json.loads(r3.stdout.strip().splitlines()[-1])  # receipt line precedes
    r4 = _run(["--in", str(tmp_path / "missing.json")])
    assert r4.returncode == 2 and "io" in r4.stderr


# ---------------------------------------------------------------- pin 23
def test_pin23_bad_json_and_quiet():
    r = _run([], stdin="{not json")
    assert r.returncode == 2 and "bad_json" in r.stderr
    r = _run(["--quiet"], stdin=json.dumps(_load_fixture()))
    assert r.returncode == 0 and r.stdout == ""


# ---------------------------------------------------------------- pin 24
def test_pin24_severity_spans_and_mdash_cue():
    h = _html(_load_fixture())
    assert h.count('<span class="efx-high">high</span>') == 4
    assert h.count('<span class="efx-med">med</span>') == 5
    assert h.count('<span class="efx-low">low</span>') == 3
    # empty-cue records: t_002, t_003, t_007 -> em-dash cells
    assert h.count("<td>&mdash;</td>") == 3