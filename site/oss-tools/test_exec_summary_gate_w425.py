import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from exec_summary_gate import check_page, main  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
SUMMARY = "CS 99 — Demo: 42.0 tok/s measured on 2 nodes. | https://example.com/x.html"
GOOD = f"""<h1>Demo</h1>
<button data-cite="{SUMMARY}">Copy</button>
<pre class="cite-pre">{SUMMARY}</pre>
<div class="tw" tabindex="0" role="region" aria-label="Scrollable data table"><table><tr><td>1</td></tr></table></div>"""


def test_good_page_passes():
    assert check_page(GOOD)["passes"]


def test_cite_pre_parity_failure():
    r = check_page(GOOD.replace("42.0 tok/s", "43.0 tok/s", 1))
    assert not r["passes"] and any("differ" in e for e in r["errors"])


def test_no_metric_and_filler_fail():
    s = "Demo — just a vague claim with no numbers. | https://example.com/x.html"
    page = GOOD.replace(SUMMARY, s)
    r = check_page(page)
    assert not r["passes"] and any("numeric metric" in e for e in r["errors"])
    assert any("filler" in e for e in r["errors"])


def test_unwrapped_table_and_two_h1_fail():
    page = GOOD.replace('<div class="tw" tabindex="0" role="region" aria-label="Scrollable data table">', "")
    page = page.replace("</div>", "", 1)
    r = check_page(page + "<h1>Second</h1>")
    assert not r["passes"] and any("wrappers" in e for e in r["errors"])
    assert any("exactly one h1" in e for e in r["errors"])


def test_real_case_studies_pass():
    assert main(["--dir", str(REPO / "site/case-studies")]) == 0


def test_cli_real_dir_exit_0():
    p = subprocess.run([sys.executable, str(Path(__file__).parent / "exec_summary_gate.py"),
                        "--dir", str(REPO / "site/case-studies")], capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr


def test_cli_missing_dir_exit_2(tmp_path):
    assert main(["--dir", str(tmp_path / "nope")]) == 2
