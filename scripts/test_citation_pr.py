import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import citation_pr as cli  # noqa: E402

# Answer 1: P=R=F1=0.5; answer 2: perfect; answer 3: no citations, P=R=F1=0.
# Micro TP=2 FP=1 FN=2 -> P=2/3, R=1/2, F1=4/7. Macro P=R=F1=0.5.
ROWS = [({"a", "b"}, {"a", "c"}), ({"a"}, {"a"}), (set(), {"a"})]


def test_micro_macro_hand_computed():
    r = cli.analyze(ROWS)
    assert r["micro"]["tp"] == 2 and r["micro"]["fp"] == 1 and r["micro"]["fn"] == 2
    assert r["micro"]["precision"] == pytest.approx(2 / 3)
    assert r["micro"]["recall"] == pytest.approx(0.5)
    assert r["micro"]["f1"] == pytest.approx(4 / 7)
    assert r["macro"] == pytest.approx({"precision": 0.5, "recall": 0.5, "f1": 0.5})
    assert r["n_no_citations"] == 1 and r["n_no_supporting"] == 0


def test_both_empty_is_perfect_and_duplicates_deduped():
    r = cli.analyze([(set(), set()), ({"a", "a"}, {"a"})])
    assert r["per_answer"][0] == {"precision": 1.0, "recall": 1.0, "f1": 1.0,
                                  "n_cited": 0, "n_supporting": 0, "hits": 0}
    assert r["micro"]["precision"] == 1.0 and r["micro"]["recall"] == 1.0


def test_load_aliases_bare_string_and_bad_type(tmp_path):
    data = tmp_path / "rows.jsonl"
    data.write_text('{"citations": "s1", "gold": ["s1", "s2"]}\n'
                    '{"predicted_sources": ["s9"], "relevant_sources": []}\n', encoding="utf-8")
    assert cli.load_jsonl(str(data)) == [({"s1"}, {"s1", "s2"}), ({"s9"}, set())]
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"cited": [1], "supporting": []}\n', encoding="utf-8")
    try:
        cli.load_jsonl(str(bad))
    except ValueError as exc:
        assert "line 1" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_generate_deterministic_and_modes_ordered():
    assert cli.generate(50, seed=9, mode="good") == cli.generate(50, seed=9, mode="good")
    good = cli.analyze(cli.generate(300, seed=9, mode="good"))["micro"]["f1"]
    missing = cli.analyze(cli.generate(300, seed=9, mode="missing"))["micro"]["f1"]
    assert good > missing


def test_cli_json_plain_min_f1_stdin_generate():
    data = Path(__file__).with_name("rows.jsonl")
    data.write_text("\n".join(json.dumps({"cited": sorted(c), "supporting": sorted(s)}) for c, s in ROWS),
                    encoding="utf-8")
    try:
        j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data), "--json"],
                           capture_output=True, text=True)
        assert j.returncode == 0 and json.loads(j.stdout)["schema"] == "continuous/citation-pr/v1"
        plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data)], capture_output=True, text=True)
        assert plain.returncode == 0 and "f1=0.5714" in plain.stdout
        floor = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data), "--min-f1", "0.6"],
                               capture_output=True, text=True)
        assert floor.returncode == 2
        stdin = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", "-"],
                               input='{"cited": ["a"], "supporting": ["a"]}\n', capture_output=True, text=True)
        assert stdin.returncode == 0 and "f1=1.0000" in stdin.stdout
        gen = subprocess.run([sys.executable, str(Path(cli.__file__)), "--generate", "20", "--seed", "3",
                              "--mode", "noisy", "--emit-jsonl"], capture_output=True, text=True)
        assert gen.returncode == 0 and len(gen.stdout.strip().splitlines()) == 20
    finally:
        data.unlink(missing_ok=True)
