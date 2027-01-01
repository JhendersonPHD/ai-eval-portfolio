import pytest

from ft7_airgap_term_scan import (
    AirgapScanError,
    render_markdown,
    scan_directory,
    scan_file,
    scan_text,
)


def test_clean_text_passes():
    report = scan_text("Public eval poster: benchmark results and method notes.")
    assert report["ok"] is True and report["hits"] == [] and report["total_hits"] == 0


def test_term_hits_with_lines_and_case():
    report = scan_text("Clean line.\nThe thor host ran the job.\nGLASSTHORN art leaked.")
    assert report["ok"] is False
    by_name = {h["name"]: h for h in report["hits"]}
    assert by_name["thor"]["lines"] == [2] and by_name["thor"]["kind"] == "term"
    assert by_name["GlassThorn"]["lines"] == [3]
    assert scan_text("THOR", case_sensitive=True)["ok"] is True
    assert scan_text("thor", case_sensitive=True)["ok"] is False


def test_word_boundary_and_patterns():
    assert scan_text("thorough testing, mario-kart fan")["ok"] is True
    report = scan_text("Server at 192.168.1.20, mail bob@example.com, host x.ts.net")
    names = {h["name"] for h in report["hits"]}
    assert names == {"ipv4", "email", "private_domain"}


def test_custom_terms_and_patterns():
    report = scan_text("SecretProject here", terms=["SecretProject"], patterns=[])
    assert report["hits"][0]["name"] == "SecretProject"
    with pytest.raises(AirgapScanError):
        scan_text(42)


def test_scan_file_and_directory(tmp_path):
    good = tmp_path / "good.md"
    good.write_text("Public content only.", encoding="utf-8")
    bad = tmp_path / "bad.md"
    bad.write_text("Runs on bowser nightly.", encoding="utf-8")
    (tmp_path / "skip.bin").write_bytes(b"bowser")
    file_report = scan_file(bad)
    assert file_report["ok"] is False and file_report["path"] == str(bad)
    report = scan_directory(tmp_path)
    assert report["files_checked"] == 2 and report["ok"] is False
    assert "bad.md" in render_markdown(report)
    with pytest.raises(AirgapScanError):
        scan_directory(tmp_path / "missing")
