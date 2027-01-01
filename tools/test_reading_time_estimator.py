import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from reading_time_estimator import (  # noqa: E402
    build_report, collect_targets, estimate_text, main, prose_text,
)

PROSE_10 = " ".join(["word"] * 10)


def test_fenced_code_excluded_both_fence_kinds():
    text = PROSE_10 + "\n```python\n" + " ".join(["code"] * 50) + "\n```\n" + PROSE_10
    assert estimate_text(text)["words"] == 20
    text = PROSE_10 + "\n~~~\n" + " ".join(["code"] * 50) + "\n~~~\n" + PROSE_10
    assert estimate_text(text)["words"] == 20


def test_unclosed_fence_runs_to_eof_and_inline_code_dropped():
    text = PROSE_10 + "\n```\n" + " ".join(["code"] * 30)
    assert estimate_text(text)["words"] == 10
    text = "keep `drop these words` keep2"
    assert estimate_text(text)["words"] == 2


def test_frontmatter_images_links_comments_stripped_link_text_kept():
    text = ("---\ntitle: drop me\n---\n"
            "<!-- drop me -->\n"
            "![alt drop](img.png) [keep me](https://example.test) <b>keep2</b>")
    assert estimate_text(text)["words"] == 3  # keep, me, keep2


def test_minutes_half_up_min_one_and_empty_zero():
    assert estimate_text("")["minutes"] == 0
    assert estimate_text("one word")["minutes"] == 1
    # 119 words at 238 wpm = 0.5 -> half-up to 1; 357 words = 1.5 -> 2
    assert estimate_text(" ".join(["w"] * 119))["minutes"] == 1
    assert estimate_text(" ".join(["w"] * 357))["minutes"] == 2
    assert estimate_text(" ".join(["w"] * 10), wpm=10)["minutes"] == 1


def test_collect_targets_file_dir_and_errors(tmp_path):
    f = tmp_path / "a.md"
    f.write_text(PROSE_10)
    assert collect_targets(str(f))[0] == [f]
    assert collect_targets(str(tmp_path / "missing.md"))[1]
    assert collect_targets(str(tmp_path / "a.txt"))[1]
    txt = tmp_path / "a.txt"
    txt.write_text("x")
    assert collect_targets(str(txt))[1]
    assert collect_targets(str(tmp_path))[0] == [f]  # non-recursive, .md only


def test_main_json_fail_over_and_out(tmp_path, capsys):
    f = tmp_path / "doc.md"
    f.write_text(" ".join(["word"] * 500))  # 2 min at 238 wpm
    assert main([str(f), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["schema"] == "l3-portfolio/reading-time-estimator/v1"
    assert report["files"][0]["minutes"] == 2 and report["total_words"] == 500
    assert main([str(f), "--fail-over", "1"]) == 1
    assert main([str(f), "--fail-over", "2"]) == 0
    dest = tmp_path / "nested" / "report.json"
    assert main([str(f), "--out", str(dest)]) == 0
    assert json.loads(dest.read_text())["file_count"] == 1
    assert main([str(f), "--wpm", "0"]) == 2
    assert main([str(tmp_path)]) == 0  # directory scan, human output
    assert "doc.md" in capsys.readouterr().out


def test_build_report_totals(tmp_path):
    (tmp_path / "a.md").write_text(" ".join(["w"] * 10))
    (tmp_path / "b.md").write_text(" ".join(["w"] * 500))
    report = build_report(sorted(tmp_path.glob("*.md")), wpm=238)
    assert report["total_words"] == 510
    assert report["total_minutes"] == 3  # 1 (min-1) + 2
    assert [e["path"] for e in report["files"]] == sorted(str(p) for p in tmp_path.glob("*.md"))
