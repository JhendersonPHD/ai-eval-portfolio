"""W358 — test suite for tools/check_webfont_hints.py (webfont preload &
swap-hint auditor, schema l3-portfolio/webfont-hints/v1). 16 pins P1-P16.
Loader name: check_webfont_hints_w358 (unique basename/module discipline)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "check_webfont_hints.py"
EXAMPLE = HERE / "tools" / "check_webfont_hints_example.html"


def _load():
    spec = importlib.util.spec_from_file_location("check_webfont_hints_w358", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["check_webfont_hints_w358"] = mod
    spec.loader.exec_module(mod)
    return mod


WH = _load()

BASE = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>W358 base page</title>
<style>
@font-face {
  font-family: "Base";
  src: url("https://fonts.example.com/base.woff2") format("woff2");
  font-display: swap;
}
</style>
</head>
<body><p>base</p></body>
</html>
'''


def font_preload(href, crossorigin=None, type_=None):
    # crossorigin: None = absent, "" = bare attribute, str = valued
    s = '<link rel="preload" as="font"'
    if crossorigin is not None:
        s += " crossorigin" if crossorigin == "" else ' crossorigin="%s"' % crossorigin
    if type_:
        s += ' type="%s"' % type_
    return s + ' href="%s">\n' % href


def face(family, display=None):
    s = ('@font-face {\n  font-family: "%s";\n'
         '  src: url("https://fonts.example.com/%s.woff2") format("woff2");\n'
         % (family, family.lower()))
    if display:
        s += "  font-display: %s;\n" % display
    return s + "}\n"


def page(*links: str, faces: str = "") -> str:
    return (BASE.replace("<style>\n", "<style>\n" + faces)
                 .replace("</head>", "".join(links) + "</head>"))


def line_of(txt: str, needle: str) -> int:
    return 1 + txt[:txt.index(needle)].count("\n")


# P1 ----------------------------------------------------------------------
def test_clean_base_silent():
    r = WH.check(BASE)
    assert r["schema"] == "l3-portfolio/webfont-hints/v1"
    assert r["findings"] == []
    assert r["advisories"] == []
    assert r["census"] == {"font_preloads_seen": 0,
                           "fontface_blocks_seen": 1,
                           "fontface_display_declared": 1}
    assert r["by_law"] == {}
    assert r["by_code"] == {}


# P2 ----------------------------------------------------------------------
def test_w1_preload_without_crossorigin_fires(tmp_path):
    txt = page(font_preload("https://fonts.example.com/h.woff2"))
    r = WH.check(txt)
    assert [f["law"] for f in r["findings"]] == ["font_preload_missing_crossorigin"]
    assert "h.woff2" in r["findings"][0]["detail"]
    ln = line_of(txt, '<link rel="preload" as="font" href="https://fonts.example.com/h.woff2">')
    assert r["findings"][0]["line"] == ln
    p = tmp_path / "w1.html"
    p.write_text(txt, encoding="utf-8")
    assert WH.main([str(p), "--quiet"]) == 1


# P3 ----------------------------------------------------------------------
def test_w1_silent_with_crossorigin():
    for cv in ("", "anonymous", "use-credentials"):
        txt = page(font_preload("https://fonts.example.com/b.woff2",
                                crossorigin=cv))
        r = WH.check(txt)
        assert r["findings"] == [], cv
        assert r["census"]["font_preloads_seen"] == 1


# P4 ----------------------------------------------------------------------
def test_w1_gate_as_font_and_multi_token_rel():
    txt = page('<link rel="preload" as="style" href="https://fonts.example.com/s.css">\n')
    r = WH.check(txt)
    assert r["findings"] == []
    assert r["census"]["font_preloads_seen"] == 0
    txt2 = page('<link rel="prefetch preload" as="font" href="https://fonts.example.com/p.woff2">\n')
    r2 = WH.check(txt2)
    assert [f["law"] for f in r2["findings"]] == ["font_preload_missing_crossorigin"]


# P5 ----------------------------------------------------------------------
def test_w2_fontface_without_font_display():
    txt = page(faces=face("Heading"))
    r = WH.check(txt)
    assert [f["law"] for f in r["findings"]] == ["fontface_missing_font_display"]
    assert '"Heading"' in r["findings"][0]["detail"]
    assert r["findings"][0]["line"] == line_of(txt, "@font-face {")


# P6 ----------------------------------------------------------------------
def test_w2_silent_when_display_declared():
    txt = page(faces=face("Swap", display="swap")
               + face("Blk", display="block"))
    r = WH.check(txt)
    assert [f["law"] for f in r["findings"]] == ["fontface_display_non_swap"]
    assert r["census"]["fontface_display_declared"] == 3
    assert r["census"]["fontface_blocks_seen"] == 3


# P7 ----------------------------------------------------------------------
def test_w3_block_and_auto_fire():
    txt = page(faces=face("Blk", display="block") + face("Aut", display="auto"))
    r = WH.check(txt)
    assert [f["law"] for f in r["findings"]] == [
        "fontface_display_non_swap", "fontface_display_non_swap"]
    assert "block" in r["findings"][0]["detail"]
    assert "auto" in r["findings"][1]["detail"]


# P8 ----------------------------------------------------------------------
def test_w3_swap_family_silent():
    txt = page(faces=(face("S", display="swap") + face("O", display="optional")
                      + face("F", display="fallback")))
    r = WH.check(txt)
    assert r["findings"] == []
    assert r["census"]["fontface_blocks_seen"] == 4
    assert r["census"]["fontface_display_declared"] == 4


# P9 ----------------------------------------------------------------------
def test_a1_missing_type_rc_neutral(tmp_path):
    txt = page(font_preload("https://fonts.example.com/t.woff2",
                            crossorigin="anonymous"))
    r = WH.check(txt)
    assert r["findings"] == []
    assert [a["law"] for a in r["advisories"]] == ["font_preload_missing_type"]
    assert "t.woff2" in r["advisories"][0]["detail"]
    p = tmp_path / "a1.html"
    p.write_text(txt, encoding="utf-8")
    assert WH.main([str(p), "--quiet"]) == 0


# P10 ---------------------------------------------------------------------
def test_a1_silent_with_type():
    txt = page(font_preload("https://fonts.example.com/b.woff2",
                            crossorigin="anonymous", type_="font/woff2"))
    r = WH.check(txt)
    assert r["advisories"] == []
    assert r["findings"] == []


# P11 ---------------------------------------------------------------------
def test_census_and_sorting():
    txt = page(font_preload("https://fonts.example.com/a.woff2"),
               font_preload("https://fonts.example.com/b.woff2",
                            crossorigin="", type_="font/woff2"),
               faces=(face("NoDisp") + face("Blk2", display="block")
                      + face("Sw", display="swap")))
    r = WH.check(txt)
    assert r["census"] == {"font_preloads_seen": 2,
                           "fontface_blocks_seen": 4,
                           "fontface_display_declared": 3}
    keys = [(f["law"], f["line"]) for f in r["findings"]]
    assert keys == sorted(keys)
    assert r["by_law"] == {"font_preload_missing_crossorigin": 1,
                           "fontface_display_non_swap": 1,
                           "fontface_missing_font_display": 1}


# P12 ---------------------------------------------------------------------
def test_main_rc_paths(tmp_path):
    assert WH.main([str(tmp_path / "missing.html"), "--quiet"]) == 2
    clean = tmp_path / "clean.html"
    clean.write_text(BASE, encoding="utf-8")
    assert WH.main([str(clean), "--quiet"]) == 0
    assert WH.main([str(EXAMPLE), "--quiet"]) == 1


# P13 ---------------------------------------------------------------------
def test_md_artifact(tmp_path, monkeypatch):
    monkeypatch.setattr(WH, "REPORTS_DIR", tmp_path / "reports")
    assert WH.main([str(EXAMPLE), "--md", "--quiet"]) == 1
    md = (tmp_path / "reports" / "webfont-hints-audit.md").read_text(encoding="utf-8")
    assert md.startswith("# Webfont hints audit")
    assert "Verdict: 3 finding(s), 1 advisory(ies) - rc 1" in md
    assert "font_preload_missing_crossorigin @ L14" in md


# P14 ---------------------------------------------------------------------
def test_json_and_human_summary(capsys):
    assert WH.main([str(EXAMPLE), "--json", "--quiet"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == "l3-portfolio/webfont-hints/v1"
    assert WH.main([str(EXAMPLE)]) == 1
    summary = capsys.readouterr().out
    assert "preloads=2 font_faces=3 displays=2 findings=3 advisories=1" in summary
    assert "font_preload_missing_crossorigin" in summary


# P15 ---------------------------------------------------------------------
def test_w3_line_points_at_declaration_not_block():
    txt = page(faces=('@font-face {\n  font-family: "Late";\n'
                      '  src: url("https://fonts.example.com/late.woff2")'
                      ' format("woff2");\n'
                      '  font-display: block;\n}\n'))
    r = WH.check(txt)
    assert [f["law"] for f in r["findings"]] == ["fontface_display_non_swap"]
    assert r["findings"][0]["line"] == line_of(txt, "font-display: block;")
    assert r["findings"][0]["line"] != line_of(txt, "@font-face {")


# P16 ---------------------------------------------------------------------
def test_example_census_exact():
    r = WH.check(EXAMPLE.read_text(encoding="utf-8"))
    assert r["census"] == {"font_preloads_seen": 2,
                           "fontface_blocks_seen": 3,
                           "fontface_display_declared": 2}
    assert [(f["law"], f["line"]) for f in r["findings"]] == [
        ("font_preload_missing_crossorigin", 14),
        ("fontface_display_non_swap", 28),
        ("fontface_missing_font_display", 21),
    ]
    assert [(a["law"], a["line"]) for a in r["advisories"]] == [
        ("font_preload_missing_type", 14)]
    w1 = [f for f in r["findings"]
          if f["law"] == "font_preload_missing_crossorigin"][0]
    assert "heading.woff2" in w1["detail"]
    assert r["by_law"] == {"font_preload_missing_crossorigin": 1,
                           "fontface_missing_font_display": 1,
                           "fontface_display_non_swap": 1}
    assert r["by_code"] == {"font_preload_missing_type": 1}


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))