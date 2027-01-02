"""Wave 565: mm2_img_srcset_chk.py — responsive srcset/sizes auditor.

The law set this suite pins, in order of blast radius:

* E1_source_media_shadowed is the ONLY error: a `<source>` inside a
  `<picture>` that no browser can ever select — because an earlier source
  with the same-or-no `type` already matches at every sampled viewport.
  Format-fallback chains (avif -> webp -> img) must NOT fire: they are the
  recommended pattern and the browser skips sources whose type it cannot
  decode.
* M1/M2 (sizes slot / srcset pick shrink between adjacent viewports) are
  an ADVISORY census, because the recommended phone-full-bleed ladder
  `(max-width:600px) 100vw, ... 1200px` legitimately shrinks demand at the
  breakpoint. The headline regression this whole wave exists for: that
  markup produces ZERO errors on the default gate and rc1 only under
  --strict.
* W1/W2/AU1/AU2 are rc-neutral advisories.
* Anything the pure-width model cannot decide (not-print, unknown media
  feature, calc(), percentage-of-what) SKIPS the picture/tag, never
  guesses.

Fixtures are tiny tmp_path HTML files; the real repo is never written.
"""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SCRIPT = REPO / "mm2_img_srcset_chk.py"

_spec = importlib.util.spec_from_file_location("mm2_img_srcset_chk", SCRIPT)
mod = importlib.util.module_from_spec(_spec)
# dataclass resolution needs the module registered before exec.
sys.modules["mm2_img_srcset_chk"] = mod
_spec.loader.exec_module(mod)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _html(tmp_path: Path, name: str, body: str) -> Path:
    p = tmp_path / name
    p.write_text("<!doctype html><html><body>" + body + "</body></html>",
                 encoding="utf-8")
    return p


def _codes(findings):
    return sorted(f.code for f in findings)


def _errors(rep):
    return [f for f in rep.findings if f.severity == mod.SEVERITY_ERROR]



# --------------------------------------------------------------------------
# split_top_level / parse_srcset
# --------------------------------------------------------------------------
def test_split_top_level_respects_parens():
    assert mod.split_top_level("a, (b,c), d") == ["a", "(b,c)", "d"]


def test_split_top_level_trailing_sep_and_blanks():
    assert mod.split_top_level("a,,b,") == ["a", "b"]


def test_split_top_level_empty():
    assert mod.split_top_level("") == []


def test_parse_srcset_width_descriptors():
    cands = mod.parse_srcset("a.jpg 400w, b.jpg 800w")
    assert [(c.url, c.width, c.density) for c in cands] == [
        ("a.jpg", 400.0, None), ("b.jpg", 800.0, None)]


def test_parse_srcset_density_descriptors():
    cands = mod.parse_srcset("a.jpg 1x, b.jpg 2x")
    assert [(c.width, c.density) for c in cands] == [
        (None, 1.0), (None, 2.0)]


def test_parse_srcset_paren_in_url_not_split():
    cands = mod.parse_srcset("a(1).jpg 400w, b.jpg 800w")
    assert [c.url for c in cands] == ["a(1).jpg", "b.jpg"]


def test_parse_srcset_last_descriptor_wins():
    cands = mod.parse_srcset("a.jpg 400w, a.jpg 800w")
    assert [c.width for c in cands] == [400.0, 800.0]


def test_parse_srcset_bare_url_no_descriptor():
    cands = mod.parse_srcset("solo.jpg")
    assert len(cands) == 1 and cands[0].width is None


def test_parse_srcset_uppercase_descriptor():
    cands = mod.parse_srcset("a.jpg 400W")
    assert cands[0].width == 400.0


def test_parse_srcset_garbage_descriptor_ignored():
    cands = mod.parse_srcset("a.jpg 400z")
    assert cands[0].width is None


# --------------------------------------------------------------------------
# parse_sizes
# --------------------------------------------------------------------------
REC_LADDER = "(max-width:600px) 100vw, (max-width:1000px) 60vw, 1200px"


def test_parse_sizes_recommended_ladder_modelable():
    clauses, modelable = mod.parse_sizes(REC_LADDER)
    assert modelable is True
    assert len(clauses) == 3
    assert clauses[-1].is_default and clauses[-1].length == "1200px"
    assert clauses[0].features == [("max-width", "600px")]


def test_parse_sizes_calc_unmodelable():
    _, modelable = mod.parse_sizes(
        "(min-width:600px) calc(100vw - 20px), 100vw")
    assert modelable is False


def test_parse_sizes_orientation_unmodelable():
    _, modelable = mod.parse_sizes("(orientation:landscape) 50vw, 100vw")
    assert modelable is False


def test_parse_sizes_auto_default_unmodelable():
    # `auto` sizing has element-specific preconditions (W197 owns them).
    _, modelable = mod.parse_sizes("auto")
    assert modelable is False


def test_parse_sizes_empty_returns_no_clauses():
    clauses, modelable = mod.parse_sizes("")
    assert clauses == [] and modelable is True


def test_parse_sizes_unknown_feature_conservative():
    _, modelable = mod.parse_sizes("(display-mode:standalone) 50vw, 100vw")
    assert modelable is False


def test_parse_sizes_conditionless_nonfinal_unmodelable():
    # a bare length mid-list kills everything after it -> do not trust order
    _, modelable = mod.parse_sizes("50vw, (max-width:600px) 100vw")
    assert modelable is False


def test_parse_sizes_and_features():
    clauses, modelable = mod.parse_sizes(
        "(min-width:400px) and (max-width:800px) 50vw, 100vw")
    assert modelable is True
    assert clauses[0].features == [("min-width", "400px"),
                                   ("max-width", "800px")]


def test_parse_sizes_trailing_conditional_has_no_default():
    # spec: the final entry is the default ONLY when it has no media
    # condition; a conditional tail leaves no default, so an unmatched
    # viewport falls back to the implicit 100vw (see resolve_size test).
    clauses, _ = mod.parse_sizes("(max-width:600px) 100vw, (min-width:700px) 50vw")
    assert clauses[-1].is_default is False and clauses[-1].features
    assert clauses[0].is_default is False


# --------------------------------------------------------------------------
# _length_to_px (via resolve) units
# --------------------------------------------------------------------------
@pytest.mark.parametrize("length,vp,expect", [
    ("600px", 1000, 600.0),
    ("50vw", 1000, 500.0),
    ("2em", 1000, 32.0),
    ("50%", 800, 400.0),
    ("nonsense", 800, None),
])
def test_length_units(length, vp, expect):
    clauses, _ = mod.parse_sizes(length)
    px, _winner = mod.resolve_size(clauses, vp)
    assert (px == expect) or (px is None and expect is None)


# --------------------------------------------------------------------------
# media_matches
# --------------------------------------------------------------------------
@pytest.mark.parametrize("media,vp,expect", [
    ("(max-width:600px)", 500, True),
    ("(max-width:600px)", 600, True),
    ("(max-width:600px)", 601, False),
    ("(min-width:600px)", 600, True),
    ("(min-width:600px)", 599, False),
    ("(width:600px)", 600, True),
    ("(width:600px)", 601, False),
    (None, 800, True),
    ("", 800, True),
    ("screen", 800, True),
    ("print", 800, False),
    ("not all", 800, None),
    ("(hover:hover)", 800, None),
    ("(min-width:600px) and (orientation:portrait)", 700, None),
    ("(max-width:600px), (min-width:1200px)", 1300, True),
    ("(max-width:600px), (min-width:1200px)", 900, False),
    ("garbage syntax here", 900, None),
])
def test_media_matches(media, vp, expect):
    assert mod.media_matches(media, vp) is expect or \
        mod.media_matches(media, vp) == expect


def test_media_matches_junk_never_falsely_true():
    # `not all` / unknown features are None (possibly-live), not False:
    # a source we cannot evaluate must never be declared dead.
    assert mod.media_matches("not all", 500) is None
    assert mod.media_matches("(unknownfeature:3)", 500) is None


# --------------------------------------------------------------------------
# clause_matches / resolve_size
# --------------------------------------------------------------------------
def test_resolve_size_first_match_wins():
    clauses, _ = mod.parse_sizes("(max-width:600px) 100vw, 60vw")
    px, winner = mod.resolve_size(clauses, 400)
    assert px == 400.0 and "100vw" in winner
    px, winner = mod.resolve_size(clauses, 800)
    assert px == pytest.approx(480.0) and winner == "60vw"


def test_resolve_size_no_default_falls_back_100vw():
    clauses, _ = mod.parse_sizes("(max-width:600px) 100vw, (min-width:700px) 50vw")
    px, winner = mod.resolve_size(clauses, 650)   # matches nothing
    assert px == 650 and "implicit" in winner


def test_resolve_size_empty_clauses_100vw():
    px, _ = mod.resolve_size([], 800)
    assert px == 800


def test_resolve_size_unmodelable_length_returns_none():
    clauses = [mod.Clause([], "calc(100vw - 20px)", True)]
    px, _winner = mod.resolve_size(clauses, 800)
    assert px is None


# --------------------------------------------------------------------------
# pick_candidate
# --------------------------------------------------------------------------
def test_pick_smallest_ge():
    assert mod.pick_candidate([400, 800, 1200], 500) == 800


def test_pick_exact_boundary_ge_inclusive():
    assert mod.pick_candidate([400, 800], 800) == 800


def test_pick_overflow_returns_largest():
    assert mod.pick_candidate([400, 800], 1500) == 800


def test_pick_empty_none():
    assert mod.pick_candidate([], 500) is None


def test_pick_is_nondecreasing_in_required():
    # the construction fact behind the reframe: pick can never shrink as
    # demand grows, so a M2 hit always originates in the sizes ladder.
    rungs = [320, 640, 960, 1280]
    seq = [mod.pick_candidate(rungs, d) for d in range(1, 2000, 7)]
    assert all(b >= a for a, b in zip(seq, seq[1:]))


# --------------------------------------------------------------------------
# sample_viewports
# --------------------------------------------------------------------------
def test_sample_includes_breakpoint_neighbours():
    clauses, _ = mod.parse_sizes("(max-width:600px) 100vw, 60vw")
    vps = mod.sample_viewports(clauses, (320, 1024))
    assert 599 in vps and 600 in vps and 601 in vps
    assert vps == sorted(vps)


def test_sample_positive_only():
    clauses, _ = mod.parse_sizes("(max-width:1px) 100vw, 50vw")
    assert all(v > 0 for v in mod.sample_viewports(clauses, (0, -5, 400)))


# --------------------------------------------------------------------------
# audit_tag — M1 / M2 / W1 / W2 / AU1 / AU2
# --------------------------------------------------------------------------
def _tag(line=1, tag="img", srcset=None, sizes=None, src="s.jpg",
         media=None, stype=None, picture=None):
    return mod.Tag(line, tag, srcset, sizes, src, media, stype, picture)


def _audit(tag, grid=(320, 1024), dpr=1.0):
    cands = mod.parse_srcset(tag.srcset or "")
    clauses, modelable = (mod.parse_sizes(tag.sizes) if tag.sizes
                          else ([], True))
    if not tag.sizes:
        clauses, modelable = [mod.Clause([], "100vw", True)], True
    return mod.audit_tag(tag, cands, clauses, modelable, dpr, "t.html", grid)


def test_audit_tag_no_width_descriptors_AU2():
    res = _audit(_tag(srcset="a.jpg 1x, b.jpg 2x", sizes="100vw"))
    assert _codes(res.findings) == ["AU2_no_width_descriptors"]
    assert res.modelable is False


def test_audit_tag_unmodelable_sizes_AU1():
    res = _audit(_tag(srcset="a.jpg 400w, b.jpg 800w",
                      sizes="(orientation:landscape) 50vw, 100vw"))
    assert _codes(res.findings) == ["AU1_sizes_unmodelable"]
    assert res.modelable is False


def test_audit_tag_clean_ladder_no_findings():
    res = _audit(_tag(srcset="a.jpg 400w, b.jpg 800w, c.jpg 1200w",
                      sizes="(max-width:600px) 400px, (max-width:1000px) 800px, 1200px"),
                 grid=(320, 500, 800, 1200))
    assert res.modelable is True
    assert res.findings == []


def test_audit_tag_recommended_ladder_is_not_error():
    # THE regression from the reframe: phone full-bleed -> tablet cols ->
    # desktop cap shrinks demand at 600px. Must be advisory, never error.
    res = _audit(_tag(srcset=(
        "p400.jpg 400w, p600.jpg 600w, p900.jpg 900w, p1200.jpg 1200w"),
        sizes=REC_LADDER))
    assert _errors_from(res) == []
    assert any(f.code == "M1_sizes_slot_shrinks" for f in res.findings)


def _errors_from(res):
    return [f for f in res.findings if f.severity == mod.SEVERITY_ERROR]


def test_audit_tag_m2_cannot_fire_on_monotonic_demand():
    # demand grows monotonically here, so an M2 can only come from pick;
    # with non-decreasing demand it must NOT fire (vacuity proof):
    res = _audit(_tag(srcset="a.jpg 320w, b.jpg 640w, c.jpg 1280w",
                      sizes="(max-width:600px) 300px, (max-width:1000px) 620px, 1260px"),
                 grid=(320, 800, 1200))
    assert "M2_srcset_pick_shrinks" not in _codes(res.findings)


def test_audit_tag_descending_layout_sizes_do_not_shrink_demand():
    res = _audit(_tag(srcset="a.jpg 200w, b.jpg 400w, c.jpg 800w",
                      sizes="(min-width:400px) 800px, 40vw"),
                 grid=(320, 500, 1024))
    # (min-width:400px) 800px matches at 500 and 1024 -> flat there;
    # at 320 it falls to 40vw=128. Ascending: 128 -> 800 -> 800, no shrink.
    assert "M1_sizes_slot_shrinks" not in _codes(res.findings)


def test_audit_tag_m1_shrink_detected():
    res = _audit(_tag(srcset="a.jpg 200w, b.jpg 400w, c.jpg 800w",
                      sizes="(max-width:500px) 100vw, 20vw"),
                 grid=(400, 800, 1600))
    assert "M1_sizes_slot_shrinks" in _codes(res.findings)
    m1 = [f for f in res.findings if f.code == "M1_sizes_slot_shrinks"][0]
    assert m1.detail["from_demand"] > m1.detail["to_demand"]


def test_audit_tag_w1_ascending_min_width_suspect():
    # first-match-wins: '(min-width:400px) 900px' already covers the
    # '(min-width:800px) 800px' window with a LARGER length -> dead clause.
    res = _audit(_tag(srcset="a.jpg 400w, b.jpg 800w",
                      sizes="(min-width:400px) 900px, (min-width:800px) 800px, 800px"),
                 grid=(300, 500, 900))
    assert "W1_sizes_order_suspect" in _codes(res.findings)
    assert res.modelable is True


def test_audit_tag_w2_dead_clause():
    # correct (largest-first) min-width order would be 800 then 400; here the
    # ascending order makes the later 800px clause unreachable: the earlier
    # '(min-width:400px) 100vw' already wins every viewport >= 800, so the
    # 90vw clause is never selected anywhere.
    res = _audit(_tag(srcset="a.jpg 400w, b.jpg 800w",
                      sizes="(min-width:400px) 100vw, (min-width:800px) 90vw, 100vw"),
                 grid=(300, 500, 900))
    assert "W2_clause_never_selected" in _codes(res.findings)
    assert res.modelable is True



def test_audit_tag_dpr_scales_demand_not_ladder():
    tag = _tag(srcset="a.jpg 200w, b.jpg 400w", sizes="(max-width:500px) 100vw, 20vw")
    lo = _audit(tag, grid=(400, 1200), dpr=1.0)
    hi = _audit(tag, grid=(400, 1200), dpr=2.0)
    m1_lo = [f for f in lo.findings if f.code == "M1_sizes_slot_shrinks"]
    m1_hi = [f for f in hi.findings if f.code == "M1_sizes_slot_shrinks"]
    assert m1_lo and m1_hi
    assert m1_hi[0].detail["from_demand"] == 2 * m1_lo[0].detail["from_demand"]


def test_audit_tag_source_density_ladder_skipped_not_monotonicity():
    # density descriptors are W104/W211's axis, not this one.
    res = _audit(_tag(tag="source", srcset="a.jpg 1x, b.jpg 2x"))
    assert _codes(res.findings) == ["AU2_no_width_descriptors"]


# --------------------------------------------------------------------------
# _can_win / audit_picture_groups — E1
# --------------------------------------------------------------------------
def _group(*pairs):
    # pairs of (media, stype)
    return [_mod_source(i, m, t) for i, (m, t) in enumerate(pairs)]


def _mod_source(i, media, stype):
    return mod.Tag(10 + i, "source", f"v{i}.jpg 800w", None, None,
                   media, stype, 1)


def test_can_win_media_less_earlier_blocks_later_regardless_of_type():
    g = _group((None, None), ("(max-width:600px)", "image/avif"))
    # s0 always matches & always decodes -> s1 can never win
    assert mod._can_win(g, 0, 500) == (True, True)
    assert mod._can_win(g, 1, 500) == (True, False)


def test_can_win_different_type_does_not_block():
    g = _group(("(max-width:600px)", "image/webp"),
               ("(max-width:600px)", "image/avif"))
    # a browser that decodes avif but not webp skips s0 -> s1 wins there
    assert mod._can_win(g, 1, 500) == (True, True)


def test_can_win_same_type_blocks():
    g = _group(("(max-width:600px)", "image/avif"),
               ("(max-width:600px)", "image/avif"))
    # same format -> s0 always wins whenever s1 would match -> s1 dead
    assert mod._can_win(g, 1, 500) == (True, False)
    assert mod._can_win(g, 1, 700) == (True, False)  # s1 never matches either


def test_can_win_unparseable_media_is_undecided():
    g = _group(("not all", None), ("(max-width:600px)", None))
    assert mod._can_win(g, 1, 500) == (False, False)

def test_can_win_disjoint_media_still_live():
    g = _group(("(max-width:600px)", None), ("(min-width:601px)", None))
    assert mod._can_win(g, 1, 800) == (True, True)
    assert mod._can_win(g, 1, 500) == (True, False)  # only at 500, but alive




def test_e1_shadowed_narrow_breakpoint():
    # wide-first (max-width:600px) shadows the later narrow (max-width:500px):
    # every viewport <=500 also matches <=600, and both are type-less, so the
    # 500px source can never be the first match. (500-then-600 would be LEGAL.)
    html = ("<picture>"
            '<source srcset="b.jpg 1200w" media="(max-width:600px)">'
            '<source srcset="a.jpg 800w" media="(max-width:500px)">'
            '<img src="c.jpg" alt="c"></picture>')
    rep = mod.audit_html(html, "x.html")
    errs = _errors(rep)
    assert [f.code for f in errs] == ["E1_source_media_shadowed"]
    assert errs[0].line == 1        # the (max-width:500px) source


def test_e1_sound_disjoint_picture_zero_findings():
    html = ("<picture>"
            '<source srcset="a.jpg 800w" media="(max-width:600px)">'
            '<source srcset="b.jpg 1200w" media="(min-width:601px)">'
            '<img src="c.jpg" alt="c"></picture>')
    rep = mod.audit_html(html, "x.html")
    assert rep.findings == []


def test_e1_format_fallback_chain_is_legal():
    # avif -> webp -> img: each earlier source is skippable (browser that
    # cannot decode avif/webp steps down the chain). Must NOT fire.
    html = ("<picture>"
            '<source srcset="h.avif" type="image/avif">'
            '<source srcset="h.webp" type="image/webp">'
            '<img src="h.jpg" alt="h"></picture>')
    rep = mod.audit_html(html, "x.html")
    assert _errors(rep) == []


def test_e1_same_type_media_less_pair_fires():
    html = ("<picture>\n"
            '<source srcset="hero-2x.avif 2x" type="image/avif">\n'
            '<source srcset="hero-1x.avif 1x" type="image/avif">\n'
            '<img src="hero.avif" alt="h"></picture>')
    rep = mod.audit_html(html, "x.html")
    errs = _errors(rep)
    assert len(errs) == 1
    assert errs[0].line == 3        # the second (shadowed) source
    assert errs[0].detail["type"] == "image/avif"


def test_e1_unparseable_media_skips_whole_picture():
    html = ("<picture>"
            '<source srcset="a.jpg 800w" media="not all">'
            '<source srcset="b.jpg 1200w" media="(max-width:600px)">'
            '<img src="c.jpg" alt="c"></picture>')
    rep = mod.audit_html(html, "x.html")
    assert _errors(rep) == []       # undecided -> never guess dead


def test_e1_ignores_audio_video_sources():
    html = ("<audio controls>"
            '<source srcset="a.jpg" media="(max-width:500px)">'
            '<source srcset="b.jpg" media="(max-width:600px)">'
            "</audio>")
    rep = mod.audit_html(html, "x.html")
    # sources are collected (they carry srcset) but picture groups = 0
    assert rep.pictures == 0
    assert _errors(rep) == []


def test_e1_source_without_srcset_excluded():
    # the collector only keeps srcset-bearing tags; a plain format source
    # in a chain is invisible here, which is exactly why same-TYPE (not
    # "every earlier") blocking is what makes E1 sound.
    html = ("<picture>"
            '<source srcset="a.jpg 800w" media="(max-width:600px)">'
            '<img src="b.jpg" alt="b"></picture>')
    rep = mod.audit_html(html, "x.html")
    assert rep.errors == [] and rep.pictures == 1


def test_e1_nested_picture_scopes_groups():
    html = ("<picture>\n"
            '<source srcset="outer.jpg 800w" media="(min-width:700px)">\n'
            "<picture>\n"
            '<source srcset="inner-b.jpg 600w" media="(max-width:600px)">\n'
            '<source srcset="inner-a.jpg 400w" media="(max-width:500px)">\n'
            '<img src="i.jpg" alt="i">\n'
            "</picture>\n"
            '<img src="o.jpg" alt="o">\n'
            "</picture>")
    rep = mod.audit_html(html, "x.html")
    assert rep.pictures == 2
    errs = _errors(rep)
    # only the INNER group pairs up; inner-a (line 5) is shadowed by inner-b.
    assert len(errs) == 1 and errs[0].line == 5


def test_picture_groups_and_census():
    html = ("<picture><img src=a.jpg alt=a></picture>"
            "<picture><img src=b.jpg alt=b></picture>")
    rep = mod.audit_html(html, "x.html")
    assert rep.pictures == 2 and rep.tags == 0    # no srcset -> not counted


def test_collect_tags_case_insensitive_and_first_dup_wins():
    tags = mod.collect_tags('<IMG SRCSET="a.jpg 400w" srcset="b.jpg 800w" src=x>')
    assert len(tags) == 1
    assert tags[0].srcset == "a.jpg 400w"          # first occurrence wins
    assert tags[0].tag == "img"


def test_collect_tags_script_cdata_not_parsed():
    # clean.html's comment: html.parser treats script as CDATA, so a fake
    # markup string with srcset must never be counted.
    tags = mod.collect_tags(
        "<script>const f = '<source srcset=\"fake 1w\">';</script>")
    assert tags == []


def test_collect_tags_self_closing_and_void_variants():
    tags = mod.collect_tags(
        '<img srcset="a.jpg 1w" alt=""><br><source srcset="b.jpg 2w">')
    assert [t.tag for t in tags] == ["img", "source"]


# --------------------------------------------------------------------------
# audit_html integration
# --------------------------------------------------------------------------
def test_audit_html_counts_and_sorting_errors_first():
    html = ('<img srcset="p400.jpg 400w, p800.jpg 800w" '
            'sizes="(max-width:800px) 90vw, 40vw" src=p.jpg alt=p>\n'
            "<picture>\n"
            '<source srcset="l.jpg 200w" media="(max-width:400px)">\n'
            '<source srcset="s.jpg 100w" media="(max-width:300px)">\n'
            '<img src=l.jpg alt=l></picture>')
    rep = mod.audit_html(html, "x.html")
    assert rep.tags == 3 and rep.pictures == 1
    assert rep.findings[0].severity == mod.SEVERITY_ERROR
    assert rep.findings[0].line == 4          # the shadowed narrow source
    assert [f.severity for f in rep.findings] == sorted(
        [f.severity for f in rep.findings],
        key=lambda s: s != mod.SEVERITY_ERROR)


def test_audit_html_no_srcset_tags_ignored():
    rep = mod.audit_html('<img src="a.jpg" alt="a">', "x.html")
    assert rep.tags == 0 and rep.findings == []


def test_img_without_sizes_modelable_via_100vw():
    rep = mod.audit_html('<img srcset="a.jpg 400w, b.jpg 800w" src=a.jpg alt=a>',
                         "x.html")
    assert rep.modelable_tags == 1
    assert rep.findings == []          # 100vw demand is monotonic


# --------------------------------------------------------------------------
# iter_html / run
# --------------------------------------------------------------------------
def test_iter_html_dir_and_file_and_htm(tmp_path):
    d = tmp_path / "sub"
    d.mkdir()
    a = _html(tmp_path, "a.html", "<img srcset='a.jpg 1w'>")
    b = _html(d, "b.html", "<img srcset='b.jpg 1w'>")
    c = d / "c.htm"
    c.write_text("<img srcset='c.jpg 1w'>", encoding="utf-8")
    txt = d / "skip.txt"
    txt.write_text("<img srcset='t.jpg 1w'>", encoding="utf-8")
    out = mod.iter_html([tmp_path], [])
    assert out == sorted([a, b, c], key=str)
    assert txt not in out


def test_iter_html_single_file_root(tmp_path):
    a = _html(tmp_path, "a.html", "<img>")
    assert mod.iter_html([a], []) == [a]


def test_iter_html_dedupes_overlapping_roots(tmp_path):
    a = _html(tmp_path, "a.html", "<img>")
    assert mod.iter_html([tmp_path, a], [a]) == [a]


def test_iter_html_missing_root_raises(tmp_path):
    with pytest.raises(mod.InputError):
        mod.iter_html([tmp_path / "nope"], [])


def test_iter_html_missing_file_raises(tmp_path):
    with pytest.raises(mod.InputError):
        mod.iter_html([], [tmp_path / "nope.html"])


@pytest.mark.parametrize("banned", [
    "/home/jonathon/ZWork/site", "/home/jonathon/Probate/x",
    "/mnt/hosts/koopa/site"])
def test_iter_html_banned_roots(banned):
    with pytest.raises(mod.InputError):
        mod.iter_html([Path(banned)], [])


def test_run_merges_tags_and_problems(tmp_path):
    _html(tmp_path, "a.html", "<picture>"
          '<source srcset="y.jpg 200w" media="(max-width:400px)">'
          '<source srcset="x.jpg 100w" media="(max-width:300px)">'
          '<img src=y.jpg alt=y></picture>')
    rep, paths, problems = mod.run([tmp_path], [])
    assert len(paths) == 1 and problems == []
    assert rep.tags == 2 and rep.pictures == 1
    assert len(rep.errors) == 1


def test_run_empty_dir_records_problem(tmp_path):
    rep, paths, problems = mod.run([tmp_path], [])
    assert paths == [] and problems == ["no HTML files found"]


def test_run_is_deterministic(tmp_path):
    _html(tmp_path, "a.html", '<img srcset="p400.jpg 400w" '
          'sizes="(max-width:800px) 90vw, 40vw" src=p.jpg alt=p>')
    r1, p1, _ = mod.run([tmp_path], [])
    r2, p2, _ = mod.run([tmp_path], [])
    assert mod.to_json(r1, p1, 0) == mod.to_json(r2, p2, 0)
    assert mod.to_md(r1, p1) == mod.to_md(r2, p2)


# --------------------------------------------------------------------------
# output formats
# --------------------------------------------------------------------------
def test_to_json_keys_and_counts():
    rep = mod.Report(tags=3, pictures=1, modelable_tags=2, clauses_evaluated=4)
    rep.findings.append(mod.Finding("E1_source_media_shadowed", "error",
                                    "f.html", 7, "dead source", {"type": None}))
    payload = json.loads(mod.to_json(rep, [Path("f.html")], 1))
    assert payload["schema"] == mod.SCHEMA
    assert payload["files"] == 1 and payload["tags_with_srcset"] == 3
    assert payload["picture_groups"] == 1
    assert payload["errors"] == 1 and payload["advisories"] == 0
    assert payload["counts"] == {"E1_source_media_shadowed": 1}
    f0 = payload["findings"][0]
    assert f0["code"] == "E1_source_media_shadowed" and f0["line"] == 7


def test_to_json_sorted_keys_stable():
    rep = mod.Report()
    a = mod.to_json(rep, [], 0)
    assert a == json.dumps(json.loads(a), indent=2, sort_keys=True) + "\n"


def test_to_md_sections():
    rep = mod.Report(tags=1)
    rep.findings.append(mod.Finding("M1_sizes_slot_shrinks", "advisory",
                                    "f.html", 2, "slot shrinks"))
    md = mod.to_md(rep, [Path("f.html")])
    assert "# Responsive srcset monotonicity audit" in md
    assert "## Errors" in md and "## Advisories" in md
    assert "_No shadowed `<picture>` sources._" in md
    assert "M1_sizes_slot_shrinks" in md


def test_to_md_clean():
    md = mod.to_md(mod.Report(), [])
    assert "_None._" in md


# --------------------------------------------------------------------------
# _parse_viewports
# --------------------------------------------------------------------------
def test_parse_viewports_ok():
    assert mod._parse_viewports("400, 500") == [400, 500]


@pytest.mark.parametrize("bad", ["0", "-10", "abc", "", " , "])
def test_parse_viewports_rejects(bad):
    with pytest.raises(mod.InputError):
        mod._parse_viewports(bad)


# --------------------------------------------------------------------------
# main() exit-code table
# --------------------------------------------------------------------------
def _main(argv):
    return mod.main(list(argv))


def test_main_error_picture_rc1(tmp_path, capsys):
    f = _html(tmp_path, "bad.html", "<picture>"
              '<source srcset="b.jpg 200w" media="(max-width:400px)">'
              '<source srcset="a.jpg 100w" media="(max-width:300px)">'
              '<img src=b.jpg alt=b></picture>')
    assert _main(["--file", str(f), "--quiet"]) == 1


def test_main_advisory_default_rc0_strict_rc1(tmp_path):
    f = _html(tmp_path, "shrink.html", '<img srcset="a.jpg 400w, b.jpg 800w" '
              'sizes="(max-width:800px) 90vw, 40vw" src=a.jpg alt=a>')
    assert _main(["--file", str(f), "--quiet"]) == 0
    assert _main(["--file", str(f), "--quiet", "--strict"]) == 1


def test_main_clean_rc0(tmp_path, capsys):
    f = _html(tmp_path, "ok.html", '<img srcset="a.jpg 400w, b.jpg 800w" '
              'sizes="(max-width:600px) 400px, 800px" src=a.jpg alt=a>')
    assert _main(["--file", str(f), "--quiet"]) == 0
    out = capsys.readouterr().out
    assert out == ""                                  # --quiet suppresses md


def test_main_json_to_stdout_and_rc(tmp_path, capsys):
    f = _html(tmp_path, "bad.html", "<picture>"
              '<source srcset="b.jpg 200w" media="(max-width:400px)">'
              '<source srcset="a.jpg 100w" media="(max-width:300px)">'
              '<img src=b.jpg alt=b></picture>')
    assert _main(["--file", str(f), "--json"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["errors"] == 1


def test_main_markdown_printed_by_default(tmp_path, capsys):
    f = _html(tmp_path, "ok.html", '<img srcset="a.jpg 1w" src=a.jpg alt=a>')
    assert _main(["--file", str(f)]) == 0
    assert "# Responsive srcset monotonicity audit" in capsys.readouterr().out


def test_main_missing_file_rc2(tmp_path, capsys):
    assert _main(["--file", str(tmp_path / "ghost.html"), "--quiet"]) == 2
    assert "input error" in capsys.readouterr().err


def test_main_banned_root_rc2(capsys):
    assert _main(["/home/jonathon/ZWork", "--quiet"]) == 2


def test_main_bad_viewport_rc2(tmp_path, capsys):
    f = _html(tmp_path, "ok.html", '<img srcset="a.jpg 1w" src=a.jpg alt=a>')
    assert _main(["--file", str(f), "--quiet", "--viewports", "0"]) == 2
    assert "viewport" in capsys.readouterr().err


def test_main_empty_dir_warns_rc0(tmp_path, capsys):
    assert _main([str(tmp_path), "--quiet"]) == 0
    assert "no HTML files found" in capsys.readouterr().err


def test_main_positional_root_and_extra_root_flags(tmp_path):
    a = tmp_path / "a"
    b = tmp_path / "b"
    a.mkdir(); b.mkdir()
    _html(a, "x.html", "<picture>"
          '<source srcset="q.jpg 200w" media="(max-width:400px)">'
          '<source srcset="p.jpg 100w" media="(max-width:300px)">'
          '<img src=q.jpg alt=q></picture>')
    _html(b, "y.html", '<img srcset="a.jpg 1w" src=a.jpg alt=a>')
    assert _main([str(a), str(b), "--quiet"]) == 1
    assert _main(["--root", str(b), "--quiet"]) == 0


def test_main_dpr_flag_flips_pick_census(tmp_path):
    f = _html(tmp_path, "d.html", '<img srcset="a.jpg 300w, b.jpg 600w" '
              'src=a.jpg alt=a>')
    assert _main(["--file", str(f), "--quiet", "--dpr", "4", "--strict"]) == 0


def test_main_viewports_narrow_sampling(tmp_path):
    # a narrow user grid must not hide the 800px breakpoint: sampling
    # expands it, exposing the 90vw->40vw demand shrink (advisory only).
    f = _html(tmp_path, "v.html", '<img srcset="a.jpg 400w, b.jpg 800w" '
              'sizes="(max-width:800px) 90vw, 40vw" src=a.jpg alt=a>')
    assert _main(["--file", str(f), "--quiet", "--viewports", "100,200"]) == 0
    assert _main(["--file", str(f), "--quiet", "--viewports", "100,200",
                  "--strict"]) == 1


def test_law_catalogue_pinned():
    assert mod.ERROR_LAWS == ("E1_source_media_shadowed",)
    assert set(mod.ADVISORY_LAWS) == {
        "M1_sizes_slot_shrinks", "M2_srcset_pick_shrinks",
        "W1_sizes_order_suspect", "W2_clause_never_selected",
        "AU1_sizes_unmodelable", "AU2_no_width_descriptors"}


def test_real_fixture_pair_reproduces_live_hit():
    # tools/portfolio_lazy_img_examples/clean.html has the same-type
    # media-less pair; the product must reproduce the live sweep's finding.
    src = REPO / "tools" / "portfolio_lazy_img_examples" / "clean.html"
    if not src.exists():
        pytest.skip("fixture removed with the example dir")
    rep = mod.audit_html(src.read_text(encoding="utf-8", errors="replace"),
                         str(src))
    assert any(f.code == "E1_source_media_shadowed" and f.line == 16
               for f in rep.errors)
