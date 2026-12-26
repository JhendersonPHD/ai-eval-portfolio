#!/usr/bin/env python3
"""Targeted tests for portfolio_meta_og_sync_cli (W383, neon_1_ci_portfolio).

tmp_path fixtures only; no clock; every assertion is a behaviour, not a copy
of a constant. Run: python3 -m pytest tools/test_portfolio_meta_og_sync_cli.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

import portfolio_meta_og_sync_cli as mod  # noqa: E402

_UNSET = object()


def page(og_title=None, title="Canonical Page Title", og_desc=None,
         meta_desc=None, h1=_UNSET, extra=""):
    """h1 defaults to ``title`` so a test that only exercises the title pair is
    not disturbed by the (advisory) og:title-vs-h1 axis; pass h1=None for a
    page with no heading."""
    if h1 is _UNSET:
        h1 = title
    head = ['<!doctype html><html><head><meta charset="utf-8">',
            f"<title>{title}</title>"]
    if og_title is not None:
        head.append(f'<meta property="og:title" content="{og_title}">')
    if og_desc is not None:
        head.append(f'<meta property="og:description" content="{og_desc}">')
    if meta_desc is not None:
        head.append(f'<meta name="description" content="{meta_desc}">')
    head.append(extra)
    head.append("</head><body>")
    if h1 is not None:
        head.append(f"<h1>{h1}</h1>")
    head.append("<p>body copy</p></body></html>")
    return "\n".join(head)


def audit(tmp_path, pages, **kw):
    root = tmp_path / "site"
    root.mkdir(exist_ok=True)
    for name, html in pages.items():
        (root / name).write_text(html, encoding="utf-8")
    return mod.audit_paths([str(root)], **kw)


# --------------------------------------------------------------------- classifier
def test_exact_pair_is_silent(tmp_path):
    rep = audit(tmp_path, {"a.html": page(og_title="Same Name",
                                          title="Same Name",
                                          og_desc="Body copy here",
                                          meta_desc="Body copy here")})
    assert rep["total_findings"] == 0 and rep["total_advisories"] == 0
    assert rep["census"]["title_class"] == {"exact": 1}


def test_brand_strip_is_advisory_not_finding(tmp_path):
    """The site's dominant convention (67 live pages): og:title = title minus
    brand suffix. W327 P1 calls this a mismatch; we must NOT."""
    rep = audit(tmp_path, {"a.html": page(
        og_title="Eval Harness Coverage",
        title="Eval Harness Coverage — Jonathon Henderson, PhD")})
    assert rep["total_findings"] == 0
    assert [r["law"] for r in rep["advisories"] if r["law"] == "B1"]
    assert rep["census"]["title_class"]["brand_strip"] == 1


def test_brand_strip_requires_separator_at_seam(tmp_path):
    """A removed tail WITHOUT a brand separator is a content cut, not brand."""
    rep = audit(tmp_path, {"a.html": page(
        og_title="Eval Harness Coverage",
        title="Eval Harness Coverage of nine public harnesses")})
    laws = {r["law"] for r in rep["advisories"] if r["law"] == "B1"}
    assert not laws                                   # not brand strip
    assert rep["census"]["title_class"].get("derived_prefix") == 1


def test_midword_truncation_fires_f1(tmp_path):
    """The live a11y-lab shape: the cut lands inside 'SVG' -> card shows 'SV'."""
    rep = audit(tmp_path, {"a.html": page(
        og_title="A11y Landmark, Focus-Order, Motion, SV",
        title="A11y Landmark, Focus-Order, Motion, SVG & Print-Parity Lab",
        h1="A11y Lab")})
    f1 = [f for f in rep["findings"] if f["law"] == "F1"]
    assert len(f1) == 1 and "mid-word" in f1[0]["detail"]
    assert rep["census"]["title_class"]["midword_truncation"] == 1


def test_midword_truncation_detected_both_directions(tmp_path):
    """Shorter value may be the og: tag OR the page title."""
    rep = audit(tmp_path, {"a.html": page(
        og_title="Accessibility Lab Exploring Motion SVG And Print Parity",
        title="Accessibility Lab Exploring Motion SV",
        h1="Accessibility")})
    assert any(f["law"] == "F1" for f in rep["findings"])


def test_punctuation_seam_is_never_midword(tmp_path):
    """'…Motion' + ' — SVG & …' breaks at a whitespace/dash seam, so no broken
    token reaches the card: F1 stays 0. The short dash-led tail is the site's
    brand convention -> brand_strip advisory, not a finding."""
    rep = audit(tmp_path, {"a.html": page(
        og_title="Focus Order, Motion",
        title="Focus Order, Motion — SVG & Print-Parity Lab",
        h1="Focus Order")})
    assert rep["law_counts"]["F1"] == 0
    assert rep["census"]["title_class"] == {"brand_strip": 1}


def test_disjoint_pair_fires_f2(tmp_path):
    rep = audit(tmp_path, {"a.html": page(
        og_title="Totally Different Subject Matter",
        title="Canonical Page Title", h1="Canonical Page Title")})
    f2 = [f for f in rep["findings"] if f["law"] == "F2"]
    assert len(f2) == 1 and "no content lemma" in f2[0]["detail"]


def test_stemming_prevents_false_disjoint(tmp_path):
    """'harnesses' vs 'harness' share a stem -> never disjoint."""
    rep = audit(tmp_path, {"a.html": page(
        og_title="Harness Evaluation Coverage",
        title="Harnesses Evaluations Covered", h1="Harness")})
    assert rep["law_counts"]["F2"] == 0
    assert rep["total_findings"] == 0


def test_inflected_pairs_measure_real_overlap(tmp_path):
    """Lemma folding must RAISE jaccard (stem shared), never manufacture a
    disjoint out of an inflected match."""
    cls, jac, shared = mod.classify_pair(
        "Harnesses evaluating agents", "Harness evaluating agent")
    assert shared >= 1 and cls != "disjoint"


# --------------------------------------------------------------------- pairs
def test_one_sided_pair_is_never_a_finding(tmp_path):
    """Missing-tag halves belong to W327/W293 presence laws, not parity."""
    rep = audit(tmp_path, {"a.html": page(og_title=None, title="Only Title")})
    assert rep["total_findings"] == 0
    assert rep["census"]["title_class"] == {"one_sided": 1}


def test_both_absent_classed_absent(tmp_path):
    rep = audit(tmp_path, {"a.html": page(og_title=None, title="",
                                          og_desc=None, meta_desc=None,
                                          h1=None)})
    assert rep["census"]["title_class"]["absent"] == 1
    assert rep["total_findings"] == 0


def test_description_pair_symmetry(tmp_path):
    rep = audit(tmp_path, {"a.html": page(
        og_title="X", title="X",
        og_desc="Nothing remotely alike",
        meta_desc="Interactive tour of eight production evaluation systems")})
    f2 = [f for f in rep["findings"] if f["law"] == "F2"]
    assert len(f2) == 1 and "og:description" in f2[0]["detail"]
    assert rep["census"]["desc_class"]["disjoint"] == 1


def test_empty_content_counts_absent(tmp_path):
    """og:title present but empty content == absent surface (no bogus exact)."""
    rep = audit(tmp_path, {"a.html": page(og_title="", title="Real Title")})
    assert rep["census"]["title_class"] == {"one_sided": 1}
    assert rep["total_findings"] == 0


# --------------------------------------------------------------------- h1 axis
def test_og_h1_disjoint_is_advisory(tmp_path):
    rep = audit(tmp_path, {"a.html": page(
        og_title="Agent Readable Index Catalog",
        title="Agent Readable Index Catalog",
        h1="Everything citable about this portfolio")})
    b4 = [a for a in rep["advisories"] if a["law"] == "B4"]
    assert len(b4) == 1
    assert rep["census"]["og_h1_class"]["disjoint"] == 1
    assert rep["total_findings"] == 0                 # advisory, rc-neutral


def test_hidden_h1_is_skipped(tmp_path):
    """First *visible* h1: a display:none decoy must not satisfy the axis."""
    rep = audit(tmp_path, {"a.html": page(
        og_title="Visible Subject Heading",
        title="Visible Subject Heading",
        h1=None,
        extra="")
        .replace("<p>body copy",
                 '<div style="display:none"><h1>Invisible Decoy Copy</h1></div>'
                 "<h1>Visible Subject Heading</h1><p>body copy")})
    assert rep["census"]["pages_with_h1"] == 1
    assert rep["census"]["og_h1_class"].get("shared") == 1
    assert not [a for a in rep["advisories"] if a["law"] == "B4"]


def test_hidden_wrapper_is_unwound(tmp_path):
    """A closed display:none div must not silence the rest of the document."""
    html = ('<html><head><title>T</title></head><body>'
            '<div style="display:none"><h1>hidden copy here</h1></div>'
            '<h1>visible copy now</h1></body></html>')
    parsed = mod.parse_page(html)
    assert parsed["h1"] == "visible copy now"


def test_svg_title_never_becomes_document_title(tmp_path):
    html = ('<html><head><title>Real Page Name</title></head><body>'
            '<svg><title>Graphic Accessible Name</title></svg>'
            "<h1>Real Page Name</h1></body></html>")
    parsed = mod.parse_page(html)
    assert parsed["title"] == "Real Page Name"


def test_nested_svg_inside_visible_section_keeps_h1(tmp_path):
    html = ('<html><head><title>Chart Page Name</title></head><body>'
            '<section><svg><title>chart name</title></svg></section>'
            "<h1>Chart Page Name</h1></body></html>")
    parsed = mod.parse_page(html)
    assert parsed["title"] == "Chart Page Name"
    assert parsed["h1"] == "Chart Page Name"


def test_aria_hidden_h1_skipped(tmp_path):
    html = ('<html><head><title>T</title></head><body>'
            '<h1 aria-hidden="true">decorative heading text</h1>'
            "<h1>real heading text</h1></body></html>")
    parsed = mod.parse_page(html)
    assert parsed["h1"] == "real heading text"


# --------------------------------------------------------------------- entities
def test_double_encoded_entity_compared_once(tmp_path):
    """html.parser decodes once; a literal '&amp;' must not be unescaped twice
    into a raw ampersand (the W382 lesson: entity corruption = false drift)."""
    rep = audit(tmp_path, {"a.html": (
        '<html><head><title>Q&amp;A Review Board</title>'
        '<meta property="og:title" content="Q&amp;A Review Board">'
        "</head><body><h1>Q&amp;A Review Board</h1></body></html>")})
    assert rep["census"]["title_class"]["exact"] == 1
    assert rep["total_findings"] == 0


def test_whitespace_and_zero_width_neutralized(tmp_path):
    cls, _, _ = mod.classify_pair(
        mod.normalize("Harness​  Coverage\tvalue"),
        mod.normalize("Harness Coverage value"))
    assert cls == "exact"


# --------------------------------------------------------------------- duplicates
def test_first_tag_wins_later_counted(tmp_path):
    """W258 owns CONFLICTING dupes; here first occurrence feeds the pair and
    later ones land in census, never a second classified pair."""
    html = ('<html><head><title>Page Name Here</title>'
            '<meta property="og:title" content="Page Name Here">'
            '<meta property="og:title" content="Second Duplicate Value">'
            "</head><body><h1>Page Name Here</h1></body></html>")
    rep = audit(tmp_path, {"a.html": html})
    assert rep["census"]["og_title_dupes"] == 1
    assert rep["census"]["title_class"]["exact"] == 1
    assert rep["total_findings"] == 0


def test_meta_name_and_property_both_read(tmp_path):
    """og:* via property= or name= (sites ship both spellings)."""
    html = ('<html><head><title>Alpha Beta Gamma</title>'
            '<meta name="og:title" content="Alpha Beta Gamma">'
            "</head><body></body></html>")
    parsed = mod.parse_page(html)
    assert parsed["og_title"][0][0] == "Alpha Beta Gamma"


# --------------------------------------------------------------------- census
def test_census_keys_exist(tmp_path):
    rep = audit(tmp_path, {"a.html": page(og_title="X Y", title="X Y")})
    c = rep["census"]
    for k in ("pages_audited", "title_class", "desc_class", "og_h1_class",
              "og_title_dupes", "og_desc_dupes", "meta_desc_dupes",
              "pages_with_h1", "class_tally"):
        assert k in c, k


def test_class_tally_counts_pairs_not_rows(tmp_path):
    rep = audit(tmp_path, {
        "a.html": page(og_title="Alpha Beta", title="Alpha Beta"),
        "b.html": page(og_title="Gamma Delta", title="Gamma Delta"),
    })
    assert rep["census"]["class_tally"]["exact"] >= 2
    # exact pairs produce no rows at all
    assert rep["total_advisories"] == 0 and rep["total_findings"] == 0


# --------------------------------------------------------------------- determinism
def test_two_runs_identical(tmp_path):
    pages = {
        "a.html": page(og_title="Alpha", title="Alpha — Brand Suffix"),
        "b.html": page(og_title="Totally Different Subject Matter",
                       title="Canonical Page Title"),
        "c.html": page(og_title="Gamma", title="Gamma",
                       og_desc="One thing", meta_desc="Another thing entirely"),
    }
    r1 = json.dumps(audit(tmp_path, pages), sort_keys=True)
    r2 = json.dumps(audit(tmp_path, pages), sort_keys=True)
    assert r1 == r2


def test_markdown_output_deterministic(tmp_path):
    rep = audit(tmp_path, {"a.html": page(og_title="Alpha",
                                          title="Alpha — Brand Name")})
    md1 = mod.render_md(rep, ["site"])
    md2 = mod.render_md(rep, ["site"])
    assert md1 == md2
    assert "| law | file | line | detail |" in md1
    assert "brand_strip" in md1                      # census table rendered


def test_pipeline_order_stable_across_renames(tmp_path):
    """Row order is (file, law, line, detail) — renaming the root must not
    scramble rows relative to their content."""
    rep = audit(tmp_path, {
        "b.html": page(og_title="Alpha", title="Alpha — Brand One"),
        "a.html": page(og_title="Beta", title="Beta — Brand Two"),
    })
    files = [r["file"] for r in rep["advisories"]]
    assert files == sorted(files)


# --------------------------------------------------------------------- strict
def test_strict_advisories_rc(tmp_path):
    pages = {"a.html": page(og_title="Alpha", title="Alpha — Brand Suffix")}
    rep = audit(tmp_path, pages)
    assert mod.compute_rc(rep, strict_advisories=False) == 0
    assert mod.compute_rc(rep, strict_advisories=True) == 1


def test_finding_rc(tmp_path):
    rep = audit(tmp_path, {"a.html": page(
        og_title="Totally Different Subject Matter",
        title="Canonical Page Title")})
    assert mod.compute_rc(rep) == 1


# --------------------------------------------------------------------- fail-closed
def test_missing_path_rc2(tmp_path):
    rep = mod.audit_paths([str(tmp_path / "nowhere")])
    assert any(e["detail"].startswith("path_missing")
               for e in rep["input_errors"])
    assert mod.compute_rc(rep) == 2


def test_empty_dir_rc2_no_pages(tmp_path):
    root = tmp_path / "empty"
    root.mkdir()
    rep = mod.audit_paths([str(root)])
    assert rep["census"]["pages_audited"] == 0
    assert any(e["detail"] == "no_pages" for e in rep["input_errors"])
    assert mod.compute_rc(rep) == 2


def test_unreadable_page_is_error(tmp_path, monkeypatch):
    root = tmp_path / "site"
    root.mkdir()
    (root / "a.html").write_text("<html></html>", encoding="utf-8")
    real_read = Path.read_text

    def boom(self, *a, **k):
        if self.name == "a.html":
            raise OSError("io exploded")
        return real_read(self, *a, **k)

    monkeypatch.setattr(Path, "read_text", boom)
    rep = mod.audit_paths([str(root)])
    assert any("page_unreadable" in e["detail"] for e in rep["input_errors"])
    assert mod.compute_rc(rep) == 2


def test_unclosed_h1_flushes_without_abort(tmp_path):
    """Malformed fixture: an unclosed <h1> still yields its text (no silent
    loss), and the audit records no parse abort."""
    html = ('<html><head><title>Unclosed Heading Page</title>'
            '<meta property="og:title" content="Unclosed Heading Page">'
            "</head><body><h1>Unclosed Heading Page")
    rep = audit(tmp_path, {"a.html": html})
    assert rep["census"]["pages_parse_aborted"] == 0
    assert rep["census"]["pages_with_h1"] == 1
    assert rep["census"]["title_class"]["exact"] == 1
    assert rep["total_findings"] == 0


def test_unclosed_title_swallows_like_a_browser(tmp_path):
    """<title> is text-only content: an unclosed one absorbs the remainder of
    the document in html.parser AND in browsers. The tool must not crash, must
    not invent a finding, and must class the pair honestly (the og tag was
    eaten, so one side is missing -> one_sided, never classified as drift)."""
    html = ('<html><head><title>Real Page Name'
            '<meta property="og:title" content="Real Page Name">'
            "<body><h1>Real Page Name")
    rep = audit(tmp_path, {"a.html": html})
    assert rep["census"]["pages_parse_aborted"] == 0
    assert rep["census"]["title_class"]["one_sided"] == 1
    assert rep["total_findings"] == 0


# --------------------------------------------------------------------- cli
def test_cli_json_round_trip(tmp_path):
    root = tmp_path / "site"
    root.mkdir()
    (root / "a.html").write_text(
        page(og_title="Alpha", title="Alpha — Brand Suffix"), encoding="utf-8")
    out = tmp_path / "r.json"
    rc = subprocess.run(
        [sys.executable, str(TOOLS / "portfolio_meta_og_sync_cli.py"),
         str(root), "--format", "json", "--json-out", str(out)],
        capture_output=True, text=True, timeout=90)
    assert rc.returncode == 0, rc.stderr
    payload = json.loads(rc.stdout)
    on_disk = json.loads(out.read_text(encoding="utf-8"))
    assert payload == on_disk
    assert payload["schema"] == "l3-portfolio/meta-og-sync/v1"


def test_cli_quiet_and_version():
    assert subprocess.run(
        [sys.executable, str(TOOLS / "portfolio_meta_og_sync_cli.py"),
         "--version"], capture_output=True, text=True,
        timeout=30).stdout.strip() == mod.VERSION


def test_cli_missing_path_rc2(tmp_path):
    rc = subprocess.run(
        [sys.executable, str(TOOLS / "portfolio_meta_og_sync_cli.py"),
         str(tmp_path / "ghost")], capture_output=True, text=True, timeout=30)
    assert rc.returncode == 2


# --------------------------------------------------------------------- tuning
def test_reword_threshold_moves_boundary(tmp_path):
    pages = {"a.html": page(
        og_title="Evaluation Harness Coverage For Agents",
        title="Agent Benchmark Harness Evaluations", h1="Evaluation")}
    lo = audit(tmp_path, pages, reword=0.01)
    hi = audit(tmp_path, pages, reword=0.99)
    assert lo["census"]["title_class"].get("reworded") == 1
    assert hi["census"]["title_class"].get("partial") == 1


def test_brand_max_tightens_strip(tmp_path):
    """--brand-max is the knob separating 'brand suffix' from 'content cut':
    the same pair is brand_strip at 64 chars and derived_prefix at 12."""
    title = "Eval Coverage — Jonathon Henderson, PhD"
    strict = audit(tmp_path, {"a.html": page(
        og_title="Eval Coverage", title=title)}, brand_max=12)
    loose = audit(tmp_path, {"a.html": page(
        og_title="Eval Coverage", title=title)}, brand_max=64)
    assert strict["census"]["title_class"].get("derived_prefix") == 1
    assert loose["census"]["title_class"].get("brand_strip") == 1
    assert strict["total_findings"] == 0 == loose["total_findings"]


def test_laws_and_advisories_documented():
    assert set(mod.LAWS) | set(mod.ADVISORIES) == {"F1", "F2", "B1", "B2",
                                                   "B3", "B4"}
    assert set(mod.LAW_ORDER) == set(mod.LAWS) | set(mod.ADVISORIES)
    for desc in list(mod.LAWS.values()) + list(mod.ADVISORIES.values()):
        assert len(desc[1]) > 40
    for cls in ("exact", "brand_strip", "derived_prefix", "midword_truncation",
                "reworded", "disjoint", "one_sided"):
        assert cls in mod.CLASSES, cls
