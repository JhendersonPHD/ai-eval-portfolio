"""W173 — check_image_crop_fit.py behavior pins.

Pure-behavior tests: importlib unique-spec, tmp_path fixtures only (tiny
header-encoded PNG/SVG/JPEG assets + synthetic CSS). No live-census pins.
"""
import base64
import importlib.util
import struct
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "scripts" / "check_image_crop_fit.py"


def _load():
    spec = importlib.util.spec_from_file_location("image_crop_fit_w173", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


icf = _load()
audit, audit_page, render_md, main = icf.audit, icf.audit_page, icf.render_md, icf.main
intrinsic_size, decode_ref, parse_css, compile_selector = (
    icf.intrinsic_size, icf.decode_ref, icf.parse_css, icf.compile_selector)
crop_loss, letterbox_waste, parse_ratio = icf.crop_loss, icf.letterbox_waste, icf.parse_ratio
_label = icf._label


def _png(w: int, h: int) -> bytes:
    return (b"\x89PNG\r\n\x1a\n" + b"\x00" * 8 + struct.pack(">II", w, h)
            + b"\x00" * 20)


def _svg(w: int, h: int) -> bytes:
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}"/>'.encode()


def _jpeg(w: int, h: int) -> bytes:
    return (b"\xff\xd8\xff\xc0" + struct.pack(">H", 17) + b"\x08"
            + struct.pack(">HH", h, w) + b"\x03" + b"\x00" * 12)


def _site(tmp_path: Path, body: str, name="p.html",
          css: str = "", assets=None) -> Path:
    """Write a site root; `body` is wrapped in a document that links style.css."""
    root = tmp_path / "site"
    root.mkdir(parents=True, exist_ok=True)
    if css:
        (root / "style.css").write_text(css, encoding="utf-8")
    for rel, data in (assets or {}).items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    head = '<link rel="stylesheet" href="style.css">' if css else ""
    (root / name).write_text(
        f"<html><head>{head}</head><body>{body}</body></html>", encoding="utf-8")
    return root


def _codes(data):
    return sorted(f["code"] for f in data["findings"])


def _adv_codes(data):
    return sorted(a["code"] for a in data["advisories"])


def _audit(tmp_path, body, css="", assets=None, name="p.html", **kw):
    root = _site(tmp_path, body, name=name, css=css, assets=assets)
    return audit(root, "*.html", kw.get("viewport", 1280),
                 kw.get("max_crop", 20.0), kw.get("tolerance", 0.01))


# ------------------------------------------------------------ header decoding
def test_png_header_gives_intrinsic_size():
    assert intrinsic_size(_png(1952, 1312), ".png") == (1952, 1312)


def test_jpeg_sof_marker_gives_intrinsic_size():
    assert intrinsic_size(_jpeg(800, 600), ".jpg") == (800, 600)


def test_svg_width_height_wins_over_viewbox():
    head = b'<svg width="100" height="50" viewBox="0 0 400 400"/>'
    assert intrinsic_size(head, ".svg") == (100, 50)


def test_svg_viewbox_used_when_no_dimensions():
    head = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200"/>'
    assert intrinsic_size(head, ".svg") == (400, 200)


def test_unknown_container_yields_none():
    assert intrinsic_size(b"\x00\x01\x02\x03" * 8, ".webp") is None


def test_decode_ref_missing_asset_is_reported(tmp_path):
    root = _site(tmp_path, "")
    size, reason = decode_ref("media/nope.png", root / "p.html", root)
    assert size is None and reason == "missing_asset"


def test_decode_ref_remote_is_not_judged(tmp_path):
    root = _site(tmp_path, "")
    size, reason = decode_ref("https://cdn.example/x.png", root / "p.html", root)
    assert size is None and reason == "remote"


def test_decode_ref_data_uri_base64_is_decoded(tmp_path):
    root = tmp_path / "site"
    root.mkdir()
    uri = "data:image/png;base64," + base64.b64encode(_png(64, 32)).decode()
    size, reason = decode_ref(uri, root / "p.html", root)
    assert size == (64, 32), reason


def test_decode_ref_refuses_path_outside_root(tmp_path):
    root = tmp_path / "site"
    root.mkdir()
    size, reason = decode_ref("../outside.png", root / "p.html", root)
    assert size is None and reason == "outside_root"


# ------------------------------------------------------------------ CSS model
def test_parse_css_keeps_media_queries():
    rules = parse_css("@media (max-width: 900px){.a{object-fit:cover}}")
    assert rules[0][0] and rules[0][2] == {"object-fit": "cover"}


def test_parse_css_strips_comments_and_important():
    rules = parse_css("/* c */ .a { object-fit : cover !important ; }")
    assert rules == [((), ".a", {"object-fit": "cover"})]


def test_selector_with_pseudo_class_is_dropped():
    assert compile_selector("img:hover") is None
    assert compile_selector(".card > img") is not None


def test_child_combinator_requires_immediate_parent():
    sheet = icf.StyleSheet()
    sheet.add(".card > img{object-fit:cover}")
    img = {"tag": "img", "classes": set(), "id": "", "attrs": {}, "inline": {}}
    far = {"tag": "div", "classes": {"card"}, "id": "", "attrs": {}, "inline": {}}
    assert sheet.cascade([far, {"tag": "span", "classes": set(), "id": "",
                               "attrs": {}, "inline": {}}, img], 1280) == {}
    assert sheet.cascade([far, img], 1280) == {"object-fit": "cover"}


def test_media_query_respects_viewport():
    sheet = icf.StyleSheet()
    sheet.add("@media (max-width: 600px){.a{object-fit:cover}}")
    path = [{"tag": "img", "classes": {"a"}, "id": "", "attrs": {}, "inline": {}}]
    assert sheet.cascade(path, 1280) == {}
    assert sheet.cascade(path, 400) == {"object-fit": "cover"}


def test_more_specific_rule_wins_over_broader_one():
    sheet = icf.StyleSheet()
    sheet.add("img{object-fit:cover}\n.card img{object-fit:contain}")
    path = [{"tag": "div", "classes": {"card"}, "id": "", "attrs": {}, "inline": {}},
            {"tag": "img", "classes": set(), "id": "", "attrs": {}, "inline": {}}]
    assert sheet.cascade(path, 1280) == {"object-fit": "contain"}


def test_parse_ratio_forms():
    assert parse_ratio("16/9") == 16 / 9
    assert parse_ratio("auto 16/9") == 16 / 9
    assert parse_ratio("1.5") == 1.5
    assert parse_ratio("auto") is None
    assert parse_ratio("0/5") is None


# ------------------------------------------------------------- crop and waste
def test_cover_crops_the_overflowing_axis():
    # 2:1 image in a 1:1 box scales by height, so width overflows and is cropped.
    loss, axis = crop_loss(box=1.0, iw=400, ih=200)
    assert axis == "width" and abs(loss - 0.5) < 1e-9


def test_cover_crops_height_for_tall_boxes():
    # 1:2 image in a 1:1 box scales by width, so height overflows and is cropped.
    loss, axis = crop_loss(box=1.0, iw=200, ih=400)
    assert axis == "height" and abs(loss - 0.5) < 1e-9


def test_cover_on_matching_ratio_is_lossless():
    loss, _ = crop_loss(box=2.0, iw=400, ih=200)
    assert loss == 0.0


def test_contain_waste_is_the_cover_loss_complement():
    assert abs(letterbox_waste(1.0, 400, 200) - 0.5) < 1e-9
    assert letterbox_waste(2.0, 400, 200) == 0.0


def test_label_hides_base64_payloads():
    assert _label("data:image/jpeg;base64,/9j/4AAQSkZJR" + "A" * 200) \
        == "data:image/jpeg,base64"
    assert _label("media/charts/x%20y.svg") == "media/charts/x y.svg"


# ------------------------------------------------------------- box resolution
def test_attributes_are_the_box_when_no_css_constrains(tmp_path):
    data = _audit(tmp_path, '<img src="a.png" width="400" height="200">',
                  assets={"a.png": _png(400, 200)})
    assert data["images"] == 1 and data["findings_total"] == 0
    row = data["image_rows"][0]
    assert row["box_source"] == "width_height_attributes"
    assert row["ratio_drift"] == 0.0


def test_inline_cover_style_crops_over_threshold(tmp_path):
    data = _audit(tmp_path,
                  '<img src="a.png" width="400" height="200" '
                  'style="aspect-ratio:1/1;object-fit:cover;width:100%;height:100%">',
                  assets={"a.png": _png(400, 200)})
    assert _codes(data) == ["C1"]
    assert data["findings"][0]["loss_pct"] == 50.0
    assert data["findings"][0]["axis"] == "width"
    assert data["findings"][0]["axis"] == "width"


def test_ancestor_aspect_ratio_boxes_a_filled_image(tmp_path):
    data = _audit(tmp_path,
                  '<div class="box"><img src="a.png" width="400" height="200"></div>',
                  css='.box{aspect-ratio:1/1}\n.box img{width:100%;height:100%;'
                      'object-fit:cover}',
                  assets={"a.png": _png(400, 200)})
    row = data["image_rows"][0]
    assert row["box_source"].startswith("ancestor_aspect_ratio")
    assert row["box_ratio"] == 1.0
    assert _codes(data) == ["C1"]
    assert data["findings"][0]["loss_pct"] == 50.0
    assert data["findings"][0]["axis"] == "width"


def test_cover_under_threshold_is_advisory(tmp_path):
    data = _audit(tmp_path,
                  '<div class="box"><img src="a.png" width="400" height="200"></div>',
                  css='.box{aspect-ratio:2/1}\n.box img{width:100%;height:100%;'
                      'object-fit:cover}',
                  assets={"a.png": _png(480, 200)})
    assert data["findings_total"] == 0
    assert "A2" in _adv_codes(data)
    a2 = next(a for a in data["advisories"] if a["code"] == "A2")
    assert a2["loss_pct"] == 16.67


def test_contain_over_threshold_is_finding(tmp_path):
    data = _audit(tmp_path,
                  '<div class="box"><img src="a.png" width="400" height="200"></div>',
                  css='.box{aspect-ratio:1/1}\n.box img{width:100%;height:100%;'
                      'object-fit:contain}',
                  assets={"a.png": _png(400, 200)})
    assert _codes(data) == ["C3"]
    assert data["findings"][0]["waste_pct"] == 50.0


def test_contain_under_threshold_is_advisory(tmp_path):
    data = _audit(tmp_path,
                  '<div class="box"><img src="a.png"></div>',
                  css='.box{aspect-ratio:2.1/1}\n.box img{width:100%;height:100%;'
                      'object-fit:contain}',
                  assets={"a.png": _png(400, 200)})
    assert data["findings_total"] == 0
    assert _adv_codes(data) == ["A1"]   # no attrs on the fixture image -> no A3


def test_fill_without_object_fit_is_distortion_finding(tmp_path):
    data = _audit(tmp_path,
                  '<div class="box"><img src="a.png" width="400" height="200"></div>',
                  css='.box{aspect-ratio:1/1}\n.box img{width:100%;height:100%}',
                  assets={"a.png": _png(400, 200)})
    assert _codes(data) == ["C2"]
    # 1:1 box over a 2:1 asset = 50% of the intrinsic ratio gone.
    assert data["findings"][0]["distortion_pct"] == 50.0


def test_own_aspect_ratio_on_the_image_is_the_box(tmp_path):
    data = _audit(tmp_path,
                  '<img src="a.png" width="400" height="200" style="aspect-ratio:1/1;'
                  'object-fit:cover;width:100%;height:100%">',
                  assets={"a.png": _png(400, 200)})
    assert data["image_rows"][0]["box_source"] == "css_aspect_ratio"
    assert _codes(data) == ["C1"]


def test_attrs_overridden_by_css_is_advisory(tmp_path):
    data = _audit(tmp_path, '<img src="a.png" width="400" height="200">',
                  css='img{width:100%;height:240px}', assets={"a.png": _png(400, 200)})
    assert "A3" in _adv_codes(data)


def test_no_attributes_with_auto_height_uses_intrinsic(tmp_path):
    data = _audit(tmp_path, '<img src="a.png">',
                  css='img{width:100%;height:auto}', assets={"a.png": _png(400, 200)})
    row = data["image_rows"][0]
    assert row["box_source"] == "intrinsic_auto_height"
    assert data["findings_total"] == 0 and data["advisories_total"] == 0


def test_matching_ratio_inside_tolerance_is_clean(tmp_path):
    data = _audit(tmp_path,
                  '<div class="box"><img src="a.png"></div>',
                  css='.box{aspect-ratio:2/1}\n.box img{width:100%;height:100%;'
                      'object-fit:cover}',
                  assets={"a.png": _png(404, 202)})
    assert data["findings_total"] == 0 and data["advisories_total"] == 0


def test_unresolved_fixed_box_yields_no_law(tmp_path):
    data = _audit(tmp_path, '<div><img src="a.png" width="400" height="200"></div>',
                  css='div img{width:100%;height:100%}', assets={"a.png": _png(400, 200)})
    row = data["image_rows"][0]
    assert row["box_ratio"] is None and row["box_source"] == "unresolved_fixed_box"
    assert data["findings_total"] == 0


def test_remote_image_is_skipped_not_judged(tmp_path):
    data = _audit(tmp_path, '<img src="https://cdn.example/x.png" width="4" height="2">')
    assert data["images"] == 0
    assert data["skipped_total"] == 1
    assert data["skipped"][0]["reason"] == "remote"


def test_data_uri_images_are_judged(tmp_path):
    uri = "data:image/png;base64," + base64.b64encode(_png(400, 200)).decode()
    data = _audit(tmp_path, f'<img src="{uri}" width="400" height="200">')
    assert data["images"] == 1 and data["skipped_total"] == 0
    assert data["image_rows"][0]["src"] == "data:image/png,base64"


def test_missing_asset_is_skipped_with_reason(tmp_path):
    data = _audit(tmp_path, '<img src="gone.png" width="4" height="2">')
    assert data["skipped"][0]["reason"] == "missing_asset"


def test_page_without_images_reports_zero(tmp_path):
    data = _audit(tmp_path, "<p>no images</p>")
    assert data["pages"] == 1 and data["images"] == 0
    assert data["findings_total"] == 0


def test_two_pages_aggregate_per_page(tmp_path):
    root = _site(tmp_path, '<img src="a.png" width="400" height="200">', name="one.html",
                 css=".box{aspect-ratio:1/1}\n.box img{width:100%;height:100%;"
                     "object-fit:cover}",
                 assets={"a.png": _png(400, 200)})
    (root / "two.html").write_text(
        '<html><head><link rel="stylesheet" href="style.css"></head><body>'
        '<div class="box"><img src="a.png" width="400" height="200"></div>'
        '</body></html>', encoding="utf-8")
    data = audit(root, "*.html", 1280, 20.0, 0.01)
    assert data["pages"] == 2 and data["images"] == 2
    assert data["findings_total"] == 1
    assert data["page_rows"][0]["findings"] == 0
    assert data["page_rows"][1]["findings"] == 1


def test_mobile_viewport_changes_the_box(tmp_path):
    data = _audit(tmp_path,
                  '<div class="box"><img src="a.png" width="400" height="200"></div>',
                  css='.box{aspect-ratio:2/1}\n'
                      '@media (max-width: 600px){.box{aspect-ratio:1/1}}\n'
                      '.box img{width:100%;height:100%;object-fit:cover}',
                  assets={"a.png": _png(400, 200)}, viewport=400)
    assert _codes(data) == ["C1"]
    assert data["image_rows"][0]["box_ratio"] == 1.0


def test_advisories_do_not_change_rc(tmp_path):
    data = _audit(tmp_path, '<img src="a.png" width="400" height="200">',
                  css='img{width:100%;height:240px}', assets={"a.png": _png(400, 200)})
    assert data["advisories_total"] == 1 and data["findings_total"] == 0


# ------------------------------------------------------------- CLI and render
def test_render_md_contains_laws_and_tables(tmp_path):
    data = _audit(tmp_path,
                  '<div class="box"><img src="a.png" width="400" height="200"></div>',
                  css='.box{aspect-ratio:1/1}\n.box img{width:100%;height:100%;'
                      'object-fit:cover}',
                  assets={"a.png": _png(400, 200)})
    md = render_md(data)
    assert "# Image aspect-ratio & crop audit" in md
    assert "C1" in md and "50.0% of width cropped" in md
    assert "| law | page | src | box | intrinsic | note |" in md


def test_main_returns_two_on_findings_and_writes_both_reports(tmp_path):
    root = _site(tmp_path,
                 '<div class="box"><img src="a.png" width="400" height="200"></div>',
                 css='.box{aspect-ratio:1/1}\n.box img{width:100%;height:100%;'
                     'object-fit:cover}',
                 assets={"a.png": _png(400, 200)})
    js, md = tmp_path / "o.json", tmp_path / "o.md"
    rc = main(["--root", str(root), "--quiet", "--json", str(js), "--md", str(md)])
    assert rc == 2 and js.is_file() and md.is_file()
    assert '"schema": "l3-portfolio/image-crop-fit/v1"' in js.read_text()


def test_main_returns_zero_when_clean(tmp_path):
    root = _site(tmp_path, '<img src="a.png" width="400" height="200">',
                 assets={"a.png": _png(400, 200)})
    assert main(["--root", str(root), "--quiet"]) == 0


def test_main_rejects_missing_root(tmp_path):
    assert main(["--root", str(tmp_path / "nope"), "--quiet"]) == 1
