import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import inter_rater_kappa as cli  # noqa: E402


def test_cohen_known_value():
    # po=3/4, pe=0.5*0.25+0.5*0.75=0.5 -> kappa=0.5
    r = cli.cohen_kappa([("A", "A"), ("A", "B"), ("B", "B"), ("B", "B")])
    assert r["method"] == "cohen" and r["n_items"] == 4 and r["n_raters"] == 2
    assert r["observed_agreement"] == 0.75 and r["expected_agreement"] == 0.5
    assert r["kappa"] == 0.5 and r["interpretation"] == "moderate"
    assert r["categories"] == ["A", "B"]
    assert r["confusion_matrix"] == [[1, 1], [0, 2]]


def test_cohen_perfect_and_chance():
    assert cli.cohen_kappa([("A", "A"), ("B", "B")])["kappa"] == 1.0
    r = cli.cohen_kappa([("A", "B"), ("B", "A"), ("A", "B"), ("B", "A")])
    assert r["observed_agreement"] == 0.0 and r["kappa"] == -1.0
    assert r["interpretation"] == "poor"


def test_cohen_single_category_pe_one():
    assert cli.cohen_kappa([("A", "A"), ("A", "A")])["kappa"] == 1.0


def test_fleiss_known_value():
    # Pbar=(1+1/3+1+1/3)/4=2/3, Pe=0.5 -> kappa=1/3
    r = cli.fleiss_kappa([["A", "A", "A"], ["A", "A", "B"], ["B", "B", "B"], ["A", "B", "B"]])
    assert r["method"] == "fleiss" and r["n_raters"] == 3
    assert r["observed_agreement"] == 2 / 3 and r["expected_agreement"] == 0.5
    assert abs(r["kappa"] - 1 / 3) < 1e-12
    assert r["confusion_matrix"] is None


def test_fleiss_perfect_and_ragged():
    assert cli.fleiss_kappa([["A", "A", "A"], ["B", "B", "B"]])["kappa"] == 1.0
    try:
        cli.fleiss_kappa([["A", "B"], ["A"]])
    except ValueError:
        pass
    else:
        raise AssertionError("ragged rows must raise")


def test_analyze_dispatches_on_rater_count():
    assert cli.analyze([["A", "A"], ["B", "B"]])["method"] == "cohen"
    assert cli.analyze([["A", "A", "A"], ["B", "B", "B"]])["method"] == "fleiss"


def _run(tmp_path, csv_text, *extra):
    f = tmp_path / "ratings.csv"
    f.write_text(csv_text, encoding="utf-8")
    return subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(f), *extra],
                          capture_output=True, text=True)


def test_cli_json_and_plain(tmp_path):
    csv_text = "item_id,r1,r2\n1,A,A\n2,A,B\n3,B,B\n4,B,B\n"
    j = _run(tmp_path, csv_text, "--json")
    assert j.returncode == 0, j.stderr
    payload = json.loads(j.stdout)
    assert payload["schema"] == "continuous/inter-rater-kappa/v1"
    assert payload["kappa"] == 0.5 and payload["confusion_matrix"] == [[1, 1], [0, 2]]
    plain = _run(tmp_path, csv_text)
    assert plain.returncode == 0 and "kappa: 0.5000 (moderate)" in plain.stdout


def test_cli_errors_and_label_order(tmp_path):
    assert _run(tmp_path, "item_id,r1\n1,A\n").returncode == 1
    assert _run(tmp_path, "item_id,r1,r2\n1,A\n").returncode == 1
    assert _run(tmp_path, "item_id,r1,r2\n1,A,B\n", "--labels", "B,A").returncode == 0
    assert _run(tmp_path, "item_id,r1,r2\n1,A,B\n", "--labels", "A").returncode == 1
    missing = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input",
                              str(tmp_path / "nope.csv")], capture_output=True, text=True)
    assert missing.returncode == 1
