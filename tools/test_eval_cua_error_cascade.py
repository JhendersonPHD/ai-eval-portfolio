"""Wave 256 pins — eval_cua_error_cascade.py (cuaec:).

17 deterministic offline pins: fixture envelope/census laws,
divergence law, recovery law (+ re-aligned-but-short edge),
per-model stats, pooled + histogram + kinds census, determinism +
md hash envelope, MD structure/zero-CDN, bad_jsonl/rows, field
laws (row/task_id/model/steps), outcome laws, container codes
(duplicate/name/min_recovery), gate inclusive law, rc law via
main, CLI flags, sort law, zero-divergence law, runner child.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import eval_cua_error_cascade as cuaec  # noqa: E402

FIXTURE = os.path.join(HERE, "eval_cua_error_cascade_example.jsonl")

SEARCH = ["click_search", "type_query", "press_enter", "read_result"]
FORM = ["open_form", "fill_name", "fill_email", "submit"]
NAV = ["click_menu", "click_settings", "toggle_dark"]

# Fixture ground truth (recomputed independently in test_02):
# (task_id, model, first_divergence, kind, recovered, cascade_length,
#  outcome) sorted by (model, task_id).
TRAJ_GT = [
    ("a-t01", "agent-a", 2, "substitution", False, 3, "fail"),
    ("a-t02", "agent-a", None, "none", False, None, "pass"),
    ("a-t03", "agent-a", 4, "extension", False, 1, "fail"),
    ("a-t04", "agent-a", 1, "substitution", True, 4, "fail"),
    ("a-t05", "agent-a", 0, "substitution", True, 4, "fail"),
    ("b-t01", "agent-b", None, "none", False, None, "pass"),
    ("b-t02", "agent-b", 2, "truncation", False, 2, "fail"),
    ("b-t03", "agent-b", None, "none", False, None, "pass"),
    ("b-t04", "agent-b", 3, "substitution", False, 1, "fail"),
    ("b-t05", "agent-b", 1, "substitution", True, 3, "fail"),
    ("b-t06", "agent-b", 1, "substitution", True, 3, "fail"),
]


def _fixture_text() -> str:
    with open(FIXTURE, encoding="utf-8") as fh:
        return fh.read()


def _env():
    return cuaec.run(_fixture_text())[0]


def _doc() -> str:
    return cuaec.run(_fixture_text())[1]


def _row(task_id, model, expected, actual, outcome=None) -> str:
    r = {"task_id": task_id, "model": model,
         "expected": expected, "actual": actual}
    if outcome is not None:
        r["outcome"] = outcome
    return json.dumps(r) + "\n"


def _code(text, **kw):
    try:
        cuaec.run(text, **kw)
    except cuaec.CuaecError as exc:
        return exc.code
    return None


def test_01_fixture_envelope():
    env, doc = cuaec.run(_fixture_text())
    assert env["schema"] == "l3-portfolio/cua-error-cascade/v1"
    assert env["prefix"] == "cuaec"
    assert env["benchmark"] == "cua-error-cascade"
    assert env["census"] == {"n_rows": 11, "n_models": 2}
    assert env["thresholds"] == {"min_recovery": 0.5}
    assert env["verdict"] == "PASS"
    assert len(env["md_sha256"]) == 64
    assert doc.startswith("# CUA Error Cascade Report")


def test_02_divergence_law():
    trajs = _env()["trajectories"]
    assert len(trajs) == len(TRAJ_GT)
    for t, (tid, mdl, fd, kind, rec, casc, out) in zip(trajs, TRAJ_GT):
        assert t["task_id"] == tid, (t, tid)
        assert t["model"] == mdl
        assert t["first_divergence"] == fd, (t, fd)
        assert t["kind"] == kind, (t, kind)
        assert t["recovered"] is rec, (t, rec)
        assert t["cascade_length"] == casc, (t, casc)
        assert t["outcome"] == out


def test_03_recovery_law():
    env = _env()
    p = env["pooled"]
    assert p["n"] == 11
    assert p["n_diverged"] == 8
    assert p["n_recovered"] == 4
    assert abs(p["recovery_rate"] - 0.5) < 1e-12
    recovered = [t["task_id"] for t in env["trajectories"]
                 if t["recovered"]]
    assert recovered == ["a-t04", "a-t05", "b-t05", "b-t06"]
    # edge: re-aligned on the overlap window but short of golden ->
    # recovered under the overlap-suffix law.
    edge = _row("e1", "m", ["a", "b", "c", "d"], ["a", "x", "c"])
    t = cuaec.run(edge)[0]["trajectories"][0]
    assert t["first_divergence"] == 1
    assert t["recovered"] is True
    assert t["cascade_length"] == 3


def test_04_per_model_stats():
    env = _env()
    assert [m["model"] for m in env["models"]] == ["agent-a", "agent-b"]
    a, b = env["models"]
    assert a["n"] == 5 and a["n_diverged"] == 4 and a["n_recovered"] == 2
    assert abs(a["divergence_rate"] - 0.8) < 1e-12
    assert abs(a["recovery_rate"] - 0.5) < 1e-12
    assert abs(a["mean_first_divergence"] - 1.75) < 1e-12
    assert abs(a["median_first_divergence"] - 1.5) < 1e-12
    assert abs(a["mean_cascade_length"] - 3.0) < 1e-12
    assert b["n"] == 6 and b["n_diverged"] == 4 and b["n_recovered"] == 2
    assert abs(b["divergence_rate"] - 4.0 / 6.0) < 1e-12
    assert abs(b["recovery_rate"] - 0.5) < 1e-12
    assert abs(b["mean_first_divergence"] - 1.75) < 1e-12
    assert abs(b["median_first_divergence"] - 1.5) < 1e-12
    assert abs(b["mean_cascade_length"] - 2.25) < 1e-12


def test_05_pooled_histogram_kinds():
    env = _env()
    p = env["pooled"]
    assert abs(p["divergence_rate"] - 8.0 / 11.0) < 1e-12
    assert abs(p["mean_first_divergence"] - 1.75) < 1e-12
    assert abs(p["median_first_divergence"] - 1.5) < 1e-12
    assert abs(p["mean_cascade_length"] - 2.625) < 1e-12
    assert env["kinds"] == {"substitution": 6, "truncation": 1,
                            "extension": 1, "none": 3}
    assert env["first_divergence_histogram"] == [
        {"step": 0, "count": 1}, {"step": 1, "count": 3},
        {"step": 2, "count": 2}, {"step": 3, "count": 1},
        {"step": 4, "count": 1}, {"step": None, "count": 3}]


def test_06_determinism_and_hash():
    env1, doc1 = cuaec.run(_fixture_text())
    env2, doc2 = cuaec.run(_fixture_text())
    assert doc1 == doc2
    assert env1 == env2
    assert env1["md_sha256"] == \
        hashlib.sha256(doc1.encode("utf-8")).hexdigest()


def test_07_md_structure():
    doc = _doc()
    assert doc.startswith(
        "# CUA Error Cascade Report \u2014 cua-error-cascade")
    for heading in ("## Pooled summary", "## Per-model summary",
                    "## First-divergence step histogram",
                    "## Divergence kinds", "## Trajectory detail"):
        assert heading in doc, heading
    assert "verdict: **PASS**" in doc
    assert "_Legend:" in doc
    assert "agent-a" in doc and "agent-b" in doc
    assert "(clean, no divergence)" in doc
    assert "<script" not in doc
    assert "<a href" not in doc
    assert "http" not in doc
    assert doc.endswith("\n")


def test_08_bad_jsonl_rows():
    assert _code("not json\n") == "bad_jsonl"
    assert _code("[1, 2]\n") == "bad_jsonl"
    assert _code("") == "bad_rows"
    assert _code("\n\n   \n") == "bad_rows"
    assert _code(_fixture_text()) is None


def test_09_field_laws():
    missing = json.dumps({"task_id": "x", "model": "m",
                          "expected": SEARCH}) + "\n"
    assert _code(missing) == "bad_row"
    assert _code(_row("", "m", SEARCH, SEARCH)) == "bad_task_id"
    assert _code(_row(5, "m", SEARCH, SEARCH)) == "bad_task_id"
    assert _code(_row("x", "  ", SEARCH, SEARCH)) == "bad_model"
    assert _code(_row("x", "m", "click", SEARCH)) == "bad_steps"
    assert _code(_row("x", "m", [1, 2], SEARCH)) == "bad_steps"
    assert _code(_row("x", "m", SEARCH, "nope")) == "bad_steps"
    assert _code(_row("x", "m", SEARCH, SEARCH)) is None


def test_10_outcome_laws():
    assert _code(_row("x", "m", SEARCH, SEARCH, "maybe")) == "bad_outcome"
    assert _code(_row("x", "m", SEARCH, ["wrong"], "pass")) \
        == "bad_outcome"
    assert _code(_row("x", "m", SEARCH, SEARCH, "pass")) is None
    assert _code(_row("x", "m", SEARCH, ["wrong"], "fail")) is None


def test_11_container_codes():
    dup = (_row("x", "m", SEARCH, SEARCH)
           + _row("x", "m", FORM, FORM))
    assert _code(dup) == "bad_duplicate"
    assert _code(_row("x", "m", SEARCH, SEARCH)
                 + _row("y", "m", FORM, FORM)) is None
    assert _code(_fixture_text(), name="") == "bad_name"
    assert _code(_fixture_text(), name=7) == "bad_name"
    assert _code(_fixture_text(), min_recovery=1.5) == "bad_min_recovery"
    assert _code(_fixture_text(), min_recovery=-0.1) == "bad_min_recovery"
    assert _code(_fixture_text(), min_recovery="x") == "bad_min_recovery"


def test_12_gate_inclusive():
    assert cuaec.run(_fixture_text(), min_recovery=0.5)[0]["verdict"] \
        == "PASS"
    assert cuaec.run(_fixture_text(),
                     min_recovery=0.5 - 1e-12)[0]["verdict"] == "PASS"
    assert cuaec.run(_fixture_text(),
                     min_recovery=0.5 + 2e-12)[0]["verdict"] == "FAIL"
    env_hi = cuaec.run(_fixture_text(), min_recovery=0.75)[0]
    assert env_hi["verdict"] == "FAIL"
    assert env_hi["thresholds"] == {"min_recovery": 0.75}


def test_13_rc_law():
    with tempfile.TemporaryDirectory() as td:
        bad = os.path.join(td, "bad.jsonl")
        with open(bad, "w", encoding="utf-8") as fh:
            fh.write("nope\n")
        buf = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(buf), \
                contextlib.redirect_stderr(err):
            assert cuaec.main([FIXTURE]) == 0
            assert cuaec.main([FIXTURE, "--min-recovery",
                               "0.75"]) == 3
            assert cuaec.main([FIXTURE, "--min-recovery", "0.75",
                               "--fail-on-verdict"]) == 4
            assert cuaec.main([os.path.join(td, "missing.jsonl")]) == 2
            assert cuaec.main([bad]) == 2
        assert "cuaec:" in err.getvalue()


def test_14_cli_flags():
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert cuaec.main([FIXTURE, "--json"]) == 0
    env = json.loads(buf.getvalue())
    assert env["prefix"] == "cuaec"
    assert env["benchmark"] == "cua-error-cascade"
    buf2 = io.StringIO()
    with contextlib.redirect_stdout(buf2):
        assert cuaec.main([FIXTURE, "--json", "--name",
                           "custom-cascade"]) == 0
    assert json.loads(buf2.getvalue())["benchmark"] == "custom-cascade"
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "cascade.md")
        with contextlib.redirect_stdout(io.StringIO()):
            assert cuaec.main([FIXTURE, "--out", out]) == 0
        with open(out, encoding="utf-8") as fh:
            assert fh.read() == _doc()


def test_15_sort_law():
    lines = _fixture_text().splitlines()
    env_a, doc_a = cuaec.run(_fixture_text())
    env_b, doc_b = cuaec.run("\n".join(reversed(lines)) + "\n")
    assert env_a == env_b
    assert doc_a == doc_b
    ids = [(t["model"], t["task_id"]) for t in env_a["trajectories"]]
    assert ids == sorted(ids)


def test_16_zero_divergence():
    text = (_row("c1", "m", SEARCH, SEARCH)
            + _row("c2", "m", FORM, FORM))
    env, doc = cuaec.run(text)
    p = env["pooled"]
    assert p["n_diverged"] == 0
    assert p["recovery_rate"] == 0.0
    assert p["mean_first_divergence"] == 0.0
    assert p["median_first_divergence"] == 0.0
    assert p["mean_cascade_length"] == 0.0
    assert env["verdict"] == "FAIL"
    assert env["first_divergence_histogram"] == \
        [{"step": None, "count": 2}]
    assert env["kinds"] == {"substitution": 0, "truncation": 0,
                            "extension": 0, "none": 2}
    assert "(clean)" in doc


def test_17_runner_child():
    if os.environ.get("CUAEC_PINS_CHILD") == "1":
        return
    env = dict(os.environ, CUAEC_PINS_CHILD="1")
    proc = subprocess.run([sys.executable, os.path.abspath(__file__)],
                          capture_output=True, text=True, env=env)
    assert proc.returncode == 0, proc.stdout[-500:] + proc.stderr[-500:]
    assert "17 passed" in proc.stdout


if __name__ == "__main__":
    if os.environ.get("CUAEC_PINS_CHILD") != "1":
        env = dict(os.environ, CUAEC_PINS_CHILD="1")
        proc = subprocess.run([sys.executable, os.path.abspath(__file__)],
                              capture_output=True, text=True, env=env)
        print(proc.stdout, end="")
        print(proc.stderr, end="")
        sys.exit(proc.returncode)
    tests = [(n, f) for n, f in sorted(globals().items())
             if n.startswith("test_") and callable(f)]
    failures = []
    for name, fn in tests:
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            failures.append((name, exc))
            print("FAIL %s: %s" % (name, exc))
        else:
            print("ok   %s" % name)
    print("%d passed, %d failed" % (len(tests) - len(failures),
                                    len(failures)))
    sys.exit(1 if failures else 0)