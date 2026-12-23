"""Wave 60 — viewport contact-sheet HTML CLI: law + mutant pins.

The CLI reads a synthetic desktop/tablet/mobile screenshot manifest and
renders ONE single-file, zero-CDN, zero-JS HTML review sheet: one section
per entry (FIRST-APPEARANCE order), three figures per entry in the FIXED
desktop -> tablet -> mobile column order, images referenced from the
manifest or synthesised as deterministic flat-colour placeholder PNGs
(stdlib zlib writer), responsive via one media query (3-up >= 900px,
1-column below), WCAG-judged text palette.

These pins fence: the column-order law, the entry-order law, the alt law,
the placeholder law (PNG magic + IHDR == declared size + byte determinism),
the src pass-through law, the violation kinds (bad record/id/label/
viewports/viewport/dimensions/src, duplicate FIRST-wins, no-valid-viewports
drop), the rc law (0 clean / 2 violations / 1 IO-CLI), the responsive law
(meta viewport + exactly one @media collapsing to one column), the
zero-external law, the self-contrast law (sheet palette >= 4.5:1), the
escaping law, the 4096px encode cap, and the committed example dogfood.

Offline and deterministic: stdlib only, no network, no browser, tiny fixtures.
"""

from __future__ import annotations

import importlib.util
import json
import re
from html.parser import HTMLParser
from pathlib import Path

_REPO = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "viewport_contact_sheet_pins_mod",
    _REPO / "tools" / "viewport_contact_sheet_html.py")
assert _SPEC is not None and _SPEC.loader is not None
MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(MOD)

EXAMPLE = _REPO / "tools" / "viewport_contact_sheet_example.json"


class _Collector(HTMLParser):
    """Collect (tag, attrs) in document order + the <style> text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[tuple[str, dict]] = []
        self.style = ""
        self._depth = 0

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag == "style":
            self._depth += 1

    def handle_endtag(self, tag):
        if tag == "style" and self._depth:
            self._depth -= 1

    def handle_data(self, data):
        if self._depth:
            self.style += data


def _collect(html: str) -> _Collector:
    c = _Collector()
    c.feed(html)
    return c


def _imgs(html: str) -> list[dict]:
    return [a for t, a in _collect(html).tags if t == "img"]


def _sections(html: str) -> list[dict]:
    return [a for t, a in _collect(html).tags if t == "section"]


def _run(tmp: Path, doc, *extra) -> tuple[int, str]:
    inp = tmp / "in.json"
    inp.write_text(json.dumps(doc), encoding="utf-8")
    out = tmp / "sheet.html"
    rc = MOD.main(["--input", str(inp), "--out", str(out), *extra])
    return rc, out.read_text() if out.exists() else ""


PALETTE = {"title": "T", "entries": [
    {"id": "home", "label": "Homepage", "viewports": {
        "desktop": {"width": 1440, "height": 900},
        "tablet": {"width": 834, "height": 1112},
        "mobile": {"width": 390, "height": 844}}},
    {"id": "docs", "label": "Docs <index> & \"guide\"", "viewports": {
        "desktop": {"width": 1280, "height": 800, "src": "assets/d.png"},
        "tablet": {"width": 768, "height": 1024},
        "mobile": {"width": 375, "height": 667}}},
]}


# ---------------------------------------------------------------- P1 order

def test_p1_column_order_law(tmp_path):
    """Every entry's figures render desktop, tablet, mobile — in that order."""
    rc, html = _run(tmp_path, PALETTE)
    assert rc == 0
    alts = [im.get("alt", "") for im in _imgs(html)]
    assert len(alts) == 6
    for block in (alts[0:3], alts[3:6]):
        assert [a.split(" — ")[1].split(" ")[0] for a in block] == \
            ["desktop", "tablet", "mobile"]


def test_p2_entry_order_law(tmp_path):
    """Sections keep FIRST-APPEARANCE input order; ids carried through."""
    _, html = _run(tmp_path, PALETTE)
    ids = [s.get("id") for s in _sections(html)]
    assert ids == ["home", "docs"]


# ---------------------------------------------------------------- P3 alt law

def test_p3_alt_law(tmp_path):
    _, html = _run(tmp_path, PALETTE)
    for im in _imgs(html):
        alt = im.get("alt", "")
        assert alt and " — " in alt
        assert re.search(r"\d+x\d+$", alt), alt
        assert im.get("width") and im.get("height")


# ---------------------------------------------------------------- P4 zero-external

def test_p4_zero_external_law(tmp_path):
    _, html = _run(tmp_path, PALETTE)
    assert "http://" not in html and "https://" not in html
    for t, attrs in _collect(html).tags:
        assert "href" not in attrs          # zero external links
    assert "<script" not in html            # zero JS


# ---------------------------------------------------------------- P5 responsive

def test_p5_responsive_law(tmp_path):
    _, html = _run(tmp_path, PALETTE)
    c = _collect(html)
    metas = [a for t, a in c.tags if t == "meta"
             and a.get("name") == "viewport"]
    assert len(metas) == 1 and "width=device-width" in metas[0]["content"]
    assert c.style.count("@media") == 1
    assert "grid-template-columns: 1fr;" in c.style        # collapsed base
    assert "repeat(3, 1fr)" in c.style                     # 3-up at >=900px


# ---------------------------------------------------------------- P6 violations

BAD_DOC = {"entries": [
    "not-an-object",                                        # bad_record
    {"id": "a", "label": "A", "viewports": {"wide": {}}},   # unknown+missing
    {"id": "a", "label": "A2", "viewports": {}},            # duplicate_id
    {"id": "", "label": "B", "viewports": {}},              # bad_id
    {"id": "c", "label": "", "viewports": {}},              # bad_label
    {"id": "d", "label": "D", "viewports": []},             # bad_viewports
    {"id": "e", "label": "E", "viewports": {
        "desktop": {"width": 0, "height": 900},             # bad_dimensions
        "tablet": {"width": 8, "height": 8, "src": 5},      # bad_src
        "mobile": "nope",                                   # bad_viewport_spec
    }},
]}


def test_p6_violation_kinds(tmp_path):
    rc, html = _run(tmp_path, BAD_DOC)
    entries, violations = MOD.load_entries(BAD_DOC)
    kinds = sorted(v["kind"] for v in violations)
    assert kinds == ["bad_dimensions", "bad_id", "bad_label", "bad_record",
                     "bad_src", "bad_viewport_spec", "bad_viewports",
                     "duplicate_id", "missing_viewport", "missing_viewport",
                     "missing_viewport", "no_valid_viewports",
                     "no_valid_viewports", "unknown_viewport"]
    assert rc == 2 and html == ""      # no valid entry -> rc 2, no artefact
    assert [e["id"] for e in entries] == []   # every entry lost a viewport


def test_p7_bad_document_and_empty(tmp_path):
    rc, _ = _run(tmp_path, {"entries": []})
    assert rc == 2
    rc, _ = _run(tmp_path, ["list"])
    assert rc == 2


# ---------------------------------------------------------------- P8 rc law

def test_p8_rc_law(tmp_path):
    rc, _ = _run(tmp_path, PALETTE)
    assert rc == 0
    assert MOD.main(["--input", str(tmp_path / "nope.json"),
                     "--out", str(tmp_path / "o.html")]) == 1
    bad = tmp_path / "bad.json"
    bad.write_text("{oops", encoding="utf-8")
    assert MOD.main(["--input", str(bad),
                     "--out", str(tmp_path / "o.html")]) == 1


# ---------------------------------------------------------------- P9 placeholders

def test_p9_placeholder_law(tmp_path):
    rc, html = _run(tmp_path, PALETTE)
    assert rc == 0
    for vp, w, h in (("desktop", 1440, 900), ("tablet", 834, 1112),
                     ("mobile", 390, 844)):
        p = tmp_path / f"home__{vp}.png"
        assert p.exists(), vp
        data = p.read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n"
        assert MOD.png_size(data) == (w, h)
    # the img src for a null-src viewport is the placeholder filename
    srcs = [im.get("src") for im in _imgs(html)]
    assert srcs[0] == "home__desktop.png"


def test_p10_src_passthrough_law(tmp_path):
    _, html = _run(tmp_path, PALETTE)
    srcs = [im.get("src") for im in _imgs(html)]
    assert srcs[3] == "assets/d.png"          # explicit src untouched
    assert not (tmp_path / "docs__desktop.png").exists()


def test_p11_png_cap_law():
    data = MOD.png_bytes((1, 2, 3), 9000, 9000)
    assert MOD.png_size(data) == (4096, 4096)
    assert MOD.png_bytes((1, 2, 3), 1, 1)[:8] == b"\x89PNG\r\n\x1a\n"


def test_p12_determinism_law(tmp_path):
    rc1, html1 = _run(tmp_path, PALETTE)
    png1 = (tmp_path / "home__desktop.png").read_bytes()
    inp = tmp_path / "in.json"
    inp.write_text(json.dumps(PALETTE), encoding="utf-8")
    out2 = tmp_path / "again.html"
    rc2 = MOD.main(["--input", str(inp), "--out", str(out2)])
    assert rc1 == rc2 == 0
    assert html1 == out2.read_text()
    assert png1 == (tmp_path / "home__desktop.png").read_bytes()


# ---------------------------------------------------------------- P13 palette

def test_p13_self_contrast_law():
    bg = MOD.parse_hex(MOD.PAGE_BG)
    fg = MOD.parse_hex(MOD.PAGE_FG)
    muted = MOD.parse_hex(MOD.PAGE_MUTED)
    assert bg is not None and fg is not None and muted is not None
    assert MOD.contrast_ratio(fg, bg) >= 4.5
    assert MOD.contrast_ratio(muted, bg) >= 4.5


def test_p14_escaping_law(tmp_path):
    _, html = _run(tmp_path, PALETTE)
    assert "<index>" not in html and "&quot;guide&quot;" in html
    assert "Docs &lt;index&gt; &amp; &quot;guide&quot;" in html


# ---------------------------------------------------------------- P15 dogfood

def test_p15_example_dogfood(tmp_path):
    doc = json.loads(EXAMPLE.read_text())
    rc, html = _run(tmp_path, doc)
    assert rc == 0
    assert len(_sections(html)) == 3 and len(_imgs(html)) == 9
    sizes = {"desktop": (1440, 900), "tablet": (834, 1112),
             "mobile": (390, 844)}
    for eid in ("home", "pricing", "docs"):
        for vp in MOD.VIEWPORT_ORDER:
            p = tmp_path / f"{eid}__{vp}.png"
            assert p.exists()
            assert MOD.png_size(p.read_bytes()) == sizes[vp]