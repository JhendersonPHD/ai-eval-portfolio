"""Behaviour tests for scripts/check_chart_seed_repro.py.

Laws pinned:

  * SOURCE-EXISTS — a backed chart whose data-cs-source artifact is absent
    is a violation (CHART_SOURCE_MISSING); nothing downstream is judged.
  * POINTERS-RESOLVE — every data-cs-source-pointers entry must resolve to a
    numeric leaf of the recorded artifact; empty pointers, a dead pointer and
    a non-numeric leaf are each their own finding.
  * SEED-DECLARED — the artifact must declare determinism: an integer seed
    (pinned), a seed_policy (unseeded-deterministic), or an existing input
    fixture (data-seeded). None of the three is SEED_UNDECLARED; an input
    path that does not exist on disk is SEED_INPUT_MISSING.
  * REPRO-WITHIN-TOLERANCE — rundir mode re-runs the harness in a scratch
    copy and compares pointer leaves under the tolerance law: exact by
    default, |a-b| <= max(abs_tol, rel_tol*max(|a|,|b|)) when disclosed.
    rc mode trusts the registered checker's own comparison (sha-exact):
    rc 0 reproduced, rc 1 drift, anything else harness error.
  * REGISTRY-COVERS — a backed run directory absent from CHART_REPRO is a
    violation; the live registry covers both backed sources.
  * ADVISORIES-NEVER-FAIL — a chart with no source is an advisory
    (chart_source_unverified_seed) and keeps the run at rc 0.
  * LIVE — the two backed charts reproduce (moe-kv-slo-eval bit-exact via
    deterministic-input-replay, pass-at-k-confidence sha-exact), the five
    unverified charts stay advisories, and a live run mutates nothing.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
CHECKER = REPO / "scripts" / "check_chart_seed_repro.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CSR = _load("chart_seed_repro_under_test", CHECKER)


def _fixture(tmp_path, *, recorded_leaf=1.0, fresh_leaf=1.0,
             extra_artifact=None, pointers="x=/leaf@", run_name="fxrun",
             source_rel=None, unverified=False):
    """Build a tiny repo: site page + run dir + rundir harness + registry."""
    repo = tmp_path / "repo"
    site = repo / "site"
    (site / "case-studies").mkdir(parents=True)
    run_dir = repo / "runs" / run_name
    run_dir.mkdir(parents=True)
    artifact = {"leaf": recorded_leaf}
    if extra_artifact is not None:
        artifact.update(extra_artifact)
    (run_dir / "results.json").write_text(json.dumps(artifact))
    (run_dir / "harness.py").write_text(
        "import json\n"
        "from pathlib import Path\n"
        "Path(__file__).resolve().parent.joinpath('results.json')"
        f".write_text(json.dumps({{'leaf': {fresh_leaf!r}}}))\n")
    if source_rel is None:
        source_rel = f"runs/{run_name}/results.json"
    src = "" if unverified else f' data-cs-source="{source_rel}"'
    ptr = "" if unverified else f' data-cs-source-pointers="{pointers}"'
    (site / "case-studies" / "page.html").write_text(
        "<html><body><svg data-cs-chart=\"c\"" + src + ptr +
        "><rect data-cs-value=\"1.0\"/></svg></body></html>")
    registry = {run_name: {"mode": "rundir", "script": "harness.py"}}
    return site, repo, registry


def _codes(payload):
    return {v["code"] for v in payload["violations"]}


# ---------------------------------------------------------------------------
# L1 source
# ---------------------------------------------------------------------------

def test_source_missing_is_a_violation(tmp_path):
    site, repo, _reg = _fixture(tmp_path)
    site_page = site / "case-studies" / "page.html"
    site_page.write_text(site_page.read_text()
                         .replace("runs/fxrun/results.json",
                                  "runs/ghost/results.json"))
    payload = CSR.run(site, repo, {})
    assert "CHART_SOURCE_MISSING" in _codes(payload)
    assert payload["counts"]["charts"] == 1


# ---------------------------------------------------------------------------
# L2 pointers
# ---------------------------------------------------------------------------

def test_pointer_not_found(tmp_path):
    site, repo, registry = _fixture(tmp_path, pointers="x=/nope@")
    payload = CSR.run(site, repo, registry)
    assert "POINTER_NOT_FOUND" in _codes(payload)


def test_pointer_not_numeric(tmp_path):
    site, repo, registry = _fixture(tmp_path, recorded_leaf="1.0",
                                    fresh_leaf="1.0")
    payload = CSR.run(site, repo, registry)
    assert "POINTER_NOT_NUMERIC" in _codes(payload)


def test_pointers_missing(tmp_path):
    site, repo, registry = _fixture(tmp_path, pointers="")
    payload = CSR.run(site, repo, registry)
    assert "POINTER_NOT_FOUND" not in _codes(payload)  # nothing resolved
    assert payload["violations"][0]["code"] == "POINTERS_MISSING"


def test_boolean_leaf_is_not_a_number(tmp_path):
    site, repo, registry = _fixture(tmp_path, recorded_leaf=True,
                                    fresh_leaf=2.0)
    payload = CSR.run(site, repo, registry)
    codes = _codes(payload)
    assert "POINTER_NOT_NUMERIC" in codes  # bool is not a number
    assert "CHART_NUMERAL_DRIFT" in codes  # True != 2.0 -> mismatch


# ---------------------------------------------------------------------------
# L3 seed law
# ---------------------------------------------------------------------------

def test_seed_undeclared(tmp_path):
    site, repo, registry = _fixture(tmp_path, extra_artifact=None)
    payload = CSR.run(site, repo, registry)
    assert "SEED_UNDECLARED" in _codes(payload)


def test_seed_input_missing(tmp_path):
    site, repo, registry = _fixture(
        tmp_path, extra_artifact={"input": "tools/fx.json"})
    payload = CSR.run(site, repo, registry)
    assert "SEED_INPUT_MISSING" in _codes(payload)


def test_seed_data_seeded(tmp_path):
    site, repo, registry = _fixture(
        tmp_path, extra_artifact={"input": "fx.json"})
    (repo / "fx.json").write_text("{}")
    payload = CSR.run(site, repo, registry)
    assert "SEED_UNDECLARED" not in _codes(payload)
    assert payload["charts"][0]["seed"] == "data-seeded"
    assert payload["charts"][0]["seed_disclosure"] == "input=fx.json"


def test_seed_policy_declared_unseeded(tmp_path):
    site, repo, registry = _fixture(
        tmp_path,
        extra_artifact={"seed": None,
                        "seed_policy": "deterministic-input-replay"})
    payload = CSR.run(site, repo, registry)
    assert payload["charts"][0]["seed"] == "unseeded-deterministic"
    assert "seed_policy=deterministic-input-replay" in \
        payload["charts"][0]["seed_disclosure"]
    assert payload["counts"]["violations"] == 0


# ---------------------------------------------------------------------------
# L4 reproduction — rundir mode + tolerance law
# ---------------------------------------------------------------------------

def test_clean_rundir_reproduces_exactly(tmp_path):
    site, repo, registry = _fixture(
        tmp_path, recorded_leaf=1.0, fresh_leaf=1.0,
        extra_artifact={"seed": 42})
    payload = CSR.run(site, repo, registry)
    chart = payload["charts"][0]
    assert chart["status"] == CSR.CHART_NUMERALS_REPRODUCED
    assert chart["seed"] == "pinned"
    assert chart["seed_disclosure"] == "seed=42"
    assert chart["deltas"] == ["max|delta|=0.0"]
    assert payload["counts"]["reproduced"] == 1
    assert payload["counts"]["violations"] == 0


def test_drift_is_a_violation(tmp_path):
    site, repo, registry = _fixture(
        tmp_path, recorded_leaf=1.0, fresh_leaf=2.0,
        extra_artifact={"seed": 42})
    payload = CSR.run(site, repo, registry)
    assert payload["charts"][0]["status"] == CSR.CHART_NUMERAL_DRIFT
    assert "CHART_NUMERAL_DRIFT" in _codes(payload)
    detail = payload["violations"][0]["detail"]
    assert "recorded=1.0" in detail and "fresh=2.0" in detail


def test_rel_tol_accepts_near_miss_and_exact_rejects(tmp_path):
    site, repo, registry = _fixture(
        tmp_path, recorded_leaf=1.0, fresh_leaf=1.01,
        extra_artifact={"seed": 42})
    strict = CSR.run(site, repo, registry)
    assert strict["charts"][0]["status"] == CSR.CHART_NUMERAL_DRIFT
    loose = CSR.run(site, repo, registry, rel_tol=0.01)
    assert loose["charts"][0]["status"] == CSR.CHART_NUMERALS_REPRODUCED


def test_abs_tol_boundary_is_inclusive(tmp_path):
    site, repo, registry = _fixture(
        tmp_path, recorded_leaf=1.0, fresh_leaf=1.25,
        extra_artifact={"seed": 42})
    payload = CSR.run(site, repo, registry, abs_tol=0.25)
    # |1.0 - 1.25| == 0.25 exactly in binary FP == abs_tol  ->  <= inclusive.
    # (1.01-1.0 would be 0.010000000000000009 > 0.01: a float artifact, not
    # a law violation — hence binary-exact fixture values here.)
    assert payload["charts"][0]["status"] == CSR.CHART_NUMERALS_REPRODUCED


def test_unregistered_run_is_a_violation(tmp_path):
    site, repo, _registry = _fixture(tmp_path, extra_artifact={"seed": 42})
    payload = CSR.run(site, repo, {})
    assert "REPRO_UNREGISTERED" in _codes(payload)
    assert payload["charts"][0]["status"] == CSR.REPRO_UNREGISTERED


def test_harness_error_is_a_violation(tmp_path):
    site, repo, registry = _fixture(tmp_path, extra_artifact={"seed": 42})
    (repo / "runs" / "fxrun" / "harness.py").write_text("raise SystemExit(3)\n")
    payload = CSR.run(site, repo, registry)
    assert "REPRO_HARNESS_ERROR" in _codes(payload)


# ---------------------------------------------------------------------------
# L4 reproduction — rc mode
# ---------------------------------------------------------------------------

def _rc_script(tmp_path, name, rc):
    p = tmp_path / name
    p.write_text(f"raise SystemExit({rc})\n")
    return p


def test_rc_mode_maps_check_exit_codes(tmp_path):
    site, repo, _ = _fixture(tmp_path, extra_artifact={"seed": 42})
    ok = _rc_script(repo, "ok.py", 0)
    drift = _rc_script(repo, "drift.py", 1)
    boom = _rc_script(repo, "boom.py", 2)
    base = {"mode": "rc", "cmd": []}

    clean = dict(base, cmd=[str(ok)])  # repro_chart prepends sys.executable
    payload = CSR.run(site, repo, {"fxrun": clean})
    assert payload["charts"][0]["status"] == CSR.CHART_NUMERALS_REPRODUCED
    assert payload["charts"][0]["deltas"] == ["sha-exact (checker-compared)"]

    drifted = dict(base, cmd=[str(drift)])
    payload = CSR.run(site, repo, {"fxrun": drifted})
    assert payload["charts"][0]["status"] == CSR.CHART_NUMERAL_DRIFT
    assert "CHART_NUMERAL_DRIFT" in _codes(payload)

    broken = dict(base, cmd=[str(boom)])
    payload = CSR.run(site, repo, {"fxrun": broken})
    assert payload["charts"][0]["status"] == CSR.REPRO_HARNESS_ERROR
    assert "REPRO_HARNESS_ERROR" in _codes(payload)


# ---------------------------------------------------------------------------
# Advisories
# ---------------------------------------------------------------------------

def test_unverified_chart_is_an_advisory_not_a_failure(tmp_path):
    site, repo, _reg = _fixture(tmp_path, unverified=True)
    payload = CSR.run(site, repo, {})
    assert payload["counts"]["charts"] == 0
    assert len(payload["advisories"]) == 1
    assert payload["counts"]["violations"] == 0


# ---------------------------------------------------------------------------
# CLI surface
# ---------------------------------------------------------------------------

def test_cli_json_and_exit_codes(tmp_path):
    site, repo, registry = _fixture(
        tmp_path, recorded_leaf=1.0, fresh_leaf=1.0,
        extra_artifact={"seed": 42})
    reg_file = tmp_path / "registry.json"
    reg_file.write_text(json.dumps(registry))
    common = [str(CHECKER), "--site", str(site), "--repo", str(repo),
              "--registry", str(reg_file), "--json"]
    proc = subprocess.run([sys.executable] + common,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["schema"] == CSR.SCHEMA
    assert payload["counts"]["reproduced"] == 1

    (repo / "runs" / "fxrun" / "harness.py").write_text(
        "import json\nfrom pathlib import Path\n"
        "Path(__file__).resolve().parent.joinpath('results.json')"
        ".write_text(json.dumps({'leaf': 9.0}))\n")
    proc = subprocess.run([sys.executable] + common,
                          capture_output=True, text=True)
    assert proc.returncode == 1
    payload = json.loads(proc.stdout)
    assert payload["counts"]["drifted"] == 1


# ---------------------------------------------------------------------------
# LIVE laws
# ---------------------------------------------------------------------------

def test_live_tree_reproduces_both_backed_charts():
    payload = CSR.run(CSR.SITE, CSR.REPO, CSR.CHART_REPRO)
    counts = payload["counts"]
    assert counts["charts"] == 2
    assert counts["reproduced"] == 2
    assert counts["violations"] == 0
    assert counts["advisories"] == 5  # wave 139 ratchet, unchanged
    by_run = {c["run"]: c for c in payload["charts"]}
    assert set(by_run) == {"moe-kv-slo-eval", "pass-at-k-confidence"}
    assert by_run["moe-kv-slo-eval"]["seed"] == "unseeded-deterministic"
    assert by_run["pass-at-k-confidence"]["seed"] == "data-seeded"
    for c in payload["charts"]:
        assert c["status"] == CSR.CHART_NUMERALS_REPRODUCED
        assert c["pointers_ok"] is True


def test_live_run_mutates_nothing():
    sources = [CSR.REPO / "runs" / n / "results.json"
               for n in ("moe-kv-slo-eval", "pass-at-k-confidence")]
    before = [p.read_bytes() for p in sources]
    CSR.run(CSR.SITE, CSR.REPO, CSR.CHART_REPRO)
    assert [p.read_bytes() for p in sources] == before