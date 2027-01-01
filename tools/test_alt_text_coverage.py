import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from alt_text_coverage import (  # noqa: E402
    build_report, check_html_text, check_svg_text, collect_targets, main,
)

GOOD_IMG = '<img src="chart.png" alt="Accuracy by model, 2026 eval, n=44">'
GOOD_SVG_FILE = '<svg xmlns="http://www.w3.org/2000/svg" role="img"><title>Latency chart</title></svg>'


def test_img_missing_empty_generic_filename():
    assert check_html_text('<img src="a.png">')[1] == ["line 1: <img> a.png missing alt"]
    assert check_html_text('<img src="a.png" alt="  ">')[1]
    assert check_html_text('<img src="a.png" alt="chart">')[1]
    assert check_html_text('<img src="a.png" alt="photo of results">')[1]
    assert check_html_text('<img src="a.png" alt="a.png">')[1]
    assert check_html_text('<img src="a.png" alt="xy" >', max_alt_chars=1)[1]


def test_decorative_exempt_and_duplicate_alt():
    assert check_html_text('<img src="a.png" alt="" aria-hidden="true">') == (0, [])
    assert check_html_text('<img src="a.png" alt="" role="presentation">') == (0, [])
    assert check_html_text('<img src="data:image/png;base64,xx" alt="">') == (0, [])
    html = ('<img src="a.png" alt="Same description here">'
            '<img src="b.png" alt="Same description here">')
    assert len(check_html_text(html)[1]) == 1 and "duplicate alt" in check_html_text(html)[1][0]
    # same alt + same src is fine
    assert check_html_text('<img src="a.png" alt="Same description here">'
                           '<img src="a.png" alt="Same description here">') == (2, [])


def test_inline_svg_title_and_aria_label():
    assert check_html_text('<svg role="img"><title>Chart</title></svg>') == (1, [])
    assert check_html_text('<svg aria-label="Chart"></svg>') == (1, [])
    assert check_html_text('<svg></svg>')[1]
    assert check_html_text('<svg><title>  </title></svg>')[1]


def test_svg_file_title_aria_and_malformed():
    assert check_svg_text(GOOD_SVG_FILE) == (1, [])
    assert check_svg_text('<svg xmlns="http://www.w3.org/2000/svg" aria-label="Chart"></svg>') == (1, [])
    assert check_svg_text('<svg xmlns="http://www.w3.org/2000/svg"></svg>')[1]
    assert check_svg_text('<svg><title>unclosed')[1]


def test_collect_targets_recursive(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "a.html").write_text(GOOD_IMG)
    (tmp_path / "b.svg").write_text(GOOD_SVG_FILE)
    (tmp_path / "c.txt").write_text("nope")
    assert collect_targets(str(tmp_path / "missing"))[1]
    assert collect_targets(str(tmp_path / "c.txt"))[1]


def test_main_json_out_and_exit_codes(tmp_path, capsys):
    good = tmp_path / "good.html"
    good.write_text(GOOD_IMG)
    bad = tmp_path / "bad.html"
    bad.write_text('<img src="x.png">')
    assert main([str(good)]) == 0
    assert main([str(bad)]) == 1
    dest = tmp_path / "nested" / "report.json"
    assert main([str(tmp_path), "--out", str(dest)]) == 1
    report = json.loads(dest.read_text())
    assert report["schema"] == "l3-portfolio/alt-text-coverage/v1"
    assert report["checked"] == 2 and report["issue_count"] == 1
    assert report["coverage_pct"] == 50.0
    capsys.readouterr()  # drain human output from the single-file runs
    assert main([str(tmp_path), "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["file_count"] == 2
    assert main([str(tmp_path), "--max-alt-chars", "0"]) == 2


def test_build_report_totals(tmp_path):
    (tmp_path / "a.html").write_text(GOOD_IMG)
    (tmp_path / "b.svg").write_text(GOOD_SVG_FILE)
    report = build_report(sorted(tmp_path.glob("*.*")))
    assert report["checked"] == 2 and report["issue_count"] == 0
    assert report["coverage_pct"] == 100.0
