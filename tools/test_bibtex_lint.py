import importlib.util
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "bl", pathlib.Path(__file__).parent / "bibtex_lint.py")
BL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BL)

GOOD = """\
@article{doe2024,
  title = {A {Nested} Title},
  author = {Doe, Jane},
  year = {2024},
}
@book{smith2020, title = "Quoted Title", author = {Smith, John},
  year = 2020}
"""


def test_good_entries_clean():
    assert BL.lint_text(GOOD) == []


def test_missing_fields_and_bad_year():
    text = "@article{x1, title = {Only Title}, year = {24}}\n"
    issues = BL.lint_text(text)
    assert any("missing or empty 'author'" in i for i in issues)
    assert any("not a 4-digit year" in i for i in issues)


def test_duplicate_keys_case_insensitive():
    text = ("@article{Doe2024, title={T}, author={A}, year={2024}}\n"
            "@article{doe2024, title={T}, author={A}, year={2024}}\n")
    issues = BL.lint_text(text)
    assert any("duplicate cite key" in i for i in issues)


def test_syntax_issues_and_skips():
    text = ("@comment{ ignore me }\n"
            "@article{ok, title={T}, author={A}, year={2024}}\n"
            "@article{broken, title={T}\n")
    issues = BL.lint_text(text)
    assert any("unbalanced braces" in i for i in issues)
    assert not any("no key" in i for i in issues)


def test_custom_required_and_main(tmp_path, capsys):
    path = tmp_path / "refs.bib"
    path.write_text("@misc{k1, title={T}, author={A}, year={2024}}\n")
    assert BL.main([str(path)]) == 0
    assert BL.main([str(path), "--require", "doi"]) == 1
    assert "missing or empty 'doi'" in capsys.readouterr().out
    assert BL.main([str(tmp_path / "missing.bib")]) == 2


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
