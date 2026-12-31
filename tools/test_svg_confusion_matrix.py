import importlib.util
import json
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "scm", pathlib.Path(__file__).parent / "svg_confusion_matrix.py")
SCM = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SCM)


def _write(tmp_path, doc, name="matrix.json"):
    path = tmp_path / name
    path.write_text(json.dumps(doc))
    return path


def test_load_matrix_validation(tmp_path):
    good = _write(tmp_path, {"labels": ["a", "b"],
                             "matrix": [[3, 1], [0, 2]]})
    assert SCM.load_matrix(good) == (["a", "b"], [[3, 1], [0, 2]])
    with pytest.raises(ValueError):  # ragged
        SCM.load_matrix(_write(tmp_path, {"labels": ["a", "b"],
                                          "matrix": [[1, 2]]}, "ragged.json"))
    with pytest.raises(ValueError):  # negative
        SCM.load_matrix(_write(tmp_path, {"labels": ["a"],
                                          "matrix": [[-1]]}, "neg.json"))
    with pytest.raises(ValueError):  # duplicate labels
        SCM.load_matrix(_write(tmp_path, {"labels": ["a", "a"],
                                          "matrix": [[1, 0], [0, 1]]},
                               "dup.json"))


def test_render_svg_structure_and_labels():
    svg = SCM.render_svg(["cat", "dog"], [[5, 1], [2, 4]],
                         title="Pet <classifier>")
    assert svg.index("<title") < svg.index("<desc") < svg.index("<rect")
    assert 'role="img"' in svg and "<script" not in svg
    assert "Pet &lt;classifier&gt;" in svg  # title escaped
    assert "gold cat predicted as dog: 1" in svg  # per-cell title
    assert ">5<" in svg and ">4<" in svg  # inline counts
    assert "9 of 12 predictions correct (75.0%)" in svg
    assert svg.count('stroke="#ffffff"') == 2  # diagonal only


def test_render_zero_matrix():
    svg = SCM.render_svg(["a"], [[0]])
    assert "0 of 0 predictions correct (n/a)" in svg


def test_main_output_and_missing(tmp_path, capsys):
    path = _write(tmp_path, {"labels": ["a", "b"],
                             "matrix": [[1, 0], [0, 1]]})
    out = tmp_path / "cm.svg"
    assert SCM.main(["--input", str(path), "--output", str(out)]) == 0
    assert out.read_text().startswith("<svg")
    assert SCM.main(["--input", str(tmp_path / "nope.json")]) == 2


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
