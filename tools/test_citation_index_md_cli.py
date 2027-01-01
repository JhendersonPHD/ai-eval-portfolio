import json
import subprocess
import sys
from pathlib import Path

from tools.citation_index_md_cli import InputError, build_index, render_markdown

CLI = Path(__file__).with_name("citation_index_md_cli.py")
GOOD = {"title": "Hard Bench", "authors": ["Ada Lovelace", "Alan Turing"], "year": 2026,
        "url": "https://example.org/hard", "dataset": "hard-bench", "license": "MIT",
        "metric": "accuracy", "model": "model-x", "seed": 42,
        "dataset_hash": "0123456789abcdef0123456789abcdef", "scoring_version": "scorer-2.1"}
PARTIAL = {"title": "Old Bench", "published": "2021-03-04", "author": "Grace Hopper",
           "dataset": {"name": "old-bench", "hash": "deadbeef"}, "scoring": {"version": "v1"}}


def _write(tmp_path, doc):
    path = tmp_path / "entries.json"
    path.write_text(json.dumps(doc))
    return path


def test_build_index_sorts_dedupes_and_validates(tmp_path):
    index = build_index([PARTIAL, GOOD, {**GOOD, "title": "Hard Bench (dup)"}])
    # duplicate slug from explicit? no slug -> title slug differs, so keep both; test explicit slug dedupe below
    assert [c["title"] for c in index["cards"]] == ["Hard Bench", "Hard Bench (dup)", "Old Bench"]
    assert index["cards"][0]["repro_complete"] is True
    old = index["cards"][-1]
    assert old["year"] == 2021 and old["authors"] == ["Grace Hopper"]
    assert "dataset_hash" not in old  # 8-char hash too short -> dropped
    assert old["missing"] == ["seed", "dataset_hash", "license", "metric"]
    dup = build_index([{"title": "A", "slug": "same"}, {"title": "B", "slug": "same"}])
    assert dup["n"] == 1 and dup["duplicates_dropped"] == 1


def test_render_markdown_index_table_and_checklist():
    index = build_index([GOOD, PARTIAL])
    page = render_markdown(index)
    assert page.startswith("# Eval Methodology Index")
    assert "| [Hard Bench](#hard-bench) | 2026 | hard-bench | MIT | complete |" in page
    assert "| [Old Bench](#old-bench) | 2021 | old-bench | — | partial |" in page
    assert "- **Citation:** Ada Lovelace, Alan Turing (2026). Hard Bench. https://example.org/hard" in page
    assert "- [x] Seed: `42`" in page and "- [ ] Seed" in page
    assert "- [x] Scoring version: `v1`" in page
    assert "## Hard Bench" in page and page.index("## Hard Bench") < page.index("## Old Bench")


def test_validation_and_wrappers():
    for bad in (42, [], {"entries": []}, {"entries": [{"authors": ["X"]}]}, {"entries": [{"title": "  "}]}):
        try:
            build_index(bad)
            assert False, bad
        except InputError:
            pass
    assert build_index({"citations": [GOOD]})["n"] == 1
    assert build_index({"items": [GOOD]})["n"] == 1


def test_cli_out_strict_json(tmp_path):
    src = _write(tmp_path, [GOOD, PARTIAL])
    out = tmp_path / "index.md"
    r = subprocess.run([sys.executable, str(CLI), str(src), "--out", str(out)], capture_output=True, text=True)
    assert r.returncode == 0 and out.read_text().startswith("# Eval Methodology Index")
    r = subprocess.run([sys.executable, str(CLI), str(src), "--strict"], capture_output=True, text=True)
    assert r.returncode == 1  # Old Bench incomplete
    r = subprocess.run([sys.executable, str(CLI), str(src), "--json"], capture_output=True, text=True)
    assert json.loads(r.stdout) == {"schema": "l3-portfolio/citation-index/v1", "n": 2,
                                    "repro_complete": 1, "duplicates_dropped": 0}
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]", capture_output=True, text=True)
    assert r.returncode == 2
