import json, subprocess, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
import confusion_table as m

ROWS = [("cat", "cat"), ("cat", "cat"), ("dog", "cat"), ("cat", "dog"),
        ("dog", "dog"), ("dog", "dog"), ("bird", "bird")]

def run(*args, inp=None):
    return subprocess.run([sys.executable, str(Path(__file__).parent / "confusion_table.py"), *args],
                          input=inp, capture_output=True, text=True)

def test_hand_computed_matrix_report_macro():
    r = m.analyze(ROWS)
    assert r["labels"] == ["bird", "cat", "dog"]
    assert r["matrix"] == [[1, 0, 0], [0, 2, 1], [0, 1, 2]]
    assert r["macro_f1"] == pytest.approx(7 / 9) and r["micro_f1"] == pytest.approx(5 / 7)
    cat = next(x for x in r["report"] if x["label"] == "cat")
    assert cat["precision"] == pytest.approx(2 / 3) and cat["recall"] == pytest.approx(2 / 3)
    assert r["top_confusions"][0] == {"gold": "cat", "pred": "dog", "count": 1}
    assert r["top_confusions"][1] == {"gold": "dog", "pred": "cat", "count": 1}

def test_normalize_row_and_column():
    row = m.analyze(ROWS, normalize="row")
    assert row["normalized"][1] == pytest.approx([0.0, 2 / 3, 1 / 3])
    col = m.analyze(ROWS, normalize="column")
    assert col["normalized"][1][1] == pytest.approx(2 / 3)  # cat column: 2 of 3 predicted cat are gold cat
    assert m.analyze(ROWS, normalize="none")["normalized"] == [[1, 0, 0], [0, 2, 1], [0, 1, 2]]

def test_labels_order_absent_and_generate():
    r = m.analyze(ROWS, labels=["dog", "cat", "bird", "fish"])
    assert r["labels"] == ["dog", "cat", "bird", "fish"]
    assert r["matrix"][3] == [0, 0, 0, 0]
    assert m.analyze(m.generate(500, 42, "good", ["a", "b", "c"]))["accuracy"] > 0.7
    assert m.analyze(m.generate(500, 42, "biased", ["a", "b", "c"]))["accuracy"] < 0.45
    assert m.analyze(m.generate(500, 42, "random", ["a", "b", "c"]))["accuracy"] < 0.5

def test_cli_json_plain_threshold_stdin():
    r = run("--generate", "200", "--seed", "42", "--mode", "good", "--min-macro-f1", "0.5", "--json")
    assert r.returncode == 0 and json.loads(r.stdout)["macro_f1"] > 0.5
    r = run("--generate", "200", "--seed", "42", "--mode", "biased", "--min-macro-f1", "0.5")
    assert r.returncode == 2
    r = run("--input", "-", "--normalize", "column", "--json",
            inp='{"pred": "cat", "gold": "cat"}\n{"pred": "dog", "gold": "cat"}\n')
    assert r.returncode == 0 and json.loads(r.stdout)["normalize"] == "column"
    r = run("--generate", "3", "--emit-jsonl")
    assert len(r.stdout.strip().splitlines()) == 3
