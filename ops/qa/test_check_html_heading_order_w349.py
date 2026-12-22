#!/usr/bin/env python3
r"""test_check_html_heading_order_w349.py — 21 pins for check_html_heading_order.py.

Law groups: heading detection / comment / skipped-level / duplicate-H1 / patch / fixture /
report+CLI. Each group cites the WCAG heading-order law it pins:
  * accessknight.com/wcag/heading-order — "Don't skip levels. Go H1->H2->H3."
  * webaim.org/techniques/headings — "use the h1 for the page title" (one H1).
  * a11yproject.com/posts/how-to-accessible-heading-structure — no skipped levels.
Cited 2026-12-21 via web_search. NO CLOCK: render_md is byte-deterministic,
--out parity with stdout, --check drift (identical rc0 / drift rc1).
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "check_html_heading_order.py"
FIXTURE = HERE / "html_heading_fixture"
GOOD = str(FIXTURE / "good.html")
BROKEN = str(FIXTURE / "bad.html")


def _load_module():
    spec = importlib.util.spec_from_file_location("check_html_heading_order", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


TOOLMOD = _load_module()


def _findings(text: str) -> list[tuple[int, str]]:
    """(line, kind) pairs from scan_text, in report order."""
    findings, _stats = TOOLMOD.scan_text(text)
    return [(f["line"], f["kind"]) for f in findings]


def _stats(text: str) -> dict:
    _f, stats = TOOLMOD.scan_text(text)
    return stats


def _patched(text: str) -> list[int]:
    """patched_level per heading, in document order."""
    return [h["patched_level"] for h in TOOLMOD._analyze(text)[0]]


def _patched_html(text: str) -> str:
    return TOOLMOD._analyze(text)[3]


# --- heading detection law -------------------------------------------------


def test_clean_sequential_headings_have_no_findings():
    # accessknight: H1->H2->H3 sequential is legal; one H1.
    text = "<h1>T</h1>\n<h2>S</h2>\n<h3>T</h3>\n"
    assert _findings(text) == []
    assert _stats(text)["headings"] == 3


def test_case_insensitive_heading_tags():
    # <H1> is an H1 (title); <h3> after it skips H2 -> one finding.
    text = "<H1>T</H1>\n<h3>Skip</h3>\n"
    assert _findings(text) == [(2, "skipped-level")]
    assert _stats(text)["headings"] == 2


def test_first_heading_is_baseline_never_flagged():
    # The first heading is the baseline: a lone leading H3 is neither a skip
    # (no previous) nor a duplicate H1 (not an H1). "First heading should be H1"
    # is a separate law, out of scope.
    text = "<h3>Only</h3>\n"
    assert _findings(text) == []
    assert _stats(text)["headings"] == 1
    assert _patched(text) == [3]


def test_line_numbers_are_exact_one_based():
    # line = text.count("\n", 0, match.start()) + 1 (1-based, blank lines count).
    text = "<h1>A</h1>\n\n\n\n<h3>B</h3>\n\n\n\n<h1>C</h1>\n"
    assert _findings(text) == [(5, "skipped-level"), (9, "duplicate-h1")]


# --- skipped-level law -----------------------------------------------------


def test_skipped_level_flagged_and_demoted_to_prev_plus_one():
    # accessknight: H1->H3 skips H2. Demote the H3 to H2 (previous + 1).
    text = "<h1>T</h1>\n<h3>Skip</h3>\n"
    assert _findings(text) == [(2, "skipped-level")]
    assert _stats(text)["skipped_levels"] == 1
    assert _patched(text) == [1, 2]


def test_descending_by_one_is_not_a_skip():
    # H3->H2->H1 steps UP by one each time: legal, no skip. The trailing H1 is
    # the first H1 -> title, not a duplicate.
    text = "<h3>A</h3>\n<h2>B</h2>\n<h1>C</h1>\n"
    assert _findings(text) == []


def test_coherent_pass_chained_skips_use_patched_level():
    # The pass is COHERENT: a skip is measured against the previous heading's
    # PATCHED level, and prev advances to it. H1,H3,H4 -> H1,H2,H3. The 2nd
    # finding's detail cites the PATCHED level (h2), not the original h3.
    text = "<h1>T</h1>\n<h3>A</h3>\n<h4>B</h4>\n"
    findings, stats = TOOLMOD.scan_text(text)
    assert [(f["line"], f["kind"]) for f in findings] == [
        (2, "skipped-level"), (3, "skipped-level")]
    assert findings[1]["detail"] == "h4 follows h2 (skip); demote to h3"
    assert stats["skipped_levels"] == 2
    assert _patched(text) == [1, 2, 3]


def test_multi_level_jump_is_a_single_finding():
    # H1->H5 jumps three levels but is ONE skipped-level finding, demoted to
    # H2 (previous + 1) — not three separate findings.
    text = "<h1>T</h1>\n<h5>Deep</h5>\n"
    assert _findings(text) == [(2, "skipped-level")]
    assert _stats(text)["skipped_levels"] == 1
    assert _patched(text) == [1, 2]


# --- duplicate-H1 law ------------------------------------------------------


def test_duplicate_h1_flagged():
    # webaim: the H1 is the page title; a 2nd H1 is demoted to H2.
    text = "<h1>A</h1>\n<h1>B</h1>\n"
    assert _findings(text) == [(2, "duplicate-h1")]
    findings, _ = TOOLMOD.scan_text(text)
    assert "#2" in findings[0]["detail"]
    assert _stats(text)["duplicate_h1s"] == 1


def test_first_h1_after_deeper_is_title_not_duplicate():
    # An H1 that appears AFTER deeper headings is still the FIRST H1 -> the page
    # title, not a duplicate. (H2 baseline; H1 first-seen -> title.)
    text = "<h2>S</h2>\n<h1>T</h1>\n"
    assert _findings(text) == []
    assert _patched(text) == [2, 1]


def test_three_h1_yields_two_duplicate_findings():
    # Only the FIRST H1 is the title; the 2nd and 3rd are duplicates (#2, #3).
    text = "<h1>A</h1>\n<h1>B</h1>\n<h1>C</h1>\n"
    assert _findings(text) == [(2, "duplicate-h1"), (3, "duplicate-h1")]
    assert _stats(text)["duplicate_h1s"] == 2


def test_skip_and_duplicate_kinds_are_disjoint():
    # A skip demotes to >= 2 and a duplicate demotes an H1 to 2, so a heading is
    # never both: the H3 here gets ONLY skipped-level (patched to 2, never 1).
    text = "<h1>T</h1>\n<h3>A</h3>\n<h1>B</h1>\n"
    assert _findings(text) == [(2, "skipped-level"), (3, "duplicate-h1")]
    assert _patched(text) == [1, 2, 2]


# --- patch (reconstruction) law -------------------------------------------


def test_patch_preserves_attrs_and_inner_text():
    # The dry-run patch changes ONLY the level: open-tag attributes and the inner
    # text are preserved verbatim; the close tag is normalized to the patched level.
    text = '<h1>T</h1>\n<h3 class="x">Skip</h3>\n'
    patched = _patched_html(text)
    assert '<h2 class="x">Skip</h2>' in patched
    assert "<h3" not in patched
    assert "<h1>T</h1>" in patched  # untouched title


# --- fixture law -----------------------------------------------------------


def test_fixture_good_is_clean():
    result = TOOLMOD.audit([Path(GOOD)])
    assert result["skipped_levels"] == 0
    assert result["duplicate_h1s"] == 0
    assert result["files"][0]["findings"] == []


def test_fixture_bad_exact_findings():
    result = TOOLMOD.audit([Path(BROKEN)])
    got = [(f["line"], f["kind"]) for f in result["files"][0]["findings"]]
    assert got == [(6, "skipped-level"),
                   (7, "duplicate-h1"),
                   (8, "skipped-level")]
    assert result["skipped_levels"] == 2
    assert result["duplicate_h1s"] == 1


# --- report + CLI law ------------------------------------------------------


def test_render_markdown_is_deterministic_no_clock():
    result = TOOLMOD.audit([Path(GOOD), Path(BROKEN)])
    a = TOOLMOD.render_md(result)
    b = TOOLMOD.render_md(result)
    assert a == b
    assert "schema: l3-portfolio/check-html-heading-order/v1" in a
    assert "BROKEN" in a


def test_remediation_diff_embedded_in_report():
    # The dry-run unified diff of the proposed patch is embedded per finding-file.
    md = TOOLMOD.render_md(TOOLMOD.audit([Path(BROKEN)]))
    assert "```diff" in md
    assert "-<h3>Skips H2</h3>" in md
    assert "+<h2>Skips H2</h2>" in md


def test_main_exit_codes_and_out_parity(tmp_path):
    out = tmp_path / "report.md"
    rc_clean = TOOLMOD.main([GOOD, "--out", str(out)])
    assert rc_clean == 0
    on_disk = out.read_text(encoding="utf-8")
    rc_broken = TOOLMOD.main([BROKEN, "--out", str(out)])
    assert rc_broken == 2
    assert out.read_text(encoding="utf-8") != on_disk


def test_main_json_schema_payload():
    proc = subprocess.run(
        [sys.executable, str(TOOL), BROKEN, "--format", "json"],
        capture_output=True, text=True, check=False)
    assert proc.returncode == 2
    payload = json.loads(proc.stdout)
    assert payload["schema"] == "l3-portfolio/check-html-heading-order/v1"
    assert payload["skipped_levels"] == 2
    assert payload["duplicate_h1s"] == 1


def test_check_drift_mode_identical_and_drift(tmp_path):
    # --check re-renders and sha-compares: identical -> rc 0, drift -> rc 1.
    good_md = TOOLMOD.render_md(TOOLMOD.audit([Path(GOOD)]))
    committed = tmp_path / "committed.md"
    committed.write_text(good_md, encoding="utf-8")
    assert TOOLMOD.main([GOOD, "--check", str(committed)]) == 0
    committed.write_text(good_md + "\nDRIFTED\n", encoding="utf-8")
    assert TOOLMOD.main([GOOD, "--check", str(committed)]) == 1


# --- comment law (w346 _strip_comments convention) -------------------------


def test_commented_headings_stripped_and_counted():
    # A commented-out <hN> is NOT a real heading (w346 _strip_comments): it is
    # blanked before scanning, excluded from findings + patched levels, counted
    # in headings_in_comments, and SURVIVES untouched in the dry-run patch.
    text = "<h1>T</h1>\n<!-- <h3>commented</h3> -->\n"
    findings, stats = TOOLMOD.scan_text(text)
    assert findings == []                       # the commented h3 is not a skip
    assert stats["headings"] == 1               # only the real <h1>
    assert stats["headings_in_comments"] == 1   # the commented h3 is counted
    assert _patched(text) == [1]                # only one heading to patch
    assert "<!-- <h3>commented</h3> -->" in _patched_html(text)  # comment survives