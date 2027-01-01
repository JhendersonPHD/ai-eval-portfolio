import json, subprocess, sys
from pathlib import Path
from tools.eval_confusion_svg_cli import InputError, load_matrix, metrics, render_svg

CLI = Path(__file__).with_name("eval_confusion_svg_cli.py")
MATRIX = {"labels": ["cat", "dog"], "matrix": [[8, 2], [1, 9]]}


def test_metrics():
    labels, m = load_matrix(MATRIX)
    r = metrics(labels, m)
    assert r["total"] == 20 and r["accuracy"] == 0.85
    cat = r["per_class"][0]
    assert cat["support"] == 10 and abs(cat["precision"] - 8 / 9) < 1e-9 and abs(cat["recall"] - 0.8) < 1e-9
    assert 0 < cat["f1"] < 1


def test_predictions_build_counts():
    labels, m = load_matrix({"predictions": [{"true": "a", "pred": "a"}, {"true": "a", "pred": "b"},
                                             {"true": "b", "pred": "b"}]})
    assert labels == ["a", "b"] and m == [[1, 1], [0, 1]]


def test_validation():
    for bad in ({"labels": ["a"], "matrix": [[1, 2]]}, {"labels": ["a", "a"], "matrix": [[1], [1]]},
                {"labels": ["a"], "matrix": [[-1]]}, {"labels": ["a"], "matrix": [[0]]},
                {"predictions": []}, {"labels": ["a"], "matrix": [[1.5]]}):
        try:
            load_matrix(bad); assert False
        except InputError:
            pass


def test_svg_structure():
    svg = render_svg(metrics(*load_matrix(MATRIX)))
    assert svg.startswith("<svg") and svg.count("<rect") >= 4 and svg.count("<text") >= 6
    assert 'role="img"' in svg and "Predicted" in svg and "True" in svg
    assert ">8<" in svg and ">9<" in svg and "accuracy 0.850" in svg


def test_cli_json_and_out(tmp_path):
    f = tmp_path / "eval.json"; f.write_text(json.dumps(MATRIX))
    r = subprocess.run([sys.executable, str(CLI), str(f), "--json"], capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["schema"] == "l3-portfolio/eval-confusion/v1"
    out = tmp_path / "cm.svg"
    r = subprocess.run([sys.executable, str(CLI), str(f), "--out", str(out)], capture_output=True, text=True)
    assert r.returncode == 0 and out.read_text().startswith("<svg")
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]", capture_output=True, text=True)
    assert r.returncode == 2
