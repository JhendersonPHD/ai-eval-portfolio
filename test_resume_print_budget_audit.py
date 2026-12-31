#!/usr/bin/env python3
"""Wave 339 pins for scripts/check_resume_print_budget.py.

Unit-test only (strict L2/L3 air-gap): live census on the repo's real
print-resume artefact, planted tmp_path fixtures for both rc-movers,
rc2 fail-closed, estimator boundaries, and selector/emit primitives.
Deterministic: every run re-derives from the fixture bytes, no wall
clock, no network.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent  # the ai-eval-portfolio repo root
CLI = REPO / "scripts" / "check_resume_print_budget.py"
_spec = importlib.util.spec_from_file_location("crpb", CLI)
crpb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(crpb)


def _run(root: Path, *flags: str) -> tuple[int, str, str]:
    proc = subprocess.run(
        [sys.executable, str(CLI), "--root", str(root), *flags],
        capture_output=True, text=True, timeout=120)
    return proc.returncode, proc.stdout, proc.stderr


def _write_page(root: Path, name: str, html_text: str) -> Path:
    d = root / "runs" / "resume-print"
    d.mkdir(parents=True, exist_ok=True)
    p = d / name
    p.write_text(html_text, encoding="utf-8")
    return p


def test_live_census_deterministic():
    """The repo's real cv.html audits clean with the advisory disclosed."""
    rc1, out1, _ = _run(REPO, "--json", "--quiet")
    rc2, out2, _ = _run(REPO, "--json", "--quiet")
    assert rc1 == rc2 == 0, "live print-resume page must be clean"
    rep1 = json.loads(out1)
    assert rep1 == json.loads(out2), "census must be byte-identical across runs"
    assert rep1["schema"] == "l3-portfolio/resume-print-budget/v1"
    assert rep1["pages_scanned"] >= 1
    assert "runs/resume-print/cv.html" in rep1["pages"]
    assert rep1["counts"]["break_inside_missing"] == 0
    assert rep1["counts"]["oversized_section"] == 0
    # cv.html may declare orphans:/widows: (0 advisories) or leave it advisory
    assert rep1["counts"]["widows_orphans_missing"] >= 0
    ests = rep1["section_estimates"]["runs/resume-print/cv.html"]
    assert set(ests) >= {"Summary", "Experience", "Education", "Skills"}
    assert all(n <= crpb.PAGE_LINES for n in ests.values())


def test_missing_break_inside_planted():
    """An <article> with no break-inside coverage in the print scope -> P1."""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _write_page(root, "bad.html", """<!DOCTYPE html><html><head><style>
@page { size: A4; margin: 18mm 16mm; }
@media print { h2 { break-after: avoid; } }
</style></head><body>
<section><h2>Experience</h2><article><h3>Role</h3><ul><li>did things</li></ul></article></section>
</body></html>""")
        rc, out, err = _run(root, "--json", "--quiet")
        assert rc == 1 and err == "", (rc, err)
        rep = json.loads(out)
        p1 = [f for f in rep["findings"] if f["rule"] == "break_inside_missing"]
        assert len(p1) == 1
        assert p1[0]["page"] == "runs/resume-print/bad.html"
        assert "<article>" in p1[0]["detail"]
        assert rep["counts"]["oversized_section"] == 0


def test_oversized_section_planted():
    """A section over the 62-line A4 budget -> P2 with the measured est."""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        bullets = "".join(
            f"<li>{'bullet point text ' * 8}</li>" for _ in range(4))
        articles = "".join(
            f"<article><h3>Role {i}</h3><p>Org {i}</p>{bullets}</article>"
            for i in range(8))
        _write_page(root, "big.html", f"""<!DOCTYPE html><html><head><style>
@page {{ size: A4; margin: 18mm 16mm; }}
@media print {{ article {{ break-inside: avoid; }} orphans: 2; widows: 2; }}
</style></head><body>
<section><h2>Experience</h2>{articles}</section>
</body></html>""")
        rc, out, err = _run(root, "--json", "--quiet")
        assert rc == 1 and err == "", (rc, err)
        rep = json.loads(out)
        p2 = [f for f in rep["findings"] if f["rule"] == "oversized_section"]
        assert len(p2) == 1
        assert "Experience" in p2[0]["detail"]
        est = rep["section_estimates"]["runs/resume-print/big.html"]["Experience"]
        assert est > crpb.PAGE_LINES
        # 8 articles x (2 + 4 bullets x ceil(143/95)=2 + 1 spacer) + 1 header
        # = 8 x 11 + 1 = 89 lines > 62 budget
        assert est == 89, est


def test_clean_planted_zero_findings_zero_advisories():
    """Proper break-inside + orphans/widows + small sections -> all clean."""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _write_page(root, "clean.html", """<!DOCTYPE html><html><head><style>
@page { size: A4; margin: 18mm 16mm; }
@media print {
  article, .skill-group { break-inside: avoid; page-break-inside: avoid; }
  h2 { break-after: avoid; }
  p { orphans: 2; widows: 2; }
}
</style></head><body>
<section><h2>Experience</h2><article><h3>Role</h3><ul><li>thing</li></ul></article></section>
<section><h2>Skills</h2><div class="skill-group"><h3>Langs</h3><ul><li>Python</li></ul></div></section>
</body></html>""")
        rc, out, err = _run(root, "--json", "--quiet")
        assert rc == 0 and err == "", (rc, err)
        rep = json.loads(out)
        assert rep["findings"] == [] and rep["advisories"] == []


def test_rc2_fail_closed():
    """Missing scope dir and empty scope both exit 2, never 0/1."""
    with tempfile.TemporaryDirectory() as td:
        rc, out, err = _run(Path(td), "--json", "--quiet")
        assert rc == 2 and "scope dir missing" in err
        root = Path(td) / "hasdir"
        (root / "runs" / "resume-print").mkdir(parents=True)
        rc, out, err = _run(root, "--json", "--quiet")
        assert rc == 2 and "no *.html" in err


def test_primitives_and_boundaries():
    """Estimator boundary at exactly PAGE_LINES, selector coverage, dedup."""
    # summary: 1 header + ceil(chars/95); chars=61*95 -> est 62 (== budget)
    frag_ok = "x" * (61 * crpb.CHARS_PER_LINE)
    assert crpb.estimate_section_lines("Summary", frag_ok) == crpb.PAGE_LINES
    # chars=62*95 -> est 63 > budget
    frag_big = "x" * (62 * crpb.CHARS_PER_LINE)
    assert crpb.estimate_section_lines("Summary", frag_big) == crpb.PAGE_LINES + 1
    # empty summary -> header + 1 minimum line
    assert crpb.estimate_section_lines("Summary", "") == 2
    # selector coverage: tag, class, wildcard, comma-list; negatives
    css = "@media print { article, .skill-group { break-inside: avoid; } }"
    assert crpb.selectors_covering(css, "article", "")
    assert crpb.selectors_covering(css, "", "skill-group")
    assert crpb.selectors_covering("@media print { * { break-inside: avoid; } }", "article", "")
    assert not crpb.selectors_covering(css, "section", "")
    assert not crpb.selectors_covering("@media print { article { break-after: avoid; } }", "article", "")
    # break-inside inside a comment does NOT count
    assert not crpb.has_break_rule("/* article { break-inside: avoid; } */")
    assert crpb.has_break_rule("article { page-break-inside: avoid; }")
    assert not crpb.has_orphan_rule("p { orphans-x: 2; }")
    assert crpb.has_orphan_rule("p { widows: 2; }")
    # emit_blocks: article.skill-group dedupes to ONE entry; section excluded
    blocks = crpb.emit_blocks('<article class="skill-group">x</article><section>y</section>')
    assert blocks == [("article", "skill-group")], blocks
    assert crpb.emit_blocks('<div class="skill-group">x</div>') == [("", "skill-group")]
