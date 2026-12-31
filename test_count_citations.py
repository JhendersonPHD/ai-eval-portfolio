import importlib.util
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "cc", pathlib.Path(__file__).parent / "scripts" / "count_citations.py")
CC = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CC)


def test_normalize_path():
    assert CC.normalize_path("docs/INDEX.md#case-study-matrix") == "docs/INDEX.md"
    assert CC.normalize_path("runs/x/results.json:1-50") == "runs/x/results.json"
    assert CC.normalize_path("site/a.html.") == "site/a.html"
    assert CC.normalize_path("runs/x/") == "runs/x/"


def test_count_file(tmp_path):
    (tmp_path / "runs" / "demo").mkdir(parents=True)
    (tmp_path / "runs" / "demo" / "results.json").write_text("{}")
    (tmp_path / "case-studies").mkdir()
    doc = tmp_path / "case-studies" / "cs.md"
    doc.write_text(
        "See `runs/demo/results.json:1-50` and [index](../docs/INDEX.md#x).\n"
        "Also `runs/demo/missing.json` and https://arxiv.org/abs/1.\n"
        "Again https://arxiv.org/abs/1 and https://example.com/paper.\n")
    row = CC.count_file(doc, tmp_path)
    assert row["artifact_paths"] == 3
    assert row["grounded_artifacts"] == 1
    assert row["dangling_artifacts"] == ["docs/INDEX.md", "runs/demo/missing.json"]
    assert row["external_https"] == 2
    assert row["external_urls"] == ["https://arxiv.org/abs/1",
                                    "https://example.com/paper"]


def test_count_tree_min_grounded(tmp_path):
    (tmp_path / "case-studies").mkdir()
    (tmp_path / "case-studies" / "a.md").write_text("No citations here.\n")
    rows, issues = CC.count_tree(tmp_path / "case-studies", tmp_path)
    assert rows[0]["grounded_artifacts"] == 0
    assert issues == ["a.md: 0 grounded artifacts < 1"]


def test_main_live_tree():
    assert CC.main([]) == 0


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
