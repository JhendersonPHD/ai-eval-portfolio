#!/usr/bin/env python3
"""Wave 262 pins — check_print_css.py laws (print-CSS audit & page-break
checker for the recruiter case-study printouts).

Ten pins: exit-code law (0 clean / 1 violations / 2 usage), the four rule
detections, legacy page-break-inside acceptance, JSON report shape +
determinism, scope law (default = case-studies only), external-sheet
disclosure, and a live-repo tie law.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
CLI = REPO / "scripts" / "check_print_css.py"
SITE = REPO / "site"

CLEAN = """<!doctype html><html><head><style>
.card { border: 1px solid #ccc; }
@media print { .card { break-inside: avoid; } .nav { display: none; } }
@page { margin: 18mm; }
</style></head><body><nav class="nav">n</nav><div class="card">c</div></body></html>"""

NO_PRINT = """<!doctype html><html><head><style>.card { border: 1px solid #ccc; }</style>
</head><body><div class="card">c</div></body></html>"""

PARTIAL = """<!doctype html><html><head><style>
@media print { .card { color: #000; } }
@page { size: A4; }
</style></head><body><div class="card">c</div><div class="hero-box">b</div></body></html>"""

LEGACY_AVOID = """<!doctype html><html><head><style>
@media print { .card { page-break-inside: avoid; } .nav { display: none; } }
@page { margin: 12mm; }
</style></head><body><nav class="nav">n</nav><div class="card">c</div></body></html>"""

NO_MARGIN = """<!doctype html><html><head><style>
@media print { .card { break-inside: avoid; } .nav { display: none; } }
@page { size: A4; }
</style></head><body><nav class="nav">n</nav><div class="card">c</div></body></html>"""


def _fixture(tmp_path: Path, name: str, html: str) -> Path:
    site = tmp_path / "site"
    cs = site / "case-studies"
    cs.mkdir(parents=True)
    (cs / name).write_text(html, encoding="utf-8")
    return site


def _run(site: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI), "--site", str(site), *extra],
        capture_output=True, text=True, timeout=30,
    )


def _report(site: Path, *extra: str) -> dict:
    r = _run(site, "--json", *extra)
    assert r.returncode in (0, 1), r.stderr
    return json.loads(r.stdout)


# --- L1 exit-code law -------------------------------------------------------

def test_rc_law_clean_zero_violations_one(tmp_path):
    site = _fixture(tmp_path, "clean.html", CLEAN)
    r = _run(site)
    assert r.returncode == 0, r.stdout + r.stderr
    assert _report(site)["violation_count"] == 0
    site2 = _fixture(tmp_path / "b", "noprint.html", NO_PRINT)
    assert _run(site2).returncode == 1


def test_rc_law_usage_errors_two(tmp_path):
    site = _fixture(tmp_path, "clean.html", CLEAN)
    r = _run(site, "--files", str(site / "case-studies" / "ghost.html"))
    assert r.returncode == 2
    empty = tmp_path / "empty" / "site" / "case-studies"
    empty.mkdir(parents=True)
    assert _run(empty.parent).returncode == 2


# --- L2 rule detections -----------------------------------------------------

def test_rule_print_media_missing(tmp_path):
    site = _fixture(tmp_path, "a.html", NO_PRINT)
    rep = _report(site)
    rules = {v["rule"] for v in rep["violations"]}
    assert "print_media_missing" in rules
    assert rep["pages_with_print_block"] == 0


def test_rule_page_break_avoid_and_chrome(tmp_path):
    site = _fixture(tmp_path, "p.html", PARTIAL)
    rep = _report(site)
    rules = {v["rule"] for v in rep["violations"]}
    assert "page_break_avoid_missing" in rules
    assert "print_chrome_not_hidden" in rules
    detail = next(v["detail"] for v in rep["violations"]
                  if v["rule"] == "page_break_avoid_missing")
    assert "card" in detail and "hero-box" in detail
    # clean page: break-inside:avoid present, chrome hidden
    site2 = _fixture(tmp_path / "c", "clean.html", CLEAN)
    assert {v["rule"] for v in _report(site2)["violations"]} == set()


def test_legacy_page_break_inside_accepted(tmp_path):
    site = _fixture(tmp_path, "l.html", LEGACY_AVOID)
    assert _report(site)["violation_count"] == 0


def test_rule_page_margin_missing(tmp_path):
    site = _fixture(tmp_path, "m.html", NO_MARGIN)
    rep = _report(site)
    rules = {v["rule"] for v in rep["violations"]}
    assert "page_margin_missing" in rules
    site2 = _fixture(tmp_path / "c", "clean.html", CLEAN)
    assert all(v["rule"] != "page_margin_missing"
               for v in _report(site2)["violations"])


# --- L3 report shape, determinism, scope law --------------------------------

def test_json_shape_and_determinism(tmp_path):
    site = _fixture(tmp_path, "p.html", PARTIAL)
    r1 = _run(site, "--json")
    r2 = _run(site, "--json")
    assert r1.stdout == r2.stdout  # byte-identical deterministic output
    rep = json.loads(r1.stdout)
    assert rep["schema"] == "l3-portfolio/print-css-audit/v1"
    assert rep["pages_audited"] == 1
    keys = set(rep["violations"][0])
    assert keys == {"file", "rule", "detail"}
    vs = rep["violations"]
    assert vs == sorted(vs, key=lambda v: (v["file"], v["rule"], v["detail"]))


def test_scope_law_default_case_studies_only(tmp_path):
    site = tmp_path / "site"
    (site / "case-studies").mkdir(parents=True)
    (site / "case-studies" / "cs.html").write_text(CLEAN)
    (site / "index.html").write_text(NO_PRINT)  # would add violations
    (site / "audit.html").write_text(NO_PRINT)  # second root page for scope=all
    rep = _report(site)
    assert rep["pages_audited"] == 1
    assert rep["scope"] == "case-studies"
    rep_all = _report(site, "--scope", "all")
    assert rep_all["pages_audited"] == 2
    assert rep_all["scope"] == "all"


def test_external_sheet_disclosure_and_live_tie(tmp_path):
    site = _fixture(tmp_path, "e.html",
                    CLEAN.replace("</head>", '<link rel="stylesheet" href="x.css"></head>'))
    rep = _report(site)
    assert rep["violation_count"] == 0
    assert rep["external_sheet_pages"] == 1
    # live-repo tie: real case-studies dir audits with structural validity
    r = _run(SITE, "--json")
    assert r.returncode in (0, 1), r.stderr
    live = json.loads(r.stdout)
    cs = sorted((SITE / "case-studies").glob("*.html"))
    assert live["pages_audited"] == len(cs)
    assert live["schema"] == "l3-portfolio/print-css-audit/v1"
    for v in live["violations"]:
        assert v["rule"] in {"print_media_missing", "page_break_avoid_missing",
                             "print_chrome_not_hidden", "page_margin_missing"}