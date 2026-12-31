import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from case_study_asset_audit import audit_file, extract_images, main, summarize  # noqa: E402


def _fixture(tmp_path):
    (tmp_path / "chart.svg").write_bytes(b"<svg/>" * 10)          # 60 bytes
    (tmp_path / "big.png").write_bytes(b"\x00" * 400)             # over a 100-byte cap
    doc = tmp_path / "case.md"
    doc.write_text(
        "![chart description](chart.svg)\n"
        "![](big.png)\n"
        "![gone](missing.png)\n"
        "![remote](https://example.com/x.png)\n"
        '<img src="chart.svg" alt="html chart">\n'
        '<img src="chart.svg">\n'
        "```\n![fenced](chart.svg)\n```\n")
    return doc


def test_extract_skips_fences_and_captures_html(tmp_path):
    found = extract_images(_fixture(tmp_path).read_text())
    assert [f["kind"] for f in found] == ["markdown"] * 4 + ["html"] * 2
    assert found[4]["alt"] == "html chart" and found[5]["alt"] is None


def test_audit_flags_and_bytes(tmp_path):
    rows = audit_file(_fixture(tmp_path), max_bytes=100)
    by_src = {}
    for row in rows:
        by_src.setdefault(row["src"], []).append(row)
    assert by_src["chart.svg"][0]["bytes"] == 60 and by_src["chart.svg"][0]["flags"] == []
    assert "missing_alt" in by_src["big.png"][0]["flags"]
    assert "over_budget" in by_src["big.png"][0]["flags"]
    assert by_src["missing.png"][0]["flags"] == ["missing_file"]
    assert by_src["https://example.com/x.png"][0]["bytes"] is None
    assert "missing_alt" in by_src["chart.svg"][2]["flags"]  # HTML img without alt
    summary = summarize(rows)
    assert summary == {"assets": 6, "total_bytes": 580, "missing_alt": 2,  # chart.svg counted 3x (60) + big.png (400)
                       "missing_file": 1, "over_budget": 1}


def test_main_exit_codes_and_json(tmp_path, capsys):
    doc = _fixture(tmp_path)
    assert main([str(doc), "--max-bytes", "100", "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["summary"]["assets"] == 6
    clean = tmp_path / "clean.md"
    clean.write_text("![ok](chart.svg)\n")
    assert main([str(clean)]) == 0
    assert main([str(tmp_path / "missing.md")]) == 2
