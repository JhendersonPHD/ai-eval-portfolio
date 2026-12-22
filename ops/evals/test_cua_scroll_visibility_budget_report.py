"""Pins for the W283 scroll-to-target visibility budget report CLI.

One law per test, fixture math hand-verified BEFORE pinning:
  fixture: 6 records, 2 sizes.
  desktop r1-r3: 7 scroll events (2 overshoot: 250px, 100px), rate
    2/7=0.286, mean 350/7=50.000px; 6 clicks, 1 off-screen = 0.167
    -> WITHIN budget (50.0 <= 120.0, 0.167 <= 0.25).
  mobile r4-r6: 6 scroll events (3 overshoot: 300, 300, 150), rate
    0.500, mean 750/6=125.000px; 6 clicks, 3 off-screen = 0.500
    -> OVER both budgets.
  overall: 13 scroll events, 5 overshoot = 0.385, mean 1100/13 =
    84.615px; 12 clicks, 4 off-screen = 0.333.
  VERDICT FAIL (mobile over budget on both laws) -> rc 3.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "ops" / "evals" / "cua_scroll_visibility_budget_report.py"
FIXTURE = ROOT / "ops" / "evals" / \
    "cua_scroll_visibility_budget_example.jsonl"

# PASS fixture: single desktop record, offscreen exactly at the 0.25
# boundary (1/4) and mean overshoot 0.0 <= 120.0 -> PASS rc 0.
PASS_FIXTURE = [json.dumps(
    {"record_id": "p1", "size": "desktop",
     "scrolls": [{"overshoot_px": 0}, {"overshoot_px": 0}],
     "clicks": [{"offscreen": True}, {"offscreen": False},
                {"offscreen": False}, {"offscreen": False}]})]


def _load():
    spec = importlib.util.spec_from_file_location("svbr", CLI)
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


# 2. FIXTURE MATH — hand-computed per-size census, overall rates, FAIL
#    verdict with both mobile reasons.
def test_fixture_math():
    mod = _load()
    cen = mod.build_cen(mod.load_records(FIXTURE))
    ps = cen["per_size"]
    assert ps["desktop"]["records"] == 3
    assert ps["desktop"]["scroll_events"] == 7
    assert ps["desktop"]["overshoot_events"] == 2
    assert ps["desktop"]["overshoot_rate"] == 0.286
    assert ps["desktop"]["mean_overshoot_px"] == 50.0
    assert ps["desktop"]["clicks"] == 6
    assert ps["desktop"]["offscreen_clicks"] == 1
    assert ps["desktop"]["offscreen_rate"] == 0.167
    assert ps["desktop"]["within_budget"] is True
    assert ps["mobile"]["scroll_events"] == 6
    assert ps["mobile"]["overshoot_events"] == 3
    assert ps["mobile"]["overshoot_rate"] == 0.5
    assert ps["mobile"]["mean_overshoot_px"] == 125.0
    assert ps["mobile"]["offscreen_rate"] == 0.5
    assert ps["mobile"]["within_budget"] is False
    ov = cen["overall"]
    assert ov["scroll_events"] == 13 and ov["clicks"] == 12
    assert ov["overshoot_events"] == 5
    assert ov["overshoot_rate"] == 0.385
    assert ov["mean_overshoot_px"] == 84.615
    assert ov["offscreen_rate"] == 0.333
    assert cen["n_records"] == 6
    assert cen["verdict"] == "FAIL"
    assert cen["reasons"] == ["mobile mean overshoot 125.0 > 120.0",
                              "mobile offscreen 0.5 > 0.25"]


# 3. ORDER — sizes alphabetical, records sorted by id, line order
#    irrelevant (reversed input -> identical census and MD).
def test_order_line_shuffle(tmp_path):
    mod = _load()
    cen = mod.build_cen(mod.load_records(FIXTURE))
    assert cen["sizes"] == ["desktop", "mobile"]
    assert [r["record_id"] for r in cen["records"]] == \
        ["r1", "r2", "r3", "r4", "r5", "r6"]
    lines = FIXTURE.read_text(encoding="utf-8").splitlines()
    rev = _write(tmp_path, "reversed.jsonl", list(reversed(lines)))
    cen_rev = mod.build_cen(mod.load_records(rev))
    src = FIXTURE.resolve()
    assert mod.render_md("T", src, cen) == mod.render_md("T", src, cen_rev)


# 4. OVERSHOOT — px > 0 counts as an overshoot event (px 0 never does);
#    per-record means; zeros stay in the mean denominator.
def test_overshoot_law():
    mod = _load()
    recs = {r["record_id"]: r for r in
            mod.build_cen(mod.load_records(FIXTURE))["records"]}
    assert recs["r1"]["overshoot_events"] == 1   # only the 250px
    assert recs["r1"]["mean_overshoot_px"] == 83.333  # 250/3
    assert recs["r2"]["overshoot_events"] == 1
    assert recs["r2"]["mean_overshoot_px"] == 50.0    # 100/2
    assert recs["r3"]["overshoot_events"] == 0
    assert recs["r3"]["mean_overshoot_px"] == 0.0
    assert recs["r4"]["mean_overshoot_px"] == 300.0   # 600/2
    assert recs["r5"]["mean_overshoot_px"] == 75.0    # 150/2
    assert recs["r6"]["mean_overshoot_px"] == 0.0


# 5. OFFSCREEN — per-size off-screen click counts and rates.
def test_offscreen_law():
    mod = _load()
    ps = mod.build_cen(mod.load_records(FIXTURE))["per_size"]
    assert ps["desktop"]["offscreen_clicks"] == 1
    assert ps["desktop"]["clicks"] == 6
    assert ps["mobile"]["offscreen_clicks"] == 3
    assert ps["mobile"]["clicks"] == 6


# 6. BUDGET BOUNDARY — mean exactly 120.0px and offscreen exactly 0.25
#    both land in the PASSING side; PASS fixture -> rc 0.
def test_budget_boundary_pass(tmp_path):
    mod = _load()
    f = _write(tmp_path, "boundary.jsonl", [json.dumps(
        {"record_id": "b1", "size": "small",
         "scrolls": [{"overshoot_px": 120}, {"overshoot_px": 120}],
         "clicks": [{"offscreen": True}, {"offscreen": False},
                    {"offscreen": False}, {"offscreen": False}]})])
    cen = mod.build_cen(mod.load_records(f))
    assert cen["per_size"]["small"]["mean_overshoot_px"] == 120.0
    assert cen["per_size"]["small"]["offscreen_rate"] == 0.25
    assert cen["per_size"]["small"]["within_budget"] is True
    assert cen["verdict"] == "PASS" and cen["reasons"] == []
    out = tmp_path / "boundary.md"
    pf = _write(tmp_path, "pass.jsonl", PASS_FIXTURE)
    assert run_cli(out, inp=pf).returncode == 0


# 7. GATE — --fail-on-offscreen-rate N -> rc 4 when ANY size > N;
#    N >= worst does not fire; N < 0 -> rc 3.
def test_gate_rc4_nonfire_and_negative():
    fire = run_cli(Path("/dev/null"),
                   extra=["--fail-on-offscreen-rate", "0.25"])
    assert fire.returncode == 4
    assert "rc 4" in fire.stderr and "mobile" in fire.stderr
    keep = run_cli(Path("/dev/null"),
                   extra=["--fail-on-offscreen-rate", "0.5"])
    assert keep.returncode == 3  # non-firing gate -> verdict rc
    neg = run_cli(Path("/dev/null"),
                  extra=["--fail-on-offscreen-rate", "-1"])
    assert neg.returncode == 3
    assert "gate N < 0" in neg.stderr


# 8. GATE PRECEDENCE — rc 4 outranks a PASS verdict.
def test_gate_precedence_over_pass(tmp_path):
    pf = _write(tmp_path, "pass.jsonl", PASS_FIXTURE)
    r = run_cli(tmp_path / "pass.md", inp=pf,
                extra=["--fail-on-offscreen-rate", "0.1"])
    assert r.returncode == 4  # 0.25 > 0.1 fires despite PASS


# 9. VALIDATION — each malformed record family exits rc 3.
def test_validation_rc3s(tmp_path):
    good = json.dumps({"record_id": "v1", "size": "desktop",
                       "scrolls": [{"overshoot_px": 0}],
                       "clicks": [{"offscreen": False}]})
    def rec(**kw):
        base = {"record_id": "v1", "size": "desktop",
                "scrolls": [{"overshoot_px": 0}],
                "clicks": [{"offscreen": False}]}
        base.update(kw)
        return json.dumps(base)
    cases = {
        "dup_id": good + "\n" + good,
        "missing_size": json.dumps({"record_id": "v2",
                                    "scrolls": [{"overshoot_px": 0}],
                                    "clicks": [{"offscreen": False}]}),
        "size_nonstr": rec(size=7),
        "empty_scroll": rec(scrolls=[]),
        "empty_clicks": rec(clicks=[]),
        "float_px": rec(scrolls=[{"overshoot_px": 1.5}]),
        "neg_px": rec(scrolls=[{"overshoot_px": -10}]),
        "bool_px": rec(scrolls=[{"overshoot_px": True}]),
        "offscreen_nonbool": rec(clicks=[{"offscreen": 1}]),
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
    assert data["schema"] == "l3-portfolio/scroll-visibility-budget/v1"
    assert data["md_sha256"] == \
        hashlib.sha256(out.read_bytes()).hexdigest()
    assert data["verdict"] == "FAIL"
    assert data["n_records"] == 6
    assert data["sizes"] == ["desktop", "mobile"]
    assert data["per_size"]["mobile"]["mean_overshoot_px"] == 125.0


# 11. ZERO-HTTP — the MD carries no URL scheme anywhere.
def test_zero_http(tmp_path):
    out = tmp_path / "z.md"
    run_cli(out)
    md = out.read_text(encoding="utf-8")
    assert "://" not in md
    assert "smashingmagazine.com" in md  # citations still present


# 12. MD CONTENT — hand-verified census rows, record rows, summary,
#     verdict, over-budget detail, laws, and provenance.
def test_md_content_pins(tmp_path):
    out = tmp_path / "c.md"
    run_cli(out)
    md = out.read_text(encoding="utf-8")
    assert ("6 records across 2 sizes (13 scroll events, 12 clicks); "
            "overall overshoot rate 38.5%, mean overshoot 84.615px, "
            "off-screen click rate 33.3%") in md
    assert "| desktop | 3 | 7 | 28.6% | 50.000 | 16.7% | yes |" in md
    assert "| mobile | 3 | 6 | 50.0% | 125.000 | 50.0% | NO |" in md
    assert "| r1 | desktop | 3 | 1 | 83.333 | 2 | 0 |" in md
    assert "| r4 | mobile | 2 | 2 | 300.000 | 2 | 2 |" in md
    assert ("**VERDICT: FAIL** — mobile mean overshoot 125.0 > 120.0; "
            "mobile offscreen 0.5 > 0.25.") in md
    assert ("- **mobile**: mean overshoot 125.000px vs budget 120px; "
            "off-screen rate 50.0% vs max 25% (3/6 clicks).") in md
    assert "## Laws" in md
    assert "cua_scroll_visibility_budget_example.jsonl" in md
    assert "l3-portfolio/scroll-visibility-budget/v1" in md