"""Wave 96 pins — tools/cost_breakdown_stacked_bar.py (CSV -> accessible
dark-theme HTML snippet with an inline-SVG stacked bar chart of eval cost
per 1,000 items).

Laws pinned: CSV header exactly {suite, component, cost_per_1k_usd}
order/case-insensitive; row laws (non-empty suite/component, plain finite
float >= 0, duplicate (suite, component) REJECTED) with 1-based data row
numbers and ALL violations reported; header-only CSV valid; INPUT order for
suites + FIRST-APPEARANCE order for components; CONSERVATION (suite total ==
segment sum, component totals == grand total); zero-origin x domain with
1.05 headroom and flat [0,1] on an all-zero census; segment x/width
proportionality; DIRECT-LABEL (in-bar label iff width >= 30 px, suite total
at bar end, <title> on every segment carrying cost + share); PATTERN law
(one <pattern> per component, legend swatch + text); snippet document
(figure/figcaption, role=img, aria-label, root title, desc, cbs- prefix,
no xmlns, zero external, escapes); determinism; CLI rc 0/1/2 and
--json/--out/--title/--width/--row-height.
"""
from __future__ import annotations

import json
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

from cost_breakdown_stacked_bar import (
    DEFAULT_TITLE,
    HEADROOM,
    MIN_LABEL_W,
    ML,
    PALETTE,
    PATTERNS,
    REQUIRED_COLS,
    read_csv,
    render,
    stack,
)

TOOL = Path(__file__).with_name("cost_breakdown_stacked_bar.py")
EXAMPLE = Path(__file__).with_name("cost_breakdown_stacked_bar_example.csv")

ROWS = [
    {"suite": "s1", "component": "a", "cost_per_1k_usd": 2.0},
    {"suite": "s1", "component": "b", "cost_per_1k_usd": 3.0},
    {"suite": "s2", "component": "a", "cost_per_1k_usd": 1.0},
]


def write_csv(tmp_path: Path, body: str, name: str = "d.csv") -> Path:
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return p


class Cap(HTMLParser):
    """Per-context capture with per-tag depth so <title> inside <svg> never
    collides with a <title> inside a <rect> (wave-93/95 lesson)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags: list[str] = []
        self.attrs: list[dict] = []
        self.rects: list[dict] = []
        self.texts: list[dict] = []
        self.figs: list[dict] = []
        self.svgs: list[dict] = []
        self.patterns: list[dict] = []
        self._open: list[str] = []
        self._text: dict | None = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append(tag)
        self.attrs.append(a)
        self._open.append(tag)
        if tag == "rect":
            self.rects.append({"attrs": a, "title": "", "closed": False})
        elif tag == "pattern":
            self.patterns.append(a)
        elif tag == "figure":
            self.figs.append(a)
        elif tag == "svg":
            self.svgs.append(a)
        elif tag == "title":
            self._text = {"kind": "title", "attrs": a, "text": ""}
        elif tag == "text":
            self._text = {"kind": "text", "attrs": a, "text": ""}

    def handle_endtag(self, tag):
        if self._open:
            self._open.pop()
        if tag == "title" and self._text and self._text["kind"] == "title":
            self.texts.append(self._text)
            self._text = None
        elif tag == "text" and self._text and self._text["kind"] == "text":
            self.texts.append(self._text)
            self._text = None
        elif tag == "rect":
            for r in reversed(self.rects):
                if not r["closed"]:
                    r["closed"] = True
                    break

    def handle_data(self, data):
        if self._text is not None:
            self._text["text"] += data
        for r in self.rects:
            if not r["closed"]:
                r["title"] += data


def svg_of(text: str) -> Cap:
    cap = Cap()
    cap.feed(text)
    return cap


# ----------------------------------------------------------------- input


def test_example_fixture_parses_clean():
    rows, errors = read_csv(EXAMPLE)
    assert errors == []
    assert len(rows) == 16


def test_header_must_be_exactly_the_required_set(tmp_path):
    p = write_csv(tmp_path, "suite,component\ns,a\n")
    rows, errors = read_csv(p)
    assert rows == [] and "header must contain exactly" in errors[0]


def test_header_is_order_and_case_insensitive(tmp_path):
    p = write_csv(tmp_path, "COST_PER_1K_USD , Component ,SUITE\n"
                            "1.5,comp,sv\n")
    rows, errors = read_csv(p)
    assert errors == []
    assert rows == [{"suite": "sv", "component": "comp",
                     "cost_per_1k_usd": 1.5}]


def test_header_only_csv_is_valid(tmp_path):
    p = write_csv(tmp_path, "suite,component,cost_per_1k_usd\n")
    rows, errors = read_csv(p)
    assert (rows, errors) == ([], [])


def test_bom_is_tolerated(tmp_path):
    p = tmp_path / "bom.csv"
    p.write_bytes("suite,component,cost_per_1k_usd\ns,a,1\n".encode("utf-8-sig"))
    rows, errors = read_csv(p)
    assert errors == [] and rows[0]["suite"] == "s"


def test_missing_file_is_an_error(tmp_path):
    rows, errors = read_csv(tmp_path / "nope.csv")
    assert rows == [] and "not a file" in errors[0]


def test_empty_file_is_an_error(tmp_path):
    rows, errors = read_csv(write_csv(tmp_path, ""))
    assert rows == [] and "empty CSV" in errors[0]


@pytest.mark.parametrize("cost,frag", [
    ("abc", "not a plain float"),
    ("", "not a plain float"),
    ("nan", "not finite"),
    ("inf", "not finite"),
    ("-1", "< 0"),
])
def test_cost_laws(tmp_path, cost, frag):
    p = write_csv(tmp_path, f"suite,component,cost_per_1k_usd\ns,a,{cost}\n")
    rows, errors = read_csv(p)
    assert rows == []
    assert frag in errors[0] and "row 1" in errors[0]


def test_zero_cost_is_valid(tmp_path):
    p = write_csv(tmp_path, "suite,component,cost_per_1k_usd\ns,a,0\n")
    rows, errors = read_csv(p)
    assert errors == [] and rows[0]["cost_per_1k_usd"] == 0.0


def test_empty_suite_and_component_rejected(tmp_path):
    p = write_csv(tmp_path, "suite,component,cost_per_1k_usd\n"
                            ",a,1\ns,,1\n")
    rows, errors = read_csv(p)
    assert rows == []
    assert "row 1: empty suite name" in errors[0]
    assert "row 2: empty component name" in errors[1]


def test_duplicate_pair_rejected(tmp_path):
    p = write_csv(tmp_path, "suite,component,cost_per_1k_usd\n"
                            "s,a,1\ns,a,2\n")
    rows, errors = read_csv(p)
    assert len(rows) == 1 and rows[0]["cost_per_1k_usd"] == 1.0
    assert "duplicate (suite, component)" in errors[0]
    assert "row 2" in errors[0]


def test_same_component_in_two_suites_is_fine(tmp_path):
    p = write_csv(tmp_path, "suite,component,cost_per_1k_usd\n"
                            "s1,a,1\ns2,a,2\n")
    rows, errors = read_csv(p)
    assert errors == [] and len(rows) == 2


def test_all_violations_are_reported_with_row_numbers(tmp_path):
    p = write_csv(tmp_path, "suite,component,cost_per_1k_usd\n"
                            "s1,a,1\ns1,b,bad\ns1,a,2\n,c,1\n")
    rows, errors = read_csv(p)
    assert len(rows) == 1
    assert len(errors) == 3
    assert "row 2" in errors[0]
    assert "row 3" in errors[1]
    assert "row 4" in errors[2]


# ----------------------------------------------------------------- order


def test_suites_keep_input_order():
    rows = [{"suite": "z", "component": "a", "cost_per_1k_usd": 1.0},
            {"suite": "m", "component": "a", "cost_per_1k_usd": 1.0},
            {"suite": "z", "component": "b", "cost_per_1k_usd": 1.0}]
    p = stack(rows)
    assert [s["suite"] for s in p["suites"]] == ["z", "m"]


def test_components_keep_first_appearance_order():
    rows = [{"suite": "s", "component": "zz", "cost_per_1k_usd": 1.0},
            {"suite": "s", "component": "aa", "cost_per_1k_usd": 1.0},
            {"suite": "t", "component": "mm", "cost_per_1k_usd": 1.0}]
    p = stack(rows)
    assert p["components"] == ["zz", "aa", "mm"]


def test_every_suite_carries_every_component_segment():
    p = stack(ROWS)
    for su in p["suites"]:
        assert [sg["component"] for sg in su["segments"]] == ["a", "b"]
    assert p["suites"][1]["segments"][1]["cost"] == 0.0


# ----------------------------------------------------------- conservation


def test_conservation_suite_totals():
    p = stack(ROWS)
    assert [s["total"] for s in p["suites"]] == [5.0, 1.0]
    for su in p["suites"]:
        assert sum(sg["cost"] for sg in su["segments"]) == su["total"]


def test_conservation_component_totals_equal_grand_total():
    p = stack(ROWS)
    assert p["component_totals"] == {"a": 3.0, "b": 3.0}
    assert sum(p["component_totals"].values()) == p["grand_total"]
    assert p["grand_total"] == sum(s["total"] for s in p["suites"])


def test_conservation_on_the_example_fixture():
    rows, _ = read_csv(EXAMPLE)
    p = stack(rows)
    assert p["n_suites"] == 4 and p["n_components"] == 5
    assert p["n_rows"] == 16
    assert p["grand_total"] == pytest.approx(76.1)
    assert p["max_suite_total"] == pytest.approx(32.4)
    assert sum(p["component_totals"].values()) == pytest.approx(
        p["grand_total"])


def test_segments_are_contiguous_from_zero():
    p = stack(ROWS)
    for su in p["suites"]:
        assert su["segments"][0]["start"] == 0.0
        for a, b in zip(su["segments"], su["segments"][1:]):
            assert b["start"] == pytest.approx(a["start"] + a["cost"])


def test_shares_sum_to_one_or_zero():
    p = stack(ROWS)
    for su in p["suites"]:
        if su["total"] > 0:
            assert sum(su["shares"].values()) == pytest.approx(1.0)
        else:
            assert all(v == 0.0 for v in su["shares"].values())


def test_all_zero_census_is_legal():
    p = stack([{"suite": "s", "component": "a", "cost_per_1k_usd": 0.0}])
    assert p["grand_total"] == 0.0
    assert p["max_suite_total"] == 0.0
    assert p["suites"][0]["shares"]["a"] == 0.0


def test_empty_rows_stack_clean():
    p = stack([])
    assert p["n_suites"] == 0 and p["components"] == []
    assert p["grand_total"] == 0.0
    assert p["max_suite_total"] == 0.0


# -------------------------------------------------------------- geometry


def test_x_domain_is_zero_origin_with_headroom():
    p = stack(ROWS)
    text = render(p, DEFAULT_TITLE, 820, 34)
    # max suite total 5.0 -> domain 5.25; ticks at 0 and at the domain end
    assert ">0</text>" in text
    assert f">{5.0 * HEADROOM:g}</text>" in text


def test_flat_domain_on_all_zero_census():
    p = stack([{"suite": "s", "component": "a", "cost_per_1k_usd": 0.0}])
    text = render(p, DEFAULT_TITLE, 820, 34)
    assert ">1</text>" in text          # flat [0, 1] domain
    assert "url(#cbs-p0)" in text       # legend swatch still emitted


def test_segment_widths_are_proportional_to_cost():
    p = stack(ROWS)
    text = render(p, DEFAULT_TITLE, 820, 34)
    cap = svg_of(text)
    bars = [r for r in cap.rects
            if r["attrs"].get("class") is None
            and r["attrs"].get("fill", "").startswith("url(#cbs-p")]
    # s1 has two nonzero segments (2.0 and 3.0) -> width ratio 2:3
    s1 = [r for r in bars if r["attrs"].get("height") == "20"][:2]
    w0 = float(s1[0]["attrs"]["width"])
    w1 = float(s1[1]["attrs"]["width"])
    assert w0 / w1 == pytest.approx(2 / 3, rel=1e-3)


def test_bars_are_vertically_centred_in_the_row_pitch():
    p = stack(ROWS)
    text = render(p, DEFAULT_TITLE, 820, 40)
    cap = svg_of(text)
    ys = sorted({float(r["attrs"]["y"]) for r in cap.rects
                 if r["attrs"].get("fill", "").startswith("url(#cbs-p")
                 and r["attrs"].get("height") == "24"})
    # pitch 40, bar height round(40*0.6)=24 -> offset (40-24)/2 = 8
    assert ys[0] == pytest.approx(18 + 8)


def test_row_height_changes_bar_height():
    p = stack(ROWS)
    a = render(p, DEFAULT_TITLE, 820, 34)
    b = render(p, DEFAULT_TITLE, 820, 50)
    assert 'height="20"' in a and 'height="30"' in b


def test_width_changes_the_svg_viewbox():
    p = stack(ROWS)
    a = render(p, DEFAULT_TITLE, 820, 34)
    b = render(p, DEFAULT_TITLE, 1000, 34)
    assert 'viewBox="0 0 820' in a and 'viewBox="0 0 1000' in b


def test_left_margin_is_reserved_for_suite_labels():
    p = stack(ROWS)
    text = render(p, DEFAULT_TITLE, 820, 34)
    cap = svg_of(text)
    labels = [t for t in cap.texts if t["attrs"].get("class") == "cbs-row"]
    assert [t["text"] for t in labels] == ["s1", "s2"]
    assert all(t["attrs"]["text-anchor"] == "end" for t in labels)
    assert ML == 170


# ------------------------------------------------------------ direct label


def test_wide_segment_prints_its_cost_inside_the_bar():
    p = stack(ROWS)
    text = render(p, DEFAULT_TITLE, 820, 34)
    cap = svg_of(text)
    inbar = [t["text"] for t in cap.texts
             if t["attrs"].get("class") == "cbs-inbar"]
    assert "2" in inbar and "3" in inbar


def test_narrow_segment_has_no_inbar_label_but_still_has_a_title():
    rows = [{"suite": "s", "component": "big", "cost_per_1k_usd": 100.0},
            {"suite": "s", "component": "tiny", "cost_per_1k_usd": 0.1}]
    p = stack(rows)
    text = render(p, DEFAULT_TITLE, 820, 34)
    cap = svg_of(text)
    inbar = [t["text"] for t in cap.texts
             if t["attrs"].get("class") == "cbs-inbar"]
    assert inbar == ["100"]
    titles = [r["title"] for r in cap.rects
              if r["attrs"].get("fill", "").startswith("url(#cbs-p")]
    assert any("tiny" in t for t in titles)


def test_label_threshold_constant_is_the_documented_value():
    assert MIN_LABEL_W == 30.0


def test_every_segment_title_carries_suite_component_cost_and_share():
    p = stack(ROWS)
    text = render(p, DEFAULT_TITLE, 820, 34)
    cap = svg_of(text)
    titles = [r["title"] for r in cap.rects
              if r["attrs"].get("fill", "").startswith("url(#cbs-p")
              and r["attrs"].get("class") is None]   # bars only
    assert len(titles) == 3          # zero-cost segments draw no rect
    for t in titles:
        assert "s1" in t or "s2" in t
        assert "$" in t and "% of suite" in t


def test_zero_cost_segment_draws_no_rect_but_is_in_the_legend():
    p = stack(ROWS)
    text = render(p, DEFAULT_TITLE, 820, 34)
    cap = svg_of(text)
    bar_rects = [r for r in cap.rects
                 if r["attrs"].get("fill", "").startswith("url(#cbs-p")
                 and r["attrs"].get("class") is None]
    assert len(bar_rects) == 3
    legend = [t["text"] for t in cap.texts
              if t["attrs"].get("class") == "cbs-legend"]
    assert len(legend) == 2


def test_labelled_segments_carry_a_flat_backing_plate():
    p = stack(ROWS)
    cap = svg_of(render(p, DEFAULT_TITLE, 820, 34))
    halos = [r for r in cap.rects if r["attrs"].get("class") == "cbs-halo"]
    # one plate per in-bar label; flat segment colour, never a pattern
    assert len(halos) == 3
    assert all(h["attrs"]["fill"].startswith("#") for h in halos)
    assert all(h["attrs"]["fill"] in PALETTE for h in halos)
    assert all(h["attrs"]["width"] != "" for h in halos)


def test_suite_total_is_printed_at_the_bar_end():
    p = stack(ROWS)
    text = render(p, DEFAULT_TITLE, 820, 34)
    cap = svg_of(text)
    totals = [t["text"] for t in cap.texts
              if t["attrs"].get("class") == "cbs-total"]
    assert totals == ["$5", "$1"]


# ---------------------------------------------------------------- pattern


def test_one_pattern_per_component():
    p = stack(ROWS)
    cap = svg_of(render(p, DEFAULT_TITLE, 820, 34))
    ids = sorted(x["id"] for x in cap.patterns)
    assert ids == ["cbs-p0", "cbs-p1"]


def test_pattern_kinds_and_palette_cycle():
    assert len(PATTERNS) == len(PALETTE) == 6
    rows = [{"suite": "s", "component": f"c{i}", "cost_per_1k_usd": 1.0}
            for i in range(8)]
    p = stack(rows)
    cap = svg_of(render(p, DEFAULT_TITLE, 820, 34))
    assert len(cap.patterns) == 8
    text = render(p, DEFAULT_TITLE, 820, 34)
    # the 7th and 8th components wrap onto pattern 0 / 1 again
    assert text.count('id="cbs-p6"') == 1


def test_every_segment_uses_a_pattern_fill_not_a_flat_colour():
    p = stack(ROWS)
    text = render(p, DEFAULT_TITLE, 820, 34)
    cap = svg_of(text)
    # bars and legend swatches reference a pattern; the 6x6 tiles inside
    # <defs> and the class="cbs-halo" label plates are flat (asserted
    # separately).
    drawn = [r for r in cap.rects
             if r["attrs"].get("class") in (None, "cbs-swatch")
             and r["attrs"].get("height") != "6"]
    assert drawn and all(
        r["attrs"].get("fill", "").startswith("url(#cbs-p") for r in drawn)
    tiles = [r for r in cap.rects if r["attrs"].get("height") == "6"]
    assert tiles and all(
        r["attrs"].get("fill", "").startswith("#") for r in tiles)


def test_legend_has_a_swatch_and_a_text_label_per_component():
    rows, _ = read_csv(EXAMPLE)
    p = stack(rows)
    cap = svg_of(render(p, DEFAULT_TITLE, 820, 34))
    legend = [t["text"] for t in cap.texts
              if t["attrs"].get("class") == "cbs-legend"]
    assert len(legend) == 5
    assert legend[0].startswith("input_tokens — $")
    swatches = [r for r in cap.rects
                if r["attrs"].get("class") == "cbs-swatch"]
    assert len(swatches) == 5
    assert all(r["attrs"]["fill"].startswith("url(#cbs-p")
               for r in swatches)


# --------------------------------------------------------------- document


def test_document_structure():
    p = stack(ROWS)
    text = render(p, DEFAULT_TITLE, 820, 34)
    cap = svg_of(text)
    assert text.startswith('<figure class="cbs-wrap">')
    assert text.rstrip().endswith("</figure>")
    assert "figcaption" in cap.tags and "desc" in cap.tags
    assert len(cap.svgs) == 1
    assert cap.svgs[0]["role"] == "img"
    assert "aria-label" in cap.svgs[0]
    titles = [t["text"] for t in cap.texts if t["kind"] == "title"]
    assert DEFAULT_TITLE in titles


def test_figcaption_carries_the_census():
    rows, _ = read_csv(EXAMPLE)
    p = stack(rows)
    text = render(p, DEFAULT_TITLE, 820, 34)
    assert "4 suites · 5 components · $76.1 per 1,000 items" in text
    assert "top suite adversarial-redteam ($32.4)" in text


def test_singular_plural_is_correct():
    p = stack([{"suite": "s", "component": "a", "cost_per_1k_usd": 1.0}])
    text = render(p, DEFAULT_TITLE, 820, 34)
    assert "1 suite · 1 component ·" in text


def test_class_prefix_is_cbs():
    p = stack(ROWS)
    text = render(p, DEFAULT_TITLE, 820, 34)
    for cls in ("cbs-wrap", "cbs-tick", "cbs-axis", "cbs-alabel", "cbs-row",
                "cbs-inbar", "cbs-total", "cbs-legend"):
        assert cls in text


def test_zero_external_law():
    rows, _ = read_csv(EXAMPLE)
    text = render(stack(rows), DEFAULT_TITLE, 820, 34)
    assert "http://" not in text and "https://" not in text
    assert "xmlns" not in text
    assert "<script" not in text and "<link" not in text
    assert "src=" not in text


def test_all_text_is_escaped():
    rows = [{"suite": "<script>x</script>", "component": "a&b",
             "cost_per_1k_usd": 1.0}]
    text = render(stack(rows), DEFAULT_TITLE, 820, 34)
    assert "<script>x</script>" not in text
    assert "&lt;script&gt;" in text
    assert "a&amp;b" in text


def test_title_override():
    p = stack(ROWS)
    text = render(p, "T-OVERRIDE", 820, 34)
    assert "<title>T-OVERRIDE</title>" in text
    assert "T-OVERRIDE" in text


def test_determinism_byte_identical():
    rows, _ = read_csv(EXAMPLE)
    p = stack(rows)
    assert render(p, DEFAULT_TITLE, 820, 34) == render(
        p, DEFAULT_TITLE, 820, 34)


def test_empty_render_still_a_valid_figure():
    text = render(stack([]), DEFAULT_TITLE, 820, 34)
    assert text.startswith('<figure class="cbs-wrap">')
    assert "0 suites · 0 components" in text
    assert "</figure>" in text


# --------------------------------------------------------------------- CLI


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def test_cli_rc_zero_on_the_fixture(tmp_path):
    p = run(str(EXAMPLE), "--out", str(tmp_path / "s.html"))
    assert p.returncode == 0
    assert (tmp_path / "s.html").exists()


def test_cli_stdout_by_default():
    p = run(str(EXAMPLE))
    assert p.returncode == 0
    assert p.stdout.startswith('<figure class="cbs-wrap">')


def test_cli_rc_one_on_missing_file(tmp_path):
    assert run(str(tmp_path / "nope.csv")).returncode == 1


def test_cli_rc_one_on_csv_law_violation(tmp_path):
    bad = write_csv(tmp_path, "suite,component,cost_per_1k_usd\ns,a,-1\n")
    p = run(str(bad))
    assert p.returncode == 1
    assert "row 1" in p.stderr


def test_cli_rc_two_on_argparse_error():
    assert run().returncode == 2


def test_cli_rc_one_on_absurd_geometry(tmp_path):
    p = run(str(EXAMPLE), "--width", "10")
    assert p.returncode == 1
    assert ">= 400" in p.stderr


def test_cli_json_payload_shape():
    p = run(str(EXAMPLE), "--json")
    assert p.returncode == 0
    d = json.loads(p.stdout)
    assert d["n_suites"] == 4 and d["n_components"] == 5
    assert d["csv"].endswith("cost_breakdown_stacked_bar_example.csv")
    assert sum(d["component_totals"].values()) == pytest.approx(
        d["grand_total"])
    assert set(d["suites"][0]) == {"suite", "total", "shares", "segments"}


def test_cli_title_override(tmp_path):
    p = run(str(EXAMPLE), "--title", "T-CLI")
    assert "T-CLI" in p.stdout


def test_cli_rerun_is_byte_identical(tmp_path):
    out = tmp_path / "s.html"
    run(str(EXAMPLE), "--out", str(out))
    first = out.read_bytes()
    run(str(EXAMPLE), "--out", str(out))
    assert out.read_bytes() == first


def test_required_cols_constant():
    assert REQUIRED_COLS == {"suite", "component", "cost_per_1k_usd"}
