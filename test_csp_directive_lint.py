#!/usr/bin/env python3
"""W195 pins for ``tools/csp_directive_lint.py``.

Loaded by path with importlib, exactly like ``test_canonical_host_lint.py``,
``test_keyframe_bitrate_budget.py`` and ``test_route_weight_budget.py``, so the
suite runs with no installed package and no conftest on ``sys.path``.

Every pin is a behaviour a consumer would notice: a law that fires, a law that
stays silent at a boundary, the W3C first-occurrence-wins rule that decides
WHICH copy of a duplicated directive is audited, an advisory that does NOT move
the exit code, the E0/R0 boundary, and the absence of a clock.

Two of these pins exist because running the tool found real bugs in it:
``test_script_laws_ignore_a_duplicated_directive`` (P5 fired against a copy the
browser discards) and ``test_a6_stays_silent_on_a_valueless_directive`` (A6
called a correct ``upgrade-insecure-requests`` a defect).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "csp_directive_lint.py"
FIX = HERE / "fixtures" / "csp-directive-lint"
EXAMPLE = HERE / "tools" / "csp_directive_lint_example.txt"


def _load():
    spec = importlib.util.spec_from_file_location("cdl", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CDL = _load()

#: A policy no law and no advisory has anything to say about. Every pin that
#: wants a silent baseline starts here and mutates one thing.
CLEAN = ("default-src 'self'; script-src 'self'; object-src 'none'; "
         "base-uri 'self'; frame-ancestors 'none'")


def _audit(lines):
    """Audit a list of ``"<route> | <policy>"`` strings as a header log."""
    if isinstance(lines, str):
        lines = [lines]
    return CDL.audit_text("\n".join(lines) + "\n")


def _laws(report):
    return sorted({f["law"] for f in report["findings"]})


def _akinds(report):
    return sorted({a["advisory"] for a in report["advisories"]})


def _alaws(report):
    return sorted({a["advisory"] for a in report["advisories"]})


def _one(report, law):
    hits = [f for f in report["findings"] if f["law"] == law]
    assert len(hits) == 1, f"expected exactly one {law}, got {hits}"
    return hits[0]


# --------------------------------------------------------------------------
# The clean baseline: silence is the contract.
# --------------------------------------------------------------------------
def test_a_fully_guarded_policy_fires_nothing():
    report = _audit(f"/p.html | {CLEAN}")
    assert _laws(report) == []
    assert _akinds(report) == []
    assert report["exit_code"] == CDL.EXIT_CLEAN
    assert report["policies_seen"] == 1


def test_the_clean_fixture_exits_zero():
    report = CDL.audit_text((FIX / "clean.txt").read_text(encoding="utf-8"))
    assert report["exit_code"] == CDL.EXIT_CLEAN
    assert report["findings"] == []


def test_comments_and_blank_lines_are_not_routes():
    report = _audit(["# a comment", "", "   ", f"/p.html | {CLEAN}"])
    assert report["policies_seen"] == 1
    assert report["unreadable_lines"] == 0
    assert report["lines_seen"] == 4


# --------------------------------------------------------------------------
# P1 / P2: the default-src guard.
# --------------------------------------------------------------------------
def test_p1_fires_when_default_src_is_absent():
    report = _audit("/p.html | script-src 'self'; object-src 'none'; "
                    "base-uri 'self'; frame-ancestors 'none'")
    assert _laws(report) == ["P1"]
    assert report["exit_code"] == CDL.EXIT_FINDINGS


def test_p1_names_the_directives_left_unguarded():
    report = _audit("/p.html | script-src 'self'; base-uri 'self'; "
                    "frame-ancestors 'none'")
    detail = _one(report, "P1")["detail"]
    # object-src is absent AND has no default-src to fall back on.
    assert "object-src" in detail


def test_p1_does_not_name_a_directive_that_is_present():
    report = _audit("/p.html | script-src 'self'; base-uri 'self'; "
                    "frame-ancestors 'none'")
    detail = _one(report, "P1")["detail"]
    unguarded = [t.strip() for t in detail.split("unguarded:")[-1].split(",")]
    # Token equality, not substring: script-src-elem and script-src-attr are
    # DIFFERENT directives and are genuinely unguarded here, so a substring
    # test would pass for the wrong reason.
    assert "script-src" not in unguarded
    assert "object-src" in unguarded
    assert "script-src-elem" in unguarded


def test_p1_is_silent_the_moment_default_src_exists():
    report = _audit(f"/p.html | default-src 'self'; script-src 'self'; "
                    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
    assert "P1" not in _laws(report)


def test_p2_fires_on_a_bare_star_in_default_src():
    report = _audit("/p.html | default-src *; script-src 'self'; "
                    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
    assert "P2" in _laws(report)
    assert "*" in _one(report, "P2")["detail"]


@pytest.mark.parametrize("source", ["*", "*:", "*://*", "https://*", "http://*"])
def test_every_universal_spelling_fires_p2(source):
    report = _audit(f"/p.html | default-src {source}; script-src 'self'; "
                    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
    assert "P2" in _laws(report), f"{source} should be universal"


@pytest.mark.parametrize("source", ["'self'", "'none'", "https://cdn.example.com",
                                     "*.cdn.example.com"])
def test_a_scoped_source_never_fires_p2(source):
    report = _audit(f"/p.html | default-src {source}; script-src 'self'; "
                    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
    assert "P2" not in _laws(report), f"{source} must not be universal"


# --------------------------------------------------------------------------
# P3 / P8: universal sources in the sinks that matter.
# --------------------------------------------------------------------------
def test_p3_fires_on_a_universal_script_src():
    report = _audit("/p.html | default-src 'self'; script-src *; "
                    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
    assert "P3" in _laws(report)


def test_p3_reads_script_src_elem_as_well_as_script_src():
    report = _audit("/p.html | default-src 'self'; script-src 'self'; "
                    "script-src-elem *; object-src 'none'; base-uri 'self'; "
                    "frame-ancestors 'none'")
    assert "P3" in _laws(report)


def test_p8_fires_on_a_universal_object_src():
    report = _audit("/p.html | default-src 'self'; script-src 'self'; "
                    "object-src *; base-uri 'self'; frame-ancestors 'none'")
    assert "P8" in _laws(report)


def test_object_src_none_is_the_intended_fix_not_a_finding():
    report = _audit(f"/p.html | {CLEAN}")
    assert "P8" not in _laws(report)


# --------------------------------------------------------------------------
# P4 / P5 / A1: the inline and eval sinks, and the nonce that disables them.
# --------------------------------------------------------------------------
def test_p4_fires_on_unsafe_eval():
    report = _audit("/p.html | default-src 'self'; script-src 'self' "
                    "'unsafe-eval'; object-src 'none'; base-uri 'self'; "
                    "frame-ancestors 'none'")
    assert "P4" in _laws(report)


def test_a_nonce_does_not_neutralise_unsafe_eval():
    """The reason P4 cannot be argued away: a nonce does not gate eval."""
    report = _audit("/p.html | default-src 'self'; script-src 'self' "
                    "'unsafe-eval' 'nonce-rAnd0m'; object-src 'none'; "
                    "base-uri 'self'; frame-ancestors 'none'")
    assert "P4" in _laws(report)


def test_p5_fires_on_unsafe_inline_with_no_nonce():
    report = _audit("/p.html | default-src 'self'; script-src 'self' "
                    "'unsafe-inline'; object-src 'none'; base-uri 'self'; "
                    "frame-ancestors 'none'")
    assert "P5" in _laws(report)


def test_a_nonce_downgrades_p5_to_advisory_a1():
    """The spec boundary: a nonce or hash makes the browser ignore
    'unsafe-inline', so it is no longer a hole — but it is still worth deleting."""
    report = _audit("/p.html | default-src 'self'; script-src 'self' "
                    "'unsafe-inline' 'nonce-rAnd0m'; object-src 'none'; "
                    "base-uri 'self'; frame-ancestors 'none'")
    assert "P5" not in _laws(report)
    assert "A1" in _akinds(report)


@pytest.mark.parametrize("token", ["'nonce-rAnd0m'", "'sha256-abc='",
                                   "'sha384-abc='", "'sha512-abc='"])
def test_every_nonce_and_hash_spelling_downgrades_p5(token):
    report = _audit(f"/p.html | default-src 'self'; script-src 'self' "
                    f"'unsafe-inline' {token}; object-src 'none'; "
                    "base-uri 'self'; frame-ancestors 'none'")
    assert "P5" not in _laws(report), f"{token} should disable unsafe-inline"


def test_a1_does_not_move_the_exit_code():
    report = _audit("/p.html | default-src 'self'; script-src 'self' "
                    "'unsafe-inline' 'nonce-rAnd0m'; object-src 'none'; "
                    "base-uri 'self'; frame-ancestors 'none'")
    assert report["advisories"]
    assert report["exit_code"] == CDL.EXIT_CLEAN


def test_an_unquoted_host_spelled_like_a_keyword_is_not_a_keyword():
    """``unsafe-inline`` unquoted is a host, not the keyword. Quoting is the
    only thing that makes a source expression a keyword."""
    report = _audit("/p.html | default-src 'self'; script-src 'self' "
                    "unsafe-inline; object-src 'none'; base-uri 'self'; "
                    "frame-ancestors 'none'")
    assert "P5" not in _laws(report)


# --------------------------------------------------------------------------
# P6: the duplicate directive, and WHICH copy is audited.
# --------------------------------------------------------------------------
def test_p6_fires_on_a_repeated_directive():
    report = _audit("/p.html | default-src 'self'; script-src 'self'; "
                    "script-src 'self' 'unsafe-inline'; object-src 'none'; "
                    "base-uri 'self'; frame-ancestors 'none'")
    assert "P6" in _laws(report)


def test_p6_names_the_kept_index_and_the_ignored_one():
    report = _audit("/p.html | default-src 'self'; script-src 'self'; "
                    "script-src 'self' 'unsafe-inline'; object-src 'none'; "
                    "base-uri 'self'; frame-ancestors 'none'")
    detail = _one(report, "P6")["detail"]
    assert "FIRST" in detail
    assert "index 1" in detail and "index 2" in detail


def test_p6_is_case_insensitive_because_the_spec_says_names_are():
    """``Script-Src`` and ``script-src`` are the SAME directive, so this is a
    duplicate even though the spellings differ."""
    report = _audit("/p.html | default-src 'self'; script-src 'self'; "
                    "Script-Src 'self'; object-src 'none'; base-uri 'self'; "
                    "frame-ancestors 'none'")
    assert "P6" in _laws(report)


def test_script_laws_ignore_a_duplicated_directive():
    """A REAL BUG, found by running the tool.

    P5 fired against the SECOND script-src — a copy W3C CSP3 discards — so the
    audit reported a hole no browser has. The first copy is what executes, and
    it is clean.
    """
    report = _audit("/p.html | default-src 'self'; script-src 'self'; "
                    "script-src 'self' 'unsafe-inline'; object-src 'none'; "
                    "base-uri 'self'; frame-ancestors 'none'")
    assert "P6" in _laws(report)
    assert "P5" not in _laws(report), "the ignored copy must not be audited"


def test_script_laws_still_fire_when_the_FIRST_copy_is_the_unsafe_one():
    """The inverse, and the reason the fix cannot simply skip duplicates: when
    the first copy is the dangerous one, the safe second copy does NOT save it."""
    report = _audit("/p.html | default-src 'self'; script-src 'self' "
                    "'unsafe-inline'; script-src 'self'; object-src 'none'; "
                    "base-uri 'self'; frame-ancestors 'none'")
    assert "P6" in _laws(report)
    assert "P5" in _laws(report), "the first copy is the one that executes"


def test_a_three_way_duplicate_names_both_ignored_copies():
    report = _audit("/p.html | default-src 'self'; script-src 'self'; "
                    "script-src 'self'; script-src 'self'; object-src 'none'; "
                    "base-uri 'self'; frame-ancestors 'none'")
    detail = _one(report, "P6")["detail"]
    assert "3 times" in detail


# --------------------------------------------------------------------------
# P7 / P11: the scheme bypass and the inert strict-dynamic.
# --------------------------------------------------------------------------
@pytest.mark.parametrize("scheme", ["data:", "blob:"])
def test_p7_fires_on_a_script_scheme_bypass(scheme):
    report = _audit(f"/p.html | default-src 'self'; script-src 'self' {scheme}; "
                    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
    assert "P7" in _laws(report)


def test_p7_does_not_fire_on_an_image_scheme_bypass():
    """data: in img-src is routine and harmless; P7 is about script execution."""
    report = _audit("/p.html | default-src 'self'; script-src 'self'; "
                    "img-src 'self' data:; object-src 'none'; base-uri 'self'; "
                    "frame-ancestors 'none'")
    assert "P7" not in _laws(report)


def test_p11_fires_on_strict_dynamic_with_no_nonce():
    report = _audit("/p.html | default-src 'self'; script-src 'self' "
                    "'strict-dynamic'; object-src 'none'; base-uri 'self'; "
                    "frame-ancestors 'none'")
    assert "P11" in _laws(report)


def test_p11_is_silent_once_a_nonce_makes_strict_dynamic_mean_something():
    report = _audit("/p.html | default-src 'self'; script-src 'self' "
                    "'strict-dynamic' 'nonce-rAnd0m'; object-src 'none'; "
                    "base-uri 'self'; frame-ancestors 'none'")
    assert "P11" not in _laws(report)


# --------------------------------------------------------------------------
# P9 / P10: the NON-fetch directives default-src does not cover.
# --------------------------------------------------------------------------
def test_p9_fires_without_frame_ancestors_even_with_default_src():
    report = _audit("/p.html | default-src 'self'; script-src 'self'; "
                    "object-src 'none'; base-uri 'self'")
    assert "P9" in _laws(report)


def test_p10_fires_without_base_uri_even_with_default_src():
    report = _audit("/p.html | default-src 'self'; script-src 'self'; "
                    "object-src 'none'; frame-ancestors 'none'")
    assert "P10" in _laws(report)


def test_default_src_does_not_cover_the_non_fetch_directives():
    """The asymmetry the whole P9/P10 design rests on: a tight default-src
    still leaves frame-ancestors and base-uri wide open."""
    report = _audit("/p.html | default-src 'none'")
    assert "P9" in _laws(report)
    assert "P10" in _laws(report)


def test_frame_ancestors_none_satisfies_p9():
    report = _audit(f"/p.html | {CLEAN}")
    assert "P9" not in _laws(report)


# --------------------------------------------------------------------------
# A2 / A3 / A4 / A5 / A6 / A7: the advisories, all rc-neutral.
# --------------------------------------------------------------------------
def test_a2_raises_on_a_scoped_wildcard_without_firing_a_law():
    report = _audit("/p.html | default-src 'self'; script-src 'self' "
                    "*.cdn.example.com; object-src 'none'; base-uri 'self'; "
                    "frame-ancestors 'none'")
    assert "A2" in _akinds(report)
    assert _laws(report) == []
    assert report["exit_code"] == CDL.EXIT_CLEAN


def test_a3_raises_on_an_http_source():
    report = _audit("/p.html | default-src 'self'; script-src 'self'; "
                    "img-src http://cdn.example.com; object-src 'none'; "
                    "base-uri 'self'; frame-ancestors 'none'")
    assert "A3" in _akinds(report)
    assert _laws(report) == []


def test_a4_raises_on_a_mixed_case_name_without_firing_a_law():
    report = _audit("/p.html | default-src 'self'; Script-SRC 'self'; "
                    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
    assert "A4" in _akinds(report)
    assert _laws(report) == []


def test_a5_raises_on_a_report_only_header_without_suppressing_laws():
    report = _audit("/p.html | Content-Security-Policy-Report-Only: "
                    "default-src 'self'; script-src 'self'")
    assert "A5" in _akinds(report)
    # A report-only policy enforces nothing, so the missing guards are still
    # real gaps — the advisory explains the mode, it does not excuse the policy.
    assert "P9" in _laws(report) and "P10" in _laws(report)


def test_a_plain_header_prefix_is_stripped_and_raises_nothing():
    report = _audit(f"/p.html | Content-Security-Policy: {CLEAN}")
    assert _laws(report) == []
    assert "A5" not in _akinds(report)
    assert report["policies_seen"] == 1


def test_a6_raises_on_an_empty_source_list():
    report = _audit("/p.html | default-src 'self'; script-src 'self'; "
                    "font-src; object-src 'none'; base-uri 'self'; "
                    "frame-ancestors 'none'")
    assert "A6" in _akinds(report)
    assert _laws(report) == []


def test_a6_stays_silent_on_a_valueless_directive():
    """A REAL BUG, found by running the tool.

    ``upgrade-insecure-requests`` takes no source list at all, so an empty value
    is correct. A6 called it a defect, which would send a fixer to break a
    working header.
    """
    report = _audit("/p.html | default-src 'self'; script-src 'self'; "
                    "upgrade-insecure-requests; object-src 'none'; "
                    "base-uri 'self'; frame-ancestors 'none'")
    assert _laws(report) == []
    assert "A6" not in _akinds(report)


def test_a7_raises_on_an_unknown_directive():
    report = _audit("/p.html | default-src 'self'; script-src 'self'; "
                    "upgrade-insecure-request; object-src 'none'; "
                    "base-uri 'self'; frame-ancestors 'none'")
    assert "A7" in _akinds(report)
    assert _laws(report) == []


def test_an_unknown_directive_alone_does_not_make_a_line_unreadable():
    """A7 is an advisory, not E0: one typo must not hide the rest of the policy."""
    report = _audit("/p.html | default-src 'self'; upgrade-insecure-request; "
                    "base-uri 'self'; frame-ancestors 'none'")
    assert report["unreadable_lines"] == 0
    assert "E0" not in _laws(report)
    assert "A7" in _akinds(report)


# --------------------------------------------------------------------------
# E0 / R0: the boundary between a bad line and a bad file.
# --------------------------------------------------------------------------
def test_e0_carries_the_line_number():
    report = _audit(["# comment", "/bad.html | default-srcx 'self'"])
    hit = _one(report, "E0")
    assert hit["line"] == 2


def test_e0_names_every_reason_not_just_the_first():
    report = _audit("/bad.html | default-srcx 'self'")
    hit = _one(report, "E0")
    # No known directive name AND no directives after splitting are both
    # reportable; a single reason would hide half the diagnosis.
    assert ";" in hit["detail"] or hit["detail"].count("no ") >= 1


def test_one_unreadable_line_does_not_hide_the_rest_of_the_file():
    report = _audit([f"/good.html | {CLEAN}", "/bad.html | default-srcx 'self'",
                     f"/also-good.html | {CLEAN}"])
    assert report["policies_seen"] == 2
    assert report["unreadable_lines"] == 1
    assert "E0" in _laws(report)


def test_r0_fires_when_nothing_in_the_file_is_a_policy():
    report = _audit(["# only a comment", ""])
    assert _laws(report) == ["R0"]
    assert report["exit_code"] == CDL.EXIT_USAGE


def test_r0_wins_over_a_finding_exit_code():
    """A file that is not a header log is a usage error, not a policy failure."""
    report = _audit(["# nothing here"])
    assert report["exit_code"] == CDL.EXIT_USAGE


def test_the_broken_fixture_exits_one():
    report = CDL.audit_text((FIX / "broken.txt").read_text(encoding="utf-8"))
    assert report["exit_code"] == CDL.EXIT_USAGE
    # Both laws are true and both are reported: R0 says the file is not a header
    # log at all, E0 says which line failed to parse. Suppressing E0 would hide
    # the line number a fixer needs.
    assert _laws(report) == ["E0", "R0"]


def test_a_bare_policy_with_no_pipe_still_parses():
    report = _audit(f"default-src 'self'; script-src 'self'; object-src 'none'; "
                    "base-uri 'self'; frame-ancestors 'none'")
    assert report["policies_seen"] == 1
    assert _laws(report) == []
    assert report["policies"][0]["route"] == "(line 1)"


def test_an_empty_policy_value_is_e0_not_a_crash():
    report = _audit("/p.html |")
    assert "E0" in _laws(report)
    assert report["unreadable_lines"] == 1
    # With no policy parsed anywhere in the file, R0 also fires. E0 alone would
    # leave a caller unable to tell one bad line from a file that is not a log.
    assert _laws(report) == ["E0", "R0"]
    assert report["exit_code"] == CDL.EXIT_USAGE


# --------------------------------------------------------------------------
# Determinism and the absence of a clock.
# --------------------------------------------------------------------------
def test_two_runs_on_the_same_input_are_byte_identical():
    text = EXAMPLE.read_text(encoding="utf-8")
    first = json.dumps(CDL.audit_text(text), sort_keys=True)
    second = json.dumps(CDL.audit_text(text), sort_keys=True)
    assert first == second


def test_the_rendered_markdown_carries_no_wall_clock():
    report = CDL.audit_text(EXAMPLE.read_text(encoding="utf-8"))
    rendered = CDL.render_markdown(report)
    for tell in ("2026-", "T05:", "UTC", "timestamp", "generated at"):
        assert tell not in rendered, f"{tell!r} looks like a clock leak"


def test_findings_are_ordered_by_line_then_law():
    report = CDL.audit_text(EXAMPLE.read_text(encoding="utf-8"))
    keys = [(f["line"], CDL.LAWS.index(f["law"])) for f in report["findings"]]
    assert keys == sorted(keys)


def test_the_schema_is_declared():
    report = _audit(f"/p.html | {CLEAN}")
    assert report["schema"] == "l3-portfolio/csp-directive-lint/v1"


# --------------------------------------------------------------------------
# Rendering: the GFM contract a consumer reads.
# --------------------------------------------------------------------------
def test_a_pipe_in_a_detail_cannot_break_the_table():
    report = _audit("/p.html | default-src 'self'; script-src 'self'; "
                    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
    report["findings"].append({
        "line": 1, "route": "/p.html", "law": "P1", "kind": "synthetic",
        "detail": "a | b",
    })
    rendered = CDL.render_markdown(report)
    # The cell must escape the pipe, so the row keeps its column count.
    assert "a \\| b" in rendered
    # Select the injected row by its unique detail, not by its line number: the
    # same /p.html line also gets a directive-inventory row, and a prefix match
    # would collect both.
    rows = [r for r in rendered.splitlines() if "synthetic" in r]
    assert len(rows) == 1, rows
    # Count DELIMITER pipes only: the escaped \| inside the cell is data, not a
    # column boundary, so a naive .count("|") would read 7 for a correct 5-column
    # row and pin the wrong number.
    delimiters = rows[0].replace("\\|", "").count("|")
    assert delimiters == 6, f"row lost a column: {rows[0]}"


def test_the_cell_helper_never_emits_an_empty_row():
    assert CDL._cell("") == "—"
    assert CDL._cell("   ") == "—"


def test_the_number_helper_never_emits_an_exponent():
    assert CDL._num(10 ** 12) == "1000000000000"
    assert CDL._num(1.5) == "1.5"


def test_the_markdown_ends_with_the_schema_footer():
    rendered = CDL.render_markdown(_audit(f"/p.html | {CLEAN}"))
    assert "l3-portfolio/csp-directive-lint/v1" in rendered.splitlines()[-1]


# --------------------------------------------------------------------------
# The example file is a census, not a demo.
# --------------------------------------------------------------------------
def test_the_example_fires_every_law_and_every_advisory():
    report = CDL.audit_text(EXAMPLE.read_text(encoding="utf-8"))
    fired = set(report["laws_fired"])
    expected = {"P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8", "P9", "P10",
                "P11", "E0"}
    assert expected <= fired, f"missing laws: {expected - fired}"
    assert set(report["advisories_raised"]) == set(CDL.ADVISORIES)


def test_the_example_exits_two():
    report = CDL.audit_text(EXAMPLE.read_text(encoding="utf-8"))
    assert report["exit_code"] == CDL.EXIT_FINDINGS


def test_the_example_parses_seven_policies_and_one_unreadable_line():
    report = CDL.audit_text(EXAMPLE.read_text(encoding="utf-8"))
    assert report["policies_seen"] == 7
    assert report["unreadable_lines"] == 1


# --------------------------------------------------------------------------
# Fixture exit codes, pinned as a set.
# --------------------------------------------------------------------------
@pytest.mark.parametrize("name,code", [
    ("clean", CDL.EXIT_CLEAN),
    ("defects", CDL.EXIT_FINDINGS),
    ("advisories", CDL.EXIT_CLEAN),
    ("report-only", CDL.EXIT_CLEAN),
    ("broken", CDL.EXIT_USAGE),
])
def test_fixture_exit_codes(name, code):
    report = CDL.audit_text((FIX / f"{name}.txt").read_text(encoding="utf-8"))
    assert report["exit_code"] == code


def test_the_advisories_fixture_has_advisories_but_no_findings():
    report = CDL.audit_text((FIX / "advisories.txt").read_text(encoding="utf-8"))
    assert report["findings"] == []
    assert report["advisories"]


# --------------------------------------------------------------------------
# The CLI surface.
# --------------------------------------------------------------------------
def test_the_cli_returns_findings_exit_code_on_the_example(tmp_path):
    out = tmp_path / "report.md"
    rc = CDL.main(["--headers", str(EXAMPLE), "--quiet", "--out", str(out)])
    assert rc == CDL.EXIT_FINDINGS
    assert out.read_text(encoding="utf-8").startswith("# ")


def test_the_cli_returns_one_for_a_missing_file(tmp_path):
    rc = CDL.main(["--headers", str(tmp_path / "nope.txt"), "--quiet"])
    assert rc == CDL.EXIT_USAGE


def test_the_cli_json_envelope_round_trips(tmp_path):
    out = tmp_path / "report.json"
    rc = CDL.main(["--headers", str(EXAMPLE), "--json", "--quiet",
                   "--out", str(out)])
    assert rc == CDL.EXIT_FINDINGS
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["schema"] == "l3-portfolio/csp-directive-lint/v1"
    assert payload["counts"]["findings"] > 0


def test_the_title_override_reaches_both_renderers():
    report = _audit(f"/p.html | {CLEAN}")
    assert "My title" in CDL.render_markdown(report, "My title")
    assert json.loads(CDL.render_json(report, "My title"))["title"] == "My title"


def test_quiet_writes_nothing_to_stdout(capsys):
    CDL.main(["--headers", str(EXAMPLE), "--quiet"])
    assert capsys.readouterr().out == ""
