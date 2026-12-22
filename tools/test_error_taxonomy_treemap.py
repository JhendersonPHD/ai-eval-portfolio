#!/usr/bin/env python3
"""Pins for error_taxonomy_treemap.py - the dark-theme eval error-taxonomy treemap CLI.

Every pin re-derives its number from tools/error_taxonomy_example.json or parses it
back out of the emitted markup, so a broken layout, a broken area law, a broken
contrast claim or a silently dropped tile fails loudly. No frozen geometry, no
tautologies, no bare "it did not raise".

Run: pytest test_error_taxonomy_treemap.py -q
"""
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from error_taxonomy_treemap import (  # noqa: E402
    AA,
    ARTIFACT_METADATA_FIELDS,
    BG,
    BORDER,
    DIAG,
    HEIGHT,
    HTML_NAME,
    INPUT_SCHEMA,
    JSON_NAME,
    MUTED,
    NON_TEXT,
    PALETTE,
    RULE,
    SCHEMA,
    SVG_NAME,
    TEXT_LIGHT,
    WIDTH,
    EmptyTaxonomy,
    _contains,
    _overlaps,
    analyse,
    build_html,
    build_results,
    build_svg,
    load_doc,
    main,
    pick_text,
    rank,
    rel_lum,
    render_all,
    squarify,
    wcag_ratio,
)

EXAMPLE = HERE / "error_taxonomy_example.json"
RAW = json.loads(EXAMPLE.read_text())
TOOL = HERE / "error_taxonomy_treemap.py"
CHROME = {BG, TEXT_LIGHT, MUTED, BORDER, RULE, DIAG}


def local(tag):
    return tag.split("}")[-1] if "}" in tag else tag


def els(root, name):
    return [e for e in root.iter() if local(e.tag) == name]


def txt(el):
    return "".join(el.itertext()).strip()


def write_probe(tmp_path, payload, name="_probe.json"):
    p = tmp_path / name
    p.write_text(json.dumps(payload))
    return p


# ---------------------------------------------------------------- fixtures


@pytest.fixture(scope="module")
def doc():
    return load_doc(EXAMPLE)


@pytest.fixture(scope="module")
def res(doc):
    return analyse(doc)


@pytest.fixture(scope="module")
def svg(res):
    return build_svg(res)


@pytest.fixture(scope="module")
def root(svg):
    return ET.fromstring(svg)


@pytest.fixture(scope="module")
def html(res, svg):
    return build_html(res, svg)


# ------------------------------------------------------- schema and palette


def test_schema_constants():
    assert SCHEMA == "l3-portfolio/error-taxonomy-treemap/v1"
    assert INPUT_SCHEMA == "l3-portfolio/error-taxonomy/v1"
    assert RAW["schema"] == INPUT_SCHEMA


def test_artefact_names_and_canvas(res):
    assert (SVG_NAME, HTML_NAME, JSON_NAME) == ("treemap.svg", "index.html",
                                                "results.json")
    assert (res["width"], res["height"]) == (WIDTH, HEIGHT)
    assert WIDTH > 0 and HEIGHT > 0


def test_palette_is_twelve_wellformed_pairs():
    assert len(PALETTE) == 12
    assert all(re.fullmatch(r"#[0-9a-f]{6}", c) for pair in PALETTE for c in pair)
    # twelve distinct fills, so eight categories plus their children never share
    # a colour with their own parent
    assert len({f for f, _ in PALETTE}) == 12


def test_palette_holds_both_wcag_thresholds_on_its_own_terms():
    for fill, stroke in PALETTE:
        assert wcag_ratio(fill, TEXT_LIGHT) >= AA, fill
        assert wcag_ratio(stroke, BG) >= NON_TEXT, stroke


def test_wcag_math_is_the_real_formula():
    assert abs(wcag_ratio("#ffffff", "#000000") - 21.0) < 1e-9
    assert abs(rel_lum("#ffffff") - 1.0) < 1e-9
    assert abs(rel_lum("#000000") - 0.0) < 1e-9
    mid = rel_lum("#808080")
    assert 0.0 < mid < 1.0
    assert abs(wcag_ratio("#808080", "#ffffff") - wcag_ratio("#ffffff", "#808080")) < 1e-9


def test_pick_text_always_clears_aa_against_its_fill():
    for fill, _ in PALETTE:
        text, ratio = pick_text(fill)
        assert ratio >= AA, (fill, text, ratio)
        assert re.fullmatch(r"#[0-9a-f]{6}", text)


def test_envelope_contrast_block_is_recomputed_from_the_palette(res):
    c = res["contrast"]
    assert c["aa_threshold"] == AA and c["non_text_threshold"] == NON_TEXT
    assert c["text_vs_bg"] == round(wcag_ratio(TEXT_LIGHT, BG), 3)
    assert c["border_vs_bg"] == round(wcag_ratio(BORDER, BG), 3)
    assert c["border_vs_bg"] >= NON_TEXT
    assert c["min_ratio_text_vs_fill"] >= AA
    assert c["min_ratio_stroke_vs_bg"] >= NON_TEXT
    assert c["min_ratio_text_vs_bg"] >= AA
    assert c["max_palette_lum"] <= c["lum_ceiling"]
    for cat in res["categories"]:
        assert cat["ratio_text_vs_fill"] >= c["min_ratio_text_vs_fill"]
        assert cat["ratio_stroke_vs_bg"] >= c["min_ratio_stroke_vs_bg"]


# ---------------------------------------------------------------- loading


def test_load_doc_totals(doc):
    assert sum(c["count"] for c in doc["categories"]) == 1200
    assert doc["n_examples"] == 1200
    assert doc["unit_label"] == "errors"
    assert doc["input"] == str(EXAMPLE.relative_to(HERE.parent))


def test_child_sums_are_rederived_from_the_raw_file(doc):
    for src, cat in zip(RAW["categories"], doc["categories"]):
        kids = src.get("children") or []
        assert cat["name"] == src["name"]
        assert cat["count"] == src["count"]
        if kids:
            assert sum(k["count"] for k in kids) == src["count"]
            assert len(cat["children"]) == len(kids)
        else:
            assert cat["children"] == []


def test_rank_is_count_desc_then_name_asc(tmp_path):
    got = [(c["count"], c["name"]) for c in rank(load_doc(EXAMPLE)["categories"])]
    assert got == sorted(got, key=lambda t: (-t[0], t[1]))
    # ties must break on the NAME, not on input position
    tied = [{"name": "zzz", "count": 5}, {"name": "aaa", "count": 5},
            {"name": "mmm", "count": 9}]
    assert [c["name"] for c in rank(tied)] == ["mmm", "aaa", "zzz"]


def test_input_order_cannot_move_a_single_tile(tmp_path):
    base = load_doc(EXAMPLE)
    shuffled_src = json.loads(EXAMPLE.read_text())
    cats = list(RAW["categories"])
    cats.reverse()
    shuffled_src["categories"] = cats
    other = load_doc(write_probe(tmp_path, shuffled_src))
    assert [(c["name"], c["count"]) for c in rank(other["categories"])] == \
           [(c["name"], c["count"]) for c in rank(base["categories"])]
    assert [c["name"] for c in analyse(other)["categories"]] == \
           [c["name"] for c in analyse(base)["categories"]]


@pytest.mark.parametrize("mutate", [
    {"categories": [{"name": "a", "count": 5}, {"name": "a", "count": 7}]},
    {"categories": [{"name": "a", "count": 10,
                     "children": [{"name": "x", "count": 4}]}]},
    {"categories": []},
    {"categories": [{"name": "a", "count": -3}]},
    {"categories": [{"name": "a", "count": 1.5}]},
    {"categories": [{"name": "a", "count": True}]},
    {"categories": [{"name": "  ", "count": 4}]},
    {"categories": [{"name": "a", "count": 5,
                     "children": [{"name": "x", "count": 2},
                                  {"name": "x", "count": 3}]}]},
    {"categories": [{"name": "a", "count": 5, "children": []}]},
    {"title": 7},
    {"n_examples": 99},
])
def test_rejections(mutate, tmp_path):
    bad = dict(RAW)
    bad.update(mutate)
    with pytest.raises(ValueError):
        load_doc(write_probe(tmp_path, bad))


def test_zero_total_is_an_empty_taxonomy(tmp_path):
    p = write_probe(tmp_path, {"schema": INPUT_SCHEMA,
                               "categories": [{"name": "a", "count": 0}]})
    with pytest.raises(EmptyTaxonomy):
        load_doc(p)


def test_unreadable_and_malformed_inputs(tmp_path):
    with pytest.raises(ValueError) as ei:
        load_doc(tmp_path / "definitely-not-here.json")
    assert "cannot read" in str(ei.value)
    p = tmp_path / "_malformed.json"
    p.write_text("{not json")
    with pytest.raises(ValueError) as ej:
        load_doc(p)
    assert "malformed JSON" in str(ej.value)


def test_defaults_fill_in_when_the_optional_keys_are_absent(tmp_path):
    d = load_doc(write_probe(tmp_path, {"categories": [{"name": "solo", "count": 3}]}))
    assert d["schema"] == INPUT_SCHEMA
    assert d["title"] == "Eval error taxonomy"
    assert d["subtitle"] == ""
    assert d["unit_label"] == "errors"
    assert d["n_examples"] is None


# --------------------------------------------------------------- squarify


def test_squarify_is_exact_area_and_covers_the_box():
    box = (10.0, 20.0, 400.0, 300.0)
    vals = [50, 30, 12, 8]
    cells = squarify(*box, vals)
    assert len(cells) == len(vals)
    assert abs(sum(w * h for _, _, w, h in cells) - box[2] * box[3]) < 1e-6
    for x, y, w, h in cells:
        assert x >= box[0] - 1e-6 and y >= box[1] - 1e-6
        assert x + w <= box[0] + box[2] + 1e-6
        assert y + h <= box[1] + box[3] + 1e-6


def test_squarify_degenerate_inputs():
    zero = [(0, 0, 0.0, 0.0)]
    assert squarify(0, 0, 0, 100, [5, 5]) == zero * 2      # zero-width box
    assert squarify(0, 0, 100, 0, [5, 5]) == zero * 2      # zero-height box
    assert squarify(0, 0, -1, 10, [5]) == zero
    assert squarify(0, 0, 100, 100, [0, 0]) == zero * 2    # zero total
    assert squarify(0, 0, 100, 100, []) == []
    assert squarify(3, 4, 50, 60, [7]) == [(3, 4, 50, 60)]  # n == 1 takes the box


def test_squarify_aspect_ratios_stay_squarish(res):
    worst = 0.0
    for row in res["categories"] + res["leaves"]:
        _, _, w, h = row["cell"]
        worst = max(worst, max(w / h, h / w) if min(w, h) else float("inf"))
    assert worst < 6.0, worst


# ------------------------------------------------------------- area law


def test_area_law_top_level(res):
    for cat in res["categories"]:
        assert abs(cat["area_ratio"] - cat["count"] / res["n_total"]) < 1e-9, cat["name"]
        assert abs(cat["cell_area"]
                   - cat["count"] / res["n_total"] * res["plot_area"]) < 1e-3
    assert res["area_ratio_max_error"] == 0.0


def test_area_law_children_use_the_parent_reference(res):
    nested = [c for c in res["categories"] if c["has_children"]]
    assert nested, "the example must exercise nesting"
    saw_difference = False
    for cat in nested:
        for kid in cat["children"]:
            assert abs(kid["area_ratio"] - kid["share_of_parent"]) < 1e-9, kid["name"]
            if abs(kid["area_ratio"] - kid["count"] / res["n_total"]) > 1e-6:
                saw_difference = True
    # anti-tautology: the child law is NOT the whole-taxonomy law
    assert saw_difference, "every child coincidentally matched the whole-taxonomy ratio"


def test_partition_law_the_cells_tile_the_plot(res):
    assert abs(sum(c["cell_area"] for c in res["categories"]) - res["plot_area"]) < 1e-3
    assert res["area_sum_error"] == 0.0
    _, _, pw, ph = res["plot_rect"]
    assert abs(res["plot_area"] - pw * ph) < 1e-3


def test_draw_rect_is_the_cell_inset_by_the_gap(res):
    for cat in res["categories"]:
        cx, cy, cw, ch = cat["cell"]
        rx, ry, rw, rh = cat["rect"]
        assert rx > cx and ry > cy
        assert rx + rw < cx + cw and ry + rh < cy + ch
        assert rw * rh < cw * ch  # the gap really removes area
        assert _contains((cx, cy, cw, ch), (rx, ry, rw, rh))


def test_non_overlap_and_containment_are_recomputed_independently(res):
    cells = [tuple(c["cell"]) for c in res["categories"]]
    worst = 0.0
    for i in range(len(cells)):
        for j in range(i + 1, len(cells)):
            worst = max(worst, _overlaps(cells[i], cells[j]))
    # the payload cells are rounded to 3dp, so the recompute may land on ~1e-11
    assert worst <= 1e-6, worst
    assert res["worst_overlap_px2"] == 0.0
    plot = tuple(res["plot_rect"])
    assert all(_contains(plot, tuple(c["cell"])) for c in res["categories"])
    for cat in res["categories"]:
        content = tuple(cat["content_rect"])
        if cat["has_children"]:
            assert all(_contains(content, tuple(k["cell"])) for k in cat["children"])
        else:
            # the single leaf IS the category: it mirrors the layout cell, and
            # the laws pin LAYOUT cells (the gap inset is presentation only).
            leaf = cat["children"][0]
            assert leaf["category"] is None
            assert tuple(leaf["cell"]) == tuple(cat["cell"])


def test_share_law_and_percentage_consistency(res):
    assert abs(res["share_sum"] - 1.0) < 1e-9
    for cat in res["categories"]:
        assert abs(cat["share"] - cat["count"] / res["n_total"]) < 1e-12
        assert cat["share_pct"] == round(cat["share"] * 100.0, 2)
    for leaf in res["leaves"]:
        assert abs(leaf["share"] - leaf["count"] / res["n_total"]) < 1e-12
        assert leaf["share_pct"] == round(leaf["share"] * 100.0, 2)
        if leaf["category"]:
            parent = next(c for c in res["categories"] if c["name"] == leaf["category"])
            assert abs(leaf["share_of_parent"] - leaf["count"] / parent["count"]) < 1e-12
        else:
            assert leaf["share_of_parent"] == 1.0


def test_leaf_census_and_extremes(res):
    childless = [c for c in res["categories"] if not c["has_children"]]
    nested_kids = sum(len(c["children"]) for c in res["categories"] if c["has_children"])
    assert res["n_categories"] == 8
    assert res["n_nested"] == 4
    assert res["n_leaves"] == len(childless) + nested_kids == 15
    assert len(res["leaves"]) == res["n_leaves"]
    assert sum(c["count"] for c in res["leaves"]) == res["n_total"]
    assert res["top_category"]["name"] == "hallucination"
    assert res["top_category"]["rank"] == 1
    assert res["largest_leaf"]["name"] == "unsupported-claim"
    assert res["largest_leaf"]["count"] == 168
    assert res["smallest_leaf"]["name"] == "extra-keys"
    assert res["smallest_leaf"]["count"] == 30
    assert "top_leaf" not in res


def test_ranks_are_sequential_and_child_ranks_are_dotted(res):
    assert [c["rank"] for c in res["categories"]] == list(range(1, 9))
    for cat in res["categories"]:
        kids = cat["children"]
        if cat["has_children"]:
            assert [k["rank"] for k in kids] == [f"{cat['rank']}.{i + 1}"
                                                 for i in range(len(kids))]
            counts = [k["count"] for k in kids]
            assert counts == sorted(counts, reverse=True)
        else:
            assert len(kids) == 1
            assert kids[0]["rank"] == str(cat["rank"])
            assert kids[0]["category"] is None


def test_analysis_and_render_are_deterministic(res, svg):
    assert analyse(load_doc(EXAMPLE)) == res
    assert build_svg(res) == svg


# ---------------------------------------------------------------- markup


def test_root_is_an_image_named_by_a_title_and_a_desc(res, root):
    assert local(root.tag) == "svg"
    assert root.get("viewBox") == f"0 0 {WIDTH} {HEIGHT}"
    assert root.get("width") == str(WIDTH)
    assert root.get("height") == str(HEIGHT)
    assert root.get("role") == "img"
    ids = (root.get("aria-labelledby") or "").split()
    assert ids, "role=img must be named"
    by_id = {e.get("id"): e for e in root.iter() if e.get("id")}
    for ref in ids:
        assert ref in by_id, ref
    names = [txt(by_id[r]) for r in ids]
    assert res["title"] in names
    desc = next((n for i, n in zip(ids, names) if i.endswith("desc")), "")
    assert str(res["n_leaves"]) in desc          # the leaf census is disclosed
    assert "count DESC" in desc and "name ASC" in desc   # the order law is disclosed


def test_every_group_is_a_keyboard_target_with_a_complete_name(res, root):
    groups = [g for g in root.iter() if g.get("role") == "button"]
    nested_kids = sum(len(c["children"]) for c in res["categories"] if c["has_children"])
    assert len(groups) == res["n_categories"] + nested_kids == 19
    assert sum(1 for g in groups if g.get("class") == "cat") == res["n_categories"]
    assert sum(1 for g in groups if g.get("class") == "leaf") == nested_kids

    cats = {c["name"]: c for c in res["categories"]}
    kids = {k["name"]: k for k in res["leaves"] if k["category"]}
    announced = set()
    for g in groups:
        assert g.get("tabindex") == "0"
        titles = [t for t in g.iter() if local(t.tag) == "title"]
        assert len(titles) == 1
        body = txt(titles[0])
        announced.add(body)
        label = g.get("aria-label") or ""
        if g.get("class") == "cat":
            name, _, tail = body.partition(":")
            name = name.strip()
            row = cats.get(name)
            assert row is not None, body
            # "<name>: <count> (<share>% of <total>)" - one source of truth per tile
            assert tail.strip() == (f"{row['count']} ({row['share_pct']}% "
                                    f"of {res['n_total']})"), body
            assert label == (f"Rank {row['rank']}: {name}, {row['count']} "
                             f"{res['unit_label']}, {row['share_pct']} percent "
                             f"of all {res['unit_label']}"), label
        else:
            head, _, tail = body.partition(":")
            parent_name, sep, kid_name = head.partition(" / ")
            assert sep, body
            row = kids.get(kid_name.strip())
            assert row is not None, body
            assert parent_name == row["category"], body
            assert tail.strip() == (
                f"{row['count']} ({row['share_pct']}% of all, "
                f"{round(row['share_of_parent'] * 100, 1)}% of category)"), body
            assert label == (
                f"Rank {row['rank']}: {row['category']} / {kid_name.strip()}, "
                f"{row['count']} {res['unit_label']}, {row['share_pct']} percent "
                f"of all {res['unit_label']}, "
                f"{round(row['share_of_parent'] * 100, 1)} percent of its "
                f"category"), label
    assert len(announced) == len(groups), "two tiles announce the same thing"


def test_the_accessible_name_does_not_depend_on_the_layout(res, root):
    """A tile too small to draw text must still announce rank, name, count, share."""
    groups = [g for g in root.iter() if g.get("role") == "button"]
    for g in groups:
        assert (g.get("aria-label") or "").strip() != ""
        assert len([t for t in g.iter() if local(t.tag) == "title"]) == 1
        assert [t for t in g.iter() if local(t.tag) == "text"]
    # exactly two announcement SHAPES exist (category, sub-cause): no tile lost a field
    def shape(label, name):
        return re.sub(r"[\d.]+", "#", label.replace(name, "#"))

    shapes = set()
    for g in groups:
        head = txt([t for t in g.iter() if local(t.tag) == "title"][0]).partition(":")[0]
        shapes.add(shape(g.get("aria-label"), head.strip()))
    assert len(shapes) == 2, shapes

    def area(g):
        r = next(x for x in g.iter() if local(x.tag) == "rect" and x.get("width"))
        return float(r.get("width")) * float(r.get("height"))

    tiny = min(groups, key=area)
    label = tiny.get("aria-label")
    assert area(tiny) > 0.0 and area(tiny) < area(max(groups, key=area))
    assert re.search(r"Rank [\d.]+: ", label)
    assert re.search(r", \d+ " + re.escape(res["unit_label"]) + ",", label)
    assert re.search(r", [\d.]+ percent of all " + re.escape(res["unit_label"]), label)


def test_counts_and_shares_reach_the_markup(res):
    body = build_svg(res)
    for cat in res["categories"]:
        assert str(cat["count"]) in body
        assert f"{cat['share_pct']}" in body
    for leaf in res["leaves"]:
        assert str(leaf["count"]) in body


def test_markup_is_wellformed_and_escaped(res):
    body = build_svg(res)
    ET.fromstring(body)  # raises on a bare & or an unbalanced tag
    assert "nan" not in body.lower()
    for m in re.finditer(r"&(?!amp;|lt;|gt;|quot;|apos;|#)", body):
        pytest.fail(f"unescaped ampersand at {m.start()}")


def test_every_colour_in_the_markup_is_a_declared_token(res, root):
    palette_colours = {c for pair in PALETTE for c in pair}
    allowed = palette_colours | CHROME | {"none"}
    seen = set()
    for el in root.iter():
        for k, v in el.attrib.items():
            if k in ("fill", "stroke", "color") and v.startswith("#"):
                seen.add(v)
    assert seen <= allowed, seen - allowed
    assert seen & {f for f, _ in PALETTE}   # the chart is not monochrome


def test_no_text_is_empty(res, root):
    for t in els(root, "text"):
        assert txt(t) != ""


def test_drawn_rects_are_the_inset_cells(res, root):
    """The geometry on screen must be the gap-inset draw rect, not the layout cell."""
    on_screen = []
    for r in els(root, "rect"):
        if r.get("width") and r.get("height"):
            on_screen.append((float(r.get("x") or 0), float(r.get("y") or 0),
                              float(r.get("width")), float(r.get("height"))))
    for cat in res["categories"]:
        rx, ry, rw, rh = cat["rect"]
        assert any(abs(a - rx) < 0.06 and abs(b - ry) < 0.06
                   and abs(c - rw) < 0.06 and abs(d - rh) < 0.06
                   for a, b, c, d in on_screen), cat["name"]


# ------------------------------------------------------------------ html


def test_html_page_embeds_the_svg_and_a_live_region(res, svg, html):
    assert html.startswith("<!DOCTYPE html>")
    assert res["title"] in html
    assert svg in html
    assert "aria-live" in html
    assert "ArrowLeft" in html and "ArrowRight" in html
    # offline: no external stylesheet, script or image
    assert "<link" not in html
    assert "src=" not in html
    assert "@import" not in html
    assert "url(http" not in html


def test_html_table_reports_every_category(res, html):
    for cat in res["categories"]:
        assert cat["name"] in html
        assert str(cat["count"]) in html


def test_html_states_the_laws_with_measured_numbers(res, html):
    assert f"{res['area_ratio_max_error']:.2e}" in html
    assert str(res["n_total"]) in html


# ------------------------------------------------------------------- CLI


def run_cli(*args, cwd=None):
    return subprocess.run([sys.executable, str(TOOL), *[str(a) for a in args]],
                          capture_output=True, text=True, cwd=str(cwd or HERE))


def test_cli_writes_three_artefacts(tmp_path):
    out = tmp_path / "run"
    r = run_cli("--input", EXAMPLE, "--out", out)
    assert r.returncode == 0, r.stderr
    assert sorted(p.name for p in out.iterdir()) == [HTML_NAME, JSON_NAME, SVG_NAME]
    payload = json.loads((out / JSON_NAME).read_text())
    assert payload["n_total"] == 1200
    assert payload["schema"] == SCHEMA
    assert (out / SVG_NAME).stat().st_size > 1000
    assert (out / HTML_NAME).stat().st_size > 1000


def test_cli_results_carry_every_metadata_field(tmp_path):
    out = tmp_path / "run"
    assert run_cli("--input", EXAMPLE, "--out", out).returncode == 0
    payload = json.loads((out / JSON_NAME).read_text())
    assert len(ARTIFACT_METADATA_FIELDS) == 24
    for field in ARTIFACT_METADATA_FIELDS:
        assert field in payload, field
        assert payload[field] is not None, field


def test_build_results_enforces_the_metadata_law(doc):
    res = build_results(doc)
    assert all(f in res and res[f] is not None for f in ARTIFACT_METADATA_FIELDS)


def test_cli_check_passes_on_a_fresh_run(tmp_path):
    out = tmp_path / "run"
    assert run_cli("--input", EXAMPLE, "--out", out).returncode == 0
    r = run_cli("--input", EXAMPLE, "--check", out)
    assert r.returncode == 0, r.stderr
    body = json.loads(r.stdout)
    assert body["ok"] is True
    assert body["metadata_fields_checked"] == len(ARTIFACT_METADATA_FIELDS)
    assert sorted(body["compared"]) == sorted([SVG_NAME, HTML_NAME, JSON_NAME])


def test_cli_check_detects_a_corrupted_svg(tmp_path):
    out = tmp_path / "run"
    assert run_cli("--input", EXAMPLE, "--out", out).returncode == 0
    p = out / SVG_NAME
    p.write_text(p.read_text().replace('role="button"', 'role="group"', 1))
    r = run_cli("--input", EXAMPLE, "--check", out)
    assert r.returncode == 1
    assert SVG_NAME in r.stdout and "sha256 differs" in r.stdout


def test_cli_check_detects_a_single_corrupted_metadata_field(tmp_path):
    out = tmp_path / "run"
    assert run_cli("--input", EXAMPLE, "--out", out).returncode == 0
    p = out / JSON_NAME
    payload = json.loads(p.read_text())
    payload["share_sum"] = 0.99
    p.write_text(json.dumps(payload, indent=1, sort_keys=True))
    r = run_cli("--input", EXAMPLE, "--check", out)
    assert r.returncode == 1
    assert "share_sum" in r.stdout


def test_cli_check_detects_a_null_metadata_field(tmp_path):
    out = tmp_path / "run"
    assert run_cli("--input", EXAMPLE, "--out", out).returncode == 0
    p = out / JSON_NAME
    payload = json.loads(p.read_text())
    payload["order_law"] = None
    p.write_text(json.dumps(payload, indent=1, sort_keys=True))
    assert run_cli("--input", EXAMPLE, "--check", out).returncode == 1


def test_cli_check_detects_a_missing_artefact(tmp_path):
    out = tmp_path / "run"
    assert run_cli("--input", EXAMPLE, "--out", out).returncode == 0
    (out / HTML_NAME).unlink()
    r = run_cli("--input", EXAMPLE, "--check", out)
    assert r.returncode == 1
    assert "missing" in r.stdout


def test_cli_check_against_an_empty_dir(tmp_path):
    r = run_cli("--input", EXAMPLE, "--check", tmp_path / "nothing")
    assert r.returncode == 1
    assert "missing" in r.stdout


def test_cli_exit_codes(tmp_path):
    r = run_cli("--input", tmp_path / "nope.json", "--out", tmp_path / "o")
    assert r.returncode == 1 and "cannot read" in r.stderr
    empty = tmp_path / "empty.json"
    empty.write_text(json.dumps({"categories": [{"name": "a", "count": 0}]}))
    r = run_cli("--input", empty, "--out", tmp_path / "o2")
    assert r.returncode == 3 and "empty" in r.stderr
    bad = tmp_path / "bad.json"
    bad.write_text("{oops")
    assert run_cli("--input", bad, "--out", tmp_path / "o3").returncode == 1


def test_cli_json_payload(tmp_path):
    out = tmp_path / "run"
    r = run_cli("--input", EXAMPLE, "--out", out, "--json")
    assert r.returncode == 0, r.stderr
    assert r.stdout.endswith("\n")
    body = json.loads(r.stdout)
    assert body["n_total"] == 1200
    assert body["n_categories"] == 8
    assert body["top_category"]["name"] == "hallucination"
    assert body["area_ratio_max_error"] == 0.0
    assert set(body["files"]) == {SVG_NAME, HTML_NAME, JSON_NAME}


def test_the_recorded_input_is_relocatable_from_any_cwd(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    assert run_cli("--input", EXAMPLE, "--out", a, cwd=a).returncode == 0
    assert run_cli("--input", EXAMPLE, "--out", b, cwd=b).returncode == 0
    pa = json.loads((a / JSON_NAME).read_text())
    pb = json.loads((b / JSON_NAME).read_text())
    assert pa["input"] == pb["input"] == str(EXAMPLE.relative_to(HERE.parent))
    assert not pa["input"].startswith("/")
    # a RELATIVE spelling from the tool's own directory records the same path
    c = tmp_path / "c"
    r = run_cli("--input", EXAMPLE.name, "--out", c, cwd=HERE)
    assert r.returncode == 0, r.stderr
    assert json.loads((c / JSON_NAME).read_text())["input"] == str(EXAMPLE.relative_to(HERE.parent))


def test_check_survives_a_different_cwd_and_input_spelling(tmp_path):
    out = tmp_path / "run"
    assert run_cli("--input", EXAMPLE, "--out", out).returncode == 0
    r = run_cli("--input", EXAMPLE.name, "--check", out, cwd=HERE)
    assert r.returncode == 0, r.stdout


def test_cli_default_out_is_relative_to_the_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["--input", str(EXAMPLE)]) == 0
    assert (tmp_path / "runs" / "error-taxonomy-treemap" / SVG_NAME).exists()


def test_cli_help():
    r = run_cli("--help")
    assert r.returncode == 0
    for flag in ("--input", "--out", "--check", "--json"):
        assert flag in r.stdout


def test_render_all_returns_exactly_the_three_artefacts():
    texts = render_all(EXAMPLE)
    assert sorted(texts) == sorted([SVG_NAME, HTML_NAME, JSON_NAME])
    assert texts[JSON_NAME].endswith("\n")
    json.loads(texts[JSON_NAME])
    ET.fromstring(texts[SVG_NAME])