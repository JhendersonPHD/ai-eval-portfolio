import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from benchmark_legend import PALETTE, assign_entries, load_entries, main, render_legend_svg  # noqa: E402

NS = {"s": "http://www.w3.org/2000/svg"}


def test_palette_and_pattern_assignment_cycles():
    assigned = assign_entries(["a", "b", "c"])
    assert [e["color"] for e in assigned] == list(PALETTE[:3])
    assert [e["pattern"] for e in assigned] == ["solid", "dashed", "dotted"]
    nine = assign_entries([f"e{i}" for i in range(9)])
    assert nine[8]["color"] == PALETTE[0] and nine[8]["pattern"] == "solid"


def test_explicit_color_preserved_and_validation():
    assigned = assign_entries([{"label": "baseline", "color": "#123abc"}, "other"])
    assert assigned[0]["color"] == "#123abc"
    for bad in ([], ["a", "a"], [" "], [{"label": "x", "color": "red"}], [42]):
        try:
            assign_entries(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")


def test_render_accessible_structure():
    svg = render_legend_svg(assign_entries(["model A", "model B"]), title="Benchmark legend")
    root = ET.fromstring(svg)
    assert root.get("role") == "img" and root[0].tag.endswith("title")
    group = root.find(".//s:g[@role='list']", NS)
    assert group is not None
    items = group.findall("s:g[@role='listitem']", NS)
    assert len(items) == 2
    assert items[1].get("data-pattern") == "dashed"
    assert items[1].find("s:line", NS).get("stroke-dasharray") == "6 3"
    assert items[0].find("s:line", NS).get("stroke-dasharray") is None
    assert "<script" not in svg


def test_main_json_and_output(tmp_path, capsys):
    src = tmp_path / "entries.json"
    src.write_text(json.dumps({"entries": ["model A", {"label": "baseline", "color": "#0072B2"}]}))
    assert main(["--input", str(src), "--json"]) == 0
    assigned = json.loads(capsys.readouterr().out)
    assert assigned[1] == {"label": "baseline", "color": "#0072B2", "pattern": "dashed"}
    out = tmp_path / "legend.svg"
    assert main(["--input", str(src), "--output", str(out), "--title", "Chart legend"]) == 0
    assert 'aria-label="Chart legend"' in out.read_text()
    assert main(["--input", str(tmp_path / "missing.json")]) == 2
