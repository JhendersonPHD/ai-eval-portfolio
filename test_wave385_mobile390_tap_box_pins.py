"""Wave 385 — static tap-target height estimator vs Playwright bounding boxes.

The static estimator in ``scripts/check_mobile_390.py`` reported declared
floors where Playwright measures content-driven boxes (sl-archwrap: a
min-height:44px scroll region wrapping a ``width:100%;min-width:760px;
height:auto`` viewBox svg renders 760*352/1000 + padding + border tall,
not 44px). Three laws pin the fix:

* content-box declared min/height ADDS padding+border (border-box already
  folds them in);
* ``border:1px solid`` shorthand expands to the four side widths, and a
  later side shorthand overrides only that side;
* a fluid/min-width svg descendant drives the wrapper box via viewBox
  aspect (W3C SVG sizing: ``height:auto`` follows the aspect ratio).
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any, Dict

import pytest

ROOT = Path(__file__).resolve().parent
SCRIPT = ROOT / "scripts" / "check_mobile_390.py"
SITE = ROOT / "site"


def _load() -> Any:
    spec = importlib.util.spec_from_file_location("cm390_pins", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["cm390_pins"] = mod
    spec.loader.exec_module(mod)
    return mod


CM = _load()


def _style(**kw: str) -> Dict[str, str]:
    return dict(kw)


def test_content_box_declared_min_height_adds_padding_and_border() -> None:
    """min-height:44 + 10/10 padding + 1/1 borders, content-box => 66.0px."""
    st = _style(**{"min-height": "44px", "padding-top": "10px",
                   "padding-bottom": "10px", "border-top-width": "1px",
                   "border-bottom-width": "1px"})
    h, src = CM.estimate_height(st, "div")
    assert h == pytest.approx(66.0)
    assert src == "declared+box"


def test_border_box_declared_min_height_is_the_whole_box() -> None:
    """box-sizing:border-box folds padding+border into min-height => 44.0px."""
    st = _style(**{"box-sizing": "border-box", "min-height": "44px",
                   "padding-top": "10px", "padding-bottom": "10px",
                   "border-top-width": "1px", "border-bottom-width": "1px"})
    h, src = CM.estimate_height(st, "div")
    assert h == pytest.approx(44.0)
    assert src == "declared"


def test_border_shorthand_expands_to_side_widths() -> None:
    decl = CM.parse_declarations(
        "border:1px solid red;border-top:2px dashed #000;")
    assert decl["border-top-width"][0] == "2px"
    assert decl["border-bottom-width"][0] == "1px"
    assert decl["border-left-width"][0] == "1px"
    assert decl["border-right-width"][0] == "1px"


def test_aspect_svg_drives_wrapper_tap_box_over_declared_floor() -> None:
    """min-height:44px scroll region wrapping a width:100%;min-width:760px
    viewBox svg: Playwright measures 760*352/1000 + 10+10 padding + 1+1
    border = 289.5px; the static estimate must follow, not the floor."""
    html = """<html><body><style>
    .fx{min-height:44px;padding:10px;border:1px solid red;overflow-x:auto}
    .fx svg{display:block;width:100%;min-width:760px;height:auto}
    </style><div class="fx" tabindex="0" role="region">
    <svg viewBox="0 0 1000 352"></svg></div></body></html>"""
    res = CM.audit_html(html, "fx.html", SITE)
    tap = [v for v in res["tap_targets"]["violations"]
           if v["rule"] == "tap_target_height"]
    assert tap == []
    assert res["tap_targets"]["min_height_px"] == pytest.approx(289.52)


def _hub_style_of() -> Dict[int, Dict[str, str]]:
    """Replicate audit_html's rule collection so pins can probe nodes."""
    html = (SITE / "oss-tools-hub.html").read_text()
    root = CM.parse_html(html)
    rules = []
    order = 0
    for n in CM._iter_nodes(root):
        if n.tag == "style":
            css = "".join(n.text_parts)
            r, order = CM.parse_css(css, CM.VIEWPORT_PX, order)
            rules.extend(r)
        elif n.tag == "link":
            rels = n.attrs.get("rel", "").lower().split()
            href = n.attrs.get("href", "").strip()
            if "stylesheet" not in rels or not href:
                continue
            try:
                css = (SITE / href.split("?")[0].split("#")[0]).read_text()
            except OSError:
                continue
            r, order = CM.parse_css(css, CM.VIEWPORT_PX, order)
            rules.extend(r)
    engine = CM.StyleEngine(rules)
    body = next(n for n in CM._iter_nodes(root) if n.tag == "body")
    return {id(n): st for n, _vis, st in CM._visible_walk(body, engine)}, root


def test_hub_archwrap_static_height_matches_aspect_law() -> None:
    """Live hub: sl-archwrap's aspect-driven content height (289.52px) is
    what the estimator now reports for the tap box, above the 44px floor."""
    style_of, root = _hub_style_of()
    node = [n for n in CM._iter_nodes(root)
            if "sl-archwrap" in (n.attrs.get("class") or "")][0]
    st = style_of[id(node)]
    assert CM._declared_is_border_box(st)  # global * rule in style.css
    asp = CM._svg_aspect_height(node, style_of, CM.VIEWPORT_PX)
    assert asp == pytest.approx(760 * 352 / 1000)
    floor_h, _src = CM.estimate_height(st, "div")
    assert floor_h == pytest.approx(44.0)
    content = asp + 10 + 10 + 1 + 1
    assert content == pytest.approx(289.52)
    assert content > floor_h


def test_hub_audit_reports_no_tap_height_violations() -> None:
    html = (SITE / "oss-tools-hub.html").read_text()
    res = CM.audit_html(html, "oss-tools-hub.html", SITE)
    tap = [v for v in res["violations"] if v["rule"] == "tap_target_height"]
    assert tap == []
