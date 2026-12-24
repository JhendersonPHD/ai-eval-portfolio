"""W412 print-CSS checklist-page pins (2026-12-24).

Focus: portfolio case-study one-pager PDF / print-CSS checklist page.
Surfaces: scripts/check_print_css.py (house checker, W340-pinned),
site/print-checklist.html (new checklist page), and the CS 25 flagship
print-polish block in site/case-studies/qwen4-3toad-mtp-cache-agent914.html.

Pins:
  P1  live checker: --scope case-studies -> rc 0, 6 pages, 0 violations
  P2  checklist page audits clean (--files) and publishes all four
      checker rule names plus the W409/W337 polish laws
  P3  CS 25 polish laws: interactive chrome hidden in print, summary
      units break-inside:avoid, light-on-print via W337 tokens, and the
      .print-url stamp carries the absolute page URL; flagship still
      audits clean
  P4  negative control: each checker law fires on a tmp fixture that
      misses it (audit_page imported from the checker source)
  P5  rc law: clean fixture -> 0, violating fixture -> 1 (CLI --files)
  P6  determinism: two --json runs byte-identical
  P7  parity: every rule name in the checker source appears on the
      checklist page (the checklist cannot drift from the checker)
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
CLI = REPO / "scripts" / "check_print_css.py"
SITE = REPO / "site"
CHECKLIST = SITE / "print-checklist.html"
FLAGSHIP = SITE / "case-studies" / "qwen4-3toad-mtp-cache-agent914.html"
BASE = "https://jonathonhendersonphd.com"

RULES = {
    "print_media_missing",
    "page_break_avoid_missing",
    "print_chrome_not_hidden",
    "page_margin_missing",
}


def _load_checker():
    spec = importlib.util.spec_from_file_location("check_print_css_w412", CLI)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI), *args],
        capture_output=True, text=True, timeout=120,
    )


def _fixtures(tmp_path: Path) -> tuple[Path, Path, Path]:
    bare = tmp_path / "bare.html"
    bare.write_text(
        "<!doctype html><html><head><title>x</title></head>"
        "<body><p>hi</p></body></html>",
        encoding="utf-8",
    )
    nochrome = tmp_path / "nochrome.html"
    nochrome.write_text(
        "<!doctype html><html><head><title>x</title>"
        "<style>@media print{.x{color:red}}@page{margin:2cm}</style></head>"
        '<body><div class="card">c</div></body></html>',
        encoding="utf-8",
    )
    clean = tmp_path / "clean.html"
    clean.write_text(
        "<!doctype html><html><head><title>x</title>"
        "<style>@media print{.card{break-inside:avoid;display:none}}"
        "@page{margin:2cm}</style></head>"
        '<body><div class="card">c</div></body></html>',
        encoding="utf-8",
    )
    return bare, nochrome, clean


def test_p1_live_checker_case_studies_clean():
    r = _run_cli("--scope", "case-studies", "--json")
    assert r.returncode == 0, r.stderr
    payload = json.loads(r.stdout)
    assert payload["pages_audited"] == 6
    assert payload["pages_with_print_block"] == 6
    assert payload["violation_count"] == 0


def test_p2_checklist_page_audited_and_publishes_laws():
    r = _run_cli("--files", str(CHECKLIST), "--json")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["violation_count"] == 0
    html = CHECKLIST.read_text(encoding="utf-8")
    for rule in RULES:
        assert rule in html, rule
    for law in ("light-on-print", "url-law", "summary-integrity"):
        assert law in html, law
    assert "break-inside" in html
    assert "@page" in html
    assert "check_print_css.py" in html

def test_p5_rc_law_clean_zero_violating_one():
    # CLI --files resolves paths relative to the repo root, so the rc law
    # is pinned with real repo pages: the checklist page audits clean, the
    # zombie-trace demo page misses print media + @page (scope-all report).
    assert _run_cli("--files", str(CHECKLIST)).returncode == 0
    r = _run_cli("--files", str(SITE / "agent-zombie-trace-waterfall-demo.html"))
    assert r.returncode == 1, r.stdout

def test_p3_flagship_cs25_print_polish_laws():
    text = FLAGSHIP.read_text(encoding="utf-8")
    # screen-hidden URL stamp + the element itself (W409 url-law)
    assert ".print-url{display:none}" in text
    assert (
        f'<div class="print-url">{BASE}/case-studies/'
        "qwen4-3toad-mtp-cache-agent914.html</div>"
    ) in text
    marker = text.index("W412")
    block = text[marker:text.index("</style>", marker)]
    # interactive chrome hidden in print
    assert "display:none!important" in block
    for chrome in (".cs-pager", ".cs-crumb", ".play-overlay", ".cs25-sim"):
        assert chrome in block, chrome
    # summary units stay whole on one page
    assert "break-inside:avoid" in block
    for unit in (".pb-card", ".ps-card", ".proof-strip", ".cs-evidence",
                 ".arch-box", ".cs25-table"):
        assert unit in block, unit
    # light-on-print via W337 print tokens
    assert "background:#fff!important" in block
    assert "--print-ink" in block
    # the polished flagship still audits clean
    r = _run_cli("--files", str(FLAGSHIP), "--json")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["violation_count"] == 0


def test_p4_each_law_fires_on_a_missing_fixture(tmp_path):
    mod = _load_checker()
    bare, nochrome, clean = _fixtures(tmp_path)
    v_bare = {v["rule"] for v in mod.audit_page(bare, tmp_path, tmp_path)["violations"]}
    assert v_bare == {"print_media_missing", "page_margin_missing"}
    v_chrome = {v["rule"] for v in mod.audit_page(nochrome, tmp_path, tmp_path)["violations"]}
    assert v_chrome == {"page_break_avoid_missing", "print_chrome_not_hidden"}
    v_clean = mod.audit_page(clean, tmp_path, tmp_path)["violations"]
    assert v_clean == []


def test_p6_json_report_deterministic():
    a = _run_cli("--scope", "case-studies", "--json")
    b = _run_cli("--scope", "case-studies", "--json")
    assert a.returncode == b.returncode == 0
    assert a.stdout == b.stdout
    payload = json.loads(a.stdout)
    viol = payload["violations"]
    assert viol == sorted(viol, key=lambda v: (v["file"], v["rule"]))


def test_p7_checklist_parity_with_checker_source():
    src = CLI.read_text(encoding="utf-8")
    src_rules = set(re.findall(r'"rule":\s*"([a-z_]+)"', src))
    assert src_rules == RULES
    html = CHECKLIST.read_text(encoding="utf-8")
    for rule in src_rules:
        assert rule in html, f"checklist page drifted from checker: {rule}"