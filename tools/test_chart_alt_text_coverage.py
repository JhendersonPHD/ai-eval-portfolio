import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from chart_alt_text_coverage import (  # noqa: E402
    build_report, check_entry, check_entries, extract_entries, main,
    manifest_from_svgs,
)

GOOD = {"src": "charts/latency.svg",
        "alt": "Latency p95 by host, 2026-12-31: bowser 42ms, mario 88ms",
        "caption": "p95 request latency by host over the last 24 hours of production traffic."}


def test_good_entry_no_issues():
    assert check_entry(GOOD)[1] == []
    assert check_entries([GOOD]) == []


def test_missing_empty_and_generic_alt():
    assert any("missing alt" in i for i in check_entry({"src": "a.svg", "caption": "x" * 25})[1])
    assert any("missing alt" in i for i in check_entry({"src": "a.svg", "alt": "  ", "caption": "x" * 25})[1])
    assert any("generic alt" in i for i in check_entry({**GOOD, "alt": "Chart"})[1])
    assert any("filename alt" in i for i in check_entry({**GOOD, "alt": "latency.svg"})[1])
    assert any("alt too short" in i for i in check_entry({**GOOD, "alt": "bad"})[1])


def test_caption_rules():
    assert any("missing caption" in i for i in check_entry({"src": "a.svg", "alt": "descriptive alt text here"})[1])
    assert any("caption too short" in i for i in check_entry({**GOOD, "caption": "short"})[1])
    assert check_entry({"src": "a.svg", "alt": "descriptive alt text here"}, require_caption=False)[1] == []


def test_missing_source_and_duplicate_alt():
    assert any("missing source" in i for i in check_entry({"alt": "descriptive alt text here", "caption": "x" * 25})[1])
    issues = check_entries([GOOD, {**GOOD, "src": "charts/other.svg"}])
    assert any("duplicate alt" in i for i in issues)


def test_extract_entries_shapes():
    assert extract_entries([{"src": "a"}])[0] == [{"src": "a"}]
    assert extract_entries({"figures": [{"src": "a"}]})[0] == [{"src": "a"}]
    assert extract_entries({"charts": [{"src": "a"}]})[0] == [{"src": "a"}]
    assert extract_entries({"assets": [{"src": "a"}]})[0] == [{"src": "a"}]
    assert extract_entries({"url": "x"})[1] and extract_entries([])[1]
    assert extract_entries([1])[1] and extract_entries("x")[1]


def test_manifest_from_svgs(tmp_path):
    svg = tmp_path / "chart.svg"
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg"><title>Latency by host</title>'
                   '<desc>p95 latency by host over 24 hours of traffic.</desc></svg>')
    manifest = manifest_from_svgs([str(svg)])
    assert manifest[0]["alt"] == "Latency by host"
    assert manifest[0]["caption"].startswith("p95 latency")
    assert manifest_from_svgs([str(tmp_path / "missing.svg")])[0] == {"src": str(tmp_path / "missing.svg")}


def _write(tmp_path, payload):
    src = tmp_path / "manifest.json"
    src.write_text(json.dumps(payload))
    return src


def test_main_json_out_and_exit_codes(tmp_path, capsys):
    src = _write(tmp_path, {"figures": [GOOD]})
    assert main([str(src)]) == 0
    capsys.readouterr()  # drain human output from the first run
    assert main([str(src), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["schema"] == "l3-portfolio/chart-alt-text-coverage/v1"
    assert report["figure_count"] == 1 and report["issue_count"] == 0
    dest = tmp_path / "nested" / "report.json"
    assert main([str(src), "--out", str(dest)]) == 0
    assert json.loads(dest.read_text())["figure_count"] == 1
    assert main([str(tmp_path / "missing.json")]) == 2
    assert main([str(_write(tmp_path, {"figures": [{"src": "a.svg"}]}))]) == 1
    assert main([str(src), "--min-alt-chars", "-1"]) == 2


def test_build_report_counts():
    report = build_report([GOOD, {"src": "b.svg"}])
    assert report["figure_count"] == 2 and report["issue_count"] > 0
