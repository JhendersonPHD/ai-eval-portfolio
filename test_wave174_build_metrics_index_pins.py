#!/usr/bin/env python3
"""Wave 174 pins — benchmark-table JSON schema + sorted-index builder.

Covers ``scripts/build_metrics_index.py`` (queue head
``wt4_cua_grounding_v2-w2280-2``): schema law B1-B11, C1 corpus rule,
total-order sorting determinism (metric/study/value/best/id), the
read-only builder law, CLI exit-code law (0/2/1) via tmp_path, the
runs-corpus collector heuristics, and a live smoke over the real
``runs/`` corpus. stdlib-only, offline, deterministic.
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_metrics_index as bmi  # noqa: E402

SCRIPT = ROOT / "scripts" / "build_metrics_index.py"


def _entry(**over):
    e = {
        "id": "guardrail-eval--guardrail-f1",
        "study": "guardrail-eval",
        "metric": "guardrail_f1",
        "value": 1.0,
        "unit": "ratio",
        "direction": "higher_is_better",
        "source": "runs/guardrail-eval/results.json",
    }
    e.update(over)
    return e


def _doc(entries):
    return {"schema_version": bmi.SCHEMA_VERSION, "entries": entries}


def _run_cli(*args, cwd=ROOT):
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True, cwd=str(cwd))


# --------------------------------------------------------------------------- #
# validation law
# --------------------------------------------------------------------------- #

def test_p1_valid_document_zero_findings():
    doc = _doc([_entry(), _entry(id="other--x", study="other", metric="x",
                                 direction="lower_is_better", value=0.25)])
    assert bmi.validate_document(doc) == []


def test_p2_b1_schema_version_exact():
    doc = _doc([_entry()])
    doc["schema_version"] = "l3-portfolio/benchmark-table/v0"
    f = bmi.validate_document(doc)
    assert ("B1", "$.schema_version", f[0][2]) in [(x[0], x[1], x[2]) for x in f]
    assert any(x[0] == "B1" for x in f)


def test_p3_b2_entries_shape_and_empty():
    assert any(x[0] == "B2" for x in bmi.validate_document(_doc([])))
    bad = _doc([_entry()])
    bad["entries"] = "nope"
    assert any(x[0] == "B2" and x[1] == "$.entries" for x in bmi.validate_document(bad))
    assert any(x[0] == "B2" for x in bmi.validate_document(["not", "a", "dict"]))


def test_p4_b3_duplicate_and_nonkebab_ids():
    doc = _doc([_entry(), _entry()])  # same id twice
    dup = [x for x in bmi.validate_document(doc) if x[0] == "B3" and "repeated" in x[2]]
    assert dup and "2x" in dup[0][2]
    bad = _doc([_entry(id="Guardrail_F1")])
    assert any(x[0] == "B3" and x[1] == "entries[0].id" for x in bmi.validate_document(bad))


def test_p5_b4_b5_study_and_metric():
    doc = _doc([_entry(study="Guardrail Eval")])
    assert any(x[0] == "B4" for x in bmi.validate_document(doc))
    doc2 = _doc([_entry(metric="  ")])
    assert any(x[0] == "B5" for x in bmi.validate_document(doc2))
    doc3 = _doc([{"id": "x--y", "study": "x", "metric": "m", "value": 1,
                  "unit": "count", "direction": "higher_is_better",
                  "source": "runs/x/results.json"}])
    assert not any(x[0] in ("B4", "B5") for x in bmi.validate_document(doc3))


def test_p6_b6_value_finite_number_law():
    for bad in (True, "1.0", None, float("nan"), float("inf")):
        doc = _doc([_entry(value=bad)])
        assert any(x[0] == "B6" for x in bmi.validate_document(doc)), bad
    for good in (0, -3, 1.0, 2.5):
        doc = _doc([_entry(value=good)])
        assert not any(x[0] == "B6" for x in bmi.validate_document(doc)), good


def test_p7_b7_direction_closed_set():
    doc = _doc([_entry(direction="lower_better")])
    f = [x for x in bmi.validate_document(doc) if x[0] == "B7"]
    assert f and "higher_is_better" in f[0][2]
    assert not any(x[0] == "B7" for x in bmi.validate_document(_doc([_entry()])))


def test_p8_b8_b9_b10_b11_optional_and_required_strings():
    doc = _doc([_entry(unit="", source="", n=-1, n_check=None) if False else
                {**_entry(), "unit": "", "source": "  ", "n": -1}])
    codes = {x[0] for x in bmi.validate_document(doc)}
    assert {"B8", "B9", "B10"} <= codes
    doc2 = _doc([_entry(n=12, notes="measured on wind" + "toad")])
    assert bmi.validate_document(doc2) == []
    doc3 = _doc([_entry(notes=7)])
    assert any(x[0] == "B11" for x in bmi.validate_document(doc3))
    doc4 = _doc([_entry(n=True)])
    assert any(x[0] == "B10" for x in bmi.validate_document(doc4))


def test_p9_findings_sorted_deterministic():
    doc = _doc([_entry(study="A B", metric="", value="x", unit="", direction="z",
                       source="", id="Bad_ID"), _entry(id="Bad_ID")])
    f1 = bmi.validate_document(doc)
    f2 = bmi.validate_document(copy.deepcopy(doc))
    assert f1 == f2 == sorted(f1)


# --------------------------------------------------------------------------- #
# sorting helper law
# --------------------------------------------------------------------------- #

def _mixed_entries():
    return [
        _entry(id="b--zeta", study="b", metric="zeta_f1", value=0.5,
               direction="higher_is_better"),
        _entry(id="a--alpha", study="a", metric="alpha_f1", value=0.9,
               direction="higher_is_better"),
        _entry(id="a--beta", study="a", metric="alpha_f1", value=0.7,
               direction="higher_is_better"),
        _entry(id="c--err", study="c", metric="latency_s", value=2.6,
               direction="lower_is_better"),
    ]


def test_p10_metric_sort_total_order_and_tiebreak():
    out = bmi.sort_entries(_mixed_entries(), "metric")
    assert [e["id"] for e in out] == ["a--alpha", "a--beta", "c--err", "b--zeta"]
    # ties on metric break on study then id: two alpha_f1 rows stay a--alpha < a--beta
    ties = [e["id"] for e in bmi.sort_entries(
        [_entry(id="z--m", study="z", metric="m"), _entry(id="a--m", study="z", metric="m")],
        "metric")]
    assert ties == ["a--m", "z--m"]


def test_p11_study_value_sorts():
    by_study = [e["id"] for e in bmi.sort_entries(_mixed_entries(), "study")]
    assert by_study == ["a--alpha", "a--beta", "b--zeta", "c--err"]
    by_value = bmi.sort_entries(_mixed_entries(), "value")
    assert [e["id"] for e in by_value] == \
        ["c--err", "a--alpha", "a--beta", "b--zeta"]  # value desc: 2.6, 0.9, 0.7, 0.5
    vals = [e["value"] for e in by_value]
    assert vals == sorted(vals, reverse=True)


def test_p12_best_sort_direction_aware():
    # latency_s is lower_is_better: 2.6 is WORSE; alpha_f1 higher_is_better:
    # 0.9 beats 0.7. best order groups by metric, best row first inside group.
    out = bmi.sort_entries(_mixed_entries(), "best")
    ids = [e["id"] for e in out]
    assert ids.index("a--alpha") < ids.index("a--beta")   # 0.9 > 0.7 higher-is-better
    assert ids.index("c--err") == 2 or ids.index("c--err") == 3  # own metric group
    f1_group = [i for i in ids if i.startswith(("a--",))]
    assert f1_group == ["a--alpha", "a--beta"]


def test_p13_build_index_readonly_and_roundtrip():
    doc = _doc(_mixed_entries())
    before = copy.deepcopy(doc)
    out = bmi.build_index(doc, "metric")
    assert doc == before  # input never mutated
    assert out["entries"] != doc["entries"]  # permuted
    assert bmi.validate_document(out) == []  # sorted doc still validates
    assert [e["id"] for e in out["entries"]] == \
           [e["id"] for e in bmi.sort_entries(doc["entries"], "metric")]
    with pytest.raises(ValueError):
        bmi.sort_entries(doc["entries"], "bogus")


# --------------------------------------------------------------------------- #
# CLI exit-code law + tmp_path corpus
# --------------------------------------------------------------------------- #

def test_p14_cli_exit_law_and_out_file(tmp_path):
    good = tmp_path / "table.json"
    good.write_text(json.dumps(_doc(_mixed_entries())))
    r = _run_cli("--doc", str(good), "--out", str(tmp_path / "out.json"),
                 "--sort-by", "metric")
    assert r.returncode == 0, r.stderr
    written = json.loads((tmp_path / "out.json").read_text())
    assert written["schema_version"] == bmi.SCHEMA_VERSION
    assert [e["id"] for e in written["entries"]][0] == "a--alpha"
    assert (tmp_path / "out.json").read_text().endswith("\n")

    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(_doc([_entry(unit="", direction="nope")])))
    r2 = _run_cli("--doc", str(bad))
    assert r2.returncode == 2
    findings = json.loads(r2.stdout)
    assert any(f[0] in ("B7", "B8") for f in findings)

    r3 = _run_cli("--doc", str(tmp_path / "missing.json"))
    assert r3.returncode == 1

    broken = tmp_path / "broken.json"
    broken.write_text("{not json")
    r4 = _run_cli("--doc", str(broken))
    assert r4.returncode == 1


def test_p15_collect_from_runs_synthetic(tmp_path):
    runs = tmp_path / "runs"
    (runs / "alpha-eval").mkdir(parents=True)
    (runs / "alpha-eval" / "results.json").write_text(json.dumps({
        "study": "alpha-eval",
        "headline": {"alpha_f1": 0.9, "latency_ms_mean": 12.5,
                     "total_tokens": 2869, "note": "string skipped"},
    }))
    (runs / "beta-eval").mkdir()
    (runs / "beta-eval" / "results.json").write_text("{broken")
    (runs / "gamma-eval").mkdir()  # no results.json -> skipped silently
    entries, findings = bmi.collect_from_runs(runs)
    by_id = {e["id"]: e for e in entries}
    assert "alpha-eval--alpha-f1" in by_id
    assert by_id["alpha-eval--alpha-f1"]["unit"] == "ratio"
    assert by_id["alpha-eval--alpha-f1"]["direction"] == "higher_is_better"
    assert by_id["alpha-eval--latency-ms-mean"]["unit"] == "ms"
    assert by_id["alpha-eval--latency-ms-mean"]["direction"] == "lower_is_better"
    assert by_id["alpha-eval--total-tokens"]["unit"] == "tokens"
    assert "alpha-eval--note" not in by_id  # non-numeric skipped
    assert any(f[0] == "C1" and "beta-eval" in f[1] for f in findings)
    assert not any("gamma-eval" in f[1] for f in findings)
    assert all(e["source"] == "runs/alpha-eval/results.json" for e in entries)


def test_p16_cli_runs_mode_tmp_corpus(tmp_path):
    runs = tmp_path / "runs"
    (runs / "solo").mkdir(parents=True)
    (runs / "solo" / "results.json").write_text(json.dumps(
        {"study": "solo", "headline": {"solo_f1": 1.0}}))
    r = _run_cli("--runs", str(runs), "--sort-by", "best",
                 "--out", str(tmp_path / "idx.json"))
    assert r.returncode == 0, r.stderr
    doc = json.loads((tmp_path / "idx.json").read_text())
    assert doc["entries"][0]["id"] == "solo--solo-f1"


# --------------------------------------------------------------------------- #
# live corpus smoke
# --------------------------------------------------------------------------- #

def test_p17_live_runs_corpus_validates_and_sorts_deterministically():
    runs = ROOT / "runs"
    if not runs.is_dir():
        pytest.skip("no runs/ corpus in this checkout")
    entries, findings = bmi.collect_from_runs(runs)
    assert entries, "live corpus produced zero entries"
    hard = [f for f in findings if f[0] == "C1"]
    assert not hard, hard[:3]
    doc = _doc(entries)
    assert bmi.validate_document(doc) == []
    a = json.dumps(bmi.build_index(doc, "metric"), sort_keys=False)
    b = json.dumps(bmi.build_index(doc, "best"), sort_keys=False)
    assert a == json.dumps(bmi.build_index(copy.deepcopy(doc), "metric"))
    assert [e["id"] for e in json.loads(a)["entries"]] == \
        [e["id"] for e in bmi.sort_entries(doc["entries"], "metric")]
    assert b == json.dumps(bmi.build_index(copy.deepcopy(doc), "best"))
    r = _run_cli("--runs", str(runs), "--sort-by", "metric")
    assert r.returncode == 0, r.stderr[-300:]
    live = json.loads(r.stdout)
    assert live["schema_version"] == bmi.SCHEMA_VERSION
    assert len(live["entries"]) == len(entries)
