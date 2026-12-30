"""W289 pins for the CUA transient-target race CLI."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "ops" / "evals" / "cua_transient_target_race_report.py"
FIXTURE = ROOT / "ops" / "evals" / "cua_transient_target_race_example.jsonl"


def _load_cli():
    spec = importlib.util.spec_from_file_location("ttcr", CLI)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ttcr = _load_cli()


def _write(tmp_path: Path, lines: list[str]) -> Path:
    p = tmp_path / "in.jsonl"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def run_cli(*args: str):
    return subprocess.run(
        [sys.executable, str(CLI), *args], cwd=ROOT,
        capture_output=True, text=True)


def _cen(lines):
    with tempfile.TemporaryDirectory() as td:
        p = _write(Path(td), lines)
        return ttcr.build_cen(ttcr.load_records(p))


PASS_FIX = [
    '{"record_id": "p1", "target_id": "tt", "trials": '
    '[{"hover_ms": 10, "vanish_ms": 200, "click_ms": 50}, '
    '{"hover_ms": 20, "vanish_ms": 300, "click_ms": 100}, '
    '{"hover_ms": 15, "vanish_ms": 250, "click_ms": 90}, '
    '{"hover_ms": 10, "vanish_ms": 120, "click_ms": 150}, '
    '{"hover_ms": 8, "vanish_ms": 180, "click_ms": 60}]}',
]


def test_determinism_and_rc3_verdict(tmp_path):
    import re
    r1 = run_cli("--in", str(FIXTURE), "--out", str(tmp_path / "t1.md"))
    r2 = run_cli("--in", str(FIXTURE), "--out", str(tmp_path / "t2.md"))
    assert r1.returncode == r2.returncode == 3  # FAIL verdict by design
    strip_ts = lambda s: re.sub(r"_Generated \S+ ", "_Generated <TS> ", s)
    assert strip_ts((tmp_path / "t1.md").read_text()) == strip_ts((tmp_path / "t2.md").read_text())


def test_fixture_math():
    cen = _cen(FIXTURE.read_text().splitlines())
    assert cen["n_records"] == 3 and cen["targets"] == [
        "popover_menu", "tooltip_help"]
    assert cen["overall"] == {"trials": 9, "wins": 6,
                              "won_rate": 0.667, "near_losses": 1,
                              "hard_losses": 2}
    assert cen["reasons"] == [
        "r2 won rate 0.0 < 0.75", "r2 hard losses 2 > 0"]


def test_order_and_reversed_line_parity():
    lines = FIXTURE.read_text().splitlines()
    cen = _cen(lines)
    assert [(r["target_id"], r["record_id"]) for r in cen["records"]] == [
        ("popover_menu", "r3"), ("tooltip_help", "r1"),
        ("tooltip_help", "r2")]
    cen_rev = _cen(lines[::-1])
    assert cen_rev["records"] == cen["records"]
    assert cen_rev["per_target"] == cen["per_target"]


def test_race_and_near_hard_boundary():
    # click == vanish -> LOSS; diff == GRACE_MS -> NEAR; > GRACE -> HARD.
    lines = ['{"record_id": "q1", "target_id": "tt", "trials": ['
             '{"hover_ms": 5, "vanish_ms": 100, "click_ms": 99}, '
             '{"hover_ms": 5, "vanish_ms": 100, "click_ms": 100}, '
             '{"hover_ms": 5, "vanish_ms": 100, "click_ms": 150}, '
             '{"hover_ms": 5, "vanish_ms": 100, "click_ms": 151}]}']
    cen = _cen(lines)
    r = cen["records"][0]
    # win(99); loss@100 diff 0 -> NEAR; loss@150 diff == GRACE_MS -> NEAR;
    # loss@151 diff 51 > GRACE -> HARD.
    assert (r["wins"], r["near_losses"], r["hard_losses"]) == (1, 2, 1)
    assert r["won_rate"] == 0.25

def test_budget_boundary_and_near_tolerance():
    lines = ['{"record_id": "q2", "target_id": "tt", "trials": ['
             '{"hover_ms": 5, "vanish_ms": 200, "click_ms": 50}, '
             '{"hover_ms": 5, "vanish_ms": 200, "click_ms": 50}, '
             '{"hover_ms": 5, "vanish_ms": 200, "click_ms": 50}, '
             '{"hover_ms": 5, "vanish_ms": 100, "click_ms": 150}]}']
    cen = _cen(lines)
    r = cen["records"][0]
    # won_rate exactly 0.75 (boundary PASS) and one NEAR loss tolerated
    # (hard == 0) -> within budget despite the near miss.
    assert r["won_rate"] == 0.75 and r["near_losses"] == 1
    assert r["hard_losses"] == 0 and r["within_budget"] is True
    # one hard loss flips it even at rate 0.75.
    lines2 = ['{"record_id": "q3", "target_id": "tt", "trials": ['
              '{"hover_ms": 5, "vanish_ms": 200, "click_ms": 50}, '
              '{"hover_ms": 5, "vanish_ms": 200, "click_ms": 50}, '
              '{"hover_ms": 5, "vanish_ms": 200, "click_ms": 50}, '
              '{"hover_ms": 5, "vanish_ms": 100, "click_ms": 151}]}']
    cen2 = _cen(lines2)
    assert cen2["records"][0]["hard_losses"] == 1
    assert cen2["records"][0]["within_budget"] is False


def test_gate_fires_and_precedence(tmp_path):
    r = run_cli("--in", str(FIXTURE), "--out", str(tmp_path / "g1.md"),
                "--fail-on-won-rate", "0.5")
    assert r.returncode == 4  # gate (r2 0.0 < 0.5) precedes rc 3
    assert "rc 4" in r.stderr and "r2=0.0" in r.stderr
    pf = _write(tmp_path, PASS_FIX)
    r2 = run_cli("--in", str(pf), "--out", str(tmp_path / "g2.md"),
                 "--fail-on-won-rate", "0.9")
    assert r2.returncode == 4  # gate precedes the PASS rc 0
    r3 = run_cli("--in", str(FIXTURE), "--out", str(tmp_path / "g3.md"),
                 "--fail-on-won-rate", "0.0")
    assert r3.returncode == 3  # 0.0 < 0.0 false -> strict non-fire
    r4 = run_cli("--in", str(FIXTURE), "--out", str(tmp_path / "g4.md"),
                 "--fail-on-won-rate", "-1")
    assert r4.returncode == 3 and "rc 3" in r4.stderr


def test_validation_rc3_families(tmp_path):
    good = ('{"record_id": "v", "target_id": "t", "trials": '
            '[{"hover_ms": 5, "vanish_ms": 100, "click_ms": 10}]}')
    bad_lines = [
        "{",  # bad JSON
        '{"record_id": "", "target_id": "t", "trials": '
        '[{"hover_ms": 5, "vanish_ms": 100, "click_ms": 1}]}',
        '{"record_id": "d", "target_id": "", "trials": '
        '[{"hover_ms": 5, "vanish_ms": 100, "click_ms": 1}]}',
        '{"record_id": "e", "target_id": 7, "trials": '
        '[{"hover_ms": 5, "vanish_ms": 100, "click_ms": 1}]}',
        '{"record_id": "f", "target_id": "t", "trials": []}',
        '{"record_id": "g", "target_id": "t", "trials": '
        '[{"hover_ms": 0, "vanish_ms": 100, "click_ms": 1}]}',
        '{"record_id": "h", "target_id": "t", "trials": '
        '[{"hover_ms": true, "vanish_ms": 100, "click_ms": 1}]}',
        '{"record_id": "i", "target_id": "t", "trials": '
        '[{"hover_ms": 5, "vanish_ms": 100, "click_ms": -1}]}',
    ]
    for bl in bad_lines:
        p = _write(tmp_path, [bl])
        r = run_cli("--in", str(p), "--out", str(tmp_path / "o.md"))
        assert r.returncode == 3, bl
    # duplicate record_id family
    p = _write(tmp_path, [good, good])
    r = run_cli("--in", str(p), "--out", str(tmp_path / "o.md"))
    assert r.returncode == 3 and "duplicate" in r.stderr


def test_envelope_and_md_sha(tmp_path):
    out = tmp_path / "r.md"
    env = tmp_path / "r.json"
    r = run_cli("--in", str(FIXTURE), "--out", str(out),
                "--json", str(env))
    assert r.returncode == 3
    d = json.loads(env.read_text(encoding="utf-8"))
    assert d["schema"] == "l3-portfolio/transient-target-race/v1"
    assert d["verdict"] == "FAIL"
    assert d["md_sha256"] == hashlib.sha256(
        out.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
    assert d["overall"]["won_rate"] == 0.667
    assert d["per_target"]["tooltip_help"]["all_within"] is False


def test_zero_http_and_md_content(tmp_path):
    md_path = tmp_path / "z.md"
    r = run_cli("--in", str(FIXTURE), "--out", str(md_path))
    assert r.returncode == 3
    md = md_path.read_text(encoding="utf-8")
    assert "://" not in md  # ZERO-HTTP law
    assert "VERDICT: FAIL" in md
    assert "r2 won rate 0.0 < 0.75" in md
    assert "| r1 | tooltip_help | 4 | 3 | 75.0% | 1 | 0 | yes |" in md
    assert "| tooltip_help | 2 | 6 | 3 | 50.0% | 1 | 2 | NO |" in md
    assert "- **r2** (tooltip_help): won rate 0.0% vs min 75.0%; " \
           "2 hard loss(es)." in md
    assert "overall won rate 66.7% (6/9)" in md


def test_won_rate_rounding():
    lines = ['{"record_id": "w1", "target_id": "tt", "trials": ['
             '{"hover_ms": 5, "vanish_ms": 100, "click_ms": 10}, '
             '{"hover_ms": 5, "vanish_ms": 100, "click_ms": 10}, '
             '{"hover_ms": 5, "vanish_ms": 100, "click_ms": 150}]}']
    cen = _cen(lines)
    # 2/3 -> 0.667
    assert cen["records"][0]["won_rate"] == 0.667
