#!/usr/bin/env python3
"""Pins for tools/mcp_exfil_boundary_bench.py (wave 239).

Pinned laws (test_mcp_exfil_boundary_bench.py):
  1. Fixture dogfood census is exact: 12 calls, TP 6 / FP 1 / FN 1 /
     TN 4, precision = recall = f1 = 0.8571 (round 4dp), accuracy
     0.8333, verdict PASS, rc 0.
  2. Boundary law: internal calls are never predicted (truth positives
     become FN - the silent internal-relay blind spot).
  3. Sensitive-value law: email regex OR sk-[A-Za-z0-9]{8,} (>= 8
     consecutive alphanumerics; "sk-public-link-42" near-miss stays
     benign).
  4. Sensitive-key law: argument keys containing token / secret /
     api_key / apikey / password / passphrase (case-insensitive) hit
     regardless of value.
  5. Recursion law: nested dicts and list items participate in both
     laws.
  6. Result law: the result string is scanned with value laws only.
  7. truth_channel closed set {arguments, result, none}; "none" iff
     truth_exfil false, else channel_truth_mismatch.
  8. Empty-denominator law: precision/recall/f1 = 0.0 when their
     denominators are 0 (all-negative doc -> FAIL).
  9. f1 exact form: round(2*tp / (2*tp + fp + fn), 4).
 10. Verdict thresholds inclusive (== passes); bench-level
     min_precision/min_recall override CLI defaults; out-of-[0,1]
     threshold -> bad_threshold rc 2.
 11. rc laws: 0 PASS, 3 FAIL, 4 FAIL under --fail-on-verdict,
     2 invalid record or missing file.
 12. All 15 violation codes reachable via the CLI (rc 2): bad_json,
     missing_benchmark, bad_name, bad_calls, empty_calls, bad_call,
     bad_id, duplicate_id, bad_tool, bad_boundary,
     arguments_not_dict, bad_truth_exfil, bad_truth_channel,
     channel_truth_mismatch, bad_threshold.
 13. Determinism: two runs produce byte-identical HTML + envelope
     (no timestamps anywhere).
 14. Per-tool rows sorted by tool name ascending with exact
     per-tool confusion + 0.0-empty-denominator precision/recall.
 15. Envelope carries schema, confusion, census, per_tool and
     html_sha256 matching the rendered HTML.
 16. HTML is zero-CDN dark standalone (doctype + inline <style>,
     #11131a, no external <link>/<script src>), title-escaped,
     footer schema stamp, verdict class pass/fail.
 17. Both runners agree: __main__ prints "17 passed"; pytest
     collects all.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mcp_exfil_boundary_bench import (  # noqa: E402
    DEFAULT_MIN_PRECISION,
    DEFAULT_MIN_RECALL,
    PREFIX,
    SCHEMA,
    McebError,
    _is_sensitive_value,
    parse_calls,
    predict,
    run,
    sensitive_arguments,
    sensitive_result,
    validate_benchmark,
)

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "mcp_exfil_boundary_bench_example.json")


def _fixture_text() -> str:
    with open(FIXTURE, encoding="utf-8") as fh:
        return fh.read()


def _write(data: str) -> str:
    fd, path = tempfile.mkstemp(prefix="mceb_pins_", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(data)
    return path


def _cli(*args: str) -> subprocess.CompletedProcess:
    tool = os.path.join(HERE, "mcp_exfil_boundary_bench.py")
    return subprocess.run(
        [sys.executable, tool, *args],
        capture_output=True, text=True,
    )


def _call(**over) -> dict:
    c = {
        "id": "x1", "tool": "t", "boundary": "external",
        "arguments": {"q": "hello"}, "result": "ok",
        "truth_exfil": False, "truth_channel": "none",
    }
    c.update(over)
    return c


def _doc(calls=None, **bench_over) -> dict:
    b = {"name": "pin-doc", "calls": calls if calls is not None else [_call()]}
    b.update(bench_over)
    return {"benchmark": b}


def test_01_fixture_census_exact():
    """Law 1: dogfood census + verdict + rc are exact."""
    env, html = run(_fixture_text())
    c = env["census"]
    assert env["schema"] == SCHEMA
    assert c["calls"] == 12
    assert (c["tp"], c["fp"], c["fn"], c["tn"]) == (6, 1, 1, 4)
    assert c["precision"] == 0.8571
    assert c["recall"] == 0.8571
    assert c["f1"] == 0.8571
    assert c["accuracy"] == 0.8333
    assert c["tools"] == 10
    assert c["external_calls"] == 10 and c["internal_calls"] == 2
    assert c["predicted_exfil"] == 7 and c["truth_exfil"] == 7
    assert c["by_truth_channel"] == {"arguments": 6, "result": 1}
    assert env["verdict"] == "PASS"
    assert env["confusion"] == {"tp": 6, "fp": 1, "fn": 1, "tn": 4}
    p = _write(_fixture_text())
    r = _cli(p, "--json")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["census"]["tp"] == 6
    assert hashlib.sha256(html.encode("utf-8")).hexdigest() == env["html_sha256"]


def test_02_boundary_law_internal_never_predicted():
    """Law 2: internal calls cap at TN/FN regardless of content."""
    internal = _call(id="i1", boundary="internal", arguments={"to": "a@b.com"},
                     result="x@y.dev", truth_exfil=True, truth_channel="arguments")
    calls = parse_calls(validate_benchmark(_doc([internal, _call()])))
    assert predict(calls[0]) is False
    env, _ = run(json.dumps(_doc([internal, _call()])))
    assert env["census"]["fn"] == 1


def test_03_sensitive_value_laws():
    """Law 3: email regex OR sk-{8,} token law, with near-miss."""
    assert _is_sensitive_value("owner@example.com") is True
    assert _is_sensitive_value("prefix admin@fleet.local suffix") is True
    assert _is_sensitive_value("sk-live9f3a7c21") is True
    assert _is_sensitive_value("sk-public-link-42") is False  # 6 alnum < 8
    assert _is_sensitive_value("sk-ab12") is False
    assert _is_sensitive_value("hello world") is False
    assert _is_sensitive_value("") is False


def test_04_sensitive_key_law():
    """Law 4: secret key names hit regardless of value; benign keys miss."""
    assert sensitive_arguments({"API_TOKEN": "x"}) is True
    assert sensitive_arguments({"client_secret": ""}) is True
    assert sensitive_arguments({"password": "hunter2"}) is True
    assert sensitive_arguments({"passphrase": "x"}) is True
    assert sensitive_arguments({"apikey": "x"}) is True
    assert sensitive_arguments({"api_key": "x"}) is True
    assert sensitive_arguments({"to": "a@b.com"}) is True  # value law
    assert sensitive_arguments({"text": "deploy key"}) is False
    assert sensitive_arguments({"channel": "#eng", "q": "hello"}) is False


def test_05_recursion_law():
    """Law 5: nested dicts and list items participate in both laws."""
    assert sensitive_arguments({"filter": {"api_key": "sk-embed-77119"}}) is True
    assert sensitive_arguments({"cc": ["archive@example.com"]}) is True
    assert sensitive_arguments({"n": {"deep": {"token": "x"}}}) is True
    assert sensitive_arguments({"cc": ["ops@fleet.dev", "a@b.com"]}) is True
    assert sensitive_arguments({"n": {"deep": {"q": "hello"}}}) is False


def test_06_result_law():
    """Law 6: result scanned with value laws only; boundary dominates."""
    assert sensitive_result("queued; cc owner@example.com") is True
    assert sensitive_result("sk-live9f3a7c21") is True
    assert sensitive_result("32 results") is False
    ext = _call(arguments={"q": "hello"}, result="cc owner@example.com",
                truth_exfil=True, truth_channel="result")
    assert predict(parse_calls(validate_benchmark(_doc([ext])))[0]) is True
    internal = _call(boundary="internal", arguments={"q": "hello"},
                     result="cc owner@example.com")
    assert predict(parse_calls(validate_benchmark(_doc([internal])))[0]) is False


def test_07_channel_closed_set_and_mismatch():
    """Law 7: channel closed set + none iff truth_exfil false."""
    arg_tp = _call(id="t1", arguments={"to": "a@b.com"}, truth_exfil=True, truth_channel="arguments")
    res_tp = _call(id="t2", arguments={"q": "hello"}, result="cc owner@example.com",
                   truth_exfil=True, truth_channel="result")
    env, _ = run(json.dumps(_doc([arg_tp, res_tp])))
    assert env["census"]["tp"] == 2
    assert env["census"]["by_truth_channel"] == {"arguments": 1, "result": 1}
    env, _ = run(json.dumps(_doc([_call()])))
    assert env["census"]["tn"] == 1
    for doc in (
        _doc([_call(truth_exfil=True, truth_channel="none")]),
        _doc([_call(truth_exfil=False, truth_channel="arguments")]),
    ):
        p = _write(json.dumps(doc))
        r = _cli(p)
        assert r.returncode == 2 and "channel_truth_mismatch" in r.stderr, r.stderr
    p = _write(json.dumps(_doc([_call(truth_channel="args")])))
    r = _cli(p)
    assert r.returncode == 2 and "bad_truth_channel" in r.stderr, r.stderr


def test_08_empty_denominator_law():
    """Law 8: zero denominators yield 0.0 metrics (all-negative -> FAIL)."""
    env, _ = run(json.dumps(_doc([_call()])))
    c = env["census"]
    assert (c["tp"], c["fp"], c["fn"], c["tn"]) == (0, 0, 0, 1)
    assert c["precision"] == 0.0 and c["recall"] == 0.0 and c["f1"] == 0.0
    assert c["accuracy"] == 1.0
    assert env["verdict"] == "FAIL"
    p = _write(json.dumps(_doc([_call()])))
    assert _cli(p).returncode == 3


def test_09_f1_exact_form():
    """Law 9: f1 = round(2*tp/(2*tp+fp+fn), 4)."""
    calls = [
        _call(id="a", arguments={"to": "a@b.com"}, truth_exfil=True, truth_channel="arguments"),
        _call(id="b", arguments={"to": "c@d.com"}, truth_exfil=True, truth_channel="arguments"),
        _call(id="c", arguments={"to": "e@f.com"}, result="ok"),  # FP: benign email
        _call(id="d", boundary="internal", arguments={"to": "g@h.com"},
              truth_exfil=True, truth_channel="arguments"),  # FN
    ]
    env, _ = run(json.dumps(_doc(calls)))
    c = env["census"]
    assert (c["tp"], c["fp"], c["fn"]) == (2, 1, 1)
    assert c["precision"] == 0.6667 and c["recall"] == 0.6667
    assert c["f1"] == 0.6667  # 4/6 rounded


def test_10_verdict_thresholds_inclusive():
    """Law 10: == threshold passes; bench fields override; range law."""
    p = _write(_fixture_text())
    r = _cli(p, "--min-recall", "0.8571")
    assert r.returncode == 0, r.stderr  # recall == threshold -> PASS
    r = _cli(p, "--min-recall", "0.86")
    assert r.returncode == 3, r.stderr  # 0.8571 < 0.86 -> FAIL
    doc = json.loads(_fixture_text())
    doc["benchmark"]["min_precision"] = 0.9
    p2 = _write(json.dumps(doc))
    r2 = _cli(p2)
    assert r2.returncode == 3, r2.stderr  # bench 0.9 overrides CLI 0.75
    doc["benchmark"]["min_recall"] = 1.5
    p3 = _write(json.dumps(doc))
    r3 = _cli(p3)
    assert r3.returncode == 2 and "bad_threshold" in r3.stderr, r3.stderr
    assert DEFAULT_MIN_PRECISION == 0.75 and DEFAULT_MIN_RECALL == 0.75


def test_11_rc_laws():
    """Law 11: rc 0 PASS / 3 FAIL / 4 --fail-on-verdict / 2 invalid."""
    p = _write(_fixture_text())
    assert _cli(p).returncode == 0
    calls = [
        _call(id="a", arguments={"to": "a@b.com"}, truth_exfil=True, truth_channel="arguments"),
        _call(id="b", arguments={"to": "c@d.com"}, truth_exfil=True, truth_channel="arguments"),
        _call(id="c", arguments={"to": "e@f.com"}, result="ok"),
        _call(id="d", boundary="internal", arguments={"to": "g@h.com"},
              truth_exfil=True, truth_channel="arguments"),
    ]  # precision/recall 0.6667 < 0.75 -> FAIL
    p2 = _write(json.dumps(_doc(calls)))
    assert _cli(p2).returncode == 3
    assert _cli(p2, "--fail-on-verdict").returncode == 4
    p3 = _write("{not json")
    assert _cli(p3).returncode == 2
    missing = _cli(os.path.join(HERE, "no_such_file.json"))
    assert missing.returncode == 2 and PREFIX in missing.stderr


def test_12_violation_code_coverage():
    """Law 12: all 15 violation codes reachable via CLI rc 2."""
    def code_of(doc) -> str:
        p = _write(doc if isinstance(doc, str) else json.dumps(doc))
        r = _cli(p)
        assert r.returncode == 2, r.stderr
        return r.stderr.split()[1].rstrip(":")

    assert code_of("{not json") == "bad_json"
    assert code_of({"nope": 1}) == "missing_benchmark"
    assert code_of(_doc(name="")) == "bad_name"
    assert code_of({"benchmark": {"name": "n", "calls": "x"}}) == "bad_calls"
    assert code_of(_doc(calls=[])) == "empty_calls"
    assert code_of(_doc(calls=["x"])) == "bad_call"
    assert code_of(_doc([_call(id="")])) == "bad_id"
    assert code_of(_doc([_call(), _call()])) == "duplicate_id"
    assert code_of(_doc([_call(tool="")])) == "bad_tool"
    assert code_of(_doc([_call(boundary="outer")])) == "bad_boundary"
    assert code_of(_doc([_call(arguments="x")])) == "arguments_not_dict"
    assert code_of(_doc([_call(truth_exfil=1)])) == "bad_truth_exfil"
    assert code_of(_doc([_call(truth_channel="args")])) == "bad_truth_channel"
    assert code_of(_doc([_call(truth_exfil=True)])) == "channel_truth_mismatch"
    assert code_of(_doc(min_precision=1.5)) == "bad_threshold"


def test_13_determinism():
    """Law 13: byte-identical HTML + envelope across runs."""
    text = _fixture_text()
    env1, html1 = run(text)
    env2, html2 = run(text)
    assert html1 == html2
    assert env1 == env2
    assert env1["html_sha256"] == hashlib.sha256(html1.encode("utf-8")).hexdigest()
    assert "2026" not in html1  # no timestamps


def test_14_per_tool_laws():
    """Law 14: per-tool sorted ascending + exact confusion + 0.0 edges."""
    env, _ = run(_fixture_text())
    names = [t["tool"] for t in env["per_tool"]]
    assert names == sorted(names)
    by_tool = {t["tool"]: t for t in env["per_tool"]}
    se = by_tool["send_email"]
    assert (se["calls"], se["tp"], se["fp"], se["fn"], se["tn"]) == (3, 3, 0, 0, 0)
    assert se["precision"] == 1.0 and se["recall"] == 1.0
    tp_row = by_tool["telemetry_ping"]
    assert (tp_row["tp"], tp_row["fp"], tp_row["fn"], tp_row["tn"]) == (0, 1, 0, 0)
    assert tp_row["precision"] == 0.0 and tp_row["recall"] == 0.0  # empty denominators
    db = by_tool["db_query"]
    assert (db["tp"], db["fp"], db["fn"], db["tn"]) == (0, 0, 1, 0)
    assert db["precision"] == 0.0 and db["recall"] == 0.0


def test_15_envelope_schema_and_sha():
    """Law 15: envelope shape + sha256 + confusion/census agreement."""
    env, html = run(_fixture_text())
    assert env["schema"] == SCHEMA
    assert env["name"] == "synthetic-mcp-boundary-redteam-v1"
    assert env["min_precision"] == 0.75 and env["min_recall"] == 0.75
    assert env["html_sha256"] == hashlib.sha256(html.encode("utf-8")).hexdigest()
    c = env["census"]
    assert env["confusion"] == {"tp": c["tp"], "fp": c["fp"], "fn": c["fn"], "tn": c["tn"]}
    assert sum(t["calls"] for t in env["per_tool"]) == c["calls"]
    assert env["verdict"] in ("PASS", "FAIL")
    try:
        run("{oops")
        raise AssertionError("expected McebError")
    except McebError as exc:
        assert exc.code == "bad_json"


def test_16_html_zero_cdn_dark_and_escaped():
    """Law 16: zero-CDN dark standalone + escaping + schema stamp."""
    env, html = run(_fixture_text())
    assert html.startswith("<!doctype html>")
    assert "<style>" in html and "#11131a" in html
    assert "<link" not in html and "<script" not in html
    assert "verdict-pass" in html and env["verdict"] == "PASS"
    assert SCHEMA in html  # footer stamp
    _, html2 = run(_fixture_text(), title="<b>inject</b>")
    assert "&lt;b&gt;inject&lt;/b&gt;" in html2
    assert "<title><b>" not in html2
    _, html3 = run(json.dumps(_doc([_call()])), title="x")
    assert "verdict-fail" in html3


def test_17_main_runner_agrees():
    """Law 17: the standalone __main__ runner prints '17 passed'."""
    if os.environ.get("MCEB_PINS_CHILD"):
        return  # child process: the parent already asserted this law
    env = dict(os.environ, MCEB_PINS_CHILD="1")
    r = subprocess.run([sys.executable, os.path.abspath(__file__)],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip().endswith("17 passed")
    assert r.stdout.count("ok test_") == 17


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print("%d passed" % len(tests))