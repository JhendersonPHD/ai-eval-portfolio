import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from svg_range_spark import compute_stats, load_values, main, render_svg  # noqa: E402

NS = {"s": "http://www.w3.org/2000/svg"}


def test_stats_odd_and_even_median():
    assert compute_stats([3, 1, 2]) == {"n": 3, "min": 1.0, "max": 3.0, "median": 2.0}
    assert compute_stats([1, 2, 3, 4])["median"] == 2.5
    for bad in ([], [1, float("nan")], [True, 2]):
        try:
            compute_stats(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")


def test_render_accessible_band_and_markers():
    svg = render_svg([1, 5, 3, 4], title="Latency <range>", unit="ms")
    root = ET.fromstring(svg)
    assert root.get("role") == "img"
    assert root.get("data-min") == "1" and root.get("data-median") == "3.5"
    assert root.get("data-max") == "5" and root.get("data-n") == "4"
    assert root[0].tag.endswith("title") and root[1].tag.endswith("desc")
    assert "median 3.5 ms" in root[1].text
    assert root.find(".//s:rect[@data-band='min-max']", NS) is not None
    assert root.find(".//s:line[@data-line='median']", NS) is not None
    markers = {c.get("data-marker"): c.get("data-value")
               for c in root.findall(".//s:circle", NS)}
    assert markers == {"min": "1", "median": "3.5", "max": "5"}
    assert "<script" not in svg and "&lt;range&gt;" in svg


def test_render_constant_series_still_valid():
    root = ET.fromstring(render_svg([7, 7, 7]))
    assert root.get("data-min") == "7" and root.get("data-max") == "7"


def test_load_jsonl_and_json(tmp_path):
    jl = tmp_path / "s.jsonl"
    jl.write_text('{"value": 2}\n{"value": 4}\n{"other": 1}\n'.replace('{"other": 1}\n', ''))
    assert load_values(jl) == [2.0, 4.0]
    js = tmp_path / "s.json"
    js.write_text(json.dumps({"values": [9, 1]}))
    assert load_values(js) == [9.0, 1.0]
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"value": "x"}\n')
    try:
        load_values(bad)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_main_writes_output_and_bad_input(tmp_path, capsys):
    src = tmp_path / "in.jsonl"
    src.write_text('{"latency_ms": 10}\n{"latency_ms": 30}\n')
    out = tmp_path / "out.svg"
    assert main(["--input", str(src), "--field", "latency_ms", "--unit", "ms",
                 "--title", "Latency", "--output", str(out)]) == 0
    assert 'data-median="20"' in out.read_text()
    try:
        main([])
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("expected SystemExit")
    assert main(["--input", str(tmp_path / "missing.jsonl")]) == 2
    assert "missing" in capsys.readouterr().err
