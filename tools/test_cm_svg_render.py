import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from cm_svg_render import load_spec, main, render_svg  # noqa: E402

SPEC = {"labels": ["cat", "dog"], "matrix": [[8, 2], [1, 9]]}


def test_render_is_valid_accessible_svg():
    svg = render_svg(SPEC)
    root = ET.fromstring(svg)
    assert root.get("role") == "img" and root.get("aria-labelledby") == "cm-t cm-d"
    assert root.find(".//{http://www.w3.org/2000/svg}title") is not None
    assert root.find(".//{http://www.w3.org/2000/svg}desc") is not None
    assert "80.0%" in svg and "10.0%" in svg  # row-normalized percentages
    assert svg.count("<rect") == 4 + 6  # 4 cells + 6 legend swatches
    assert "Predicted" in svg and "Actual" in svg


def test_diagonal_outlined_and_counts_shown():
    svg = render_svg(SPEC)
    assert svg.count('stroke-width="2"') == 2  # diagonal only
    for count in ("8", "2", "1", "9"):
        assert f">{count}</text>" in svg


def test_validation_errors(tmp_path):
    bad_specs = [
        {"labels": ["a", "a"], "matrix": [[1, 0], [0, 1]]},
        {"labels": ["a"], "matrix": [[1, 0]]},
        {"labels": ["a"], "matrix": [[-1]]},
        {"labels": ["a"], "matrix": [[1.5]]},
        {"labels": [], "matrix": []},
    ]
    for index, spec in enumerate(bad_specs):
        path = tmp_path / f"bad{index}.json"
        path.write_text(json.dumps(spec), encoding="utf-8")
        try:
            load_spec(path)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {spec}")


def test_main_out_and_counts_alias(tmp_path):
    path = tmp_path / "spec.json"
    path.write_text(json.dumps({"labels": ["x", "y"], "counts": [[3, 0], [0, 4]]}), encoding="utf-8")
    dest = tmp_path / "nested" / "cm.svg"
    assert main([str(path), "--out", str(dest)]) == 0
    assert ET.fromstring(dest.read_text()).get("role") == "img"
    assert main([str(tmp_path / "missing.json")]) == 2
