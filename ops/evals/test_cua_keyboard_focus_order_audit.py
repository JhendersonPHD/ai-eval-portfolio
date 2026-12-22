"""Pins for the W288 CUA keyboard focus-order audit CLI.

Laws pinned (see the CLI docstring for the full list):
  FIXTURE    hand-computed census on the committed fixture (SHUFFLED
             input order): c1 checkout extras-only FAIL; f1 forms
             boundary-within (1 skip / 4 expected = 0.25); f2 forms
             FAIL (skip rate 0.5 + 1 extra); pages checkout
             0.0% / forms 37.5%; overall 10 events, 11 expected,
             3 skips = 0.273, extras 2; FAIL rc 3 with 3 reasons.
  ORDER      records by (page_id, record_id); reversed input lines ->
             identical census and MD body.
  MATCH/SKIP first-remaining-occurrence pointer walk; skip = expected
             controls jumped over.
  EXTRA      revisit behind the pointer and off-sequence focus both
             count.
  BUDGET     skip_rate exactly 0.25 passes; clean fixture -> rc 0.
  GATE       --fail-on-skip-rate N fires rc 4 when ANY record > N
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
CLI = ROOT / "ops" / "evals" / "cua_keyboard_focus_order_audit.py"
FIXTURE = ROOT / "ops" / "evals" / \
    "cua_keyboard_focus_order_example.jsonl"

# PASS fixture: 5 expected controls, one skip-forward (rate 0.2),
# zero extras -> within -> rc 0.
_PASS_LKS = [
    {"key": "Tab", "focus": "a"},
    {"key": "Tab", "focus": "c"},
    {"key": "Tab", "focus": "d"},
    {"key": "Tab", "focus": "e"},
]
PASS_FIXTURE = [json.dumps({
    "record_id": "p1", "page_id": "pl",
    "expected_focus": ["a", "b", "c", "d", "e"],
    "events": _PASS_LKS})]


def _load():
    spec = importlib.util.spec_from_file_location("kfo", CLI)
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


# 2. FIXTURE MATH — hand-computed per-record census, per-page census,
#    overall rates, FAIL verdict with 3 sorted reasons.
def test_fixture_math():
    mod = _load()
    cen = mod.build_cen(mod.load_records(FIXTURE))
    assert [(r["page_id"], r["record_id"]) for r in cen["records"]] == [
        ("checkout", "c1"), ("forms", "f1"), ("forms", "f2")]
    by = {r["record_id"]: r for r in cen["records"]}
    assert by["c1"] == {"record_id": "c1", "page_id": "checkout",
                        "expected_controls": 3, "events": 4,
                        "matches": 3, "skips": 0, "skip_rate": 0.0,
                        "extras": 1, "within_budget": False}
    assert by["f1"] == {"record_id": "f1", "page_id": "forms",
                        "expected_controls": 4, "events": 3,
                        "matches": 3, "skips": 1, "skip_rate": 0.25,
                        "extras": 0, "within_budget": True}
    assert by["f2"] == {"record_id": "f2", "page_id": "forms",
                        "expected_controls": 4, "events": 3,
                        "matches": 2, "skips": 2, "skip_rate": 0.5,
                        "extras": 1, "within_budget": False}
    co = cen["per_page"]["checkout"]
    assert co["records"] == 1 and co["events"] == 4
    assert co["expected_controls"] == 3 and co["matches"] == 3
    assert co["skips"] == 0 and co["skip_rate"] == 0.0
    assert co["extras"] == 1 and co["all_within"] is False
    fo = cen["per_page"]["forms"]
    assert fo["records"] == 2 and fo["events"] == 6
    assert fo["expected_controls"] == 8 and fo["matches"] == 5
    assert fo["skips"] == 3 and fo["skip_rate"] == 0.375
    assert fo["extras"] == 1
    assert fo["records_within"] == 1 and fo["all_within"] is False
    ov = cen["overall"]
    assert ov == {"events": 10, "expected_controls": 11, "matches": 8,
                  "skips": 3, "skip_rate": 0.273, "extras": 2}
    assert cen["verdict"] == "FAIL"
    assert cen["reasons"] == ["c1 extras 1 > 0",
                              "f2 skip rate 0.5 > 0.25",
                              "f2 extras 1 > 0"]


# 3. ORDER — records by (page_id, record_id); reversed input lines ->
#    identical census and MD body (fixture itself ships shuffled).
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
    assert cen["per_page"] == cen_r["per_page"]
    body_a = [ln for ln in mod.render_md("T", src, cen).splitlines()
              if not ln.startswith("_Generated")]
    body_b = [ln for ln in mod.render_md("T", src_r, cen_r).splitlines()
              if not ln.startswith("_Generated")]
    assert body_a == body_b


# 4. MATCH/SKIP — pointer walk: a match at index j > pointer skips
#    exactly expected[pointer..j-1]; first-remaining-occurrence wins
#    with duplicate expected lists.
def test_match_skip_law():
    mod = _load()
    recs = [{"record_id": "s1", "page_id": "L",
             "expected_focus": ["x", "x", "y"],
             "events": [{"key": "Tab", "focus": "y"}]}]
    cen = mod.build_cen(recs)
    r = cen["records"][0]
    assert r["matches"] == 1 and r["skips"] == 2
    assert r["skip_rate"] == round(2 / 3, 3)  # 0.667
    # duplicate expected: first focus matches the FIRST occurrence.
    recs2 = [{"record_id": "s2", "page_id": "L",
              "expected_focus": ["x", "x", "y"],
              "events": [{"key": "Tab", "focus": "x"},
                         {"key": "Tab", "focus": "x"},
                         {"key": "Tab", "focus": "y"}]}]
    r2 = mod.build_cen(recs2)["records"][0]
    assert r2["matches"] == 3 and r2["skips"] == 0
    assert r2["extras"] == 0 and r2["within_budget"] is True


# 5. EXTRA — revisit behind the pointer and off-sequence focus both
#    count as extras.
def test_extra_law():
    mod = _load()
    recs = [{"record_id": "e1", "page_id": "L",
             "expected_focus": ["a", "b"],
             "events": [{"key": "Tab", "focus": "a"},
                        {"key": "Tab", "focus": "ghost"},
                        {"key": "Shift+Tab", "focus": "a"},
                        {"key": "Tab", "focus": "b"}]}]
    cen = mod.build_cen(recs)
    r = cen["records"][0]
    assert r["matches"] == 2 and r["extras"] == 2
    assert r["skips"] == 0 and r["skip_rate"] == 0.0
    assert r["within_budget"] is False  # extras != 0 fails the budget


# 6. BUDGET BOUNDARY — skip_rate exactly 0.25 lands in the PASSING
#    side (f1 within); clean fixture -> rc 0.
def test_budget_boundary_pass(tmp_path):
    mod = _load()
    cen = mod.build_cen(mod.load_records(FIXTURE))
    by = {r["record_id"]: r for r in cen["records"]}
    assert by["f1"]["skip_rate"] == 0.25
    assert by["f1"]["within_budget"] is True
    pf = _write(tmp_path, "pass.jsonl", PASS_FIXTURE)
    out = tmp_path / "p.md"
    r = run_cli(out, inp=pf)
    assert r.returncode == 0
    assert "VERDICT: PASS" in out.read_text(encoding="utf-8")


# 7. GATE — --fail-on-skip-rate N fires rc 4 when ANY record > N
#    (strictly); N == worst does NOT fire; N < 0 -> rc 3.
def test_gate_rc4_nonfire_and_negative():
    fire = run_cli(Path("/dev/null"), ["--fail-on-skip-rate", "0.4"])
    assert fire.returncode == 4
    assert "f2=0.5" in fire.stderr and "f1=0.25" not in fire.stderr
    nofire = run_cli(Path("/dev/null"), ["--fail-on-skip-rate", "0.5"])
    assert nofire.returncode == 3  # 0.5 > 0.5 false -> verdict rc
    neg = run_cli(Path("/dev/null"), ["--fail-on-skip-rate", "-1"])
    assert neg.returncode == 3 and "gate N < 0" in neg.stderr


# 8. GATE PRECEDENCE — rc 4 outranks a PASS verdict.
def test_gate_precedence_over_pass(tmp_path):
    pf = _write(tmp_path, "pass.jsonl", PASS_FIXTURE)
    out = tmp_path / "g.md"
    r = run_cli(out, ["--fail-on-skip-rate", "0.15"], inp=pf)
    assert r.returncode == 4  # 0.2 > 0.15 fires despite PASS


# 9. VALIDATION — each malformed record family exits rc 3.
def test_validation_rc3s(tmp_path):
    mod = _load()

    def rec(**over):
        base = {"record_id": "v1", "page_id": "L",
                "expected_focus": ["a", "b"],
                "events": [{"key": "Tab", "focus": "a"}]}
        base.update(over)
        return base

    cases = {
        "dup-record": [rec(), rec()],
        "blank-record": [rec(record_id="  ")],
        "blank-page": [rec(page_id="")],
        "empty-expected": [rec(expected_focus=[])],
        "expected-nonstr": [rec(expected_focus=["a", 2])],
        "empty-events": [rec(events=[])],
        "bad-key": [rec(events=[{"key": "Enter", "focus": "a"}])],
        "focus-nonstr": [rec(events=[{"key": "Tab", "focus": 7}])],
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


# 10. ENVELOPE — --json binds md_sha256 to the rendered MD bytes and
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
    assert data["schema"] == "l3-portfolio/keyboard-focus-order/v1"
    assert data["n_records"] == 3 and data["verdict"] == "FAIL"
    assert data["pages"] == ["checkout", "forms"]
    assert data["per_page"]["forms"]["skip_rate"] == 0.375
    assert data["overall"]["extras"] == 2


# 11. ZERO-HTTP + MD CONTENT — no "://" in the MD; hand-verified census
#     rows, over-budget detail, verdict, laws, and provenance.
def test_zero_http_and_md_content(tmp_path):
    out = tmp_path / "c.md"
    r = run_cli(out)
    assert r.returncode == 3
    md = out.read_text(encoding="utf-8")
    assert "://" not in md
    assert "| c1 | checkout | 3 | 4 | 3 | 0 | 0.0% | 1 | NO |" in md
    assert "| f1 | forms | 4 | 3 | 3 | 1 | 25.0% | 0 | yes |" in md
    assert "| f2 | forms | 4 | 3 | 2 | 2 | 50.0% | 1 | NO |" in md
    assert "| checkout | 1 | 4 | 3 | 3 | 0 | 0.0% | 1 | NO |" in md
    assert "| forms | 2 | 6 | 8 | 5 | 3 | 37.5% | 1 | NO |" in md
    assert "**VERDICT: FAIL** — c1 extras 1 > 0; f2 skip rate " \
           "0.5 > 0.25; f2 extras 1 > 0." in md
    assert "- **c1** (checkout): 1 extra focus landings." in md
    assert "- **f2** (forms): skip rate 50.0% vs max 25.0%; " \
           "1 extra focus landings." in md
    assert "l3-portfolio/keyboard-focus-order/v1" in md
    assert "## Laws" in md and "--fail-on-skip-rate" in md
    assert "WCAG 2.4.3" in md  # citations present


# 12. KEYS — both Tab and Shift+Tab are valid trajectory keys and are
#     pure metadata: they never change match/skip/extra math.
def test_key_metadata_law():
    mod = _load()
    with_tabs = [{"record_id": "k1", "page_id": "L",
                  "expected_focus": ["a", "b"],
                  "events": [{"key": "Tab", "focus": "a"},
                             {"key": "Shift+Tab", "focus": "b"}]}]
    with_shift = [{"record_id": "k1", "page_id": "L",
                   "expected_focus": ["a", "b"],
                   "events": [{"key": "Shift+Tab", "focus": "a"},
                              {"key": "Tab", "focus": "b"}]}]
    r1 = mod.build_cen(with_tabs)["records"][0]
    r2 = mod.build_cen(with_shift)["records"][0]
    assert r1 == r2
    assert r1["matches"] == 2 and r1["skips"] == 0
    assert r1["extras"] == 0 and r1["within_budget"] is True
