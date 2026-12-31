"""W583 — check_print_chrome_readability_w583.py pins (9)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLI = ROOT / "scripts" / "check_print_chrome_readability_w583.py"

sys.path.insert(0, str(ROOT / "scripts"))
import check_print_chrome_readability_w583 as gw  # noqa: E402


def run(args, cwd=ROOT):
    return subprocess.run(
        [sys.executable, str(CLI), *args],
        capture_output=True, text=True, cwd=str(cwd))


def page(site, name, body):
    cs = site / "case-studies"
    cs.mkdir(parents=True, exist_ok=True)
    (cs / name).write_text(
        f'<html><head><link rel="stylesheet" href="../style.css"></head>'
        f"{body}</html>", encoding="utf-8")


def css(site, text):
    site.mkdir(parents=True, exist_ok=True)
    (site / "style.css").write_text(text, encoding="utf-8")


CHROME_HTML = ('<body class="x"><header class="nav"><nav>z</nav></header>'
               '<nav class="cs-crumb">b</nav><nav class="cs-pager">p</nav>'
               "<footer>f</footer></body>")


def test_clean_page_no_findings(tmp_path):
    site = tmp_path / "site"
    css(site, "@media print{.nav,.cs-crumb,.cs-pager{display:none!important}"
              "footer{display:none!important}@page{margin:8mm 10mm}}")
    page(site, "a.html", CHROME_HTML)
    r = run(["--site", str(site)])
    assert r.returncode == 0, r.stdout + r.stderr
    assert "findings: 0" in r.stdout


def test_p1_breadcrumb_not_hidden_while_sibling_exonerated(tmp_path):
    # .nav + .cs-pager hidden; .cs-crumb named NOWHERE -> the exact live
    # style.css situation (line 1610 hides .cs-pager, nothing hides crumb).
    site = tmp_path / "site"
    css(site, "@media print{.nav,.cs-pager{display:none}"
              "footer{display:none}@page{margin:10mm}}")
    page(site, "a.html", CHROME_HTML)
    r = run(["--site", str(site), "--json"])
    assert r.returncode == 1
    d = json.loads(r.stdout)
    assert [f["rule"] for f in d["findings"]] == ["P1_chrome_not_hidden"]
    assert "cs-crumb" in d["findings"][0]["detail"]


def test_display_none_elsewhere_does_not_exonerate(tmp_path):
    # W262's vacuity gap: display:none exists in scope (for .nav) but the
    # breadcrumb ships. Whole-scope regex passes; per-rule prelude fails.
    site = tmp_path / "site"
    css(site, "@media print{.nav{display:none}.other{display:none}"
              "footer{display:none}@page{margin:10mm}}")
    page(site, "a.html", CHROME_HTML)
    d = json.loads(run(["--site", str(site), "--json"]).stdout)
    assert {f["detail"].split("'")[1] for f in d["findings"]} == \
        {".cs-crumb", ".cs-pager"}


def test_body_class_qualifier_exoneration(tmp_path):
    # style.css hides footer ONLY for body.landing-page; a case page without
    # that class still prints its footer -> finding; a plain footer rule
    # clears it.
    site = tmp_path / "site"
    css(site, "@media print{.nav,.cs-crumb,.cs-pager{display:none}"
              "footer{display:none}body.landing-page footer{display:none}"
              "@page{margin:10mm}}")
    page(site, "a.html", CHROME_HTML)
    d = json.loads(run(["--site", str(site), "--json"]).stdout)
    assert d["summary"]["findings"] == 0  # plain footer{display:none} present
    css(site, "@media print{.nav,.cs-crumb,.cs-pager{display:none}"
              "body.landing-page footer{display:none}@page{margin:10mm}}")
    d = json.loads(run(["--site", str(site), "--json"]).stdout)
    rules = [(f["rule"], f["detail"].split("'")[1]) for f in d["findings"]]
    assert rules == [("P1_chrome_not_hidden", "footer")], rules


def test_p2_margin_oversize_and_missing(tmp_path):
    site = tmp_path / "site"
    css(site, "@media print{.nav,.cs-crumb,.cs-pager,footer{display:none}"
              "@page{margin:4cm}}")  # 40mm > 20mm bound
    page(site, "a.html", CHROME_HTML)
    d = json.loads(run(["--site", str(site), "--json"]).stdout)
    assert d["summary"]["by_rule"] == {"P2_page_margin_unsafe": 1}
    assert "40.0mm" in d["findings"][0]["detail"]
    css(site, "@media print{.nav,.cs-crumb,.cs-pager,footer{display:none}}")
    d = json.loads(run(["--site", str(site), "--json"]).stdout)
    assert "no @page margin" in d["findings"][0]["detail"]


def test_chrome_absent_from_page_is_not_audited(tmp_path):
    # A page with no nav/footer at all: hiding nothing chrome is clean;
    # unused selectors in the sheet must not force anything either.
    site = tmp_path / "site"
    css(site, "@media print{@page{margin:10mm}}")
    page(site, "a.html", "<body><main><p>text</p></main></body>")
    assert run(["--site", str(site)]).returncode == 0


def test_input_laws_and_boundary(tmp_path, monkeypatch):
    assert run(["--site", str(tmp_path / "nope")]).returncode == 2
    site = tmp_path / "site"
    site.mkdir()
    assert run(["--site", str(site)]).returncode == 2  # no pages in scope
    page(site, "a.html", CHROME_HTML)
    monkeypatch.setattr(gw, "BOUNDARY_PREFIXES", (str(site.resolve()),))
    assert gw.main(["--site", str(site)]) == 3


def test_determinism_bytes_identical(tmp_path):
    site = tmp_path / "site"
    css(site, "@media print{@page{margin:10mm}}")
    page(site, "a.html", CHROME_HTML)
    a = run(["--site", str(site), "--json"]).stdout
    b = run(["--site", str(site), "--json"]).stdout
    assert a == b and json.loads(a)["schema"] == \
        "l3-portfolio/print-chrome-readability/v1"


def test_live_site_pin():
    # Falsified against the served tree: 6 case-study pages; W262
    # check_print_css.py says 0 violations (vacuous display:none), while 5
    # pages print their breadcrumb (only qwen4 hides .cs-crumb inline) and
    # all 6 print the footer cross-link bar; @page 8mm/10mm passes P2.
    d = json.loads(run(["--json"]).stdout)
    assert d["pages_audited"] == 6
    assert d["summary"]["by_rule"] == {"P1_chrome_not_hidden": 11}
    crumbs = sorted(f["page"] for f in d["findings"] if "cs-crumb" in f["detail"])
    assert len(crumbs) == 5 and all("case-studies" in p for p in crumbs)
    qwen = "site/case-studies/qwen4-3toad-mtp-cache-agent914.html"
    qf = [f for f in d["findings"] if f["page"] == qwen]
    assert len(qf) == 1 and qf[0]["detail"].startswith("footer block")
