import csv, io, json, subprocess, sys
from pathlib import Path
from tools.roc_cmp_svg import InputError, auc, compute, ingest, render_svg, roc_points

CLI = Path(__file__).with_name("roc_cmp_svg.py")
FIXTURE = Path(__file__).with_name("roc_cmp_example.csv")


def _csv(rows):
    buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=["model", "label", "score"])
    w.writeheader(); w.writerows(rows); return buf.getvalue()


def test_auc_and_curve():
    perfect = [(0.9, 1), (0.8, 1), (0.2, 0), (0.1, 0)]
    assert auc(perfect) == 1.0 and roc_points(perfect)[-1] == (1.0, 1.0)
    assert auc([(0.5, 1), (0.5, 0)]) == 0.5  # tie
    assert auc([(0.5, 1), (0.9, 0)]) == 0.0
    assert auc([(0.5, 1)]) is None


    pts = roc_points([(0.9, 1), (0.7, 1), (0.7, 0), (0.2, 0)])
    trap = sum((pts[i + 1][0] - pts[i][0]) * (pts[i + 1][1] + pts[i][1]) / 2 for i in range(len(pts) - 1))
    assert trap == auc([(0.9, 1), (0.7, 1), (0.7, 0), (0.2, 0)]) == 0.875

def test_compute_groups_sorted():
    rows = [{"model": "b-model", "label": "0", "score": "0.1"}, {"model": "b-model", "label": "1", "score": "0.9"},
            {"model": "a-model", "label": "true", "score": "0.4"}, {"model": "a-model", "label": "false", "score": "0.6"}]
    r = compute(ingest(_csv(rows)))
    assert [c["model"] for c in r["curves"]] == ["a-model", "b-model"]
    assert r["curves"][0]["auc"] == 0.0 and r["curves"][1]["auc"] == 1.0
    assert r["curves"][1]["points"][0] == (0.0, 0.0)


def test_validation():
    assert _raises(_csv([{"model": "m", "label": "1", "score": "0.5"}]))  # single class
    assert _raises(_csv([{"model": "m", "label": "2", "score": "0.5"}, {"model": "m", "label": "0", "score": "0.1"}]))
    assert _raises(_csv([{"model": "m", "label": "1", "score": "high"}, {"model": "m", "label": "0", "score": "0.1"}]))
    assert _raises("model,label\nm,1\n")


def _raises(text):
    try:
        compute(ingest(text))
    except InputError:
        return True
    return False


def test_svg_accessible_with_auc_labels():
    svg = render_svg(compute(ingest(Path(FIXTURE).read_text())))
    assert 'role="img"' in svg and 'aria-labelledby="roc-title roc-desc"' in svg
    assert "AUC 1.000" in svg and "AUC 0.500" in svg  # fixture: perfect + random models
    assert "False positive rate" in svg and "True positive rate" in svg
    assert svg.count("<polyline") == 2 and "<script" not in svg


def test_cli_json_and_out(tmp_path):
    r = subprocess.run([sys.executable, str(CLI), str(FIXTURE), "--json"], capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["schema"] == "l3-portfolio/roc-cmp/v1"
    out = tmp_path / "roc.svg"
    r = subprocess.run([sys.executable, str(CLI), str(FIXTURE), "--out", str(out)], capture_output=True, text=True)
    assert r.returncode == 0 and out.read_text().startswith("<svg")
    r = subprocess.run([sys.executable, str(CLI), "-"], input="model,label,score\nm,1,0.5\n", capture_output=True, text=True)
    assert r.returncode == 2
