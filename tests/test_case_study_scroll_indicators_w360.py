import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_case_study_scroll_indicators_w360 import check_file, main

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / "site" / "case-studies"

GOOD = """<div class="tw" tabindex="0" role="region" aria-label="Scrollable data table: KV Geometry and Vision Breakthroughs"><table>
<caption class="tw-cap">KV geometry and vision breakthroughs measured values.</caption></table></div>"""


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def test_real_case_studies_clean():
    assert main(["--dir", str(CASE)]) == 0


def test_good_fixture_clean(tmp_path):
    assert check_file(_write(tmp_path, "ok.html", GOOD)) == []


def test_missing_caption_and_bad_prefix(tmp_path):
    bad = GOOD.replace('aria-label="Scrollable data table: KV Geometry and Vision Breakthroughs"',
                       'aria-label="Data table"').replace(
        '<caption class="tw-cap">KV geometry and vision breakthroughs measured values.</caption>', "")
    assert check_file(_write(tmp_path, "bad.html", bad)) == [
        "bad.html:0:ARIA_NOT_SCROLL_PREFIX:Data table",
        "bad.html:0:CAPTION_MISSING",
    ]


def test_label_caption_no_overlap(tmp_path):
    bad = GOOD.replace("KV Geometry and Vision Breakthroughs",
                       "Turn Latency Budget Stage by Stage")
    assert check_file(_write(tmp_path, "no.html", bad)) == [
        "no.html:0:LABEL_CAPTION_NO_OVERLAP"]


def test_bare_table_flagged(tmp_path):
    assert check_file(_write(tmp_path, "bare.html", "<table><tr><td>x</td></tr></table>"))


def test_cli_missing_dir():
    assert main(["--dir", "/nonexistent-case-studies-w360"]) == 2
