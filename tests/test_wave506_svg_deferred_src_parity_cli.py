"""Wave 506 — tests for ``scripts/svg_deferred_src_parity_cli.py``.

Offline only: every fixture is written under pytest ``tmp_path``; nothing is
fetched. Covers the deferred SVG source seam (``data-*-src`` + a JS
``el.src = …`` assignment feeding an ``<img>`` whose box/placeholder is
declared elsewhere), laws D1-D5 / A1-A4, CSS-box precedence (``width:auto``
retires the presentation-attribute box), the object-fit/preserveAspectRatio
outcome table, the rc matrix, the input + boundary laws, determinism, and the
live ``site/`` census.
"""
from __future__ import annotations

import importlib.util as _ilu
import itertools
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "svg_deferred_src_parity_cli.py"

_spec = _ilu.spec_from_file_location("w506_parity", SCRIPT)
mod = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(mod)

SVG_5_1 = ('<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="200"'
           ' viewBox="0 0 1000 200"><title>Reward hacking</title><rect/></svg>')
SVG_VIEWBOX_ONLY = ('<svg xmlns="http://www.w3.org/2000/svg"'
                    ' viewBox="0 0 1000 200"><title>Reward hacking</title></svg>')
PLACEHOLDER = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg'"
               " width='760' height='440'/%3E")
SWAP_JS = """var btns = document.querySelectorAll('.btn');
var lbImg = document.getElementById('lb');
btns.forEach(function (btn) {
  btn.addEventListener('click', function () {
    var src = btn.getAttribute('data-vp-src');
    var title = btn.getAttribute('data-vp-title') || 'Telemetry chart';
    lbImg.src = src; lbImg.alt = title;
  });
});"""


def run_cli(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), "--root", str(root), *args],
                          capture_output=True, text=True, timeout=300)


def site(root: Path, *, html: str, css: str = "", js: str = "",
         svg: str = SVG_5_1) -> Path:
    """One-page fixture: deferred button + lightbox target + swap script."""
    asset = root / "media" / "chart" / "wide.svg"
    asset.parent.mkdir(parents=True, exist_ok=True)
    asset.write_text(svg, encoding="utf-8")
    if css:
        (root / "style.css").write_text(css, encoding="utf-8")
    if js:
        (root / "app.js").write_text(js, encoding="utf-8")
    head = '<link rel="stylesheet" href="style.css">' if css else ""
    (root / "index.html").write_text(
        "<!doctype html><html><head><title>Probe</title>" + head +
        "</head><body>" + html +
        ('<script src="app.js"></script>' if js else "") +
        "</body></html>", encoding="utf-8")
    return root


_seq = itertools.count()


def report(root: Path, *args: str) -> dict:
    """Run the CLI over ``root``; the payload is written OUTSIDE the root."""
    out = root.parent / f"payload-{next(_seq)}.json"
    proc = run_cli(root, "--json-out", str(out), *args)
    assert out.exists(), proc.stdout + proc.stderr
    return json.loads(out.read_text(encoding="utf-8"))


def laws(rep: dict, severity: str | None = None) -> list[str]:
    return [f["law"] for f in rep["findings"]
            if severity is None or f["severity"] == severity]


def deferred(html: str, *, title: bool = True) -> str:
    t = ' data-vp-title="Reward hacking"' if title else ""
    return (f'<button class="btn" data-vp-src="media/chart/wide.svg"{t}></button>'
            + html)


# ================================================================ unit: asset math
def test_abs_px_units_and_rejects():
    assert mod.abs_px("760px") == 760.0
    assert mod.abs_px("720") == 720.0
    assert abs(mod.abs_px("720pt") - 960.0) < 1e-9        # 1pt = 1/72in @96dpi
    assert mod.abs_px("1in") == 96.0 and mod.abs_px("1pc") == 16.0
    assert mod.abs_px("auto") is None and mod.abs_px("100%") is None
    assert mod.abs_px("74vh") is None and mod.abs_px(None) is None


def test_asset_ratio_prefers_viewbox_and_tracks_intrinsic():
    a = mod.Asset("a", SVG_5_1)
    assert a.ratio == 5.0 and a.ratio_source == "viewBox" and a.intrinsic
    b = mod.Asset("b", SVG_VIEWBOX_ONLY)
    assert b.ratio == 5.0 and b.ratio_source == "viewBox" and not b.intrinsic
    c = mod.Asset("c", '<svg xmlns="http://www.w3.org/2000/svg" width="100%"'
                       ' height="40%"><title>x</title></svg>')
    assert c.ratio is None and not c.ok_ratio           # percents are not a ratio
    d = mod.Asset("d", '<svg width="720pt" height="240pt"><title>x</title></svg>')
    assert d.ratio == 3.0 and d.ratio_source == "width/height" and d.intrinsic


def test_fit_mode_table_matches_css_and_svg_semantics():
    assert mod.fit_mode("xMidYMid meet", {}) == "letterbox"
    assert mod.fit_mode("xMidYMid meet", {"object-fit": "cover"}) == "crop"
    assert mod.fit_mode("xMidYMid meet", {"object-fit": "contain"}) == "letterbox"
    assert mod.fit_mode("xMidYMid meet", {"object-fit": "scale-down"}) == "letterbox"
    assert mod.fit_mode("xMidYMid meet", {"object-fit": "none"}) == "clip"
    assert mod.fit_mode("xMidYMid meet", {"object-fit": "fill"}) == "letterbox"
    assert mod.fit_mode("none", {"object-fit": "fill"}) == "stretch"
    assert mod.fit_mode("none", {"object-fit": "cover"}) == "crop"   # fit wins
    assert mod.fit_mode("xMidYMid slice", {}) == "letterbox"


def test_waste_pct_is_symmetric_in_direction():
    assert mod.waste_pct(760 / 440, 5.0) == pytest.approx(65.4545, abs=1e-3)
    assert mod.waste_pct(5.0, 760 / 440) == pytest.approx(65.4545, abs=1e-3)
    assert mod.waste_pct(5.0, 5.0) == pytest.approx(0.0)


def test_deferred_attr_regex_shape():
    ok = ("data-src", "data-vp-src", "data-lazy-src", "data-x1-src")
    no = ("src", "data-srcset", "data-vp-title", "data-src-alt", "datasrc")
    assert all(mod.DEFERRED_ATTR_RE.match(a) for a in ok)
    assert not any(mod.DEFERRED_ATTR_RE.match(a) for a in no)


def test_parse_data_uri_svg_only_svg():
    a = mod.parse_data_uri_svg(PLACEHOLDER)
    assert a is not None and a.ratio == pytest.approx(760 / 440)
    assert mod.parse_data_uri_svg("data:image/gif;base64,R0lGOD==") is None
    assert mod.parse_data_uri_svg("media/chart/wide.svg") is None


# ================================================================ D1
def test_d1_missing_asset_is_error(tmp_path):
    root = site(tmp_path,
                html=('<button class="btn" data-vp-src="media/absent.svg"'
                      ' data-vp-title="T"></button><img id="lb" alt="">'),
                js=SWAP_JS)
    rep = report(root)
    assert "D1" in laws(rep, "error")
    assert rep["census"]["unresolved_refs"] == 1
    assert run_cli(tmp_path).returncode == 1


def test_d1_silent_when_asset_exists(tmp_path):
    rep = report(site(tmp_path, html=deferred('<img id="lb" alt="">'), js=SWAP_JS))
    assert "D1" not in laws(rep)
    assert rep["census"]["resolved_refs"] == 1


def test_root_relative_and_fragment_suffix_resolve(tmp_path):
    root = site(tmp_path,
                html=('<button class="btn" data-vp-src="/media/chart/wide.svg#plot"'
                      ' data-vp-title="T"></button>'), js=SWAP_JS)
    rep = report(root)
    assert rep["census"]["deferred_refs"] == 1
    assert rep["census"]["resolved_refs"] == 1
    assert "D1" not in laws(rep) and "D4" not in laws(rep)


def test_non_svg_deferred_source_is_out_of_scope(tmp_path):
    root = site(tmp_path,
                html='<button class="btn" data-vp-src="media/clip.mp4"></button>',
                js=SWAP_JS)
    rep = report(root)
    assert rep["census"]["deferred_refs"] == 0
    assert rep["counts"]["findings"] == 0
    assert run_cli(root).returncode == 0


# ================================================================ D2
def test_d2_fixed_css_box_mismatch(tmp_path):
    root = site(tmp_path,
                html=deferred(f'<img id="lb" src="{PLACEHOLDER}" alt="">'),
                css="#lb{width:760px;height:440px}", js=SWAP_JS)
    rep = report(root)
    d2 = [f for f in rep["findings"] if f["law"] == "D2"]
    assert len(d2) == 1
    assert "1.7273 (css width+height)" in d2[0]["detail"]
    assert "5.0000 (viewBox)" in d2[0]["detail"]
    assert "65.5%" in d2[0]["detail"]
    assert "letterboxed" in d2[0]["detail"]
    assert "D3" not in laws(rep)          # one verdict, not two
    assert rep["census"]["targets_fixed"] == 1


def test_d2_presentation_attributes_bind_when_css_silent(tmp_path):
    root = site(tmp_path,
                html=deferred('<img id="lb" src="{}" width="760" height="440"'
                              ' alt="">'.format(PLACEHOLDER)),
                css="body{color:red}", js=SWAP_JS)
    rep = report(root)
    assert "D2" in laws(rep)
    assert rep["census"]["targets_fixed"] == 1


def test_auto_css_retires_attribute_box(tmp_path):
    """The live-site case: ``width:auto`` wins over the attrs, so no letterbox
    can be claimed — but the reflow-free promise is gone too (D3)."""
    root = site(tmp_path,
                html=deferred(f'<img id="lb" src="{PLACEHOLDER}" width="760"'
                              ' height="440" alt="">'),
                css="#lb{max-width:100%;max-height:74vh;width:auto;height:auto}",
                js=SWAP_JS)
    rep = report(root)
    assert "D2" not in laws(rep)
    assert rep["census"]["targets_fixed"] == 0
    assert rep["census"]["targets_asset"] == 1
    assert "D3" in laws(rep)
    assert laws(rep, "error") == []


def test_d2_within_tolerance_is_silent(tmp_path):
    root = site(tmp_path, html=deferred('<img id="lb" alt="">'),
                css="#lb{width:1000px;height:200px}", js=SWAP_JS)
    assert "D2" not in laws(report(root, "--tol", "0.02"))


def test_d2_tolerance_knob_moves_the_verdict(tmp_path):
    html = deferred('<img id="lb" alt="">')
    css = "#lb{width:990px;height:200px}"
    assert "D2" not in laws(report(site(tmp_path / "a", html=html, css=css,
                                        js=SWAP_JS), "--tol", "0.05"))
    assert "D2" in laws(report(site(tmp_path / "b", html=html, css=css,
                                   js=SWAP_JS), "--tol", "0.0"))


def test_preserve_aspect_ratio_none_stretches(tmp_path):
    svg = SVG_5_1.replace('viewBox=', 'preserveAspectRatio="none" viewBox=')
    root = site(tmp_path, html=deferred('<img id="lb" alt="">'),
                css="#lb{width:760px;height:440px}", js=SWAP_JS, svg=svg)
    d2 = [f for f in report(root)["findings"] if f["law"] == "D2"]
    assert d2 and "stretched" in d2[0]["detail"]


@pytest.mark.parametrize("fit,word", [("cover", "cropped"),
                                      ("contain", "letterboxed"),
                                      ("none", "clipped")])
def test_object_fit_changes_the_outcome_word(tmp_path, fit, word):
    root = site(tmp_path / fit, html=deferred('<img id="lb" alt="">'),
                css=f"#lb{{width:760px;height:440px;object-fit:{fit}}}", js=SWAP_JS)
    d2 = [f for f in report(root)["findings"] if f["law"] == "D2"]
    assert d2 and word in d2[0]["detail"]


def test_aspect_ratio_css_declares_the_box(tmp_path):
    root = site(tmp_path, html=deferred('<img id="lb" alt="">'),
                css="#lb{width:600px;aspect-ratio:3/2}", js=SWAP_JS)
    d2 = [f for f in report(root)["findings"] if f["law"] == "D2"]
    assert d2 and "css aspect-ratio" in d2[0]["detail"]
    assert "1.5000" in d2[0]["detail"]


def test_parent_driven_box_is_counted_not_guessed(tmp_path):
    root = site(tmp_path, html=deferred('<img id="lb" alt="">'),
                css="#lb{width:100%;height:auto;max-height:74vh}", js=SWAP_JS)
    rep = report(root)
    assert "A2" in laws(rep) and laws(rep, "error") == []
    assert rep["census"]["targets_parent"] == 1


def test_media_and_pseudo_rules_are_skipped(tmp_path):
    root = site(tmp_path, html=deferred('<img id="lb" alt="">'),
                css="@media (min-width:700px){#lb{width:760px;height:440px}}\n"
                    "#lb:hover{width:760px;height:440px}", js=SWAP_JS)
    rep = report(root)
    assert "D2" not in laws(rep)
    assert rep["census"]["css_rules_skipped"] >= 2


def test_descendant_selector_applies(tmp_path):
    root = site(tmp_path,
                html=deferred('<div class="stage"><div><img id="lb" alt="">'
                              '</div></div>'),
                css=".stage img{width:760px;height:440px}", js=SWAP_JS)
    assert "D2" in laws(report(root))


def test_inline_style_beats_stylesheet(tmp_path):
    root = site(tmp_path,
                html=deferred('<img id="lb" alt="" style="width:1000px;'
                              'height:200px">'),
                css="#lb{width:760px;height:440px}", js=SWAP_JS)
    assert "D2" not in laws(report(root))


def test_resolve_box_precedence_in_process():
    index = mod.RuleIndex([])
    node = mod.Node("img", {"width": "760", "height": "440"}, 1, None)
    assert mod.resolve_box(node, index)[0] == "fixed"
    node.attrs["style"] = "width:auto;height:auto"
    assert mod.resolve_box(node, index)[0] == "asset"
    node.attrs["style"] = "width:80%"
    assert mod.resolve_box(node, index)[0] == "parent"
    bare = mod.Node("img", {"alt": ""}, 1, None)
    kind, ratio, source, _d = mod.resolve_box(bare, index)
    assert (kind, ratio, source) == ("none", None, "no box declared")


# ================================================================ D3
def test_d3_placeholder_promise_mismatch(tmp_path):
    root = site(tmp_path,
                html=deferred(f'<img id="lb" src="{PLACEHOLDER}" alt="">'),
                css="#lb{width:auto;height:auto}", js=SWAP_JS)
    d3 = [f for f in report(root)["findings"] if f["law"] == "D3"]
    assert len(d3) == 1 and "1.7273" in d3[0]["detail"]
    assert "reflows" in d3[0]["detail"]


def test_d3_matching_placeholder_is_silent(tmp_path):
    ph = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg'"
          " width='1000' height='200'/%3E")
    root = site(tmp_path, html=deferred(f'<img id="lb" src="{ph}" alt="">'),
                css="#lb{width:auto;height:auto}", js=SWAP_JS)
    assert "D3" not in laws(report(root))


def test_non_svg_placeholder_is_not_judged(tmp_path):
    root = site(tmp_path,
                html=deferred('<img id="lb" src="data:image/gif;base64,R0lGOD=="'
                              ' alt="">'),
                css="#lb{width:auto;height:auto}", js=SWAP_JS)
    rep = report(root)
    assert rep["census"]["placeholders_checked"] == 0
    assert "D3" not in laws(rep)


# ============================================================ D4 / D5
def test_d4_asset_states_no_ratio(tmp_path):
    root = site(tmp_path, html=deferred('<img id="lb" alt="">'),
                css="#lb{width:760px;height:440px}", js=SWAP_JS,
                svg='<svg xmlns="http://www.w3.org/2000/svg" width="100%"'
                    ' height="40%"><title>x</title></svg>')
    rep = report(root)
    assert "D4" in laws(rep, "error")
    assert "D2" not in laws(rep) and rep["census"]["targets_fixed"] == 0


def test_d5_viewbox_only_asset_in_auto_box(tmp_path):
    root = site(tmp_path, html=deferred('<img id="lb" alt="">'),
                css="#lb{width:auto;height:auto}", js=SWAP_JS,
                svg=SVG_VIEWBOX_ONLY)
    d5 = [f for f in report(root)["findings"] if f["law"] == "D5"]
    assert len(d5) == 1
    assert "300x150" in d5[0]["detail"]
    assert "2.0000" in d5[0]["detail"] and "5.0000" in d5[0]["detail"]
    assert run_cli(root).returncode == 1          # D5 is an error


def test_d5_not_fired_when_asset_has_absolute_size(tmp_path):
    root = site(tmp_path, html=deferred('<img id="lb" alt="">'),
                css="#lb{width:auto;height:auto}", js=SWAP_JS)
    assert "D5" not in laws(report(root))


def test_pt_sized_asset_counts_as_intrinsic(tmp_path):
    root = site(tmp_path, html=deferred('<img id="lb" alt="">'),
                css="#lb{width:auto;height:auto}", js=SWAP_JS,
                svg='<svg xmlns="http://www.w3.org/2000/svg" width="720pt"'
                    ' height="240pt" viewBox="0 0 1000 200"><title>x</title></svg>')
    rep = report(root)
    assert "D5" not in laws(rep) and "D2" not in laws(rep)


# ========================================================= A1 / A3 / A4
def test_a1_literal_name_fallback_on_the_seam(tmp_path):
    root = site(tmp_path, html=deferred('<img id="lb" alt="">'), js=SWAP_JS)
    a1 = [f for f in report(root)["findings"] if f["law"] == "A1"]
    assert len(a1) == 1 and "Telemetry chart" in a1[0]["detail"]
    assert a1[0]["file"].endswith("app.js")


def test_a1_ignores_fallbacks_on_unrelated_attributes(tmp_path):
    root = site(tmp_path, html='<div class="card"></div>', js=(
        "var c=document.querySelector('.card');"
        "var n=c.getAttribute('data-card-name') || 'Widget';c.title=n;"))
    assert "A1" not in laws(report(root))


def test_a3_deferred_source_no_consumer(tmp_path):
    root = site(tmp_path, html=deferred('<img id="lb" alt="">'), js="var x = 1;")
    rep = report(root)
    assert "A3" in laws(rep) and laws(rep, "error") == []
    assert rep["census"]["swap_sites"] == 0


def test_a4_computed_swap_source_in_a_svg_script(tmp_path):
    root = site(tmp_path, html=deferred('<img id="lb" alt="">'),
                js=SWAP_JS + "\nvar extra = document.getElementById('lb2');\n"
                             "extra.src = item.poster;\n")
    a4 = [f for f in report(root)["findings"] if f["law"] == "A4"]
    assert len(a4) == 1 and "item.poster" in a4[0]["detail"]


def test_video_poster_scripts_are_not_reported_as_svg_seams(tmp_path):
    root = site(tmp_path, html='<video class="v" poster="a.mp4"></video>',
                js="var v=document.querySelector('.v');"
                   "var img=document.getElementById('x');"
                   "img.src = v.getAttribute('poster');")
    rep = report(root)
    assert rep["census"]["deferred_refs"] == 0
    assert "A4" not in laws(rep) and "A1" not in laws(rep)


# ================================================================ scope edges
def test_static_src_alone_is_not_judged(tmp_path):
    """Static src= box parity belongs to W351 R2 / W173 C3, not this tool."""
    root = site(tmp_path,
                html='<img id="lb" src="media/chart/wide.svg" width="760"'
                     ' height="440" alt="">',
                css="#lb{width:760px;height:440px}")
    rep = report(root)
    assert rep["census"]["deferred_refs"] == 0 and rep["counts"]["errors"] == 0


def test_exclude_glob_skips_a_page(tmp_path):
    root = site(tmp_path,
                html=('<button class="btn" data-vp-src="media/absent.svg">'
                      '</button><img id="lb" alt="">'), js=SWAP_JS)
    rep = report(root, "--exclude", "index.html")
    assert rep["census"]["pages"] == 0 and rep["census"]["deferred_refs"] == 0
    assert run_cli(root, "--exclude", "index.html").returncode == 0


def test_target_absent_from_page_is_not_invented(tmp_path):
    root = site(tmp_path, html=deferred(""), js=SWAP_JS)
    rep = report(root)
    assert rep["census"]["deferred_refs"] == 1
    assert "D2" not in laws(rep) and "D3" not in laws(rep)


def test_two_pages_share_one_script_index(tmp_path):
    site(tmp_path, html=deferred('<img id="lb" alt="">'),
         css="#lb{width:760px;height:440px}", js=SWAP_JS)
    (tmp_path / "second.html").write_text(
        '<!doctype html><html><head><title>Two</title>'
        '<link rel="stylesheet" href="style.css"></head><body>' +
        deferred('<img id="lb" alt="">') +
        '<script src="app.js"></script></body></html>', encoding="utf-8")
    rep = report(tmp_path)
    assert rep["census"]["pages"] == 2
    assert laws(rep, "error").count("D2") == 2


# ================================================================ mechanics
def test_rc_matrix(tmp_path):
    err = site(tmp_path / "e",
               html='<button class="btn" data-vp-src="media/absent.svg"></button>',
               js=SWAP_JS)
    assert run_cli(err).returncode == 1
    adv = site(tmp_path / "a",
               html=deferred('<img id="lb" src="{}" alt="">'.format(PLACEHOLDER)),
               css="#lb{width:auto;height:auto}", js=SWAP_JS)
    assert run_cli(adv).returncode == 0          # advisories alone exit clean
    assert run_cli(adv, "--strict").returncode == 1
    clean = site(tmp_path / "c", html=deferred('<img id="lb" alt="">', title=False),
                 css="#lb{width:1000px;height:200px}",
                 js="var b=document.querySelectorAll('.btn')[0];"
                    "var i=document.getElementById('lb');"
                    "i.src=b.getAttribute('data-vp-src');")
    assert run_cli(clean).returncode == 0


def test_input_laws(tmp_path):
    root = site(tmp_path, html="<p>x</p>")
    assert run_cli(root / "nope").returncode == 2          # missing root
    assert run_cli(root, "--tol", "1.5").returncode == 2   # tol out of range
    assert run_cli(root, "--tol", "-0.1").returncode == 2
    assert run_cli(root, "--top", "-1").returncode == 2
    inside = root / "in.json"
    assert run_cli(root, "--json-out", str(inside)).returncode == 2
    assert not inside.exists()


def test_boundary_law_refuses_protected_tree():
    proc = run_cli(Path("/home/jonathon/ZWork/ops"))
    assert proc.returncode == 3
    assert "boundary" in proc.stderr.lower()


def test_boundary_law_refuses_banned_content(tmp_path):
    root = site(tmp_path, html=deferred('<img id="lb" alt="">'), js=SWAP_JS)
    (root / "dirty.js").write_text("var x = 'porn';", encoding="utf-8")
    out = root.parent / "blocked.json"
    proc = run_cli(root, "--json-out", str(out))
    assert proc.returncode == 3 and not out.exists()


def test_boundary_law_refuses_raw_lan_literal(tmp_path):
    root = site(tmp_path, html=deferred('<img id="lb" alt="">'), js=SWAP_JS)
    (root / "net.js").write_text("var h='http://192.168.66.7:8188/';",
                                 encoding="utf-8")
    assert run_cli(root).returncode == 3


def test_output_is_deterministic(tmp_path):
    root = site(tmp_path, html=deferred(f'<img id="lb" src="{PLACEHOLDER}" alt="">'),
                css="#lb{width:760px;height:440px}", js=SWAP_JS)
    a = root.parent / "d1.json"
    b = root.parent / "d2.json"
    run_cli(root, "--json-out", str(a))
    run_cli(root, "--json-out", str(b))
    assert a.read_bytes() == b.read_bytes()
    payload = json.loads(a.read_text(encoding="utf-8"))
    assert "generated_at" not in payload and "timestamp" not in payload
    keys = [(f["file"], f["line"], f["law"], f["target"])
            for f in payload["findings"]]
    assert keys == sorted(keys, key=lambda k: (k[0], k[1],
                                               mod.LAW_ORDER.index(k[2]), k[3]))


def test_json_flag_prints_payload(tmp_path):
    root = site(tmp_path, html=deferred('<img id="lb" alt="">'),
                css="#lb{width:760px;height:440px}", js=SWAP_JS)
    proc = run_cli(root, "--json")
    assert json.loads(proc.stdout)["schema"] == mod.SCHEMA


def test_markdown_report_renders(tmp_path):
    root = site(tmp_path, html=deferred('<img id="lb" alt="">'),
                css="#lb{width:760px;height:440px}", js=SWAP_JS)
    md = root.parent / "probe.md"
    assert run_cli(root, "--md-out", str(md)).returncode == 1
    text = md.read_text(encoding="utf-8")
    assert "l3-portfolio/svg-deferred-src-parity/v1" in text
    assert "| deferred_refs | 1 |" in text
    assert "Findings by law" in text and "D2 `deferred_box_letterbox`" in text


def test_top_truncates_display_but_total_keeps_count(tmp_path):
    rows = "".join('<button class="btn" data-vp-src="media/absent%d.svg">'
                   '</button>' % i for i in range(4))
    root = site(tmp_path, html=rows + '<img id="lb" alt="">', js=SWAP_JS)
    rep = report(root, "--top", "2")
    assert len(rep["findings"]) == 2 and rep["findings_total"] == 4
    assert report(root, "--top", "0")["findings_total"] == 4


def test_schema_and_law_table_are_published(tmp_path):
    rep = report(site(tmp_path, html="<p>x</p>"))
    assert rep["schema"] == "l3-portfolio/svg-deferred-src-parity/v1"
    assert rep["version"] == "1.0.0"
    assert rep["tool"] == "svg_deferred_src_parity_cli"
    assert set(rep["laws"]) == set(mod.LAW_ORDER)
    assert rep["laws"]["D2"] == {"code": "deferred_box_letterbox",
                                 "severity": "error"}
    assert rep["laws"]["D3"]["severity"] == "advisory"
    assert rep["counts"]["findings"] == 0
    assert set(rep["counts"]) == {"findings", "errors", "advisories", "by_law"}


def test_overlap_with_box_presence_tool_is_declared():
    """W113 checks box *presence*; this tool checks box *truth* at the seam."""
    text = SCRIPT.read_text(encoding="utf-8")
    assert "check_img_loading_attrs" in text
    assert "asset_reachability_closure_cli" in text and "W351" in text


# ==================================================== incumbents stay blind
INCUMBENTS = ("svg_resource_intrinsic_size_cli", "svg_chart_title_aspect_lint_cli",
              "svg_viewbox_title_host_cli", "svg_viewport_box_consistency_cli",
              "portfolio_svg_viewbox_audit_cli")


@pytest.mark.parametrize("tool", INCUMBENTS)
def test_incumbent_cannot_see_the_seam(tmp_path, tool):
    """Same fixture, same asset: the letterbox finding exists only here.

    The asset itself is clean (attrs match viewBox, title present) so the
    file-level auditors agree; what no incumbent reads is the seam — the
    fixed box applied to a 5:1 chart that arrives later.
    """
    root = site(tmp_path / tool,
                html=deferred(f'<img id="lb" src="{PLACEHOLDER}" width="760"'
                              ' height="440" alt="">'),
                css="#lb{width:760px;height:440px}", js=SWAP_JS)
    incumbent = subprocess.run(
        [sys.executable, str(REPO / "scripts" / f"{tool}.py"), "--root", str(root)],
        capture_output=True, text=True, timeout=300)
    assert incumbent.returncode == 0, (tool, incumbent.stdout[-400:])
    assert run_cli(root).returncode == 1
    assert "D2" in laws(report(root))


# ================================================================ live site
def test_live_site_census(tmp_path):
    out = tmp_path / "live.json"
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(REPO / "site"),
         "--json-out", str(out)], capture_output=True, text=True, timeout=600)
    assert proc.returncode == 0, proc.stdout[-800:] + proc.stderr[-400:]
    rep = json.loads(out.read_text(encoding="utf-8"))
    c, k = rep["census"], rep["counts"]
    assert c["deferred_refs"] == 12 and c["resolved_refs"] == 12
    assert c["unresolved_refs"] == 0                    # D1 clear
    assert c["swap_sites"] == 5 and c["svg_swap_sites"] == 12
    assert c["pages"] == 146 and c["scripts"] == 156 and c["svg_files"] == 16
    assert k["errors"] == 0 and k["advisories"] == 12
    assert k["by_law"]["D2"] == 0                       # lightbox is width:auto
    assert k["by_law"]["D3"] == 11 and k["by_law"]["A1"] == 1
