import importlib.util
import json
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "crt", pathlib.Path(__file__).parent / "scripts" / "calc_reading_times.py")
CRT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CRT)


def test_count_words_strips_markdown_and_code():
    text = ("# Heading words here\n\n"
            "See [the guide](../docs/guide.md) and ![alt text](img.png).\n\n"
            "```python\nprint('hello world')\n```\n\n"
            "Plain prose words only here.\n")
    prose, code = CRT.count_words(text)
    # prose: Heading words here(3) + See the guide and(4) + Plain prose words
    # only here.(5) = 12; code: print('hello world') = 2 tokens
    assert prose == 12
    assert code == 2


def test_minutes_half_up_minimum_one():
    assert CRT.minutes(0, 238) == 1
    assert CRT.minutes(119, 238) == 1  # 0.5 rounds up
    assert CRT.minutes(118, 238) == 1  # 0.496 -> 0 -> min 1
    assert CRT.minutes(357, 238) == 2  # 1.5 rounds up
    assert CRT.minutes(476, 238) == 2


def test_air_gap_leaks():
    assert CRT.air_gap_leaks("Built on ZWork fleet, 192.168.1.20 host") == [
        "rfc1918", "zwork"]
    assert CRT.air_gap_leaks("Clean public prose only.") == []


def test_build_summary_aggregates(tmp_path):
    (tmp_path / "a.md").write_text("word " * 238)
    (tmp_path / "b.md").write_text("word " * 476 + "\nZWork leak\n")
    summary = CRT.build_summary(tmp_path)
    assert summary["file_count"] == 2
    assert summary["files"][0]["minutes_avg"] == 1
    assert summary["files"][1]["minutes_avg"] == 2
    assert summary["median_minutes_avg"] == 1.5
    assert summary["total_prose_words"] == 238 + 478
    assert summary["files"][1]["air_gap_leaks"] == ["zwork"]


def test_main_write_and_check(tmp_path):
    (tmp_path / "a.md").write_text("word " * 10)
    out = tmp_path / "out.json"
    assert CRT.main(["--root", str(tmp_path), "--out", str(out)]) == 0
    assert json.loads(out.read_text())["file_count"] == 1
    assert CRT.main(["--root", str(tmp_path), "--out", str(out),
                     "--check"]) == 0
    (tmp_path / "a.md").write_text("word " * 20)
    assert CRT.main(["--root", str(tmp_path), "--out", str(out),
                     "--check"]) == 1


def test_main_live_check():
    assert CRT.main(["--check"]) == 0


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
