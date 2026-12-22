"""W331 — chapter-cue-audit P6 chapter budget law: 9 pins.

Laws under test (scripts/check_chapter_cue_audit.py, W331 wiring):
  B1 budget constant: CHAPTER_BUDGET_S == 90.0 (spec 90-second intro
     showcase law) and the CLI carries --chapter-budget defaulting to it.
  B2 exact overrun: an overlong cue reports kind chapter_budget_overrun
     with the EXACT seconds past the budget (95.5s cue -> 5.5s).
  B3 inclusive boundary: exactly 90.0s is CLEAN; past the tolerance the
     overrun is measured exactly (90.001s -> 0.001s).
  B4 flag override: --chapter-budget changes the law in BOTH single-file
     and sweep modes; a larger budget can clean an overrun file.
  B5 determinism: multiple overruns sort by (kind, cue, seconds); two
     runs on one file are byte-identical.
  B6 law independence: budget findings never replace or dedupe P1-P4
     findings (overlap + overrun coexist on one cue).
  B7 sweep propagation: per-file payloads carry budget findings and the
     totals count them; sweep rc = 2 with any overrun.
  B8 payload shape frozen: no new top-level or summary keys — the budget
     travels in the finding (kind/cue/seconds/detail), not the schema.
  B9 production regression: the 5 clean portfolio VTTs stay clean under
     the budget law (no false overruns on real content).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLI_PATH = HERE / "scripts" / "check_chapter_cue_audit.py"

_spec = importlib.util.spec_from_file_location(
    "check_chapter_cue_audit_w331", CLI_PATH)
cca = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cca)

def _vtt(spans: list[tuple[float, float]]) -> str:
    """WebVTT from (start, end) second pairs — no titles."""
    lines = ["WEBVTT", ""]
    for i, (s, e) in enumerate(spans):
        lines.append("%02d:%02d:%06.3f --> %02d:%02d:%06.3f"
                     % (int(s // 3600), int(s % 3600 // 60), s % 60,
                        int(e // 3600), int(e % 3600 // 60), e % 60))
        lines.append("cue %d" % i)
        lines.append("")
    return "\n".join(lines)


def _budget_findings(payload: dict) -> list[dict]:
    return [f for f in payload["findings"]
            if f["kind"] == "chapter_budget_overrun"]


# Pin 1 — B1 budget constant + CLI flag default.
def test_budget_constant_and_flag_default():
    assert cca.CHAPTER_BUDGET_S == 90.0
    # the flag exists and defaults to the constant: a 95.5s cue
    # overruns with the DEFAULT budget (no flag passed).
    p = cca.build_payload("x.vtt", _vtt([(0.0, 95.5)]))
    assert len(_budget_findings(p)) == 1


# Pin 2 — B2 exact overrun seconds.
def test_exact_overrun_seconds():
    p = cca.build_payload("x.vtt", _vtt([(0.0, 95.5)]))
    f = _budget_findings(p)[0]
    assert f["cue"] == 0
    assert f["seconds"] == 5.5
    assert "95.500s" in f["detail"] and "90.000s" in f["detail"]
    assert p["clean"] is False


# Pin 3 — B3 inclusive boundary (exactly 90.0s is clean).
def test_inclusive_boundary():
    clean = cca.build_payload("x.vtt", _vtt([(0.0, 90.0)]))
    assert clean["clean"] is True and _budget_findings(clean) == []
    over = cca.build_payload("x.vtt", _vtt([(0.0, 90.001)]))
    assert _budget_findings(over)[0]["seconds"] == 0.001


# Pin 4 — B4 flag override in single-file mode (main rc law too).
def test_flag_override_single_file(tmp_path):
    vtt = tmp_path / "long.vtt"
    vtt.write_text(_vtt([(0.0, 95.5)]), encoding="utf-8")
    md = tmp_path / "long.md"
    # generous budget -> clean -> rc 0
    assert cca.main([str(vtt), "--chapter-budget", "200",
                     "--md", str(md)]) == 0
    # tight budget -> 12s cue overruns by 2.0s -> rc 2
    vtt.write_text(_vtt([(0.0, 12.0)]), encoding="utf-8")
    payload = cca.build_payload(str(vtt), vtt.read_text(), budget=10.0)
    assert _budget_findings(payload)[0]["seconds"] == 2.0
    assert cca.main([str(vtt), "--chapter-budget", "10",
                     "--md", str(tmp_path / "t.md")]) == 2


# Pin 5 — B5 multiple overruns: sorted, exact, deterministic.
def test_multiple_overruns_sorted_deterministic():
    text = _vtt([(0.0, 95.0), (95.0, 200.0)])
    p1 = cca.build_payload("x.vtt", text)
    p2 = cca.build_payload("x.vtt", text)
    fs = _budget_findings(p1)
    assert [f["cue"] for f in fs] == [0, 1]
    assert [f["seconds"] for f in fs] == [5.0, 15.0]
    assert json.dumps(p1, sort_keys=True) == json.dumps(p2, sort_keys=True)


# Pin 6 — B6 law independence: overlap + overrun coexist.
def test_budget_does_not_replace_other_laws():
    # cue 0 overruns (100s) and cue 1 overlaps cue 0 AND overruns.
    text = _vtt([(0.0, 100.0), (50.0, 150.0)])
    p = cca.build_payload("x.vtt", text)
    kinds = {f["kind"] for f in p["findings"]}
    assert "cue_overlap" in kinds and "chapter_budget_overrun" in kinds
    assert _budget_findings(p)[0]["seconds"] == 10.0


# Pin 7 — B7 sweep propagation + rc law.
def test_sweep_carries_budget_findings(tmp_path):
    root = tmp_path / "sweep"
    (root / "clean").mkdir(parents=True)
    (root / "clean" / "a.vtt").write_text(_vtt([(0.0, 30.0)]),
                                          encoding="utf-8")
    (root / "b.vtt").write_text(_vtt([(0.0, 95.0)]), encoding="utf-8")
    md, js = root / "o.md", root / "o.json"
    rc = cca.main(["--root", str(root), "--md", str(md), "--json",
                   str(js)])
    assert rc == 2
    d = json.loads(js.read_text())
    assert d["n_files"] == 2 and d["n_clean"] == 1
    assert d["n_findings"] == 1
    b = next(f for f in d["files"] if f["source"].endswith("b.vtt"))
    overruns = [f for f in b["findings"]
                if f["kind"] == "chapter_budget_overrun"]
    assert overruns and overruns[0]["seconds"] == 5.0
    # flag override reaches sweep mode: everything clean -> rc 0
    rc2 = cca.main(["--root", str(root), "--chapter-budget", "200",
                    "--md", str(md), "--json", str(js)])
    assert rc2 == 0


# Pin 8 — B8 payload shape frozen (no new top-level/summary keys).
def test_payload_shape_frozen():
    p = cca.build_payload("x.vtt", _vtt([(0.0, 95.0)]))
    assert set(p.keys()) == {"schema", "source", "clean", "findings",
                             "summary", "cues"}
    assert set(p["summary"].keys()) == {
        "cue_count", "span_s", "covered_s", "coverage_pct",
        "total_gap_s", "duration_min_s", "duration_max_s",
        "duration_mean_s", "overlap_total_s", "sum_durations_s"}
    f = _budget_findings(p)[0]
    assert set(f.keys()) == {"kind", "cue", "seconds", "detail"}


# Pin 9 — B9 production regression: real clean VTTs stay clean.
def test_production_vtts_clean_under_budget():
    vtts = sorted(p for p in HERE.rglob("*.vtt")
                  if ".git" not in p.parts
                  and "chapter_audit/bad" not in str(p))
    assert vtts, "no production VTTs found"
    for v in vtts:
        p = cca.audit_source(v)
        assert p["clean"] is True, "%s not clean: %s" % (
            v.name, p["findings"])
