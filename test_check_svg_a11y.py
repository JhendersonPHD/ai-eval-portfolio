import importlib.util
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "csa", pathlib.Path(__file__).parent / "scripts" / "check_svg_a11y.py")
CSA = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CSA)

GOOD = ('<svg xmlns="http://www.w3.org/2000/svg" role="img" '
        'viewBox="0 0 8 8"><title>An icon</title>'
        '<rect width="8" height="8"/></svg>')


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def test_good_svg_passes(tmp_path):
    assert CSA.check_svg(_write(tmp_path, "good.svg", GOOD)) == []


def test_aria_label_counts_as_name(tmp_path):
    svg = GOOD.replace("<title>An icon</title>", "").replace(
        'role="img"', 'role="img" aria-label="A chart"')
    assert CSA.check_svg(_write(tmp_path, "label.svg", svg)) == []


def test_missing_role_viewbox_name_and_script(tmp_path):
    svg = ('<svg width="8" height="8"><script>1</script>'
           '<rect width="8" height="8"/></svg>')
    checks = {c for c, _ in CSA.check_svg(_write(tmp_path, "bad.svg", svg))}
    assert checks == {"role", "viewBox", "name", "script"}


def test_empty_title_and_bad_viewbox(tmp_path):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" role="img" '
           'viewBox="0 0 8"><title>  </title><rect width="8" height="8"/></svg>')
    checks = {c for c, _ in CSA.check_svg(_write(tmp_path, "e.svg", svg))}
    assert checks == {"viewBox", "name"}


def test_malformed_and_non_svg_root(tmp_path):
    assert CSA.check_svg(_write(tmp_path, "m.svg", "<svg"))[0][0] == "xml"
    assert CSA.check_svg(_write(tmp_path, "d.svg", "<div/>"))[0][0] == "root"


def test_scan_and_main(tmp_path, capsys):
    _write(tmp_path, "ok.svg", GOOD)
    _write(tmp_path, "bad.svg", "<svg width='8' height='8'/>")
    results = CSA.scan([str(tmp_path)])
    assert results[str(tmp_path / "ok.svg")] == []
    assert results[str(tmp_path / "bad.svg")]
    assert CSA.main([str(tmp_path)]) == 1
    assert "SVGs checked: 2" in capsys.readouterr().out


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
