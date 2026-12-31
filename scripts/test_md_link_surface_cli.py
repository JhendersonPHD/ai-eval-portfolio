#!/usr/bin/env python3
"""Offline pytest pins for md_link_surface_cli.py (Wave 480).

Fixtures are tiny tmp_path trees only - no repo data, no network, no clock.
The interesting assertions are the ones that pin the *incumbent blindness*: a
case fails here if the scanner starts behaving like the ``\\[[^\\]]*\\]\\(``
regexes in scripts/docs_link_heading_audit.py (W255) and
scripts/port_anchor_slug_cli.py (W468).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import md_link_surface_cli as L  # noqa: E402


def write(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def codes(findings):
    return sorted(f["code"] for f in findings)


def audit_one(tmp_path, md_text, extra=None, publish=True):
    """Audit a single doc at repo root; returns (findings, stats)."""
    root = tmp_path
    (root / "site").mkdir(exist_ok=True)
    write(root, "doc.md", md_text)
    if extra:
        for rel, body in extra.items():
            write(root, rel, body)
    pub = root / "site" if publish else None
    return L.audit_doc("doc.md", root / "doc.md", root, pub)


# --------------------------------------------------------------------------
# mask_blocks / mask_code_spans
# --------------------------------------------------------------------------

def test_fence_body_lines_masked_count_preserved():
    text = "before\n```\n[a](missing.md)\n```\nafter\n"
    masked = L.mask_blocks(text)
    assert len(masked) == len(text.splitlines())
    assert masked[0] is False and masked[1] is True
    assert masked[2] is True and masked[3] is True
    assert masked[4] is False


def test_tilde_fence_and_longer_close():
    # "~~``" is NOT a fence (2 tildes); a tilde fence takes 3+, its info
    # string may contain backticks, and a longer same-char line closes it.
    text = "~~~`\nx [a](m.md)\n~~~~\ny\n"
    masked = L.mask_blocks(text)
    assert masked == [True, True, True, False]


def test_indented_code_block_masked():
    text = "para\n\n    [a](missing.md)\n\nback\n"
    masked = L.mask_blocks(text)
    assert masked[2] is True, masked


def test_html_comment_region_masked():
    text = "one\n<!-- [a](missing.md)\nmore -->\ntwo\n"
    masked = L.mask_blocks(text)
    assert masked == [False, True, True, False]


def test_inline_code_span_masked():
    line = "see `[a](notreal.md)` and [b](real.md)"
    plain = L.mask_code_spans(line)
    assert "notreal" not in plain
    assert "real.md" in plain


def test_double_backtick_span_delimiter():
    line = "``a `[b]` c`` [x](y.md)"
    plain = L.mask_code_spans(line)
    assert "a `[b]` c" not in plain
    assert "[x](y.md)" in plain


def test_backslash_escaped_backtick_not_a_delimiter():
    line = r"\` [a](b.md) \`"
    plain = L.mask_code_spans(line)
    assert "[a](b.md)" in plain


# --------------------------------------------------------------------------
# split_lines: CR / CRLF must not shift line numbers
# --------------------------------------------------------------------------

def test_split_lines_normalizes_cr_and_crlf():
    assert L.split_lines("a\r\nb\rc\nd") == "a\nb\nc\nd"


def test_crlf_doc_reports_stable_lineno(tmp_path):
    root = tmp_path
    p = root / "c.md"
    p.write_bytes(("intro\r\n" + "[![i](a.svg)](gone.md)" + "\r\noutro\r\n").encode())
    findings, _ = L.audit_doc("c.md", p, root, None)
    m1 = [f for f in findings if f["code"] == "M1"]
    assert m1 and m1[0]["line"] == 2, m1


# --------------------------------------------------------------------------
# scan_links
# --------------------------------------------------------------------------

def test_scan_simple_inline():
    ks = L.scan_links("[text](page.md)", 1)
    assert len(ks) == 1
    assert ks[0].style == "inline" and ks[0].dest == "page.md"
    # end is the exclusive index just past the closing paren
    assert ks[0].col == 1 and ks[0].end == len("[text](page.md)")
    assert not ks[0].nested and not ks[0].escaped


def test_scan_nested_bracket_text_is_detected():
    line = "[![ci](badge.svg)](actions.yml)"
    ks = L.scan_links(line, 3)
    assert len(ks) == 1, ks
    assert ks[0].nested and ks[0].dest == "actions.yml"
    # the OUTER construct is a plain link wrapping an image badge
    assert not ks[0].is_image and ks[0].line == 3


def test_scan_code_span_text_not_nested():
    # backticked link text carries NO brackets, so the incumbent regexes DO
    # match it; nested must stay False or the coverage count overstates.
    line = "[`docs`](docs_link_heading_audit.py)"
    ks = L.scan_links(line, 1)
    assert len(ks) == 1 and not ks[0].nested and not ks[0].escaped
    assert ks[0].dest == "docs_link_heading_audit.py"


def test_scan_escaped_bracket_text():
    line = r"link \[literal\] [a](b.md)"
    ks = L.scan_links(line, 1)
    assert len(ks) == 1 and ks[0].dest == "b.md" and not ks[0].escaped
    esc = L.scan_links(r"[see \[this\]](b.md)", 1)
    assert len(esc) == 1 and esc[0].escaped, esc


def test_scan_angle_destination_with_space():
    ks = L.scan_links("[a](<my file.md> 't')", 1)
    assert len(ks) == 1 and ks[0].dest == "my file.md"


def test_scan_paren_balanced_destination():
    ks = L.scan_links("[a](foo(bar).md)", 1)
    assert len(ks) == 1 and ks[0].dest == "foo(bar).md"


def test_scan_title_with_paren_after_space():
    ks = L.scan_links('[a](x.md "t)itle")', 1)
    assert len(ks) == 1 and ks[0].dest == "x.md"


def test_scan_malformed_inline_falls_back():
    ks = L.scan_links('[a](x.md "unterminated)', 1)
    assert len(ks) == 1 and ks[0].style == "malformed" and ks[0].dest is None


def test_scan_reference_styles():
    full = L.scan_links("[txt][Lbl]", 1)
    coll = L.scan_links("[txt][]", 1)
    short = L.scan_links("[txt]", 1)
    assert full[0].style == "full" and full[0].dest == "Lbl"
    assert coll[0].style == "collapsed" and coll[0].dest == "txt"
    assert short[0].style == "shortcut" and short[0].dest == "txt"


def test_scan_emphasis_in_reference_text_not_nested():
    # **bold** is emphasis, not brackets: incumbent-visible, nested False.
    ks = L.scan_links("[**bold**][L]", 1)
    assert len(ks) == 1 and not ks[0].nested and ks[0].dest == "L"
    assert ks[0].style == "full"


def test_scan_multiple_links_one_line():
    ks = L.scan_links("[a](x.md) then [![i](b.svg)](y.md)", 1)
    assert [k.dest for k in ks] == ["x.md", "y.md"]
    assert [k.nested for k in ks] == [False, True]


def test_scan_unopened_bracket_ignored():
    assert L.scan_links("a ] b", 1) == []


def test_scan_incomplete_bracket_never_scans():
    ks = L.scan_links("[unclosed(x)", 1)
    assert ks == []


def test_scan_empty_text_inline():
    ks = L.scan_links("[](x.md)", 1)
    assert len(ks) == 1 and ks[0].text == "" and ks[0].dest == "x.md"


def test_scan_image_flag():
    ks = L.scan_links("![alt](x.png)", 1)
    assert len(ks) == 1 and ks[0].is_image


# --------------------------------------------------------------------------
# unescape
# --------------------------------------------------------------------------

def test_unescape_punctuations():
    assert L.unescape(r"a\[b\]c\(d\)") == "a[b]c(d)"


def test_unescape_leaves_alone():
    assert L.unescape("plain/path.md") == "plain/path.md"


def test_unescape_does_not_touch_backslash_letters():
    assert L.unescape(r"\n") == r"\n"


# --------------------------------------------------------------------------
# norm_label + reference_definitions
# --------------------------------------------------------------------------

def test_norm_label_case_and_whitespace():
    assert L.norm_label("Foo   Bar") == "foo bar"
    # \l is not a CommonMark escape (backslash only escapes ASCII
    # punctuation), so the backslash survives normalization.
    assert L.norm_label(r"Mu\ller") == r"mu\ller"
    assert L.norm_label(r"Foo\ Bar") == r"foo\ bar"  # \<space> is not an escape
    assert L.norm_label("  a  ") == "a"


def test_norm_label_empty():
    assert L.norm_label("   ") == ""


def test_reference_definitions_basic():
    lines = ["[a]: x.md", "[b]: <y.md> 't'"]
    defs = L.reference_definitions(lines, [False, False])
    assert defs == {"a": {"dest": "x.md", "line": 1},
                    "b": {"dest": "y.md", "line": 2}}


def test_reference_definitions_first_wins():
    lines = ["[a]: first.md", "[a]: second.md"]
    defs = L.reference_definitions(lines, [False, False])
    assert defs["a"] == {"dest": "first.md", "line": 1}


def test_reference_definitions_casefold_match():
    # keys are ALREADY normalized: the dict is keyed by norm_label, so a
    # lookup uses the normalized form, not the raw spacing.
    lines = ["[Foo Bar]: x.md"]
    defs = L.reference_definitions(lines, [False])
    assert "foo bar" in defs and defs["foo bar"]["dest"] == "x.md"


def test_reference_definitions_skip_masked():
    lines = ["[a]: x.md"]
    assert L.reference_definitions(lines, [True]) == {}


# --------------------------------------------------------------------------
# classify / resolve / servable
# --------------------------------------------------------------------------

def test_classify_kinds():
    assert L.classify("  ") == "empty"
    assert L.classify("https://x.dev/a") == "external"
    assert L.classify("#frag") == "anchor"
    assert L.classify("a/b.md") == "file"


def test_resolve_relative(tmp_path):
    root = tmp_path
    write(root, "sub/page.md", "x")
    write(root, "d.md", "y")
    t, s = L.resolve(root / "d.md", root, "sub/page.md")
    assert s == "ok" and t.name == "page.md"


def test_resolve_root_relative_fallback(tmp_path):
    root = tmp_path
    write(root, "sub/page.md", "x")
    write(root, "deep/d.md", "y")
    (root / "deep").mkdir(exist_ok=True)
    t, s = L.resolve(root / "deep" / "d.md", root, "sub/page.md")
    assert s == "ok"


def test_resolve_missing(tmp_path):
    root = tmp_path
    write(root, "d.md", "y")
    t, s = L.resolve(root / "d.md", root, "nope.md")
    assert t is None and s == "missing"


def test_resolve_escapes_root(tmp_path):
    root = tmp_path / "r"
    root.mkdir()
    write(root, "d.md", "y")
    (tmp_path / "outside.md").write_text("o", encoding="utf-8")
    t, s = L.resolve(root / "d.md", root, "../outside.md")
    assert t is None and s == "escape"


def test_resolve_strips_fragment_and_query(tmp_path):
    root = tmp_path
    write(root, "page.md", "# H\n")
    t, s = L.resolve(root / "x.md", root, "page.md#sec?x=1")
    assert s == "ok" and t.name == "page.md"


def test_servable_file_and_dir_with_index(tmp_path):
    f = write(tmp_path, "a.md", "x")
    assert L.servable(f) == (True, "file")
    d = tmp_path / "d"
    d.mkdir()
    ok, how = L.servable(d)
    assert ok is False and how == "dir-no-page"
    write(tmp_path, "d/index.html", "x")
    ok, how = L.servable(d)
    assert ok and how == "dir:index.html"


def test_servable_missing_path():
    assert L.servable(Path("/nonexistent-at-all-zz")) == (True, "absent")


# --------------------------------------------------------------------------
# detect_publish_root
# --------------------------------------------------------------------------

def test_detect_publish_root_reads_workflow(tmp_path):
    root = tmp_path
    write(root, "site/x.html", "x")
    write(root, ".github/workflows/pages.yml",
          "jobs:\n  deploy:\n    steps:\n      - uses: actions/upload-pages-artifact@v5\n"
          "        with:\n          path: \"./site\"\n")
    assert L.detect_publish_root(root) == (root / "site").resolve()


def test_detect_publish_root_override(tmp_path):
    root = tmp_path
    (root / "public").mkdir()
    assert L.detect_publish_root(root, "public") == (root / "public").resolve()


def test_detect_publish_root_no_workflow(tmp_path):
    assert L.detect_publish_root(tmp_path) == tmp_path.resolve()


# --------------------------------------------------------------------------
# M1 nested_bracket_link_surface
# --------------------------------------------------------------------------

def test_m1_advisory_when_nested_resolves(tmp_path):
    root = tmp_path
    write(root, "b.svg", "x")
    write(root, "LICENSE", "x")
    write(root, "d.md", "[![ci](b.svg)](LICENSE)")
    findings, stats = L.audit_doc("d.md", root / "d.md", root, None)
    m1 = [f for f in findings if f["code"] == "M1"]
    assert len(m1) == 1 and m1[0]["severity"] == "ADVISORY"
    assert "escapes both regex" in m1[0]["message"]
    assert stats["nested"] == 1


def test_m1_severe_when_nested_target_missing(tmp_path):
    root = tmp_path
    write(root, "d.md", "[![ci](b.svg)](gone/../nope.md)")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, None)
    m1 = [f for f in findings if f["code"] == "M1"]
    assert len(m1) == 1 and m1[0]["severity"] == "SEVERE"
    assert "missing on disk" in m1[0]["message"]
    assert "docs_link_heading_audit.py(W255)" in m1[0]["message"]


def test_m1_severe_when_nested_escapes_root(tmp_path):
    root = tmp_path / "r"
    root.mkdir()
    write(root, "d.md", "[![i](x.svg)](../out.md)")
    (root.parent / "out.md").write_text("o", encoding="utf-8")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, None)
    m1 = [f for f in findings if f["code"] == "M1"]
    assert len(m1) == 1 and m1[0]["severity"] == "SEVERE"
    assert m1[0]["status"] == "escape"


def test_m1_not_fired_for_plain_link(tmp_path):
    root = tmp_path
    write(root, "d.md", "[plain](gone.md)")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, None)
    assert codes(findings) == []


def test_m1_image_only_nested_still_counted(tmp_path):
    root = tmp_path
    write(root, "a.png", "x")
    write(root, "d.md", "![alt ![inner](a.png)](nope.png)")
    findings, stats = L.audit_doc("d.md", root / "d.md", root, None)
    assert stats["nested"] == 1
    assert [f for f in findings if f["code"] == "M1" and f["severity"] == "SEVERE"]


def test_m1_escapes_outside_root(tmp_path):
    root = tmp_path
    write(root, "d.md", "[![i](x.svg)](LICENSE)")
    (root / "LICENSE").write_text("x", encoding="utf-8")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, None)
    assert [f for f in findings if f["code"] == "M1"][0]["severity"] == "ADVISORY"


def test_m1_shortcut_ref_resolved_target_no_finding(tmp_path):
    # emphasis in the label is not a bracket: incumbent-visible, and the
    # destination resolves, so nothing is owed.
    root = tmp_path
    write(root, "d.md", "[**bold**]: x.md\n\nsee [**bold**]")
    (root / "x.md").write_text("ok", encoding="utf-8")
    findings, stats = L.audit_doc("d.md", root / "d.md", root, None)
    assert codes(findings) == []
    assert stats["links"] == 1 and stats["ref_defs"] == 1


def test_m5_shortcut_missing_target_reported_at_definition(tmp_path):
    root = tmp_path
    write(root, "d.md", "[**bold**]: gone.md\n\nsee [**bold**]")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, None)
    m5 = [f for f in findings if f["code"] == "M5"]
    assert len(m5) == 1 and m5[0]["severity"] == "SEVERE"
    # the fix belongs on the definition line, not the use site
    assert m5[0]["line"] == 1 and m5[0]["used_at"] == 3
    assert not [f for f in findings if f["code"] == "M1"]


def test_m1_collapsed_ref_resolved_no_finding(tmp_path):
    root = tmp_path
    (root / "x.md").write_text("ok", encoding="utf-8")
    write(root, "d.md", "[bold]: x.md\n\n[a link][bold]")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, None)
    assert codes(findings) == []


def test_m5_full_ref_label_missing_target(tmp_path):
    root = tmp_path
    write(root, "d.md", "[x]: nofile.md\n\n[a **b**][x]")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, None)
    m5 = [f for f in findings if f["code"] == "M5"]
    assert len(m5) == 1 and m5[0]["severity"] == "SEVERE"
    assert m5[0]["dest"] == "nofile.md"
    assert m5[0]["line"] == 1 and m5[0]["used_at"] == 3


def test_m1_ref_def_line_not_scanned_as_link(tmp_path):
    # the definition itself must not inflate link counts (no double count)
    root = tmp_path
    write(root, "d.md", "[x]: a.md\n\n[a **b**][x]")
    (root / "a.md").write_text("x", encoding="utf-8")
    findings, stats = L.audit_doc("d.md", root / "d.md", root, None)
    assert codes(findings) == []
    assert stats["links"] == 1 and stats["ref_defs"] == 1


def test_m1_external_dest_not_a_file(tmp_path):
    root = tmp_path
    write(root, "d.md", "[![v](x.svg)](https://x.dev/y)")
    findings, stats = L.audit_doc("d.md", root / "d.md", root, None)
    # URL lives inside a link construct: M3 suppressed; external dest: no
    # file law fires; the nested surface is still counted for coverage.
    assert codes(findings) == []
    assert stats["nested"] == 1


def test_m5_gfm_footnote_definition_is_not_a_link_definition(tmp_path):
    """Dogfood catch: `[^telemetry]: VexPivot telemetry shows…` is a GFM
    footnote; the prose first word must NEVER be judged as a file dest.
    GFM spec: footnote definitions take priority over link ref definitions."""
    root = tmp_path
    write(root, "d.md",
          "The p95 fell 62%[^telemetry].\n\n"
          "[^telemetry]: VexPivot telemetry shows the drop.\n")
    findings, stats = L.audit_doc("d.md", root / "d.md", root, None)
    assert codes(findings) == []          # no M5 against 'VexPivot'
    assert stats["ref_defs"] == 0


def test_m5_footnote_like_label_with_space_falls_back_to_link_def(tmp_path):
    # GFM footnote labels may not contain whitespace, but `^ ghost` IS a valid
    # CommonMark link label, so the line stays a link reference definition.
    # No M5 fires: nothing uses the label (orphan pairing is W219's audit).
    root = tmp_path
    write(root, "d.md", "[x]: real.md\n\n[a real note][x]\n\n[^ ghost]: gone.md\n")
    (root / "real.md").write_text("x", encoding="utf-8")
    findings, stats = L.audit_doc("d.md", root / "d.md", root, None)
    assert codes(findings) == []
    assert stats["ref_defs"] == 2


# --------------------------------------------------------------------------
# M2 empty_link_text
# --------------------------------------------------------------------------

def test_m2_severe_empty_text(tmp_path):
    root = tmp_path
    (root / "x.md").write_text("ok", encoding="utf-8")
    write(root, "d.md", "[](x.md)")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, None)
    m2 = [f for f in findings if f["code"] == "M2"]
    assert len(m2) == 1 and m2[0]["severity"] == "SEVERE"
    assert "2.4.4" in m2[0]["message"] and "4.1.2" in m2[0]["message"]


def test_m2_image_with_empty_alt_exempt(tmp_path):
    root = tmp_path
    (root / "x.png").write_text("ok", encoding="utf-8")
    write(root, "d.md", "![](x.png)")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, None)
    assert codes(findings) == []


def test_m2_whitespace_only_text(tmp_path):
    root = tmp_path
    (root / "x.md").write_text("ok", encoding="utf-8")
    write(root, "d.md", "[   ](x.md)")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, None)
    assert len([f for f in findings if f["code"] == "M2"]) == 1


def test_m2_not_fired_for_nonempty_text(tmp_path):
    root = tmp_path
    (root / "x.md").write_text("ok", encoding="utf-8")
    write(root, "d.md", "[see](x.md)")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, None)
    assert codes(findings) == []


def test_m2_and_m1_can_coexist(tmp_path):
    root = tmp_path
    (root / "x.md").write_text("ok", encoding="utf-8")
    write(root, "d.md", "[![a](x.png)](x.md)")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, None)
    m1 = [f for f in findings if f["code"] == "M1"]
    m2 = [f for f in findings if f["code"] == "M2"]
    assert m1 and not m2


# --------------------------------------------------------------------------
# M3 bare_url_unlinked
# --------------------------------------------------------------------------

def test_m3_bare_https(tmp_path):
    root = tmp_path
    write(root, "d.md", "see https://x.dev/a for details")
    findings, stats = L.audit_doc("d.md", root / "d.md", root, None)
    m3 = [f for f in findings if f["code"] == "M3"]
    assert len(m3) == 1 and m3[0]["severity"] == "ADVISORY"
    assert m3[0]["url"] == "https://x.dev/a"
    assert stats["bare_urls"] == 1


def test_m3_url_as_link_text_not_bare(tmp_path):
    root = tmp_path
    write(root, "d.md", "[https://x.dev/a](page.md)")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, None)
    assert [f for f in findings if f["code"] == "M3"] == []


def test_m3_autolink_exempt(tmp_path):
    root = tmp_path
    write(root, "d.md", "go <https://x.dev/a> now")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, None)
    assert codes(findings) == []


def test_m3_in_link_destination_exempt(tmp_path):
    root = tmp_path
    write(root, "d.md", "[x](https://x.dev/a)")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, None)
    assert codes(findings) == []


def test_m3_trailing_punctuation_trimmed(tmp_path):
    root = tmp_path
    write(root, "d.md", "docs at https://x.dev/a)")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, None)
    m3 = [f for f in findings if f["code"] == "M3"]
    assert len(m3) == 1 and m3[0]["url"] == "https://x.dev/a"


def test_m3_multiple_urls_one_line(tmp_path):
    root = tmp_path
    write(root, "d.md", "https://a.dev and www.b.dev are both bare")
    findings, stats = L.audit_doc("d.md", root / "d.md", root, None)
    assert stats["bare_urls"] == 2
    assert len([f for f in findings if f["code"] == "M3"]) == 2


def test_m3_in_fence_not_bare(tmp_path):
    root = tmp_path
    write(root, "d.md", "```\nhttps://x.dev/a\n```\n")
    findings, stats = L.audit_doc("d.md", root / "d.md", root, None)
    assert stats["bare_urls"] == 0 and findings == []


# --------------------------------------------------------------------------
# M4 directory_target_unservable
# --------------------------------------------------------------------------

def test_m4_severe_under_publish_root(tmp_path):
    root = tmp_path
    (root / "site").mkdir()
    (root / "site" / "empty").mkdir()
    write(root, "site/d.md", "[tests](empty/)")
    pub = (root / "site").resolve()
    findings, stats = L.audit_doc("site/d.md", root / "site" / "d.md", root, pub)
    m4 = [f for f in findings if f["code"] == "M4"]
    assert len(m4) == 1 and m4[0]["severity"] == "SEVERE"
    assert m4[0]["served_from_publish_root"] is True
    assert stats["dir_targets"] == 1


def test_m4_advisory_outside_publish_root(tmp_path):
    root = tmp_path
    (root / "site").mkdir()
    (root / "docs").mkdir()
    (root / "docs" / "emptydir").mkdir()
    write(root, "docs/x.md", "[d](emptydir/)")
    findings, _ = L.audit_doc("docs/x.md", root / "docs" / "x.md", root,
                              (root / "site").resolve())
    m4 = [f for f in findings if f["code"] == "M4"]
    assert len(m4) == 1 and m4[0]["severity"] == "ADVISORY"
    assert m4[0]["served_from_publish_root"] is False


def test_m4_not_fired_for_dir_with_index(tmp_path):
    root = tmp_path
    d = root / "pub"
    d.mkdir()
    (d / "index.html").write_text("x", encoding="utf-8")
    write(root, "d.md", "[x](pub/)")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, root)
    assert codes(findings) == []


def test_m4_nested_with_dir_target(tmp_path):
    root = tmp_path
    (root / "empty").mkdir()
    write(root, "d.md", "[![i](a.svg)](empty/)")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, root)
    got = codes(findings)
    assert "M1" in got and "M4" in got


def test_m4_missing_target_not_m4(tmp_path):
    root = tmp_path
    write(root, "d.md", "[x](gone_dir/)")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, root)
    assert [f for f in findings if f["code"] == "M4"] == []


# --------------------------------------------------------------------------
# cross-cutting: masking precedence and determinism
# --------------------------------------------------------------------------

def test_masked_fence_suppresses_all_laws(tmp_path):
    root = tmp_path
    (root / "empty").mkdir()
    write(root, "d.md", "```\n[](empty/)\nhttps://x.dev/a\n```\n")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, root)
    assert findings == []


def test_indented_code_block_suppresses_m1(tmp_path):
    root = tmp_path
    write(root, "d.md", "text\n\n    [![i](a.svg)](gone.md)\n")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, root)
    assert [f for f in findings if f["code"] == "M1"] == []


def test_audit_doc_sorts_by_line_col_code(tmp_path):
    root = tmp_path
    (root / "empty").mkdir()
    write(root, "d.md", "[![i](a.svg)](b.md) and [](b.md)\n[d](empty/)\n")
    (root / "b.md").write_text("x", encoding="utf-8")
    findings, _ = L.audit_doc("d.md", root / "d.md", root, root)
    assert findings == sorted(findings, key=lambda f: (f["line"], f["code"], f["col"]))


def test_audit_doc_multiple_findings_same_line(tmp_path):
    root = tmp_path
    (root / "empty").mkdir()
    write(root, "d.md", "[a](https://x.dev/) [b](empty/) [![i](a.svg)](c.md)")
    (root / "c.md").write_text("x", encoding="utf-8")
    findings, stats = L.audit_doc("d.md", root / "d.md", root, root)
    # three scanned links on one line: plain external, dir target, badge-wrapped
    assert stats["links"] == 3 and stats["dir_targets"] == 1


def test_resolve_prefers_page_parent(tmp_path):
    root = tmp_path
    write(root, "sub/a.md", "x")
    write(root, "a.md", "y")
    t, _ = L.resolve(root / "sub" / "s.md", root, "a.md")
    assert t == (root / "sub" / "a.md").resolve()


def test_determinism(tmp_path):
    root = tmp_path
    (root / "site").mkdir()
    (root / "empty").mkdir()
    write(root, "site/d.md", "[![i](a.svg)](gone.md) [x](empty/) https://a.dev\n")
    a = L.audit(root, [], "site")
    b = L.audit(root, [], "site")
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


# --------------------------------------------------------------------------
# iter_md / audit / reports / main
# --------------------------------------------------------------------------

def test_iter_md_skips_dirs(tmp_path):
    root = tmp_path
    write(root, "node_modules/a.md", "x")
    write(root, "keep.md", "y")
    names = [p.name for p in L.iter_md(root, [])]
    assert names == ["keep.md"]


def test_iter_md_explicit_files(tmp_path):
    root = tmp_path
    write(root, "a.md", "x")
    write(root, "b.md", "y")
    files = L.iter_md(root, [root / "a.md"])
    assert [p.name for p in files] == ["a.md"]


def test_iter_md_explicit_dir(tmp_path):
    root = tmp_path
    write(root, "d/a.md", "x")
    write(root, "d/b.md", "y")
    files = L.iter_md(root, [root / "d"])
    assert len(files) == 2


def test_audit_counts(tmp_path):
    root = tmp_path
    write(root, "a.md", "[x](https://a.dev) [![i](b.svg)](gone.md)\n")
    r = L.audit(root, [])
    # links counts every scanned construct; the URL sits in a link dest so it
    # is never "bare"
    assert r["stats"]["links"] == 2
    assert r["stats"]["bare_urls"] == 0
    assert r["files_scanned"] == 1


def test_audit_publish_root(tmp_path):
    root = tmp_path
    (root / "site").mkdir()
    write(root, "site/d.md", "[a](sub/)")
    (root / "site" / "sub").mkdir()
    r = L.audit(root, [], "site")
    m4 = [f for f in r["findings"] if f["code"] == "M4"]
    assert m4 and m4[0]["severity"] == "SEVERE"


def test_audit_with_excludes(tmp_path):
    root = tmp_path
    write(root, "a.md", "[x](gone.md)")
    write(root, "skip/b.md", "[y](gone.md)")
    r = L.audit(root, [], None, ["skip"])
    assert r["files_scanned"] == 1


def test_to_json(tmp_path):
    root = tmp_path
    write(root, "a.md", "[](https://x.dev)")
    txt = L.to_json(L.audit(root, []))
    d = json.loads(txt)
    assert d["schema"] == L.SCHEMA_VERSION


def test_to_md(tmp_path):
    root = tmp_path
    write(root, "a.md", "[](https://x.dev)")
    r = L.audit(root, [])
    txt = L.to_md(r)
    assert txt.startswith("# Markdown link-surface audit")
    assert "|code|severity|file:line|message|" in txt


def test_main_json_output(tmp_path, capsys):
    root = tmp_path
    write(root, "a.md", "[![x](i.svg)](gone.md)")
    rc = L.main(["--root", str(root), "--json"])
    assert rc == 2
    d = json.loads(capsys.readouterr().out)
    assert d["summary"]["severe"] >= 1


def test_main_clean(tmp_path, capsys):
    root = tmp_path
    write(root, "a.md", "# Title\n\nno links here\n")
    rc = L.main(["--root", str(root)])
    assert rc == 0
    assert "0 SEVERE" in capsys.readouterr().out


def test_main_strict_fails_on_advisory(tmp_path, capsys):
    root = tmp_path
    write(root, "a.md", "bare https://x.dev/a")
    assert L.main(["--root", str(root)]) == 0
    assert L.main(["--root", str(root), "--strict"]) == 2


def test_main_missing_path(tmp_path, capsys):
    rc = L.main([str(tmp_path / "nope")])
    assert rc == 1
    assert "no such file" in capsys.readouterr().err


def test_main_nonexistent_root(tmp_path):
    assert L.main(["--root", str(tmp_path / "zz")]) == 1


def test_main_limit(tmp_path, capsys):
    root = tmp_path
    for i in range(5):
        write(root, f"a{i}.md", f"[![x](i.svg)](gone{i}.md)")
    rc = L.main(["--root", str(root), "--limit", "2"])
    assert rc == 2
    out = capsys.readouterr().out
    assert "more" in out


def test_main_explicit_paths(tmp_path):
    root = tmp_path
    write(root, "a.md", "[![x](i.svg)](gone.md)")
    write(root, "b.md", "[![y](i.svg)](gone2.md)")
    rc = L.main(["--root", str(root), str(root / "a.md")])
    assert rc == 2


def test_main_md_output(tmp_path, capsys):
    root = tmp_path
    write(root, "a.md", "[](gone.md)")
    rc = L.main(["--root", str(root), "--md"])
    assert rc == 2
    assert "# Markdown link-surface audit" in capsys.readouterr().out


def test_main_publish_root(tmp_path):
    root = tmp_path
    (root / "site").mkdir()
    (root / "site" / "empty").mkdir()
    write(root, "site/d.md", "[x](empty/)")
    rc = L.main(["--root", str(root), "--json", "--publish-root", "site"])
    assert rc == 2


def test_main_exclude(tmp_path, capsys):
    root = tmp_path
    write(root, "a.md", "[![x](i.svg)](gone.md)")
    write(root, "skip/b.md", "[![y](i.svg)](gone2.md)")
    assert L.main(["--root", str(root), "--json", "--exclude", "skip"]) == 2
    d = json.loads(capsys.readouterr().out)
    assert d["files_scanned"] == 1


def test_cli_exit_codes_via_subprocess(tmp_path):
    import subprocess
    root = tmp_path
    write(root, "clean.md", "# ok\n")
    rc = subprocess.run([sys.executable, str(Path(L.__file__)),
                         "--root", str(root)], capture_output=True)
    assert rc.returncode == 0


def test_schema_version():
    assert L.SCHEMA_VERSION == "l3-portfolio/md-link-surface/v1"


def test_code_names():
    assert set(L.CODE_NAME) == {"M1", "M2", "M3", "M4", "M5"}
    assert L.CODE_NAME["M1"] == "nested_bracket_link_surface"
    assert L.CODE_NAME["M3"] == "bare_url_unlinked"
    assert L.CODE_NAME["M4"] == "directory_target_unservable"
    assert L.CODE_NAME["M5"] == "reference_definition_unresolvable"


def test_blind_incumbent_names():
    assert len(L.BLIND_INCUMBENTS) == 2


def test_negative_control_real_repo_shape(tmp_path):
    """A doc shaped like README.md:55: a real directory, no page inside.

    The README's `runs/` link exists on disk (passes W255/W282 exists()) and its
    text has no nested brackets (passes W476), but a static host serving that
    page 404s on it, so M4 must fire here.
    """
    root = tmp_path
    (root / "site").mkdir()
    (root / "site" / "runs").mkdir()
    write(root, "site/README.md", "artifacts in [runs](runs/)\n")
    findings, stats = L.audit_doc("site/README.md", root / "site" / "README.md",
                                 root, (root / "site").resolve())
    m4 = [f for f in findings if f["code"] == "M4"]
    assert len(m4) == 1 and m4[0]["severity"] == "SEVERE"
    assert stats["dir_targets"] == 1


def test_negative_control_repo_shape_nested_invisible(tmp_path):
    """A badge-wrapped link to a missing file: NO incumbent matches it.

    W255 regex \\[[^\\]]*\\]\\( cannot match `[![alt](b.svg)](gone.md)` because
    it stops at the first `]`; W468 likewise. This fixture pins that this
    scanner matches it AND flags SEVERE.
    """
    root = tmp_path
    (root / "site").mkdir()
    write(root, "site/d.md", "[![alt](b.svg)](gone.md)\n")
    findings, _ = L.audit_doc("site/d.md", root / "site" / "d.md", root,
                              (root / "site").resolve())
    m1 = [f for f in findings if f["code"] == "M1"]
    assert len(m1) == 1 and m1[0]["severity"] == "SEVERE"
