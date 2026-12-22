"""Behaviour tests for scripts/check_benchmark_seed_repro.py.

Convention per test_check_json_precision.py: root-level test file, importlib
unique-spec, tmp_path fixtures only, no live-census pin (anti-busywork gate).

Laws pinned:
  * SEED law — the recorded artifact seed must equal the seed constant the
    harness declares, parsed with `ast` (no execution); a computed, boolean
    or absent constant is NOT a pin.
  * TOLERANCE law — numeric leaves compare equal iff
    |a-b| <= max(abs_tol, rel_tol*max(|a|,|b|)), default EXACT; bools are not
    numbers; NaN never equals itself; inf only equals itself.
  * EXEMPT law — latency_p50_ms / latency_p95_ms /
    production_matchers_available / ladder_drift are reported, never compared.
  * MISMATCH-DETECTION law — every finding code is produced by a real
    re-run over a tmp_path fixture: SEED_MISMATCH, FRESH_SEED_MISMATCH,
    VALUE_MISMATCH, HARNESS_ERROR, NO_FRESH_ARTIFACT, MALFORMED_ARTIFACT,
    MISSING_ARTIFACT, MISSING_HARNESS, NO_RECORDED_SEED, NO_HARNESS_SEED,
    and the timeout path.
  * ISOLATION law — a check run mutates nothing under the repo.
  * REGISTRY law — every registered benchmark names an existing run
    directory, harness and artifact, and each records a seed its harness
    declares; one fast registered benchmark reproduces end to end.
  * CLI law — rc 0 clean, 1 with findings, 2 on bad tolerance / unknown id;
    --list and --json contracts.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "scripts" / "check_benchmark_seed_repro.py"


def _load():
    spec = importlib.util.spec_from_file_location("check_benchmark_seed_repro", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


BR = _load()


# --------------------------------------------------------------- fixtures

def _harness(tmp_path: Path, name: str, body: str) -> Path:
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return p


def _make_run(runs: Path, name: str, harness_body: str, artifact: str | None,
              script: str = "eval_x.py") -> dict:
    """A one-benchmark run directory under a tmp `runs` root."""
    d = runs / name
    d.mkdir(parents=True)
    (d / script).write_text(harness_body, encoding="utf-8")
    if artifact is not None:
        (d / "results.json").write_text(artifact, encoding="utf-8")
    return {"id": name, "run": name, "script": script, "mode": "out"}


CLEAN_HARNESS = """
import json, sys
from pathlib import Path
SEED = 42
def main():
    out = Path(sys.argv[sys.argv.index("--out") + 1])
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps({"seed": SEED, "acc": 0.5}))
main()
"""


def _check(monkeypatch, tmp_path: Path, spec: dict, **kw) -> dict:
    monkeypatch.setattr(BR, "RUNS", tmp_path / "runs")
    return BR.check_benchmark(spec, **kw)


# ------------------------------------------------------------- seed parsing

def test_harness_seed_reads_only_integer_literals(tmp_path):
    ok = _harness(tmp_path, "ok.py", "SEED = 42\n")
    assert BR.harness_seed(ok) == 42
    alt = _harness(tmp_path, "alt.py", "DEFAULT_SEED = 20261218\n")
    assert BR.harness_seed(alt) == 20261218
    computed = _harness(tmp_path, "computed.py", "SEED = 40 + 2\n")
    assert BR.harness_seed(computed) is None, "a computed seed is not a pin"
    boolean = _harness(tmp_path, "bool.py", "SEED = True\n")
    assert BR.harness_seed(boolean) is None, "True is not a seed"
    absent = _harness(tmp_path, "absent.py", "X = 1\n")
    assert BR.harness_seed(absent) is None
    broken = _harness(tmp_path, "broken.py", "def (:\n")
    assert BR.harness_seed(broken) is None, "a syntax error must not raise"


def test_harness_seed_ignores_function_local_constants(tmp_path):
    p = _harness(tmp_path, "local.py", "def f():\n    SEED = 7\n    return SEED\n")
    assert BR.harness_seed(p) is None, "only a module-level pin counts"


# ----------------------------------------------------------- tolerance law

def test_numbers_close_is_exact_by_default_and_honours_tolerances():
    assert BR.numbers_close(0.5, 0.5, 0.0, 0.0)
    assert not BR.numbers_close(0.5, 0.5000001, 0.0, 0.0)
    assert BR.numbers_close(0.5, 0.5000001, 0.0, 1e-6)
    assert BR.numbers_close(100.0, 101.0, 0.0, 0.02)
    assert not BR.numbers_close(100.0, 103.0, 0.0, 0.02)
    assert BR.numbers_close(1.0, 1.4, 0.5, 0.0), "abs_tol applies when it is the larger bound"
    assert BR.numbers_close(0.0, 0.0, 0.0, 0.0)
    assert not BR.numbers_close(-1.0, 1.0, 0.0, 0.0)


def test_nan_never_matches_and_inf_matches_only_itself():
    nan = float("nan")
    assert not BR.numbers_close(nan, nan, 0.0, 0.0)
    assert not BR.numbers_close(nan, 1.0, 1e9, 1e9)
    assert BR.numbers_close(float("inf"), float("inf"), 0.0, 0.0)
    assert not BR.numbers_close(float("inf"), float("-inf"), 1e9, 1e9)


def test_bool_is_not_a_number_so_a_flipped_flag_is_a_diff():
    assert BR.diff_paths({"ok": True}, {"ok": False}) == [".ok (True vs False)"]
    assert BR.diff_paths({"n": 1}, {"n": True}) == [".n (1 vs True)"], \
        "True must not compare equal to 1"


def test_diff_paths_reports_shape_and_value_differences():
    assert BR.diff_paths({"a": {"b": 1}}, {"a": {"b": 2}}) == [".a.b (1 vs 2)"]
    assert BR.diff_paths({"a": 1}, {}) == [".a (only in the committed file)"]
    assert BR.diff_paths({}, {"a": 1}) == [".a (only in the fresh run)"]
    assert BR.diff_paths([1, 2], [1]) == [" (length 2 vs 1)"]
    assert BR.diff_paths([1, 2], [1, 3]) == ["[1] (2 vs 3)"]
    assert BR.diff_paths({"a": 1}, {"a": 1}) == []


def test_exempt_fields_are_skipped_but_reported():
    old = {"headline": {"latency_p95_ms": 3.0, "acc": 0.9},
           "scope": {"production_matchers_available": True, "ladder_drift": {"live_rungs": 9}}}
    new = {"headline": {"latency_p95_ms": 9.0, "acc": 0.9},
           "scope": {"production_matchers_available": False, "ladder_drift": {"live_rungs": 0}}}
    assert BR.diff_paths(old, new) == []
    notes = BR.exempt_report(old, new)
    assert len(notes) == 3
    assert any("latency_p95_ms" in n for n in notes)
    assert any("production_matchers_available" in n for n in notes)
    assert any("ladder_drift" in n for n in notes)


def test_exempt_skip_does_not_hide_a_real_diff_beside_it():
    old = {"headline": {"latency_p95_ms": 3.0, "acc": 0.9}}
    new = {"headline": {"latency_p95_ms": 9.0, "acc": 0.1}}
    assert BR.diff_paths(old, new) == [".headline.acc (0.9 vs 0.1)"]


# --------------------------------------------- mismatch detection (real runs)

def test_clean_benchmark_reproduces(monkeypatch, tmp_path):
    runs = tmp_path / "runs"
    spec = _make_run(runs, "clean", CLEAN_HARNESS,
                     json.dumps({"seed": 42, "acc": 0.5}))
    row = _check(monkeypatch, tmp_path, spec)
    assert row["findings"] == []
    assert row["status"] == "reproduced"
    assert row["recorded_seed"] == row["harness_seed"] == row["fresh_seed"] == 42


def test_value_drift_is_detected(monkeypatch, tmp_path):
    runs = tmp_path / "runs"
    drifted = CLEAN_HARNESS.replace('"acc": 0.5', '"acc": 0.4')
    spec = _make_run(runs, "drift", drifted, json.dumps({"seed": 42, "acc": 0.5}))
    row = _check(monkeypatch, tmp_path, spec)
    assert [f[0] for f in row["findings"]] == [BR.VALUE_MISMATCH]
    assert ".acc" in row["findings"][0][1]


def test_tolerance_absorbs_small_drift_only_when_asked(monkeypatch, tmp_path):
    runs = tmp_path / "runs"
    drifted = CLEAN_HARNESS.replace('"acc": 0.5', '"acc": 0.5004')
    spec = _make_run(runs, "tol", drifted, json.dumps({"seed": 42, "acc": 0.5}))
    assert _check(monkeypatch, tmp_path, spec)["findings"], "default tolerance is exact"
    loosened = _check(monkeypatch, tmp_path, spec, rel_tol=1e-3)
    assert loosened["findings"] == []
    assert loosened["status"] == "reproduced"


def test_artifact_seed_disagreeing_with_harness_is_caught_without_running(monkeypatch, tmp_path):
    runs = tmp_path / "runs"
    spec = _make_run(runs, "mismatch", CLEAN_HARNESS, json.dumps({"seed": 43, "acc": 0.5}))
    row = _check(monkeypatch, tmp_path, spec)
    assert [f[0] for f in row["findings"]] == [BR.SEED_MISMATCH]
    assert "43" in row["findings"][0][1] and "42" in row["findings"][0][1]


def test_harness_that_runs_a_different_seed_than_it_declares_is_caught(monkeypatch, tmp_path):
    """The harness LIES: declares SEED = 42, writes seed 99 into its artifact."""
    runs = tmp_path / "runs"
    liar = CLEAN_HARNESS.replace('"seed": SEED', '"seed": 99')
    spec = _make_run(runs, "liar", liar, json.dumps({"seed": 42, "acc": 0.5}))
    row = _check(monkeypatch, tmp_path, spec)
    codes = [f[0] for f in row["findings"]]
    assert BR.FRESH_SEED_MISMATCH in codes
    assert row["fresh_seed"] == 99
    # The lie also shows up as a value diff on the seed leaf itself.
    assert BR.VALUE_MISMATCH in codes


def test_harness_crash_is_a_finding_not_an_exception(monkeypatch, tmp_path):
    runs = tmp_path / "runs"
    spec = _make_run(runs, "boom", "SEED = 42\nraise SystemExit(3)\n",
                     json.dumps({"seed": 42}))
    row = _check(monkeypatch, tmp_path, spec)
    assert [f[0] for f in row["findings"]] == [BR.HARNESS_ERROR]
    assert "exit 3" in row["findings"][0][1]


def test_harness_writing_no_artifact_is_a_finding(monkeypatch, tmp_path):
    runs = tmp_path / "runs"
    silent = "import sys\nSEED = 42\nsys.exit(0)\n"
    spec = _make_run(runs, "silent", silent, json.dumps({"seed": 42}))
    assert [f[0] for f in _check(monkeypatch, tmp_path, spec)["findings"]] == [BR.NO_FRESH_ARTIFACT]


def test_malformed_committed_artifact_is_a_finding(monkeypatch, tmp_path):
    runs = tmp_path / "runs"
    spec = _make_run(runs, "bad", CLEAN_HARNESS, "{oops}")
    assert [f[0] for f in _check(monkeypatch, tmp_path, spec)["findings"]] == [BR.MALFORMED_ARTIFACT]


def test_missing_artifact_and_missing_harness_are_findings(monkeypatch, tmp_path):
    runs = tmp_path / "runs"
    no_artifact = _make_run(runs, "noart", CLEAN_HARNESS, None)
    assert [f[0] for f in _check(monkeypatch, tmp_path, no_artifact)["findings"]] == \
        [BR.MISSING_ARTIFACT]
    no_harness = {"id": "noharn", "run": "noharn", "script": "absent.py", "mode": "out"}
    (runs / "noharn").mkdir()
    (runs / "noharn" / "results.json").write_text(json.dumps({"seed": 42}), encoding="utf-8")
    assert [f[0] for f in _check(monkeypatch, tmp_path, no_harness)["findings"]] == \
        [BR.MISSING_HARNESS]


def test_unseeded_artifact_and_unpinned_harness_are_findings(monkeypatch, tmp_path):
    runs = tmp_path / "runs"
    unseeded = _make_run(runs, "unseeded", CLEAN_HARNESS, json.dumps({"acc": 0.5}))
    assert [f[0] for f in _check(monkeypatch, tmp_path, unseeded)["findings"]] == \
        [BR.NO_RECORDED_SEED]
    unpinned = _make_run(runs, "unpinned", CLEAN_HARNESS.replace("SEED = 42\n", ""),
                         json.dumps({"seed": 42, "acc": 0.5}))
    assert [f[0] for f in _check(monkeypatch, tmp_path, unpinned)["findings"]] == \
        [BR.NO_HARNESS_SEED]


def test_timeout_is_a_finding(monkeypatch, tmp_path):
    runs = tmp_path / "runs"
    slow = "import time\nSEED = 42\ntime.sleep(30)\n"
    spec = _make_run(runs, "slow", slow, json.dumps({"seed": 42}))
    monkeypatch.setattr(BR, "HARNESS_TIMEOUT_S", 1)
    row = _check(monkeypatch, tmp_path, spec)
    assert [f[0] for f in row["findings"]] == [BR.HARNESS_ERROR]
    assert "timeout" in row["findings"][0][1]


# ------------------------------------------------------------ isolation law

def test_check_run_mutates_nothing_under_the_repo(monkeypatch, tmp_path):
    runs = tmp_path / "runs"
    spec = _make_run(runs, "iso", CLEAN_HARNESS, json.dumps({"seed": 42, "acc": 0.5}))
    before = {p: p.read_bytes() for p in runs.rglob("*") if p.is_file()}
    _check(monkeypatch, tmp_path, spec)
    after = {p: p.read_bytes() for p in runs.rglob("*") if p.is_file()}
    assert before == after, "a check run must not write into the run directory"


# ------------------------------------------------------------- registry law

def test_registry_is_well_formed_and_self_consistent():
    ids = [s["id"] for s in BR.BENCHMARKS]
    assert len(ids) == len(set(ids)), f"duplicate benchmark ids: {ids}"
    for spec in BR.BENCHMARKS:
        run_dir = BR.RUNS / spec["run"]
        assert run_dir.is_dir(), f"{spec['id']}: missing run dir {run_dir}"
        harness = run_dir / spec["script"]
        assert harness.is_file(), f"{spec['id']}: missing harness {harness}"
        artifact = run_dir / "results.json"
        assert artifact.is_file(), f"{spec['id']}: missing artifact {artifact}"
        assert spec["mode"] in {"out", "outfile", "rundir"}
        recorded = BR.recorded_seed(json.loads(artifact.read_text(encoding="utf-8")))
        derived = BR.harness_seed(harness)
        assert isinstance(recorded, int) and not isinstance(recorded, bool), \
            f"{spec['id']}: artifact records no integer seed"
        assert recorded == derived, \
            f"{spec['id']}: artifact seed {recorded} != harness seed {derived}"


def test_a_registered_benchmark_reproduces_end_to_end():
    """One real re-run, not a mock: the cheapest registered benchmark."""
    spec = next(s for s in BR.BENCHMARKS if s["id"] == "coordinate-ruler")
    row = BR.check_benchmark(spec)
    assert row["findings"] == [], row["findings"]
    assert row["status"] == "reproduced"


# ----------------------------------------------------------------- CLI law

def test_cli_reports_rc_1_when_a_fixture_benchmark_fails(monkeypatch, tmp_path, capsys):
    runs = tmp_path / "runs"
    spec = _make_run(runs, "clidrift", CLEAN_HARNESS.replace('"acc": 0.5', '"acc": 0.4'),
                     json.dumps({"seed": 42, "acc": 0.5}))
    monkeypatch.setattr(BR, "RUNS", runs)
    monkeypatch.setattr(BR, "BENCHMARKS", [spec])
    assert BR.main([]) == 1
    assert "VALUE_MISMATCH" in capsys.readouterr().out
    assert BR.main(["--json"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["benchmarks"][0]["findings"][0][0] == BR.VALUE_MISMATCH


def test_cli_reports_rc_0_when_a_fixture_benchmark_reproduces(monkeypatch, tmp_path, capsys):
    runs = tmp_path / "runs"
    spec = _make_run(runs, "cliok", CLEAN_HARNESS, json.dumps({"seed": 42, "acc": 0.5}))
    monkeypatch.setattr(BR, "RUNS", runs)
    monkeypatch.setattr(BR, "BENCHMARKS", [spec])
    assert BR.main([]) == 0
    assert "REPRODUCED" in capsys.readouterr().out


def test_cli_rejects_bad_tolerance_and_unknown_id(capsys):
    assert BR.main(["--abs-tol", "-1"]) == 2
    assert BR.main(["--rel-tol", "nan"]) == 2
    assert BR.main(["--only", "no-such-benchmark"]) == 2
    assert "usage error" in capsys.readouterr().err


def test_cli_list_names_every_registered_benchmark(capsys):
    assert BR.main(["--list"]) == 0
    out = capsys.readouterr().out
    for spec in BR.BENCHMARKS:
        assert spec["id"] in out
        assert spec["run"] in out


def test_script_runs_as_a_subprocess_and_exits_zero():
    proc = subprocess.run([sys.executable, str(TOOL), "--only", "coordinate-ruler"],
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr
    assert "1 reproduced" in proc.stdout
