"""Pins for the W280 tool-call argument violation drift report CLI.

One law per test, fixture math hand-verified BEFORE pinning:
  fixture: 26 records, 5 families. atlas v1 2 viol / 3 calls = 0.667,
  v2 1/3 = 0.333 (improved, delta -0.334); beacon v1 1/3 = 0.333, v2
  2/3 = 0.667 (worsened, delta +0.334); cordex flat 0.333 both; dahlia
  flat 0.000 both; egret SINGLE-VERSION v1 1/2 = 0.500 (drift n/a,
  never worsens). Overall 9 viol / 26 calls = 0.346. Worst family
  beacon 0.667. Verdict FAIL (beacon worsened AND 0.667 > 0.25).
  Kind census: wrong_type v1 2 / v2 2; missing_key v1 2 / v2 1;
  extra_arg v1 1 / v2 1.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "ops" / "evals" / "tool_call_violation_drift_report.py"
FIXTURE = ROOT / "ops" / "evals" / "tool_call_violation_drift_example.jsonl"


def _load():
    spec = importlib.util.spec_from_file_location("tcvdr", CLI)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_cli(tmp_out, extra=(), inp=None):
    cmd = [sys.executable, str(CLI), "--in", str(inp or FIXTURE),
           "--out", str(tmp_out), *extra]
    return subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))


# 1. DETERMINISM — two runs of the same bytes are byte-identical (rc 3).
def test_determinism(tmp_path):
    a = tmp_path / "a.md"
    b = tmp_path / "b.md"
    assert run_cli(a).returncode == 3
    assert run_cli(b).returncode == 3
    assert a.read_bytes() == b.read_bytes()


# 2. RATE LAW — hand-computed per-family rates from the fixture.
def test_fixture_rates(tmp_path):
    mod = _load()
    cen = mod.build_cen(mod.load_records(FIXTURE))
    pf = cen["per_family"]
    assert pf["atlas"]["stats"]["v1"]["rate"] == 0.667
    assert pf["atlas"]["stats"]["v2"]["rate"] == 0.333
    assert pf["beacon"]["stats"]["v1"]["rate"] == 0.333
    assert pf["beacon"]["stats"]["v2"]["rate"] == 0.667
    assert pf["cordex"]["stats"]["v1"]["rate"] == 0.333
    assert pf["dahlia"]["stats"]["v2"]["rate"] == 0.0
    assert pf["egret"]["stats"]["v1"]["rate"] == 0.5
    assert cen["total_calls"] == 26
    assert cen["total_violations"] == 9
    assert cen["overall_rate"] == 0.346
    assert cen["worst_family"] == "beacon"
    assert cen["worst_rate"] == 0.667


# 3. KIND CENSUS — per-version kind counts, hand-verified.
def test_kind_census(tmp_path):
    mod = _load()
    cen = mod.build_cen(mod.load_records(FIXTURE))
    assert cen["kind_census"]["v1"] == {"extra_arg": 1, "missing_key": 2,
                                        "wrong_type": 2}
    assert cen["kind_census"]["v2"] == {"extra_arg": 1, "missing_key": 1,
                                        "wrong_type": 2}


# 4. DRIFT LAW — improved / worsened / flat / n-a classification.
def test_drift_states(tmp_path):
    mod = _load()
    cen = mod.build_cen(mod.load_records(FIXTURE))
    pf = cen["per_family"]
    assert pf["atlas"]["state"] == "improved"
    assert pf["atlas"]["delta"] == -0.334
    assert pf["beacon"]["state"] == "worsened"
    assert pf["beacon"]["delta"] == 0.334
    assert pf["cordex"]["state"] == "flat"
    assert pf["cordex"]["delta"] == 0.0
    assert pf["dahlia"]["state"] == "flat"
    assert pf["egret"]["state"] == "n/a"
    assert pf["egret"]["delta"] is None
    assert cen["worsened"] == ["beacon"]


# 5. VERDICT LAW — PASS iff no worsened family AND worst <= 0.25.
def test_verdict_law(tmp_path):
    mod = _load()
    cen = mod.build_cen(mod.load_records(FIXTURE))
    assert cen["verdict"] == "FAIL"
    md = mod.render_md("t", FIXTURE, cen, mod.load_records(FIXTURE))
    assert "**VERDICT: FAIL**" in md
    assert "worsened: beacon" in md
    assert "worst 66.7% > 25%" in md
    # an all-ok single-family census PASSes (no worsening, no violations)
    ok = tmp_path / "ok.jsonl"
    ok.write_text(json.dumps({"call_id": "x1", "family": "zeta",
                              "version": "v1", "tool": "t", "ok": True,
                              "violations": []}) + "\n", encoding="utf-8")
    cen2 = mod.build_cen(mod.load_records(ok))
    assert cen2["verdict"] == "PASS"
    assert cen2["worst_family"] == "zeta"
    assert cen2["worst_rate"] == 0.0


# 6. GATE LAW — rc 4 when worst > N; N < 0 rc 3; all-n/a never fires.
def test_gate(tmp_path):
    out = tmp_path / "g.md"
    assert run_cli(out, ["--fail-on-worst-family", "0.5"]).returncode == 4
    assert run_cli(out, ["--fail-on-worst-family", "0.7"]).returncode == 3
    assert run_cli(out, ["--fail-on-worst-family", "-1"]).returncode == 3
    ok = tmp_path / "ok.jsonl"
    ok.write_text(json.dumps({"call_id": "x1", "family": "zeta",
                              "version": "v1", "tool": "t", "ok": True,
                              "violations": []}) + "\n", encoding="utf-8")
    assert run_cli(out, ["--fail-on-worst-family", "0"], inp=ok
                   ).returncode == 0


# 7. VALIDATION LAW — unknown kind, ok disagreement, no records -> rc 3.
def test_validation(tmp_path):
    bad_kind = tmp_path / "k.jsonl"
    bad_kind.write_text(json.dumps(
        {"call_id": "b1", "family": "f", "version": "v1", "tool": "t",
         "ok": False,
         "violations": [{"kind": "typo", "arg": "x"}]}) + "\n",
        encoding="utf-8")
    assert run_cli(tmp_path / "o.md", inp=bad_kind).returncode == 3
    bad_ok = tmp_path / "o.jsonl"
    bad_ok.write_text(json.dumps(
        {"call_id": "b2", "family": "f", "version": "v1", "tool": "t",
         "ok": True,
         "violations": [{"kind": "extra_arg", "arg": "x"}]}) + "\n",
        encoding="utf-8")
    assert run_cli(tmp_path / "o.md", inp=bad_ok).returncode == 3
    empty = tmp_path / "e.jsonl"
    empty.write_text("", encoding="utf-8")
    assert run_cli(tmp_path / "o.md", inp=empty).returncode == 3


# 8. ORDER LAW — reversed JSONL lines render byte-identical MD.
def test_order_law(tmp_path):
    lines = FIXTURE.read_text(encoding="utf-8").splitlines()
    rev = tmp_path / "rev.jsonl"
    rev.write_text("\n".join(lines[::-1]) + "\n", encoding="utf-8")
    out = tmp_path / "r.md"
    assert run_cli(out, inp=rev).returncode == 3
    base = tmp_path / "b.md"
    assert run_cli(base).returncode == 3
    def body(p):
        return [ln for ln in p.read_text(encoding="utf-8").splitlines()
                if not ln.startswith("* fixture:")]
    assert body(out) == body(base)


# 9. MD CONTENT — family table rows, kind order, no http, citations.
def test_md_content(tmp_path):
    out = tmp_path / "c.md"
    assert run_cli(out).returncode == 3
    md = out.read_text(encoding="utf-8")
    assert "| beacon |" in md
    assert md.index("extra_arg") < md.index("missing_key") < md.index(
        "wrong_type")
    assert "http" not in md
    assert "jsonic.io/guides/json-llm-output" in md
    assert "## Per-family census" in md and "## Drift" in md


# 10. ENVELOPE — --json exports schema + census matching the MD math.
def test_envelope(tmp_path):
    env = tmp_path / "e.json"
    assert run_cli(tmp_path / "c.md",
                   ["--json", str(env)]).returncode == 3
    d = json.loads(env.read_text(encoding="utf-8"))
    assert d["schema"] == "l3-portfolio/tool-call-violation-drift/v1"
    assert d["verdict"] == "FAIL"
    assert d["overall"] == {"calls": 26, "violations": 9, "rate": 0.346}
    assert d["per_family"]["beacon"]["stats"]["v2"]["rate"] == 0.667
    assert d["per_family"]["beacon"]["stats"]["v2"]["violations"] == 2
    assert d["worst_family"] == "beacon"
    assert d["worsened"] == ["beacon"]


# 11. WORST-FAMILY DETAIL — only the worst family's LAST version rows.
def test_worst_family_detail(tmp_path):
    out = tmp_path / "c.md"
    assert run_cli(out).returncode == 3
    md = out.read_text(encoding="utf-8")
    det = md.split("## Worst-family detail", 1)[1]
    assert "beacon-v2-c1" in det and "beacon-v2-c2" in det
    assert "beacon-v1-c1" not in det
    assert "| extra_arg | y |" in det or "extra_arg | y" in det


# 12. ZERO-HTTP + PROVENANCE — fixture path recorded scheme-less.
def test_provenance(tmp_path):
    out = tmp_path / "c.md"
    assert run_cli(out).returncode == 3
    md = out.read_text(encoding="utf-8")
    assert "ops/evals/tool_call_violation_drift_example.jsonl" in md
    assert "l3-portfolio/tool-call-violation-drift/v1" in md
    assert "26 records" in md
