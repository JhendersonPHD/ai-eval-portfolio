#!/usr/bin/env python3
"""Pins for dataset_contamination_matrix.py — wave 246. 17 tests, standalone
or pytest. Child-env guard: DCM_PINS_CHILD=1."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dataset_contamination_matrix as m

FIXTURE = Path(__file__).resolve().parent / "dataset_contamination_matrix_example.jsonl"
TOOL = FIXTURE.parent / "dataset_contamination_matrix.py"
CODES = ("bad_json", "bad_record", "empty_input", "empty_prompt",
         "empty_corpora", "bad_corpora_map", "bad_threshold",
         "bad_max_contaminated")


def _rec(name="r1", prompt="alpha beta gamma delta", corpora=None):
    if corpora is None:
        corpora = {"c1": "alpha beta gamma delta epsilon"}
    return {"name": name, "prompt": prompt, "corpora": corpora}


def _jsonl(*recs):
    return "\n".join(json.dumps(r) for r in recs) + "\n"


def _kinds(env):
    return sorted({v["kind"] for v in env["violations"]})


def test_01_fixture_census_counts_worst():
    env, md = m.run(FIXTURE.read_text())
    assert env["schema"] == m.SCHEMA and env["prefix"] == m.PREFIX
    assert env["census"] == {"n_prompts": 4, "n_corpora": 2, "n_pairs": 8}
    assert env["corpora_sorted"] == ["book-corpus", "web-corpus"]
    assert env["counts"] == {"clean": 4, "light": 1, "contaminated": 3}
    assert env["worst_pair"]["name"] == "gsm8k-style-02"
    assert env["worst_pair"]["corpus"] == "book-corpus"
    assert abs(env["worst_pair"]["max_ge2"] - 200.0 / 3.0) < 1e-9
    assert env["verdict"] == "FAIL"
    assert env["thresholds"] == {"threshold": 10.0, "max_contaminated": 0}
    assert env["md_sha256"] == hashlib.sha256(md.encode()).hexdigest()


def test_02_record_sort_law():
    env, _ = m.run(FIXTURE.read_text())     # fixture records are shuffled
    names = [r["name"] for r in env["records"]]
    assert names == sorted(names) == ["code-task-03", "derivative-task-05",
                                      "gsm8k-style-02", "math-word-problem-01"]


def test_03_worst_tie_law():
    rec = _rec(prompt="shared prompt tokens here",
               corpora={"c1": "shared prompt tokens here"})
    env, _ = m.run(_jsonl(_rec(name="zzz-task", prompt=rec["prompt"],
                               corpora=rec["corpora"]),
                          _rec(name="aaa-task", prompt=rec["prompt"],
                               corpora=rec["corpora"])))
    assert env["worst_pair"]["name"] == "aaa-task"


def test_04_tokenizer_ngram_laws():
    assert m.tokenize("A train travels 90 km in 1.5 hours.") == \
        ["a", "train", "travels", "90", "km", "in", "1", "5", "hours"]
    assert m.tokenize("n-gram") == ["n", "gram"]
    assert m.ngrams(["a", "b", "c"], 2) == {("a", "b"), ("b", "c")}
    assert len(m.ngrams(["a", "b", "a", "b"], 2)) == 2   # distinct law


def test_05_pair_detail_law():
    d, mg2, v = m.pair_detail(
        "A train travels 90 km in 1.5 hours. What is its average speed?",
        "A train travels 90 km in 1.5 hours along a straight track.", 10.0)
    assert sorted(d) == ["1", "2", "3", "4"]
    assert d["1"]["total"] == 14
    assert d["2"]["matched"] == 8 and d["2"]["total"] == 13
    assert abs(d["2"]["pct"] - 8.0 / 13.0 * 100.0) < 1e-9
    assert mg2 == d["2"]["pct"] and v == "contaminated"


def test_06_verdict_laws():
    _, _, v = m.pair_detail("alpha beta gamma", "delta epsilon zeta", 10.0)
    assert v == "clean"
    p = " ".join("w%d" % i for i in range(11))          # 10 bigrams
    c = "w0 w1 " + " ".join("b%d" % i for i in range(10))
    _, mg2, v = m.pair_detail(p, c, 10.0)
    assert abs(mg2 - 10.0) < 1e-9 and v == "contaminated"   # >= law
    _, _, v = m.pair_detail(
        "Compute the derivative of x squared and simplify the result "
        "step by step.",
        "The derivative rules include the power rule for polynomials.", 10.0)
    assert v == "light"                                    # 9.09 < 10


def test_07_empty_laws():
    env, _ = m.run(_jsonl(_rec(prompt="!!!")))
    assert _kinds(env) == ["empty_prompt"] and env["census"]["n_pairs"] == 0
    env, _ = m.run(_jsonl(_rec(corpora={})))
    assert _kinds(env) == ["empty_corpora"] and env["census"]["n_pairs"] == 0
    env, _ = m.run(_jsonl(_rec(corpora={"c1": "!!!"})))
    p = env["records"][0]["pairs"][0]
    assert all(p["overlaps"][k]["pct"] == 0.0 for k in ("1", "2", "3", "4"))
    assert p["verdict"] == "clean" and env["violations"] == []
    env, _ = m.run(_jsonl(_rec(name="r1", corpora={"c1": "alpha beta"}),
                          _rec(name="r2", corpora={"c2": "gamma delta"})))
    assert env["corpora_sorted"] == ["c1", "c2"]
    assert env["census"]["n_pairs"] == 2
    assert [p["corpus"] for p in env["records"][0]["pairs"]] == ["c1"]


def test_08_container_laws():
    env, _ = m.run("{oops\n")
    assert _kinds(env) == ["bad_json"]
    env, _ = m.run("[1]\n")
    assert _kinds(env) == ["bad_record"]
    env, _ = m.run(_jsonl(_rec(name="")))
    assert _kinds(env) == ["bad_record"]
    env, _ = m.run("")
    assert _kinds(env) == ["empty_input"]
    env, _ = m.run("   \n")
    assert _kinds(env) == ["empty_input"]
    env, _ = m.run(_jsonl(_rec(corpora={"": "x"})))
    assert _kinds(env) == ["bad_corpora_map"]
    env, _ = m.run(_jsonl(_rec(corpora={"c1": 5})))
    assert _kinds(env) == ["bad_corpora_map"]
    for kw in ({"threshold": -1.0}, {"threshold": "x"},
               {"max_contaminated": -1}, {"max_contaminated": 1.5}):
        try:
            m.run(_jsonl(_rec()), **kw)
            assert False, kw
        except m.DcmError as exc:
            assert exc.code == ("bad_threshold" if "threshold" in kw
                                else "bad_max_contaminated")


def test_09_all_codes_reachable():
    seen = set()
    for text in ("{oops\n", "[1]\n", "", _jsonl(_rec(prompt="!!!")),
                 _jsonl(_rec(corpora={})), _jsonl(_rec(corpora={"c1": 5}))):
        seen.update(_kinds(m.run(text)[0]))
    for kw in ({"threshold": -1.0}, {"max_contaminated": -1}):
        try:
            m.run(_jsonl(_rec()), **kw)
        except m.DcmError as exc:
            seen.add(exc.code)
    assert seen == set(CODES), set(CODES) - seen


def test_10_determinism():
    a1, s1 = m.run(FIXTURE.read_text())
    a2, s2 = m.run(FIXTURE.read_text())
    assert a1 == a2 and s1 == s2


def test_11_inclusive_gate_law():
    env, _ = m.run(FIXTURE.read_text())
    assert env["verdict"] == "FAIL"
    env, _ = m.run(FIXTURE.read_text(), max_contaminated=3)
    assert env["verdict"] == "PASS"
    env, _ = m.run(FIXTURE.read_text(), threshold=100.0)
    assert env["counts"]["contaminated"] == 0
    assert env["verdict"] == "PASS"


def test_12_rc_laws():
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "fx.jsonl"
        p.write_text(FIXTURE.read_text())
        assert m.main([str(p)]) == 3
        assert m.main([str(p), "--fail-on-verdict"]) == 4
        assert m.main([str(p), "--max-contaminated", "3"]) == 0
        bad = Path(td) / "viol.jsonl"
        bad.write_text(_jsonl(_rec(prompt="!!!")))
        assert m.main([str(bad)]) == 2
        assert m.main([str(Path(td) / "missing.jsonl")]) == 2
        assert m.main([str(p), "--threshold", "-1"]) == 2


def test_13_md_structure():
    _, md = m.run(FIXTURE.read_text())
    assert md.startswith("# Dataset contamination n-gram matrix report")
    assert "## Overlap matrix (max n>=2 overlap %)" in md
    assert "| prompt | book-corpus | web-corpus |" in md
    assert "## Per-pair detail" in md
    assert "## Verdict law" in md
    assert "- prompts: 4 | corpora: 2 | pairs: 8" in md
    assert "- verdict: FAIL" in md
    assert "- counts: clean 4 / light 1 / contaminated 3" in md
    assert "gsm8k-style-02 x book-corpus" in md
    env2, md2 = m.run(_jsonl(
        _rec(name="r1", corpora={"c1": "alpha beta"}),
        _rec(name="r2", corpora={"c1": "alpha beta", "c2": "gamma delta"})))
    assert env2["census"]["n_pairs"] == 3
    assert "| - |" in md2                   # missing-cell dash law


def test_14_envelope_recompute_law():
    env, _ = m.run(FIXTURE.read_text())
    th = env["thresholds"]["threshold"]
    prompts = {r["name"]: None for r in env["records"]}
    assert len(prompts) == env["census"]["n_prompts"]
    for rec in env["records"]:
        for p in rec["pairs"]:
            ov = p["overlaps"]
            assert sorted(ov) == ["1", "2", "3", "4"]
            for k in ov:
                assert ov[k]["total"] >= ov[k]["matched"] >= 0
                assert abs(ov[k]["pct"]
                           - (ov[k]["matched"] / ov[k]["total"] * 100.0
                              if ov[k]["total"] else 0.0)) < 1e-9
            mg2 = max(ov[str(n)]["pct"] for n in (2, 3, 4))
            assert abs(p["max_ge2"] - mg2) < 1e-9
            flagged = any(ov[str(n)]["matched"] > 0 for n in (2, 3, 4))
            want = ("clean" if not flagged else
                    "contaminated" if mg2 >= th else "light")
            assert p["verdict"] == want


def test_15_pair_order_law():
    env, _ = m.run(FIXTURE.read_text())
    for rec in env["records"]:
        ids = [p["corpus"] for p in rec["pairs"]]
        assert ids == sorted(ids) == ["book-corpus", "web-corpus"]
    total = sum(len(r["pairs"]) for r in env["records"])
    assert total == env["census"]["n_pairs"]


def test_16_escaping_law():
    _, md = m.run(_jsonl(_rec(name="a|b\nc", corpora={"c|1": "alpha beta"})))
    assert "a\\|b c" in md
    assert "c\\|1" in md


def test_17_cli_flags_and_runner():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "matrix.md"
        r = subprocess.run([sys.executable, str(TOOL), str(FIXTURE),
                            "--out", str(out), "--json",
                            "--name", "cli-test-contam",
                            "--max-contaminated", "3"],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        env = json.loads(r.stdout)
        assert env["name"] == "cli-test-contam"
        body = out.read_text()
        assert body.startswith("# Dataset contamination")
        assert env["md_sha256"] == hashlib.sha256(
            body.encode()).hexdigest()
    if os.environ.get("DCM_PINS_CHILD") == "1":
        return
    r = subprocess.run([sys.executable, __file__],
                       capture_output=True, text=True,
                       env=dict(os.environ, DCM_PINS_CHILD="1"))
    assert r.returncode == 0, r.stderr
    assert "17 passed" in r.stdout


def _main():
    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_")]
    fails = 0
    for t in tests:
        try:
            t()
            print("ok   %s" % t.__name__)
        except AssertionError as exc:
            fails += 1
            print("FAIL %s: %s" % (t.__name__, exc))
    print("%d passed" % (len(tests) - fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(_main())
