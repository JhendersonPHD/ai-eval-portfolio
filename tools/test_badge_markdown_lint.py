import importlib.util
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "bml", pathlib.Path(__file__).parent / "badge_markdown_lint.py")
BML = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BML)

GOOD = ("[![CI](https://example.com/ci.svg)](https://example.com/ci) "
        "![logo](assets/logo.png)\n")


def test_find_badges_linked_and_bare():
    badges = BML.find_badges(GOOD)
    assert len(badges) == 2
    assert badges[0]["href"] == "https://example.com/ci"
    assert badges[1]["href"] is None


def test_lint_clean_external(tmp_path):
    text = ("[![CI](https://example.com/ci.svg)](https://example.com/ci)\n")
    assert BML.lint_text(text, tmp_path / "README.md") == []


def test_alt_and_link_issues(tmp_path):
    text = ("![](https://example.com/a.svg) "
            "[![x](https://example.com/b.svg)]()\n")
    issues = BML.lint_text(text, tmp_path / "README.md")
    assert any("empty alt text" in i for i in issues)
    assert any("empty href" in i for i in issues)


def test_local_image_existence_and_require_links(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "logo.png").write_bytes(b"")
    assert BML.lint_text(GOOD, tmp_path / "README.md") == []
    issues = BML.lint_text(GOOD, tmp_path / "README.md",
                           require_links=True)
    assert any("bare badge" in i for i in issues)
    missing = BML.lint_text("![x](assets/nope.png)\n",
                            tmp_path / "README.md")
    assert any("not found" in i for i in missing)
def test_main(tmp_path, capsys):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "logo.png").write_bytes(b"")
    path = tmp_path / "README.md"
    path.write_text(GOOD)
    assert BML.main([str(path)]) == 0
    path.write_text("![](https://example.com/a.svg)\n")
    assert BML.main([str(path)]) == 1
    assert BML.main([str(tmp_path / "missing.md")]) == 2


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
