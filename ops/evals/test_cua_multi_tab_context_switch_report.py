"""Pins for the W286 CUA multi-tab context-switch confusion report CLI.

Laws pinned (see the CLI docstring for the full list):
  FIXTURE    hand-computed census on the committed fixture: s1 clean
             (0.0 rate), s2 one wrong-tab attempt recovered in 0.5s but
             rate 0.5 > 0.25, s3 one wrong-tab attempt UNRECOVERED with
             rate 0.5 > 0.25; overall 6 actions / 2 wrong = 0.333,
             mean_recovery_latency 0.500 over 1 recovered, success rate
             2/3 = 0.667; confusion pair t0->t1 count 2; FAIL rc 3 with
             three reasons.
  ORDER      sessions sorted by session_id; reversed input lines ->
             identical census and MD.
  WRONG-TAB  tab != intent_tab counts; zero-action sessions rate 0.0.
  CONFUSION  off-diagonal pair counts sorted alphabetically.
  RECOVERY   first LATER activate-on-intent event; later activates on
             OTHER tabs do not recover; mean over recovered only.
  BUDGET     wrong_rate exactly 0.25 + recovered -> PASS side (rc 0).
  GATE       --fail-on-mean-latency N fires rc 4 when mean > N
             (strictly); N == mean does NOT fire; N < 0 -> rc 3; rc 4
             precedes a PASS verdict.
  ENVELOPE   md_sha256 bound to the rendered MD bytes + schema.
  ZERO-HTTP  no "://" anywhere in the MD.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "ops" / "evals" / \
    "cua_multi_tab_context_switch_report.py"
FIXTURE = ROOT / "ops" / "evals" / \
    "cua_multi_tab_context_switch_example.jsonl"

# PASS fixture: 4 actions, 1 wrong (rate exactly 0.25, boundary) and
# recovered in 0.2s -> rc 0.
PASS_FIXTURE = [json.dumps({
    "session_id": "p1", "task_id": "boundary-task",
    "tabs": ["t0", "t1"], "success": True, "events": [
        {"step": 0, "ts": 0.0, "kind": "activate", "tab": "t0"},
        {"step": 1, "ts": 0.5, "kind": "action", "tab": "t0",
         "intent_tab": "t0", "ok": True},
        {"step": 2, "ts": 1.0, "kind": "action", "tab": "t1",
         "intent_tab": "t0", "ok": False},
        {"step": 3, "ts": 1.2, "kind": "activate", "tab": "t0"},
        {"step": 4, "ts": 1.4, "kind": "action", "tab": "t0",
         "intent_tab": "t0", "ok": True},
        {"step": 5, "ts": 1.8, "kind": "action", "tab": "t1",
         "intent_tab": "t1", "ok": True}]})]


def _load():
    spec = importlib.util.spec_from_file_location("mtcs", CLI)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_cli(tmp_out, extra=(), inp=None):
    cmd = [sys.executable, str(CLI), "--in", str(inp or FIXTURE),
           "--out", str(tmp_out), *extra]
    return subprocess.run(cmd, capture_output=True, text=True,
                          cwd=str(ROOT))


def _write(tmp_path, name, lines):
    p = tmp_path / name
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


# 1. DETERMINISM — two runs of the same bytes are byte-identical
#    (rc 3, FAIL verdict on the committed fixture).
def test_determinism_rc3(tmp_path):
    a = tmp_path / "a.md"
    b = tmp_path / "b.md"
    ra = run_cli(a)
    rb = run_cli(b)
    assert ra.returncode == 3 and rb.returncode == 3
    assert a.read_bytes() == b.read_bytes()


# 2. FIXTURE MATH — hand-computed per-session census, confusion pair,
#    overall rates, FAIL verdict with three reasons.
def test_fixture_math():
    mod = _load()
    cen = mod.build_cen(mod.load_records(FIXTURE))
    by = {s["session_id"]: s for s in cen["sessions"]}
    assert [s["session_id"] for s in cen["sessions"]] == ["s1", "s2",
                                                          "s3"]
    assert by["s1"] == {"session_id": "s1", "task_id": "checkout-form",
                        "tabs": ["t0", "t1"], "actions": 2, "wrong": 0,
                        "wrong_rate": 0.0, "recovered": 0,
                        "unrecovered": 0, "mean_latency": 0.0,
                        "success": True, "within_budget": True}
    assert by["s2"]["wrong"] == 1 and by["s2"]["wrong_rate"] == 0.5
    assert by["s2"]["recovered"] == 1 and by["s2"]["mean_latency"] == 0.5
    assert by["s2"]["within_budget"] is False
    assert by["s3"]["unrecovered"] == 1 and by["s3"]["mean_latency"] == 0.0
    assert by["s3"]["within_budget"] is False
    assert cen["confusion"] == [{"intent": "t0", "actual": "t1",
                                 "count": 2}]
    ov = cen["overall"]
    assert ov["actions"] == 6 and ov["wrong"] == 2
    assert ov["wrong_rate"] == 0.333
    assert ov["recovered"] == 1 and ov["unrecovered"] == 1
    assert ov["mean_recovery_latency"] == 0.5
    assert ov["success_rate"] == 0.667
    assert cen["verdict"] == "FAIL"
    assert cen["reasons"] == ["s2 wrong rate 0.5 > 0.25",
                              "s3 wrong rate 0.5 > 0.25",
                              "s3 unrecovered 1 > 0"]


# 3. ORDER — sessions sorted by session_id; reversed input lines ->
#    identical census and MD.
def test_order_line_shuffle(tmp_path):
    mod = _load()
    src = tmp_path / "f.jsonl"
    lines = FIXTURE.read_text(encoding="utf-8").splitlines()
    src.write_text("\n".join(lines) + "\n", encoding="utf-8")
    cen = mod.build_cen(mod.load_records(src))
    src_r = tmp_path / "r.jsonl"
    src_r.write_text("\n".join(reversed(lines)) + "\n",
                     encoding="utf-8")
    cen_r = mod.build_cen(mod.load_records(src_r))
    assert cen["sessions"] == cen_r["sessions"]
    md = mod.render_md("T", src, cen)
    md_r = mod.render_md("T", src_r, cen_r)
    body_a = [ln for ln in md.splitlines()
              if not ln.startswith("_Generated")]
    body_b = [ln for ln in md_r.splitlines()
              if not ln.startswith("_Generated")]
    assert body_a == body_b


# 4. WRONG-TAB — tab != intent_tab counts; zero-action sessions rate
#    0.0 with actions 0 and stay within budget.
def test_wrong_tab_law():
    mod = _load()
    recs = [{"session_id": "w1", "task_id": "t", "tabs": ["a", "b"],
             "success": True, "events": [
                 {"step": 0, "ts": 0.0, "kind": "activate", "tab": "a"},
                 {"step": 1, "ts": 0.1, "kind": "action", "tab": "b",
                  "intent_tab": "a", "ok": False},
                 {"step": 2, "ts": 0.2, "kind": "activate", "tab": "a"},
                 {"step": 3, "ts": 0.3, "kind": "action", "tab": "a",
                  "intent_tab": "a", "ok": True}]},
            {"session_id": "w2", "task_id": "t", "tabs": ["a"],
             "success": True, "events": [
                 {"step": 0, "ts": 0.0, "kind": "activate", "tab": "a"}]}]
    cen = mod.build_cen(recs)
    by = {s["session_id"]: s for s in cen["sessions"]}
    assert by["w1"]["recovered"] == 1 and by["w1"]["mean_latency"] == 0.1
    assert by["w1"]["wrong"] == 1 and by["w1"]["wrong_rate"] == 0.5
    assert by["w2"]["actions"] == 0 and by["w2"]["wrong_rate"] == 0.0
    assert by["w2"]["within_budget"] is True


# 5. CONFUSION — off-diagonal pair counts across sessions, sorted.
def test_confusion_law():
    mod = _load()
    recs = [{"session_id": "c1", "task_id": "t", "tabs": ["a", "b"],
             "success": True, "events": [
                 {"step": 0, "ts": 0.0, "kind": "action", "tab": "b",
                  "intent_tab": "a", "ok": False},
                 {"step": 1, "ts": 0.1, "kind": "action", "tab": "b",
                  "intent_tab": "a", "ok": False}]},
            {"session_id": "c2", "task_id": "t", "tabs": ["a", "b"],
             "success": True, "events": [
                 {"step": 0, "ts": 0.0, "kind": "action", "tab": "a",
                  "intent_tab": "b", "ok": False}]}]
    cen = mod.build_cen(recs)
    assert cen["confusion"] == [
        {"intent": "a", "actual": "b", "count": 2},
        {"intent": "b", "actual": "a", "count": 1}]


# 6. RECOVERY — only the FIRST LATER activate-on-intent event counts;
#    a later activate on ANOTHER tab does not recover; mean latency is
#    over recovered attempts only.
def test_recovery_law():
    mod = _load()
    recs = [{"session_id": "r1", "task_id": "t", "tabs": ["a", "b"],
             "success": False, "events": [
                 {"step": 0, "ts": 0.0, "kind": "action", "tab": "b",
                  "intent_tab": "a", "ok": False},
                 {"step": 1, "ts": 0.5, "kind": "activate", "tab": "b"},
                 {"step": 2, "ts": 2.0, "kind": "activate", "tab": "a"}]}]
    cen = mod.build_cen(recs)
    s = cen["sessions"][0]
    # activate-on-b at 0.5 does NOT recover; activate-on-a at 2.0 does
    # -> latency 2.0 - 0.0 = 2.0, not 0.5.
    assert s["recovered"] == 1 and s["mean_latency"] == 2.0
    assert cen["overall"]["mean_recovery_latency"] == 2.0
    # zero recovered -> mean 0.0, unrecovered 1.
    recs2 = [dict(recs[0], events=[recs[0]["events"][0]])]
    cen2 = mod.build_cen(recs2)
    assert cen2["sessions"][0]["unrecovered"] == 1
    assert cen2["overall"]["mean_recovery_latency"] == 0.0


# 7. BUDGET BOUNDARY — wrong_rate exactly 0.25 and recovered -> PASS
#    side; rc 0.
def test_budget_boundary_pass(tmp_path):
    mod = _load()
    pf = _write(tmp_path, "pass.jsonl", PASS_FIXTURE)
    cen = mod.build_cen(mod.load_records(pf))
    s = cen["sessions"][0]
    assert s["actions"] == 4 and s["wrong"] == 1
    assert s["wrong_rate"] == 0.25 and s["within_budget"] is True
    out = tmp_path / "p.md"
    r = run_cli(out, inp=pf)
    assert r.returncode == 0
    assert "VERDICT: PASS" in out.read_text(encoding="utf-8")


# 8. GATE — --fail-on-mean-latency N fires rc 4 when mean > N
#    (strictly); N == mean does NOT fire; N < 0 -> rc 3.
def test_gate_rc4_nonfire_and_negative():
    fire = run_cli(Path("/dev/null"),
                   ["--fail-on-mean-latency", "0.4"])
    assert fire.returncode == 4 and "fired" in fire.stderr
    nofire = run_cli(Path("/dev/null"),
                     ["--fail-on-mean-latency", "0.5"])
    assert nofire.returncode == 3  # 0.5 > 0.5 false -> verdict rc
    neg = run_cli(Path("/dev/null"), ["--fail-on-mean-latency", "-1"])
    assert neg.returncode == 3 and "gate N < 0" in neg.stderr


# 9. GATE PRECEDENCE — rc 4 outranks a PASS verdict.
def test_gate_precedence_over_pass(tmp_path):
    pf = _write(tmp_path, "pass.jsonl", PASS_FIXTURE)
    out = tmp_path / "g.md"
    r = run_cli(out, ["--fail-on-mean-latency", "0.1"], inp=pf)
    assert r.returncode == 4  # mean 0.2 > 0.1 fires despite PASS


# 10. VALIDATION — each malformed record family exits rc 3.
def test_validation_rc3s(tmp_path):
    mod = _load()

    def rec(**over):
        base = {"session_id": "v1", "task_id": "t", "tabs": ["a", "b"],
                "success": True, "events": [
                    {"step": 0, "ts": 0.0, "kind": "activate",
                     "tab": "a"},
                    {"step": 1, "ts": 0.5, "kind": "action", "tab": "a",
                     "intent_tab": "a", "ok": True}]}
        base.update(over)
        return base

    ev = rec()["events"]
    cases = {
        "dup-session": [rec(), rec(session_id="v1")],
        "blank-task": [rec(task_id="  ")],
        "empty-tabs": [rec(tabs=[])],
        "empty-events": [rec(events=[])],
        "undeclared-tab": [rec(events=[
            {"step": 0, "ts": 0.0, "kind": "activate", "tab": "z"}])],
        "success-nonbool": [rec(success="yes")],
        "step-bool": [rec(events=[
            {"step": True, "ts": 0.0, "kind": "activate", "tab": "a"}])],
        "step-flat": [rec(events=[
            {"step": 1, "ts": 0.0, "kind": "activate", "tab": "a"},
            {"step": 1, "ts": 0.5, "kind": "activate", "tab": "a"}])],
        "ts-negative": [rec(events=[
            {"step": 0, "ts": -1.0, "kind": "activate", "tab": "a"}])],
        "bad-kind": [rec(events=[
            {"step": 0, "ts": 0.0, "kind": "scroll", "tab": "a"}])],
        "action-missing-intent": [rec(events=[
            {"step": 0, "ts": 0.0, "kind": "action", "tab": "a",
             "ok": True}])],
        "ok-nonbool": [rec(events=[
            {"step": 0, "ts": 0.0, "kind": "action", "tab": "a",
             "intent_tab": "a", "ok": 1}])],
    }
    for name, lines in cases.items():
        p = _write(tmp_path, f"{name}.jsonl",
                   [json.dumps(x) for x in lines])
        try:
            mod.build_cen(mod.load_records(p))
            raised = False
        except SystemExit as e:
            raised = e.code == 3
        assert raised, name
    bad = tmp_path / "bad.jsonl"
    bad.write_text("{not json}\n", encoding="utf-8")
    r = subprocess.run(
        [sys.executable, str(CLI), "--in", str(bad),
         "--out", str(tmp_path / "b.md")],
        capture_output=True, text=True, cwd=str(ROOT))
    assert r.returncode == 3 and "rc 3" in r.stderr


# 11. ENVELOPE — --json binds md_sha256 to the rendered MD bytes and
#     carries the schema + census.
def test_envelope_md_sha256(tmp_path):
    out = tmp_path / "env.md"
    env_p = tmp_path / "env.json"
    r = run_cli(out, ["--json", str(env_p)])
    assert r.returncode == 3
    data = json.loads(env_p.read_text(encoding="utf-8"))
    md = out.read_text(encoding="utf-8")
    assert data["md_sha256"] == hashlib.sha256(
        md.encode("utf-8")).hexdigest()
    assert data["schema"] == \
        "l3-portfolio/cua-multi-tab-context-switch/v1"
    assert data["n_sessions"] == 3 and data["verdict"] == "FAIL"
    assert data["overall"]["mean_recovery_latency"] == 0.5
    assert data["confusion"][0]["count"] == 2


# 12. ZERO-HTTP + MD CONTENT — no "://" in the MD; hand-verified census
#     rows, confusion pair, verdict, laws, and provenance.
def test_zero_http_and_md_content(tmp_path):
    out = tmp_path / "c.md"
    r = run_cli(out)
    assert r.returncode == 3
    md = out.read_text(encoding="utf-8")
    assert "://" not in md
    assert "| s1 | checkout-form | t0,t1 | 2 | 0 | 0.0% | 0 | 0 | " \
           "0.000 | yes |" in md
    assert "| s3 | support-ticket | t0,t1 | 2 | 1 | 50.0% | 0 | 1 | " \
           "0.000 | NO |" in md
    assert "| t0 -> t1 | 2 |" in md
    assert "**VERDICT: FAIL** — s2 wrong rate 0.5 > 0.25; s3 wrong " \
           "rate 0.5 > 0.25; s3 unrecovered 1 > 0." in md
    assert "- **s2** (research-compare): wrong rate 50.0% vs max " \
           "25.0%." in md
    assert "l3-portfolio/cua-multi-tab-context-switch/v1" in md
    assert "## Laws" in md and "--fail-on-mean-latency" in md
    assert "microsoft/vscode" in md  # citations still present
