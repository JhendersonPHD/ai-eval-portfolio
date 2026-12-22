"""Wave 332 verifier — the --expected-bad sweep law (strict L2/L3 air-gap).

Laws under test (check_chapter_cue_audit.py W332):
  E1 CLI wiring: --expected-bad is a repeatable append option (dest
     expected_bad); DEFAULT OFF leaves expected_bad == [] and
     unexpected_findings == every finding (W330 rc law preserved).
  E2 rc law: findings on matched files are EXPECTED -> rc 0; findings on
     UNMATCHED files stay unexpected -> rc 2 (real regressions still exit
     non-zero); zero sources stay fail-closed rc 2.
  E3 matching: fnmatch against the FULL source path OR the basename;
     multiple --expected-bad patterns APPEND (each tolerates its file).
  E4 stale expectation: a pattern matching nothing (or a now-clean file)
     is not a failure — expected_bad just lists what matched.
  E5 payload/MD: schema l3-portfolio/chapter-cue-audit-sweep/v2; payload
     carries expected_bad (sorted) + unexpected_findings; the sweep MD
     grows the "Expected-bad:" line only when the list is non-empty.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent / "scripts"


def _load():
    spec = importlib.util.spec_from_file_location(
        "check_chapter_cue_audit_w332",
        str(_SCRIPTS / "check_chapter_cue_audit.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cca = _load()

_CLEAN = ("WEBVTT\n\n"
          "00:00:00.000 --> 00:00:10.000\nIntro\n\n"
          "00:00:10.000 --> 00:00:20.000\nBody\n")
_OVERLAP = ("WEBVTT\n\n"
            "00:00:00.000 --> 00:00:20.000\nFirst\n\n"
            "00:00:10.000 --> 00:00:30.000\nOverlapping\n")


def _tree(tmp_path: Path) -> Path:
    root = tmp_path / "site"
    (root / "fixtures").mkdir(parents=True)
    (root / "clean.vtt").write_text(_CLEAN, encoding="utf-8")
    (root / "bad.vtt").write_text(_OVERLAP, encoding="utf-8")
    (root / "fixtures" / "old_bad.vtt").write_text(_OVERLAP,
                                                   encoding="utf-8")
    return root


def _sweep(tmp_path: Path, root: Path, *extra: str):
    md = tmp_path / "sweep.md"
    js = tmp_path / "sweep.json"
    rc = cca.main(["--root", str(root), "--md", str(md),
                   "--json", str(js), *extra])
    return rc, json.loads(js.read_text(encoding="utf-8")), md


# Pin 1 — E1: default OFF keeps the W330 law (everything unexpected).
def test_default_off_preserves_w330_rc_law(tmp_path):
    root = _tree(tmp_path)
    rc, pl, _md = _sweep(tmp_path, root)
    assert rc == 2
    assert pl["expected_bad"] == []
    assert pl["unexpected_findings"] == pl["n_findings"] > 0
    assert cca.SWEEP_SCHEMA == "l3-portfolio/chapter-cue-audit-sweep/v2"


# Pin 2 — E2: the intentional bad fixture passes as expected -> rc 0.
def test_expected_bad_fixture_passes_rc0(tmp_path):
    root = _tree(tmp_path)
    rc, pl, _md = _sweep(tmp_path, root, "--expected-bad", "*bad.vtt",
                         "--expected-bad", "fixtures/old_bad.vtt")
    assert rc == 0
    assert pl["unexpected_findings"] == 0
    assert pl["n_findings"] > 0  # findings STILL observed, just tolerated
    assert sorted(pl["expected_bad"]) == [str(root / "bad.vtt"),
                                          str(root / "fixtures" / "old_bad.vtt")]


# Pin 3 — E2: a real regression (undeclared bad file) exits non-zero.
def test_undeclared_regression_still_rc2(tmp_path):
    root = _tree(tmp_path)
    rc, pl, _md = _sweep(tmp_path, root, "--expected-bad", "bad.vtt")
    assert rc == 2
    bad = [f for f in pl["files"] if f["source"] == str(root / "fixtures" / "old_bad.vtt")]
    assert pl["unexpected_findings"] == len(bad[0]["findings"]) > 0


# Pin 4 — E3: basename AND full-path fnmatch both work.
def test_matching_full_path_or_basename(tmp_path):
    root = _tree(tmp_path)
    rc, pl, _md = _sweep(tmp_path, root, "--expected-bad", "old_bad.vtt")
    assert rc == 2  # bad.vtt still undeclared
    assert pl["expected_bad"] == [str(root / "fixtures" / "old_bad.vtt")]
    rc2, pl2, _ = _sweep(tmp_path, root, "--expected-bad", "*/old_bad.vtt")
    assert rc2 == 2 and pl2["expected_bad"] == pl["expected_bad"]


# Pin 5 — E4: stale expectation is not a failure.
def test_stale_expectation_ok(tmp_path):
    root = _tree(tmp_path)
    rc, pl, _md = _sweep(tmp_path, root, "--expected-bad", "nonexistent.vtt")
    assert pl["expected_bad"] == []
    assert rc == 2  # only the REAL findings keep it non-zero
    clean_root = tmp_path / "cleanonly"
    clean_root.mkdir()
    (clean_root / "a.vtt").write_text(_CLEAN, encoding="utf-8")
    rc3, pl3, _ = _sweep(tmp_path, clean_root, "--expected-bad", "a.vtt")
    assert rc3 == 0 and pl3["expected_bad"] == [str(clean_root / "a.vtt")]


# Pin 6 — E5: MD carries the Expected-bad line ONLY when non-empty.
def test_md_expected_bad_line_conditional(tmp_path):
    root = _tree(tmp_path)
    _rc, _pl, md0 = _sweep(tmp_path, root)
    assert "Expected-bad" not in md0.read_text(encoding="utf-8")
    _rc2, _pl2, md1 = _sweep(tmp_path, root, "--expected-bad", "bad.vtt")
    assert "Expected-bad:" in md1.read_text(encoding="utf-8")


# Pin 7 — determinism + no-vtt fail-closed under expected-bad.
def test_no_sources_fail_closed(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    rc, pl, _md = _sweep(tmp_path, empty, "--expected-bad", "*")
    assert rc == 2
    assert pl["findings"][0]["kind"] == "no_vtt_sources"
    assert pl["unexpected_findings"] == 1
    assert pl["expected_bad"] == []
