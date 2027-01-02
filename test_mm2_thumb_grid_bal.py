"""Unit tests for mm2_thumb_grid_bal — gallery thumbnail grid balance.

Pure stdlib + pytest. Every fixture is written into ``tmp_path``; no repo
trees are copied. Run:
    /usr/bin/python3 -m pytest --noconftest -q test_mm2_thumb_grid_bal.py
"""
import pytest

import mm2_thumb_grid_bal as m


# --------------------------------------------------------------------------
# parse_track_count
# --------------------------------------------------------------------------

@pytest.mark.parametrize("val,cols,af,unp", [
    ("repeat(3, minmax(0, 1fr))", 3, False, False),
    ("repeat( 4 ,1fr)", 4, False, False),
    ("1fr 1fr 1fr", 3, False, False),
    ("200px 200px", 2, False, False),
    ("repeat(auto-fit, minmax(200px, 1fr))", None, True, False),
    ("repeat(auto-fill, minmax(120px, 200px))", None, True, False),
    ("none", 0, False, False),
    ("subgrid", None, False, True),
    ("var(--cols)", None, False, True),
    ("calc(100% / 3)", None, False, True),
    ("repeat(var(--n), 1fr)", None, False, True),
    ("repeat(2, repeat(3, 1fr))", None, False, True),
    ("[wide-start] 200px [mid] 1fr [end]", 2, False, False),
    ("1fr", 1, False, False),
    ("", None, False, False),
    ("minmax(100px, 1fr) minmax(100px, 1fr)", 2, False, False),
    ("-webkit-grid-template", None, False, True),
])
def test_parse_track_count(val, cols, af, unp):
    assert m.parse_track_count(val) == (cols, af, unp)


def test_parse_track_count_uppercase_and_tabs():
    assert m.parse_track_count("REPEAT(3,\tMINMAX(0, 1FR))") == (3, False,
                                                                 False)


def test_parse_track_count_nested_parens_bare_ident():
    assert m.parse_track_count("foo bar") == (None, False, True)
    assert m.parse_track_count("120px auto 1fr") == (3, False, False)


# --------------------------------------------------------------------------
# parse_media
# --------------------------------------------------------------------------

def test_media_plain_none_means_always():
    assert m.parse_media("") == [m.Interval(0, None)]


def test_media_min_width():
    ivs = m.parse_media("only screen and (min-width: 1024px)")
    assert ivs == [m.Interval(1024, None)]
    assert ivs[0].covers(1024) and not ivs[0].covers(1023)


def test_media_max_width():
    ivs = m.parse_media("(max-width: 600px)")
    assert ivs[0].lo == 0 and ivs[0].hi == 600


def test_media_min_max_range():
    ivs = m.parse_media("(min-width: 400px) and (max-width: 800px)")
    assert ivs[0].lo == 400 and ivs[0].hi == 800
    assert ivs[0].covers(400) and ivs[0].covers(800)
    assert not ivs[0].covers(399) and not ivs[0].covers(801)


def test_media_width_shorthand():
    ivs = m.parse_media("(width: 500px)")
    assert ivs[0].lo == 500 and ivs[0].hi == 500


def test_media_or_two_intervals():
    ivs = m.parse_media("(min-width: 1200px), (max-width: 400px)")
    assert len(ivs) == 2


def test_media_em_and_rem():
    assert m.parse_media("(min-width: 40em)")[0].lo == 640
    assert m.parse_media("(min-width: 64rem)")[0].lo == 1024


def test_media_undecidable_conditions():
    assert m.parse_media("(prefers-color-scheme: dark)") is None
    assert m.parse_media("(hover: hover)") is None
    assert m.parse_media("print") is None
    assert m.parse_media("(orientation: landscape)") is None


def test_media_not_all():
    assert m.parse_media("not all") == []


def test_media_device_prelude_ok():
    assert m.parse_media("screen") == [m.Interval(0, None)]
    assert m.parse_media("only all and (min-width: 10px)")[0].lo == 10


# --------------------------------------------------------------------------
# selectors
# --------------------------------------------------------------------------

def test_selector_descendant_match():
    ps = m.parse_selector(".gallery .card")
    assert not ps.unsupported
    card = m.Compound(tag="li", classes=frozenset({"card"}), elem_id="",
                      attrs=frozenset())
    assert m.compound_matches(card, "li", {"card"}, "", {})
    assert m.ancestors_match([("ul", {"gallery"}, "")], ps.ancestors)


def test_selector_id_and_attr():
    ps = m.parse_selector("div#g[data-x]")
    assert m.compound_matches(ps.subject, "div", set(), "g", {"data-x": "1"})
    assert not m.compound_matches(ps.subject, "div", set(), "g", {})


def test_selector_unsupported_combinators():
    for sel in ("a > b", "a + b", "a ~ b", "li:nth-child(2n)"):
        assert m.parse_selector(sel).unsupported


def test_compound_class_ordering():
    c = m.Compound(tag="", classes=frozenset({"a", "b"}), elem_id="",
                   attrs=frozenset())
    assert m.compound_matches(c, "div", {"b", "a"}, "", {})
    assert not m.compound_matches(c, "div", {"a"}, "", {})


# --------------------------------------------------------------------------
# _span_of
# --------------------------------------------------------------------------

@pytest.mark.parametrize("val,span,full,amb", [
    ("auto", 1, False, False),
    ("span 2", 2, False, False),
    ("SPAN 3", 3, False, False),
    ("1 / 4", 3, False, False),
    ("2 / span 2", 2, False, False),
    ("auto / span 2", 2, False, False),
    ("1 / -1", 1, True, False),
    ("span 2 / -1", 1, True, False),
    ("3 / 1", 2, False, False),
    ("var(--w)", 1, False, True),
    ("calc(100% + 2px)", 1, False, True),
    ("2", 1, False, True),
    ("start / end", 1, False, False),
])
def test_span_of(val, span, full, amb):
    assert m._span_of(val) == (span, full, amb)


# --------------------------------------------------------------------------
# simulate_placement / interior_holes
# --------------------------------------------------------------------------

def _cs(n, span=1, full=False, hidden=False, amb=False):
    return [m.CardState(m.CardModel(tag="li", line=i + 1, attrs={},
                                    classes=frozenset(),
                                    style_decls={}, in_template=False,
                                    hidden_attr=False),
                        span, full, hidden, amb)
            for i in range(n)]


def test_placement_even_rows():
    pl = m.simulate_placement(_cs(6), 3)
    assert [r.fill for r in pl.rows] == [3, 3]
    assert m.interior_holes(pl, 3) == 0


def test_placement_orphan_last_row():
    pl = m.simulate_placement(_cs(5), 3)
    assert [r.cards for r in pl.rows] == [3, 2]
    assert pl.rows[-1].fill == 2


def test_placement_single_orphan():
    pl = m.simulate_placement(_cs(7), 3)
    assert pl.rows[-1].cards == 1
    assert len(pl.rows) == 3


def test_placement_hidden_skipped():
    states = _cs(3) + _cs(2, hidden=True)
    pl = m.simulate_placement(states, 3)
    assert sum(r.cards for r in pl.rows) == 3


def test_placement_over_span_own_row():
    states = _cs(3) + _cs(1, span=4) + _cs(3)
    pl = m.simulate_placement(states, 3)
    assert len(pl.over_span) == 1
    assert any(r.cards == 1 and r.fill == 4 for r in pl.rows)


def test_placement_full_span_flushes():
    states = _cs(2) + _cs(1, full=True) + _cs(1)
    pl = m.simulate_placement(states, 3)
    assert [r.cards for r in pl.rows] == [2, 1, 1]
    assert pl.rows[1].has_full


def test_interior_holes_counts_middle_only():
    states = _cs(1, span=2) + _cs(1, span=2)
    pl = m.simulate_placement(states, 3)
    assert m.interior_holes(pl, 3) == 1


def test_interior_holes_single_row_zero():
    assert m.interior_holes(m.simulate_placement(_cs(2), 3), 3) == 0


# --------------------------------------------------------------------------
# HTML collection
# --------------------------------------------------------------------------

def _page(tmp_path, name, body, css=None, head=""):
    p = tmp_path / name
    link = ""
    if css is not None:
        (tmp_path / "g.css").write_text(css)
        link = "<link rel='stylesheet' href='g.css'>"
    p.write_text("<html><head>" + link + head + "</head><body>"
                 + body + "</body></html>")
    return p


def test_collect_gallery_ul_with_li_children(tmp_path):
    body = "".join(f"<li class='card'><img src='t{i}'>x</li>"
                   for i in range(4))
    p = _page(tmp_path, "i.html", f"<ul class='gallery'>{body}</ul>")
    grids, _ = m.collect_html(p)
    g = [g for g in grids if g.tag == "ul"]
    assert len(g) == 1
    assert len(g[0].children) == 4
    assert all(c.has_img for c in g[0].children)


def test_collect_unclosed_li_still_census(tmp_path):
    body = "".join(f"<li class='card'><img src='t{i}'>" for i in range(5))
    p = _page(tmp_path, "u.html", f"<ul class='thumbs'>{body}</ul>")
    grids, _ = m.collect_html(p)
    g = [g for g in grids if g.tag == "ul"][0]
    assert len(g.children) == 5


def test_collect_inline_display_grid(tmp_path):
    p = _page(tmp_path, "x.html",
              "<main><div style='display:grid;grid-template-columns:"
              "1fr 1fr'><a href='#'>one</a><a href='#'>two</a></div></main>")
    grids, _ = m.collect_html(p)
    divs = [g for g in grids if g.tag == "div"]
    assert len(divs) == 1 and len(divs[0].children) == 2


def test_collect_void_tag_not_container():
    assert not m._Collector("t")._is_container(
        "img", {"class": "gallery", "src": "x"})


def test_collect_template_marks_cards(tmp_path):
    p = _page(tmp_path, "t.html",
              "<ul class='gallery'><li class='card'>a</li>"
              "<template><li class='card'>b</li></template></ul>")
    grids, _ = m.collect_html(p)
    g = [g for g in grids if g.tag == "ul"][0]
    assert any(c.in_template for c in g.children)


# --------------------------------------------------------------------------
# origins: linked + inline
# --------------------------------------------------------------------------

def test_origins_linked_and_inline(tmp_path):
    p = _page(tmp_path, "o.html", "<div class='gallery'></div>",
              css=".gallery{display:grid}",
              head="<style>body{margin:0}</style>")
    grids, text = m.collect_html(p)
    origins = m._gather_origins(p, text, {}, m.BANNED_PREFIXES)
    paths = [o.path for o in origins]
    assert any("g.css" in x for x in paths)
    assert any("<style@" in x for x in paths)


def test_origins_skip_remote_and_missing(tmp_path):
    p = _page(tmp_path, "r.html", "<div class='g'></div>")
    p.write_text(p.read_text().replace(
        "</head>",
        "<link rel='stylesheet' href='https://cdn.example/x.css'>"
        "<link rel='stylesheet' href='nope.css'></head>"))
    grids, text = m.collect_html(p)
    origins = m._gather_origins(p, text, {}, m.BANNED_PREFIXES)
    assert not any("cdn.example" in o.path or "nope.css" in o.path
                   for o in origins)


def test_origins_media_prelude_wraps(tmp_path):
    (tmp_path / "m.css").write_text(
        "@media (min-width: 1024px) { .g{grid-template-columns:1fr 1fr} }")
    p = _page(tmp_path, "w.html", "<div class='g'></div>")
    p.write_text(p.read_text().replace(
        "</head>", "<link rel='stylesheet' href='m.css' "
        "media='(hover: hover)'></head>"))
    grids, text = m.collect_html(p)
    origins = m._gather_origins(p, text, {}, m.BANNED_PREFIXES)
    mc = [o for o in origins if "m.css" in o.path][0]
    rule = [r for r in mc.rules if "grid-template-columns" in r.decls][0]
    assert m.parse_media(rule.media) is None   # undecidable prelude wins


def test_origins_banned_stylesheet_raises(tmp_path):
    link = tmp_path / "l.html"
    link.write_text("<link rel='stylesheet' "
                    "href='/home/jonathon/ZWork/sneak.css'>"
                    "<div class='g'></div>")
    grids, text = m.collect_html(link)
    with pytest.raises(m.InputError):
        m._gather_origins(link, text, {}, m.BANNED_PREFIXES)


# --------------------------------------------------------------------------
# resolve_columns
# --------------------------------------------------------------------------

def _grid(classes=frozenset({"gallery"}), style="", line=3):
    return m.GridModel(file="f.html", tag="ul", attrs={"class": "gallery"},
                       classes=classes, elem_id="", line=line,
                       ancestors=(), children=(),
                       style_decls=m._parse_decls(style))


def test_resolve_stylesheet_winner():
    rules = [m.ColRule(3, False, False, (".gallery",),
                 "", [m.Interval(0, None)], 10, 1, (0, 1, 0), "a.css"),
             m.ColRule(4, False, False, (".gallery",),
                 "(min-width: 1400px)", [m.Interval(1400, None)],
                 20, 2, (0, 1, 0), "a.css")]
    r1024 = m.resolve_columns(_grid(), rules, 1024)
    assert r1024.columns == 3
    r1600 = m.resolve_columns(_grid(), rules, 1600)
    assert r1600.columns == 4


def test_resolve_inline_beats_stylesheet():
    rule = m.ColRule(3, False, False, (".gallery",), "",
                     [m.Interval(0, None)], 1, 1, (0, 1, 0), "a.css")
    r = m.resolve_columns(_grid(style="grid-template-columns: 1fr 1fr"),
                          [rule], 1280)
    assert r.columns == 2 and r.inline


def test_resolve_unparseable_ambiguous():
    rule = m.ColRule(None, False, True, (".gallery",), "",
                     [m.Interval(0, None)], 1, 1, (0, 1, 0), "a.css")
    assert m.resolve_columns(_grid(), [rule], 1280).ambiguous


def test_resolve_media_undecidable_ambiguous():
    rule = m.ColRule(3, False, False, (".gallery",), "(hover: hover)",
                     None, 1, 1, (0, 1, 0), "a.css")
    assert m.resolve_columns(_grid(), [rule], 1280).ambiguous


def test_resolve_no_rule_not_judged():
    r = m.resolve_columns(_grid(), [], 1280)
    assert r.columns is None and not r.autofit and not r.ambiguous


# --------------------------------------------------------------------------
# judge-level findings via audit()
# --------------------------------------------------------------------------

def _audit_html(tmp_path, name, html):
    (tmp_path / name).write_text(html)
    return m.audit([str(tmp_path / name)])


G3 = "display:grid;grid-template-columns:repeat(3,minmax(0,1fr))"


def test_audit_g1_desktop_orphan(tmp_path):
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(7))
    rep = _audit_html(tmp_path, "a.html",
                      f"<ul class='gallery' style='{G3}'>{cards}</ul>")
    codes = [f.code for f in rep.errors]
    assert "G1_desktop_orphan_row" in codes


def test_audit_balanced_count_clean(tmp_path):
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(6))
    rep = _audit_html(tmp_path, "b.html",
                      f"<ul class='gallery' style='{G3}'>{cards}</ul>")
    assert not rep.errors


def test_audit_g2_span_wider(tmp_path):
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(3))
    rep = _audit_html(tmp_path, "c.html",
                      f"<ul class='gallery' style='{G3}'>"
                      f"<li class='card wide' style='grid-column: span 4'>"
                      f"<img src='x'></li>{cards}</ul>")
    assert any(f.code == "G2_span_wider_than_grid" for f in rep.errors)


def test_audit_w1_below_desktop_only(tmp_path):
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(4))
    rep = m.audit([str(tmp_path / "d.html")] if False else [],
                  ) if False else None
    (tmp_path / "d.html").write_text(
        f"<ul class='gallery' style='{G3}'>{cards}</ul>")
    rep = m.audit([str(tmp_path / "d.html")], viewports=[320])
    assert not rep.errors
    assert any(f.code == "W1_orphan_below_desktop" for f in rep.warnings)


def test_audit_w2_ragged_tail(tmp_path):
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(5))
    rep = _audit_html(tmp_path, "e.html",
                      f"<ul class='gallery' style='{G3}'>{cards}</ul>")
    # 5 into 3: rows 3+2 -> tail fill 2 of 3 is not ragged (2*2 > 3).
    # cols=6 with 8 cards -> rows 6+2: final row 2 cards filling 2 of 6,
    # 2*2 <= 6 -> ragged tail.
    (tmp_path / "f.html").write_text(
        "<ul class='gallery' style='display:grid;grid-template-columns:"
        "repeat(6,1fr)'>" + "".join(
            f"<li class='card'><img src='{i}'></li>" for i in range(8)) +
        "</ul>")
    rep2 = m.audit([str(tmp_path / "f.html")], viewports=[1280])
    assert any(f.code == "W2_desktop_trailing_gap" for f in rep2.warnings)
    assert rep  # e.html audited too (its 5/3 is W2-exempt, no error)


def test_audit_w3_interior_hole(tmp_path):
    rep = _audit_html(tmp_path, "g.html",
                      f"<ul class='gallery' style='{G3}'>"
                      "<li class='card a' style='grid-column: span 2'>"
                      "<img src='1'></li>"
                      "<li class='card b' style='grid-column: span 2'>"
                      "<img src='2'></li>"
                      "<li class='card c'><img src='3'></li></ul>")
    assert any(f.code == "W3_interior_row_hole"
               for f in rep.warnings)


def test_audit_au1_autofit(tmp_path):
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(7))
    rep = _audit_html(tmp_path, "h.html",
                      "<ul class='gallery' style='display:grid;"
                      "grid-template-columns:repeat(auto-fit,minmax("
                      "200px,1fr))'>" + cards + "</ul>")
    assert any(f.code == "AU1_auto_fit_columns" for f in rep.advisories)
    assert not rep.errors


def test_audit_au2_hidden_census(tmp_path):
    cards = ("<li class='card'><img src='1'></li>" * 5 +
             "<li class='card' hidden><img src='h'></li>" * 2)
    rep = _audit_html(tmp_path, "i.html",
                      f"<ul class='gallery' style='{G3}'>{cards}</ul>")
    assert any(f.code == "AU2_hidden_cards" for f in rep.advisories)
    assert not rep.errors   # 5 visible = rows 3+2, no orphan


def test_audit_au3_undecidable_span(tmp_path):
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(5))
    rep = _audit_html(tmp_path, "j.html",
                      f"<ul class='gallery' style='{G3}'>"
                      f"<li class='card v' style='grid-column: var(--sp)'>"
                      f"<img src='x'></li>{cards}</ul>")
    assert any(f.code == "AU3_ambiguous_cascade" for f in rep.advisories)


def test_audit_au4_non_gallery_counted(tmp_path):
    rows = "<div class='row'>a</div>" * 4
    rep = _audit_html(tmp_path, "k.html",
                      f"<div class='layout' style='{G3}'>{rows}</div>")
    assert any(f.code == "AU4_not_a_gallery_grid"
               for f in rep.advisories)


def test_audit_all_grids_flag(tmp_path):
    cards = "".join(f"<li class='x'>{i}</li>" for i in range(7))
    (tmp_path / "l.html").write_text(
        f"<ul class='menu-list' style='{G3}'>{cards}</ul>")
    rep_off = m.audit([str(tmp_path / "l.html")])
    rep_on = m.audit([str(tmp_path / "l.html")], all_grids=True)
    assert any(f.code == "G1_desktop_orphan_row" for f in rep_on.errors)
    assert not any(f.code == "G1_desktop_orphan_row"
                   for f in rep_off.errors)


def test_audit_image_majority_gate(tmp_path):
    cards = ("<li class='x'><img src='a'></li>" * 5 +
             "<li class='x'>text</li>" * 2)
    rep = _audit_html(tmp_path, "n.html",
                      f"<ul class='wrap' style='{G3}'>{cards}</ul>")
    assert rep.gallery_grids >= 1
    assert any(f.code == "G1_desktop_orphan_row" for f in rep.errors)


def test_audit_linked_css(tmp_path):
    (tmp_path / "s.css").write_text(
        ".gallery{display:grid;grid-template-columns:repeat(3,1fr)}")
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(7))
    (tmp_path / "p.html").write_text(
        "<html><head><link rel='stylesheet' href='s.css'></head><body>"
        f"<ul class='gallery'>{cards}</ul></body></html>")
    rep = m.audit([str(tmp_path / "p.html")])
    assert any(f.code == "G1_desktop_orphan_row" for f in rep.errors)
    assert rep.css_origins >= 1


def test_audit_display_none_rule(tmp_path):
    (tmp_path / "s2.css").write_text(
        ".gallery{display:grid;grid-template-columns:repeat(3,1fr)}"
        ".card.promo{display:none}")
    cards = ("<li class='card promo'><img src='p'></li>" * 2 +
             "".join(f"<li class='card'><img src='{i}'>" for i in range(5)))
    (tmp_path / "q.html").write_text(
        "<html><head><link rel='stylesheet' href='s2.css'></head><body>"
        f"<ul class='gallery'>{cards}</ul></body></html>")
    rep = m.audit([str(tmp_path / "q.html")])
    assert not any(f.code == "G1_desktop_orphan_row" for f in rep.errors)
    assert any(f.code == "AU2_hidden_cards" for f in rep.advisories)


def test_audit_media_scoped_columns(tmp_path):
    (tmp_path / "s3.css").write_text(
        ".gallery{display:grid;grid-template-columns:1fr}"
        "@media (min-width:1024px){.gallery{grid-template-columns:"
        "repeat(3,1fr)}}")
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(7))
    (tmp_path / "r.html").write_text(
        "<html><head><link rel='stylesheet' href='s3.css'></head><body>"
        f"<ul class='gallery'>{cards}</ul></body></html>")
    rep = m.audit([str(tmp_path / "r.html")])
    assert any(f.code == "G1_desktop_orphan_row" for f in rep.errors)
    # at 320px single column never strands
    assert not any(f.detail.get("viewport") == 320
                   for f in rep.findings if f.code.startswith("W"))


def test_audit_grid_auto_flow_column_ambiguous(tmp_path):
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(5))
    rep = _audit_html(tmp_path, "af.html",
                      "<ul class='gallery' style='display:grid;"
                      "grid-template-columns:repeat(3,1fr);grid-auto-flow:"
                      "column'>" + cards + "</ul>")
    assert any(f.code == "AU3_ambiguous_cascade" for f in rep.advisories)


def test_audit_dedup_across_viewports(tmp_path):
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(7))
    rep = _audit_html(tmp_path, "dd.html",
                      f"<ul class='gallery' style='{G3}'>{cards}</ul>")
    g1 = [f for f in rep.findings if f.code == "G1_desktop_orphan_row"]
    assert len(g1) == 1   # 1024+1440 both 3 cols -> one finding


def test_audit_two_grids_both_judged(tmp_path):
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(7))
    rep = _audit_html(
        tmp_path, "two.html",
        f"<ul class='gallery' style='{G3}'>{cards}</ul>"
        f"<div class='thumbs' style='{G3}'>" + "".join(
            f"<a class='t'><img src='z{i}'></a>" for i in range(5)) +
        "</div>")
    assert rep.gallery_grids == 2


# --------------------------------------------------------------------------
# report / json / md / exit codes
# --------------------------------------------------------------------------

def test_json_shape(tmp_path):
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(7))
    rep = _audit_html(tmp_path, "z.html",
                      f"<ul class='gallery' style='{G3}'>{cards}</ul>")
    import json as J
    doc = J.loads(m.to_json(rep))
    assert doc["schema"] == m.SCHEMA
    assert doc["summary"]["errors"] == len(rep.errors)
    assert {"code", "severity", "file", "line", "container", "message",
            "detail"} <= set(doc["findings"][0])


def test_md_renders(tmp_path):
    rep = _audit_html(tmp_path, "z2.html",
                      f"<ul class='gallery' style='{G3}'><li class='card'>"
                      "<img src='1'></li></ul>")
    md = m.to_md(rep)
    assert md.startswith("# mm2 gallery grid balance")
    assert "WARNINGS" in md or "ERRORS" in md


def test_deterministic_repeat(tmp_path):
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(5))
    p = tmp_path / "det.html"
    p.write_text(f"<ul class='gallery' style='{G3}'>{cards}</ul>")
    a = m.to_json(m.audit([str(p)]))
    b = m.to_json(m.audit([str(p)]))
    assert a == b


def test_no_html_input_error(tmp_path):
    with pytest.raises(m.InputError):
        m.audit([str(tmp_path)])


def test_missing_root_input_error(tmp_path):
    with pytest.raises(m.InputError):
        m.audit([str(tmp_path / "nope")])

def test_banned_root_input_error():
    for bad in ("/home/jonathon/ZWork", "/home/jonathon/Probate",
                "/home/jonathon/ZWork/LANES.md"):
        with pytest.raises(m.InputError):
            m.audit([bad])


def test_main_clean_rc0(tmp_path, capsys):
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(6))
    p = tmp_path / "ok.html"
    p.write_text(f"<ul class='gallery' style='{G3}'>{cards}</ul>")
    assert m.main(["--quiet", str(p)]) == 0
    assert "clean" in capsys.readouterr().out or "grid" in \
        capsys.readouterr().out


def test_main_error_rc1(tmp_path, capsys):
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(7))
    p = tmp_path / "bad.html"
    p.write_text(f"<ul class='gallery' style='{G3}'>{cards}</ul>")
    assert m.main(["--json", str(p)]) == 1
    import json as J
    assert J.loads(capsys.readouterr().out)["summary"]["errors"] >= 1


def test_main_strict_rc1_on_advisory(tmp_path):
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(6))
    p = tmp_path / "s.html"
    p.write_text("<ul class='gallery' style='display:grid;grid-template-"
                 "columns:repeat(auto-fit,minmax(200px,1fr))'>"
                 + cards + "</ul>")
    assert m.main(["--quiet", str(p)]) == 0
    assert m.main(["--quiet", "--strict", str(p)]) == 1


def test_main_bad_viewport_rc2(tmp_path, capsys):
    p = tmp_path / "x.html"
    p.write_text("<div class='gallery'></div>")
    assert m.main(["--viewports", "abc", str(p)]) == 2
    assert "viewport" in capsys.readouterr().err


def test_main_banned_rc2(capsys):
    assert m.main(["/home/jonathon/Probate"]) == 2
    assert "air-gap" in capsys.readouterr().err


def test_viewports_option_changes_floor(tmp_path):
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(7))
    p = tmp_path / "v.html"
    p.write_text(f"<ul class='gallery' style='{G3}'>{cards}</ul>")
    rep = m.audit([str(p)], viewports=[800], desktop=1024)
    assert not rep.errors
    assert any(f.code == "W1_orphan_below_desktop" for f in rep.warnings)


def test_desktop_floor_custom(tmp_path):
    cards = "".join(f"<li class='card'><img src='{i}'>" for i in range(7))
    p = tmp_path / "v2.html"
    p.write_text(f"<ul class='gallery' style='{G3}'>{cards}</ul>")
    rep = m.audit([str(p)], viewports=[800], desktop=768)
    assert any(f.code == "G1_desktop_orphan_row" for f in rep.errors)


def test_ul_with_class_is_candidate_container(tmp_path):
    p = tmp_path / "n.html"
    p.write_text("<ul class='prose'><li>x</li><li>y</li></ul>")
    grids, _ = m.collect_html(p)
    assert len(grids) == 1          # CANDIDATE_TAGS + class -> container
    assert len(grids[0].children) == 2
    rep = m.audit([str(p)])
    assert rep.gallery_grids == 0   # prose: not a gallery -> AU4 only


def test_bare_ul_not_container(tmp_path):
    p = tmp_path / "n2.html"
    p.write_text("<ul><li>x</li><li>y</li></ul>")
    grids, _ = m.collect_html(p)
    assert grids == []              # no vocab, no class/id, no inline grid
