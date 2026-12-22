"""Pins for the W287 CUA virtual-scroll miss report CLI.

Laws pinned (see the CLI docstring for the full list):
  FIXTURE    hand-computed census on the committed fixture: feed
             (f1,f2) all-within; inventory i1 boundary-within (miss
             rate 0.5 + mean retries 1.0 both PASS side) and i2 FAIL
             (1 unconverged lookup); overall 11 lookups / 18 attempts
             / 8 misses = 0.444, mean retries 7/11 = 0.636,
             unconverged 1; FAIL rc 3 with one reason.
  ORDER      records by (list_id, record_id); reversed input lines ->
             identical census and MD body.
  MISS       found == false counts; miss_rate = misses/attempts 3dp.
  RETRY      retries = len(attempts) - 1; mean over ALL lookups.
  UNCONVERGED last attempt found == false counts; a found last attempt
             never counts.
  BUDGET     miss_rate exactly 0.5 AND mean_retries exactly 1.0 land
             in the PASSING side; clean fixture -> rc 0.
  GATE       --fail-on-miss-rate N fires rc 4 when ANY record rate > N
             (strictly); N == worst does NOT fire; N < 0 -> rc 3; rc 4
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
CLI = ROOT / "ops" / "evals" / "cua_virtual_scroll_miss_report.py"
FIXTURE = ROOT / "ops" / "evals" / \
    "cua_virtual_scroll_miss_example.jsonl"

# PASS fixture: 5 attempts, 1 miss (rate 0.2), 1 retry over 4 lookups
# (mean 0.25), unconverged 0 -> within -> rc 0.
_PASS_LKS = [
    {"row": 10, "attempts": [{"dom_index": 1, "found": True}]},
    {"row": 40, "attempts": [{"dom_index": 0, "found": False},
                             {"dom_index": 4, "found": True}]},
    {"row": 70, "attempts": [{"dom_index": 2, "found": True}]},
    {"row": 90, "attempts": [{"dom_index": 3, "found": True}]},
]
PASS_FIXTURE = [json.dumps({
    "record_id": "p1", "list_id": "pl", "total_rows": 100,
    "window_size": 5, "lookups": _PASS_LKS})]


def _load():
    spec = importlib.util.spec_from_file_location("vsm", CLI)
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


# 2. FIXTURE MATH — hand-computed per-record census, per-list census,
#    overall rates, FAIL verdict with one reason.
def test_fixture_math():
    mod = _load()
    cen = mod.build_cen(mod.load_records(FIXTURE))
    assert [(r["list_id"], r["record_id"]) for r in cen["records"]] == [
        ("feed", "f1"), ("feed", "f2"),
        ("inventory", "i1"), ("inventory", "i2")]
    by = {r["record_id"]: r for r in cen["records"]}
    assert by["i1"] == {"record_id": "i1", "list_id": "inventory",
                        "lookups": 3, "attempts": 6, "misses": 3,
                        "miss_rate": 0.5, "retries": 3,
                        "mean_retries": 1.0, "unconverged": 0,
                        "within_budget": True}
    assert by["i2"]["misses"] == 1 and by["i2"]["miss_rate"] == 0.333
    assert by["i2"]["unconverged"] == 1
    assert by["i2"]["within_budget"] is False
    assert by["f2"]["miss_rate"] == 0.5
    assert by["f2"]["mean_retries"] == 1.0
    assert by["f2"]["within_budget"] is True
    fl = cen["per_list"]["feed"]
    assert fl["records"] == 2 and fl["lookups"] == 5
    assert fl["attempts"] == 9 and fl["misses"] == 4
    assert fl["miss_rate"] == 0.444 and fl["retries"] == 4
    assert fl["mean_retries"] == 0.8
    assert fl["records_within"] == 2 and fl["all_within"] is True
    inv = cen["per_list"]["inventory"]
    assert inv["miss_rate"] == 0.444 and inv["mean_retries"] == 0.5
    assert inv["unconverged"] == 1
    assert inv["records_within"] == 1 and inv["all_within"] is False
    ov = cen["overall"]
    assert ov == {"lookups": 11, "attempts": 18, "misses": 8,
                  "miss_rate": 0.444, "retries": 7,
                  "mean_retries": 0.636, "unconverged": 1}
    assert cen["verdict"] == "FAIL"
    assert cen["reasons"] == ["i2 unconverged 1 > 0"]


# 3. ORDER — records by (list_id, record_id); reversed input lines ->
#    identical census and MD body.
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
    assert cen["records"] == cen_r["records"]
    assert cen["per_list"] == cen_r["per_list"]
    body_a = [ln for ln in mod.render_md("T", src, cen).splitlines()
              if not ln.startswith("_Generated")]
    body_b = [ln for ln in mod.render_md("T", src_r, cen_r).splitlines()
              if not ln.startswith("_Generated")]
    assert body_a == body_b


# 4. MISS — found == false counts; miss_rate = misses/attempts 3dp.
def test_miss_law():
    mod = _load()
    recs = [{"record_id": "m1", "list_id": "L", "total_rows": 10,
             "window_size": 4, "lookups": [
                 {"row": 1, "attempts": [{"dom_index": 0,
                                          "found": False},
                                         {"dom_index": 1,
                                          "found": False},
                                         {"dom_index": 2,
                                          "found": True}]}]}]
    cen = mod.build_cen(recs)
    r = cen["records"][0]
    assert r["attempts"] == 3 and r["misses"] == 2
    assert r["miss_rate"] == 0.667  # 2/3 rounded to 3dp


# 5. RETRY — retries = len(attempts) - 1 per lookup; mean_retries over
#    ALL lookups (zero-retry lookups stay in the denominator).
def test_retry_law():
    mod = _load()
    recs = [{"record_id": "r1", "list_id": "L", "total_rows": 10,
             "window_size": 4, "lookups": [
                 {"row": 1, "attempts": [{"dom_index": 0,
                                          "found": False},
                                         {"dom_index": 1,
                                          "found": True},
                                         {"dom_index": 2,
                                          "found": True}]},
                 {"row": 2, "attempts": [{"dom_index": 3,
                                          "found": True}]}]}]
    cen = mod.build_cen(recs)
    r = cen["records"][0]
    assert r["retries"] == 2 and r["lookups"] == 2
    assert r["mean_retries"] == 1.0  # 2 retries / 2 lookups
    # a single-attempt lookup contributes 0 retries but stays counted.


# 6. UNCONVERGED — only a lookup whose LAST attempt is found == false
#    counts; earlier misses do not.
def test_unconverged_law():
    mod = _load()
    recs = [{"record_id": "u1", "list_id": "L", "total_rows": 10,
             "window_size": 4, "lookups": [
                 {"row": 1, "attempts": [{"dom_index": 0,
                                          "found": False},
                                         {"dom_index": 1,
                                          "found": True}]},
                 {"row": 2, "attempts": [{"dom_index": 0,
                                          "found": False},
                                         {"dom_index": 1,
                                          "found": False}]}]}]
    cen = mod.build_cen(recs)
    r = cen["records"][0]
    assert r["unconverged"] == 1  # lookup 2 ends on a miss
    assert r["misses"] == 3 and r["within_budget"] is False
    # all-converged variant:
    recs[0]["lookups"][1]["attempts"] = [
        {"dom_index": 0, "found": False},
        {"dom_index": 1, "found": True}]
    r2 = mod.build_cen(recs)["records"][0]
    assert r2["unconverged"] == 0 and r2["within_budget"] is True


# 7. BUDGET BOUNDARY — miss_rate exactly 0.5 AND mean_retries exactly
#    1.0 land in the PASSING side (i1, f2 within); clean fixture rc 0.
def test_budget_boundary_pass(tmp_path):
    mod = _load()
    cen = mod.build_cen(mod.load_records(FIXTURE))
    by = {r["record_id"]: r for r in cen["records"]}
    assert by["i1"]["miss_rate"] == 0.5
    assert by["i1"]["mean_retries"] == 1.0
    assert by["i1"]["within_budget"] is True
    pf = _write(tmp_path, "pass.jsonl", PASS_FIXTURE)
    out = tmp_path / "p.md"
    r = run_cli(out, inp=pf)
    assert r.returncode == 0
    assert "VERDICT: PASS" in out.read_text(encoding="utf-8")


# 8. GATE — --fail-on-miss-rate N fires rc 4 when ANY record > N
#    (strictly); N == worst does NOT fire; N < 0 -> rc 3.
def test_gate_rc4_nonfire_and_negative():
    fire = run_cli(Path("/dev/null"), ["--fail-on-miss-rate", "0.4"])
    assert fire.returncode == 4
    assert "i1=0.5" in fire.stderr and "f2=0.5" in fire.stderr
    nofire = run_cli(Path("/dev/null"), ["--fail-on-miss-rate", "0.5"])
    assert nofire.returncode == 3  # 0.5 > 0.5 false -> verdict rc
    neg = run_cli(Path("/dev/null"), ["--fail-on-miss-rate", "-1"])
    assert neg.returncode == 3 and "gate N < 0" in neg.stderr


# 9. GATE PRECEDENCE — rc 4 outranks a PASS verdict.
def test_gate_precedence_over_pass(tmp_path):
    pf = _write(tmp_path, "pass.jsonl", PASS_FIXTURE)
    out = tmp_path / "g.md"
    r = run_cli(out, ["--fail-on-miss-rate", "0.15"], inp=pf)
    assert r.returncode == 4  # 0.2 > 0.15 fires despite PASS


# 10. VALIDATION — each malformed record family exits rc 3.
def test_validation_rc3s(tmp_path):
    mod = _load()

    def rec(**over):
        base = {"record_id": "v1", "list_id": "L", "total_rows": 10,
                "window_size": 4, "lookups": [
                    {"row": 1, "attempts": [{"dom_index": 0,
                                             "found": True}]}]}
        base.update(over)
        return base

    cases = {
        "dup-record": [rec(), rec()],
        "blank-record": [rec(record_id="  ")],
        "blank-list": [rec(list_id="")],
        "total-rows-zero": [rec(total_rows=0)],
        "window-bool": [rec(window_size=True)],
        "empty-lookups": [rec(lookups=[])],
        "empty-attempts": [rec(lookups=[{"row": 1, "attempts": []}])],
        "row-negative": [rec(lookups=[
            {"row": -1, "attempts": [{"dom_index": 0,
                                      "found": True}]}])],
        "row-oob": [rec(lookups=[
            {"row": 10, "attempts": [{"dom_index": 0,
                                      "found": True}]}])],
        "dom-index-oob": [rec(lookups=[
            {"row": 1, "attempts": [{"dom_index": 4,
                                     "found": True}]}])],
        "found-nonbool": [rec(lookups=[
            {"row": 1, "attempts": [{"dom_index": 0,
                                     "found": 1}]}])],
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
    assert data["schema"] == "l3-portfolio/virtual-scroll-miss/v1"
    assert data["n_records"] == 4 and data["verdict"] == "FAIL"
    assert data["lists"] == ["feed", "inventory"]
    assert data["per_list"]["inventory"]["all_within"] is False
    assert data["overall"]["miss_rate"] == 0.444


# 12. ZERO-HTTP + MD CONTENT — no "://" in the MD; hand-verified census
#     rows, over-budget detail, verdict, laws, and provenance.
def test_zero_http_and_md_content(tmp_path):
    out = tmp_path / "c.md"
    r = run_cli(out)
    assert r.returncode == 3
    md = out.read_text(encoding="utf-8")
    assert "://" not in md
    assert "| i1 | inventory | 3 | 6 | 3 | 50.0% | 3 | 1.000 | 0 | " \
           "yes |" in md
    assert "| i2 | inventory | 3 | 3 | 1 | 33.3% | 0 | 0.000 | 1 | " \
           "NO |" in md
    assert "| feed | 2 | 5 | 9 | 44.4% | 0.800 | 0 | yes |" in md
    assert "| inventory | 2 | 6 | 9 | 44.4% | 0.500 | 1 | NO |" in md
    assert "**VERDICT: FAIL** — i2 unconverged 1 > 0." in md
    assert "- **i2** (inventory): 1 unconverged lookup(s)." in md
    assert "l3-portfolio/virtual-scroll-miss/v1" in md
    assert "## Laws" in md and "--fail-on-miss-rate" in md
    assert "sveltejs/svelte/issues/4096" in md  # citations present
