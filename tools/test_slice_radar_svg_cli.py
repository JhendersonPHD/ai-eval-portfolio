import json, subprocess, sys
from pathlib import Path
from tools.slice_radar_svg_cli import InputError, load_slices, render_svg

CLI = Path(__file__).with_name("slice_radar_svg_cli.py")
DATA = {"slices": [{"slice": "hard", "score": 0.41, "n": 30},
                   {"slice": "easy", "score": 0.92, "n": 100},
                   {"slice": "medium", "score": 0.63}]}


def test_sorted_descending_and_normalized():
    s = load_slices(DATA)
    assert [x["slice"] for x in s] == ["easy", "medium", "hard"]
    assert s[0]["n"] == 100 and "n" not in s[1]


def test_validation():
    for bad in (42, [], [{"slice": "x", "score": 1.2}], [{"slice": "x", "score": -0.1}],
                [{"slice": "x", "score": "0.5"}], [{"score": 0.5}], [{"slice": "x", "score": 0.5, "n": -1}]):
        try:
            load_slices(bad); assert False
        except InputError:
            pass


def test_svg_structure():
    svg = render_svg(load_slices(DATA))
    assert svg.startswith("<svg") and svg.count("<rect") >= 3 and svg.count("<line") == 5
    assert 'role="img"' in svg and "easy (n=100)" in svg and "0.920" in svg and "0.410" in svg
    assert svg.index("easy") < svg.index("hard")  # descending order in output


def test_cli_json_and_out(tmp_path):
    f = tmp_path / "slices.json"; f.write_text(json.dumps(DATA))
    r = subprocess.run([sys.executable, str(CLI), str(f), "--json"], capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["slices"][0]["slice"] == "easy"
    out = tmp_path / "slices.svg"
    r = subprocess.run([sys.executable, str(CLI), str(f), "--out", str(out)], capture_output=True, text=True)
    assert r.returncode == 0 and out.read_text().startswith("<svg")
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]", capture_output=True, text=True)
    assert r.returncode == 2
