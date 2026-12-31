#!/usr/bin/env python3
"""Offline tests for og_card_bounds_cli.py (tmp_path fixtures only, no network).

Wave 472, 2026-12-28. Pins: the byte-vs-char divergence that W205's char
matrix cannot see, the DECLARED cut model (whole-character byte cut, 12-char
space back-off, ellipsis-free budget), every law's severity class, the four
rc2 input-error guards, the SVG typography/transform model (including what
it REFUSES to guess), determinism, --budgets merge, --strict, --page.
"""
import importlib.util
import json
import pathlib
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location(
    "ogbcli", HERE / "og_card_bounds_cli.py")
ogb = importlib.util.module_from_spec(SPEC)
sys.modules["ogbcli"] = ogb
SPEC.loader.exec_module(ogb)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def page_html(title=None, desc=None, extra=""):
    head = []
    if title is not None:
        head.append(f'<meta property="og:title" content="{title}">')
    if desc is not None:
        head.append(f'<meta property="og:description" content="{desc}">')
    return ("<!doctype html><html><head>" + "".join(head) + extra
            + "</head><body>x</body></html>")


def run(tmp_path, capsys, *extra, root=None, page=None):
    argv = ["--root", str(root or tmp_path), "--json", *extra]
    if page:
        argv += ["--page", page]
    rc = ogb.main(argv)
    return rc, json.loads(capsys.readouterr().out)


def put(root, name, text):
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def laws(rep, key):
    return [r["law"] for r in rep[key]]


# --------------------------------------------------------------------------
# 1. the byte lens — the gap W205 leaves
# --------------------------------------------------------------------------
def test_byte_budget_bites_where_char_budget_passes(tmp_path, capsys):
    # 70 chars (passes X's 70-char cap, not over) but 82 UTF-8 bytes (fails
    # Discord 70B): the exact class W205's char matrix cannot see.
    accented = "café " * 12 + "x" * 10
    assert len(accented) == 70
    assert len(accented.encode("utf-8")) == 82
    put(tmp_path, "p.html", page_html(title=accented))
    rc, rep = run(tmp_path, capsys)
    assert rc == 1
    assert "T1" in laws(rep, "findings")              # byte budget: finding
    assert "T2" not in laws(rep, "findings")          # char budget: passes
    t1 = [f for f in rep["findings"] if f["law"] == "T1"][0]
    assert t1["detail"]["unit"] == "bytes"
    assert t1["detail"]["measured"] == 82


def test_entity_ampersand_is_one_byte_after_norm():
    # after unescaping, "R&amp;D" is "R&D" — 3 chars, 3 bytes
    assert ogb.norm("R&amp;D") == "R&D"
    assert ogb.unit_len(ogb.norm("R&amp;D"), "bytes") == 3


def test_norm_collapses_whitespace_runs():
    assert ogb.norm(" a\n\t b ") == "a b"


# --------------------------------------------------------------------------
# 2. the declared cut model
# --------------------------------------------------------------------------
def test_byte_cut_never_splits_a_codepoint():
    value = "a" * 69 + "é"                  # 71 bytes, 70 chars
    shown, cut, mid = ogb.cut_display(value, 70, "bytes")
    assert cut is True
    assert shown == "a" * 69                 # continuation byte dropped whole
    assert mid is True                       # no space within the window


def test_space_backoff_within_window_not_midword():
    value = "x" * 11 + " " + "y" * 20
    shown, cut, mid = ogb.cut_display(value, 13, "chars")
    assert cut is True and mid is False
    assert shown == "x" * 11                 # backed off to the space
    assert ogb.tail_words(value, shown) == 1


def test_hard_midword_cut_when_no_space_in_window():
    shown, cut, mid = ogb.cut_display("A" * 100, 70, "chars")
    assert shown == "A" * 70 and cut is True and mid is True
    shown2, cut2, mid2 = ogb.cut_display("word" * 40, 15, "chars")
    assert mid2 is True and shown2 == "wordwordwordwor"


def test_within_budget_not_cut():
    assert ogb.cut_display("short title", 70, "bytes") == ("short title",
                                                           False, False)


def test_ellipsis_consumes_no_budget():
    # model returns only the visible text; the ellipsis is added at render
    value = "alpha bravo charlie"
    shown, cut, _ = ogb.cut_display(value, 12, "chars")   # lands past "charl"i
    assert "…" not in shown
    assert shown == "alpha bravo" and cut is True


def test_long_title_finding_names_visible_tail(tmp_path, capsys):
    title = "otel-genai-trace silent zombie — how a distributed trace " \
            "revealed an agent that never finished"
    put(tmp_path, "p.html", page_html(title=title))
    rc, rep = run(tmp_path, capsys)
    assert rc == 1
    t1 = [f for f in rep["findings"] if f["law"] == "T1"][0]
    assert "a reader sees" in t1["message"]


# --------------------------------------------------------------------------
# 3. title laws T2..T5
# --------------------------------------------------------------------------
def test_char_over_limit_is_finding(tmp_path, capsys):
    put(tmp_path, "p.html", page_html(title="z" * 71))
    rc, rep = run(tmp_path, capsys)
    assert "T2" in laws(rep, "findings")
    assert "T1" in laws(rep, "findings")      # 71 'z' = 71 bytes too
    assert "T5" in laws(rep, "advisories")    # mid-word (no spaces)


def test_convention_over_is_advisory_only(tmp_path, capsys):
    title = "a" * 30 + " " + "b" * 30          # 61 chars, <=70: T3 only
    put(tmp_path, "p.html", page_html(title=title))
    rc, rep = run(tmp_path, capsys)
    assert rc == 0                              # advisory never moves rc
    assert laws(rep, "findings") == []
    assert "T3" in laws(rep, "advisories")


def test_brand_suffix_flagged(tmp_path, capsys):
    put(tmp_path, "p.html", page_html(title="Trace forensics | Jonathon Henderson"))
    rc, rep = run(tmp_path, capsys)
    t4 = [a for a in rep["advisories"] if a["law"] == "T4"]
    assert len(t4) == 1 and "Facebook asks" in t4[0]["message"]


def test_two_word_brand_tail_still_flagged(tmp_path, capsys):
    put(tmp_path, "p.html", page_html(title="Evals — Jonathon Henderson PhD"))
    rc, rep = run(tmp_path, capsys)
    assert "T4" in laws(rep, "advisories")


def test_no_false_brand_suffix_on_plain_dash(tmp_path, capsys):
    put(tmp_path, "p.html", page_html(title="Silent-Zombie Trace Detection"))
    rc, rep = run(tmp_path, capsys)
    assert "T4" not in laws(rep, "advisories")


def test_empty_title_is_finding(tmp_path, capsys):
    put(tmp_path, "p.html", page_html(title=""))
    rc, rep = run(tmp_path, capsys)
    assert any("EMPTY" in f["message"] for f in rep["findings"])


def test_twitter_title_judged_by_og_budget(tmp_path, capsys):
    # X falls back to og:*: a budget on og:title judges twitter:title too
    html = ('<meta property="og:title" content="ok">'
            '<meta name="twitter:title" content="' + "t" * 90 + '">')
    put(tmp_path, "p.html", html)
    rc, rep = run(tmp_path, capsys)
    hits = [f for f in rep["findings"] if f["law"] == "T2"]
    assert len(hits) == 1 and "twitter:title" in hits[0]["message"]


# --------------------------------------------------------------------------
# 4. description laws T6..T9, A9
# --------------------------------------------------------------------------
def test_desc_byte_and_char_budgets(tmp_path, capsys):
    d = ("word " * 44).strip()                 # 219 chars, 219 bytes
    put(tmp_path, "p.html", page_html(desc=d))
    rc, rep = run(tmp_path, capsys)
    assert rc == 1
    assert "T7" in laws(rep, "findings")        # over 200 chars
    assert "T9" in laws(rep, "advisories")      # over 160 convention
    assert "T6" not in laws(rep, "findings")    # under 350 bytes
    assert "A9" not in laws(rep, "advisories")  # cut backs off to a space


def test_desc_head_without_sentence_end(tmp_path, capsys):
    d = "alpha " * 30 + ". tail " * 10        # no terminator before char 80
    put(tmp_path, "p.html", page_html(desc=d))
    rc, rep = run(tmp_path, capsys)
    t8 = [a for a in rep["advisories"] if a["law"] == "T8"]
    assert t8 and "no sentence end" in t8[0]["message"]


def test_desc_head_with_sentence_end_not_flagged(tmp_path, capsys):
    d = "The point lands early. " + "padding " * 30
    put(tmp_path, "p.html", page_html(desc=d))
    rc, rep = run(tmp_path, capsys)
    assert "T8" not in laws(rep, "advisories")


# --------------------------------------------------------------------------
# 5. preview-drop hard limits and image count
# --------------------------------------------------------------------------
def test_sitename_over_256_drops_preview(tmp_path, capsys):
    put(tmp_path, "p.html", page_html(title="t",
        extra=f'<meta property="og:site_name" content="{"s" * 257}">'))
    rc, rep = run(tmp_path, capsys)
    assert "H1" in laws(rep, "findings")


def test_alt_4097_drops_preview_420_does_not(tmp_path, capsys):
    # 420-char cap is owned by W212/W326 — this tool only judges 4,096
    put(tmp_path, "a.html", page_html(title="t",
        extra=f'<meta property="og:image:alt" content="{"a" * 500}">'))
    rc, rep = run(tmp_path, capsys, page="a.html")
    assert "H2" not in laws(rep, "findings")
    put(tmp_path, "b.html", page_html(title="t",
        extra=f'<meta property="og:image:alt" content="{"a" * 4097}">'))
    rc, rep = run(tmp_path, capsys, page="b.html")
    assert "H2" in laws(rep, "findings")


def test_url_over_2048(tmp_path, capsys):
    put(tmp_path, "p.html", page_html(title="t",
        extra=f'<meta property="og:url" content="https://e.com/{"u" * 2040}">'))
    rc, rep = run(tmp_path, capsys)
    assert "U1" in laws(rep, "findings")


def test_five_og_images_flagged_four_not(tmp_path, capsys):
    four = "".join(f'<meta property="og:image" content="https://e.com/{i}.png">'
                   for i in range(4))
    put(tmp_path, "ok.html", page_html(title="t", extra=four))
    rc, rep = run(tmp_path, capsys, page="ok.html")
    assert "I0" not in laws(rep, "findings")
    five = four + '<meta property="og:image" content="https://e.com/5.png">'
    put(tmp_path, "bad.html", page_html(title="t", extra=five))
    rc, rep = run(tmp_path, capsys, page="bad.html")
    i0 = [f for f in rep["findings"] if f["law"] == "I0"]
    assert len(i0) == 1 and i0[0]["detail"]["count"] == 5


# --------------------------------------------------------------------------
# 6. SVG artboard model
# --------------------------------------------------------------------------
def svg(body, attrs='viewBox="0 0 1200 630"'):
    return f'<svg xmlns="http://www.w3.org/2000/svg" {attrs}>{body}</svg>'


def judge_svg(tmp_path, capsys, svg_text, manifest=None, extra=()):
    src = put(tmp_path, "card.svg", svg_text)
    mp = put(tmp_path, "manifest.json",
             json.dumps(manifest or [{"svg": str(src)}]))
    put(tmp_path, "empty.html", page_html(title="t"))
    rc, rep = run(tmp_path, capsys, "--svg-manifest", str(mp), *extra)
    return rc, rep


def test_s1_wrong_canvas(tmp_path, capsys):
    rc, rep = judge_svg(tmp_path, capsys,
                        svg('<text x="100" y="100" font-size="40">hi</text>',
                            'viewBox="0 0 800 600"'))
    s1 = [f for f in rep["findings"] if f["law"] == "S1"]
    assert len(s1) == 1 and s1[0]["detail"] == {"width": 800.0, "height": 600.0}


def test_s1_missing_size(tmp_path, capsys):
    rc, rep = judge_svg(tmp_path, capsys, svg("<text>a</text>", ""),
                        extra=("--page", "none"))
    s1 = [f for f in rep["findings"] if f["law"] == "S1"]
    assert s1 and "neither viewBox nor width/height" in s1[0]["message"]


def test_s1_falls_back_to_width_height(tmp_path, capsys):
    rc, rep = judge_svg(tmp_path, capsys, svg("", 'width="1200" height="630"'))
    assert "S1" not in laws(rep, "findings")


def test_s2_left_and_bottom_violations(tmp_path, capsys):
    body = ('<text x="10" y="200" font-size="40">LEFT</text>'
            '<text x="200" y="620" font-size="40">BOTTOM</text>')
    rc, rep = judge_svg(tmp_path, capsys, svg(body))
    s2 = [f for f in rep["findings"] if f["law"] == "S2"]
    assert sorted(f["detail"]["side"] for f in s2) == ["bottom", "left"]
    # 0.05 of the 630 short edge = 31.5px
    assert s2[0]["detail"]["margin"] == 31.5


def test_s2_text_geometry_model_pinned(tmp_path, capsys):
    # 10 chars * 0.56em * 100px = 560 wide; start anchor x0 = x
    body = '<text x="600" y="500" font-size="100">0123456789</text>'
    rc, rep = judge_svg(tmp_path, capsys, svg(body))
    assert "S2" not in laws(rep, "findings")     # 320..880 inside clear box
    # middle anchor centres the box on x
    rc, rep = judge_svg(tmp_path, capsys,
                        svg('<text x="200" y="500" font-size="100" '
                            'text-anchor="middle">0123456789</text>'))
    s2 = [f for f in rep["findings"] if f["law"] == "S2"]
    assert s2[0]["detail"]["side"] == "left"
    assert s2[0]["detail"]["x0"] == -80.0        # 200 - 560/2


def test_s2_end_anchor_right_edge(tmp_path, capsys):
    body = ('<text x="1190" y="300" font-size="100" '
            'text-anchor="end">0123456789</text>')
    rc, rep = judge_svg(tmp_path, capsys, svg(body))
    assert [f["detail"]["side"] for f in rep["findings"]
            if f["law"] == "S2"] == ["right"]


def test_group_transform_composes_scale_into_font_size(tmp_path, capsys):
    # translate(60,120) scale(2), text 2 chars font-size 24 ->
    # size=48, x0=60, y0=120-0.8*48=81.6, y1=120+0.25*48=132 — inside
    body = ('<g transform="translate(60,120) scale(2)">'
            '<text x="0" y="0" font-size="24">hi</text></g>')
    rc, rep = judge_svg(tmp_path, capsys, svg(body))
    assert "S2" not in laws(rep, "findings")
    assert rep["census"]["shapes_unresolved"] == 0


def test_unsupported_transform_and_missing_size_unresolved_not_guessed(
        tmp_path, capsys):
    body = ('<text x="100" y="100" font-size="40" transform="rotate(9)">r</text>'
            '<text x="100" y="100">no size</text>'
            '<text x="100" y="100" font-size="40">fine</text>')
    rc, rep = judge_svg(tmp_path, capsys, svg(body))
    assert rep["census"]["shapes_unresolved"] == 2   # rotate + no font-size
    assert "S2" not in laws(rep, "findings")


def test_multiline_text_extends_box_upward(tmp_path, capsys):
    body = ('<text x="100" y="470" font-size="40">'
            '<tspan x="100">alpha</tspan><tspan x="100">beta</tspan></text>')
    rc, rep = judge_svg(tmp_path, capsys, svg(body))
    # two lines: y0 = 470 - 32 - 48 = 390, y1 = 470 + 10 = 480 -> inside
    assert "S2" not in laws(rep, "findings")


def test_transform_chain_parser():
    assert ogb.parse_transform_chain(["translate(10,20)", "scale(2)"]) \
        == (10.0, 20.0, 2.0)
    assert ogb.parse_transform_chain(["rotate(9)"]) is None
    assert ogb.parse_transform_chain(["matrix(1 0 0 1 5 5)"]) is None
    assert ogb.parse_transform_chain([]) == (0.0, 0.0, 1.0)


def test_s3_full_bleed_exempt_other_paints_flagged(tmp_path, capsys):
    body = ('<rect x="0" y="0" width="1200" height="630" fill="#0b0e14"/>'
            '<rect x="600" y="100" width="600" height="80" fill="#e04"/>'
            '<rect x="0" y="0" width="10" height="10" fill="none"/>')
    rc, rep = judge_svg(tmp_path, capsys, svg(body))
    s3 = [a for a in rep["advisories"] if a["law"] == "S3"]
    assert len(s3) == 1 and "bleeds" in s3[0]["message"]


def test_manifest_target_missing_advisory_present_silent(tmp_path, capsys):
    src = put(tmp_path, "card.svg", svg(""))
    put(tmp_path, "card.png", "stub")
    mp = put(tmp_path, "m1.json", json.dumps(
        [{"svg": str(src), "target": str(src.parent / "card.png")},
         {"svg": str(src), "target": str(src.parent / "missing.png")}]))
    put(tmp_path, "x.html", page_html(title="t"))
    rc, rep = run(tmp_path, capsys, "--svg-manifest", str(mp))
    a0 = [a for a in rep["advisories"] if a["law"] == "A0"]
    assert len(a0) == 1 and "missing.png" in a0[0]["message"]


def test_manifest_missing_source_is_m1_finding(tmp_path, capsys):
    put(tmp_path, "x.html", page_html(title="t"))
    mp = put(tmp_path, "m.json", json.dumps([{"svg": "gone.svg"}]))
    rc, rep = run(tmp_path, capsys, "--svg-manifest", str(mp))
    m1 = [f for f in rep["findings"] if f["law"] == "M1"]
    assert len(m1) == 1 and m1[0]["message"].endswith("source is absent")


def test_manifest_labels_are_repo_relative(tmp_path, capsys):
    sub = tmp_path / "assets"
    src = put(sub, "card.svg", svg(""))
    mp = put(tmp_path, "m.json", json.dumps([{"svg": str(src)}]))
    put(tmp_path, "x.html", page_html(title="t"))
    rc, rep = run(tmp_path, capsys, "--svg-manifest", str(mp),
                  root=tmp_path)
    m1 = [f for f in rep["findings"] if f["law"] == "M1"]
    assert not m1                       # resolved under the root
    assert rep["census"]["svg_sources_judged"] == 1


# --------------------------------------------------------------------------
# 7. exit codes, input errors, modes
# --------------------------------------------------------------------------
def test_rc2_bad_root(tmp_path):
    with pytest.raises(SystemExit) as e:
        ogb.main(["--root", str(tmp_path / "nope")])
    assert e.value.code == 2


def test_rc2_head_chars_and_safe_margin(tmp_path):
    put(tmp_path, "p.html", page_html(title="t"))
    for bad in (["--head-chars", "0"], ["--safe-margin", "0.5"],
                ["--safe-margin", "-0.1"]):
        with pytest.raises(SystemExit) as e:
            ogb.main(["--root", str(tmp_path), *bad])
        assert e.value.code == 2


def test_rc2_budgets_shape(tmp_path):
    put(tmp_path, "p.html", page_html(title="t"))
    bp = put(tmp_path, "b.json", "not json{")
    with pytest.raises(SystemExit) as e:
        ogb.main(["--root", str(tmp_path), "--budgets", str(bp)])
    assert e.value.code == 2
    for row in ([{"platform": "p"}],
                [{"platform": "p", "field": "og:title", "limit": 5,
                  "unit": "furlongs"}],
                [{"platform": "p", "field": "og:title", "limit": 0,
                  "unit": "chars"}],
                [{"platform": "p", "field": "nope:field", "limit": 5,
                  "unit": "chars"}],
                [{"platform": "newp", "field": "og:title", "limit": 5,
                  "unit": "chars", "finding": True}]):
        bp.write_text(json.dumps(row), encoding="utf-8")
        with pytest.raises(SystemExit) as e:
            ogb.main(["--root", str(tmp_path), "--budgets", str(bp)])
        assert e.value.code == 2


def test_rc2_manifest_shape(tmp_path):
    put(tmp_path, "p.html", page_html(title="t"))
    mp = put(tmp_path, "m.json", json.dumps([{"target": "x"}]))
    with pytest.raises(SystemExit) as e:
        ogb.main(["--root", str(tmp_path), "--svg-manifest", str(mp)])
    assert e.value.code == 2
    mp.write_text(json.dumps({"oops": 1}), encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        ogb.main(["--root", str(tmp_path), "--svg-manifest", str(mp)])
    assert e.value.code == 2


def test_budgets_override_and_extend(tmp_path, capsys):
    title = "café " * 12 + "x" * 10      # 70 chars / 82 bytes: T1 only
    put(tmp_path, "p.html", page_html(title=title))
    rc, rep = run(tmp_path, capsys)
    assert "T1" in laws(rep, "findings")
    bp = put(tmp_path, "b.json", json.dumps(
        [{"platform": "discord", "field": "og:title", "limit": 200,
          "unit": "bytes"},                          # overrides 70
         {"platform": "bsky", "field": "og:title", "limit": 50,
          "unit": "chars", "finding": False}]))      # new advisory row
    rc, rep = run(tmp_path, capsys, "--budgets", str(bp))
    assert rc == 0                              # byte finding relaxed
    assert "T1" not in laws(rep, "findings")
    assert "T3" in laws(rep, "advisories")      # bsky row
    rows = {(b["platform"], b["unit"]) for b in rep["budgets"]}
    assert ("bsky", "chars") in rows


def test_strict_promotes_advisories(tmp_path, capsys):
    title = "a" * 30 + " " + "b" * 30          # 61 chars -> T3 advisory only
    put(tmp_path, "p.html", page_html(title=title))
    rc, rep = run(tmp_path, capsys)
    assert rc == 0 and rep["exit_code"] == 0
    rc, rep = run(tmp_path, capsys, "--strict")
    assert rc == 1 and rep["strict"] is True


def test_page_filter_scans_nothing_else(tmp_path, capsys):
    put(tmp_path, "keep.html", page_html(title="t" * 90))
    put(tmp_path, "skip.html", page_html(title="t" * 90))
    rc, rep = run(tmp_path, capsys, page="keep")
    assert rep["census"]["pages_scanned"] == 1
    assert {f["page"].endswith("keep.html") for f in rep["findings"]} == {True}


def test_census_counts_declarations_not_names(tmp_path, capsys):
    three = "".join('<meta property="og:image" content="https://e.com/i.png">'
                    for _ in range(3))
    put(tmp_path, "p.html", page_html(title="t", extra=three))
    rc, rep = run(tmp_path, capsys)
    assert rep["census"]["declared"]["og:image"] == 3


def test_matrix_records_every_surface_cell(tmp_path, capsys):
    put(tmp_path, "p.html", page_html(title="short", desc="brief."))
    rc, rep = run(tmp_path, capsys)
    assert rc == 0
    # 6 budget rows, only og:* declared (twitter:* skipped): 3 title + 3 desc
    assert rep["census"]["cells"] == len(rep["matrix"]) == 6
    assert all(not r["over"] for r in rep["matrix"])


def test_determinism_byte_identical(tmp_path, capsys):
    put(tmp_path, "p.html", page_html(title="t" * 90, desc="d" * 300))
    src = put(tmp_path, "card.svg", svg(
        '<text x="10" y="620" font-size="40">edge</text>'))
    mp = put(tmp_path, "m.json", json.dumps([{"svg": str(src)}]))
    args = ["--root", str(tmp_path), "--json", "--svg-manifest", str(mp),
            "--generated-at", "2026-12-28T00:00:00Z"]
    assert ogb.main(list(args)) == 1
    out1 = capsys.readouterr().out
    assert ogb.main(list(args)) == 1
    out2 = capsys.readouterr().out
    assert out1 == out2
    assert json.loads(out1)["schema"] == "l3-portfolio/og-card-bounds/v1"


def test_out_file_matches_stdout(tmp_path, capsys):
    put(tmp_path, "p.html", page_html(title="t" * 90))
    rc = ogb.main(["--root", str(tmp_path), "--out",
                   str(tmp_path / "rep.json"), "--json"])
    cap = capsys.readouterr()
    assert rc == 1
    assert pathlib.Path(tmp_path / "rep.json").read_text(
        encoding="utf-8").strip() == cap.out.strip()


def test_markdown_render_lists_sources_and_model(tmp_path, capsys):
    put(tmp_path, "p.html", page_html(title="t" * 90))
    rc = ogb.main(["--root", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "docs.discord.com/developers/link-previews/overview" in out
    assert "cut model is declared, not measured" in out
    assert "check_og_card_lengths.py" in out
