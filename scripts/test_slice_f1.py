import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import slice_f1 as cli  # noqa: E402


def test_hand_computed_overall_and_slices():
    # slice A: TP,FP,FN -> P=1/2 R=1/2 F1=1/2; slice B: TP,TN -> P=R=F1=1
    records = [(1, 1, "A"), (1, 0, "A"), (0, 1, "A"), (1, 1, "B"), (0, 0, "B")]
    r = cli.analyze(records)
    assert r["slices"]["A"] == {"n": 3, "tp": 1, "fp": 1, "fn": 1, "tn": 0,
                                "precision": 0.5, "recall": 0.5, "f1": 0.5, "accuracy": 1 / 3}
    assert r["slices"]["B"]["f1"] == 1.0
    assert r["overall"]["n"] == 5 and r["overall"]["tp"] == 2 and r["overall"]["tn"] == 1


def test_zero_division_and_no_slice_rows():
    r = cli.analyze([(0, 0, None), (0, 0, "empty")])
    assert r["slices"]["empty"]["precision"] == 0.0 and r["slices"]["empty"]["f1"] == 0.0
    assert r["overall"]["n"] == 2 and r["overall"]["accuracy"] == 1.0


def test_load_aliases_bool_and_dict_slice(tmp_path):
    data = tmp_path / "rows.jsonl"
    data.write_text('{"pred": true, "y": 1, "slice": {"lang": "en", "region": "eu"}}\n'
                    '{"y_pred": 0, "gold": false}\n', encoding="utf-8")
    records = cli.load_jsonl(str(data))
    assert records == [(1, 1, "lang=en;region=eu"), (0, 0, None)]
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"prediction": 2, "label": 1}\n', encoding="utf-8")
    try:
        cli.load_jsonl(str(bad))
    except ValueError as exc:
        assert "line 1" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_cli_json_plain_min_f1_and_stdin(tmp_path):
    data = tmp_path / "rows.jsonl"
    data.write_text('{"prediction": 1, "label": 1, "slice": "A"}\n{"prediction": 0, "label": 0, "slice": "A"}\n',
                    encoding="utf-8")
    j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data), "--json"],
                       capture_output=True, text=True)
    assert j.returncode == 0 and json.loads(j.stdout)["schema"] == "continuous/slice-f1/v1"
    plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data)],
                           capture_output=True, text=True)
    assert plain.returncode == 0 and "overall:" in plain.stdout and "A:" in plain.stdout
    floor = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data), "--min-f1", "1.0"],
                           capture_output=True, text=True)
    assert floor.returncode == 0
    stdin = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", "-"],
                           input='{"prediction": 1, "label": 0}\n', capture_output=True, text=True)
    assert stdin.returncode == 0 and "f1=0.0000" in stdin.stdout
