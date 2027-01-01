import json
import subprocess
import sys
from pathlib import Path

from tools.case_img_alt_cli import InputError, audit_text, main, scan

CLI = Path(__file__).with_name("case_img_alt_cli.py")
GOOD_MD = ("# Case study\n\n"
           "![Accuracy regression chart for the eval harness](chart.png)\n")
GOOD_HTML = ('<img src="chart.png" alt="Accuracy regression chart for the eval harness">\n'
             '<img src="decor.png" alt="" aria-hidden="true">\n')


def _codes(record):
    return {f["code"] for f in record["findings"]}


def test_good_markdown_and_html_pass():
    assert audit_text(GOOD_MD, "case.md")["ok"]
    rec = audit_text(GOOD_HTML, "case.html")
    assert rec["ok"] and rec["images"] == 2
    # Decorative empty alt passes only via aria-hidden; plain empty fails.
    assert "missing_alt" in _codes(audit_text('<img src="x.png" alt="">', "c.html"))


def test_missing_generic_short_and_filename_alt():
    md = ("![alt](a.png)\n![chart](b.png)\n![b](b.png)\n"
          "![](c.png)\n![Image of the eval results table](d.png)\n")
    rec = audit_text(md, "case.md")
    assert _codes(rec) == {"missing_alt", "too_short", "generic_alt", "redundant_prefix"}
    assert rec["images"] == 5
    # A descriptive alt under the custom minimum is flagged; raising it passes.
    text = "![Eval chart](x.png)\n"
    assert "too_short" in _codes(audit_text(text, "c.md", min_alt_chars=20))
    assert audit_text(text, "c.md", min_alt_chars=5)["ok"]


def test_duplicate_alt_air_gap_and_missing_src():
    md = ("![Accuracy regression chart for the eval harness](a.png)\n"
          "![Accuracy regression chart for the eval harness](b.png)\n"
          "![L2 GlassThorn showcase screenshot here](c.png)\n"
          "![Accuracy regression chart for the eval harness]()\n")
    codes = _codes(audit_text(md, "case.md"))
    assert {"duplicate_alt", "air_gap", "missing_src"} <= codes
    html = '<img alt="Accuracy regression chart for the eval harness">\n'
    assert "missing_src" in _codes(audit_text(html, "c.html"))


def test_reference_images_and_fenced_code_ignored():
    md = ("![Accuracy regression chart for the eval harness][chart]\n\n"
          "[chart]: chart.png\n\n```md\n![ignored alt](nope.png)\n```\n")
    rec = audit_text(md, "case.md")
    assert rec["images"] == 1 and rec["ok"]
    # Unresolved reference is not an image; inline HTML inside MD is scanned.
    md2 = '![Accuracy regression chart for the eval harness][missing]\n<img src="x.png">\n'
    rec = audit_text(md2, "case.md")
    assert rec["images"] == 1 and _codes(rec) == {"missing_alt"}


def test_scan_and_cli(tmp_path):
    good = tmp_path / "good.md"
    good.write_text(GOOD_MD)
    bad = tmp_path / "bad.md"
    bad.write_text("![alt](a.png)\n")
    records, summary = scan([str(tmp_path)])
    assert summary["files"] == 2 and summary["pass"] == 1 and summary["fail"] == 1
    assert summary["by_code"]["too_short"] == 1
    r = subprocess.run([sys.executable, str(CLI), str(good), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["schema"] == "l3-portfolio/case-img-alt/v1"
    out = tmp_path / "report.json"
    assert main([str(bad), "--json", "--out", str(out)]) == 1
    assert json.loads(out.read_text())["records"][0]["file"] == str(bad)
    assert main([str(tmp_path / "nope.md")]) == 2
    try:
        audit_text(GOOD_MD, "c.md", min_alt_chars=-1)
        raise AssertionError("expected InputError")
    except InputError:
        pass
