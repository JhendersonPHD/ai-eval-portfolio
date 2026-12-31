#!/usr/bin/env python3
"""Pins for tools/release_readiness_gate_html.py (wave 112).

Behavioural invariants only: the verdict law, the waiver validity rule, the
rollback rule, N/A handling, the advisory-never-gates law, the count-matrix
laws, the accessibility structure, zero-CDN, and determinism. No source-text
pins.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import release_readiness_gate_html as rrg  # noqa: E402

TOOL = Path(__file__).resolve().parent / "release_readiness_gate_html.py"
EXAMPLE = Path(__file__).resolve().parent / "release_readiness_gate_example.json"

WAIVER = {"owner": "R. Okafor", "mitigation": "hotfix staged",
          "expires": "2026-12-30"}


def item(i, blocking=True, status="pass", **kw):
    d = {"id": i, "label": "criterion " + i, "blocking": blocking,
         "status": status}
    d.update(kw)
    return d


def spec(items, **kw):
    d = {"schema": rrg.SCHEMA,
         "gates": [{"id": "g", "name": "Gate", "items": items}]}
    d.update(kw)
    return d


def verdict(items, **kw):
    env, _ = rrg.build(spec(items, **kw))
    return env["verdict"]


def run(argv):
    return subprocess.run([sys.executable, str(TOOL), *argv],
                          capture_output=True, text=True)


def write_json(tmp_path, payload, name="p.json"):
    p = tmp_path / name
    p.write_text(json.dumps(payload), encoding="utf-8")
    return p


# ------------------------------------------------------------ verdict law
def test_all_blocking_pass_is_go():
    assert verdict([item("a"), item("b")]) == "go"


def test_bare_blocking_fail_is_no_go():
    assert verdict([item("a"), item("b", status="fail")]) == "no-go"


def test_waived_blocking_fail_is_conditional_go():
    assert verdict([item("a"), item("b", status="fail",
                                    waiver=WAIVER)]) == "conditional-go"


def test_pending_blocking_item_is_not_passing():
    assert verdict([item("a", status="pending")]) == "no-go"


def test_waived_pending_blocking_item_is_conditional_go():
    assert verdict([item("a", status="pending",
                         waiver=WAIVER)]) == "conditional-go"


def test_advisory_failure_never_gates():
    """The advisory-never-stops-a-release law."""
    assert verdict([item("a"), item("adv", blocking=False,
                                    status="fail")]) == "go"


def test_advisory_failure_does_not_move_the_verdict():
    clean = verdict([item("a"), item("b")])
    noisy = verdict([item("a"), item("b"),
                     item("adv", blocking=False, status="fail"),
                     item("adv2", blocking=False, status="pending")])
    assert clean == noisy == "go"


def test_no_blocking_items_is_indeterminate():
    assert verdict([item("a", blocking=False)]) == "indeterminate"


def test_no_blocking_items_is_reported_as_a_violation():
    env, viols = rrg.build(spec([item("a", blocking=False)]))
    assert env["verdict"] == "indeterminate"
    assert [v["kind"] for v in viols] == ["no-blocking-items"]


def test_bare_fail_beats_valid_waiver():
    assert verdict([item("a", status="fail", waiver=WAIVER),
                    item("b", status="fail")]) == "no-go"


# ------------------------------------------------------------ waiver rule
@pytest.mark.parametrize("field", ["owner", "mitigation", "expires"])
def test_waiver_missing_a_required_field_is_invalid(field):
    w = dict(WAIVER)
    del w[field]
    env, viols = rrg.build(spec([item("a", status="fail", waiver=w)]))
    assert env["verdict"] == "no-go"
    assert [v["kind"] for v in viols] == ["bad-waiver"]


@pytest.mark.parametrize("field", ["owner", "mitigation", "expires"])
def test_waiver_blank_field_is_invalid(field):
    w = dict(WAIVER)
    w[field] = "   "
    env, _ = rrg.build(spec([item("a", status="fail", waiver=w)]))
    assert env["verdict"] == "no-go"


def test_waiver_horizon_of_exactly_30_days_is_valid():
    env, viols = rrg.build(spec(
        [item("a", status="fail",
              waiver={"owner": "O", "mitigation": "M",
                      "expires": "2027-01-20"})],
        as_of="2026-12-21"))
    assert env["verdict"] == "conditional-go"
    assert viols == []


def test_waiver_horizon_of_31_days_is_invalid():
    """A long-dated waiver is not a waiver."""
    env, viols = rrg.build(spec(
        [item("a", status="fail",
              waiver={"owner": "O", "mitigation": "M",
                      "expires": "2027-01-21"})],
        as_of="2026-12-21"))
    assert env["verdict"] == "no-go"
    assert viols[0]["kind"] == "bad-waiver"
    assert "horizon" in viols[0]["where"]


def test_waiver_horizon_is_not_enforced_without_as_of():
    """No clock is ever read: without as_of the horizon is uncomputable."""
    env, viols = rrg.build(spec(
        [item("a", status="fail",
              waiver={"owner": "O", "mitigation": "M",
                      "expires": "2099-01-01"})]))
    assert env["verdict"] == "conditional-go"
    assert viols == []


def test_waiver_horizon_days_is_carried_in_the_envelope():
    env, _ = rrg.build(spec(
        [item("a", status="fail", waiver=WAIVER)], as_of="2026-12-21"))
    assert env["gates"][0]["items"][0]["waiver"]["horizon_days"] == 9


def test_unparseable_waiver_expiry_is_invalid():
    env, viols = rrg.build(spec(
        [item("a", status="fail",
              waiver={"owner": "O", "mitigation": "M",
                      "expires": "31/12/2026"})],
        as_of="2026-12-21"))
    assert env["verdict"] == "no-go"
    assert viols[0]["kind"] == "bad-waiver"


def test_waiver_on_a_passing_item_does_not_change_the_verdict():
    env, _ = rrg.build(spec([item("a", waiver=WAIVER)]))
    assert env["verdict"] == "go"


def test_non_object_waiver_is_a_violation():
    env, viols = rrg.build(spec([item("a", status="fail", waiver="yes")]))
    assert env["verdict"] == "no-go"
    assert [v["kind"] for v in viols] == ["bad-waiver"]


# ---------------------------------------------------------- rollback rule
def test_rollback_item_cannot_be_waived():
    env, _ = rrg.build(spec([item("rb", status="fail", rollback=True,
                                  waiver=WAIVER)]))
    assert env["verdict"] == "no-go"
    assert "rollback" in env["verdict_reason"].lower()


def test_passing_rollback_item_is_fine():
    assert verdict([item("a"), item("rb", rollback=True)]) == "go"


def test_rollback_failure_outranks_a_valid_waiver_elsewhere():
    assert verdict([item("a", status="fail", waiver=WAIVER),
                    item("rb", status="fail", rollback=True)]) == "no-go"


def test_rollback_failure_is_disclosed_even_when_indeterminate():
    """'Cannot gate' must never bury a failing rollback path."""
    env, _ = rrg.build(spec([item("a", blocking=False),
                             item("rb", blocking=False, status="fail",
                                  rollback=True)]))
    assert env["verdict"] == "indeterminate"
    assert "rb" in env["verdict_reason"]
    assert env["counts"]["rollback_failing"] == 1


def test_non_bool_rollback_is_a_violation():
    env, viols = rrg.build(spec([item("a", rollback="yes")]))
    assert [v["kind"] for v in viols] == ["bad-rollback"]


# --------------------------------------------------------------- N/A law
def test_na_items_are_excluded_from_denominators():
    env, _ = rrg.build(spec([item("a"), item("b", status="na")]))
    assert env["counts"]["blocking"] == 2
    assert env["counts"]["blocking_counted"] == 1


def test_na_blocking_item_does_not_gate():
    assert verdict([item("a", status="na")]) == "go"


def test_na_does_not_mask_a_real_failure():
    assert verdict([item("a", status="na"),
                    item("b", status="fail")]) == "no-go"


def test_all_na_gives_zero_counted_and_go():
    env, _ = rrg.build(spec([item("a", status="na")]))
    assert env["counts"]["blocking_counted"] == 0
    assert env["verdict"] == "go"


def test_na_advisory_item_is_excluded_from_readiness():
    env, _ = rrg.build(spec([item("a"),
                             item("adv", blocking=False, status="pass"),
                             item("adv2", blocking=False, status="na")]))
    assert env["counts"]["advisory_counted"] == 1
    assert env["advisory_readiness_pct"] == 100.0


# ------------------------------------------------------- advisory readout
def test_advisory_readiness_is_pass_over_counted():
    env, _ = rrg.build(spec([item("a"),
                             item("x", blocking=False, status="pass"),
                             item("y", blocking=False, status="fail"),
                             item("z", blocking=False, status="pass")]))
    assert env["counts"]["advisory_pass"] == 2
    assert env["counts"]["advisory_counted"] == 3
    assert env["advisory_readiness_pct"] == pytest.approx(66.7, abs=0.05)


def test_readiness_is_zero_with_no_advisory_items():
    env, _ = rrg.build(spec([item("a")]))
    assert env["counts"]["advisory_counted"] == 0
    assert env["advisory_readiness_pct"] == 0.0


def test_readiness_never_changes_the_verdict():
    """Trend only: a 0% advisory readiness still gates GO."""
    env, _ = rrg.build(spec([item("a"),
                             item("x", blocking=False, status="fail"),
                             item("y", blocking=False, status="fail")]))
    assert env["advisory_readiness_pct"] == 0.0
    assert env["verdict"] == "go"


def test_readiness_is_labelled_trend_only_in_the_sheet():
    env, _ = rrg.build(rrg.BUILTIN)
    doc = rrg.render(env)
    assert "trend only" in doc
    assert "never gates" in doc


# ----------------------------------------------------------- input laws
def test_wrong_schema_is_fatal():
    with pytest.raises(rrg.Fail) as exc:
        rrg.build({"schema": "nope", "gates": []})
    assert exc.value.kind == "bad-schema"


def test_missing_schema_is_fatal():
    with pytest.raises(rrg.Fail):
        rrg.build({"gates": []})


def test_non_object_spec_is_fatal():
    with pytest.raises(rrg.Fail) as exc:
        rrg.build([1, 2, 3])
    assert exc.value.kind == "not-object"


def test_gates_must_be_a_list():
    with pytest.raises(rrg.Fail) as exc:
        rrg.build({"schema": rrg.SCHEMA, "gates": {}})
    assert exc.value.kind == "bad-gates"


def test_empty_gate_list_is_fatal():
    with pytest.raises(rrg.Fail):
        rrg.build({"schema": rrg.SCHEMA, "gates": []})


def test_gate_with_no_items_is_a_violation_not_fatal():
    env, viols = rrg.build({"schema": rrg.SCHEMA,
                            "gates": [{"id": "g", "name": "G", "items": []},
                                      {"id": "h", "name": "H",
                                       "items": [item("a")]}]})
    assert [v["kind"] for v in viols] == ["bad-gate"]
    assert env["counts"]["items"] == 1


def test_no_valid_items_at_all_is_fatal():
    with pytest.raises(rrg.Fail) as exc:
        rrg.build({"schema": rrg.SCHEMA,
                   "gates": [{"id": "g", "name": "G", "items": []}]})
    assert exc.value.kind == "empty-input"


@pytest.mark.parametrize("bad", ["not-an-object", 42, None, []])
def test_non_object_item_is_a_violation(bad):
    env, viols = rrg.build(spec([bad, item("ok")]))
    assert [v["kind"] for v in viols] == ["bad-item"]
    assert env["counts"]["items"] == 1


def test_missing_item_id_is_a_violation():
    env, viols = rrg.build(spec([{"label": "L", "blocking": True,
                                  "status": "pass"}, item("ok")]))
    assert [v["kind"] for v in viols] == ["bad-id"]


def test_duplicate_item_id_is_a_violation():
    env, viols = rrg.build(spec([item("a"), item("a")]))
    assert [v["kind"] for v in viols] == ["duplicate-id"]


def test_duplicate_id_across_gates_is_still_a_violation():
    s = {"schema": rrg.SCHEMA, "gates": [
        {"id": "g1", "name": "G1", "items": [item("a")]},
        {"id": "g2", "name": "G2", "items": [item("a")]}]}
    env, viols = rrg.build(s)
    assert [v["kind"] for v in viols] == ["duplicate-id"]


@pytest.mark.parametrize("field", ["label", "blocking", "status"])
def test_missing_required_item_field_is_a_violation(field):
    d = item("a")
    del d[field]
    _, viols = rrg.build(spec([d, item("ok")]))
    assert [v["kind"] for v in viols] == ["bad-" + field]


@pytest.mark.parametrize("status", ["PASS", "passed", "", 5, None, "ok"])
def test_unknown_status_is_a_violation_and_falls_back_to_pending(status):
    env, viols = rrg.build(spec([item("a", status=status)]))
    assert [v["kind"] for v in viols] == ["bad-status"]
    assert env["gates"][0]["items"][0]["status"] == "pending"


@pytest.mark.parametrize("blocking", ["yes", 1, 0, None])
def test_non_bool_blocking_is_a_violation(blocking):
    """A non-bool `blocking` is coerced to False (advisory), so the census
    may ALSO legitimately report no-blocking-items. The pin asserts
    membership, not an exact violation list."""
    env, viols = rrg.build(spec([item("a", blocking=blocking)]))
    kinds = [v["kind"] for v in viols]
    assert "bad-blocking" in kinds
    assert set(kinds) <= {"bad-blocking", "no-blocking-items"}
    assert env["gates"][0]["items"][0]["blocking"] is False


def test_non_bool_blocking_alongside_a_valid_blocking_item_reports_only_itself():
    _, viols = rrg.build(spec([item("a", blocking="yes"), item("ok")]))
    assert [v["kind"] for v in viols] == ["bad-blocking"]


def test_bad_status_still_renders_and_gates_as_pending():
    env, _ = rrg.build(spec([item("a", status="bogus")]))
    assert env["verdict"] == "no-go"


def test_blank_title_falls_back_to_default():
    for t in ("", "   ", 5, None):
        env, viols = rrg.build(spec([item("a")], title=t))
        assert env["title"] == rrg.DEFAULT_TITLE
        assert "bad-title" in [v["kind"] for v in viols]


def test_title_is_used_when_given():
    env, _ = rrg.build(spec([item("a")], title="My gate"))
    assert env["title"] == "My gate"


def test_bad_as_of_is_a_violation():
    env, viols = rrg.build(spec([item("a")], as_of="21/12/2026"))
    assert [v["kind"] for v in viols] == ["bad-as-of"]


def test_impossible_as_of_date_is_a_violation():
    _, viols = rrg.build(spec([item("a")], as_of="2026-02-30"))
    assert [v["kind"] for v in viols] == ["bad-as-of"]


def test_bad_release_is_a_violation():
    _, viols = rrg.build(spec([item("a")], release=5))
    assert [v["kind"] for v in viols] == ["bad-release"]


def test_violations_are_deterministically_sorted():
    _, viols = rrg.build(spec([
        item("z", status="bogus"),
        item("a", blocking="yes"),
        item("m", status="bogus"),
    ]))
    keys = [(v["kind"], v["where"]) for v in viols]
    assert keys == sorted(keys)


def test_a_violation_never_suppresses_the_render():
    env, viols = rrg.build(spec([item("a"), item("b", status="bogus")]))
    assert viols
    assert "<table" in rrg.render(env)


def test_missing_evidence_is_rendered_as_a_word():
    env, _ = rrg.build(spec([item("a")]))
    assert "no evidence" in rrg.render(env)


def test_bad_evidence_type_is_a_violation():
    _, viols = rrg.build(spec([item("a", evidence=5)]))
    assert [v["kind"] for v in viols] == ["bad-evidence"]


# ------------------------------------------------------------ HTML laws
@pytest.fixture()
def doc():
    env, _ = rrg.build(rrg.BUILTIN)
    return rrg.render(env)


def test_zero_cdn_law(doc):
    for token in ("<link", "src=", "@import", "<script",
                  "http://", "https://", "xmlns"):
        assert token not in doc, f"forbidden token {token!r} present"


def test_document_is_a_complete_single_file_html(doc):
    assert doc.startswith("<!doctype html>")
    assert '<html lang="en">' in doc
    assert '<meta charset="utf-8">' in doc
    assert doc.rstrip().endswith("</html>")


def test_print_stylesheet_is_present(doc):
    assert "@media print" in doc
    # The print block must invert the SURFACES to white...
    assert "background:#fff" in doc.split("@media print", 1)[1]
    # ...and, because the screen inks are unreadable on white, must also
    # carry its own ink set rather than inheriting the dark palette.
    assert "print-color-adjust" not in doc, (
        "forcing the screen colours through print is what broke contrast")


def test_verdict_word_is_rendered(doc):
    env, _ = rrg.build(rrg.BUILTIN)
    assert env["verdict_word"] in doc


def test_every_item_prints_its_status_as_a_word(doc):
    env, _ = rrg.build(rrg.BUILTIN)
    for g in env["gates"]:
        for it in g["items"]:
            assert rrg.STATUS_WORD[it["status"]] in doc


def test_every_item_prints_its_class(doc):
    assert "BLOCKING" in doc
    assert "advisory" in doc


def test_one_table_per_gate(doc):
    env, _ = rrg.build(rrg.BUILTIN)
    assert doc.count("<table>") == len(env["gates"])
    assert doc.count("<caption>") == len(env["gates"])


def test_every_gate_caption_names_the_gate(doc):
    env, _ = rrg.build(rrg.BUILTIN)
    for g in env["gates"]:
        assert g["name"] in doc


def test_table_headers_are_scoped(doc):
    assert 'scope="col"' in doc
    assert 'scope="row"' in doc


def test_row_count_matches_item_count(doc):
    env, _ = rrg.build(rrg.BUILTIN)
    # each item contributes exactly one <th scope="row"> criterion cell
    assert doc.count('<th scope="row">') == env["counts"]["items"]


def test_valid_waiver_is_disclosed_with_its_three_fields():
    env, _ = rrg.build(rrg.BUILTIN)
    doc = rrg.render(env)
    assert "Waiver signed by" in doc
    assert "R. Okafor" in doc
    assert "mitigation:" in doc
    assert "2027-01-09" in doc


def test_invalid_waiver_is_disclosed_as_invalid():
    env, _ = rrg.build(spec([item("a", status="fail",
                                  waiver={"owner": "O"})]))
    doc = rrg.render(env)
    assert "Waiver present but INVALID" in doc


def test_labels_are_html_escaped():
    env, _ = rrg.build(spec([item("a", label='<b>&"x"')]))
    doc = rrg.render(env)
    assert "&lt;b&gt;&amp;&quot;x&quot;" in doc
    assert '<b>&"x"' not in doc


def test_waiver_fields_are_html_escaped():
    env, _ = rrg.build(spec([item("a", status="fail", waiver={
        "owner": "<script>", "mitigation": "M", "expires": "2026-12-30"})]))
    doc = rrg.render(env)
    assert "<script>" not in doc
    assert "&lt;script&gt;" in doc


def test_violation_block_is_rendered_when_violations_exist():
    env, _ = rrg.build(spec([item("a"), item("b", status="bogus")]))
    doc = rrg.render(env)
    assert "input violation(s) disclosed" in doc
    assert "bad-status" in doc


def test_no_violation_block_when_clean(doc):
    assert "input violation(s) disclosed" not in doc


def test_footer_states_the_decision_rule(doc):
    assert "rollback path is untested" in doc
    assert "never stop a release" in doc


# ------------------------------------------------------ envelope + pairs
def test_envelope_schema_is_the_declared_constant():
    env, _ = rrg.build(rrg.BUILTIN)
    assert env["schema"] == "l3-portfolio/release-readiness-gate/v1"


def test_envelope_carries_verdict_word_and_reason():
    env, _ = rrg.build(rrg.BUILTIN)
    assert env["verdict_word"] == rrg.VERDICT_WORD[env["verdict"]]
    assert env["verdict_reason"]


def test_builtin_census_verdict_is_conditional_go():
    env, viols = rrg.build(rrg.BUILTIN)
    assert viols == []
    assert env["verdict"] == "conditional-go"
    assert env["counts"]["gates"] == 4
    assert env["counts"]["items"] == 13
    assert env["counts"]["blocking_waived"] == 1
    assert env["counts"]["blocking_bare"] == 0


def test_builtin_has_a_declared_rollback_item():
    env, _ = rrg.build(rrg.BUILTIN)
    rb = [i for g in env["gates"] for i in g["items"] if i["rollback"]]
    assert len(rb) == 1 and rb[0]["status"] == "pass"


def test_counts_are_internally_consistent():
    env, _ = rrg.build(rrg.BUILTIN)
    c = env["counts"]
    assert c["items"] == c["blocking"] + c["advisory"]
    assert c["blocking_counted"] + sum(
        1 for g in env["gates"] for i in g["items"]
        if i["blocking"] and i["status"] == "na") == c["blocking"]
    assert c["blocking_pass"] + c["blocking_waived"] + c["blocking_bare"] \
        == c["blocking_counted"]


def test_every_status_word_pair_clears_wcag_aa():
    for pairs in (rrg.STATUS_WORD_PAIRS, rrg.VERDICT_WORD_PAIRS,
                  rrg.TEXT_PAIRS):
        for ink, surface in pairs:
            assert rrg.contrast_ratio(ink, surface) >= 4.5, (ink, surface)


def test_every_print_pair_clears_wcag_aa():
    """@media print inverts the surfaces to white, so the dark-theme inks
    are NOT what the printer lays down. The print ink set is measured
    against #ffffff and every pair must clear 4.5:1 on its own."""
    assert rrg.PRINT_PAIRS
    for ink, surface in rrg.PRINT_PAIRS:
        assert surface == rrg.C_PRINT_BG
        assert rrg.contrast_ratio(ink, surface) >= 4.5, (ink, surface)


def test_print_pairs_cover_every_ink_the_print_media_uses():
    inks = {ink for ink, _ in rrg.PRINT_PAIRS}
    expected = (set(rrg.PRINT_STATUS_INK.values())
                | set(rrg.PRINT_VERDICT_INK.values())
                | set(rrg.PRINT_CLASS_INK.values())
                | {rrg.PRINT_WAIVER_INK, rrg.C_PRINT_TEXT})
    assert inks == expected


def test_dark_theme_inks_would_fail_on_white_so_print_needs_its_own_set():
    """Regression guard for the defect this replaces: the screen palette
    is unreadable once the print media swaps the surface to white, so a
    print sheet that reused it would ship sub-4.5:1 text."""
    worst = min(rrg.contrast_ratio(ink, rrg.C_PRINT_BG)
                for ink, _ in rrg.STATUS_WORD_PAIRS)
    assert worst < 4.5
    assert min(rrg.contrast_ratio(ink, rrg.C_PRINT_BG)
               for ink, _ in rrg.PRINT_PAIRS) >= 4.5


def test_status_colour_is_a_class_not_an_inline_style():
    """An inline `style="color:..."` outranks the @media print block, so
    status colour MUST come from a class the print block can override."""
    html = rrg.render(rrg.build(rrg.BUILTIN)[0])
    assert 'style="color:' not in html
    for status in rrg.STATUSES:
        assert 'rrg-s-%s' % status in html


def test_status_class_prints_its_print_ink():
    """Each status class must name its print ink in the print block, and
    that ink must be the measured print ink for that status."""
    html = rrg.render(rrg.build(rrg.BUILTIN)[0])
    print_block = html.split("@media print", 1)[1]
    for status in rrg.STATUSES:
        assert ".rrg-s-%s{color:%s}" % (status,
                                         rrg.PRINT_STATUS_INK[status]) \
            in print_block, status


def _print_block_inks(html):
    """Every colour literal the @media print block can actually apply."""
    block = html.split("@media print", 1)[1]
    return {m.lower() for m in re.findall(r"#[0-9a-fA-F]{6}", block)}


def test_every_ink_the_print_block_can_apply_is_measured():
    """The print block may only apply inks that PRINT_PAIRS measures on
    white. This is the pin that catches a print rule added without a
    contrast measurement — two such inks shipped before it existed
    (a muted table header at 2.537:1, and the whole dark palette at
    1.669-2.691:1)."""
    html = rrg.render(rrg.build(rrg.BUILTIN)[0])
    measured = {ink.lower() for ink, _ in rrg.PRINT_PAIRS}
    measured |= {"#ffffff"}  # the print surfaces themselves
    unmeasured = _print_block_inks(html) - measured
    assert not unmeasured, ("print inks with no contrast measurement",
                            sorted(unmeasured))


def test_print_block_applies_no_dark_theme_ink():
    """No screen ink may survive into the print block: on white they are
    all sub-4.5:1, so reusing one silently ships unreadable print text."""
    html = rrg.render(rrg.build(rrg.BUILTIN)[0])
    dark = {c.lower() for c in (rrg.C_TEXT, rrg.C_MUTED, rrg.C_PASS,
                                rrg.C_WARN, rrg.C_AMBER, rrg.C_VIOLET)}
    leaked = _print_block_inks(html) & dark
    assert not leaked, ("dark-theme inks leaked into @media print",
                        sorted(leaked))


def test_status_word_pairs_cover_every_status():
    inks = {ink for ink, _ in rrg.STATUS_WORD_PAIRS}
    assert inks == set(rrg.STATUS_INK.values())


def test_verdict_word_pairs_cover_every_verdict():
    inks = {ink for ink, _ in rrg.VERDICT_WORD_PAIRS}
    assert inks == set(rrg.VERDICT_INK.values())


def test_contrast_ratio_known_values():
    assert rrg.contrast_ratio("#000000", "#ffffff") == pytest.approx(21.0)
    assert rrg.contrast_ratio("#ffffff", "#ffffff") == pytest.approx(1.0)


def test_rel_luminance_bounds():
    assert rrg.rel_luminance("#000000") == pytest.approx(0.0)
    assert rrg.rel_luminance("#ffffff") == pytest.approx(1.0)


# ------------------------------------------------------------------- CLI
def test_cli_renders_clean_with_rc_0():
    proc = run([str(EXAMPLE)])
    assert proc.returncode == 0
    assert proc.stdout.startswith("<!doctype html>")


def test_cli_rc_2_on_violations(tmp_path):
    p = write_json(tmp_path, spec([item("a"), item("b", status="bogus")]))
    proc = run([str(p)])
    assert proc.returncode == 2
    assert "bad-status" in proc.stderr


def test_cli_still_renders_when_violations_present(tmp_path):
    p = write_json(tmp_path, spec([item("a"), item("b", status="bogus")]))
    proc = run([str(p)])
    assert proc.returncode == 2
    assert "<table>" in proc.stdout


def test_cli_rc_1_on_missing_file(tmp_path):
    proc = run([str(tmp_path / "nope.json")])
    assert proc.returncode == 1 and "not a file" in proc.stderr


def test_cli_rc_1_on_invalid_json(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("{not json", encoding="utf-8")
    proc = run([str(p)])
    assert proc.returncode == 1 and "invalid JSON" in proc.stderr


def test_cli_rc_1_on_fatal_spec(tmp_path):
    p = write_json(tmp_path, {"schema": "wrong", "gates": []})
    proc = run([str(p)])
    assert proc.returncode == 1 and "bad-schema" in proc.stderr


def test_cli_rc_2_on_unknown_flag():
    assert run([str(EXAMPLE), "--nope"]).returncode == 2


def test_cli_rc_2_on_out_without_path():
    assert run([str(EXAMPLE), "--out"]).returncode == 2


def test_cli_rc_2_on_title_without_value():
    assert run([str(EXAMPLE), "--title"]).returncode == 2


def test_cli_rc_2_on_two_spec_paths(tmp_path):
    a = write_json(tmp_path, spec([item("a")]), "a.json")
    b = write_json(tmp_path, spec([item("b")]), "b.json")
    assert run([str(a), str(b)]).returncode == 2


def test_cli_json_envelope_shape():
    proc = run([str(EXAMPLE), "--json"])
    assert proc.returncode == 0
    env = json.loads(proc.stdout)
    assert env["verdict"] == "conditional-go"
    assert env["counts"]["items"] == 13
    assert env["violations"] == []
    assert set(env["gates"][0]["items"][0]) == {
        "id", "label", "blocking", "status", "evidence", "rollback",
        "waiver", "waiver_valid", "gate"}


def test_cli_json_input_field_is_the_basename_only(tmp_path):
    copied = tmp_path / "moved.json"
    copied.write_bytes(EXAMPLE.read_bytes())
    env = json.loads(run([str(copied), "--json"]).stdout)
    assert env["input"] == "moved.json"
    assert "/" not in env["input"]


def test_cli_without_input_uses_the_builtin_census():
    proc = run([])
    assert proc.returncode == 0
    assert "CONDITIONAL GO" in proc.stdout


def test_cli_is_byte_identical_regardless_of_input_location(tmp_path):
    copied = tmp_path / "moved.json"
    copied.write_bytes(EXAMPLE.read_bytes())
    a, b = tmp_path / "a.html", tmp_path / "b.html"
    run([str(EXAMPLE), "--out", str(a)])
    run([str(copied), "--out", str(b)])
    assert a.read_bytes() == b.read_bytes()


def test_cli_is_deterministic_across_runs(tmp_path):
    out = tmp_path / "d.html"
    run([str(EXAMPLE), "--out", str(out)])
    first = out.read_bytes()
    run([str(EXAMPLE), "--out", str(out)])
    assert out.read_bytes() == first


def test_cli_out_creates_parent_directories(tmp_path):
    out = tmp_path / "deep" / "n" / "p.html"
    assert run([str(EXAMPLE), "--out", str(out)]).returncode == 0
    assert out.is_file()


def test_cli_title_override(tmp_path):
    out = tmp_path / "t.html"
    run([str(EXAMPLE), "--title", "Custom & title", "--out", str(out)])
    assert "Custom &amp; title" in out.read_text()


def test_render_never_leaks_the_input_path(tmp_path):
    copied = tmp_path / "moved.json"
    copied.write_bytes(EXAMPLE.read_bytes())
    doc = run([str(copied)]).stdout
    assert str(tmp_path) not in doc and "/home/" not in doc


def test_render_never_reads_the_clock():
    """Two renders separated in time must be byte-identical."""
    import time
    env, _ = rrg.build(rrg.BUILTIN)
    a = rrg.render(env)
    time.sleep(0.01)
    assert rrg.render(env) == a
