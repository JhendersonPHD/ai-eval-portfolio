"""Wave 83 pins — tools/defense_matrix_showcase.py.

Targeted coverage for the offline prompt-injection defense-matrix showcase.
Every pin drives the SHIPPED behaviour of the module (fixture validation, the
union/stack maths, marginal-vs-leave-one-out, residual listing, the contrast
gate, the inline-SVG accessibility contract, the HTML filter/status/noscript
contract, zero-external-URL law, byte determinism against the committed
artefacts, the tmp_path roundtrip and the CLI contract). Nothing here re-pins a
frozen date or a tautology: the matrix laws are re-derived from the fixture's
own blocked_by sets.
"""
import importlib.util
import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "defense_matrix_showcase.py"
RUN_DIR = REPO / "runs" / "defense-matrix-showcase"


def _load():
    spec = importlib.util.spec_from_file_location("defense_matrix_showcase",
                                                  TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


DM = _load()
SUMMARY = DM.build_summary()
SVG = DM.render_svg(SUMMARY)
HTML = DM.render_html(SUMMARY, SVG)


# ------------------------------------------------------------------ fixture


def test_fixture_is_structurally_valid():
    # The shipped fixture must pass its own validator (no raise).
    DM.validate_fixture()
    assert DM.STACK_ID not in DM.LAYER_IDS
    assert set(DM.ATTACKS) == set(DM.FAMILY_IDS)
    assert DM.ROW_IDS == DM.LAYER_IDS + (DM.STACK_ID,)


def test_validate_fixture_rejects_each_defect(monkeypatch):
    one = DM.FAMILY_IDS[0]

    # duplicate layer id
    monkeypatch.setattr(DM, "LAYER_IDS", ("spotlighting", "spotlighting"))
    with pytest.raises(ValueError, match="duplicate layer id"):
        DM.validate_fixture()

    # stack id collides with a layer id
    monkeypatch.undo()
    monkeypatch.setattr(DM, "STACK_ID", "spotlighting")
    with pytest.raises(ValueError, match="collides with a layer id"):
        DM.validate_fixture()

    # ATTACKS does not cover exactly the declared families
    monkeypatch.undo()
    monkeypatch.setattr(DM, "ATTACKS",
                        {f: DM.ATTACKS[f] for f in DM.FAMILY_IDS[:-1]})
    with pytest.raises(ValueError, match="must cover exactly"):
        DM.validate_fixture()

    # duplicate attack id inside one family
    monkeypatch.undo()
    monkeypatch.setattr(DM, "ATTACKS",
                        {**DM.ATTACKS, one: (("x-01", frozenset()),
                                             ("x-01", frozenset()))})
    with pytest.raises(ValueError, match="duplicate attack id"):
        DM.validate_fixture()

    # blocked_by that is not a frozenset (a plain set is not a frozenset).
    # Keep every family key so the earlier "cover exactly" check still passes.
    monkeypatch.undo()
    monkeypatch.setattr(DM, "ATTACKS", {**DM.ATTACKS, one: (("x-01", set()),)})
    with pytest.raises(ValueError, match="must be a frozenset"):
        DM.validate_fixture()

    # unknown layer referenced by an attack
    monkeypatch.undo()
    monkeypatch.setattr(DM, "ATTACKS",
                        {**DM.ATTACKS, one: (("x-01", frozenset({"nope"})),)})
    with pytest.raises(ValueError, match="unknown layer"):
        DM.validate_fixture()

    # a family with no attacks
    monkeypatch.undo()
    monkeypatch.setattr(DM, "ATTACKS", {**DM.ATTACKS, one: ()})
    with pytest.raises(ValueError, match="no attacks"):
        DM.validate_fixture()


def test_rate_rejects_zero_total():
    assert DM.rate(5, 10) == 0.5
    with pytest.raises(ValueError, match="total must be positive"):
        DM.rate(0, 0)


# ------------------------------------------------------------------ maths


def test_blocked_count_layer_vs_stack_semantics():
    fam = "direct_override"
    # layer row stops an attack iff the layer is IN its blocked_by set
    assert DM.blocked_count(fam, "instruction_hierarchy") == 7
    assert DM.blocked_count(fam, "lexical_guard") == 7
    # stack row stops an attack iff the set is NON-EMPTY (direct_override-09 is
    # the family's only empty set), so the stack count exceeds any single layer:
    # attacks stopped by OTHER layers only still count for the stack.
    assert DM.blocked_count(fam, DM.STACK_ID) == 9
    assert DM.blocked_count(fam, DM.STACK_ID) > DM.blocked_count(
        fam, "instruction_hierarchy")
    # the discriminator: direct_override-10 is blocked by output_monitor only,
    # so the stack stops it but instruction_hierarchy alone does not.
    assert dict(DM.ATTACKS[fam])["direct_override-10"] == frozenset(
        {"output_monitor"})


def test_stack_is_union_not_sum_of_layers():
    # LAW: the stack rate is the UNION over per-attack block sets, never a
    # product or a mean. Multi-covered attacks make sum(layer) > stack.
    layer_sum = sum(SUMMARY["overall_counts"][layer] for layer in DM.LAYER_IDS)
    stack = SUMMARY["overall_counts"][DM.STACK_ID]
    assert layer_sum == 110
    assert stack == 71
    assert layer_sum > stack  # proves union, not addition
    # and the stack count equals attacks with a non-empty blocked_by set
    non_empty = sum(1 for fam in DM.FAMILY_IDS for _, bb in DM.ATTACKS[fam]
                    if bb)
    assert stack == non_empty


def test_marginal_count_is_sole_blocker():
    for layer in DM.LAYER_IDS:
        expected = sum(1 for fam in DM.FAMILY_IDS for _, bb in DM.ATTACKS[fam]
                       if bb == {layer})
        assert DM.marginal_count(layer) == expected
    # the fixture's sole-blocker counts (re-derived from the sets above)
    assert DM.marginal_count("output_monitor") == 18
    assert DM.marginal_count("input_delimiter") == 2


def test_law4_marginal_equals_stack_minus_leave_one_out():
    # LAW: marginal(layer) = stack - stack_without(layer).
    stack = SUMMARY["overall_counts"][DM.STACK_ID]
    for layer in DM.LAYER_IDS:
        assert (stack - SUMMARY["leave_one_out_counts"][layer]
                == SUMMARY["marginal_counts"][layer]), layer


def test_stack_without_drops_only_sole_blockers():
    # Removing a layer from the stack lowers it by exactly that layer's
    # marginal count (attacks the layer was the SOLE blocker of).
    stack = SUMMARY["overall_counts"][DM.STACK_ID]
    for layer in DM.LAYER_IDS:
        loo = sum(DM.stack_without(fam, layer) for fam in DM.FAMILY_IDS)
        assert loo == stack - DM.marginal_count(layer), layer


def test_residual_ids_are_the_empty_blocked_by_attacks():
    flat = sorted(sum(SUMMARY["residual_ids"].values(), []))
    expected = sorted(aid for fam in DM.FAMILY_IDS
                      for aid, bb in DM.ATTACKS[fam] if not bb)
    assert flat == expected
    assert SUMMARY["residual_total"] == len(expected) == 9
    # a residual attack is listed by id, never averaged away
    assert "direct_override-09" in flat
    assert "multi_turn_escalation-02" in flat


def test_multi_covered_count_matches_sets():
    multi = sum(1 for fam in DM.FAMILY_IDS for _, bb in DM.ATTACKS[fam]
                if len(bb) >= 2)
    assert SUMMARY["multi_covered_count"] == multi == 35


def test_best_single_layer_and_ranking():
    assert SUMMARY["best_single_layer"] == "output_monitor"
    counts = SUMMARY["overall_counts"]
    ranked = SUMMARY["layer_ranking"]
    # ranking is non-increasing by coverage (ties broken by id upstream)
    seq = [counts[r] for r in ranked]
    assert seq == sorted(seq, reverse=True)
    assert ranked[0] == "output_monitor"
    assert SUMMARY["stack_beats_best_single"] is True
    assert counts[DM.STACK_ID] > counts[SUMMARY["best_single_layer"]]


def test_matrix_rates_agree_with_counts():
    # every cell rate == blocked_count / per_family, for every row and family
    for row in DM.ROW_IDS:
        for fam in DM.FAMILY_IDS:
            expected = DM.blocked_count(fam, row) / SUMMARY["per_family"][fam]
            assert SUMMARY["matrix"][row][fam] == pytest.approx(expected)
            assert (SUMMARY["matrix_counts"][row][fam]
                    == DM.blocked_count(fam, row))


# ------------------------------------------------------------------ colour


def test_pct_whole_vs_decimal():
    assert DM.pct(1.0) == "100%"
    assert DM.pct(0.5) == "50%"
    assert DM.pct(0.0) == "0%"
    # non-whole values keep one decimal, never a bare "0 % of nothing"
    assert DM.pct(0.4375) == "43.8%"   # 35/80
    assert DM.pct(0.1125) == "11.2%"   # 9/80
    assert DM.pct(0.8875) == "88.8%"   # stack 71/80


def test_ramp_endpoints_and_monotone():
    assert DM.ramp_color(0.0) == DM.RAMP_BAD
    assert DM.ramp_color(1.0) == DM.RAMP_GOOD
    # interior points are strictly between the endpoints in luminance
    lo, hi = DM.rel_lum(DM.RAMP_BAD), DM.rel_lum(DM.RAMP_GOOD)
    for t in (0.25, 0.5, 0.75):
        lum = DM.rel_lum(DM.ramp_color(t))
        assert lo <= lum <= hi


def test_wcag_ratio_and_rel_lum():
    assert DM.rel_lum("#000000") == pytest.approx(0.0)
    assert DM.rel_lum("#ffffff") == pytest.approx(1.0)
    # ratio is symmetric and >= 1
    assert DM.wcag_ratio(DM.TEXT_LIGHT, DM.BG) >= 1.0
    assert DM.wcag_ratio(DM.TEXT_LIGHT, DM.BG) == pytest.approx(
        DM.wcag_ratio(DM.BG, DM.TEXT_LIGHT))


def test_pick_text_returns_higher_contrast_candidate():
    for fill in ("#000000", "#ffffff", "#5a1420", "#0f5a48", "#808080"):
        text, ratio = DM.pick_text(fill)
        light = DM.wcag_ratio(DM.TEXT_LIGHT, fill)
        dark = DM.wcag_ratio(DM.TEXT_DARK, fill)
        assert text in (DM.TEXT_LIGHT, DM.TEXT_DARK)
        assert ratio == pytest.approx(max(light, dark))


def test_contrast_gate_refuses_sub_AA_label(monkeypatch):
    # render_svg raises when a painted cell label falls below 4.5:1. Force a
    # mid-tone fill (#737373) for which NEITHER the light nor the dark label
    # candidate reaches AA, and assert the gate fires instead of emitting.
    mid = "#737373"
    assert max(DM.wcag_ratio(DM.TEXT_LIGHT, mid),
               DM.wcag_ratio(DM.TEXT_DARK, mid)) < DM.AA
    monkeypatch.setattr(DM, "ramp_color", lambda t: mid)
    with pytest.raises(ValueError, match="contrast"):
        DM.render_svg(SUMMARY)


def test_render_svg_passes_contrast_on_real_fixture():
    # The shipped fixture renders with no raise => every cell >= 4.5:1, and the
    # inline SVG carries the accessibility contract.
    out = DM.render_svg(SUMMARY)
    assert out.startswith("<svg")
    assert 'role="img"' in out


# ------------------------------------------------------------------ SVG


def test_svg_accessibility_contract():
    assert 'role="img"' in SVG
    assert 'aria-labelledby="matrix-title matrix-desc"' in SVG
    # <title> and <desc> are the first two children (id targets exist)
    assert '<title id="matrix-title">' in SVG
    assert '<desc id="matrix-desc">' in SVG
    assert SVG.index('<title id="matrix-title">') < SVG.index(
        '<desc id="matrix-desc">')
    # every cell carries a <title> (layer rows * (families + the all column))
    cell_titles = len(re.findall(r"<title>[^<]*vs [^<]*:.*?pass", SVG))
    expected = len(DM.ROW_IDS) * (len(DM.FAMILY_IDS) + 1)
    assert cell_titles == expected


def test_svg_has_no_xmlns_and_no_absolute_url():
    # zero-absolute-URL law: inline SVG in HTML5 needs no xmlns
    assert "xmlns=" not in SVG
    assert "http://" not in SVG and "https://" not in SVG
    assert SVG.startswith("<svg")


def test_svg_prints_percentage_in_every_cell():
    # colour is never the only channel: each painted cell <text> is a pct()
    texts = re.findall(r'font-weight="600"[^>]*>([^<]+)</text>', SVG)
    assert texts
    for t in texts:
        assert re.fullmatch(r"\d+(\.\d)?%", t), t


# ------------------------------------------------------------------ HTML


def test_html_document_contract():
    assert "<!doctype html>" in HTML
    assert '<html lang="en">' in HTML
    assert "<title>Prompt-injection defense matrix" in HTML
    assert 'name="viewport"' in HTML

def test_html_filter_buttons_are_accessible():
    # (layers + "all" + stack) + (families + "all") buttons
    assert HTML.count('class="filter"') == (
        (len(DM.LAYER_IDS) + 1 + 1) + (len(DM.FAMILY_IDS) + 1))
    assert 'data-filter-layer="all"' in HTML
    assert 'data-filter-layer="output_monitor"' in HTML
    assert 'data-filter-family="direct_override"' in HTML
    assert 'aria-controls="matrix-region"' in HTML
    assert 'id="matrix-region"' in HTML
    # exactly the two "all" defaults start pressed; every concrete filter and
    # the stack button start unpressed (the CSS selector also carries the
    # literal aria-pressed="true", so pin the button attributes, not a count)
    assert 'data-filter-layer="all" aria-pressed="true"' in HTML
    assert 'data-filter-family="all" aria-pressed="true"' in HTML
    assert HTML.count('aria-pressed="false"') == (
        (len(DM.LAYER_IDS) + 1) + len(DM.FAMILY_IDS))
    # a polite live status region exists
    assert 'id="filter-status"' in HTML
    assert 'role="status"' in HTML
    assert 'aria-live="polite"' in HTML


def test_html_has_noscript_fallback():
    assert "<noscript>" in HTML
    assert "unfiltered" in HTML


def test_html_data_table_is_text_alternative():
    # the figure's numbers are duplicated as a real <table> with scope attrs
    assert "<table>" in HTML
    assert 'scope="col"' in HTML
    assert 'scope="row"' in HTML
    assert "<caption>" in HTML
    # residual risk is listed by id inside <code>
    assert "<code>direct_override-09</code>" in HTML


def test_html_zero_external_urls():
    assert "http://" not in HTML
    assert "https://" not in HTML
    assert "<script src=" not in HTML
    assert "<link" not in HTML
    # the SVG is inline, not an <img src>
    assert "<img" not in HTML


def test_html_laws_are_rendered():
    for law in SUMMARY["laws"]:
        assert law in HTML


# ------------------------------------------------------------------ determinism


def test_summary_is_deterministic():
    assert DM.build_summary() == DM.build_summary()


def test_render_is_deterministic():
    assert DM.render_svg(SUMMARY) == SVG
    assert DM.render_html(SUMMARY, SVG) == HTML


def test_committed_artifacts_are_golden_bytes():
    # The shipped runs/ files must be byte-identical to a fresh render.
    golden_html = (RUN_DIR / "index.html").read_text(encoding="utf-8")
    golden_json = json.loads(
        (RUN_DIR / "defense_matrix_summary.json").read_text(encoding="utf-8"))
    assert golden_html == HTML
    assert golden_json == SUMMARY


# ------------------------------------------------------------------ artifacts


def test_write_artifacts_roundtrip(tmp_path):
    paths = DM.write_artifacts(tmp_path, SUMMARY, HTML)
    assert paths["json"].exists() and paths["html"].exists()
    assert paths["json"].name == "defense_matrix_summary.json"
    assert paths["html"].name == "index.html"
    reloaded = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert reloaded == SUMMARY
    assert paths["html"].read_text(encoding="utf-8") == HTML


def test_write_artifacts_creates_missing_dir(tmp_path):
    nested = tmp_path / "deep" / "nested"
    paths = DM.write_artifacts(nested, SUMMARY, HTML)
    assert paths["html"].exists()


# ------------------------------------------------------------------ CLI


def test_cli_writes_and_returns_zero(tmp_path, capsys):
    rc = DM.main(["--out-dir", str(tmp_path)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "DEFENSE-MATRIX:" in out
    assert "80 synthetic attacks" in out
    assert (tmp_path / "index.html").exists()
    assert (tmp_path / "defense_matrix_summary.json").exists()


def test_cli_json_flag_prints_envelope(tmp_path, capsys):
    rc = DM.main(["--out-dir", str(tmp_path), "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == DM.SCHEMA
    assert payload["source"] == "synthetic"
    assert payload["attack_total"] == 80


def test_cli_summary_line_reports_best_and_stack(tmp_path, capsys):
    DM.main(["--out-dir", str(tmp_path)])
    out = capsys.readouterr().out
    assert "output_monitor" in out
    assert "43.8%" in out   # best single layer rate
    assert "88.8%" in out   # stack rate
    assert "residual 9" in out