import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_exec_lead_parity_w362 import check_file, main

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / "site" / "case-studies"

GOOD = """<p><strong>Bottom line:</strong> Separate compute lanes cut listening latency 2.7 seconds to 144 milliseconds in the live session.</p>
<p><strong>So what:</strong> Splitting the lanes keeps the live session fast at zero extra quota cost for the fleet.</p>"""


def _write(tmp_path, text):
    p = tmp_path / "x.html"
    p.write_text(text, encoding="utf-8")
    return p


def test_real_case_studies_clean():
    assert main(["--dir", str(CASE)]) == 0


def test_good_fixture_clean(tmp_path):
    assert check_file(_write(tmp_path, GOOD)) == []


def test_missing_and_short(tmp_path):
    bad = GOOD.replace("<p><strong>So what:</strong> Splitting the lanes keeps the live session fast at zero extra quota cost for the fleet.</p>", "")
    assert check_file(_write(tmp_path, bad)) == ["x.html:MISSING_SO_WHAT"]
    short = GOOD.replace("Separate compute lanes cut listening latency 2.7 seconds to 144 milliseconds in the live session.",
                         "Lanes help.")
    assert check_file(_write(tmp_path, short)) == ["x.html:Bottom line_LEAD_TOO_SHORT:2", "x.html:LEAD_LENGTH_DIFF:2 vs 16"]


def test_length_diff_and_duplicate(tmp_path):
    long_bl = GOOD.replace(
        "Separate compute lanes cut listening latency 2.7 seconds to 144 milliseconds in the live session.",
        "Separate compute lanes cut listening latency 2.7 seconds to 144 milliseconds in the live session and in every replayed trace across the fleet during the whole evaluation window.")
    assert "LEAD_LENGTH_DIFF" in check_file(_write(tmp_path, long_bl))[0]
    dup = GOOD.replace("Splitting the lanes keeps the live session fast at zero extra quota cost for the fleet.",
                       "Separate compute lanes cut listening latency in the live session.")
    assert check_file(_write(tmp_path, dup)) == ["x.html:LEADS_NEAR_DUPLICATE"]


def test_cli_missing_dir():
    assert main(["--dir", "/nonexistent-w362"]) == 2
