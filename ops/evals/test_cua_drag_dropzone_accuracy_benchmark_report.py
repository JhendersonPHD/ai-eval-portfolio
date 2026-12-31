"""Pins for the W285 drag-and-drop dropzone accuracy benchmark CLI.

One law per test, fixture math hand-verified BEFORE pinning:
  fixture: 4 records, 2 zones (inbox, archive); offset = max(|dx|,|dy|)
  (Chebyshev).
  inbox (d1,d2): 5 drags, offset sum 25+2=27 -> mean 5.400px; snaps
    4/5 = 0.800 -> WITHIN budget (5.4 <= 12.0, 0.8 >= 0.75).
  archive (d3,d4): 5 drags, offset sum 70+22=92 -> mean 18.400px > 12.0
    FAIL; snaps 2/5 = 0.400 < 0.75 FAIL.
  overall: 10 drags, offset sum 119 -> mean 11.900px; snaps 6/10 =
    0.600.
  VERDICT FAIL -> rc 3, reasons alphabetical by zone.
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
    "cua_drag_dropzone_accuracy_benchmark_report.py"
FIXTURE = ROOT / "ops" / "evals" / \
    "cua_drag_dropzone_accuracy_benchmark_example.jsonl"

# PASS fixture: mean offset 12.0 (boundary) AND snap rate 3/4 = 0.75
# (boundary) -> both land in the PASSING side -> rc 0.
PASS_FIXTURE = [json.dumps(
    {"record_id": "p1", "source": "card-x", "target": "inbox",
     "drags": [{"dx": 12, "dy": 0, "snap": True},
               {"dx": 12, "dy": 0, "snap": True},
               {"dx": 12, "dy": 0, "snap": True},
               {"dx": 12, "dy": 0, "snap": False}]})]


def _load():
    spec = importlib.util.spec_from_file_location("ddab", CLI)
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


# 2. FIXTURE MATH — hand-computed per-zone census, overall rates, FAIL
#    verdict with both reasons.
def test_fixture_math():
    mod = _load()
    cen = mod.build_cen(mod.load_records(FIXTURE))
    pz = cen["per_zone"]
    assert pz["inbox"]["drags"] == 5
    assert pz["inbox"]["offset_sum"] == 27
    assert pz["inbox"]["mean_offset"] == 5.4
    assert pz["inbox"]["snaps"] == 4
    assert pz["inbox"]["snap_rate"] == 0.8
    assert pz["inbox"]["within_budget"] is True
    assert pz["archive"]["offset_sum"] == 92
    assert pz["archive"]["mean_offset"] == 18.4
    assert pz["archive"]["snaps"] == 2
    assert pz["archive"]["snap_rate"] == 0.4
    assert pz["archive"]["within_budget"] is False
    ov = cen["overall"]
    assert ov["drags"] == 10
    assert ov["mean_offset"] == 11.9
    assert ov["snap_rate"] == 0.6
    assert cen["n_records"] == 4
    assert cen["zones"] == ["archive", "inbox"]
    assert cen["verdict"] == "FAIL"
    assert cen["reasons"] == ["archive mean offset 18.4 > 12.0",
                              "archive snap rate 0.4 < 0.75"]


# 3. ORDER — zones alphabetical, records by (target, source, id), line
#    order irrelevant (reversed input -> identical census and MD).
def test_order_line_shuffle(tmp_path):
    mod = _load()
    cen = mod.build_cen(mod.load_records(FIXTURE))
    assert [r["record_id"] for r in cen["records"]] == \
        ["d3", "d4", "d1", "d2"]  # archive < inbox, then by source
    lines = FIXTURE.read_text(encoding="utf-8").splitlines()
    rev = _write(tmp_path, "reversed.jsonl", list(reversed(lines)))
    cen_rev = mod.build_cen(mod.load_records(rev))
    src = FIXTURE.resolve()
    assert mod.render_md("T", src, cen) == mod.render_md("T", src, cen_rev)


# 4. OFFSET — Chebyshev max(|dx|,|dy|); negatives count by magnitude;
#    per-record means; zeros stay in the denominator.
def test_offset_law():
    mod = _load()
    recs = {r["record_id"]: r for r in
            mod.build_cen(mod.load_records(FIXTURE))["records"]}
    assert recs["d1"]["mean_offset"] == 8.333      # 25/3
    assert recs["d2"]["mean_offset"] == 1.0        # 2/2
    assert recs["d3"]["mean_offset"] == 23.333     # 70/3
    assert recs["d4"]["mean_offset"] == 11.0       # 22/2
    cen = mod.build_cen([{"record_id": "n1", "source": "card-n",
                          "target": "inbox",
                          "drags": [{"dx": -7, "dy": 3, "snap": True}]}])
    assert cen["records"][0]["offset_sum"] == 7    # max(7,3)
    assert cen["records"][0]["mean_offset"] == 7.0


# 5. SNAP — per-zone snap counts and rates.
def test_snap_law():
    mod = _load()
    pz = mod.build_cen(mod.load_records(FIXTURE))["per_zone"]
    assert pz["inbox"]["snaps"] == 4 and pz["inbox"]["drags"] == 5
    assert pz["archive"]["snaps"] == 2
    assert pz["archive"]["snap_rate"] == 0.4


# 6. BUDGET BOUNDARY — mean offset exactly 12.0px and snap rate exactly
#    0.75 both land in the PASSING side; PASS fixture -> rc 0.
def test_budget_boundary_pass(tmp_path):
    mod = _load()
    f = _write(tmp_path, "boundary.jsonl", PASS_FIXTURE)
    cen = mod.build_cen(mod.load_records(f))
    assert cen["per_zone"]["inbox"]["mean_offset"] == 12.0
    assert cen["per_zone"]["inbox"]["snap_rate"] == 0.75
    assert cen["per_zone"]["inbox"]["within_budget"] is True
    assert cen["verdict"] == "PASS" and cen["reasons"] == []
    out = tmp_path / "boundary.md"
    pf = _write(tmp_path, "pass.jsonl", PASS_FIXTURE)
    assert run_cli(out, inp=pf).returncode == 0


# 7. GATE — --fail-on-snap-rate N -> rc 4 when ANY zone < N;
#    N <= worst does not fire; N < 0 -> rc 3.
def test_gate_rc4_nonfire_and_negative():
    fire = run_cli(Path("/dev/null"),
                   extra=["--fail-on-snap-rate", "0.75"])
    assert fire.returncode == 4
    assert "rc 4" in fire.stderr and "archive" in fire.stderr
    keep = run_cli(Path("/dev/null"),
                   extra=["--fail-on-snap-rate", "0.4"])
    assert keep.returncode == 3  # non-firing gate -> verdict rc
    neg = run_cli(Path("/dev/null"),
                  extra=["--fail-on-snap-rate", "-1"])
    assert neg.returncode == 3
    assert "gate N < 0" in neg.stderr


# 8. GATE PRECEDENCE — rc 4 outranks a PASS verdict.
def test_gate_precedence_over_pass(tmp_path):
    pf = _write(tmp_path, "pass.jsonl", PASS_FIXTURE)
    r = run_cli(tmp_path / "pass.md", inp=pf,
                extra=["--fail-on-snap-rate", "0.9"])
    assert r.returncode == 4  # 0.75 < 0.9 fires despite PASS


# 9. VALIDATION — each malformed record family exits rc 3.
def test_validation_rc3s(tmp_path):
    good = json.dumps({"record_id": "v1", "source": "card-a",
                       "target": "inbox",
                       "drags": [{"dx": 0, "dy": 0, "snap": True}]})
    def rec(**kw):
        base = {"record_id": "v1", "source": "card-a",
                "target": "inbox",
                "drags": [{"dx": 0, "dy": 0, "snap": True}]}
        base.update(kw)
        return json.dumps(base)
    cases = {
        "dup_id": good + "\n" + good,
        "missing_source": json.dumps({"record_id": "v2",
                                      "target": "inbox",
                                      "drags": [{"dx": 0, "dy": 0,
                                                 "snap": True}]}),
        "target_nonstr": rec(target=7),
        "empty_drags": rec(drags=[]),
        "float_dx": rec(drags=[{"dx": 1.5, "dy": 0, "snap": True}]),
        "bool_dx": rec(drags=[{"dx": True, "dy": 0, "snap": True}]),
        "snap_nonbool": rec(drags=[{"dx": 0, "dy": 0, "snap": 1}]),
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
    assert data["schema"] == "l3-portfolio/drag-dropzone-accuracy/v1"
    assert data["md_sha256"] == \
        hashlib.sha256(out.read_bytes()).hexdigest()
    assert data["verdict"] == "FAIL"
    assert data["n_records"] == 4
    assert data["zones"] == ["archive", "inbox"]
    assert data["per_zone"]["archive"]["mean_offset"] == 18.4


# 11. ZERO-HTTP — the MD carries no URL scheme anywhere.
def test_zero_http(tmp_path):
    out = tmp_path / "z.md"
    run_cli(out)
    md = out.read_text(encoding="utf-8")
    assert "://" not in md
    assert "react-dropzone" in md  # citations still present


# 12. MD CONTENT — hand-verified census rows, record rows, summary,
#     verdict, over-budget detail, laws, and provenance.
def test_md_content_pins(tmp_path):
    out = tmp_path / "c.md"
    run_cli(out)
    md = out.read_text(encoding="utf-8")
    assert ("4 records across 2 zones (10 drags); overall mean offset "
            "11.900px, snap rate 60.0%") in md
    assert "| archive | 2 | 5 | 18.400 | 40.0% | NO |" in md
    assert "| inbox | 2 | 5 | 5.400 | 80.0% | yes |" in md
    assert "| d1 | card-a | inbox | 3 | 8.333 | 2 |" in md
    assert "| d4 | card-d | archive | 2 | 11.000 | 1 |" in md
    assert ("**VERDICT: FAIL** — archive mean offset 18.4 > 12.0; "
            "archive snap rate 0.4 < 0.75.") in md
    assert ("- **archive**: mean offset 18.400px vs max 12.000px; "
            "snap rate 40.0% vs min 75.0% (2/5 drags).") in md
    assert "## Laws" in md
    assert "cua_drag_dropzone_accuracy_benchmark_example.jsonl" in md
    assert "l3-portfolio/drag-dropzone-accuracy/v1" in md