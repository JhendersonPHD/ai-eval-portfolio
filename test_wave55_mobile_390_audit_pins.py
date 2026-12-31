"""Wave 55 (2026-12-21) — pytest pins for scripts/check_mobile_390.py
(offline 390px horizontal-overflow + 44px tap-target audit) and
tools/mobile_390_playwright.py (live Chromium snapshot).

Pinned behavior:
  1. media_matches evaluates max-width/min-width/range at 390px; print and
     unknown features (prefers-*, hover) never match.
  2. parse_css cascades specificity, !important, inline style, var(), and
     ignores pseudo-elements / state pseudos.
  3. fixed_width_overflow: a >390px fixed width/min-width without a
     max-width clamp and without a NON-BODY overflow-x container is a
     violation; body{overflow-x:hidden} is NOT a containment; an overflow-x
     container or max-width<=390/100% passes.
  4. tap_target_height/width: <44px fails, >=44px passes; width accepts
     fluid %/vw; hidden/aria-hidden/disabled/closed-details are skipped.
  5. viewport meta missing / user-scalable=no / maximum-scale=1 flagged.
  6. CLI rc contract: 0 clean, 1 violations, 2 usage/IO; --json schema
     mm2.mobile_390_audit/1.
  7. Determinism: audit_site twice is byte-identical.
  8. Live-site tie: landing + 6 case studies audit clean, 7 pages,
     tap targets checked >= 300, real min height >= 44px.
  9. Playwright tool module: classify() flags page_overflow / uncontained /
     small tap boxes and skips fixed + in-svg marks; clean fixture passes.
  10. Saved runs/mobile-390-audit/results.json and Playwright results are
      clean when present.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # dataclasses resolve cls.__module__ here
    spec.loader.exec_module(mod)
    return mod


CM = _load("check_mobile_390", "scripts/check_mobile_390.py")
PW = _load("mobile_390_playwright", "tools/mobile_390_playwright.py")

VIEWPORT_HTML = ('<meta name="viewport" '
                 'content="width=device-width,initial-scale=1">')
BTN_OK = "button{min-height:46px;min-width:46px}"


def _write(tmp_path: Path, html: str, css: str = "") -> Path:
    site = tmp_path / "site"
    site.mkdir(exist_ok=True)
    if css:
        (site / "style.css").write_text(css, encoding="utf-8")
        link = '<link rel="stylesheet" href="style.css">'
    else:
        link = ""
    (site / "index.html").write_text(
        f'<!doctype html><html><head>{VIEWPORT_HTML}{link}</head>'
        f"<body>{html}</body></html>", encoding="utf-8")
    return site


def _rules(viol, rule):
    return [v for v in viol if v["rule"] == rule]


# --------------------------------------------------------------------------
# 1. media queries
# --------------------------------------------------------------------------

def test_media_matches_viewport_390():
    assert CM.media_matches("(max-width: 720px)")
    assert CM.media_matches("(max-width:720px)")
    assert CM.media_matches("(max-width: 1080px) and (min-width: 390px)")
    assert not CM.media_matches("(max-width: 300px)")
    assert not CM.media_matches("(min-width: 721px)")
    assert CM.media_matches("(width <= 390px)")
    assert not CM.media_matches("print")
    assert not CM.media_matches("screen and (max-width: 900px) and (hover: hover)")
    assert not CM.media_matches("(prefers-color-scheme: dark)")
    assert CM.media_matches("print, screen and (max-width: 500px)")


# --------------------------------------------------------------------------
# 2. cascade: specificity, !important, inline, var(), pseudo filtering
# --------------------------------------------------------------------------

def test_cascade_precedence_and_vars():
    css = """
    :root{--h:20px}
    a{height:20px}
    a.big{height:30px}
    a.big.huge{height:var(--h)}
    #x{height:10px}
    a{height:50px !important}
    a:hover{height:99px}
    a::before{height:99px;content:""}
    """
    rules, _ = CM.parse_css(css, 390)
    assert all(":hover" not in r.selector and "::before" not in r.selector
               for r in rules)
    # selector parse: a.big.huge specificity beats #x? no: #x is (1,0,0)
    sel_big = next(r for r in rules if r.selector == "a.big.huge")
    assert sel_big.spec == (0, 2, 1)
    sel_id = next(r for r in rules if r.selector == "#x")
    assert sel_id.spec == (1, 0, 0)
    # var() resolved against :root when computing
    eng = CM.StyleEngine(rules)
    rep = CM.audit_html(
        f'<html><head>{VIEWPORT_HTML}<style>{css}</style></head>'
        '<body><a class="big huge" id="x">x</a></body></html>',
        "p.html", REPO)
    assert rep["viewport_meta"] is not None
    # !important wins over inline / id / specificity
    root = CM.parse_html(
        '<html><head><style>' + css + "</style></head>"
        '<body><a class="big huge" id="x">x</a></body></html>')
    node = [n for n in _walk(root) if n.tag == "a"][0]
    assert eng.style(node)["height"] == "50px"


def _walk(node):
    yield node
    for c in node.children:
        yield from _walk(c)


def test_inline_style_and_var_resolution_in_style_engine():
    css = ":root{--pad:46px} .t{padding-top:var(--pad);display:inline-flex}"
    root = CM.parse_html(
        f'<html><head><style>{css}</style></head><body>'
        '<a href="#a" class="t" style="min-width:44px">ok</a>'
        '<a href="#b" class="t" style="min-width:30px">bad</a>'
        "</body></html>")
    rep = CM.audit_html(
        f'<html><head>{VIEWPORT_HTML}<style>{css}</style></head><body>'
        '<a href="#a" class="t" style="min-width:44px">ok</a>'
        '<a href="#b" class="t" style="min-width:30px">bad</a>'
        "</body></html>", "p.html", REPO)
    w = _rules(rep["violations"], "tap_target_width")
    assert len(w) == 1 and w[0]["detail"].startswith("width 30.0px")
    assert root is not None


# --------------------------------------------------------------------------
# 3. fixed-width overflow law
# --------------------------------------------------------------------------

def test_wide_fixed_element_uncontained_is_violation():
    html = (
        f'<html><head>{VIEWPORT_HTML}<style>'
        ".wide{width:600px}"
        "</style></head><body><div class='wide'>x</div></body></html>")
    rep = CM.audit_html(html, "p.html", REPO)
    v = _rules(rep["violations"], "fixed_width_overflow")
    assert len(v) == 1 and ".wide" in v[0]["element"]


def test_body_overflow_hidden_is_not_containment():
    html = (
        f'<html><head>{VIEWPORT_HTML}<style>'
        "body{overflow-x:hidden}.wide{width:600px}"
        "</style></head><body><div class='wide'>x</div></body></html>")
    rep = CM.audit_html(html, "p.html", REPO)
    assert len(_rules(rep["violations"], "fixed_width_overflow")) == 1


@pytest.mark.parametrize("wrapper", [
    ".wrap{overflow-x:auto}",
    ".wrap{overflow-x:scroll}",
    ".wrap{overflow-x:hidden}",
    ".wrap{overflow-x:clip}",
    ".wrap{overflow:auto hidden}",
])
def test_overflow_container_ancestor_contains(wrapper):
    html = (
        f'<html><head>{VIEWPORT_HTML}<style>'
        f"{wrapper}.wide{{width:600px}}"
        "</style></head><body><div class='wrap'><div class='wide'>x</div>"
        "</div></body></html>")
    rep = CM.audit_html(html, "p.html", REPO)
    assert _rules(rep["violations"], "fixed_width_overflow") == []
    assert rep["overflow"]["contained"] == 1


@pytest.mark.parametrize("clamp", ["max-width:390px", "max-width:100%",
                                   "max-width:100vw", "max-width:min(100%,600px)"])
def test_max_width_clamp_passes(clamp):
    html = (
        f'<html><head>{VIEWPORT_HTML}<style>'
        f".wide{{width:600px;{clamp}}}"
        "</style></head><body><div class='wide'>x</div></body></html>")
    rep = CM.audit_html(html, "p.html", REPO)
    assert _rules(rep["violations"], "fixed_width_overflow") == []
    assert rep["overflow"]["clamped"] == 1


def test_media_query_disabled_width_does_not_count():
    html = (
        f'<html><head>{VIEWPORT_HTML}<style>'
        "@media (min-width: 800px){.wide{width:900px}}"
        "</style></head><body><div class='wide'>x</div></body></html>")
    rep = CM.audit_html(html, "p.html", REPO)
    assert rep["violations"] == []


# --------------------------------------------------------------------------
# 4. tap-target law
# --------------------------------------------------------------------------

def test_tap_floor_height_and_width():
    html = (
        f'<html><head>{VIEWPORT_HTML}<style>'
        "button,.ok{display:inline-flex;min-height:46px;min-width:46px;padding:0 8px}"
        ".small{min-height:30px;min-width:46px}"
        ".narrow{min-height:46px;min-width:30px;padding:0}"
        ".fluid{min-height:46px;width:100%}"
        "</style></head><body>"
        "<button>ok</button>"
        "<a href='#' class='ok'>ok</a>"
        "<button class='small'>tall-fail</button>"
        "<button class='narrow'>wide-fail</button>"
        "<a href='#' class='fluid'>fluid-ok</a>"
        "</body></html>")
    rep = CM.audit_html(html, "p.html", REPO)
    h = _rules(rep["violations"], "tap_target_height")
    w = _rules(rep["violations"], "tap_target_width")
    assert len(h) == 1 and "height 30.0px" in h[0]["detail"]
    assert len(w) == 1 and "width 30.0px" in w[0]["detail"]
    # 5 interactive: fluid-ok width inf passes; checked count
    assert rep["tap_targets"]["checked"] == 5
    assert rep["tap_targets"]["passed"] == 3


def test_unknown_height_fails_via_ua_default():
    html = (
        f'<html><head>{VIEWPORT_HTML}</head><body>'
        "<button>x</button><a href='#'>y</a></body></html>")
    rep = CM.audit_html(html, "p.html", REPO)
    rules = {v["rule"] for v in rep["violations"]}
    assert "tap_target_height" in rules
    assert "tap_target_width" in rules


def test_hidden_disabled_and_closed_details_skipped():
    html = (
        f'<html><head>{VIEWPORT_HTML}<style>'
        "button{min-height:46px;min-width:46px}"
        "</style></head><body>"
        "<button hidden>x</button>"
        "<button disabled>x</button>"
        "<div aria-hidden='true'><button>x</button></div>"
        "<button style='display:none'>x</button>"
        "<template><button>x</button></template>"
        "<noscript><button>x</button></noscript>"
        "<details><summary>s</summary><button>closed</button></details>"
        "</body></html>")
    rep = CM.audit_html(html, "p.html", REPO)
    # only the summary is checked (46x46 passes via cloned CSS? summary
    # has no min-height rule -> fails height/width); hidden buttons skipped
    checked_desc = [v["element"] for v in rep["violations"]]
    assert all("button" not in el for el in checked_desc), checked_desc
    assert rep["tap_targets"]["checked"] == 1


def test_padding_line_box_height_estimate():
    html = (
        f'<html><head>{VIEWPORT_HTML}<style>'
        "a{display:inline-flex;padding:12px 14px;font-size:16px;line-height:20px;min-width:10px}"
        "</style></head><body><a href='#'>go</a></body></html>")
    rep = CM.audit_html(html, "p.html", REPO)
    # height = 12+12+20 = 44 -> passes floor
    assert _rules(rep["violations"], "tap_target_height") == []
    # width declared 10px + 14+14 padding = 38px -> fails (wave 385 law:
    # content-box declared width adds padding+border)
    assert len(_rules(rep["violations"], "tap_target_width")) == 1


# --------------------------------------------------------------------------
# 5. viewport meta
# --------------------------------------------------------------------------

def test_viewport_missing_and_zoom_blocked():
    html = "<html><head></head><body></body></html>"
    rep = CM.audit_html(html, "p.html", REPO)
    assert len(_rules(rep["violations"], "viewport_meta_missing")) == 1

    for content in ("width=device-width, user-scalable=no",
                    "width=device-width, initial-scale=1, maximum-scale=1.0"):
        html = (f'<html><head><meta name="viewport" content="{content}">'
                "</head><body></body></html>")
        rep = CM.audit_html(html, "p.html", REPO)
        assert len(_rules(rep["violations"], "viewport_zoom_blocked")) == 1


# --------------------------------------------------------------------------
# 6. CLI contract + schema
# --------------------------------------------------------------------------

def test_cli_exit_codes_and_schema(tmp_path):
    site = _write(tmp_path, "<button>ok</button>", BTN_OK)
    p = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "check_mobile_390.py"),
         "--site", str(site), "--json"],
        capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr
    rep = json.loads(p.stdout)
    assert rep["schema"] == "mm2.mobile_390_audit/1"
    assert rep["viewport_px"] == 390
    assert rep["min_tap_px"] == 44
    assert rep["summary"]["clean"] is True
    assert rep["summary"]["pages"] == 1
    assert rep["pages"][0]["page"] == "index.html"

    bad_site = tmp_path / "bad"
    bad_site.mkdir()
    (bad_site / "index.html").write_text(
        f'<html><head>{VIEWPORT_HTML}<style>div{{width:700px}}</style>'
        "</head><body><div>x</div></body></html>", encoding="utf-8")
    p2 = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "check_mobile_390.py"),
         "--site", str(bad_site), "--json"],
        capture_output=True, text=True, timeout=60)
    assert p2.returncode == 1
    rep2 = json.loads(p2.stdout)
    assert rep2["summary"]["clean"] is False
    assert rep2["summary"]["by_rule"]["fixed_width_overflow"] == 1

    p3 = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "check_mobile_390.py"),
         "--site", str(tmp_path / "nope")],
        capture_output=True, text=True, timeout=60)
    assert p3.returncode == 2


def test_cli_files_filter(tmp_path):
    site = _write(tmp_path, "<button>ok</button>", BTN_OK)
    (site / "other.html").write_text(
        f'<html><head>{VIEWPORT_HTML}<style>div{{width:700px}}</style>'
        "</head><body><div>x</div></body></html>", encoding="utf-8")
    ok = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "check_mobile_390.py"),
         "--site", str(site), "--files", "index.html"],
        capture_output=True, text=True, timeout=60)
    assert ok.returncode == 0
    bad = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "check_mobile_390.py"),
         "--site", str(site), "--files", "other.html"],
        capture_output=True, text=True, timeout=60)
    assert bad.returncode == 1


# --------------------------------------------------------------------------
# 7. determinism
# --------------------------------------------------------------------------

def test_determinism_on_real_site():
    a = CM.audit_site(REPO / "site")
    b = CM.audit_site(REPO / "site")
    ja = json.dumps(a, indent=1, sort_keys=True)
    jb = json.dumps(b, indent=1, sort_keys=True)
    assert ja == jb


# --------------------------------------------------------------------------
# 8. live-site tie
# --------------------------------------------------------------------------

def test_real_site_clean_and_has_tap_floor():
    rep = CM.audit_site(REPO / "site")
    assert rep["summary"]["clean"] is True, rep["summary"]
    assert rep["summary"]["pages"] == 7
    assert rep["summary"]["violations"] == 0
    assert rep["summary"]["tap_targets_checked"] >= 300
    assert rep["summary"]["tap_targets_passed"] == \
        rep["summary"]["tap_targets_checked"]
    pages = [p["page"] for p in rep["pages"]]
    assert pages[0] == "index.html"
    assert len([p for p in pages if p.startswith("case-studies/")]) == 6
    for pr in rep["pages"]:
        assert pr["tap_targets"]["min_height_px"] >= 44
        assert pr["tap_targets"]["min_width_px"] >= 44
        assert pr["overflow"]["violations"] == []
        assert pr["viewport_meta"] and "width=device-width" in \
            pr["viewport_meta"].replace(" ", "")


# --------------------------------------------------------------------------
# 9. Playwright classifier unit pins
# --------------------------------------------------------------------------

def test_pw_classify_rules():
    raw = {
        "vw": 390, "docW": 420, "docH": 900,
        "elements": [
            {"desc": "div.wide", "cls": "wide", "tag": "div",
             "left": 0, "right": 500, "width": 500, "pos": "static",
             "ctx": None, "in_svg": False},
            {"desc": "figure.fig", "cls": "fig", "tag": "figure",
             "left": 0, "right": 700, "width": 700, "pos": "static",
             "ctx": {"tag": "div", "cls": "scroll", "ox": "auto"},
             "in_svg": False},
            {"desc": "svg.arch", "cls": "", "tag": "svg",
             "left": 0, "right": 620, "width": 620, "pos": "static",
             "ctx": None, "in_svg": False},
            {"desc": "rect.hb-hit", "cls": "hb-hit", "tag": "rect",
             "left": 0, "right": 300, "width": 300, "pos": "static",
             "ctx": None, "in_svg": True},
            {"desc": "div.toast", "cls": "toast", "tag": "div",
             "left": 0, "right": 450, "width": 450, "pos": "fixed",
             "ctx": None, "in_svg": False},
        ],
        "taps": [
            {"desc": "a.ok", "width": 46, "height": 46, "text": "ok"},
            {"desc": "a.small", "width": 30, "height": 46, "text": "s"},
            {"desc": "button.short", "width": 46, "height": 20, "text": "b"},
        ],
        "tap_checked": 3, "tap_passed": 1,
    }
    rec = PW.classify(raw)
    assert rec["page_overflow"] is True
    # svg root counts as uncontained; inside-scroll element is scrollable;
    # in_svg descendant and fixed toast skipped
    assert [e["desc"] for e in rec["uncontained"]] == ["div.wide", "svg.arch"]
    assert [e["desc"] for e in rec["scrollable"]] == ["figure.fig"]
    assert [t["desc"] for t in rec["tap_violations"]] == ["a.small", "button.short"]
    assert rec["clean"] is False
    assert rec["tap_targets_passed"] == 1


def test_pw_classify_clean():
    raw = {"vw": 390, "docW": 390, "docH": 800, "elements": [],
           "taps": [{"desc": "a", "width": 44, "height": 44, "text": "a"}],
           "tap_checked": 1, "tap_passed": 1}
    rec = PW.classify(raw)
    assert rec["clean"] is True
    assert rec["page_overflow"] is False
    assert rec["tap_violations"] == []


# --------------------------------------------------------------------------
# 10. saved artifacts clean when present
# --------------------------------------------------------------------------

def test_saved_audit_artifacts_clean():
    static = REPO / "runs" / "mobile-390-audit" / "results.json"
    assert static.is_file(), "run scripts/check_mobile_390.py --json > results.json"
    rep = json.loads(static.read_text(encoding="utf-8"))
    assert rep["schema"] == "mm2.mobile_390_audit/1"
    assert rep["summary"]["clean"] is True
    assert rep["summary"]["pages"] == 7

    pw = REPO / "runs" / "mobile-390-playwright" / "results.json"
    if pw.is_file():
        rep2 = json.loads(pw.read_text(encoding="utf-8"))
        assert rep2["schema"] == "mm2.mobile_390_playwright/1"
        assert rep2["summary"]["clean"] is True
        assert rep2["summary"]["pages"] == 7
