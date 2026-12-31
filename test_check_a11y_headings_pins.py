#!/usr/bin/env python3
"""test_check_a11y_headings_pins.py — wave-177 living pins for
scripts/check_a11y_headings.py (queue head wt4_cua_grounding_v2-w2415-2).

Pins the contract: the single-h1 law (h1_missing / h1_multiple), the
non-skipping hierarchy law (heading_skip with detail+line, rises legal,
skip-checks deferred to h1_missing when the root is unresolvable), the
landmark laws (main_missing / main_multiple / nav_missing, role="main" and
role="navigation" equivalence, multiple navs legal), CDATA/comment safety
(script/style/comment pseudo-headings never count), deterministic
(kind, detail, line) + (file, kind, detail, line) sorts, collect_targets
hidden-dir skip + explicit-files law, the read-only law, --json reporter
shape, exit-code law 0/2/1, and the live site census (guarded).
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
SCRIPT = REPO / "scripts" / "check_a11y_headings.py"

_spec = importlib.util.spec_from_file_location("check_a11y_headings", SCRIPT)
cah = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cah)

CLEAN = """<!doctype html><html><head><title>t</title></head><body>
<h1>Page</h1><nav><a href="/">nav</a></nav>
<main><h2>Section</h2><p>x</p><h3>Sub</h3></main>
</body></html>"""


def _kinds(fs):
    return sorted({f["kind"] for f in fs})


def _cli(*extra):
    return subprocess.run([sys.executable, str(SCRIPT), *extra],
                          capture_output=True, text=True)


# --- t1: clean page ----------------------------------------------------------
def test_t1_clean_page_no_findings():
    assert cah.audit_html(CLEAN) == []


# --- t2: h1_multiple ---------------------------------------------------------
def test_t2_h1_multiple():
    fs = cah.audit_html("<h1>a</h1><main><nav/></main><h1>b</h1>")
    assert _kinds(fs) == ["h1_multiple"]
    assert fs[0]["detail"] == "2 <h1> elements"


# --- t3: h1_missing defers skip checks (no double flag) ----------------------
def test_t3_h1_missing_no_double_flag():
    fs = cah.audit_html("<h2>a</h2><h4>b</h4><main></main><nav></nav>")
    assert _kinds(fs) == ["h1_missing"]


# --- t4: heading_skip detail + line ------------------------------------------
def test_t4_heading_skip_detail_and_line():
    fs = cah.audit_html("<h1>a</h1><h3>b</h3><main></main><nav></nav>")
    assert _kinds(fs) == ["heading_skip"]
    assert fs[0]["detail"] == "h1->h3"
    assert fs[0]["line"] == 1


# --- t5: multiple skips tracked; rises always legal ---------------------------
def test_t5_skip_law_rises_legal():
    fs = cah.audit_html(
        "<h1>a</h1><h2>b</h2><h4>c</h4><h3>d</h3><h2>e</h2>"
        "<main></main><nav></nav>")
    skips = [f for f in fs if f["kind"] == "heading_skip"]
    assert [f["detail"] for f in skips] == ["h2->h4"]
    assert [f["line"] for f in skips] == [1]


# --- t6: landmark laws + role equivalence -------------------------------------
def test_t6_landmark_laws():
    fs = cah.audit_html('<h1>a</h1><div role="navigation"></div><h2>b</h2>')
    assert _kinds(fs) == ["main_missing"]
    assert cah.audit_html(
        '<h1>a</h1><main></main><div role="navigation"></div>') == []
    fs = cah.audit_html("<h1>a</h1><main></main><main></main><nav></nav>")
    assert _kinds(fs) == ["main_multiple"]
    fs = cah.audit_html("<h1>a</h1><main></main>")
    assert _kinds(fs) == ["nav_missing"]


# --- t7: multiple navs legal (site nav + footer nav) ---------------------------
def test_t7_multiple_nav_legal():
    fs = cah.audit_html(
        "<h1>a</h1><nav></nav><main></main><nav><a>x</a></nav>")
    assert fs == []


# --- t8: script/style/comment pseudo-headings never count ----------------------
def test_t8_cdata_comment_safety():
    fs = cah.audit_html(
        '<h1>a</h1><main></main><nav></nav>'
        '<!-- <h2>b</h2> --><script>var t = "<h3>c</h3>";</script>'
        '<style>h1 { color: red }</style>')
    assert fs == []


# --- t9: audit-level determinism ------------------------------------------------
def test_t9_audit_findings_sorted():
    fs = cah.audit_html("<h1>a</h1><h1>b</h1><h1>c</h1><h3>d</h3>")
    assert fs == sorted(fs, key=lambda v: (v["kind"], v["detail"],
                                           v["line"] or 0))
    assert _kinds(fs) == ["h1_multiple", "heading_skip", "main_missing",
                          "nav_missing"]


# --- t10: importable API surface --------------------------------------------------
def test_t10_api_surface():
    for name in ("audit_html", "check_file", "collect_targets", "run_audit",
                 "main"):
        assert callable(getattr(cah, name)), name
    assert cah.SCHEMA == "l3-portfolio/a11y-headings/v1"


# --- t11: collect_targets hidden-dir skip + explicit-files law --------------------
def test_t11_collect_targets_laws(tmp_path):
    site = tmp_path / "site"
    (site / ".git").mkdir(parents=True)
    (site / "sub").mkdir()
    for p in (site / "b.html", site / "a.html", site / ".git" / "c.html",
              site / "sub" / "d.html"):
        p.write_text("<h1></h1>", encoding="utf-8")
    got = [str(p.relative_to(site)) for p in cah.collect_targets(site)]
    assert got == ["a.html", "b.html", "sub/d.html"], got
    assert cah.collect_targets(site, [site / "b.html"]) == [site / "b.html"]


# --- t12: CLI rc law 0/2/1 via tmp_path --------------------------------------------
def test_t12_cli_rc_law(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "ok.html").write_text(CLEAN, encoding="utf-8")
    r = _cli("--site", str(site))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "clean" in r.stdout
    (site / "bad.html").write_text("<h2>x</h2>", encoding="utf-8")
    r = _cli("--site", str(site))
    assert r.returncode == 2, r.stdout + r.stderr
    r = _cli("--site", str(tmp_path / "nope"))
    assert r.returncode == 1
    assert "ERROR" in r.stderr


# --- t13: --json reporter shape --------------------------------------------------------
def test_t13_json_reporter_shape(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "a.html").write_text("<h1>a</h1><h3>b</h3><main></main><nav></nav>",
                                 encoding="utf-8")
    r = _cli("--site", str(site), "--json")
    assert r.returncode == 2
    doc = json.loads(r.stdout)
    assert doc["schema"] == cah.SCHEMA
    assert doc["files_scanned"] == 1
    assert doc["violation_count"] == 1
    assert doc["summary"] == {"heading_skip": 1}
    v = doc["violations"][0]
    assert v["kind"] == "heading_skip" and v["file"] == "a.html"
    assert v["detail"] == "h1->h3" and v["line"] == 1


# --- t14: read-only law (mtime + size unchanged) ------------------------------------------
def test_t14_read_only_law(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    f = site / "a.html"
    f.write_text(CLEAN, encoding="utf-8")
    before = (f.stat().st_mtime_ns, f.stat().st_size)
    cah.run_audit(site)
    assert (f.stat().st_mtime_ns, f.stat().st_size) == before


# --- t15: live site census (guarded) ---------------------------------------------------------
def test_t15_live_site_census_sorted():
    site = REPO / "site"
    if not site.is_dir():
        return
    n, findings = cah.run_audit(site)
    assert n >= 40, n
    files = [v["file"] for v in findings]
    assert files == sorted(files), "live findings must be file-sorted"
    summary: dict[str, int] = {}
    for v in findings:
        summary[v["kind"]] = summary.get(v["kind"], 0) + 1
    assert len(findings) == sum(summary.values())
