import importlib.util
import json
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "slc", pathlib.Path(__file__).parent / "split_leak_check.py")
SLC = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SLC)


def _write(tmp_path, name, rows):
    path = tmp_path / name
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return path


def test_normalize_and_shingles():
    assert SLC.normalize_text("Hello,  World!") == "hello world"
    assert SLC.shingles("one two") == {"one two"}  # shorter than 3 words
    assert SLC.jaccard({"a", "b"}, {"b", "c"}) == pytest.approx(1 / 3)
    assert SLC.jaccard(set(), {"a"}) == 0.0


def test_exact_and_near_leaks():
    train = [{"text": "The quick brown fox jumps over the lazy dog"},
             {"text": "Unique train only content here"}]
    test = [{"text": "the quick brown fox jumps over the lazy dog!"},
            {"text": "The quick brown fox jumps over the lazy cat"}]
    def _recs(rows):
        return [{"line": i + 1, "text": r["text"],
                 "normalized": SLC.normalize_text(r["text"]),
                 "shingles": SLC.shingles(r["text"])}
                for i, r in enumerate(rows)]
    pairs, dupes = SLC.find_leaks({"train": _recs(train),
                                   "test": _recs(test)}, near=0.7)
    assert pairs[0]["kind"] == "exact" and pairs[0]["similarity"] == 1.0
    assert any(p["kind"] == "near" and p["split_a"] == "test"
               and p["line_a"] == 2 for p in pairs)
    assert dupes == {"train": 0, "test": 0}


def test_within_split_duplicates_not_leaks(tmp_path):
    train = _write(tmp_path, "train.jsonl",
                   [{"text": "Same text"}, {"text": "same text!"}])
    test = _write(tmp_path, "test.jsonl", [{"text": "Different content"}])
    splits = {name: SLC.load_split(path)[0]
              for name, path in (("train", train), ("test", test))}
    pairs, dupes = SLC.find_leaks(splits)
    assert pairs == []
    assert dupes == {"train": 1, "test": 0}


def test_main_exit_codes_and_json(tmp_path, capsys):
    train = _write(tmp_path, "train.jsonl", [{"text": "Shared example"}])
    test = _write(tmp_path, "test.jsonl", [{"text": "shared example"}])
    assert SLC.main(["--train", str(train), "--test", str(test)]) == 1
    assert "exact 1.0000: test line 1 <-> train line 1" in \
        capsys.readouterr().out
    assert SLC.main(["--train", str(train), "--test", str(test),
                     "--format", "json"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["summary"]["leaks"] == 1
    clean = _write(tmp_path, "clean.jsonl", [{"text": "No overlap here"}])
    assert SLC.main(["--train", str(train), "--test", str(clean)]) == 0
    assert SLC.main(["--train", str(train)]) == 2


def test_load_split_skips_bad_rows(tmp_path):
    path = _write(tmp_path, "s.jsonl",
                  [{"text": "ok"}, {"text": 42}, {"other": "x"}])
    records, skipped = SLC.load_split(path)
    assert [r["text"] for r in records] == ["ok"]
    assert skipped == 2


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
