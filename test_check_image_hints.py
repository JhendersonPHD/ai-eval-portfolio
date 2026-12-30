"""W360 — test suite for tools/check_image_hints.py (lazy-load &
fetchpriority image auditor, schema l3-portfolio/image-hints/v1).
16 pins P1-P16. Loader name: check_image_hints_w360 (unique
basename/module discipline)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "check_image_hints.py"
EXAMPLE = HERE / "tools" / "check_image_hints_example.html"


def _load():
    spec = importlib.util.spec_from_file_location("check_image_hints_w360",
                                                  TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


IH = _load()

BASE = '''<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>t</title></head>
<body>
</body>
</html>
'''


def img(src, loading=None, decoding=None, fetchpriority=None):
    # None = attribute absent
    s = '<img src="%s"' % src
    if loading is not None:
        s += ' loading="%s"' % loading
    if decoding is not None:
        s += ' decoding="%s"' % decoding
    if fetchpriority is not None:
        s += ' fetchpriority="%s"' % fetchpriority
    return s + '>\n'


def page(*imgs: str) -> str:
    return BASE.replace("</body>", "".join(imgs) + "</body>")


def line_of(txt: str, needle: str) -> int:
    return 1 + txt[:txt.index(needle)].count("\n")


# P1 ----------------------------------------------------------------------
def test_clean_base_silent():
    txt = page(img("/hero.webp", fetchpriority="high"),
               img("/card.webp", loading="lazy", decoding="async"))
    r = IH.check(txt)
    assert r["schema"] == "l3-portfolio/image-hints/v1"
    assert r["findings"] == []
    assert r["advisories"] == []
    assert r["by_law"] == {}
    assert r["by_code"] == {}
    assert r["rc"] == 0


# P2 ----------------------------------------------------------------------
def test_i1_hero_lazy_fires(tmp_path):
    txt = page(img("/hero.webp", loading="lazy", fetchpriority="high"))
    r = IH.check(txt)
    assert [f["law"] for f in r["findings"]] == ["hero_lazy_loaded"]
    assert r["findings"][0]["line"] == line_of(txt, "<img")
    assert "lazy" in r["findings"][0]["detail"]
    p = tmp_path / "a.html"
    p.write_text(txt, encoding="utf-8")
    assert IH.main([str(p), "--quiet"]) == 1


# P3 ----------------------------------------------------------------------
def test_i1_silent_with_eager_or_absent():
    for loading in (None, "eager"):
        txt = page(img("/hero.webp", loading=loading,
                       fetchpriority="high"))
        r = IH.check(txt)
        assert r["findings"] == []
        assert r["census"]["images_seen"] == 1


# P4 ----------------------------------------------------------------------
def test_i3_hero_without_high_fires():
    for fp in (None, "low", "auto"):
        txt = page(img("/hero.webp", fetchpriority=fp))
        r = IH.check(txt)
        assert [f["law"] for f in r["findings"]] == [
            "hero_fetchpriority_missing"]
        assert "Low priority" in r["findings"][0]["detail"]


# P5 ----------------------------------------------------------------------
def test_i3_silent_only_with_high():
    txt = page(img("/hero.webp", fetchpriority="high"))
    r = IH.check(txt)
    assert r["findings"] == []
    assert r["census"]["fetchpriority_high_declared"] == 1


# P6 ----------------------------------------------------------------------
def test_i2_fold_missing_decoding_async_fires():
    txt = page(img("/hero.webp", fetchpriority="high"),
               img("/card.webp", loading="lazy"))
    r = IH.check(txt)
    assert [f["law"] for f in r["findings"]] == [
        "fold_image_missing_decoding_async"]
    assert "below the fold" in r["findings"][0]["detail"]


# P7 ----------------------------------------------------------------------
def test_i2_silent_with_async_and_hero_exempt():
    txt = page(img("/hero.webp", fetchpriority="high"),
               img("/card.webp", loading="lazy", decoding="async"))
    r = IH.check(txt)
    assert r["findings"] == []
    # hero with NO decoding attr is exempt from I2
    txt2 = page(img("/hero.webp", fetchpriority="high"))
    assert IH.check(txt2)["findings"] == []
    assert IH.check(txt2)["census"]["fold_images"] == 0


# P8 ----------------------------------------------------------------------
def test_a1_lazy_with_fetchpriority_high_rc_neutral(tmp_path):
    txt = page(img("/hero.webp", fetchpriority="high"),
               img("/card.webp", loading="lazy", decoding="async",
                   fetchpriority="high"))
    r = IH.check(txt)
    assert r["findings"] == []
    assert [a["law"] for a in r["advisories"]] == [
        "lazy_with_fetchpriority_high"]
    p = tmp_path / "a.html"
    p.write_text(txt, encoding="utf-8")
    assert IH.main([str(p), "--quiet"]) == 0


# P9 ----------------------------------------------------------------------
def test_a1_silent_when_lazy_absent():
    txt = page(img("/hero.webp", fetchpriority="high"),
               img("/card.webp", decoding="async", fetchpriority="high"))
    r = IH.check(txt)
    assert r["advisories"] == []
    assert r["by_code"] == {}


# P10 ---------------------------------------------------------------------
def test_census_exact():
    txt = page(img("/hero.webp", fetchpriority="high"),
               img("/a.webp", loading="lazy", decoding="async"),
               img("/b.webp", loading="lazy"),
               img("/c.webp", loading="lazy", fetchpriority="high"))
    r = IH.check(txt)
    assert r["census"] == {"images_seen": 4, "fold_images": 3,
                           "decoding_async_declared": 1,
                           "fetchpriority_high_declared": 2}


# P11 ---------------------------------------------------------------------
def test_by_law_aggregation():
    txt = page(img("/hero.webp", loading="lazy"),
               img("/card.webp", loading="lazy"))
    r = IH.check(txt)
    assert r["by_law"] == {"hero_lazy_loaded": 1,
                           "hero_fetchpriority_missing": 1,
                           "fold_image_missing_decoding_async": 1}
    assert r["rc"] == 1


# P12 ---------------------------------------------------------------------
def test_main_rc_paths(tmp_path):
    assert IH.main([str(tmp_path / "missing.html"), "--quiet"]) == 2
    assert IH.main([str(EXAMPLE), "--quiet"]) == 1
    p = tmp_path / "clean.html"
    p.write_text(page(img("/hero.webp", fetchpriority="high"),
                      img("/card.webp", loading="lazy",
                          decoding="async")), encoding="utf-8")
    assert IH.main([str(p), "--quiet"]) == 0


# P13 ---------------------------------------------------------------------
def test_md_artifact(tmp_path, monkeypatch):
    monkeypatch.setattr(IH, "REPORTS_DIR", tmp_path / "reports")
    assert IH.main([str(EXAMPLE), "--md", "--quiet"]) == 1
    md = (tmp_path / "reports" / "image-hints-audit.md").read_text(
        encoding="utf-8")
    js = json.loads((tmp_path / "reports" / "image-hints-audit.json").read_text(
        encoding="utf-8"))
    assert "hero_lazy_loaded @ L13" in md
    assert "images_seen=4" in md
    assert js["schema"] == "l3-portfolio/image-hints/v1"


# P14 ---------------------------------------------------------------------
def test_json_and_human_summary(capsys):
    assert IH.main([str(EXAMPLE), "--json", "--quiet"]) == 1
    out = capsys.readouterr().out
    j = json.loads(out)
    assert j["census"]["images_seen"] == 4
    assert IH.main([str(EXAMPLE)]) == 1
    summary = capsys.readouterr().out
    assert "images=4 fold=3" in summary
    assert "hero_lazy_loaded" in summary


# P15 ---------------------------------------------------------------------
def test_hero_is_first_img_only():
    txt = page(img("/hero.webp", fetchpriority="high"),
               img("/second.webp", loading="lazy", decoding="async"))
    r = IH.check(txt)
    assert r["findings"] == []
    assert r["census"] == {"images_seen": 2, "fold_images": 1,
                           "decoding_async_declared": 1,
                           "fetchpriority_high_declared": 1}


# P16 ---------------------------------------------------------------------
def test_example_census_and_findings_exact():
    r = IH.check(EXAMPLE.read_text(encoding="utf-8"))
    assert r["census"] == {"images_seen": 4, "fold_images": 3,
                           "decoding_async_declared": 2,
                           "fetchpriority_high_declared": 1}
    assert [(f["law"], f["line"]) for f in r["findings"]] == [
        ("fold_image_missing_decoding_async", 16),
        ("hero_fetchpriority_missing", 13),
        ("hero_lazy_loaded", 13),
    ]
    assert r["by_law"] == {"fold_image_missing_decoding_async": 1,
                           "hero_fetchpriority_missing": 1,
                           "hero_lazy_loaded": 1}
    assert r["by_code"] == {"lazy_with_fetchpriority_high": 1}
    assert r["rc"] == 1


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
