import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_exec_evidence_grounding_w366 import check_file, main

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"

GOOD = """<section class="exec-summary"><p><strong>Bottom line:</strong> Demo verdict.</p>
<p><strong>Evidence:</strong> The census table below mirrors result.json row for row, machine-checked.</p></section>"""


def _write(tmp_path, text):
    p = tmp_path / "x.html"
    p.write_text(text, encoding="utf-8")
    return p


def test_real_site_clean():
    assert main(["--dir", str(SITE)]) == 0


def test_good_and_non_exec_pages(tmp_path):
    assert check_file(_write(tmp_path, GOOD)) == []
    assert check_file(_write(tmp_path, "<p>No exec summary here.</p>")) == []


def test_missing_short_and_ungrounded(tmp_path):
    assert check_file(_write(tmp_path, '<section class="exec-summary"><p><strong>Bottom line:</strong> Demo.</p></section>')) == [
        "x.html:EVIDENCE_MISSING"]
    short = GOOD.replace("The census table below mirrors result.json row for row, machine-checked.",
                         "See the table below.")
    assert check_file(_write(tmp_path, short)) == ["x.html:EVIDENCE_TOO_SHORT:4"]
    bare = GOOD.replace("The census table below mirrors result.json row for row, machine-checked.",
                        "The results are strong and the approach works well for everyone.")
    assert check_file(_write(tmp_path, bare)) == ["x.html:EVIDENCE_UNGROUNDED"]


def test_digit_alone_grounds(tmp_path):
    ok = GOOD.replace("The census table below mirrors result.json row for row, machine-checked.",
                      "Measured 9/9 faults caught with recall 1.0 across the seeded run.")
    assert check_file(_write(tmp_path, ok)) == []


def test_cli_missing_dir():
    assert main(["--dir", "/nonexistent-w366"]) == 2
