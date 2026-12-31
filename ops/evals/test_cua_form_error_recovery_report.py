"""Pins for the W281 CUA form-error recovery report CLI.

One law per test, fixture math hand-verified BEFORE pinning:
  fixture: 5 episodes, 3 fields, 12 attempts.
  email    2 ep / 5 att: focus 4/5=0.800, capture 3/5=0.600,
           conv 2/2=1.000, mean_retries (3+2)/2=2.500
  password 2 ep / 5 att: focus 5/5=1.000, capture 3/5=0.600,
           conv 1/2=0.500, mean_retries 3.000
  username 1 ep / 2 att: focus 1/2=0.500, capture 1/2=0.500,
           conv 1/1=1.000, mean_retries 2.000
  overall: focus 10/12=0.833, capture 7/12=0.583,
           convergence 4/5=0.800; worst focus username 0.500;
           worst capture username 0.500.
  VERDICT PASS (0.800 >= 0.75 AND 0.500 >= 0.500) -> rc 0.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "ops" / "evals" / "cua_form_error_recovery_report.py"
FIXTURE = ROOT / "ops" / "evals" / "cua_form_error_recovery_example.jsonl"


def _load():
    spec = importlib.util.spec_from_file_location("cfer", CLI)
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


# 1. DETERMINISM — two runs of the same bytes are byte-identical, rc 0
#    (PASS verdict on the committed fixture).
def test_determinism_rc0(tmp_path):
    a = tmp_path / "a.md"
    b = tmp_path / "b.md"
    assert run_cli(a).returncode == 0
    assert run_cli(b).returncode == 0
    assert a.read_bytes() == b.read_bytes()


# 2. FIXTURE MATH — hand-computed per-field census and overall rates.
def test_fixture_math():
    mod = _load()
    cen = mod.build_cen(mod.load_records(FIXTURE))
    pf = cen["per_field"]
    assert pf["email"]["episodes"] == 2 and pf["email"]["attempts"] == 5
    assert pf["email"]["focus_rate"] == 0.8
    assert pf["email"]["capture_rate"] == 0.6
    assert pf["email"]["convergence_rate"] == 1.0
    assert pf["email"]["mean_retries"] == 2.5
    assert pf["password"]["focus_rate"] == 1.0
    assert pf["password"]["capture_rate"] == 0.6
    assert pf["password"]["convergence_rate"] == 0.5
    assert pf["password"]["mean_retries"] == 3.0
    assert pf["username"]["episodes"] == 1
    assert pf["username"]["focus_rate"] == 0.5
    assert pf["username"]["capture_rate"] == 0.5
    assert pf["username"]["convergence_rate"] == 1.0
    assert pf["username"]["mean_retries"] == 2.0
    ov = cen["overall"]
    assert ov["focus_rate"] == 0.833
    assert ov["capture_rate"] == 0.583
    assert ov["convergence_rate"] == 0.8
    assert cen["n_episodes"] == 5 and cen["total_attempts"] == 12
    assert cen["worst_focus_field"] == "username"
    assert cen["worst_focus_rate"] == 0.5
    assert cen["worst_capture_field"] == "username"
    assert cen["worst_capture_rate"] == 0.5
    assert cen["verdict"] == "PASS" and cen["reasons"] == []


# 3. ORDER — fields alphabetical, episodes sorted by id, and input line
#    order never changes the census or the MD.
def test_order_and_line_shuffle_parity(tmp_path):
    mod = _load()
    recs = mod.load_records(FIXTURE)
    cen = mod.build_cen(recs)
    assert cen["fields"] == ["email", "password", "username"]
    assert [e["episode_id"] for e in cen["episodes"]] == \
        ["fe01", "fe02", "fe03", "fe04", "fe05"]
    lines = FIXTURE.read_text(encoding="utf-8").splitlines()
    rev = _write(tmp_path, "reversed.jsonl", list(reversed(lines)))
    cen_rev = mod.build_cen(mod.load_records(rev))
    src = FIXTURE.resolve()
    md_a = mod.render_md("T", src, cen)
    md_b = mod.render_md("T", src, cen_rev)
    assert md_a == md_b


# 4. CONVERGENCE — converged iff LAST attempt fixed; retries_to_fix is
#    the FIRST fixed step; fe03 (last unfixed) is not converged.
def test_convergence_law():
    mod = _load()
    eps = {e["episode_id"]: e for e in
           mod.build_cen(mod.load_records(FIXTURE))["episodes"]}
    assert eps["fe01"]["converged"] is True
    assert eps["fe01"]["retries_to_fix"] == 3
    assert eps["fe02"]["converged"] is True
    assert eps["fe02"]["retries_to_fix"] == 2
    assert eps["fe03"]["converged"] is False
    assert eps["fe03"]["retries_to_fix"] is None
    assert eps["fe04"]["retries_to_fix"] == 3
    assert eps["fe05"]["retries_to_fix"] == 2


# 5. MEAN RETRIES n/a — a field whose episodes never converged has
#    mean_retries None and renders "n/a".
def test_mean_retries_na(tmp_path):
    mod = _load()
    f = _write(tmp_path, "na.jsonl", [json.dumps(
        {"episode_id": "n1", "field": "zeta", "attempts": [
            {"step": 1, "focused": "zeta", "message": "m", "fixed": False},
            {"step": 2, "focused": "zeta", "message": None,
             "fixed": False}]})])
    cen = mod.build_cen(mod.load_records(f))
    assert cen["per_field"]["zeta"]["mean_retries"] is None
    assert cen["per_field"]["zeta"]["convergence_rate"] == 0.0
    md = mod.render_md("T", f.resolve(), cen)
    assert "| n/a |" in md


# 6. VERDICT FAIL — convergence below 0.75 -> FAIL, rc 3, reasons shown.
def test_verdict_fail_rc3(tmp_path):
    f = _write(tmp_path, "fail.jsonl", [json.dumps(
        {"episode_id": "g1", "field": "alpha", "attempts": [
            {"step": 1, "focused": "alpha", "message": "m",
             "fixed": False}]})])
    out = tmp_path / "fail.md"
    r = run_cli(out, inp=f)
    assert r.returncode == 3
    assert "**VERDICT: FAIL**" in out.read_text(encoding="utf-8")
    assert "convergence 0.0 < 0.75" in out.read_text(encoding="utf-8")


# 7. GATE — --fail-on-worst-focus N -> rc 4 when worst focus < N
#    (0.5 < 0.6 fires); N <= 0.5 does not fire; N < 0 -> rc 3.
def test_gate_rc4_nonfire_and_negative():
    out4 = run_cli(Path("/dev/null"), extra=["--fail-on-worst-focus",
                                             "0.6"])
    assert out4.returncode == 4
    assert "rc 4" in out4.stderr
    keep = run_cli(Path("/dev/null"),
                   extra=["--fail-on-worst-focus", "0.5"])
    assert keep.returncode == 0
    neg = run_cli(Path("/dev/null"),
                  extra=["--fail-on-worst-focus", "-1"])
    assert neg.returncode == 3
    assert "gate N < 0" in neg.stderr


# 8. GATE PRECEDENCE — rc 4 outranks the verdict rc even on a FAIL.
def test_gate_precedence_over_verdict(tmp_path):
    f = _write(tmp_path, "prec.jsonl", [json.dumps(
        {"episode_id": "h1", "field": "alpha", "attempts": [
            {"step": 1, "focused": "alpha", "message": "m",
             "fixed": False}]})])
    r = run_cli(tmp_path / "prec.md", inp=f,
                extra=["--fail-on-worst-focus", "1.5"])
    assert r.returncode == 4


# 9. VALIDATION — each malformed record family exits rc 3.
def test_validation_rc3s(tmp_path):
    good = json.dumps({"episode_id": "v1", "field": "f", "attempts": [
        {"step": 1, "focused": "f", "message": "m", "fixed": True}]})
    cases = {
        "dup_id": good + "\n" + good,
        "empty_attempts": json.dumps({"episode_id": "v2", "field": "f",
                                      "attempts": []}),
        "step_zero": json.dumps({"episode_id": "v3", "field": "f",
                                 "attempts": [{"step": 0, "fixed": True}]}),
        "dup_step": json.dumps({"episode_id": "v4", "field": "f",
                                "attempts": [
                                    {"step": 1, "fixed": False},
                                    {"step": 1, "fixed": True}]}),
        "fixed_nonbool": json.dumps({"episode_id": "v5", "field": "f",
                                     "attempts": [{"step": 1,
                                                   "fixed": "yes"}]}),
        "focused_nonstr": json.dumps({"episode_id": "v6", "field": "f",
                                      "attempts": [{"step": 1,
                                                    "focused": 5,
                                                    "fixed": True}]}),
        "missing_field": json.dumps({"episode_id": "v7", "attempts": [
            {"step": 1, "fixed": True}]}),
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
    assert r.returncode == 0
    data = json.loads(env.read_text(encoding="utf-8"))
    assert data["schema"] == "l3-portfolio/cua-form-error-recovery/v1"
    assert data["md_sha256"] == \
        hashlib.sha256(out.read_bytes()).hexdigest()
    assert data["verdict"] == "PASS"
    assert data["n_episodes"] == 5 and data["total_attempts"] == 12
    assert data["fields"] == ["email", "password", "username"]
    assert data["per_field"]["email"]["mean_retries"] == 2.5


# 11. ZERO-HTTP — the MD carries no URL scheme anywhere.
def test_zero_http(tmp_path):
    out = tmp_path / "z.md"
    assert run_cli(out).returncode == 0
    md = out.read_text(encoding="utf-8")
    assert "://" not in md
    assert "blog.logrocket.com" in md  # citations still present


# 12. MD CONTENT — hand-verified census rows, episode rows, non-converged
#     detail, laws, and provenance.
def test_md_content_pins(tmp_path):
    out = tmp_path / "c.md"
    assert run_cli(out).returncode == 0
    md = out.read_text(encoding="utf-8")
    assert "5 episodes across 3 fields (12 attempts)" in md
    assert "| email | 2 | 5 | 80.0% | 60.0% | 100.0% | 2.500 |" in md
    assert "| password | 2 | 5 | 100.0% | 60.0% | 50.0% | 3.000 |" in md
    assert "| username | 1 | 2 | 50.0% | 50.0% | 100.0% | 2.000 |" in md
    assert "| fe01 | email | 3 | 100.0% | 66.7% | yes | 3 |" in md
    assert "| fe03 | password | 2 | 100.0% | 50.0% | no | n/a |" in md
    assert "**fe03** (field `password`)" in md
    assert "## Laws" in md
    assert "cua_form_error_recovery_example.jsonl" in md
    assert "l3-portfolio/cua-form-error-recovery/v1" in md