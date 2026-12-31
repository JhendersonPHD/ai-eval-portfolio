"""Wave 1030: pyproject metadata + license completeness precheck."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_pyproject_packaging as cpp  # noqa: E402

GOOD = """
[project]
name = "demo-tool"
version = "0.1.0"
description = "Demo"
requires-python = ">=3.11"
license = {text = "MIT"}
readme = "README.md"
"""


def _root(tmp_path, toml_text, files=()):
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    (root / "pyproject.toml").write_text(toml_text, encoding="utf-8")
    for name in files:
        (root / name).write_text("x", encoding="utf-8")
    return root / "pyproject.toml"


def test_good_pyproject_clean(tmp_path):
    pp = _root(tmp_path, GOOD, files=("README.md", "LICENSE"))
    assert cpp.check_pyproject(pp)["findings"] == []


def test_missing_pyproject(tmp_path):
    assert cpp.check_pyproject(tmp_path / "nope" / "pyproject.toml")["findings"] == \
        [["missing-pyproject", (tmp_path / "nope" / "pyproject.toml").as_posix()]]


def test_missing_fields_and_license_file(tmp_path):
    pp = _root(tmp_path, '[project]\nname = "x"\nlicense = {file = "LICENCE"}\n',
               files=("README.md",))
    codes = [f[0] for f in cpp.check_pyproject(pp)["findings"]]
    assert codes.count("missing-field") == 4  # version, description, requires-python, readme
    assert "license-file-missing" in codes
    assert "missing-license-file" in codes


def test_bad_license_and_readme_missing(tmp_path):
    pp = _root(tmp_path, GOOD.replace('license = {text = "MIT"}', "license = {}")
               .replace('readme = "README.md"', 'readme = "MISSING.md"'),
               files=("LICENSE",))
    codes = [f[0] for f in cpp.check_pyproject(pp)["findings"]]
    assert "bad-license" in codes and "readme-file-missing" in codes


def test_parse_error(tmp_path):
    pp = _root(tmp_path, "[project\nname = ", files=("LICENSE",))
    assert cpp.check_pyproject(pp)["findings"][0][0] == "parse-error"


def test_cli_exit_codes(tmp_path, capsys):
    good = _root(tmp_path, GOOD, files=("README.md", "LICENSE"))
    assert cpp.main(["--pyproject", str(good)]) == 0
    bad = _root(tmp_path / "b", GOOD.replace('version = "0.1.0"', 'version = ""'),
                files=("README.md", "LICENSE"))
    assert cpp.main(["--pyproject", str(bad)]) == 2
    assert cpp.main(["--pyproject", str(tmp_path / "ghost" / "pyproject.toml")]) == 1
