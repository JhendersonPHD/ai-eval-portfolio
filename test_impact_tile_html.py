#!/usr/bin/env python3
"""test_impact_tile_html.py — pins for the metric-delta callout generator CLI.

16 pins over tools/impact_tile_html.py (schema l3-portfolio/impact-tile/v1):
meta contract, determinism, delta/better/summary laws, escape, zero-CDN,
a11y, rc fail-closed, --out/--json payloads, title/href laws, dogfood drift.
"""

from __future__ import annotations

import hashlib
import html
import json
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "impact_tile_html.py"
EXAMPLE = REPO / "tools" / "impact-tile-example.json"
DOGFOOD = REPO / "runs" / "impact-tiles" / "impact_tiles.html"


def _run(args, cwd=REPO):
    return subprocess.run([sys.executable, str(TOOL)] + args,
                          capture_output=True, text=True, cwd=str(cwd))


def _fragment(doc):
    sys.path.insert(0, str(TOOL.parent))
    import impact_tile_html
    return impact_tile_html.render_fragment(doc)


def _doc(tiles, **kw):
    doc = {"schema": "l3-portfolio/impact-tile/v1", "tiles": tiles}
    doc.update(kw)
    return doc


def _tile(**kw):
    tile = {"id": "t1", "label": "Metric", "before": 100.0, "after": 50.0,
            "better": "lower", "unit": "", "summary": "", "href": ""}
    tile.update(kw)
    return tile


class _IdCollector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = []
        self.labelledby = []
        self.figures = 0
        self.figcaptions = 0
        self.aria_hidden_spans = 0
        self.badge_labels = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if "aria-labelledby" in a:
            self.labelledby.append(a["aria-labelledby"])
        if tag == "figure" and a.get("role") == "group":
            self.figures += 1
        if tag == "figcaption":
            self.figcaptions += 1
        if tag == "span" and a.get("aria-hidden") == "true":
            self.aria_hidden_spans += 1
        if tag == "span" and "badge" in a.get("class", ""):
            self.badge_labels.append(a.get("aria-label", ""))


# --- L1: meta contract + example --------------------------------------------

def test_l1_meta_contract():
    assert TOOL.is_file() and EXAMPLE.is_file()
    sys.path.insert(0, str(TOOL.parent))
    import impact_tile_html
    assert impact_tile_html.SCHEMA == "l3-portfolio/impact-tile/v1"
    doc = json.loads(EXAMPLE.read_text())
    assert doc["schema"] == impact_tile_html.SCHEMA
    assert len(doc["tiles"]) == 5
    ids = [t["id"] for t in doc["tiles"]]
    assert len(set(ids)) == len(ids)


# --- L2: determinism ----------------------------------------------------------

def test_l2_determinism_shuffle():
    import random
    doc = _doc([_tile(id="b", label="B metric"),
                _tile(id="a", label="A metric"),
                _tile(id="c", label="C metric")])
    base = _fragment(doc)
    tiles = doc["tiles"][:]
    random.Random(7).shuffle(tiles)
    shuffled = _doc(tiles)
    assert _fragment(shuffled) == base
    assert base.index("A metric") < base.index("B metric") < base.index("C metric")
    assert "generated_at" not in base and ":" not in base.split("\n")[0]


# --- L3: delta law --------------------------------------------------------------

def test_l3_delta_pct_law():
    sys.path.insert(0, str(TOOL.parent))
    import impact_tile_html as m
    status, pct, arrow, word = m.delta_law(_tile(before=120.0, after=69.6))
    assert status == "good" and pct == "\u221242%" and arrow == "down" and word == "dropped"
    status, pct, arrow, word = m.delta_law(_tile(before=50.0, after=75.0))
    assert status == "bad" and pct == "+50%" and arrow == "up" and word == "rose"


def test_l3_delta_zero_before_absolute_law():
    sys.path.insert(0, str(TOOL.parent))
    import impact_tile_html as m
    status, pct, arrow, word = m.delta_law(_tile(before=0.0, after=5.0, unit="ms"))
    assert status == "bad" and pct == "+5 ms" and arrow == "up"


def test_l3_delta_unchanged_law():
    sys.path.insert(0, str(TOOL.parent))
    import impact_tile_html as m
    status, pct, arrow, word = m.delta_law(_tile(before=0.88, after=0.88))
    assert (status, pct, arrow, word) == ("flat", "0%", "flat", "held")
    frag = _fragment(_doc([_tile(before=0.88, after=0.88)]))
    assert "it-flat" in frag and "held at 0.88" in frag and "no change" in frag


# --- L4: better law + summary law ----------------------------------------------

def test_l4_better_law():
    sys.path.insert(0, str(TOOL.parent))
    import impact_tile_html as m
    assert m.delta_law(_tile(better="lower", before=10.0, after=4.0))[0] == "good"
    assert m.delta_law(_tile(better="lower", before=10.0, after=16.0))[0] == "bad"
    assert m.delta_law(_tile(better="higher", before=10.0, after=16.0))[0] == "good"
    assert m.delta_law(_tile(better="higher", before=10.0, after=4.0))[0] == "bad"


def test_l4_summary_plain_english_law():
    frag = _fragment(_doc([_tile(label="P95 latency", before=120.0, after=69.6,
                                 unit="ms", better="lower",
                                 summary="Owner note.")]))
    assert "P95 latency dropped \u221242% (120 ms \u2192 69.6 ms)" in html.unescape(frag)
    assert "lower is better, so this is an improvement." in html.unescape(frag)
    assert "Owner note." in html.unescape(frag)
    assert "P95 latency rose" not in frag


# --- L5: escape law --------------------------------------------------------------

def test_l5_escape_law():
    frag = _fragment(_doc([_tile(label='Latency <p95> & "tail" latency',
                                 summary="before < after", href='a.html?x=1&y="2"')]))
    assert "&lt;p95&gt;" in frag and "&amp;" in frag and "&quot;" in frag
    assert '<a href="a.html?x=1&amp;y=&quot;2&quot;">' in frag
    unescaped = html.unescape(frag)
    assert "Latency <p95> & \"tail\" latency" in unescaped


# --- L6: zero-CDN law ---------------------------------------------------------------

def test_l6_zero_cdn_law():
    frag = _fragment(_doc([_tile()]))
    assert "<link" not in frag
    assert "<script" not in frag
    assert "url(" not in frag
    assert frag.startswith('<div class="impact-tiles">')
    assert frag.rstrip().endswith("</div>")


# --- L7: a11y law ---------------------------------------------------------------------

def test_l7_a11y_law():
    frag = _fragment(_doc([_tile(id="x1", label="One"), _tile(id="x2", label="Two")]))
    p = _IdCollector()
    p.feed(frag)
    assert p.figures == 2 and p.figcaptions == 2
    assert sorted(p.labelledby) == ["it-cap-x1", "it-cap-x2"]
    assert len(set(p.ids)) == len(p.ids)
    for ref in p.labelledby:
        assert ref in p.ids
    assert p.aria_hidden_spans >= 4  # arrows + badge glyphs
    assert all(bl for bl in p.badge_labels)


# --- L8: rc fail-closed law -------------------------------------------------------------

def test_l8_rc_laws(tmp_path):
    missing = _run([str(tmp_path / "nope.json")])
    assert missing.returncode == 2 and "cannot read" in missing.stderr
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    assert _run([str(bad)]).returncode == 2
    wrong = tmp_path / "wrong.json"
    wrong.write_text(json.dumps({"schema": "other/v1", "tiles": [_tile()]}))
    assert _run([str(wrong)]).returncode == 2
    empty = tmp_path / "empty.json"
    empty.write_text(json.dumps({"schema": "l3-portfolio/impact-tile/v1", "tiles": []}))
    assert _run([str(empty)]).returncode == 2
    badbetter = tmp_path / "bb.json"
    badbetter.write_text(json.dumps(_doc([_tile(better="sideways")])))
    r = _run([str(badbetter)])
    assert r.returncode == 2 and "better must be one of" in r.stderr
    ok = _run([str(EXAMPLE)])
    assert ok.returncode == 0 and ok.stderr == ""


# --- L9: --out atomicity law ----------------------------------------------------------------

def test_l9_out_atomic_law(tmp_path):
    out = tmp_path / "frag.html"
    r = _run([str(EXAMPLE), "--out", str(out)])
    assert r.returncode == 0
    assert out.read_text() == r.stdout
    assert not list(tmp_path.glob(".it-*"))


# --- L10: --json payload law ------------------------------------------------------------------

def test_l10_json_payload_law(tmp_path):
    r = _run([str(EXAMPLE), "--json"])
    assert r.returncode == 0
    payload = json.loads(r.stdout)
    direct = _run([str(EXAMPLE)])
    raw = direct.stdout.encode("utf-8")
    assert payload["schema"] == "l3-portfolio/impact-tile/v1"
    assert payload["html_sha256"] == hashlib.sha256(raw).hexdigest()
    assert payload["html_bytes"] == len(raw)
    assert payload["tile_count"] == 5
    assert payload["ids"] == sorted(t["id"] for t in json.loads(EXAMPLE.read_text())["tiles"])
    assert "<div" not in r.stdout


# --- L11: title + href laws ------------------------------------------------------------------

def test_l11_title_law():
    withtitle = _fragment(_doc([_tile()], title="Measured impact"))
    without = _fragment(_doc([_tile()]))
    assert '<h3 class="it-title">Measured impact</h3>' in withtitle
    assert "<h3" not in without


def test_l11_href_law():
    withhref = _fragment(_doc([_tile(href="case-studies/x.html")]))
    without = _fragment(_doc([_tile()]))
    assert '<a href="case-studies/x.html">' in withhref
    assert "<a " not in without.split('<div class="it-grid">')[1]


# --- L12: dogfood drift law --------------------------------------------------------------------

def test_l12_dogfood_drift_law():
    assert DOGFOOD.is_file(), "committed dogfood render missing"
    r = _run([str(EXAMPLE), "--out", str(DOGFOOD.with_suffix(".drift.html"))])
    assert r.returncode == 0
    try:
        assert DOGFOOD.read_bytes() == DOGFOOD.with_suffix(".drift.html").read_bytes()
    finally:
        DOGFOOD.with_suffix(".drift.html").unlink(missing_ok=True)