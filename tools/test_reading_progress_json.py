import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from reading_progress_json import build_report, extract_checkpoints, main  # noqa: E402


def test_checkpoints_cumulative_and_progress():
    text = ("Preamble words here.\n\n# Intro\n\n"
            "One two three four five six seven eight nine ten.\n\n"
            "## Details\n\nMore words follow in this section body.\n")
    checkpoints, total, preamble = extract_checkpoints(text, wpm=10)
    assert total == 3 + 10 + 7 and preamble == 3
    assert [c["heading"] for c in checkpoints] == ["Intro", "Details"]
    assert checkpoints[0]["anchor"] == "intro" and checkpoints[0]["level"] == 1
    assert checkpoints[0]["cumulative_words"] == 10
    assert checkpoints[0]["cumulative_minutes"] == 1  # ceil(10/10)
    assert checkpoints[1]["cumulative_words"] == 17
    assert checkpoints[1]["cumulative_minutes"] == 2  # ceil(17/10)
    assert checkpoints[1]["progress_pct"] == 85.0  # 17/20


def test_fences_links_and_images_not_counted():
    text = ("# Title\n\n[link text](http://x) and ![alt](img.png) plus <b>html</b> words.\n\n"
            "```\ncode words should not count at all here\n```\n\n## Next\n\nBody.\n")
    checkpoints, total, _ = extract_checkpoints(text)
    assert checkpoints[0]["section_words"] == 6  # link text, and, plus, html, words
    assert checkpoints[1]["section_words"] == 1


def test_main_json_and_out(tmp_path, capsys):
    doc = tmp_path / "case.md"
    doc.write_text("# Case\n\nSome prose words here.\n")
    out = tmp_path / "progress.json"
    assert main([str(doc), "--out", str(out)]) == 0
    report = json.loads(out.read_text())
    assert report["schema"] == "l3-portfolio/reading-progress/v1" and report["wpm"] == 238
    assert report["files"][0]["total_words"] == 4
    assert report["summary"] == {"files": 1, "total_words": 4, "total_checkpoints": 1}
    assert main([str(doc)]) == 0
    assert json.loads(capsys.readouterr().out)["files"][0]["path"] == str(doc)
    assert main([str(tmp_path / "missing.md")]) == 2
    assert main([str(doc), "--wpm", "0"]) == 2
