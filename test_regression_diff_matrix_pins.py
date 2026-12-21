#!/usr/bin/env python3
"""Wave-193 pins — regression diff matrix HTML CLI (JSON->HTML).

Root-level lane pins for tools/regression_diff_matrix_html.py: schema,
six-verdict law, union-sorted rows, duplicate/bad-score laws, rc law
(0/1/2/3), --check stability + drift + meta-gap, zero-CDN, dark theme,
word-not-colour verdicts, byte-determinism, score-delta rounding, totals
law, leak law, CLI artefacts, escape law. House laws (w191 gate/check,
w192 violations/duplicate, w94 zero-CDN style prefix, w187 self-hash).
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "regression_diff_matrix_html.py"
EXAMPLE = HERE / "tools" / "regression_diff_matrix_example.json"
RUNS = HERE / "runs" / "regression-diff-matrix"
MD_NAME = "regression_diff_matrix.html"

SPEC = importlib.util.spec_from_file_location("regression_diff_matrix_html", TOOL)
TOOLMOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TOOLMOD)


def doc(baseline: list, candidate: list, title: str = "Pins"):
    return {"title": title,
            "baseline": {"run_name": "b-run", "results": baseline},
            "candidate": {"run_name": "c-run", "results": candidate}}


def T(task, passed, score=None):
    d = {"task": task, "passed": passed}
    if score is not None:
        d["score"] = score
    return d


def example_doc():
    return json.loads(EXAMPLE.read_text("utf-8"))


def fresh(tmp: Path):
    (tmp / "fresh").mkdir(parents=True, exist_ok=True)
    return tmp / "fresh"


def test_schema_and_envelope_law():
    _, env, rc = TOOLMOD.build_report(example_doc())
    assert rc == 3                                  # 2 regressed + 1 removed
    assert env["schema"] == "l3-portfolio/regression-diff-matrix/v1"
    assert env["n_tasks"] == 9
    assert env["baseline_run"] == "synth-base-2026-12-01"
    assert env["candidate_run"] == "synth-cand-2026-12-21"
    assert env["html_sha256"] and len(env["html_sha256"]) == 64


def test_verdict_law_all_six():
    d = doc(
        [T("p", True), T("f", False), T("r", True, 0.9), T("i", False, 0.2),
         T("gone", True), T("keep", True)],
        [T("p", True), T("f", False), T("r", False, 0.5), T("i", True, 0.4),
         T("keep", True), T("fresh", True)])
    _, env, _ = TOOLMOD.build_report(d)
    v = {r["task"]: r["verdict"] for r in env["rows"]}
    assert v == {"f": "FAIL", "fresh": "NEW", "gone": "REMOVED", "i": "IMPROVED",
                 "keep": "PASS", "p": "PASS", "r": "REGRESSED"}


def test_rows_union_sorted_and_absent_cells():
    d = doc([T("zeta", True), T("alpha", False)], [T("mid", True)])
    _, env, _ = TOOLMOD.build_report(d)
    tasks = [r["task"] for r in env["rows"]]
    assert tasks == ["alpha", "mid", "zeta"]        # union sorted ASC
    mid = next(r for r in env["rows"] if r["task"] == "mid")
    assert mid["baseline"] is None and mid["verdict"] == "NEW"
    zeta = next(r for r in env["rows"] if r["task"] == "zeta")
    assert zeta["candidate"] is None and zeta["verdict"] == "REMOVED"


def test_duplicate_first_wins():
    d = doc([T("a", True, 0.5), T("a", False, 0.9)], [T("a", True)])
    _, env, rc = TOOLMOD.build_report(d)
    assert rc == 2
    kinds = [v["kind"] for v in env["violations"]]
    assert kinds.count("duplicate") == 1
    row = next(r for r in env["rows"] if r["task"] == "a")
    assert row["baseline"]["score"] == 0.5          # first wins


def test_bad_passed_and_bad_score():
    d = doc([{"task": "x", "passed": "yes"}, T("y", True, float("nan")),
             T("z", True, True)], [T("x", True)])
    _, env, rc = TOOLMOD.build_report(d)
    assert rc == 2
    kinds = {v["kind"] for v in env["violations"]}
    assert {"bad_passed", "bad_score"} <= kinds
    # bad_score rows keep passed (score dropped to None) unless also bad
    rowz = next((r for r in env["rows"] if r["task"] == "z"), None)
    if rowz:
        assert rowz["baseline"]["score"] is None


def test_empty_input_rc2():
    _, env, rc = TOOLMOD.build_report(doc([], []))
    assert rc == 2
    assert env["violations"][-1]["kind"] == "empty_input"
    assert env["n_tasks"] == 0


def test_rc_laws():
    clean = doc([T("a", True)], [T("a", True)])
    _, _, rc0 = TOOLMOD.build_report(clean)
    assert rc0 == 0
    reg = doc([T("a", True)], [T("a", False)])
    _, _, rc3 = TOOLMOD.build_report(reg)
    assert rc3 == 3
    _, _, rc2 = TOOLMOD.build_report({"nope": True})
    assert rc2 == 2


def test_missing_input_rc1(tmp_path):
    p = subprocess.run([sys.executable, str(TOOL), str(tmp_path / "gone.json"),
                        "--out", str(fresh(tmp_path)), "--quiet"],
                       capture_output=True, text=True)
    assert p.returncode == 1


def test_check_stable_returns_gate_rc():
    p = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE),
                        "--out", str(RUNS), "--quiet"],
                       capture_output=True, text=True)
    assert p.returncode == 3
    q = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE),
                        "--check", str(RUNS)], capture_output=True, text=True)
    assert q.returncode == 3 and "stable" in q.stdout


def test_check_drift_and_meta_gap(tmp_path):
    out = fresh(tmp_path)
    p0 = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE), "--out",
                         str(out), "--quiet"], capture_output=True, text=True)
    assert p0.returncode == 3                       # example gate: 2 REGRESSED
    (out / MD_NAME).write_text(
        (out / MD_NAME).read_text("utf-8") + "<!-- tampered -->\n",
        encoding="utf-8")
    p = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE),
                        "--check", str(out)], capture_output=True, text=True)
    assert p.returncode == 1 and "DRIFT" in p.stderr
    env = json.loads((out / "results.json").read_text("utf-8"))
    del env["html_sha256"]
    (out / "results.json").write_text(json.dumps(env), encoding="utf-8")
    q = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE),
                        "--check", str(out)], capture_output=True, text=True)
    assert q.returncode == 2


def test_zero_cdn_law():
    doc_ = example_doc()
    h, _, _ = TOOLMOD.build_report(doc_)
    low = h.lower()
    assert "<script" not in low
    assert "<link" not in low
    assert "src=" not in low
    assert "http://" not in low and "https://" not in low
    assert "<style>" in low


def test_dark_theme_and_word_verdicts():
    h, env, _ = TOOLMOD.build_report(example_doc())
    assert TOOLMOD.BG in h and "#13233a" in h      # dark theme law
    for v in {r["verdict"] for r in env["rows"]}:
        assert f">{v}</span>" in h                 # word, never colour alone
        assert f".rdm-{v.lower()}" in h


def test_score_delta_law():
    d = doc([T("a", True, 0.1 + 0.2), T("b", True, 0.5), T("c", True),
             T("d", True, 0.5)],
            [T("a", True, 0.3), T("b", True, 0.5), T("c", True),
             T("d", True, 0.54)])
    _, env, _ = TOOLMOD.build_report(d)
    rowa = next(r for r in env["rows"] if r["task"] == "a")
    assert rowa["score_delta"] == round(0.3 - (0.1 + 0.2), 4)
    rowb = next(r for r in env["rows"] if r["task"] == "b")
    assert rowb["score_delta"] == 0.0
    rowc = next(r for r in env["rows"] if r["task"] == "c")
    assert rowc["score_delta"] is None
    rowd = next(r for r in env["rows"] if r["task"] == "d")
    assert rowd["score_delta"] == 0.04
    h, _, _ = TOOLMOD.build_report(d)
    assert "+0.0400" in h                           # signed positive law
    assert "—</td>" in h                            # missing delta renders —
    assert ">0.0000</td>" in h                      # exact-zero law


def test_totals_law():
    _, env, _ = TOOLMOD.build_report(example_doc())
    assert sum(env[k] for k in TOOLMOD.COUNT_KEYS) == env["n_tasks"]
    assert len(env["rows"]) == env["n_tasks"]
    assert (env["n_pass"], env["n_fail"], env["n_regressed"],
            env["n_improved"], env["n_new"], env["n_removed"]) == \
        (2, 1, 2, 2, 1, 1)


def test_cli_artefacts_law(tmp_path):
    out = fresh(tmp_path)
    p = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE), "--out",
                        str(out), "--quiet"], capture_output=True, text=True)
    assert p.returncode == 3
    names = sorted(q.name for q in out.iterdir())
    assert names == sorted([MD_NAME, "results.json"])


def test_committed_artefacts_never_leak_private_root():
    home = str(Path.home())
    for f in (RUNS / MD_NAME, RUNS / "results.json"):
        text = f.read_text("utf-8")
        assert home not in text
        assert "/home/jonathon" not in text
    assert TOOLMOD.relocatable(EXAMPLE) == "tools/regression_diff_matrix_example.json"


def test_escape_law():
    d = doc([T("a & b < c", True)], [T("a & b < c", True)])
    h, _, _ = TOOLMOD.build_report(d)
    assert "a &amp; b &lt; c" in h
    assert "<td>a & b" not in h
