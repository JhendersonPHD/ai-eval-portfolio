#!/usr/bin/env python3
"""Offline tests for chapter_manifest_sweep_cli.py (W513)."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
CLI = REPO / "scripts" / "chapter_manifest_sweep_cli.py"
spec = importlib.util.spec_from_file_location("w513_sweep", CLI)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CLEAN_30 = {
    "clip_duration_s": 30.0,
    "clip_class": "explainer-30s",
    "chapters": [
        {"id": "hook", "start_s": 0.0, "end_s": 7.5, "title": "Hook"},
        {"id": "problem", "start_s": 7.5, "end_s": 15.0, "title": "Problem"},
        {"id": "method", "start_s": 15.0, "end_s": 22.5, "title": "Method"},
        {"id": "result", "start_s": 22.5, "end_s": 30.0, "title": "Result"},
    ],
}
CLEAN_90 = {
    "clip_duration_s": 90.0,
    "clip_class": "intro-showcase",
    "chapters": [
        {"id": "intro", "start_s": 0.0, "end_s": 6.5, "title": "Intro"},
        {"id": "ch1", "start_s": 6.5, "end_s": 48.0, "title": "Ecosystem"},
        {"id": "ch2", "start_s": 48.0, "end_s": 90.0, "title": "Close"},
    ],
}


def write(tmp_path, doc, name="m.json"):
    path = tmp_path / name
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def laws(items):
    return sorted({i["law"] for i in items})


def audit(doc, **kw):
    kwargs = {"tol_s": 0.0, "min_chapter_s": 2.0, "showcase_max_s": 90.0,
              "explainer_max_s": 30.0, "delegate": mod.load_delegate(REPO)}
    kwargs.update(kw)
    return mod.audit_doc(doc, **kwargs)


def test_clean_manifests_report_nothing(tmp_path):
    """A tiling 30s explainer and a tiling 90s showcase are both clean."""
    for doc in (CLEAN_30, CLEAN_90):
        result = audit(doc)
        assert result["findings"] == []
        assert result["advisories"] == []
        assert result["uncovered_s"] == 0.0
    assert audit(CLEAN_30)["class"] == "explainer"
    assert audit(CLEAN_90)["class"] == "showcase"

    path = write(tmp_path, CLEAN_30)
    proc = subprocess.run([sys.executable, str(CLI), "--manifest", str(path),
                           "--json"], capture_output=True, text=True)
    assert proc.returncode == 0
    payload = json.loads(proc.stdout)
    assert payload["n_manifests"] == 1
    assert payload["findings_total"] == 0


def test_tail_gap_and_delegated_overlap():
    """T1 fires on an uncovered tail W183 calls clean; W183's O1 still lands."""
    doc = json.loads(json.dumps(CLEAN_30))
    doc["chapters"][3]["end_s"] = 27.0          # 3.0s of dead air at the end
    result = audit(doc)
    assert laws(result["findings"]) == ["T1"]
    tail = result["findings"][0]
    assert tail["seconds"] == 3.0
    assert tail["origin"] == "sweep"
    assert result["uncovered_s"] == 3.0

    overlapping = json.loads(json.dumps(CLEAN_30))
    overlapping["chapters"][1]["start_s"] = 6.0   # 1.5s overlap with chapter 0
    result = audit(overlapping)
    assert "O1" in laws(result["findings"])
    assert all(f["origin"] == "w183"
               for f in result["findings"] if f["law"] == "O1")


def test_class_budget_and_class_mismatch():
    """A 33s explainer overruns B1; a '30s' label on 33s is also B2."""
    doc = json.loads(json.dumps(CLEAN_30))
    doc["clip_duration_s"] = 33.0
    doc["chapters"][3]["end_s"] = 33.0
    result = audit(doc)
    assert laws(result["findings"]) == ["B1", "B2"]
    assert result["class"] == "showcase"
    by = {f["law"]: f for f in result["findings"]}
    assert by["B1"]["seconds"] == 3.0

    unlabelled = json.loads(json.dumps(doc))
    unlabelled.pop("clip_class")
    result = audit(unlabelled)
    # No label: the duration alone buckets it showcase, so the 30s ceiling is
    # not applied and only K1 records that the inference was made.
    assert result["findings"] == []
    assert result["class"] == "showcase"
    assert laws(result["advisories"]) == ["K1"]


def test_duplicate_ids_and_missing_ids():
    """Duplicate ?chapter= targets are I1; unlabelled chapters are I2 only."""
    doc = json.loads(json.dumps(CLEAN_30))
    doc["chapters"][1]["id"] = "hook"            # duplicate of chapter 0
    doc["chapters"][2].pop("id")
    result = audit(doc)
    assert laws(result["findings"]) == ["I1"]
    assert result["findings"][0]["detail"].endswith("chapter 0")
    assert laws(result["advisories"]) == ["I2"]
    assert result["advisories"][0]["index"] == 2


def test_input_law_and_sweep_determinism(tmp_path):
    """Fail-closed rc 2 cases, then a byte-identical two-source sweep."""
    assert mod.main(["--root", str(tmp_path)]) == 2          # zero sources
    assert mod.main(["--manifest", str(tmp_path / "nope.json")]) == 2
    bad = write(tmp_path, {"chapters": 3}, name="report.json")
    assert mod.main(["--manifest", str(bad)]) == 2           # not a manifest
    write(tmp_path, CLEAN_30, name="good.json")
    assert mod.main(["--root", str(tmp_path), "--tol-s", "-1"]) == 2

    sweep = subprocess.run(
        [sys.executable, str(CLI), "--root", str(tmp_path), "--json"],
        capture_output=True, text=True)
    assert sweep.returncode == 0
    payload = json.loads(sweep.stdout)
    assert payload["n_sources"] == 2 and payload["n_manifests"] == 1
    assert payload["n_skipped"] == 1
    again = subprocess.run(
        [sys.executable, str(CLI), "--root", str(tmp_path), "--json"],
        capture_output=True, text=True)
    assert again.stdout == sweep.stdout
