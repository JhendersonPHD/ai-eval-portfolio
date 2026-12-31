import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from error_taxonomy import build_tree, load_categories, main, rollup  # noqa: E402


def test_rollup_prefix_counts_and_shares():
    flat = rollup(["parse/json", "parse/json", "parse/regex", "model/hallucination"])
    by_path = {e["path"]: e for e in flat}
    assert by_path["parse"]["count"] == 3
    assert by_path["parse/json"]["share"] == 0.5
    assert by_path["model"]["count"] == 1
    assert [e["path"] for e in flat][:2] == ["parse", "parse/json"]


def test_tree_nesting():
    tree = build_tree(rollup(["parse/json", "parse/regex"]))
    assert tree["parse"]["count"] == 2
    assert set(tree["parse"]["children"]) == {"json", "regex"}


def test_load_failures_only_and_all(tmp_path):
    path = tmp_path / "log.jsonl"
    path.write_text('{"category": "parse/json", "accepted": false}\n'
                    '{"category": "ok", "accepted": true}\n'
                    '{"category": "model/x", "accepted": false}\n')
    assert load_categories(path) == ["parse/json", "model/x"]
    assert load_categories(path, only_failures=False) == [
        "parse/json", "ok", "model/x"]


def test_main_min_share_and_json(tmp_path, capsys):
    path = tmp_path / "log.jsonl"
    path.write_text('{"category": "a/b", "accepted": false}\n'
                    '{"category": "c", "accepted": false}\n'
                    '{"category": "c", "accepted": false}\n')
    assert main([str(path), "--min-share", "0.5", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["total"] == 3
    assert [e["path"] for e in report["entries"]] == ["c"]
    assert main([str(path)]) == 0
    assert "a/b: 1 (33.3%)" in capsys.readouterr().out
