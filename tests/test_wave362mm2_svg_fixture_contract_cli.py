"""W362 mm2 — tests for svg_fixture_contract_cli (fixture reference graph ×
embedding-mode contract). Offline, tmp_path fixtures only, byte-deterministic.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
CLI = SCRIPTS / "svg_fixture_contract_cli.py"
sys.path.insert(0, str(SCRIPTS))

import svg_fixture_contract_cli as sfc  # noqa: E402


def run(*argv) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *argv],
                          capture_output=True, text=True)


def doc(root: Path, *extra) -> dict:
    r = run("--root", str(root), "--json", *extra)
    assert r.returncode in (0, 1), r.stderr
    return json.loads(r.stdout)


def lawset(d: dict):
    return sorted({f["law"] for f in d["findings"]})


def laws(d: dict, law: str):
    return [f for f in d["findings"] if f["law"] == law]


def page(tmp_path: Path, name: str, body: str) -> Path:
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"<!DOCTYPE html><html><head></head><body>{body}</body></html>",
                 encoding="utf-8")
    return p


def asset(tmp_path: Path, name: str, inner: str =
          'viewBox="0 0 64 64" role="img"', extra: str =
          '<title>T</title><desc>D</desc><rect id="r" width="8" height="8"/>'
          ) -> Path:
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" {inner}>'
                 f"{extra}</svg>", encoding="utf-8")
    return p


# ------------------------------------------------------------------ V1 missing

def test_v1_dangling_reference_is_error(tmp_path):
    page(tmp_path, "p.html", '<img src="ghost.svg" alt="x">')
    d = doc(tmp_path)
    assert lawset(d) == ["V1"]
    assert d["totals"]["errors"] == 1
    assert laws(d, "V1")[0]["detail"]["mode"] == "img"


def test_v1_strips_query_and_fragment_before_lookup(tmp_path):
    page(tmp_path, "p.html", '<use href="gone.svg#sym?v=2"/>')
    assert lawset(doc(tmp_path)) == ["V1"]


def test_v4_emits_alongside_v1_when_img_unnamed(tmp_path):
    page(tmp_path, "p.html", '<img src="gone.svg">')
    assert lawset(doc(tmp_path)) == ["V1", "V4"]


def test_resolved_reference_clears_v1(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<img src="c.svg" alt="chart">')
    assert lawset(doc(tmp_path)) == []


def test_host_relative_traversal_resolves(tmp_path):
    asset(tmp_path, "tools/c.svg")
    page(tmp_path, "site/p.html", '<img src="../tools/c.svg" alt="c">')
    assert lawset(doc(tmp_path)) == []


def test_root_relative_reference_resolves(tmp_path):
    asset(tmp_path, "tools/c.svg")
    page(tmp_path, "p.html", '<img src="/tools/c.svg" alt="c">')
    assert lawset(doc(tmp_path)) == []


# ------------------------------------------------------- V2 case-only resolve

def test_v2_case_mismatch_flagged(tmp_path):
    asset(tmp_path, "good.svg")
    page(tmp_path, "p.html", '<img src="GOOD.svg" alt="c">')
    d = doc(tmp_path)
    assert "V2" in lawset(d)
    f = laws(d, "V2")[0]
    assert f["detail"]["target"] == "GOOD.svg"
    assert f["detail"]["exists_as"].endswith("good.svg")
    assert d["census"]["case_only"] == 1


def test_exact_case_emits_no_v2(tmp_path):
    asset(tmp_path, "good.svg")
    page(tmp_path, "p.html", '<img src="good.svg" alt="c">')
    assert "V2" not in lawset(doc(tmp_path))


# --------------------------------------------------------------- V3 fragments

def test_v3_unresolved_symbol_fragment(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<use href="c.svg#nope"/>')
    f = laws(doc(tmp_path), "V3")[0]
    assert f["detail"]["fragment"] == "nope"
    assert f["severity"] == "error"


def test_v3_existing_id_passes(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<use href="c.svg#r"/>')
    assert "V3" not in lawset(doc(tmp_path))


def test_v3_view_attribute_counts_as_target(tmp_path):
    asset(tmp_path, "c.svg", extra='<view id="v" viewBox="0 0 8 8"/>'
          '<svg viewBox="0 0 4 4" id="zoom"><rect/></svg>')
    page(tmp_path, "p.html", '<use href="c.svg#v"/>')
    assert "V3" not in lawset(doc(tmp_path))


def test_v3_svgview_param_not_treated_as_id(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html",
         '<img src="c.svg#svgView(viewBox(0,0,32,32))" alt="c">')
    d = doc(tmp_path)
    assert "V3" not in lawset(d) and "V5" not in lawset(d)


# ------------------------------------------------------------------- V4 alt

def test_v4_img_without_alt_is_error(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<img src="c.svg">')
    f = laws(doc(tmp_path), "V4")[0]
    assert f["severity"] == "error"
    assert f["detail"]["src"] == "c.svg"


def test_v4_empty_alt_passes_decorative(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<img src="c.svg" alt="">')
    assert "V4" not in lawset(doc(tmp_path))


def test_v4_single_quoted_alt(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", "<img src='c.svg' alt='chart'>")
    assert lawset(doc(tmp_path)) == []


def test_v4_unquoted_alt(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<img src=c.svg alt=chart>')
    assert "V4" not in lawset(doc(tmp_path))


def test_v4_object_and_use_need_no_alt(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html",
         '<object data="c.svg"></object><use href="c.svg#r"/>')
    assert "V4" not in lawset(doc(tmp_path))


# ---------------------------------------------------------------- V5 img frag

def test_v5_bare_symbol_id_via_img(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<img src="c.svg#r" alt="c">')
    f = laws(doc(tmp_path), "V5")[0]
    assert f["severity"] == "advisory"
    assert f["detail"]["target"] == "c.svg#r"


def test_v5_only_img_mode(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<use href="c.svg#r"/>')
    assert "V5" not in lawset(doc(tmp_path))


# ----------------------------------------------------------- V6 unscalable

def test_v6_asset_without_box_pinned_300x150(tmp_path):
    asset(tmp_path, "c.svg", inner='role="img"')
    page(tmp_path, "p.html", '<img src="c.svg" alt="c">')
    f = laws(doc(tmp_path), "V6")[0]
    assert f["detail"]["default"] == "300x150"


def test_v6_host_width_satisfies_contract(tmp_path):
    asset(tmp_path, "c.svg", inner='role="img"')
    page(tmp_path, "p.html", '<img src="c.svg" alt="c" width="640">')
    assert "V6" not in lawset(doc(tmp_path))


def test_v6_asset_width_satisfies_contract(tmp_path):
    asset(tmp_path, "c.svg", inner='width="64" height="64"')
    page(tmp_path, "p.html", '<img src="c.svg" alt="c">')
    assert "V6" not in lawset(doc(tmp_path))


# --------------------------------------------------------------- V7 use title

def test_v7_external_title_needs_host_name(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<use href="c.svg#r"/>')
    f = laws(doc(tmp_path), "V7")[0]
    assert f["severity"] == "advisory"


def test_v7_titleless_asset_no_advice(tmp_path):
    asset(tmp_path, "c.svg", extra='<rect id="r"/>')
    page(tmp_path, "p.html", '<use href="c.svg#r"/>')
    assert "V7" not in lawset(doc(tmp_path))


# ------------------------------------------------------------------- V8 orphan

def test_v8_unreferenced_asset(tmp_path):
    asset(tmp_path, "loose.svg")
    d = doc(tmp_path)
    f = laws(d, "V8")[0]
    assert f["severity"] == "advisory"
    assert d["census"]["orphans"] == 1


def test_v8_cleared_once_referenced(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<img src="c.svg" alt="c">')
    assert "V8" not in lawset(doc(tmp_path))


def test_v8_css_reference_counts_as_used(tmp_path):
    asset(tmp_path, "c.svg")
    (tmp_path / "s.css").write_text(".a{background:url(c.svg)}",
                                    encoding="utf-8")
    assert "V8" not in lawset(doc(tmp_path))


# ---------------------------------------------------------------- V9 duplicates

def test_v9_identical_normalized_bytes(tmp_path):
    asset(tmp_path, "a.svg")
    asset(tmp_path, "b.svg")
    d = doc(tmp_path)
    f = laws(d, "V9")[0]
    assert sorted(Path(x).name for x in f["detail"]["files"]) == ["a.svg",
                                                                  "b.svg"]
    assert d["census"]["dup_groups"] == 1


def test_v9_whitespace_only_difference_still_dup(tmp_path):
    (tmp_path / "a.svg").write_text('<svg viewBox="0 0 1 1"><title>T</title>'
                                    '</svg>', encoding="utf-8")
    (tmp_path / "b.svg").write_text('\n<svg   viewBox="0 0 1 1">\n'
                                    '<title>T</title>\n</svg>\n',
                                    encoding="utf-8")
    assert "V9" in lawset(doc(tmp_path))


def test_v9_distinct_assets_no_group(tmp_path):
    asset(tmp_path, "a.svg", extra='<title>One</title>')
    asset(tmp_path, "b.svg", extra='<title>Two</title>')
    assert "V9" not in lawset(doc(tmp_path))


# ------------------------------------------------------------------------ V10

def test_v10_decorative_asset_in_object_boundary(tmp_path):
    asset(tmp_path, "c.svg", inner='aria-hidden="true"',
          extra='<title>T</title>')
    page(tmp_path, "p.html", '<object data="c.svg"></object>')
    f = laws(doc(tmp_path), "V10")[0]
    assert f["detail"]["mode"] == "object"
    assert f["detail"]["aria_hidden"] is True


def test_v10_role_presentation_via_embed(tmp_path):
    asset(tmp_path, "c.svg", inner='role="presentation"', extra='')
    page(tmp_path, "p.html", '<embed src="c.svg">')
    assert "V10" in lawset(doc(tmp_path))


def test_v10_not_for_img_or_css(tmp_path):
    asset(tmp_path, "c.svg", inner='aria-hidden="true"', extra='')
    page(tmp_path, "p.html", '<img src="c.svg" alt="c">')
    assert "V10" not in lawset(doc(tmp_path))


def test_v10_non_decorative_object(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<object data="c.svg"></object>')
    assert "V10" not in lawset(doc(tmp_path))


# ------------------------------------------------------------------ ref modes

def test_modes_counted_in_census(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html",
         '<img src="c.svg" alt="a"><object data="c.svg"></object>'
         '<embed src="c.svg"><iframe src="c.svg"></iframe>'
         '<link rel="icon" href="c.svg">'
         '<style>.a{background:url(c.svg)}</style>'
         '<div style="background:url(&quot;c.svg&quot;)"></div>')
    c = doc(tmp_path)["census"]
    assert c["refs_by_mode"] == {"css": 2, "embed": 1, "icon": 1, "img": 1,
                                 "iframe": 1, "object": 1}
    assert c["refs"] == 7 and c["resolved"] == 7


def test_xlink_href_on_use(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<use xlink:href="c.svg#r"/>')
    assert "V1" not in lawset(doc(tmp_path))


def test_image_href_inside_svg_host(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html",
         '<svg><image href="c.svg" width="10" height="10"/></svg>')
    assert doc(tmp_path)["census"]["refs_by_mode"] == {"image": 1}


def test_non_svg_reference_ignored(tmp_path):
    asset(tmp_path, "real.svg")
    page(tmp_path, "p.html", '<img src="photo.png" alt="p">'
         '<img src="clip.mp4" alt="v">')
    d = doc(tmp_path)
    assert lawset(d) == ["V8"] and d["census"]["refs"] == 0


def test_external_urls_out_of_scope(tmp_path):
    asset(tmp_path, "real.svg")
    page(tmp_path, "p.html",
         '<img src="https://cdn.example.com/x.svg" alt="a">'
         '<img src="//cdn.example.com/y.svg" alt="b">'
         '<img src="data:image/svg+xml,<svg/>" alt="c">')
    d = doc(tmp_path)
    assert lawset(d) == ["V8"] and d["census"]["refs"] == 0


def test_same_document_fragment_out_of_scope(tmp_path):
    asset(tmp_path, "real.svg")
    page(tmp_path, "p.html", '<use href="#local"/>')
    d = doc(tmp_path)
    assert lawset(d) == ["V8"] and d["census"]["refs"] == 0


def test_commented_reference_ignored(tmp_path):
    asset(tmp_path, "used.svg")
    asset(tmp_path, "dead.svg", extra='<title>Dead</title>')
    page(tmp_path, "p.html", '<!-- <img src="dead.svg" alt="d"> -->'
         '<img src="used.svg" alt="u">')
    d = doc(tmp_path)
    assert lawset(d) == ["V8"]
    assert laws(d, "V8")[0]["detail"]["asset"].endswith("dead.svg")


def test_multiline_tag_reference_and_line_number(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<img\n     src="c.svg"\n'
         '     alt="x">')
    d = doc(tmp_path)
    assert d["findings"] == []
    page(tmp_path, "q.html", '<img\n     src="gone.svg"\n     alt="x">')
    d = doc(tmp_path)
    f = [x for x in laws(d, "V1") if "q.html" in x["where"]][0]
    assert f["where"].split(":")[-1] == "1"


def test_css_file_url_with_quotes_and_spaces(tmp_path):
    asset(tmp_path, "c.svg")
    (tmp_path / "s.css").write_text('.a{background:url( "c.svg" )}\n'
                                    '.b{mask:url(\'c.svg\')}\n'
                                    '/* url(c.svg) */', encoding="utf-8")
    d = doc(tmp_path)
    assert d["census"]["refs_by_mode"]["css"] == 2
    assert d["census"]["stylesheets"] == 1


def test_link_only_apple_touch_icon(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<link rel="apple-touch-icon" href="c.svg">'
         '<link rel="stylesheet" href="c.svg">')
    assert doc(tmp_path)["census"]["refs_by_mode"] == {"icon": 1}


def test_case_insensitive_extension(tmp_path):
    (tmp_path / "a.SVG").write_text('<svg viewBox="0 0 1 1"><title>T</title>'
                                    '</svg>', encoding="utf-8")
    page(tmp_path, "p.html", '<img src="a.SVG" alt="a">')
    d = doc(tmp_path)
    assert "V1" not in lawset(d)
    assert d["census"]["assets"] == 1


# ------------------------------------------------------------------ --assets

def test_assets_dir_outside_root_graded(tmp_path):
    site = tmp_path / "site"
    tools = tmp_path / "tools"
    asset(tools, "c.svg")
    page(site, "p.html", '<img src="../tools/c.svg">')
    d = doc(site, "--assets", str(tools))
    assert "V4" in lawset(d)
    assert d["census"]["assets"] == 1


def test_assets_dir_missing_rc2(tmp_path):
    page(tmp_path, "p.html", "<p>x</p>")
    assert run("--root", str(tmp_path), "--assets",
               str(tmp_path / "nope")).returncode == 2


# -------------------------------------------------------------------- --root

def test_default_root_site_missing_rc2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert run().returncode == 2


def test_multiple_roots(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    asset(a, "c.svg")
    page(b, "p.html", '<img src="ghost.svg" alt="x">')
    d = doc(tmp_path, "--root", str(a), "--root", str(b))
    assert "V1" in lawset(d) and "V8" in lawset(d)


def test_root_is_single_file(tmp_path):
    page(tmp_path, "p.html", '<img src="gone.svg" alt="x">')
    d = doc(tmp_path / "p.html")
    assert lawset(d) == ["V1"]


def test_exclude_drops_page_and_asset(tmp_path):
    asset(tmp_path, "vendor/c.svg")
    page(tmp_path, "vendor/p.html", '<img src="c.svg" alt="c">')
    r = run("--root", str(tmp_path), "--exclude", "vendor", "--json")
    assert r.returncode == 2 and "vacuous" in r.stderr


def test_vacuous_run_rc2(tmp_path):
    (tmp_path / "readme.md").write_text("no svg here", encoding="utf-8")
    r = run("--root", str(tmp_path))
    assert r.returncode == 2 and "vacuous" in r.stderr


def test_zero_refs_but_assets_is_not_vacuous(tmp_path):
    asset(tmp_path, "c.svg")
    r = run("--root", str(tmp_path), "--json")
    assert r.returncode == 0 and "vacuous" not in r.stderr
    assert json.loads(r.stdout)["census"]["orphans"] == 1


def test_census_fields_shape(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<img src="c.svg" alt="c">')
    c = doc(tmp_path)["census"]
    assert set(c) == {"hosts", "stylesheets", "assets", "refs",
                      "refs_by_mode", "resolved", "case_only",
                      "fragments_checked", "assets_viewbox", "assets_title",
                      "assets_desc", "assets_role_img", "assets_decorative",
                      "orphans", "dup_groups"}
    assert c["assets_viewbox"] == 1 and c["assets_role_img"] == 1
    assert c["assets_title"] == 1 and c["assets_desc"] == 1


def test_document_inputs_and_assets(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<img src="c.svg">')
    d = doc(tmp_path)
    assert d["schema"] == sfc.SCHEMA and d["tool"] == "svg_fixture_contract_cli"
    assert any(x.endswith("c.svg") for x in d["assets"])
    assert all(x.endswith("p.html") for x in d["inputs"])


# ---------------------------------------------------------------- exit codes

def test_rc0_when_only_advisories(tmp_path):
    asset(tmp_path, "a.svg")
    asset(tmp_path, "b.svg")
    assert run("--root", str(tmp_path)).returncode == 0


def test_rc1_on_error(tmp_path):
    page(tmp_path, "p.html", '<img src="gone.svg" alt="x">')
    assert run("--root", str(tmp_path)).returncode == 1


def test_strict_advisories_rc1(tmp_path):
    asset(tmp_path, "a.svg")
    asset(tmp_path, "b.svg")
    assert run("--root", str(tmp_path), "--strict-advisories").returncode == 1


def test_rc2_bad_path(tmp_path):
    assert run("--root", str(tmp_path / "nope")).returncode == 2


# ---------------------------------------------------------------- knob guards

def test_knob_validation_rc2(tmp_path):
    for argv in (("--max-findings", "0"), ("--max-findings", "-2"),
                 ("--top", "-2")):
        r = run("--root", str(tmp_path), *argv)
        assert r.returncode == 2, argv


def test_max_findings_truncation_keeps_totals(tmp_path):
    for i in range(4):
        page(tmp_path, f"p{i}.html", f'<img src="gone{i}.svg" alt="x">')
    r = run("--root", str(tmp_path), "--json", "--max-findings", "2")
    d = json.loads(r.stdout)
    assert len(d["findings"]) == 2
    assert d["totals"]["errors"] == 4
    assert d["totals"]["truncated"] is True
    assert d["totals"]["shown"]["errors"] == 2


def test_top_minus_one_lists_every_finding(tmp_path):
    for i in range(3):
        page(tmp_path, f"p{i}.html", f'<img src="gone{i}.svg" alt="x">')
    r = run("--root", str(tmp_path), "--top", "-1")
    assert r.returncode == 1
    assert r.stdout.count("**V1**") == 3


# -------------------------------------------------------------------- boundary

def test_boundary_rc3_trio(tmp_path):
    assert run("--root", "/home/jonathon/ZWork/x").returncode == 3
    r1 = run("--root", "site192.168.1.20")
    assert r1.returncode == 3 and "LAN" in r1.stderr
    r2 = run("--root", str(tmp_path / "porn.html"))
    assert r2.returncode == 3 and "banned" in r2.stderr


def test_boundary_banned_word_in_file_text_rc3(tmp_path):
    page(tmp_path, "p.html", '<p>erotic</p>')
    r = run("--root", str(tmp_path))
    assert r.returncode == 3 and "banned" in r.stderr


def test_boundary_word_inside_comment_does_not_trip(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<!-- nude palette placeholder -->'
         '<img src="c.svg" alt="c">')
    assert run("--root", str(tmp_path)).returncode == 0


def test_boundary_lan_literal_in_page_rc3(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<p>host 10.1.2.3</p><img src="c.svg" alt="c">')
    assert run("--root", str(tmp_path)).returncode == 3


def test_boundary_assets_arg_protected(tmp_path):
    page(tmp_path, "p.html", "<p>x</p>")
    assert run("--root", str(tmp_path), "--assets",
               "/home/jonathon/ZWork/tools").returncode == 3


# ---------------------------------------------------------------- determinism

def test_determinism_byte_equal(tmp_path):
    asset(tmp_path, "c.svg")
    asset(tmp_path, "dup.svg")
    page(tmp_path, "p.html", '<img src="c.svg"><use href="c.svg#ghost"/>')
    a = run("--root", str(tmp_path), "--json").stdout
    b = run("--root", str(tmp_path), "--json").stdout
    assert a == b


def test_finding_order_lexicographic(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "a.html", '<img src="gone.svg" alt="x">')
    page(tmp_path, "b.html", '<img src="c.svg">')
    d = doc(tmp_path)
    where = [f["where"].rsplit(":", 1)[0] for f in d["findings"]]
    assert where == sorted(where, key=lambda p: (Path(p).name, p))


# ----------------------------------------------------------------- output sinks

def test_json_out_md_out_files(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<img src="c.svg">')
    jo, mo = tmp_path / "o.json", tmp_path / "o.md"
    r = run("--root", str(tmp_path), "--json-out", str(jo), "--md-out",
            str(mo))
    assert r.returncode == 1 and r.stdout == ""
    d = json.loads(jo.read_text(encoding="utf-8"))
    assert d["totals"]["errors"] == 1
    md = mo.read_text(encoding="utf-8")
    assert "# svg_fixture_contract_cli 1.0.0" in md
    assert "|V4|img_missing_alt|error|1|" in md
    assert "Sources:" in md


def test_markdown_default_stdout(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<img src="c.svg" alt="c">')
    out = run("--root", str(tmp_path)).stdout
    assert "0 errors / 0 advisories" in out


# -------------------------------------------------------------------- units

def test_split_ref_strips_query_fragment():
    assert sfc.split_ref("a.svg?v=1#sym") == ("a.svg", "sym")
    assert sfc.split_ref("a.svg#sym?v=1") == ("a.svg", "sym")
    assert sfc.split_ref("a.svg") == ("a.svg", "")


def test_is_svg_path_and_external():
    assert sfc.is_svg_path("x.Y.SVG#frag")
    assert not sfc.is_svg_path("x.png")
    assert sfc.is_external("https://a/b.svg")
    assert sfc.is_external("//a/b.svg")
    assert sfc.is_external("mailto:x")
    assert not sfc.is_external("a/b.svg")


def test_attrs_precedence_first_wins_lowercase():
    at = sfc._attrs('SRC="a.svg" src="b.svg" alt=""')
    assert at == {"src": "a.svg", "alt": ""}


def test_blanks_comments_preserves_line_positions():
    src = "l1\n<!-- two\nline comment -->\nl4"
    out = sfc.blank_comments(src)
    assert out.count("\n") == src.count("\n")
    assert "two" not in out


def test_resolve_prefers_exact_case(tmp_path):
    asset(tmp_path, "c.svg")
    hit, case_only = sfc.resolve("c.svg", tmp_path / "p.html", [tmp_path], {})
    assert hit.name == "c.svg" and case_only is False


def test_laws_table_matches_severity_strings():
    assert all(sev in ("error", "advisory") for _n, sev in sfc.LAWS.values())
    assert len(sfc.LAWS) == 14
    assert set(sfc.LAWS) == {f"V{i}" for i in range(1, 15)}


def test_v11_v14_clean_referenced_asset_silent(tmp_path):
    asset(tmp_path, "c.svg")
    page(tmp_path, "p.html", '<img src="c.svg" alt="c">')
    assert lawset(doc(tmp_path)) == []


def test_v11_missing_viewbox_on_content_ref(tmp_path):
    asset(tmp_path, "c.svg", inner='role="img"',
          extra='<title>T</title><desc>D</desc>')
    page(tmp_path, "p.html", '<object data="c.svg"></object>')
    f = laws(doc(tmp_path), "V11")[0]
    assert f["severity"] == "advisory"
    assert f["where"].endswith(":1")


def test_v12_missing_role_img(tmp_path):
    asset(tmp_path, "c.svg", inner='')
    page(tmp_path, "p.html", '<img src="c.svg" alt="c">')
    f = laws(doc(tmp_path), "V12")[0]
    assert f["detail"]["role"] == ""


def test_v13_v14_missing_title_and_desc(tmp_path):
    asset(tmp_path, "c.svg", extra="")
    page(tmp_path, "p.html", '<iframe src="c.svg"></iframe>')
    d = doc(tmp_path)
    assert lawset(d) == ["V13", "V14"]


def test_v13_empty_title_counts_missing(tmp_path):
    asset(tmp_path, "c.svg", extra='<title>  </title><desc>D</desc>')
    page(tmp_path, "p.html", '<img src="c.svg" alt="c">')
    assert "V13" in lawset(doc(tmp_path))


def test_v11_v14_exempt_for_icon_only_consumption(tmp_path):
    asset(tmp_path, "fav.svg", inner='', extra='')
    page(tmp_path, "p.html", '<link rel="icon" href="fav.svg">')
    assert lawset(doc(tmp_path)) == []


def test_v11_v14_exempt_for_css_only_consumption(tmp_path):
    asset(tmp_path, "bg.svg", inner='', extra='')
    page(tmp_path, "p.html", '<style>.a{background:url(bg.svg)}</style>')
    assert lawset(doc(tmp_path)) == []


def test_v11_v14_exempt_when_decorative_asset(tmp_path):
    asset(tmp_path, "d.svg",
          inner='viewBox="0 0 64 64" aria-hidden="true"', extra='')
    page(tmp_path, "p.html", '<img src="d.svg" alt="">')
    assert lawset(doc(tmp_path)) == []


def test_v11_v14_fire_once_per_asset_not_per_ref(tmp_path):
    asset(tmp_path, "c.svg", inner='', extra='')
    page(tmp_path, "p.html",
         '<img src="c.svg" alt="a"><object data="c.svg"></object>')
    d = doc(tmp_path)
    assert len(laws(d, "V11")) == 1 and len(laws(d, "V13")) == 1


def test_sources_cited():
    assert any("mozilla" in s for s in sfc.SOURCES)
    assert any("w3.org" in s for s in sfc.SOURCES)
