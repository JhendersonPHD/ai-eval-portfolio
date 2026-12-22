#!/usr/bin/env python3
"""test_check_md_anchors_w348.py — 18 pins for check_md_anchors.py.

The Markdown sibling of check_anchor_targets.py (w342): for every local Markdown
file, find same-document ``[text](#anchor)`` links whose anchor has no matching
heading slug (or raw ``<a id/name>`` target), and flag duplicate headings whose
base slug repeats. GitHub-compatible slug law (markdific.com / toolz.dev /
davemi.com, cited 2026-12-21): lowercase, strip punctuation (keep word chars,
hyphen, underscore), whitespace -> hyphen, duplicate slugs suffixed -1/-2.

Laws under test (see the tool docstring):
  * slugify: lowercase + punctuation-strip + spaces->hyphen; keeps -/_/unicode.
  * duplicate heading -> base slug repeats; resolved anchor gets -1/-2 suffix.
  * broken-anchor = internal #frag with no heading-slug / raw-id target.
  * case-sensitive exact match, NO percent-decoding ("#Foo" != slug "foo").
  * "](#)" empty fragment = top-of-page: never broken, never counted.
  * only same-document "#..." links; cross-file ("o.md#x") + external ignored.
  * fenced code blocks (``` / ~~~) hide headings AND links.
  * raw <a id="x"> / <a name="x"> are valid anchor targets.
  * findings PER occurrence with exact 1-based line numbers; sorted (line, kind).
  * exit codes 0 clean / 2 findings / 1 IO error; NO CLOCK; --out parity.
Run:  python3 -m pytest ops/qa/test_check_md_anchors_w348.py -q
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "check_md_anchors.py"
FIXTURE = HERE / "md_anchor_fixture"
GOOD = str(FIXTURE / "good.md")
BROKEN = str(FIXTURE / "bad.md")


def _load_module():
    spec = importlib.util.spec_from_file_location("check_md_anchors", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


TOOLMOD = _load_module()


def _findings(text: str) -> list[tuple[int, str]]:
    """(line, kind) pairs from scan_text, in report order."""
    findings, _stats = TOOLMOD.scan_text(text)
    return [(f["line"], f["kind"]) for f in findings]


# --- slug law -------------------------------------------------------------


def test_slugify_lowercases_and_hyphenates_spaces():
    # GitHub law: "Hello, World!" -> "hello-world" (punctuation stripped).
    assert TOOLMOD.slugify("Hello, World!") == "hello-world"


def test_slugify_keeps_hyphen_underscore_and_unicode():
    # Word chars, hyphen, underscore survive; unicode letters survive.
    assert TOOLMOD.slugify("foo-bar_baz") == "foo-bar_baz"
    assert TOOLMOD.slugify("Café Über") == "café-über"


def test_slugify_strips_leading_trailing_whitespace():
    assert TOOLMOD.slugify("  Padded  ") == "padded"


# --- duplicate heading law ------------------------------------------------


def test_duplicate_heading_is_flagged_with_line_number():
    text = "## Overview\n\n[a](#overview)\n\n## Overview\n\n[b](#overview)\n"
    assert _findings(text) == [(5, "duplicate-heading")]


def test_duplicate_slug_resolves_with_numeric_suffix():
    # 2nd "## Repeated" -> anchor "repeated-1"; a link to it is VALID.
    text = "## Repeated\n[a](#repeated)\n## Repeated\n[b](#repeated-1)\n"
    findings, stats = TOOLMOD.scan_text(text)
    assert [(f["line"], f["kind"]) for f in findings] == [(3, "duplicate-heading")]
    assert stats["broken_anchors"] == 0


def test_three_duplicates_suffix_two():
    text = "## Dup\n[a](#dup-1)\n## Dup\n[b](#dup-2)\n## Dup\n[c](#dup-3)\n"
    _findings, stats = TOOLMOD.scan_text(text)
    # anchors dup, dup-1, dup-2 all exist; #dup-3 does not -> 1 broken.
    assert stats["broken_anchors"] == 1


# --- broken anchor law ----------------------------------------------------


def test_broken_anchor_is_flagged_with_line_number():
    text = "## Real\n[a](#real)\n[ghost](#nope)\n"
    assert _findings(text) == [(3, "broken-anchor")]


def test_case_sensitive_no_percent_decode():
    # slug of "Overview" is "overview"; "#Overview" does NOT resolve.
    text = "## Overview\n[a](#Overview)\n[b](#overview)\n"
    assert _findings(text) == [(2, "broken-anchor")]


def test_empty_anchor_is_top_of_page_never_counted():
    text = "## Real\n[a](#real)\n[top](#)\n"
    findings, stats = TOOLMOD.scan_text(text)
    assert findings == []
    assert stats["internal_links"] == 1  # the "#" link is not counted


def test_only_same_document_links_counted():
    text = ("## Real\n[a](#real)\n[b](other.md#x)\n[c](http://e.com#z)\n"
            "[d](mailto:x@y.com)\n")
    findings, stats = TOOLMOD.scan_text(text)
    assert findings == []
    assert stats["internal_links"] == 1


# --- code fence + raw html target -----------------------------------------


def test_code_fence_hides_heading_and_link():
    text = "## Real\n[a](#real)\n\n```\n## Fake\n[ghost](#nope)\n```\n"
    findings, stats = TOOLMOD.scan_text(text)
    assert findings == []
    assert stats["headings"] == 1
    assert stats["internal_links"] == 1


def test_raw_html_anchor_is_valid_target():
    text = '## Real\n[a](#real)\n<a id="manual"></a>\n[b](#manual)\n'
    findings, stats = TOOLMOD.scan_text(text)
    assert findings == []
    assert stats["internal_links"] == 2


# --- fixture + report + cli -----------------------------------------------


def test_fixture_good_is_clean():
    result = TOOLMOD.audit([Path(GOOD)])
    assert result["broken_anchors"] == 0
    assert result["duplicate_headings"] == 0
    assert result["files"][0]["findings"] == []


def test_fixture_bad_exact_findings():
    result = TOOLMOD.audit([Path(BROKEN)])
    got = [(f["line"], f["kind"]) for f in result["files"][0]["findings"]]
    assert got == [(10, "duplicate-heading"),
                   (14, "broken-anchor"),
                   (16, "broken-anchor")]


def test_render_markdown_is_deterministic_no_clock():
    result = TOOLMOD.audit([Path(GOOD), Path(BROKEN)])
    a = TOOLMOD.render_md(result)
    b = TOOLMOD.render_md(result)
    assert a == b
    assert "schema: l3-portfolio/check-md-anchors/v1" in a
    assert "BROKEN" in a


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
    assert payload["schema"] == "l3-portfolio/check-md-anchors/v1"
    assert payload["broken_anchors"] == 2
    assert payload["duplicate_headings"] == 1


def test_check_drift_mode_identical_and_drift(tmp_path):
    # --check re-renders and sha-compares: identical -> rc 0, drift -> rc 1.
    good_md = TOOLMOD.render_md(TOOLMOD.audit([Path(GOOD)]))
    committed = tmp_path / "committed.md"
    committed.write_text(good_md, encoding="utf-8")
    assert TOOLMOD.main([GOOD, "--check", str(committed)]) == 0
    committed.write_text(good_md + "\nDRIFTED\n", encoding="utf-8")
    assert TOOLMOD.main([GOOD, "--check", str(committed)]) == 1