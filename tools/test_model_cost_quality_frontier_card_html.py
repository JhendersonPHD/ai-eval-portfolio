#!/usr/bin/env python3
"""Pinned suite for model_cost_quality_frontier_card_html.py (wave 128)."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model_cost_quality_frontier_card_html as M  # noqa: E402

TOOL = (Path(__file__).resolve().parent
        / "model_cost_quality_frontier_card_html.py")
FIXTURE = (Path(__file__).resolve().parent
           / "model_cost_quality_frontier_card_example.csv")
ART = (M.REPO / "runs" / "model-cost-quality-frontier-card"
       / "frontier_card.html")

HDR = "model,cost_usd_per_1k,accuracy_pct"


def csv_of(*rows: str) -> str:
    return HDR + "\n" + "".join(r + "\n" for r in rows)


def run_cli(*args):
    return subprocess.run([sys.executable, str(TOOL), *map(str, args)],
                          capture_output=True, text=True)


def env_of(text: str, floor: str = "0") -> dict:
    return M.analyse(M.parse_csv(text), Decimal(floor))


# ------------------------------------------------------------ money is exact
def test_money_is_decimal_never_float():
    """0.1 + 0.2 in float is 0.30000000000000004; Decimal must not drift."""
    rows = M.parse_csv(csv_of("a,0.1,50", "b,0.2,60"))
    assert rows[0]["cost"] + rows[1]["cost"] == Decimal("0.3")
    assert str(rows[0]["cost"]) == "0.1"


def test_money_display_half_up():
    assert M.money(Decimal("0.005")) == "$0.01"
    assert M.money(Decimal("1.005")) == "$1.01"
    assert M.money(Decimal("0.004")) == "$0.00"


def test_pct_display_half_up():
    assert M.pct(Decimal("88.45")) == "88.5%"
    assert M.pct(Decimal("88.44")) == "88.4%"


def test_cost_parsed_exactly_not_via_float():
    rows = M.parse_csv(csv_of("a,0.30000000000000004,50"))
    assert rows[0]["cost"] == Decimal("0.30000000000000004")
    assert M.money(rows[0]["cost"]) == "$0.30"


# --------------------------------------------------------------- pareto
def test_dominates_requires_one_strict():
    a = {"cost": Decimal("1"), "accuracy": Decimal("90")}
    b = {"cost": Decimal("2"), "accuracy": Decimal("80")}
    c = {"cost": Decimal("1"), "accuracy": Decimal("90")}
    assert M.dominates(a, b)
    assert not M.dominates(b, a)
    assert not M.dominates(a, c)      # identical: neither dominates
    assert not M.dominates(c, a)


def test_identical_duplicates_both_sit_on_frontier():
    env = env_of(csv_of("a,1,90", "b,1,90"))
    assert env["n_frontier"] == 2
    assert all(m["on_frontier"] for m in env["models"])


def test_cheaper_and_better_dominates():
    env = env_of(csv_of("good,1,90", "bad,2,80"))
    assert env["n_frontier"] == 1
    assert next(m for m in env["models"] if m["model"] == "bad")["on_frontier"] is False


def test_cheaper_but_worse_is_not_dominated():
    """Pareto is two-sided: cheap-and-inaccurate stays on the frontier."""
    env = env_of(csv_of("cheap,1,60", "rich,2,90"))
    assert env["n_frontier"] == 2


def test_equal_accuracy_higher_cost_is_dominated():
    env = env_of(csv_of("a,0.40,84", "b,0.65,84"))
    assert next(m for m in env["models"] if m["model"] == "b")["on_frontier"] is False


# ------------------------------------------------------- the floor third class
def test_third_class_exists_and_is_the_divergence():
    """A frontier point can still be disqualified by the floor."""
    env = env_of(csv_of("cheap,0.05,62", "rich,1.20,88"), floor="85")
    classes = {m["model"]: m["class"] for m in env["models"]}
    assert classes["cheap"] == "below_floor"
    assert classes["rich"] == "frontier"


def test_below_floor_keeps_on_frontier_true():
    """The two axes of classification are independent and never conflated."""
    env = env_of(csv_of("cheap,0.05,62", "rich,1.20,88"), floor="85")
    cheap = next(m for m in env["models"] if m["model"] == "cheap")
    assert cheap["on_frontier"] is True and cheap["eligible"] is False


def test_frontier_count_is_floor_independent():
    """The LINE must not move when the floor moves."""
    text = csv_of("a,0.05,62", "b,0.40,84", "c,1.20,88")
    assert env_of(text, "0")["n_frontier"] == env_of(text, "99")["n_frontier"]


def test_filtering_first_would_change_the_frontier_line():
    """Why frontier-first matters: the eligible subset has a different one."""
    text = csv_of("a,0.05,62", "b,0.40,84", "c,1.20,88")
    full = env_of(text, "0")
    eligible_only = env_of(csv_of("b,0.40,84", "c,1.20,88"), "0")
    assert full["n_frontier"] == 3
    assert eligible_only["n_frontier"] == 2


def test_no_eligible_model_means_null_pick():
    env = env_of(csv_of("a,1,50"), floor="90")
    assert env["pick"] is None
    assert env["dearest_eligible"] is None
    assert env["savings_usd_per_1k"] is None
    assert env["n_eligible"] == 0


def test_below_floor_model_is_never_picked_however_cheap():
    env = env_of(csv_of("free,0,50", "rich,5,90"), floor="85")
    assert env["pick"]["model"] == "rich"


def test_pick_is_cheapest_eligible():
    env = env_of(csv_of("a,0.40,86", "b,0.10,88", "c,1.00,90"), floor="85")
    assert env["pick"]["model"] == "b"


def test_pick_tie_breaks_on_higher_accuracy():
    env = env_of(csv_of("a,0.50,86", "b,0.50,92"), floor="85")
    assert env["pick"]["model"] == "b"


def test_pick_tie_breaks_on_input_order_when_accuracy_equal():
    env = env_of(csv_of("a,0.50,86", "b,0.50,86"), floor="85")
    assert env["pick"]["model"] == "a"


def test_savings_is_dearest_minus_pick():
    env = env_of(csv_of("a,1.00,86", "b,3.00,90", "c,0.50,85"), floor="85")
    assert env["savings_usd_per_1k"] == "2.50"
    assert env["savings_display"] == "$2.50"


def test_savings_null_with_single_eligible():
    env = env_of(csv_of("a,1.00,90", "b,0.10,50"), floor="85")
    assert env["n_eligible"] == 1
    assert env["savings_usd_per_1k"] is None


def test_savings_never_zero_with_two_eligible():
    env = env_of(csv_of("a,1.00,90", "b,2.00,91"), floor="85")
    assert env["savings_usd_per_1k"] == "1.00"


def test_floor_is_inclusive():
    env = env_of(csv_of("a,1,85"), floor="85")
    assert env["n_eligible"] == 1


def test_floor_zero_admits_everything():
    env = env_of(csv_of("a,1,0"), floor="0")
    assert env["n_eligible"] == 1


def test_floor_100_admits_only_perfect():
    env = env_of(csv_of("a,1,99", "b,2,100"), floor="100")
    assert [m["model"] for m in env["models"] if m["eligible"]] == ["b"]


def test_class_counts_sum_to_models():
    env = M.analyse(M.parse_csv(FIXTURE.read_text()), Decimal("85"))
    assert sum(env["class_counts"].values()) == env["n_models"]


def test_class_vocabulary_is_closed():
    env = M.analyse(M.parse_csv(FIXTURE.read_text()), Decimal("85"))
    assert set(env["class_counts"]) == set(M.CLASSES)
    assert all(m["class"] in M.CLASSES for m in env["models"])


# -------------------------------------------------------------- csv laws
def test_all_violations_reported_with_row_numbers():
    with pytest.raises(M.InputError) as e:
        M.parse_csv(csv_of("a,1,50", "a,2,60", "b,x,70", ",3,80"))
    msg = str(e.value)
    assert "row 2" in msg and "row 3" in msg and "row 4" in msg
    assert "duplicate model" in msg and "not a plain" in msg
    assert "blank model" in msg


def test_violations_are_fatal_not_skipped():
    with pytest.raises(M.InputError):
        M.parse_csv(csv_of("a,1,50", "b,2,oops"))


def test_non_ascii_digits_rejected_before_decimal():
    """re's \\d would accept these and Decimal would then raise."""
    for bad in ("٣", "²", "1e3", "-1", "+1", "1_0", ""):
        with pytest.raises(M.InputError):
            M.parse_csv(csv_of(f"a,{bad},50"))


def test_accuracy_above_100_rejected():
    with pytest.raises(M.InputError) as e:
        M.parse_csv(csv_of("a,1,100.5"))
    assert "exceeds 100" in str(e.value)


def test_accuracy_exactly_100_allowed():
    assert M.parse_csv(csv_of("a,1,100"))[0]["accuracy"] == Decimal("100")


def test_zero_cost_is_legal_free_tier():
    env = env_of(csv_of("free,0,55"))
    assert env["models"][0]["cost_display"] == "$0.00"


def test_header_is_order_case_space_insensitive():
    rows = M.parse_csv("Accuracy_Pct , COST_USD_PER_1K,model\n50,1,a\n")
    assert rows[0]["model"] == "a" and rows[0]["accuracy"] == Decimal("50")


def test_missing_column_named():
    with pytest.raises(M.InputError) as e:
        M.parse_csv("model,cost_usd_per_1k\na,1\n")
    assert "accuracy_pct" in str(e.value)


def test_extra_column_rejected():
    with pytest.raises(M.InputError) as e:
        M.parse_csv("model,cost_usd_per_1k,accuracy_pct,note\na,1,50,x\n")
    assert "unexpected" in str(e.value)


def test_wrong_field_count_is_a_violation():
    with pytest.raises(M.InputError) as e:
        M.parse_csv(csv_of("a,1"))
    assert "expected 3 fields" in str(e.value)


def test_blank_lines_ignored():
    assert len(M.parse_csv(HDR + "\n\na,1,50\n\n")) == 1


def test_empty_input_is_an_error():
    with pytest.raises(M.InputError):
        M.parse_csv("")


def test_header_only_csv_is_valid():
    env = env_of(HDR + "\n")
    assert env["n_models"] == 0 and env["pick"] is None


def test_quoted_field_with_newline_parses_as_one_row():
    rows = M.parse_csv('model,cost_usd_per_1k,accuracy_pct\n"a\nb",1,50\n')
    assert len(rows) == 1 and rows[0]["model"] == "a\nb"


def test_bom_tolerated(tmp_path):
    f = tmp_path / "in.csv"
    f.write_bytes((csv_of("a,1,50")).encode("utf-8-sig"))
    assert run_cli(f, "--out", tmp_path / "o.html").returncode == 0


def test_fixture_interchanges_with_the_scatter_sibling():
    """Same header as csv_pareto_scatter_cost_example.csv by design."""
    sib = (Path(__file__).resolve().parent
           / "csv_pareto_scatter_cost_example.csv")
    assert set(M.parse_csv(sib.read_text())[0]) == {"model", "cost", "accuracy"}


# --------------------------------------------------------- frontier segments
def test_segments_sorted_by_ascending_cost():
    env = M.analyse(M.parse_csv(FIXTURE.read_text()), Decimal("85"))
    segs = env["frontier_segments"]
    assert [s["from"] for s in segs][0] == "free-tier"
    assert all(Decimal(s["d_cost"]) >= 0 for s in segs)


def test_segment_cost_per_accuracy_point():
    env = env_of(csv_of("a,1,80", "b,2,90"))
    s = env["frontier_segments"][0]
    assert s["d_cost"] == "1.0000"
    assert s["d_accuracy_pct"] == "10.0"
    assert s["cost_per_accuracy_point"] == "0.1000"


def test_segment_with_no_accuracy_gain_is_null():
    env = env_of(csv_of("a,1,80", "b,1,80"))
    assert env["frontier_segments"][0]["cost_per_accuracy_point"] is None


def test_single_frontier_point_has_no_segments():
    env = env_of(csv_of("a,1,90", "b,2,80"))
    assert env["frontier_segments"] == []


# ------------------------------------------------------------------ geometry
def test_cost_axis_never_goes_negative():
    """Padding below a zero min cost once produced a '$-0.28' tick."""
    lo, _ = M._nice_span([Decimal("0"), Decimal("5.5")], floor_at_zero=True)
    assert lo == Decimal(0)
    assert lo >= 0


def test_accuracy_axis_may_pad_below_zero():
    lo, _ = M._nice_span([Decimal("55"), Decimal("91")])
    assert lo < Decimal("55")


def test_degenerate_span_gets_symmetric_padding():
    lo, hi = M._nice_span([Decimal("2"), Decimal("2")])
    assert hi - lo == Decimal("1.1")


def test_ticks_are_monotonic():
    lo, hi = M._nice_span([Decimal("0"), Decimal("5")], floor_at_zero=True)
    t = M._ticks(lo, hi)
    assert len(t) == 5 and all(a < b for a, b in zip(t, t[1:]))


# ------------------------------------------------------------------- render
def test_render_has_no_external_references():
    doc, _ = M.build(FIXTURE.read_text(), "T", Decimal("85"))
    for bad in ("http", "<script", "<link", "src=", "@import", "url(",
                "xmlns"):
        assert bad not in doc, bad


def test_render_states_the_pick_in_words():
    doc, env = M.build(FIXTURE.read_text(), "T", Decimal("85"))
    assert "Cheapest model at or above" in doc
    assert env["pick"]["model"] in doc


def test_render_says_so_when_nothing_qualifies():
    doc, _ = M.build(csv_of("a,1,50"), "T", Decimal("90"))
    assert "No model reaches" in doc
    assert "nothing to pick" in doc


def test_render_empty_census():
    doc, _ = M.build(HDR + "\n", "T", Decimal("85"))
    assert "No models in the census." in doc


def test_shape_encodes_class_not_colour_alone():
    doc, _ = M.build(FIXTURE.read_text(), "T", Decimal("85"))
    assert "cq-pt-front" in doc      # circle
    assert "cq-pt-dom" in doc        # square
    assert "cq-pt-below" in doc      # hollow diamond
    assert "cq-pickring" in doc


def test_floor_line_has_a_direct_text_label():
    doc, _ = M.build(FIXTURE.read_text(), "T", Decimal("85"))
    assert "accuracy floor 85.0%" in doc
    assert "cq-floor" in doc


def test_pick_gets_a_direct_text_label():
    doc, _ = M.build(FIXTURE.read_text(), "T", Decimal("85"))
    assert "pick: large-accurate" in doc


def test_table_twin_lists_every_model():
    doc, env = M.build(FIXTURE.read_text(), "T", Decimal("85"))
    body = doc.split("<tbody>")[1].split("</tbody>")[0]
    assert body.count("<tr>") == env["n_models"]
    for m in env["models"]:
        assert m["model"] in body


def test_svg_has_accessible_name():
    doc, _ = M.build(FIXTURE.read_text(), "T", Decimal("85"))
    assert 'role="img"' in doc and "aria-label=" in doc
    assert "<title>" in doc


def test_every_point_has_a_title_tooltip():
    doc, env = M.build(FIXTURE.read_text(), "T", Decimal("85"))
    svg = re.search(r"<svg.*?</svg>", doc, re.S).group(0)
    assert svg.count("<title>") == env["n_models"] + 1   # +1 root title


def test_title_is_escaped():
    doc, _ = M.build(csv_of("a,1,50"), "<script>x</script>", Decimal("0"))
    assert "<script>x</script>" not in doc
    assert "&lt;script&gt;" in doc


def test_model_name_is_escaped():
    doc, _ = M.build(csv_of("a<b,1,50"), "T", Decimal("0"))
    assert "a<b" not in doc and "a&lt;b" in doc


def test_no_wall_clock():
    doc, _ = M.build(FIXTURE.read_text(), "T", Decimal("85"))
    assert not re.search(r"20\d\d-\d\d-\d\d", doc)


def test_below_floor_points_render_first_so_accent_is_on_top():
    doc, _ = M.build(FIXTURE.read_text(), "T", Decimal("85"))
    svg = re.search(r"<svg.*?</svg>", doc, re.S).group(0)
    assert svg.index("cq-pt-below") < svg.index("cq-pt-front")


# ---------------------------------------------------------------- envelope
def test_envelope_schema():
    _, env = M.build(FIXTURE.read_text(), "T", Decimal("85"))
    assert env["schema"] == "l3-portfolio/model-cost-quality-frontier-card/v1"


def test_envelope_counts_conserve():
    _, env = M.build(FIXTURE.read_text(), "T", Decimal("85"))
    assert env["n_eligible"] + env["n_below_floor"] == env["n_models"]
    assert env["n_models"] == len(env["models"])


def test_envelope_is_json_serialisable():
    _, env = M.build(FIXTURE.read_text(), "T", Decimal("85"))
    assert json.loads(json.dumps(env))["n_models"] == env["n_models"]


def test_exactly_one_model_is_flagged_is_pick():
    _, env = M.build(FIXTURE.read_text(), "T", Decimal("85"))
    assert sum(1 for m in env["models"] if m["is_pick"]) == 1


def test_no_is_pick_when_nothing_qualifies():
    _, env = M.build(csv_of("a,1,50"), "T", Decimal("90"))
    assert sum(1 for m in env["models"] if m["is_pick"]) == 0


# ------------------------------------------------------------------- cli/rc
def test_cli_renders_byte_identically(tmp_path):
    out = tmp_path / "c.html"
    r1 = run_cli(FIXTURE, "--out", out, "--min-accuracy", "85")
    a = out.read_bytes()
    r2 = run_cli(FIXTURE, "--out", out, "--min-accuracy", "85")
    assert r1.returncode == 0 and r2.returncode == 0
    assert a == out.read_bytes()


def test_cli_json(tmp_path):
    r = run_cli(FIXTURE, "--out", tmp_path / "c.html", "--json")
    assert r.returncode == 0
    assert json.loads(r.stdout)["schema"].endswith("/v1")


def test_cli_unreadable_is_rc1():
    r = run_cli("/tmp/nope_w128.csv")
    assert r.returncode == 1 and "error:" in r.stderr


def test_cli_bad_row_is_rc1(tmp_path):
    f = tmp_path / "bad.csv"
    f.write_text(csv_of("a,1,maybe"))
    r = run_cli(f, "--out", tmp_path / "o.html")
    assert r.returncode == 1 and "row 1" in r.stderr
    assert not (tmp_path / "o.html").exists()


def test_cli_floor_out_of_range_is_rc1(tmp_path):
    r = run_cli(FIXTURE, "--out", tmp_path / "o.html", "--min-accuracy", "101")
    assert r.returncode == 1


def test_cli_non_numeric_floor_is_rc1(tmp_path):
    r = run_cli(FIXTURE, "--out", tmp_path / "o.html", "--min-accuracy", "x")
    assert r.returncode == 1


def test_cli_argparse_error_is_rc2():
    assert run_cli().returncode == 2


def test_committed_artifact_matches_fresh_render(tmp_path):
    out = tmp_path / "c.html"
    assert run_cli(FIXTURE, "--out", out, "--min-accuracy", "85").returncode == 0
    assert ART.read_bytes() == out.read_bytes()


def test_committed_artifact_has_no_external_references():
    doc = ART.read_text()
    for bad in ("http", "<script", "src=", "url(", "xmlns"):
        assert bad not in doc, bad
