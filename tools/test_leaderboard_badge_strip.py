"""Wave 108 pins — tools/leaderboard_badge_strip.py (synthetic ranking KPIs ->
accessible dark-theme inline-SVG badge pills, JSON -> HTML, zero CDN).

Laws pinned: SCHEMA (the exact schema string; title a non-blank string; a
non-empty list of dicts); BLAME (structural failures — bad json, a non-dict
payload, a blank/non-string title, absent/empty badges — blame "-"; a wrong
schema blames the value that arrived; every per-badge failure blames "b<N>" or
"b<N>:<field>", and the FIRST failure in the fixed order label -> value -> rank
-> tone -> length wins, so one bad badge cannot produce three violations);
RANK (an integer >= 1; a MISSING rank is LEGAL and produces the
`unranked_badge` finding, while 0 / a bool / a string / a float is a
violation); TONE (four names; an unknown or non-string tone is a violation,
never a silent default, while a MISSING tone defaults to `neutral` and produces
NO finding); ORDER (input order is rendered order; rank is display text and
never sorts); WIDTH (segment px = 2*PAD_X + CHAR_W per character, pill =
label_w + value_w, strip = sum(pill) + GAP*(n-1), svg = strip + 2*PAD, and the
first pill starts at x = PAD so the padding is real on BOTH sides — asserted
against the measured numbers, never a frozen constant); OVER-WIDE FAILS CLOSED
(a strip wider than MAX_W is a violation blamed with the measured width and
nothing is rendered); FINDINGS (single_badge / unranked_badge / duplicate_label
in that fixed order, rc 1, the strip still rendered); DISPLAY-TITLE law (a
pill's <title> is "#N LABEL — VALUE (tone)": strictly richer than the visible
label, never a bare repeat); A11Y (role="img" + aria-labelledby pointing at a
<title> FIRST and a <desc> SECOND; the <desc> enumerating every badge with its
rank, value and tone word; a <title> inside every pill; a <figcaption> as the
figure's FIRST child disclosing the input-order and width-estimation laws);
CONTRAST (every tone's value text measured at >= 4.5:1 and every tone against
the canvas at >= 3:1 by the WCAG relative-luminance formula, recomputed here,
not read off a hex string); ESCAPE (& < > " escaped, and the escaped text
round-trips through an HTML parser back to the original string); ZERO EXTERNAL
(not one "http" in the document except the SVG xmlns; every url(#...) resolves
to an id in the same document; clip ids unique and sequential; no <link>,
<script>, src= or @import); NO LEAK (no tool path, no example path, no "runs/",
no home dir in the HTML); DETERMINISM (two renders byte-identical); rc 0 clean /
1 findings / 2 violation.

NOTE ON THE TREE PARSER: html.parser LOWERCASES tag names, so the SVG's
<clipPath> is queried as "clippath" below; attribute VALUES keep their case.

Search grounding (live URLs, ops/research/search_hub.py):
https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html — 4.5:1 for
normal text, 3:1 for large text and for non-text UI components.
https://getwcag.com/en/contrast-checker — the same two thresholds restated.
Both are recomputed below by _lin()/contrast(), not asserted from constants.
"""

from __future__ import annotations

import json
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

from leaderboard_badge_strip import (
    C_CANVAS,
    C_LABEL_BG,
    C_LABEL_TEXT,
    C_VALUE_TEXT,
    CHAR_W,
    GAP,
    H,
    MAX_TEXT,
    MAX_W,
    PAD,
    PAD_X,
    RX,
    SCHEMA,
    TONES,
    caption_text,
    desc_text,
    envelope,
    fit_violation,
    label_text,
    layout,
    main,
    parse_input,
    pill_title,
    render_html,
    seg_width,
)

TOOL = Path(__file__).with_name("leaderboard_badge_strip.py")
EXAMPLE = Path(__file__).with_name("leaderboard_badge_strip_example.json")

TITLE = "Eval leaderboard — fixture strip"


# --------------------------------------------------------------------- fixtures
def badge(label="judge accuracy", value="94.6%", rank=1, tone="good", **extra):
    """A JSON-shaped badge entry (rank/tone omitted when None)."""
    entry: dict = {"label": label, "value": value}
    if rank is not None:
        entry["rank"] = rank
    if tone is not None:
        entry["tone"] = tone
    entry.update(extra)
    return entry


def row(label="judge accuracy", value="94.6%", rank=1, tone="good"):
    """A PARSED row: all four keys always present, as parse_input emits."""
    return {"label": label, "value": value, "rank": rank, "tone": tone}


def doc(*badges, **over):
    payload = {"schema": SCHEMA, "title": TITLE,
               "badges": list(badges) or [badge(), badge("grounding", "88.2%", 2)]}
    payload.update(over)
    return payload


def spec_of(payload):
    spec, violations, findings = parse_input(json.dumps(payload))
    assert violations == [], violations
    return spec, findings


def html_of(payload):
    spec, _findings = spec_of(payload)
    return render_html(spec, layout(spec["badges"]))


# ------------------------------------------------------------------ tree parser
class Node:
    __slots__ = ("tag", "attrs", "kids", "text")

    def __init__(self, tag, attrs):
        self.tag = tag
        self.attrs = dict(attrs)
        self.kids: list[Node] = []
        self.text: list[str] = []


class Tree(HTMLParser):
    VOID = frozenset({"rect", "br", "meta", "link", "img", "input", "hr",
                      "use", "path", "line", "circle", "area", "col",
                      "embed", "source", "track", "wbr"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", ())
        self.stack = [self.root]
        self.nodes: list[Node] = []

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].kids.append(node)
        self.nodes.append(node)
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].kids.append(node)
        self.nodes.append(node)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        self.stack[-1].text.append(data)


def tree_of(markup):
    tree = Tree()
    tree.feed(markup)
    tree.close()
    return tree


def has_class(node, name):
    return name in node.attrs.get("class", "").split()


def nodes_of(tree, tag, **attr):
    return [n for n in tree.nodes
            if n.tag == tag
            and all(n.attrs.get(k) == v for k, v in attr.items())]


def tagged(tree, tag, **attr):
    """Nodes of `tag` whose class attribute list contains every `cls=` name."""
    classes = attr.pop("cls", ())
    if isinstance(classes, str):
        classes = (classes,)
    out = [n for n in tree.nodes if n.tag == tag]
    for name in classes:
        out = [n for n in out if has_class(n, name)]
    return [n for n in out
            if all(n.attrs.get(k) == v for k, v in attr.items())]


def text_of(node):
    return "".join(node.text).strip()


def find_one(tree, tag, **attr):
    hits = tagged(tree, tag, **attr)
    assert len(hits) == 1, "expected exactly one <%s %s>, got %d" % (
        tag, attr, len(hits))
    return hits[0]


def run_cli(tmp_path, *argv):
    return subprocess.run([sys.executable, str(TOOL), *argv], cwd=tmp_path,
                          capture_output=True, text=True, timeout=120)


def run_example(tmp_path, *argv):
    return run_cli(tmp_path, str(EXAMPLE), *argv)


# ------------------------------------------------------------------- contrast
def _lin(channel):
    c = channel / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def contrast(fg, bg):
    """WCAG 2.x contrast ratio between two #rrggbb colours."""
    def lum(hexs):
        h = hexs.lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
        return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)

    a, b = lum(fg), lum(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


# ------------------------------------------------------------- schema & blame
def test_example_is_valid_and_reports_its_finding():
    payload = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    spec, violations, findings = parse_input(json.dumps(payload))
    assert violations == []
    assert len(spec["badges"]) == 6
    assert findings == ["unranked_badge"]


def test_schema_must_be_the_exact_string():
    for bad in ("leaderboard/v0", "", "L3", None):
        _spec, v, _f = parse_input(json.dumps(doc(schema=bad)))
        assert v == [("bad_schema", str(bad))], (bad, v)


def test_absent_schema_is_blamed_as_dash_but_a_null_schema_as_none():
    payload = doc()
    del payload["schema"]
    _spec, v, _f = parse_input(json.dumps(payload))
    assert v == [("bad_schema", "-")]


def test_title_must_be_a_non_blank_string_and_blames_dash():
    for bad in ("", "   ", 7, None):
        _spec, v, _f = parse_input(json.dumps(doc(title=bad)))
        assert v == [("bad_title", "-")], (bad, v)


def test_missing_title_is_blamed_as_dash():
    payload = doc()
    del payload["title"]
    _spec, v, _f = parse_input(json.dumps(payload))
    assert v == [("bad_title", "-")]


@pytest.mark.parametrize("bad", [[], "nope", {}, 0, None])
def test_badges_must_be_a_non_empty_list_and_blame_dash(bad):
    _spec, v, _f = parse_input(json.dumps(doc(badges=bad)))
    assert v == [("bad_badges", "-")]


@pytest.mark.parametrize("bad", ["accuracy", 1, None, ["x"]])
def test_every_entry_must_be_a_dict_blamed_by_index(bad):
    _spec, v, _f = parse_input(json.dumps(doc(badges=[bad, badge()])))
    assert v == [("bad_entry", "b1")]


@pytest.mark.parametrize("bad", ["", "   ", 7, None])
def test_blank_or_non_string_label_is_a_violation(bad):
    _spec, v, _f = parse_input(json.dumps(doc(badge(label=bad))))
    assert v == [("bad_label", "b1")]


@pytest.mark.parametrize("bad", ["", "   ", 7, None])
def test_blank_or_non_string_value_is_a_violation(bad):
    _spec, v, _f = parse_input(json.dumps(doc(badge(value=bad))))
    assert v == [("bad_value", "b1")]


@pytest.mark.parametrize("bad", [0, -1, True, "1", 1.5])
def test_rank_must_be_an_integer_at_least_one(bad):
    _spec, v, _f = parse_input(json.dumps(doc(badge(rank=bad))))
    assert v == [("bad_rank", "b1")]


def test_missing_rank_is_legal_and_is_a_finding_after_single_badge():
    _spec, v, findings = parse_input(json.dumps(doc(badge(rank=None))))
    assert v == []
    assert findings == ["single_badge", "unranked_badge"]


def test_missing_tone_defaults_to_neutral_and_is_not_a_finding():
    entry = {"label": "accuracy", "value": "94.6%", "rank": 1}
    spec, v, findings = parse_input(json.dumps(doc(badges=[entry])))
    assert v == []
    assert findings == ["single_badge"]  # only the one-badge finding
    assert spec["badges"][0]["tone"] == "neutral"


@pytest.mark.parametrize("bad", ["great", "", "GOOD", 7, None])
def test_unknown_tone_is_a_violation_not_a_silent_default(bad):
    entry = {"label": "accuracy", "value": "94.6%", "rank": 1, "tone": bad}
    _spec, v, _f = parse_input(json.dumps(doc(badges=[entry])))
    assert v == [("bad_tone", "b1:%s" % (bad,))]


def test_first_failure_wins_so_one_badge_is_blamed_once():
    _spec, v, _f = parse_input(json.dumps(
        doc(badge(label="", value="", rank=0, tone="great"))))
    assert v == [("bad_label", "b1")]


def test_blame_identifies_the_one_based_index_of_the_bad_entry():
    _spec, v, _f = parse_input(json.dumps(
        doc(badge(), badge("grounding", "88.2%", 2), badge(rank=0))))
    assert v == [("bad_rank", "b3")]


@pytest.mark.parametrize("field", ["label", "value"])
def test_text_over_the_limit_is_a_violation_and_the_limit_is_legal(field):
    over = "x" * (MAX_TEXT + 1)
    _spec, v, _f = parse_input(json.dumps(doc(badge(**{field: over}))))
    assert v == [("text_too_long", "b1:%s" % field)]
    _spec2, v2, _f2 = parse_input(
        json.dumps(doc(badge(**{field: "x" * MAX_TEXT}))))
    assert v2 == []


def test_a_non_dict_json_payload_is_a_schema_violation():
    _spec, v, _f = parse_input(json.dumps([1, 2]))
    assert v == [("bad_schema", "-")]


def test_unparseable_json_is_a_violation_blamed_as_dash():
    spec, v, f = parse_input("not json at all")
    assert spec is None
    assert v == [("bad_input_json", "-")]
    assert f == []


def test_violations_short_circuit_the_findings():
    _spec, v, f = parse_input(json.dumps(doc(badge(rank=0), badge(rank=None))))
    assert v == [("bad_rank", "b1")]
    assert f == []


def test_single_badge_is_a_finding_not_a_violation():
    _spec, v, findings = parse_input(json.dumps(doc(badge())))
    assert v == []
    assert findings == ["single_badge"]


def test_duplicate_labels_are_a_finding():
    _spec, v, findings = parse_input(json.dumps(
        doc(badge("accuracy", "94.6%", 1), badge("accuracy", "88.2%", 2))))
    assert v == []
    assert findings == ["duplicate_label"]


def test_findings_come_back_in_the_fixed_order():
    _spec, v, findings = parse_input(json.dumps(
        doc(badge("accuracy", "94.6%", None), badge("accuracy", "88.2%", 2))))
    assert v == []
    assert findings == ["unranked_badge", "duplicate_label"]


# ----------------------------------------------------------------- display law
def test_label_text_prefixes_the_one_based_rank():
    assert label_text(row(rank=1)) == "#1 judge accuracy"
    assert label_text(row(rank=12)) == "#12 judge accuracy"


def test_label_text_without_a_rank_is_the_bare_label():
    assert label_text(row(rank=None)) == "judge accuracy"


def test_pill_title_is_strictly_richer_than_the_visible_label():
    entry = row()
    title = pill_title(entry)
    assert title == "#1 judge accuracy — 94.6% (good)"
    assert title != entry["label"]          # never a bare repeat
    for part in ("94.6%", "good", "#1"):
        assert part in title


def test_pill_title_without_a_rank_omits_the_prefix_but_keeps_the_tone():
    assert pill_title(row("preview bench", "TBD", None, "neutral")) == \
        "preview bench — TBD (neutral)"


def test_desc_enumerates_every_badge_with_rank_value_and_tone():
    spec, _f = spec_of(doc(badge("judge accuracy", "94.6%", 1, "good"),
                           badge("grounding", "88.2%", 2, "warn"),
                           badge("preview bench", "TBD", None, "neutral")))
    assert desc_text(spec) == ("#1 judge accuracy: 94.6% (good); "
                               "#2 grounding: 88.2% (warn); "
                               "preview bench: TBD (neutral)")


def test_caption_discloses_the_input_order_and_width_estimation_laws():
    spec, _f = spec_of(doc())
    lay = layout(spec["badges"])
    text = caption_text(spec, lay)
    assert text.startswith(TITLE)
    assert "INPUT order" in text
    assert "never re-sorts" in text
    assert ("estimated at %.1fpx per character" % CHAR_W) in text
    assert ("strip %.1fpx wide" % lay["strip_w"]) in text


# ------------------------------------------------------------------- width law
def test_seg_width_is_padding_plus_a_fixed_advance_per_character():
    assert seg_width("abc") == pytest.approx(2 * PAD_X + 3 * CHAR_W)
    assert seg_width("") == pytest.approx(2 * PAD_X)
    assert seg_width("#1 accuracy") == pytest.approx(
        2 * PAD_X + len("#1 accuracy") * CHAR_W)


def test_pill_width_is_the_sum_of_its_two_segments():
    spec, _f = spec_of(doc())
    lay = layout(spec["badges"])
    pill = lay["pills"][0]
    assert pill["w"] == pytest.approx(
        seg_width(label_text(spec["badges"][0]))
        + seg_width(spec["badges"][0]["value"]))
    assert pill["label_w"] + pill["value_w"] == pytest.approx(pill["w"])


def test_the_rank_prefix_is_paid_for_in_the_width():
    ranked = layout([row(rank=1)])
    bare = layout([row(rank=None)])
    delta = ranked["pills"][0]["w"] - bare["pills"][0]["w"]
    assert delta == pytest.approx(3 * CHAR_W)  # "#1 " is three characters


def test_strip_width_deducts_the_final_gap():
    spec, _f = spec_of(doc(badge(), badge("b", "x", 2), badge("c", "y", 3)))
    lay = layout(spec["badges"])
    total = sum(p["w"] for p in lay["pills"]) + GAP * (len(lay["pills"]) - 1)
    assert lay["strip_w"] == pytest.approx(total)


def test_a_single_badge_strip_has_no_gap():
    lay = layout([row()])
    assert lay["strip_w"] == pytest.approx(lay["pills"][0]["w"])


def test_svg_width_adds_both_paddings():
    spec, _f = spec_of(doc())
    lay = layout(spec["badges"])
    assert lay["svg_w"] == pytest.approx(lay["strip_w"] + 2 * PAD)


def test_every_pill_starts_at_the_left_padding_and_offsets_by_gap():
    spec, _f = spec_of(doc(badge(), badge("b", "x", 2), badge("c", "y", 3)))
    lay = layout(spec["badges"])
    assert lay["pills"][0]["x"] == pytest.approx(PAD)
    for prev, cur in zip(lay["pills"], lay["pills"][1:]):
        assert cur["x"] == pytest.approx(prev["x"] + prev["w"] + GAP)


def test_the_rendered_document_uses_those_absolute_x_values():
    payload = doc(badge(), badge("b", "x", 2))
    spec, _f = spec_of(payload)
    lay = layout(spec["badges"])
    tree = tree_of(html_of(payload))
    labels = tagged(tree, "rect", cls="lbs-label")
    values = tagged(tree, "rect", cls="lbs-value")
    assert len(labels) == 2 and len(values) == 2
    assert float(labels[0].attrs["x"]) == pytest.approx(lay["pills"][0]["x"])
    assert float(labels[0].attrs["x"]) == pytest.approx(PAD)
    assert float(values[0].attrs["x"]) == pytest.approx(
        lay["pills"][0]["x"] + lay["pills"][0]["label_w"])
    assert float(values[1].attrs["x"]) == pytest.approx(
        lay["pills"][1]["x"] + lay["pills"][1]["label_w"])


def test_pill_radius_is_a_true_half_height_pill():
    assert RX == pytest.approx(H / 2)


def test_every_segment_and_clip_spans_the_pinned_height():
    tree = tree_of(html_of(doc(badge())))
    segs = tagged(tree, "rect", cls="lbs-seg")
    assert len(segs) == 2
    for seg in segs:
        assert seg.attrs["y"] == "0.0"
        assert float(seg.attrs["height"]) == pytest.approx(H)
    clip = find_one(tree, "clippath").kids[0]
    assert clip.attrs["y"] == "0.0"
    assert float(clip.attrs["height"]) == pytest.approx(H)
    assert float(clip.attrs["rx"]) == pytest.approx(RX)


def test_over_wide_strips_fail_closed_with_the_measured_width():
    payload = doc(*[badge("injection attack success rate across many suites",
                          "12.5%", i + 1) for i in range(24)])
    spec, v, _f = parse_input(json.dumps(payload))
    assert v == []  # parse passes; the FIT law is a separate, measured check
    lay = layout(spec["badges"])
    assert lay["svg_w"] > MAX_W
    assert fit_violation(lay) == [("too_wide", "%.1f" % lay["svg_w"])]
    assert fit_violation(layout([row()])) == []


def test_the_example_strip_fits_the_canvas():
    payload = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    spec, _f = spec_of(payload)
    lay = layout(spec["badges"])
    assert lay["svg_w"] <= MAX_W
    assert fit_violation(lay) == []


# ------------------------------------------------------------------ render law
def test_figure_is_accessible_and_labelled_by_title_then_desc():
    tree = tree_of(html_of(doc()))
    svg = find_one(tree, "svg")
    assert svg.attrs["role"] == "img"
    ids = svg.attrs["aria-labelledby"].split()
    assert len(ids) == 2
    title = find_one(tree, "title", id="lbs-t")
    desc = find_one(tree, "desc", id="lbs-d")
    assert ids[0] == title.attrs["id"]
    assert ids[1] == desc.attrs["id"]
    assert svg.kids[0] is title and svg.kids[1] is desc


def test_title_and_desc_carry_the_document_title_and_the_enumeration():
    payload = doc(badge("judge accuracy", "94.6%", 1, "good"))
    tree = tree_of(html_of(payload))
    assert text_of(find_one(tree, "title", id="lbs-t")) == payload["title"]
    assert text_of(find_one(tree, "desc", id="lbs-d")) == desc_text(
        spec_of(payload)[0])


def test_figcaption_is_the_figures_first_child():
    payload = doc()
    tree = tree_of(html_of(payload))
    figure = find_one(tree, "figure")
    assert [k.tag for k in figure.kids][:2] == ["figcaption", "svg"]
    spec, _f = spec_of(payload)
    assert text_of(figure.kids[0]) == caption_text(
        spec, layout(spec["badges"]))


def test_every_pill_is_a_group_with_a_richer_title_tooltip():
    payload = doc(badge("judge accuracy", "94.6%", 1, "good"),
                  badge("grounding", "88.2%", 2, "warn"))
    tree = tree_of(html_of(payload))
    pills = nodes_of(tree, "g", **{"class": "lbs-pill"})
    assert len(pills) == 2
    for i, pill in enumerate(pills):
        titles = [k for k in pill.kids if k.tag == "title"]
        assert len(titles) == 1
        assert text_of(titles[0]) == pill_title(payload["badges"][i])


def test_clip_paths_are_unique_sequential_and_local():
    tree = tree_of(html_of(doc(badge(), badge("b", "x", 2))))
    clips = nodes_of(tree, "clippath")
    assert [c.attrs["id"] for c in clips] == ["lbs-clip-1", "lbs-clip-2"]
    ids = {c.attrs["id"] for c in clips}
    for node in tree.nodes:
        ref = node.attrs.get("clip-path")
        if ref:
            assert ref.startswith("url(#") and ref.endswith(")")
            assert ref[5:-1] in ids


def test_clip_geometry_matches_the_pill_it_clips():
    payload = doc(badge("judge accuracy", "94.6%", 1, "good"))
    spec, _f = spec_of(payload)
    lay = layout(spec["badges"])
    tree = tree_of(html_of(payload))
    pill = lay["pills"][0]
    clip = find_one(tree, "clippath").kids[0]
    assert float(clip.attrs["x"]) == pytest.approx(pill["x"])
    assert float(clip.attrs["width"]) == pytest.approx(pill["w"])


def test_label_panel_paints_the_pinned_colour_and_the_value_segment_the_tone():
    payload = doc(badge("judge accuracy", "94.6%", 1, "good"))
    tree = tree_of(html_of(payload))
    assert find_one(tree, "rect", cls="lbs-label").attrs["fill"] == C_LABEL_BG
    assert find_one(tree, "rect", cls="lbs-value").attrs["fill"] == TONES["good"]
    payload2 = doc(badge("judge accuracy", "94.6%", 1, "bad"))
    tree2 = tree_of(html_of(payload2))
    assert find_one(tree2, "rect", cls="lbs-value").attrs["fill"] == TONES["bad"]


def test_value_text_is_the_palette_dark_colour_on_every_tone():
    assert C_VALUE_TEXT == C_CANVAS  # the darkest colour in the palette
    for tone in TONES:
        tree = tree_of(html_of(doc(badge("accuracy", "94.6%", 1, tone))))
        hit = [t for t in nodes_of(tree, "text") if text_of(t) == "94.6%"]
        assert len(hit) == 1
        assert hit[0].attrs["fill"] == C_VALUE_TEXT, tone


def test_label_text_is_the_pinned_light_colour():
    tree = tree_of(html_of(doc()))
    hit = tagged(tree, "text", cls="lbs-label-text")
    assert len(hit) == 2
    for node in hit:
        assert node.attrs["fill"] == C_LABEL_TEXT


def test_input_order_is_render_order_and_rank_never_sorts_it():
    payload = doc(badge("third", "c", 3), badge("first", "a", 1),
                  badge("second", "b", 2))
    tree = tree_of(html_of(payload))
    labels = [text_of(t) for t in nodes_of(tree, "text")
              if text_of(t).startswith("#")]
    assert labels == ["#3 third", "#1 first", "#2 second"]


def test_ampersand_angle_and_quote_survive_the_escape_round_trip():
    payload = doc(badge('a <b> & "quoted"', "100%", 1))
    markup = html_of(payload)
    assert "&lt;b&gt;" in markup and "&amp;" in markup and "&quot;" in markup
    tree = tree_of(markup)
    labels = [text_of(t) for t in nodes_of(tree, "text") if "a <b>" in text_of(t)]
    assert labels == ['#1 a <b> & "quoted"']


def test_zero_external_references_and_a_dark_canvas():
    markup = html_of(doc())
    assert markup.count("http") == 1  # the SVG xmlns only
    assert "xmlns=" in markup
    for banned in ("<link", "<script", "src=", "@import"):
        assert banned not in markup
    tree = tree_of(markup)
    assert find_one(tree, "rect", cls="lbs-canvas").attrs["fill"] == C_CANVAS


def test_no_path_or_home_leak_in_the_document():
    markup = html_of(doc())
    for banned in (str(TOOL), str(EXAMPLE), "runs/", str(Path.home())):
        assert banned not in markup


def test_render_is_deterministic():
    payload = doc(badge(), badge("b", "x", 2))
    assert html_of(payload) == html_of(payload)


# -------------------------------------------------------------------- envelope
def test_envelope_records_the_tool_schema_title_and_input_path():
    spec, _f = spec_of(doc())
    env = envelope(spec, layout(spec["badges"]), [], [], "in/strip.json")
    assert env["tool"] == "leaderboard_badge_strip.py"
    assert env["input"] == "in/strip.json"
    assert env["schema"] == SCHEMA
    assert env["title"] == TITLE
    assert [b["label"] for b in env["badges"]] == ["judge accuracy", "grounding"]
    assert env["findings"] == [] and env["violations"] == []


def test_envelope_layout_is_none_when_something_is_wrong():
    env = envelope(None, None, [("bad_badges", "-")], [], "x.json")
    assert env["layout"] is None
    assert env["badges"] == []
    assert env["title"] is None
    assert env["violations"] == [{"kind": "bad_badges", "blame": "-"}]


def test_envelope_pill_widths_are_rounded_to_one_decimal():
    spec, _f = spec_of(doc())
    lay = layout(spec["badges"])
    env = envelope(spec, lay, [], [], "x.json")
    widths = env["layout"]["pill_widths"]
    assert len(widths) == 2
    for w, pill in zip(widths, lay["pills"]):
        assert w == pytest.approx(round(pill["w"], 1), abs=0.05)
    assert env["layout"]["max_w"] == MAX_W
    assert env["layout"]["char_w"] == CHAR_W


# -------------------------------------------------------------------- contrast
def test_every_tone_value_text_meets_wcag_aa_on_its_tone():
    for tone, bg in TONES.items():
        assert contrast(C_VALUE_TEXT, bg) >= 4.5, tone


def test_label_text_meets_wcag_aa_on_the_label_panel():
    assert contrast(C_LABEL_TEXT, C_LABEL_BG) >= 4.5


def test_every_tone_is_at_least_three_to_one_against_the_canvas():
    for tone, bg in TONES.items():
        assert contrast(bg, C_CANVAS) >= 3.0, tone


# -------------------------------------------------------------------------- CLI
def test_cli_default_input_is_the_committed_example(tmp_path):
    proc = run_cli(tmp_path, "--out", str(tmp_path / "out"))
    assert proc.returncode == 1  # the example carries one finding
    assert "<figure" in proc.stdout
    out = tmp_path / "out"
    assert (out / "strip.html").read_text(encoding="utf-8") == proc.stdout
    assert json.loads((out / "results.json").read_text(encoding="utf-8"))


def test_cli_out_writes_both_artifacts(tmp_path):
    proc = run_example(tmp_path, "--out", str(tmp_path / "d"))
    assert proc.returncode == 1
    assert (tmp_path / "d" / "strip.html").exists()
    payload = json.loads((tmp_path / "d" / "results.json").read_text("utf-8"))
    assert len(payload["badges"]) == 6
    assert payload["findings"] == ["unranked_badge"]


def test_cli_json_prints_the_envelope_and_still_writes_the_files(tmp_path):
    out = tmp_path / "j"
    proc = run_example(tmp_path, "--out", str(out), "--json")
    env = json.loads(proc.stdout)
    assert len(env["badges"]) == 6
    assert (out / "strip.html").exists()
    assert json.loads((out / "results.json").read_text("utf-8")) == env


def test_cli_title_override_beats_the_document_title(tmp_path):
    proc = run_example(tmp_path, "--out", str(tmp_path / "t"),
                       "--title", "Override title")
    assert proc.returncode == 1
    assert "Override title" in proc.stdout
    assert json.loads((tmp_path / "t" / "results.json").read_text("utf-8"))[
        "title"] == "Override title"


def test_cli_rc_zero_on_a_clean_finding_free_document(tmp_path):
    payload = doc(badge(), badge("grounding", "88.2%", 2),
                  badge("cost", "$0.03", 3, "warn"))
    src = tmp_path / "clean.json"
    src.write_text(json.dumps(payload), encoding="utf-8")
    proc = run_cli(tmp_path, str(src), "--out", str(tmp_path / "c"))
    assert proc.returncode == 0
    assert proc.stderr == ""
    env = json.loads((tmp_path / "c" / "results.json").read_text("utf-8"))
    assert env["findings"] == [] and env["violations"] == []


def test_cli_rc_two_on_a_violation_and_still_writes_the_envelope(tmp_path):
    payload = doc(badge(rank=0), badge("b", "x", 2))
    src = tmp_path / "bad.json"
    src.write_text(json.dumps(payload), encoding="utf-8")
    proc = run_cli(tmp_path, str(src), "--out", str(tmp_path / "b"))
    assert proc.returncode == 2
    assert "violation bad_rank b1" in proc.stderr
    assert "<figure" not in proc.stdout
    env = json.loads((tmp_path / "b" / "results.json").read_text("utf-8"))
    assert env["violations"] == [{"kind": "bad_rank", "blame": "b1"}]
    assert env["layout"] is None


def test_cli_missing_input_is_rc_two_usage(tmp_path):
    proc = run_cli(tmp_path, str(tmp_path / "nope.json"),
                   "--out", str(tmp_path / "m"))
    assert proc.returncode == 2
    assert "usage:" in proc.stderr


def test_cli_rc_two_when_the_strip_is_too_wide(tmp_path):
    payload = doc(*[badge("injection attack success rate across many suites",
                          "12.5%", i + 1) for i in range(24)])
    src = tmp_path / "wide.json"
    src.write_text(json.dumps(payload), encoding="utf-8")
    proc = run_cli(tmp_path, str(src), "--out", str(tmp_path / "w"))
    assert proc.returncode == 2
    assert "violation too_wide" in proc.stderr
    assert "<figure" not in proc.stdout


def test_main_is_callable_in_process(tmp_path, capsys):
    rc = main([str(EXAMPLE), "--json", "--out", str(tmp_path / "m")])
    captured = capsys.readouterr()
    assert rc == 1
    env = json.loads(captured.out)
    assert len(env["badges"]) == 6
    assert "finding unranked_badge" in captured.err
    assert (tmp_path / "m" / "strip.html").exists()


def test_stderr_names_every_finding(tmp_path):
    src = tmp_path / "two.json"
    src.write_text(json.dumps(doc(badge("accuracy", "94.6%", None),
                                  badge("accuracy", "88.2%", 2))),
                   encoding="utf-8")
    proc = run_cli(tmp_path, str(src), "--out", str(tmp_path / "f"))
    assert proc.returncode == 1
    assert "finding unranked_badge" in proc.stderr
    assert "finding duplicate_label" in proc.stderr