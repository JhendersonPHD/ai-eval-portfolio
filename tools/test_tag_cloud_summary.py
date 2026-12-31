import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from tag_cloud_summary import (  # noqa: E402
    build_summary, collect, extract_frontmatter_tags, extract_json_projects,
    main, normalize_tags, project_tags,
)


def _write_json(tmp_path, name, data):
    path = tmp_path / name
    path.write_text(json.dumps(data))
    return path


def test_normalize_tags_dedupes_case_and_whitespace():
    assert normalize_tags([" RAG ", "rag", "Prompt Ops", "", 42, "prompt-ops"]) == [
        "rag", "prompt-ops"]


def test_project_tags_first_field_and_comma_string():
    assert project_tags({"tags": ["Eval"], "topics": ["x"]}) == ["eval"]
    assert project_tags({"keywords": "LLM, Agents"}) == ["llm", "agents"]
    assert project_tags({"title": "no tags"}) == []


def test_extract_json_projects_shapes():
    assert extract_json_projects({"entries": [{"id": "a", "tags": ["rag"]}]}) == [
        ("a", ["rag"])]
    assert extract_json_projects([{"slug": "b", "topics": ["Bench"]}]) == [
        ("b", ["bench"])]
    assert extract_json_projects({"studies": "nope"}) == []
    assert extract_json_projects({"tags": ["top-level-only"]}) == []


def test_frontmatter_inline_list_block_list_and_absent():
    assert extract_frontmatter_tags(
        "---\ntags: [RAG, 'Eval']\n---\n# x") == ["rag", "eval"]
    assert extract_frontmatter_tags(
        "---\ntags:\n  - Agents\n  - LLM\n---\n# x") == ["agents", "llm"]
    assert extract_frontmatter_tags("# no frontmatter\ntags: [x]") == []
    assert extract_frontmatter_tags("---\ntitle: x\n---\n") == []


def test_build_summary_counts_once_per_project_and_sorts():
    summary = build_summary({
        "zeta": ["rag", "rag", "eval"], "alpha": ["rag"], "beta": ["eval", "llm"]})
    assert summary["schema"] == "l3-portfolio/tag-cloud-summary/v1"
    assert summary["project_count"] == 3 and summary["tag_count"] == 3
    assert summary["tags"] == [
        {"tag": "eval", "count": 2, "projects": ["beta", "zeta"]},
        {"tag": "rag", "count": 2, "projects": ["alpha", "zeta"]},
        {"tag": "llm", "count": 1, "projects": ["beta"]},
    ]
    assert build_summary({"a": ["x"], "b": ["y"]}, min_count=2)["tags"] == []
    assert build_summary({"a": ["x", "y"]}, top=1)["tags"][0]["tag"] == "x"


def test_collect_merges_json_and_markdown(tmp_path):
    js = _write_json(tmp_path, "idx.json",
                     {"entries": [{"id": "a", "tags": ["rag"]}]})
    md = tmp_path / "case-b.md"
    md.write_text("---\ntags: [rag, agents]\n---\n# B\n")
    projects, error = collect([js, md])
    assert error is None
    assert projects == {"a": ["rag"], "case-b": ["rag", "agents"]}


def test_main_out_file_and_exit_codes(tmp_path, capsys):
    js = _write_json(tmp_path, "idx.json",
                     {"studies": [{"slug": "a", "tags": ["rag", "eval"]},
                                  {"slug": "b", "tags": ["rag"]}]})
    out = tmp_path / "nested" / "tag-cloud.json"
    assert main([str(js), "--out", str(out)]) == 0
    doc = json.loads(out.read_text())
    assert doc["tags"][0] == {"tag": "rag", "count": 2, "projects": ["a", "b"]}
    assert main([str(js), "--top", "1"]) == 0
    assert len(json.loads(capsys.readouterr().out)["tags"]) == 1
    assert main([str(tmp_path / "missing.json")]) == 2
    assert main([str(js), "--min-count", "0"]) == 2
    dup = _write_json(tmp_path, "dup.json",
                      {"entries": [{"id": "a", "tags": []}]})
    assert main([str(js), str(dup)]) == 2
