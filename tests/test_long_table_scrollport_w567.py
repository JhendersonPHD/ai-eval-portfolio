"""W567: the long-table scrollport law holds on EVERY page, not just the ones
that link style.css.

W559 capped `.tw.max-h,.tw[data-long-table]` at `max-height:min(480px,70vh)`
with `overflow-y:auto`, so the sticky `thead th` in a >=11-row table has a box
to stick inside on a phone. W560 extended the tagging to style.css-linked
top-level pages but explicitly deferred the eight `*-lab.html` pages: they ship
their own stylesheet, never link style.css, and would be handled "once those
sheets gain a cap of their own". They have one now.

W567:

1. Tags the 17 remaining uncapped >=11-row `.tw` wrappers with
   `data-long-table="1"` — the 16 across the eight lab pages plus the
   phd-grant-eval-crosswalk grant table (11 rows), which was silently uncapped
   and had made the W560 test RED since 52056ddc added it. The grant wrapper's
   attribute order is normalised to the site convention
   (`class tabindex role aria-label ...`) so W560's startswith pin covers it.
2. Re-declares the law in all eight lab sheets: an `@media screen` cap and an
   `@media print` uncap, both appended after each sheet's existing print block
   so the uncap wins the cascade. Paper has no scrollbar; a capped overflow box
   prints its first screenful and silently drops the rest.
3. Adds scripts/check_long_table_scrollport_site_wide.py and pins it green
   here, so a future wave that tags a wrapper without a sheet law (or writes a
   sheet law without tags) fails one test instead of shipping inert headers.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
GATE = ROOT / "scripts" / "check_long_table_scrollport_site_wide.py"

LABS = [
    "benchmark-repro-oss-lab",
    "calibration-pareto-safety-eval-lab",
    "cwv-csp-print-hygiene-lab",
    "eval-schema-transcript-lab",
    "jsonld-sitemap-readability-lab",
    "print-viewport-iframe-nav-a11y-lab",
    "responsive-srcset-fieldset-lab",
    "svg-picture-zindex-a11y-lab",
]
TAGGED = [(f"{lab}.html", 2) for lab in LABS] + [
    ("phd-grant-eval-crosswalk.html", 1)]

CAP = re.compile(r"\.tw\[data-long-table\]\{[^}]*max-height:min\(480px,70vh\)"
                 r"[^}]*overflow-y:auto[^}]*\}")
UNCAP = re.compile(r"\.tw\[data-long-table\]\{[^}]*max-height:none"
                   r"[^}]*overflow:visible[^}]*\}")
SCREEN_BEFORE = re.compile(r"@media screen\s*\{[^{}]*$")


def _gate(site: Path):
    return subprocess.run(
        [sys.executable, str(GATE), "--root", str(site)],
        capture_output=True, text=True)


def test_lab_sheets_define_the_cap_and_the_print_uncap():
    for lab in LABS:
        css = (SITE / f"{lab}.css").read_text(encoding="utf-8")
        cap, uncap = CAP.search(css), UNCAP.search(css)
        assert cap, f"{lab}.css missing the .tw[data-long-table] cap"
        assert uncap, f"{lab}.css missing the print uncap (rows vanish on paper)"
        assert uncap.start() > cap.start(), (
            f"{lab}.css: uncap must come AFTER the cap or the cascade keeps it")


def test_lab_cap_sits_inside_a_screen_block():
    for lab in LABS:
        css = (SITE / f"{lab}.css").read_text(encoding="utf-8")
        m = CAP.search(css)
        # innermost open block before the cap is the @media screen prelude
        assert SCREEN_BEFORE.search(css[:m.start()]), (
            f"{lab}.css: cap must live inside an @media screen block, not at "
            "top level where it would fight the print uncap in no-media scope")


def test_seventeen_wrappers_now_carry_the_attribute():
    total = 0
    for name, expected in TAGGED:
        html = (SITE / name).read_text(encoding="utf-8")
        found = html.count('data-long-table="1"')
        assert found == expected, (
            f"{name}: expected {expected} tagged wrappers, got {found}")
        total += found
    assert total == 17
    grant = (SITE / "phd-grant-eval-crosswalk.html").read_text(encoding="utf-8")
    tag = re.search(r'<div class="tw"[^>]*>', grant).group(0)
    assert tag.startswith('<div class="tw" tabindex="0" role="region" aria-label="')
    assert tag.endswith('data-long-table="1">'), tag


def test_gate_reports_zero_violations_on_the_real_site():
    r = _gate(SITE)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "violations=0" in r.stdout
    assert "long=28" in r.stdout, r.stdout  # 17 W567 + 10 W559/W560 + 1 W422 card


def test_gate_fails_a_forgotten_tag(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    rows = "".join("<tr><td>x</td></tr>" for _ in range(11))
    (site / "lonely.html").write_text(
        '<link rel="stylesheet" href="lonely.css">'
        '<div class="tw" tabindex="0" role="region" aria-label="Table">'
        f"<table>{rows}</table></div>", encoding="utf-8")
    (site / "lonely.css").write_text(
        "@media screen{.tw[data-long-table]{max-height:min(480px,70vh);"
        "overflow-y:auto;overscroll-behavior-y:contain}}\n"
        "@media print{.tw[data-long-table]{max-height:none;overflow:visible}}",
        encoding="utf-8")
    r = _gate(site)
    assert r.returncode == 1 and "uncapped_wrapper" in r.stdout, r.stdout


def test_gate_fails_a_tag_without_the_law(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    rows = "".join("<tr><td>x</td></tr>" for _ in range(11))
    (site / "orphan.html").write_text(
        '<link rel="stylesheet" href="orphan.css">'
        '<div class="tw" tabindex="0" role="region" aria-label="Table"'
        ' data-long-table="1">'
        f"<table>{rows}</table></div>", encoding="utf-8")
    (site / "orphan.css").write_text(".tw{overflow-x:auto}", encoding="utf-8")
    r = _gate(site)
    assert r.returncode == 1 and "tag_without_rule" in r.stdout, r.stdout


def test_gate_requires_the_print_uncap(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    rows = "".join("<tr><td>x</td></tr>" for _ in range(11))
    (site / "noprint.html").write_text(
        '<link rel="stylesheet" href="noprint.css">'
        '<div class="tw" tabindex="0" role="region" aria-label="Table"'
        ' data-long-table="1">'
        f"<table>{rows}</table></div>", encoding="utf-8")
    (site / "noprint.css").write_text(
        "@media screen{.tw[data-long-table]{max-height:min(480px,70vh);"
        "overflow-y:auto}}", encoding="utf-8")
    r = _gate(site)
    assert r.returncode == 1 and "tag_without_rule" in r.stdout, r.stdout


def test_ten_row_tables_stay_exempt(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    rows = "".join("<tr><td>x</td></tr>" for _ in range(10))
    (site / "short.html").write_text(
        '<div class="tw" tabindex="0" role="region" aria-label="Table">'
        f"<table>{rows}</table></div>", encoding="utf-8")
    r = _gate(site)
    assert r.returncode == 0 and "long=0" in r.stdout, r.stdout


def test_bare_tables_are_out_of_scope(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    rows = "".join("<tr><td>x</td></tr>" for _ in range(12))
    (site / "bare.html").write_text(f"<main><table>{rows}</table></main>",
                                    encoding="utf-8")
    r = _gate(site)
    assert r.returncode == 0, r.stdout
