"""Wave 250 pins — contamination_leak_span_report.py (lsr:).

Standalone: "17 passed" runner with LSR_PINS_CHILD guard. pytest: plain
asserts. Laws: container codes; carried set-overlap pct; NEW contiguous
leak-span law (longest common token run, earliest-start tie law); streak
corpus tie law (corpus-sorted first); position-bucket boundaries; carried
pair-verdict boundary (inclusive threshold); worst-pair law; gate law
(PASS iff contaminated <= max_contaminated); (kind,name) violation sort;
MD pipe-escape + newline-flatten + summary; determinism + md_sha256;
envelope recompute; rc law 0/3/4/2; CLI flags.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import contamination_leak_span_report as lsr  # noqa: E402

FIXTURE = os.path.join(HERE, "contamination_leak_span_example.jsonl")
RC2_CODES = ("bad_json", "bad_record", "empty_prompt", "empty_corpora",
             "bad_corpora_map", "bad_threshold", "bad_max_contaminated",
             "empty_input")


def _text(**over) -> str:
    lines = open(FIXTURE, encoding="utf-8").read().splitlines()
    if over.get("rec"):
        lines[0] = json.dumps(over.pop("rec"))
    return "\n".join(lines) + "\n"


def _pair_of(env_or_out, rec_name, corpus):
    for r in env_or_out:
        if r["name"] == rec_name:
            for p in r["pairs"]:
                if p["corpus"] == corpus:
                    return p
    raise AssertionError("missing pair %s x %s" % (rec_name, corpus))


def _out(**kw):
    return lsr.run(_text(**kw))[2]


def test_01_fixture_envelope():
    md, viol, out, summary, gate, rc = lsr.run(_text())
    assert viol == []
    assert summary["n_records"] == 3 and summary["n_pairs"] == 6
    assert (summary["clean"], summary["light"], summary["contaminated"]) \
        == (3, 1, 2)
    assert summary["worst_pair"]["name"] == "math-word-problem-01"
    assert summary["worst_pair"]["corpus"] == "web-corpus"
    assert gate == "FAIL" and rc == 3          # 2 contaminated > 0
    assert md.startswith("# Contamination leak-span report")


def test_02_set_overlap_law():
    p = _pair_of(_out(), "math-word-problem-01", "web-corpus")
    assert p["overlaps"]["2"]["matched"] == 8
    assert p["overlaps"]["2"]["total"] == 19
    assert abs(p["overlaps"]["2"]["pct"] - 8 / 19 * 100.0) < 1e-12
    assert abs(p["max_overlap_pct"] - p["overlaps"]["2"]["pct"]) < 1e-12
    # tokenizer: decimal point splits
    assert lsr.tokenize("1.5 hours") == ["1", "5", "hours"]
    assert lsr.ngrams(["a", "b", "c"], 2) == {("a", "b"), ("b", "c")}


def test_03_leak_span_law():
    p = _pair_of(_out(), "math-word-problem-01", "web-corpus")
    assert p["streak_len"] == 9                 # "a train travels 90 km in 1 5 hours"
    assert p["streak_start"] == 0
    assert p["streak_frac"] == 0.0
    assert p["bucket"] == "head"
    assert p["streak_tokens"][:3] == ["a", "train", "travels"]
    q = _pair_of(_out(), "recipe-with-pipes", "cookbook")
    assert q["streak_len"] == 4                 # "bake at 180 degrees"
    assert q["streak_start"] == 5
    assert q["bucket"] == "mid"            # 5/14 = 0.357


def test_04_streak_tie_earliest_start():
    start, tok = lsr.longest_streak(["q", "w", "q", "w"], ["q", "w"])
    assert start == 0 and tok == ["q", "w"]
    start2, tok2 = lsr.longest_streak(
        ["x", "q", "w", "q", "w"], ["z", "q", "w"])
    assert start2 == 1 and tok2 == ["q", "w"]


def test_05_streak_corpus_tie_law():
    doc = json.dumps({"name": "tie", "prompt": "q w e r",
                      "corpora": {"b-c": "z q w", "a-c": "x q w"}}) + "\n"
    out = lsr.run(doc)[2]
    # both streak_len 2 -> worst pct tie -> corpus-sorted first is a-c
    wp = out[0]["worst_pair"]
    assert wp["corpus"] == "a-c"
    assert _pair_of(out, "tie", "b-c")["streak_len"] == 2


def test_06_bucket_boundaries():
    assert lsr.bucket_of(None) == "-"
    assert lsr.bucket_of(0.333) == "head"
    assert lsr.bucket_of(1.0 / 3.0) == "mid"
    assert lsr.bucket_of(0.666) == "mid"
    assert lsr.bucket_of(2.0 / 3.0) == "tail"


def test_07_verdict_boundary_inclusive():
    p = _pair_of(_out(), "math-word-problem-01", "web-corpus")
    assert p["verdict"] == "contaminated"
    pt = lsr.tokenize("a train travels 90 km in 1.5 hours and then "
                      "doubles its speed for the rest of the journey")
    ct = lsr.tokenize("A train travels 90 km in 1.5 hours before "
                      "slowing down near the depot.")
    same = lsr._pair(pt, ct, "c", p["max_overlap_pct"])
    assert same["verdict"] == "contaminated"     # max_ge2 == threshold
    below = lsr._pair(pt, ct, "c", p["max_overlap_pct"] + 0.1)
    assert below["verdict"] == "light"
    clean = lsr._pair(pt, lsr.tokenize("zzz"), "c", 10.0)
    assert clean["verdict"] == "clean"


def test_08_violation_codes_and_sort():
    got = set()
    docs = [
        "{oops\n",
        json.dumps([1, 2]) + "\n",
        json.dumps({"name": "", "prompt": "a", "corpora": {"c": "b"}}) + "\n",
        json.dumps({"name": "n", "prompt": "!!!", "corpora": {"c": "b"}}) + "\n",
        json.dumps({"name": "n", "prompt": "a", "corpora": {}}) + "\n",
        json.dumps({"name": "n", "prompt": "a",
                    "corpora": {"c": 5}}) + "\n",
        "{oops\n" + json.dumps([1]) + "\n",
    ]
    for d in docs:
        try:
            lsr.run(d)
        except lsr.LsrError as exc:
            got.add(exc.code)
        else:
            _, viol, out, _, _, _ = lsr.run(d)
            got.update(v["kind"] for v in viol)
            if not out:
                got.add("empty_input")
    for bad in ({"threshold": -1.0}, {"max_contaminated": -1}):
        try:
            lsr.run(_text(), **bad)
        except lsr.LsrError as exc:
            got.add(exc.code)
    assert got == set(RC2_CODES), got


def test_09_violations_sorted():
    doc = ("{oops\n" + json.dumps({"name": "n", "prompt": "a",
                                   "corpora": {"c": 5}}) + "\n"
           + json.dumps({"name": "a", "prompt": "b", "corpora": {}}) + "\n")
    viol = lsr.run(doc)[1]
    kinds = [(v["kind"], v["name"]) for v in viol]
    assert kinds == sorted(kinds)
    assert {"bad_json", "bad_corpora_map", "empty_corpora"} <= \
        {k for k, _ in kinds}


def test_10_empty_corpus_valid_clean_pair():
    doc = json.dumps({"name": "e", "prompt": "hello world",
                      "corpora": {"c": ""}}) + "\n"
    p = _pair_of(lsr.run(doc)[2], "e", "c")
    assert p["verdict"] == "clean"
    assert p["overlaps"]["1"]["pct"] == 0.0
    assert p["streak_len"] == 0 and p["bucket"] == "-"


def test_11_gate_law():
    assert lsr.main([FIXTURE, "--max-contaminated", "2"]) == 0
    assert lsr.main([FIXTURE]) == 3
    assert lsr.main([FIXTURE, "--max-contaminated", "1"]) == 3
    assert lsr.main([FIXTURE, "--max-contaminated", "1",
                     "--fail-on-verdict"]) == 4
    env = lsr.run(_text(), max_contaminated=2)[4]
    assert env == "PASS"


def test_12_md_laws():
    doc = json.dumps({"name": "pipe|name", "prompt": "a train travels",
                      "corpora": {"c": "a train travels far"}}) + "\n"
    md = lsr.run(doc, max_contaminated=1)[0]
    assert "pipe\\|name" in md
    assert "| prompt | corpus |" in md
    assert "Summary: 1 records, 1 pairs" in md
    assert "VERDICT: PASS" in md
    assert "\n\n\n" not in md


def test_13_deterministic_sha():
    md1 = lsr.run(_text())[0]
    md2 = lsr.run(_text())[0]
    assert md1 == md2
    assert len(hashlib.sha256(md1.encode("utf-8")).hexdigest()) == 64


def test_14_envelope_recompute():
    _, viol, out, summary, gate, _ = lsr.run(_text())
    assert viol == []
    counts = {"clean": 0, "light": 0, "contaminated": 0}
    worst = None
    for r in out:
        for p in r["pairs"]:
            counts[p["verdict"]] += 1
            if worst is None or p["max_overlap_pct"] > worst + 1e-12:
                worst = p["max_overlap_pct"]
    assert (summary["clean"], summary["light"],
            summary["contaminated"]) == (counts["clean"], counts["light"],
                                         counts["contaminated"])
    assert abs(summary["worst_pair"]["pct"] - worst) < 1e-12
    assert summary["n_pairs"] == sum(len(r["pairs"]) for r in out)
    for r in out:
        ids = [p["corpus"] for p in r["pairs"]]
        assert ids == sorted(ids)
        wp = r["worst_pair"]
        assert any(p["corpus"] == wp["corpus"]
                   and p["max_overlap_pct"] == wp["pct"]
                   for p in r["pairs"])


def test_15_rc_law_via_main():
    assert lsr.main([FIXTURE, "--max-contaminated", "2"]) == 0
    assert lsr.main([FIXTURE]) == 3
    assert lsr.main(["{oops"]) == 2
    assert lsr.main([os.path.join(HERE, "nope.jsonl")]) == 2
    bad = os.path.join(HERE, "_bad_lsr.jsonl")
    open(bad, "w", encoding="utf-8").write("{oops\n")
    try:
        assert lsr.main([bad]) == 2
    finally:
        os.remove(bad)


def test_16_cli_flags():
    out = os.path.join(HERE, "_out_lsr_wave250.md")
    rc = lsr.main([FIXTURE, "--out", out, "--max-contaminated", "2",
                   "--name", "cli-check"])
    assert rc == 0
    md = open(out, encoding="utf-8").read()
    try:
        assert "cli-check" in md and "VERDICT: PASS" in md
        assert "leak span" in md
    finally:
        os.remove(out)
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rcj = lsr.main([FIXTURE, "--json", "--max-contaminated", "2"])
    env = json.loads(buf.getvalue())
    assert rcj == 0
    assert env["md_sha256"] == hashlib.sha256(
        lsr.run(_text(), max_contaminated=2)[0].encode("utf-8")).hexdigest()


def test_17_runner_child():
    if os.environ.get("LSR_PINS_CHILD") == "1":
        return
    me = os.path.abspath(__file__)
    proc = subprocess.run([sys.executable, me], capture_output=True,
                          text=True,
                          env=dict(os.environ, LSR_PINS_CHILD="1"))
    assert proc.returncode == 0, proc.stdout[-500:] + proc.stderr[-500:]
    assert "17 passed" in proc.stdout


if __name__ == "__main__":
    if os.environ.get("LSR_PINS_CHILD") != "1":
        env = dict(os.environ, LSR_PINS_CHILD="1")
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
