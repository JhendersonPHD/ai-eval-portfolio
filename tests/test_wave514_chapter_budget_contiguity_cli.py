#!/usr/bin/env python3
"""Offline unit tests for W514 chapter_budget_contiguity_cli.

Each test writes a tiny tmp_path manifest and asserts the law ids the CLI
reports, so a regression that silently drops a law cannot pass.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
CLI = REPO / "scripts" / "chapter_budget_contiguity_cli.py"


def _load():
    spec = importlib.util.spec_from_file_location("w514_cli", CLI)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MOD = _load()
DELEGATES = MOD.load_delegates(REPO)


def _audit(doc):
    return MOD.audit_doc(doc, tol_s=0.0, min_chapter_s=2.0,
                         showcase_max_s=MOD.SHOWCASE_MAX_S,
                         explainer_max_s=MOD.EXPLAINER_MAX_S,
                         w183=DELEGATES[0], w513=DELEGATES[1])


def _laws(result):
    return sorted(item["law"] for item in result["findings"])


def _write(tmp_path, name, doc):
    path = tmp_path / name
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def test_measured_sum_over_cap_while_declared_duration_is_clean():
    """The W513 blind spot: declared 30.0 passes B1, measured 32.5 must fail C1."""
    doc = {"clip_duration_s": 30.0, "clip_class": "explainer",
           "chapters": [{"id": "a", "title": "a", "start_s": 0.0, "end_s": 18.0},
                        {"id": "b", "title": "b", "start_s": 18.0, "end_s": 32.5}]}
    result = _audit(doc)
    assert "C1" in _laws(result)
    c1 = next(f for f in result["findings"] if f["law"] == "C1")
    assert c1["seconds"] == pytest.approx(2.5)
    assert result["measured_sum_s"] == pytest.approx(32.5)
    # W513 must still call the declared duration clean.
    w513 = DELEGATES[1]
    sweep = w513.audit_doc(doc, tol_s=0.0, min_chapter_s=2.0,
                           showcase_max_s=90.0, explainer_max_s=30.0,
                           delegate=DELEGATES[0])
    assert not [f for f in sweep["findings"] if f["law"] == "B1"]


def test_contiguity_is_delegated_not_reimplemented():
    """A 1.5s hole is W183's G1, reported once with its seconds — no C2 twin."""
    doc = {"clip_duration_s": 30.0, "clip_class": "explainer",
           "chapters": [{"id": "a", "title": "a", "start_s": 0.0, "end_s": 10.0},
                        {"id": "b", "title": "b", "start_s": 11.5, "end_s": 20.0},
                        {"id": "c", "title": "c", "start_s": 20.0, "end_s": 30.0}]}
    result = _audit(doc)
    gaps = [f for f in result["findings"] if f["law"] == "G1"]
    assert len(gaps) == 1
    assert gaps[0]["origin"] == "w183"
    assert not [f for f in result["findings"] if f["law"].startswith("C2")]
    assert "C1" not in _laws(result)
    assert result["measured_sum_s"] == pytest.approx(28.5)


def test_nonpositive_chapter_does_not_suppress_c1():
    """W183 N1 is an unrelated row defect; a 32.5s total over a 30s cap must still fail C1."""
    doc = {"clip_duration_s": 30.0, "clip_class": "explainer",
           "chapters": [{"id": "a", "title": "a", "start_s": 0.0, "end_s": 15.0},
                        {"id": "b", "title": "b", "start_s": 15.0, "end_s": 15.0},
                        {"id": "c", "title": "c", "start_s": 15.0, "end_s": 32.5}]}
    result = _audit(doc)
    assert "N1" in _laws(result)
    assert "C1" in _laws(result)
    assert not [a for a in result["advisories"] if a["law"] == "C3"]
    assert result["measured_sum_s"] == pytest.approx(32.5)


def test_clean_sheet_has_no_budget_findings():
    doc = {"clip_duration_s": 30.0, "clip_class": "explainer",
           "chapters": [{"id": "a", "title": "a", "start_s": 0.0, "end_s": 10.0},
                        {"id": "b", "title": "b", "start_s": 10.0, "end_s": 20.0},
                        {"id": "c", "title": "c", "start_s": 20.0, "end_s": 30.0}]}
    result = _audit(doc)
    assert _laws(result) == []
    assert result["measured_sum_s"] == pytest.approx(30.0)
    assert result["ceiling_s"] == pytest.approx(30.0)


def test_broken_ledger_suppresses_derived_laws():
    """A chapter with no end_s is W183's X1; C1/C2 must not cascade off it."""
    doc = {"clip_duration_s": 30.0, "clip_class": "explainer",
           "chapters": [{"id": "a", "title": "a", "start_s": 0.0, "end_s": 10.0},
                        {"id": "b", "title": "b", "start_s": 10.0}]}
    result = _audit(doc)
    assert "X1" in _laws(result)
    assert "C1" not in _laws(result) and "C2" not in _laws(result)
    assert [a["law"] for a in result["advisories"] if a["origin"] == "budget"] == ["C3"]
    assert result["measured_sum_s"] is None


def test_cli_exit_codes_and_unmeasurable_start_only_sheet(tmp_path):
    """A START-ONLY marker list is skipped as a manifest input law, and rc 1/2 hold."""
    good = _write(tmp_path, "good.json", {
        "clip_duration_s": 30.0, "clip_class": "explainer",
        "chapters": [{"id": "a", "title": "a", "start_s": 0.0, "end_s": 10.0},
                     {"id": "b", "title": "b", "start_s": 10.0, "end_s": 30.0}]})
    over = _write(tmp_path, "over.json", {
        "clip_duration_s": 30.0, "clip_class": "explainer",
        "chapters": [{"id": "a", "title": "a", "start_s": 0.0, "end_s": 33.0}]})
    report = _write(tmp_path, "payload.json", {"chapters": 4, "cues": []})

    clean = subprocess.run([sys.executable, str(CLI), "--manifest", str(good),
                            "--quiet"], capture_output=True, text=True)
    assert clean.returncode == 0, clean.stderr

    dirty = subprocess.run([sys.executable, str(CLI), "--root", str(tmp_path),
                            "--quiet"], capture_output=True, text=True)
    assert dirty.returncode == 1, dirty.stderr

    not_manifest = subprocess.run([sys.executable, str(CLI), "--manifest",
                                   str(report), "--quiet"],
                                  capture_output=True, text=True)
    assert not_manifest.returncode == 2
    assert "not a chapter manifest" in not_manifest.stderr

    start_only = _write(tmp_path, "markers.json", {
        "duration_s": 96.7,
        "chapters": [{"title": "a", "start_s": 0.0}]})
    measured = _audit(json.loads(start_only.read_text(encoding="utf-8")))
    assert measured["measured_sum_s"] is None
    assert "C1" not in _laws(measured)
