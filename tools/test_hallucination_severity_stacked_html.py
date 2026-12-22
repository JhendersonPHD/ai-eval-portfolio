"""Pins for tools/hallucination_severity_stacked_html.py (wave 126)."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hallucination_severity_stacked_html as mod  # noqa: E402

TOOL = Path(__file__).resolve().parent / "hallucination_severity_stacked_html.py"
EXAMPLE = Path(__file__).resolve().parent / \
    "hallucination_severity_stacked_example.csv"

CSV = ("category,severity,count\n"
       "a,minor,5\na,moderate,3\na,critical,2\n"
       "b,minor,4\nb,major,4\n")


def go(text):
    cats, rows = mod.parse_csv(text)
    return mod.analyse(cats, rows)


def render(text, **kw):
    env = go(text)
    return mod.render(env, kw.pop("title", mod.DEFAULT_TITLE),
                      kw.pop("width", mod.DEFAULT_WIDTH),
                      kw.pop("row_height", mod.DEFAULT_ROW_HEIGHT))


# --- header ------------------------------------------------------------
def test_header_column_order_is_free():
    env = go("count,severity,category\n5,minor,a\n2,critical,a\n")
    assert env["n_categories"] == 1
    assert env["grand_total"] == 7


def test_header_is_case_insensitive():
    env = go("Category,SEVERITY,Count\na,MINOR,5\n")
    assert env["grand_total"] == 5


def test_header_whitespace_stripped():
    env = go("  category , severity , count \na,minor,5\n")
    assert env["grand_total"] == 5


def test_missing_column_rejected():
    with pytest.raises(ValueError, match="missing column"):
        go("category,severity\na,minor\n")


def test_extra_column_rejected():
    with pytest.raises(ValueError, match="unexpected column"):
        go("category,severity,count,note\na,minor,5,x\n")


def test_empty_input_rejected():
    with pytest.raises(ValueError, match="empty input"):
        go("\n\n")


def test_header_only_csv_is_valid_and_empty():
    env = go("category,severity,count\n")
    assert env["n_categories"] == 0
    assert env["grand_total"] == 0
    assert env["worst_critical"] is None


# --- severity scale ----------------------------------------------------
def test_scale_is_the_fixed_ordinal_order():
    assert mod.SEVERITY_SCALE == ("minor", "moderate", "major", "critical")


def test_stacking_order_is_scale_not_first_appearance():
    text = ("category,severity,count\n"
            "a,critical,1\na,minor,1\na,major,1\na,moderate,1\n")
    env = go(text)
    assert [s["severity"] for s in env["categories"][0]["segments"]] == \
        list(mod.SEVERITY_SCALE)


def test_segment_start_is_cumulative_in_scale_order():
    env = go(CSV)
    segs = env["categories"][0]["segments"]
    # a = minor 5, moderate 3, major 0, critical 2 of 10 -> 0, 1/2, 4/5, 4/5
    assert [s["start"] for s in segs] == [Fraction(0), Fraction(1, 2),
                                          Fraction(4, 5), Fraction(4, 5)]


def test_zero_count_segment_does_not_advance_the_cursor():
    env = go("category,severity,count\na,minor,1\na,major,0\n"
             "a,critical,1\n")
    segs = {s["severity"]: s["start"] for s in env["categories"][0]["segments"]}
    assert segs["moderate"] == segs["major"] == Fraction(1, 2)


def test_shares_sum_to_one_for_a_scored_category():
    env = go(CSV)
    segs = env["categories"][0]["segments"]
    assert sum(s["share"] for s in segs) == Fraction(1)


def test_unknown_severity_rejected_with_row_number():
    with pytest.raises(ValueError, match=r"row 2: unknown severity"):
        go("category,severity,count\na,minor,1\na,catastrophic,1\n")


def test_severity_matching_is_case_insensitive():
    env = go("category,severity,count\na,CRITICAL,3\n")
    assert env["severity_totals"]["critical"] == 3


def test_absent_severity_is_a_zero_segment_not_a_gap():
    env = go(CSV)
    a = env["categories"][0]
    assert [s["count"] for s in a["segments"]] == [5, 3, 0, 2]
    assert a["present"] == ["minor", "moderate", "critical"]


# --- counts ------------------------------------------------------------
@pytest.mark.parametrize("bad", ["1.5", "-3", "+3", "1e3", "", "  ",
                                 "three", "٣", "²"])
def test_bad_count_rejected(bad):
    with pytest.raises(ValueError, match="not a non-negative integer"):
        go(f"category,severity,count\na,minor,{bad}\n")


def test_zero_count_is_valid():
    env = go("category,severity,count\na,minor,0\na,critical,0\n")
    assert env["grand_total"] == 0
    assert env["categories"][0]["zero_total"] is True


def test_blank_category_rejected():
    with pytest.raises(ValueError, match="row 1: blank category"):
        go("category,severity,count\n,minor,5\n")


def test_short_row_rejected():
    with pytest.raises(ValueError, match="expected 3 fields"):
        go("category,severity,count\na,minor\n")


def test_duplicate_pair_rejected():
    with pytest.raises(ValueError, match="duplicate"):
        go("category,severity,count\na,minor,5\na,minor,6\n")


def test_duplicate_rejection_carries_the_second_row_number():
    with pytest.raises(ValueError, match=r"row 3: duplicate"):
        go("category,severity,count\na,minor,5\nb,minor,1\na,minor,6\n")


def test_all_violations_reported_not_just_the_first():
    with pytest.raises(ValueError) as e:
        go("category,severity,count\na,minor,x\na,bogus,1\n")
    assert "row 1" in str(e.value) and "row 2" in str(e.value)


def test_blank_lines_are_skipped():
    env = go("category,severity,count\n\na,minor,5\n\n\na,critical,1\n")
    assert env["grand_total"] == 6


# --- exact shares ------------------------------------------------------
def test_share_is_an_exact_fraction_not_a_float():
    env = go("category,severity,count\na,minor,1\na,moderate,2\n")
    shares = [s["share"] for s in env["categories"][0]["segments"]]
    assert all(isinstance(s, Fraction) for s in shares)
    assert shares[0] == Fraction(1, 3)


def test_one_third_never_renders_as_float_noise():
    env = go("category,severity,count\na,minor,1\na,moderate,2\n")
    assert env["categories"][0]["shares"]["minor"] == "33.3"


def test_pct_rounds_half_up():
    assert mod.fmt_pct(Fraction(1, 2)) == "50.0"
    assert mod.fmt_pct(Fraction(1, 3)) == "33.3"
    assert mod.fmt_pct(Fraction(2, 3)) == "66.7"
    assert mod.fmt_pct(Fraction(1, 8)) == "12.5"
    assert mod.fmt_pct(Fraction(1, 16)) == "6.3"


def test_pct_of_exact_zero():
    assert mod.fmt_pct(Fraction(0)) == "0.0"
    assert mod.fmt_pct(Fraction(1)) == "100.0"


def test_displayed_shares_may_not_sum_to_100_but_counts_do():
    env = go("category,severity,count\n"
             "a,minor,1\na,moderate,1\na,major,1\na,critical,0\n")
    c = env["categories"][0]
    assert [float(v) for v in c["shares"].values()] == \
        [33.3, 33.3, 33.3, 0.0]
    assert sum(s["count"] for s in c["segments"]) == c["total"] == 3


# --- zero total --------------------------------------------------------
def test_zero_total_category_is_kept_not_dropped():
    env = go("category,severity,count\na,minor,0\na,critical,0\n"
             "b,minor,2\n")
    assert env["n_categories"] == 2
    assert env["categories"][0]["zero_total"] is True


def test_zero_total_shares_are_all_zero_not_a_crash():
    env = go("category,severity,count\na,minor,0\na,critical,0\n")
    c = env["categories"][0]
    assert all(s["share"] == Fraction(0) for s in c["segments"])
    assert all(s["pct"] == "0.0" for s in c["segments"])


def test_zero_total_bar_renders_a_sentence():
    out = render("category,severity,count\na,minor,0\na,critical,0\n")
    assert "0 findings — no bar to draw" in out


def test_zero_total_category_is_never_worst_critical():
    env = go("category,severity,count\na,minor,0\na,critical,0\n"
             "b,minor,2\nb,critical,1\n")
    assert env["worst_critical"]["category"] == "b"


# --- order -------------------------------------------------------------
def test_categories_keep_input_order():
    env = go("category,severity,count\nz,minor,1\na,minor,1\nm,minor,1\n")
    assert [c["category"] for c in env["categories"]] == ["z", "a", "m"]


def test_reshuffled_file_does_not_reshuffle_categories():
    a = go("category,severity,count\nz,minor,1\na,minor,1\n")
    b = go("category,severity,count\na,minor,1\nz,minor,1\n")
    assert [c["category"] for c in a["categories"]] == ["z", "a"]
    assert [c["category"] for c in b["categories"]] == ["a", "z"]


# --- conservation ------------------------------------------------------
def test_conservation_grand_total_equals_severity_sum():
    env = go(CSV)
    assert env["grand_total"] == sum(env["severity_totals"].values())


def test_conservation_each_category_segments_sum_to_total():
    env = go(CSV)
    for c in env["categories"]:
        assert sum(s["count"] for s in c["segments"]) == c["total"]


def test_severity_totals_span_the_full_scale():
    env = go("category,severity,count\na,minor,5\n")
    assert set(env["severity_totals"]) == set(mod.SEVERITY_SCALE)


def test_grand_total_equals_category_sum():
    env = go(CSV)
    assert env["grand_total"] == sum(c["total"] for c in env["categories"])


# --- worst critical ----------------------------------------------------
def test_worst_critical_is_by_share_not_raw_count():
    text = ("category,severity,count\n"
            "big,minor,990\nbig,critical,10\n"
            "small,minor,1\nsmall,critical,1\n")
    assert go(text)["worst_critical"]["category"] == "small"


def test_worst_critical_tie_breaks_on_input_order():
    text = ("category,severity,count\n"
            "first,minor,1\nfirst,critical,1\n"
            "second,minor,1\nsecond,critical,1\n")
    assert go(text)["worst_critical"]["category"] == "first"


def test_worst_critical_pct_is_reported():
    env = go("category,severity,count\na,minor,1\na,critical,1\n")
    assert env["worst_critical"] == {"category": "a", "pct": "50.0"}


def test_worst_critical_none_when_no_category_scored():
    env = go("category,severity,count\na,minor,0\na,critical,0\n")
    assert env["worst_critical"] is None


# --- rendering ---------------------------------------------------------
def test_render_is_a_figure_with_a_caption():
    out = render(CSV)
    assert out.startswith('<figure class="hsb-wrap">')
    assert out.endswith("</figure>")
    assert "<figcaption>" in out


def test_render_has_no_script_link_or_external_reference():
    out = render(CSV)
    assert "<script" not in out
    assert "<link" not in out
    assert "http://" not in out and "https://" not in out


def test_render_omits_xmlns():
    out = render(CSV)
    assert "xmlns" not in out


def test_render_has_svg_title_desc_and_aria():
    out = render(CSV)
    assert "<title>" in out and "<desc>" in out
    assert 'role="img"' in out and "aria-label=" in out


def test_class_prefix_is_hsb():
    out = render(CSV)
    assert "hsb-" in out
    assert "cbs-" not in out and "srw-" not in out


def test_every_tier_has_a_distinct_pattern():
    out = render(CSV)
    assert mod.TIER_PATTERN["minor"] == "solid"
    assert len(set(mod.TIER_PATTERN.values())) == 4
    assert 'id="hsb-p-critical"' in out
    assert 'id="hsb-p-major"' in out
    assert 'id="hsb-p-moderate"' in out


def test_every_tier_has_a_distinct_fill():
    assert len(set(mod.TIER_FILL.values())) == 4


def test_segment_titles_name_category_severity_count_and_share():
    out = render(CSV)
    assert "a · critical · count 2 · share 20.0%" in out


def test_zero_count_segment_still_carries_a_title():
    out = render(CSV)
    assert "a · major · count 0 · share 0.0%" in out


def test_zero_count_segment_draws_no_rect():
    out = render("category,severity,count\na,minor,1\n")
    assert out.count('class="hsb-seg"') == 1


def test_wide_segment_labels_count_and_pct():
    out = render("category,severity,count\na,minor,10\n")
    assert "10 (100.0%)" in out


def test_label_sits_on_a_knockout_plate_in_the_tier_fill():
    # The pattern strokes are INK, so ink text directly on a patterned fill is
    # illegible. Every inside label must be preceded by a plate in the tier
    # fill colour, never left on the bare pattern.
    out = render(CSV)
    plates = out.count('class="hsb-labelplate"')
    labels = out.count('class="hsb-seglabel"')
    assert plates == labels > 0
    assert f'fill="{mod.TIER_FILL["critical"]}"' in out


def test_plate_uses_the_tier_fill_not_the_pattern_url():
    out = render(CSV)
    fills = re.findall(r'class="hsb-labelplate"[^>]*fill="([^"]+)"', out)
    assert fills
    assert set(fills) <= set(mod.TIER_FILL.values())
    assert not any(f.startswith("url(") for f in fills)


def test_narrow_segment_drops_the_inside_label_but_keeps_the_title():
    text = "category,severity,count\na,minor,99\na,critical,1\n"
    out = render(text)
    assert "99 (99.0%)" in out
    assert "1 (1.0%)" not in out
    assert "a · critical · count 1 · share 1.0%" in out


def test_bar_end_prints_the_category_total():
    out = render(CSV)
    assert "10 findings" in out


def test_singular_finding_is_not_pluralised():
    out = render("category,severity,count\na,minor,1\n")
    assert "1 finding<" in out
    assert "1 findings" not in out


def test_axis_is_fixed_zero_to_one_hundred():
    out = render(CSV)
    for pct in ("0%", "25%", "50%", "75%", "100%"):
        assert f">{pct}</text>" in out


def test_axis_never_crops_to_the_data():
    out = render("category,severity,count\na,minor,1\n")
    assert ">100%</text>" in out


def test_bars_start_at_the_left_margin():
    out = render("category,severity,count\na,minor,1\n")
    assert f'x="{mod.ML}.00"' in out


def test_legend_lists_every_tier_with_its_total():
    out = render(CSV)
    for sev in mod.SEVERITY_SCALE:
        assert f"{sev} (" in out
    assert "minor (9)" in out


def test_category_labels_are_escaped():
    out = render("category,severity,count\n<b>&x,minor,5\n")
    assert "&lt;b&gt;&amp;x" in out
    assert "<b>&x" not in out


def test_title_is_escaped():
    env = go(CSV)
    out = mod.render(env, '<script>x</script>', mod.DEFAULT_WIDTH,
                     mod.DEFAULT_ROW_HEIGHT)
    assert "<script>x</script>" not in out
    assert "&lt;script&gt;" in out


def test_print_media_block_present():
    assert "@media print" in render(CSV)


def test_caption_names_totals_and_worst():
    out = render(CSV)
    assert "2 categories" in out
    assert "4 severity tiers" in out
    assert "18 findings" in out
    assert "worst critical share" in out


def test_empty_census_renders_a_figure_not_a_crash():
    out = render("category,severity,count\n")
    assert "<svg" in out
    assert "0 findings" in out


def test_row_height_changes_the_svg_height():
    a = render(CSV, row_height=40)
    b = render(CSV, row_height=80)
    assert a != b


def test_width_changes_the_svg_width():
    assert 'width="860"' in render(CSV, width=860)
    assert 'width="600"' in render(CSV, width=600)


# --- determinism -------------------------------------------------------
def test_two_renders_are_byte_identical():
    assert render(CSV) == render(CSV)


def test_payload_is_json_serializable():
    env = go(CSV)
    assert json.loads(json.dumps(env, default=str))["schema"] == mod.SCHEMA


def test_schema_string():
    assert mod.SCHEMA == "l3-portfolio/hallucination-severity-stacked/v1"


# --- CLI ---------------------------------------------------------------
def test_cli_writes_html_and_returns_zero(tmp_path):
    out = tmp_path / "c.html"
    p = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE), "--out",
                        str(out)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    assert out.read_text().startswith('<figure class="hsb-wrap">')


def test_cli_stdout_when_no_out():
    p = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE)],
                       capture_output=True, text=True)
    assert p.returncode == 0
    assert p.stdout.startswith('<figure class="hsb-wrap">')


def test_cli_json_emits_the_payload(tmp_path):
    p = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE), "--out",
                        str(tmp_path / "c.html"), "--json"],
                       capture_output=True, text=True)
    assert json.loads(p.stdout)["schema"] == mod.SCHEMA


def test_cli_missing_file_returns_one(tmp_path):
    p = subprocess.run([sys.executable, str(TOOL), str(tmp_path / "n.csv")],
                       capture_output=True, text=True)
    assert p.returncode == 1
    assert "error:" in p.stderr


def test_cli_law_violation_returns_one(tmp_path):
    src = tmp_path / "bad.csv"
    src.write_text("category,severity,count\na,bogus,1\n", encoding="utf-8")
    p = subprocess.run([sys.executable, str(TOOL), str(src)],
                       capture_output=True, text=True)
    assert p.returncode == 1
    assert "unknown severity" in p.stderr


def test_cli_rejects_tiny_width(tmp_path):
    p = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE), "--width",
                        "100"], capture_output=True, text=True)
    assert p.returncode == 1


def test_cli_creates_the_output_directory(tmp_path):
    out = tmp_path / "deep" / "c.html"
    subprocess.run([sys.executable, str(TOOL), str(EXAMPLE), "--out",
                    str(out)], check=True, capture_output=True)
    assert out.exists()


def test_cli_reruns_byte_identical(tmp_path):
    a, b = tmp_path / "a.html", tmp_path / "b.html"
    for o in (a, b):
        subprocess.run([sys.executable, str(TOOL), str(EXAMPLE), "--out",
                        str(o)], check=True, capture_output=True)
    assert a.read_bytes() == b.read_bytes()


# --- fixture -----------------------------------------------------------
def test_example_fixture_conserves():
    env = go(EXAMPLE.read_text(encoding="utf-8"))
    assert env["grand_total"] == sum(env["severity_totals"].values()) == 85


def test_example_fixture_covers_all_four_tiers():
    env = go(EXAMPLE.read_text(encoding="utf-8"))
    assert all(v > 0 for v in env["severity_totals"].values())


def test_example_fixture_has_a_sparse_category():
    env = go(EXAMPLE.read_text(encoding="utf-8"))
    assert any(len(c["present"]) == 1 for c in env["categories"])


def test_example_fixture_has_no_duplicate_pairs():
    go(EXAMPLE.read_text(encoding="utf-8"))
