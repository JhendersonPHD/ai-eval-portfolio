"""W348 mm4_ci_portfolio — img/area/input[image] ALT LENGTH lint (L1-L5).

Pins ``scripts/html_img_alt_length_lint_cli.py`` (schema
``l3-portfolio/html-img-alt-length/v1``) over tiny synthetic ``tmp_path``
fixtures only. Zero writes to the live ``site/`` tree; one read-only pass.

Why this axis and not another: the four shipping alt tools
(``check_alt_text_quality.py`` Q1-Q7, ``check_alt_coverage.py``,
``check_accessibility_labels.py`` W326, ``portfolio_img_alt_quality_cli.py``
W129) all walk ``<img>`` only, all use fixed bounds, none owns a cross-page
duplicate alt or a length-distribution/speech-time census — verified by
grep over scripts/ before writing (zero ``area``/``type=.image`` alt hits).
So this module is scoped to element breadth + length distribution and never
re-implements src resolution, dimensions, or in-context link naming.

Spec/guidance basis (live-cited 2026-12-26 via search_hub):
  * WHATWG — alt is defined for img, area and input[type=image]; "" is the
    decorative sanction.
    https://html.spec.whatwg.org/multipage/embedded-content.html#alt
    https://html.spec.whatwg.org/multipage/image-maps.html#the-area-element
  * css-tricks.com/just-how-long-should-alt-text-be/ — 150-char convention;
    www.queensu.ca/digital-engagement/best-practices/image-alt-text-and-captions
    — 250-char long-description hand-off; help.siteimprove.com — 100-char.
  * pmc.ncbi.nlm.nih.gov/articles/PMC10360968/ — typical speech 140-180 wpm.

Run: python3 -m pytest tests/test_wave348_img_alt_length_lint_cli.py -q
"""
from __future__ import annotations

import json
from pathlib import Path

import importlib.util
import sys

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "html_img_alt_length_lint_cli.py"

spec = importlib.util.spec_from_file_location("altlen", SCRIPT)
altlen = importlib.util.module_from_spec(spec)
sys.modules["altlen"] = altlen
spec.loader.exec_module(altlen)


def page(tmp_path: Path, name: str, body: str) -> Path:
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('<!DOCTYPE html><html lang="en"><head><title>t</title>'
                 "</head><body>" + body + "</body></html>", encoding="utf-8")
    return p


def run(tmp_path: Path, *argv: str) -> int:
    return altlen.main(["--root", str(tmp_path), *argv])


def report(root: Path, tag: str, *argv: str) -> dict:
    """Run the CLI at the process boundary, read back the JSON it wrote."""
    out = root.parent / f"w348-{tag}.json"
    rc = altlen.main(["--root", str(root), "--json-out", str(out), *argv])
    payload = json.loads(out.read_text(encoding="utf-8"))
    payload["_rc"] = rc
    return payload


def codes(payload: dict) -> set:
    return {(f["page"], f["code"]) for f in payload["findings"]}


# ------------------------------------------------- L1 element breadth
def test_l1_covers_img_area_and_image_input(tmp_path: Path) -> None:
    """L1 fires on all THREE spec alt elements; type=text is ignored."""
    page(tmp_path, "bare.html", "<img src='a.png'>")
    page(tmp_path, "map.html",
         "<img src='m.png' alt='scatter plot of latency' usemap='#m'>"
         "<map name='#m'><area shape='rect' coords='0,0,10,10' "
         "href='/x'></map>")
    page(tmp_path, "btn.html", "<input type='image' src='go.png'>")
    page(tmp_path, "clean.html",
         "<input type='text' name='q'>"                       # no alt concept
         "<input type='image' src='go.png' alt='Send the form'>"
         "<area shape='circle' coords='5,5,5' href='/y' alt='Open the map'>"
         "<img src='ok.png' alt='Pipeline diagram'>")
    payload = report(tmp_path, "l1")
    got = codes(payload)
    assert ("bare.html", "L1") in got
    assert ("map.html", "L1") in got, "area without alt is invisible to img-only linters"
    assert ("btn.html", "L1") in got
    assert not any(p == "clean.html" for p, _ in got), \
        f"clean page must raise nothing, got {sorted(got)}"
    assert payload["_rc"] == 1
    s = payload["summary"]
    assert s["by_tag"] == {"img": 3, "area": 2, "input": 2}, s["by_tag"]
    # L1 is error severity, not rescuable by --strict-advisories toggling
    assert run(tmp_path) == 1


# ------------------------------------------------- L2/L3 length bands
def test_length_bands_boundary_semantics(tmp_path: Path) -> None:
    """==soft passes; soft+1 -> L2 advisory; ==hard -> still L2; hard+1 -> L3 error."""
    a = "x" * 150
    b = "x" * 151
    c = "x" * 250
    d = "x" * 251
    page(tmp_path, "p.html",
         f"<img src='1' alt='{a}'><img src='2' alt='{b}'>"
         f"<img src='3' alt='{c}'><img src='4' alt='{d}'>")
    payload = report(tmp_path, "bands")
    f = [(x["code"], x["detail"]) for x in payload["findings"]
         if x["page"] == "p.html"]
    assert sum(1 for x in f if x[0] == "L2") == 2, f  # 151 and 250
    assert sum(1 for x in f if x[0] == "L3") == 1, f  # 251 only
    assert payload["_rc"] == 1 and payload["summary"]["errors"] == 1
    band = payload["summary"]["band_census"]
    assert band["101-150"] == 1 and band["151-250"] == 2 and band["251-400"] == 1
    # advisory-only corpus exits 0 unless --strict-advisories
    soft = tmp_path.parent / f"{tmp_path.name}-soft"
    page(soft, "s.html", "<img src='1' alt='" + "y" * 160 + "'>")
    assert run(soft) == 0
    assert run(soft, "--strict-advisories") == 1


# ------------------------------------------------- L4 redundancy
def test_l4_role_word_anywhere_not_prefix_only(tmp_path: Path) -> None:
    """Mid-string role words fire L4; word boundaries keep photometry clean."""
    page(tmp_path, "mid.html",
         "<img src='a' alt='scatter plot showing an Image of the request "
         "pipeline'>")
    page(tmp_path, "pre.html", "<img src='b' alt='Photo of the team offsite'>")
    page(tmp_path, "false.html",
         "<img src='c' alt='photometry calibration curve for the iconography "
         "study'>")
    page(tmp_path, "good.html", "<img src='d' alt='latency vs cache size, p95'>")
    payload = report(tmp_path, "l4")
    got = codes(payload)
    assert ("mid.html", "L4") in got, "buried role word must fire (Q4 is prefix-only)"
    assert ("pre.html", "L4") in got
    assert not any(p == "false.html" for p, _ in got), \
        "photometry/iconography are not the word photo/icon"
    assert ("good.html", "L4") not in got
    l4 = [f for f in payload["findings"] if f["code"] == "L4"]
    assert all(f["severity"] == "advisory" for f in l4)
    assert all("image" in f["detail"] or "photo" in f["detail"] for f in l4)


# ------------------------------------------------- L5 cross-page + strict-empty
def test_l5_cross_page_duplicate_and_strict_empty(tmp_path: Path) -> None:
    """Same alt on two PAGES fires L5 once; same page twice is NOT this law."""
    dup = "bar chart of eval pass rates"
    page(tmp_path, "a.html", f"<img src='x' alt='{dup}'>")
    page(tmp_path, "b.html", f"<img src='y' alt='{dup}'>")
    page(tmp_path, "twice.html",
         "<img src='p' alt='one page only'><img src='q' alt='one page only'>")
    page(tmp_path, "dec.html", "<img src='d' alt=''>")
    payload = report(tmp_path, "l5")
    l5 = [f for f in payload["findings"] if f["code"] == "L5"]
    assert len(l5) == 1 and l5[0]["page"] == "a.html"
    assert "b.html" in l5[0]["detail"]
    assert not any(f["code"] == "L5" and "one page" in f["detail"]
                   for f in payload["findings"]), \
        "within-page repetition belongs to Q6, not L5"
    assert payload["_rc"] == 0  # advisory-only
    assert payload["summary"]["empty_decorative"] == 1
    # empty alt stays legal unless --strict-empty
    assert run(tmp_path, "--strict-empty") == 1
    assert ("dec.html", "L1") in {
        (f["page"], f["code"])
        for f in report(tmp_path, "l5b", "--strict-empty")["findings"]}


# ------------------------------------------------- InputLaw + determinism + render
def test_inputlaw_rc2_determinism_and_md_render(tmp_path: Path) -> None:
    """rc2 on bad ceilings/roots; byte-identical reruns; md carries the sections."""
    page(tmp_path, "p.html", "<img src='a' alt='" + "z" * 260 + "'>")
    assert altlen.main([]) == 2, "no --root"
    assert run(tmp_path.parent / "nope-not-here") == 2, "nonexistent root"
    assert run(tmp_path, "--soft-chars", "300") == 2, "soft >= hard"
    assert run(tmp_path, "--speech-wpm", "0") == 2
    out1 = tmp_path.parent / "d1.json"
    out2 = tmp_path.parent / "d2.json"
    md1 = tmp_path.parent / "d1.md"
    assert altlen.main(["--root", str(tmp_path), "--json-out", str(out1),
                        "--md-out", str(md1)]) == 1
    assert altlen.main(["--root", str(tmp_path), "--json-out", str(out2)]) == 1
    assert out1.read_bytes() == out2.read_bytes(), "runs must be deterministic"
    md = md1.read_text(encoding="utf-8")
    assert altlen.SCHEMA in md
    assert ">400" not in md.split("## Census")[0]
    assert "|251-400|1|" in md
    assert "p.html:1" in md, "longest-alt section must cite the page"
    assert "**L3** (error)" in md
    payload = json.loads(out1.read_text(encoding="utf-8"))
    assert payload["config"] == {"soft_chars": 150, "hard_chars": 250,
                                 "speech_wpm": 180, "strict_empty": False}
    assert payload["summary"]["mean_chars"] == 260.0
    # duplicate alt attribute: HTML keeps the FIRST; counter only fires on surplus
    dup = tmp_path.parent / f"{tmp_path.name}-dup"
    page(dup, "d.html", "<img src='x' alt='first alt here' alt='second alt'>")
    pl = report(dup, "dup")
    assert pl["summary"]["duplicate_alt_attribute"] == 1
    assert pl["summary"]["with_alt"] == 1
    assert pl["summary"]["mean_chars"] == 14.0, \
        "the FIRST alt attribute must win (HTML parse law), len('first alt here')"
    # XHTML self-closing <img/> routes to handle_startendtag, not starttag
    xh = tmp_path.parent / f"{tmp_path.name}-xhtml"
    page(xh, "x.html", "<img src='a.png' /><img src='b.png' alt='ok one'>")
    px = report(xh, "xhtml")
    assert px["summary"]["alt_elements"] == 2
    assert ("x.html", "L1") in {(f["page"], f["code"]) for f in px["findings"]}
