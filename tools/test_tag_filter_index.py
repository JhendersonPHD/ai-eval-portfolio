import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from tag_filter_index import (  # noqa: E402
    build_index, extract_entries, main, normalize_tags, resolve_slug,
)

ENTRIES = [
    {"id": "a", "url": "https://x.test/case-studies/Alpha.html",
     "tags": ["Inference", " inference ", "", "GPU"]},
    {"id": "b", "slug": "Beta", "tags": "gpu, Eval"},
    {"title": "no locator, no tags"},
]

def test_resolve_slug_precedence():
    assert resolve_slug({"slug": "My-Slug", "url": "https://x.test/other"}) == "my-slug"
    assert resolve_slug({"url": "https://x.test/case-studies/Foo.HTML"}) == "foo"
    assert resolve_slug({"path": "site/case-studies/Case.md"}) == "case"
    assert resolve_slug({"id": "entry-9"}) == "entry-9"
    assert resolve_slug({"title": "x"}) is None


def test_normalize_tags_dedupes_and_drops_empty():
    assert normalize_tags({"tags": ["Inference", " inference ", "", "GPU"]}) == ["gpu", "inference"]
    assert normalize_tags({"keywords": "gpu, Eval, gpu"}) == ["eval", "gpu"]
    assert normalize_tags({"labels": ["  "]}) == []
    assert normalize_tags({}) == []


def test_build_index_inverted_and_sorted():
    report = build_index(ENTRIES)
    assert report["schema"] == "l3-portfolio/tag-filter-index/v1"
    assert report["entry_count"] == 3 and report["tag_count"] == 3
    assert report["index"] == {"eval": ["beta"], "gpu": ["alpha", "beta"],
                               "inference": ["alpha"]}
    assert report["entries"][0] == {"slug": "alpha", "tags": ["gpu", "inference"]}
    assert any("missing slug locator" in i for i in report["issues"])
    assert any("no tags" in i for i in report["issues"])


def test_extract_entries_shapes():
    assert extract_entries([{"id": "a"}])[0] == [{"id": "a"}]
    assert extract_entries({"entries": [{"id": "a"}]})[0] == [{"id": "a"}]
    assert extract_entries({"projects": [{"id": "a"}]})[0] == [{"id": "a"}]
    assert extract_entries({"url": "x"})[1] and extract_entries([])[1]
    assert extract_entries([1])[1]


def _write(tmp_path, payload):
    src = tmp_path / "meta.json"
    src.write_text(json.dumps(payload))
    return src


def test_main_out_and_exit_codes(tmp_path):
    src = _write(tmp_path, {"entries": [{"id": "a", "tags": ["gpu"]}]})
    dest = tmp_path / "nested" / "index.json"
    assert main([str(src), "--out", str(dest)]) == 0
    report = json.loads(dest.read_text())
    assert report["index"] == {"gpu": ["a"]} and report["tag_count"] == 1
    assert main([str(tmp_path / "missing.json")]) == 2
    assert main([str(_write(tmp_path, {"entries": [{"id": "a"}]}))]) == 1
