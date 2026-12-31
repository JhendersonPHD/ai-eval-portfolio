import importlib.util
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "ccg", pathlib.Path(__file__).parent / "scripts" / "check_case_graph.py")
CCG = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CCG)

_GOOD = """# Case Study

- Linked Index: [docs/INDEX.md](../docs/INDEX.md#case-study-matrix)
- Neighbor: [Site](../site/index.html)
- Doc: [Playbook](../docs/onsite.md)
"""

def _tree(tmp_path):
    root = tmp_path / "case-studies"
    (tmp_path / "docs").mkdir(parents=True)
    (tmp_path / "site").mkdir()
    (tmp_path / "docs" / "INDEX.md").write_text("# Index")
    (tmp_path / "docs" / "onsite.md").write_text("# Playbook")
    (tmp_path / "site" / "index.html").write_text("<html></html>")
    root.mkdir()
    (root / "case-study-01-good.md").write_text(_GOOD)
    (root / "case-study-02-other.md").write_text(_GOOD)
    return root


def test_clean_tree(tmp_path):
    root = _tree(tmp_path)
    issues, edges = CCG.check_tree(root)
    assert issues == {}
    assert edges == 0


def test_missing_index_and_broken(tmp_path):
    root = _tree(tmp_path)
    (root / "case-study-01-good.md").write_text(
        "[Site](../site/index.html)\n[Doc](../docs/onsite.md)\n"
        "[Gone](../docs/nope.md)\n")
    issues, _ = CCG.check_tree(root)
    assert "missing link back to ../docs/INDEX.md" in issues["case-study-01-good.md"]
    assert "broken link: ../docs/nope.md" in issues["case-study-01-good.md"]


def test_self_link_and_duplicate_allowed(tmp_path):
    root = _tree(tmp_path)
    (root / "case-study-01-good.md").write_text(
        _GOOD + "[Self](case-study-01-good.md)\n[Site](../site/index.html)\n")
    issues, _ = CCG.check_tree(root)
    assert "self-link: case-study-01-good.md" in issues["case-study-01-good.md"]
    assert "duplicate link: ../site/index.html" not in issues["case-study-01-good.md"]


def test_fenced_links_ignored(tmp_path):
    root = _tree(tmp_path)
    (root / "case-study-01-good.md").write_text(
        _GOOD + "\n```\n[Not a link](../docs/missing-in-code.md)\n```\n")
    issues, _ = CCG.check_tree(root)
    assert issues == {}


def test_main_live_tree():
    assert CCG.main([]) == 0


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
