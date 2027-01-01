import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from dataset_provenance_lint import (  # noqa: E402
    build_report, check_entry, check_entries, extract_entries, main,
)

GOOD = {"name": "HellaSwag", "hf_id": "Rowan/hellaswag", "license": "mit",
        "split": "validation", "split_size": 100, "sha256": "a" * 64}


def test_good_entry_no_issues():
    assert check_entry(GOOD)[1] == []
    assert check_entries([GOOD]) == []


def test_missing_fields():
    label, issues = check_entry({})
    assert label.startswith("entry[")
    assert any("missing name" in i for i in issues)
    assert any("missing source" in i for i in issues)
    assert any("missing license" in i for i in issues)
    assert any("missing split" in i for i in issues)
    assert any("missing split size" in i for i in issues)
    assert any("missing checksum" in i for i in issues)


def test_license_placeholders_and_size_rules():
    assert any("placeholder license" in i for i in check_entry({**GOOD, "license": "unknown"})[1])
    assert any("positive number" in i for i in check_entry({**GOOD, "split_size": 0})[1])
    assert any("positive number" in i for i in check_entry({**GOOD, "split_size": -3})[1])
    assert any("positive number" in i for i in check_entry({**GOOD, "split_size": "100"})[1])


def test_checksum_formats():
    assert check_entry({**GOOD, "checksum": "sha256:" + "b" * 64})[1] == []
    assert check_entry({**GOOD, "checksum": "md5:" + "c" * 32})[1] == []
    assert any("length 10" in i for i in check_entry({**GOOD, "sha256": "a" * 10})[1])
    assert any("not hex" in i for i in check_entry({**GOOD, "sha256": "z" * 64})[1])
    assert any("unknown checksum algorithm" in i for i in check_entry({**GOOD, "checksum": "crc:" + "a" * 8})[1])
    assert any("sha256 checksum length" in i for i in check_entry({**GOOD, "checksum": "sha256:" + "a" * 32})[1])


def test_require_revision():
    assert check_entry(GOOD, require_revision=True)[1] == ["HellaSwag: missing revision"]
    assert check_entry({**GOOD, "revision": "b20358de"}, require_revision=True)[1] == []


def test_extract_entries_shapes():
    assert extract_entries([{"name": "a"}])[0] == [{"name": "a"}]
    assert extract_entries({"benchmarks": [{"name": "a"}]})[0] == [{"name": "a"}]
    assert extract_entries({"datasets": [{"name": "a"}]})[0] == [{"name": "a"}]
    assert extract_entries({"url": "x"})[1] and extract_entries([])[1]
    assert extract_entries([1])[1] and extract_entries("x")[1]


def _write(tmp_path, payload):
    src = tmp_path / "specs.json"
    src.write_text(json.dumps(payload))
    return src


def test_main_json_out_and_exit_codes(tmp_path, capsys):
    src = _write(tmp_path, {"benchmarks": [GOOD]})
    assert main([str(src)]) == 0
    capsys.readouterr()  # drain human output from the first run
    assert main([str(src), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["schema"] == "l3-portfolio/dataset-provenance/v1"
    assert report["dataset_count"] == 1 and report["issue_count"] == 0
    dest = tmp_path / "nested" / "report.json"
    assert main([str(src), "--out", str(dest)]) == 0
    assert json.loads(dest.read_text())["dataset_count"] == 1
    assert main([str(tmp_path / "missing.json")]) == 2
    assert main([str(_write(tmp_path, {"benchmarks": [{"name": "x"}]}))]) == 1


def test_build_report_counts():
    report = build_report([GOOD, {"name": "x"}])
    assert report["dataset_count"] == 2 and report["issue_count"] > 0
