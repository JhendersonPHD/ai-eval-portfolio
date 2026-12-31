import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from metric_citation_coverage import check_file, extract_percentages, flatten_numbers, main  # noqa: E402


def _fixture(tmp_path):
    results = tmp_path / "results.json"
    results.write_text(json.dumps({"headline": {"accuracy": 0.525, "gain": 52.5},
                                   "sweeps": [{"rate": 0.275}]}))
    doc = tmp_path / "case.md"
    doc.write_text("Accuracy is **52.5%** and loss is 27.5%.\n\n"
                   "Unbacked claim: 99.9% improvement.\n\n```\ncode 42% ignored\n```\n")
    return results, doc


def test_flatten_numbers_skips_bools():
    assert list(flatten_numbers({"a": True, "b": [1, {"c": 2.5}], "d": "x"})) == [
        ("b[0]", 1.0), ("b[1].c", 2.5)]


def test_extract_percentages_skips_fences(tmp_path):
    _, doc = _fixture(tmp_path)
    assert extract_percentages(doc.read_text()) == [
        {"line": 1, "value": 52.5}, {"line": 1, "value": 27.5}, {"line": 3, "value": 99.9}]


def test_check_file_cited_and_unmatched(tmp_path):
    results, doc = _fixture(tmp_path)
    rows = check_file(doc, [results])
    assert [(r["value"], r["status"], r["key"]) for r in rows] == [
        (52.5, "cited", "headline.accuracy"), (27.5, "cited", "sweeps[0].rate"),
        (99.9, "unmatched", None)]


def test_main_exit_codes_and_json(tmp_path, capsys):
    results, doc = _fixture(tmp_path)
    assert main([str(doc), "--results", str(results), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["summary"] == {"percentages": 3, "cited": 2, "unmatched": 1}
    assert main([str(doc), "--results", str(tmp_path / "missing.json")]) == 2
