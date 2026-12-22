"""Pins for the W284 iframe-boundary action-routing audit CLI.

One law per test, fixture math hand-verified BEFORE pinning:
  fixture: 4 records, 2 frames (root, iframe:checkout).
  root (q1,q2): 5 transforms, 4 inside -> inside_rate 0.8 >= 0.6
    PASS; drift sum 430 -> mean 86.000px; 6 attempts, 2 misses ->
    missed_rate 0.333 > 0.25 FAIL.
  iframe:checkout (c1,c2): 5 transforms, 3 inside -> inside_rate
    0.6 == boundary PASS; drift sum 117 -> mean 23.400px; 6 attempts,
    3 misses -> missed_rate 0.5 > 0.25 FAIL.
  overall: 10 transforms, inside 7 -> 0.7; drift 547 -> mean 54.700px;
    12 attempts, 5 misses -> 0.417.
  VERDICT FAIL -> rc 3, reasons alphabetical by frame.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "ops" / "evals" / "cua_iframe_boundary_audit_report.py"
FIXTURE = ROOT / "ops" / "evals" / \
    "cua_iframe_boundary_audit_example.jsonl"

# PASS fixture: inside 1.0 >= 0.6, misses exactly 1/4 = 0.25 boundary
# -> PASS rc 0.
PASS_FIXTURE = [json.dumps(
    {"record_id": "p1", "frame": "root",
     "transforms": [{"dx": 0, "dy": 0, "inside": True},
                    {"dx": 0, "dy": 0, "inside": True}],
     "attempts": [{"dispatched": True, "reached": True},
                  {"dispatched": True, "reached": True},
                  {"dispatched": True, "reached": True},
                  {"dispatched": True, "reached": False}]})]


def _load():
    spec = importlib.util.spec_from_file_location("ibra", CLI)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_cli(tmp_out, extra=(), inp=None):
    cmd = [sys.executable, str(CLI), "--in", str(inp or FIXTURE),
           "--out", str(tmp_out), *extra]
    return subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))


def _write(tmp_path, name, lines):
    p = tmp_path / name
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


# 1. DETERMINISM — two runs of the same bytes are byte-identical (rc 3,
#    FAIL verdict on the committed fixture).
def test_determinism_rc3(tmp_path):
    a = tmp_path / "a.md"
    b = tmp_path / "b.md"
    assert run_cli(a).returncode == 3
    assert run_cli(b).returncode == 3
    assert a.read_bytes() == b.read_bytes()


# 2. FIXTURE MATH — hand-computed per-frame census, overall rates, FAIL
#    verdict with both reasons.
def test_fixture_math():
    mod = _load()
    cen = mod.build_cen(mod.load_records(FIXTURE))
    pf = cen["per_frame"]
    assert pf["root"]["transforms"] == 5
    assert pf["root"]["inside_transforms"] == 4
    assert pf["root"]["inside_rate"] == 0.8
    assert pf["root"]["mean_drift"] == 86.0
    assert pf["root"]["misses"] == 2 and pf["root"]["attempts"] == 6
    assert pf["root"]["missed_rate"] == 0.333
    assert pf["root"]["within_budget"] is False
    assert pf["iframe:checkout"]["inside_rate"] == 0.6  # boundary PASS
    assert pf["iframe:checkout"]["mean_drift"] == 23.4
    assert pf["iframe:checkout"]["misses"] == 3
    assert pf["iframe:checkout"]["missed_rate"] == 0.5
    assert pf["iframe:checkout"]["within_budget"] is False
    ov = cen["overall"]
    assert ov["transforms"] == 10 and ov["attempts"] == 12
    assert ov["inside_rate"] == 0.7
    assert ov["mean_drift"] == 54.7
    assert ov["missed_rate"] == 0.417
    assert cen["n_records"] == 4
    assert cen["frames"] == ["iframe:checkout", "root"]
    assert cen["verdict"] == "FAIL"
    assert cen["reasons"] == ["iframe:checkout missed 0.5 > 0.25",
                              "root missed 0.333 > 0.25"]


# 3. ORDER — frames alphabetical, records by (frame, id), line order
#    irrelevant (reversed input -> identical census and MD).
def test_order_line_shuffle(tmp_path):
    mod = _load()
    cen = mod.build_cen(mod.load_records(FIXTURE))
    assert [r["record_id"] for r in cen["records"]] == \
        ["c1", "c2", "q1", "q2"]  # iframe:checkout < root, then by id
    lines = FIXTURE.read_text(encoding="utf-8").splitlines()
    rev = _write(tmp_path, "reversed.jsonl", list(reversed(lines)))
    cen_rev = mod.build_cen(mod.load_records(rev))
    src = FIXTURE.resolve()
    assert mod.render_md("T", src, cen) == mod.render_md("T", src, cen_rev)


# 4. TRANSFORM — drift = |dx|+|dy| (negatives count by magnitude);
#    per-record means; zeros stay in the denominator.
def test_transform_law():
    mod = _load()
    recs = {r["record_id"]: r for r in
            mod.build_cen(mod.load_records(FIXTURE))["records"]}
    assert recs["q1"]["mean_drift"] == 6.667      # 20/3
    assert recs["q2"]["mean_drift"] == 205.0      # 410/2
    assert recs["c1"]["mean_drift"] == 8.5        # 17/2
    assert recs["c2"]["mean_drift"] == 33.333     # 100/3
    # negative dx counts by magnitude:
    cen = mod.build_cen([{"record_id": "n1", "frame": "root",
                          "transforms": [{"dx": -5, "dy": 0,
                                          "inside": True}],
                          "attempts": [{"dispatched": True,
                                        "reached": True}]}])
    assert cen["records"][0]["drift"] == 5
    assert cen["records"][0]["mean_drift"] == 5.0


# 5. DISPATCH — per-frame miss counts; reached-without-dispatched is a
#    validation error.
def test_dispatch_law():
    mod = _load()
    pf = mod.build_cen(mod.load_records(FIXTURE))["per_frame"]
    assert pf["root"]["misses"] == 2
    assert pf["iframe:checkout"]["misses"] == 3
    try:
        mod.build_cen([{"record_id": "x1", "frame": "root",
                        "transforms": [{"dx": 0, "dy": 0,
                                        "inside": True}],
                        "attempts": [{"dispatched": False,
                                      "reached": True}]}])
        assert False, "reached-without-dispatched must rc 3"
    except SystemExit as e:
        assert e.code == 3


# 6. BUDGET BOUNDARY — inside_rate exactly 0.6 and missed_rate exactly
#    0.25 both land in the PASSING side; PASS fixture -> rc 0.
def test_budget_boundary_pass(tmp_path):
    mod = _load()
    f = _write(tmp_path, "boundary.jsonl", [json.dumps(
        {"record_id": "b1", "frame": "root",
         "transforms": [{"dx": 0, "dy": 0, "inside": True}] * 5,
         "attempts": [{"dispatched": True, "reached": True}] * 3
         + [{"dispatched": True, "reached": False}]})])
    cen = mod.build_cen(mod.load_records(f))
    assert cen["per_frame"]["root"]["inside_rate"] == 1.0
    assert cen["per_frame"]["root"]["missed_rate"] == 0.25
    assert cen["per_frame"]["root"]["within_budget"] is True
    assert cen["verdict"] == "PASS" and cen["reasons"] == []
    out = tmp_path / "boundary.md"
    pf = _write(tmp_path, "pass.jsonl", PASS_FIXTURE)
    assert run_cli(out, inp=pf).returncode == 0


# 7. GATE — --fail-on-missed-rate N -> rc 4 when ANY frame > N;
#    N >= worst does not fire; N < 0 -> rc 3.
def test_gate_rc4_nonfire_and_negative():
    fire = run_cli(Path("/dev/null"),
                   extra=["--fail-on-missed-rate", "0.25"])
    assert fire.returncode == 4
    assert "rc 4" in fire.stderr and "root" in fire.stderr
    keep = run_cli(Path("/dev/null"),
                   extra=["--fail-on-missed-rate", "0.5"])
    assert keep.returncode == 3  # non-firing gate -> verdict rc
    neg = run_cli(Path("/dev/null"),
                  extra=["--fail-on-missed-rate", "-1"])
    assert neg.returncode == 3
    assert "gate N < 0" in neg.stderr


# 8. GATE PRECEDENCE — rc 4 outranks a PASS verdict.
def test_gate_precedence_over_pass(tmp_path):
    pf = _write(tmp_path, "pass.jsonl", PASS_FIXTURE)
    r = run_cli(tmp_path / "pass.md", inp=pf,
                extra=["--fail-on-missed-rate", "0.1"])
    assert r.returncode == 4  # 0.25 > 0.1 fires despite PASS


# 9. VALIDATION — each malformed record family exits rc 3.
def test_validation_rc3s(tmp_path):
    good = json.dumps({"record_id": "v1", "frame": "root",
                       "transforms": [{"dx": 0, "dy": 0,
                                       "inside": True}],
                       "attempts": [{"dispatched": True,
                                     "reached": True}]})
    def rec(**kw):
        base = {"record_id": "v1", "frame": "root",
                "transforms": [{"dx": 0, "dy": 0, "inside": True}],
                "attempts": [{"dispatched": True, "reached": True}]}
        base.update(kw)
        return json.dumps(base)
    cases = {
        "dup_id": good + "\n" + good,
        "missing_frame": json.dumps({"record_id": "v2",
                                     "transforms": [{"dx": 0, "dy": 0,
                                                     "inside": True}],
                                     "attempts": [{"dispatched": True,
                                                   "reached": True}]}),
        "frame_nonstr": rec(frame=7),
        "empty_transforms": rec(transforms=[]),
        "empty_attempts": rec(attempts=[]),
        "float_dx": rec(transforms=[{"dx": 1.5, "dy": 0,
                                     "inside": True}]),
        "bool_dx": rec(transforms=[{"dx": True, "dy": 0,
                                    "inside": True}]),
        "inside_nonbool": rec(transforms=[{"dx": 0, "dy": 0,
                                           "inside": 1}]),
        "dispatched_nonbool": rec(attempts=[{"dispatched": 1,
                                             "reached": True}]),
        "bad_json": "{oops",
    }
    for name, body in cases.items():
        f = _write(tmp_path, f"{name}.jsonl", body.splitlines())
        r = run_cli(tmp_path / f"{name}.md", inp=f)
        assert r.returncode == 3, name
        assert "rc 3" in r.stderr, name


# 10. ENVELOPE — --json binds md_sha256 to the rendered MD bytes and
#     carries the schema + census.
def test_envelope_md_sha256(tmp_path):
    out = tmp_path / "env.md"
    env = tmp_path / "env.json"
    r = run_cli(out, extra=["--json", str(env)])
    assert r.returncode == 3
    data = json.loads(env.read_text(encoding="utf-8"))
    assert data["schema"] == "l3-portfolio/iframe-boundary-audit/v1"
    assert data["md_sha256"] == \
        hashlib.sha256(out.read_bytes()).hexdigest()
    assert data["verdict"] == "FAIL"
    assert data["n_records"] == 4
    assert data["frames"] == ["iframe:checkout", "root"]
    assert data["per_frame"]["root"]["missed_rate"] == 0.333


# 11. ZERO-HTTP — the MD carries no URL scheme anywhere.
def test_zero_http(tmp_path):
    out = tmp_path / "z.md"
    run_cli(out)
    md = out.read_text(encoding="utf-8")
    assert "://" not in md
    assert "suchipi/get-nested-bounding-client-rect" in md


# 12. MD CONTENT — hand-verified census rows, record rows, summary,
#     verdict, over-budget detail, laws, and provenance.
def test_md_content_pins(tmp_path):
    out = tmp_path / "c.md"
    run_cli(out)
    md = out.read_text(encoding="utf-8")
    assert ("4 records across 2 frames (10 transforms, 12 attempts); "
            "overall inside rate 70.0%, mean drift 54.700px, "
            "missed rate 41.7%") in md
    assert ("| iframe:checkout | 2 | 5 | 60.0% | 23.400 | 6 | 3 | "
            "50.0% | NO |") in md
    assert "| root | 2 | 5 | 80.0% | 86.000 | 6 | 2 | 33.3% | NO |" in md
    assert "| q1 | root | 3 | 6.667 | 100.0% | 2 | 0 |" in md
    assert "| c2 | iframe:checkout | 3 | 33.333 | 100.0% | 3 | 2 |" in md
    assert ("**VERDICT: FAIL** — iframe:checkout missed 0.5 > 0.25; "
            "root missed 0.333 > 0.25.") in md
    assert ("- **iframe:checkout**: missed rate 50.0% vs max 25.0% "
            "(3/6 attempts).") in md
    assert "## Laws" in md
    assert "cua_iframe_boundary_audit_example.jsonl" in md
    assert "l3-portfolio/iframe-boundary-audit/v1" in md