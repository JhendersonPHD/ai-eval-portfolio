import pytest

from ft7_airgap_r19 import AirgapR19Error, render_markdown, scan_files, scan_text


def test_scan_text_categories():
    text = ("Clean public copy.\n"
            "See /home/jonathon/Work2027 notes and ~/secret.\n"
            "Host thor at 192.168.1.20, see file:///tmp/x.\n")
    report = scan_text(text)
    assert report["ok"] is False and report["total_hits"] >= 5
    by_name = {h["name"] for h in report["hits"]}
    assert {"home_path", "tilde_path", "file_uri", "ipv4", "thor"} <= by_name
    assert all(h["line"] >= 2 for h in report["hits"])
    assert all("snippet" in h for h in report["hits"])
    assert scan_text("Public eval results, no leaks.")["ok"] is True
    with pytest.raises(AirgapR19Error):
        scan_text(None)
    with pytest.raises(AirgapR19Error):
        scan_text("x", terms=[])


def test_scan_files_aggregates(tmp_path):
    clean = tmp_path / "clean.md"
    clean.write_text("Public copy only.\n", encoding="utf-8")
    dirty = tmp_path / "dirty.md"
    dirty.write_text("Leak: C:\\Users\\jon\\file.txt\n", encoding="utf-8")
    report = scan_files([clean, dirty])
    assert report["ok"] is False and report["total_hits"] == 1
    assert report["files"][1]["hits"][0]["name"] == "windows_path"
    assert "windows_path" in render_markdown(report)
    with pytest.raises(AirgapR19Error):
        scan_files([tmp_path / "missing.md"])
    with pytest.raises(AirgapR19Error):
        scan_files([])
