#!/usr/bin/env python3
"""impact_tile_html.py — plain-English metric-delta callout generator (JSON -> HTML).

Schema: l3-portfolio/impact-tile/v1

Reads a before/after benchmark JSON document and emits an accessible,
Obsidian-styled HTML snippet of impact tiles: zero external CDN, zero
JavaScript, inline <style> only, house dark palette (same hexes as
site/eval-tier-cards.html).

Input schema (fail-closed, rc 2 on any violation):

    {
      "schema": "l3-portfolio/impact-tile/v1",
      "title": "optional section heading",
      "tiles": [
        {
          "id": "latency-p95",          # required; total-order key
          "label": "P95 latency",       # required; display name
          "before": 120.0,              # required number
          "after": 69.6,                # required number
          "unit": "ms",                 # optional suffix string
          "better": "lower",            # "lower"|"higher", default "lower"
          "summary": "optional plain-English override appended",
          "href": "case-studies/x.html" # optional link on the label
        }
      ]
    }

Laws pinned by test_impact_tile_html.py:
  - delta law: pct = (after - before) / |before| * 100, rounded to 1
    decimal, %g-formatted; before == 0 falls back to signed absolute
    delta; before == after is the unchanged law ("held", 0%).
  - better law: better="lower" with after < before (or "higher" with
    after > before) is an improvement (green); the opposite is a
    regression (amber); equal is flat.
  - plain-English summary law: auto sentence names the label, the
    direction word (dropped/rose/held), the delta, both values with
    units, and whether the move is an improvement or regression.
  - total-order determinism: tiles sort by id; shuffled input order
    yields byte-identical output; no timestamps anywhere.
  - escape law: html.escape on every text node and attribute.
  - zero-CDN law: no <link>, no <script>, no url() in CSS.
  - a11y law: each tile is <figure role="group"> with a
    <figcaption> whose id is referenced by aria-labelledby; ids unique;
    arrow glyphs aria-hidden.
  - rc law: 0 success; 2 missing file / bad JSON / schema violation /
    empty tiles / bad entry (fail-closed, reason on stderr).
  - --out writes the exact fragment (atomic tmp+rename); stdout prints
    the same bytes; --json prints a sha256/size/count payload.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import os
import sys
import tempfile

SCHEMA = "l3-portfolio/impact-tile/v1"

BETTER_VALUES = ("lower", "higher")

# House dark palette — same hexes as site/eval-tier-cards.html (:root tc-*).
PALETTE = {
    "bg": "#0d1422",
    "bg2": "#101828",
    "card": "#142033",
    "border": "#24334d",
    "fg": "#e6edf7",
    "fg2": "#c2cbda",
    "fg3": "#93a4bc",
    "dim": "#64748b",
    "obsidian": "#a882ff",
    "blue": "#38bdf8",
    "green": "#34d399",
    "amber": "#fbbf24",
    "mono": "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace",
}

STYLE = """\
<style>
.impact-tiles {{ background: {bg}; color: {fg}; padding: 18px; border-radius: 12px;
  font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }}
.impact-tiles .it-title {{ font-family: {mono}; font-size: 1rem; letter-spacing: 0.04em;
  text-transform: uppercase; color: {obsidian}; margin: 0 0 12px; }}
.impact-tiles .it-grid {{ display: grid; gap: 14px;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); }}
.impact-tiles .it-tile {{ background: {card}; border: 1px solid {border};
  border-left: 3px solid {dim}; border-radius: 10px; padding: 14px 16px; margin: 0; }}
.impact-tiles .it-tile.it-good {{ border-left-color: {green}; }}
.impact-tiles .it-tile.it-bad {{ border-left-color: {amber}; }}
.impact-tiles .it-tile.it-flat {{ border-left-color: {dim}; }}
.impact-tiles .it-label {{ font-weight: 700; font-size: 0.95rem; margin: 0 0 8px; }}
.impact-tiles .it-label a {{ color: {blue}; text-decoration: none; }}
.impact-tiles .it-label a:hover, .impact-tiles .it-label a:focus-visible {{
  text-decoration: underline; outline-offset: 2px; }}
.impact-tiles .it-values {{ font-family: {mono}; font-size: 0.85rem; color: {fg2};
  margin: 0 0 6px; }}
.impact-tiles .it-values .it-arrow {{ color: {fg3}; }}
.impact-tiles .it-badge {{ font-family: {mono}; font-weight: 800; font-size: 1.05rem; }}
.impact-tiles .it-good .it-badge {{ color: {green}; }}
.impact-tiles .it-bad .it-badge {{ color: {amber}; }}
.impact-tiles .it-flat .it-badge {{ color: {fg3}; }}
.impact-tiles .it-summary {{ font-size: 0.85rem; color: {fg2}; margin: 8px 0 0; }}
.impact-tiles .it-note {{ font-family: {mono}; font-size: 0.72rem; color: {dim};
  margin: 10px 0 0; border-top: 1px dashed {border}; padding-top: 8px; }}
</style>
""".format(**PALETTE)


class ValidationError(Exception):
    """Fail-closed validation failure (rc 2)."""


def _require_number(value, field, tile_id):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError("tile %r: %s must be a number, got %r" % (tile_id, field, value))
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        raise ValidationError("tile %r: %s must be finite" % (tile_id, field))
    return float(value)


def _fmt_num(value):
    return "%g" % value


def _fmt_value(value, unit):
    text = _fmt_num(value)
    return "%s %s" % (text, unit) if unit else text


def _fmt_pct(value):
    return "%g" % round(value, 1)


def validate_document(doc):
    """Return (title, tiles) or raise ValidationError."""
    if not isinstance(doc, dict):
        raise ValidationError("document must be a JSON object")
    schema = doc.get("schema")
    if schema != SCHEMA:
        raise ValidationError("schema must be %r, got %r" % (SCHEMA, schema))
    title = doc.get("title")
    if title is not None and (not isinstance(title, str) or not title.strip()):
        raise ValidationError("title must be a non-empty string when present")
    tiles = doc.get("tiles")
    if not isinstance(tiles, list) or not tiles:
        raise ValidationError("tiles must be a non-empty list")
    out = []
    seen_ids = set()
    for entry in tiles:
        if not isinstance(entry, dict):
            raise ValidationError("tile entry must be an object, got %r" % (entry,))
        tile_id = entry.get("id")
        if not isinstance(tile_id, str) or not tile_id.strip():
            raise ValidationError("tile id must be a non-empty string, got %r" % (tile_id,))
        if tile_id in seen_ids:
            raise ValidationError("duplicate tile id %r" % tile_id)
        seen_ids.add(tile_id)
        label = entry.get("label")
        if not isinstance(label, str) or not label.strip():
            raise ValidationError("tile %r: label must be a non-empty string" % tile_id)
        before = _require_number(entry.get("before"), "before", tile_id)
        after = _require_number(entry.get("after"), "after", tile_id)
        unit = entry.get("unit")
        if unit is not None and (not isinstance(unit, str)):
            raise ValidationError("tile %r: unit must be a string when present" % tile_id)
        better = entry.get("better", "lower")
        if better not in BETTER_VALUES:
            raise ValidationError(
                "tile %r: better must be one of %s, got %r" % (tile_id, BETTER_VALUES, better))
        summary = entry.get("summary")
        if summary is not None and not isinstance(summary, str):
            raise ValidationError("tile %r: summary must be a string when present" % tile_id)
        href = entry.get("href")
        if href is not None and not isinstance(href, str):
            raise ValidationError("tile %r: href must be a string when present" % tile_id)
        out.append({
            "id": tile_id,
            "label": label.strip(),
            "before": before,
            "after": after,
            "unit": unit.strip() if isinstance(unit, str) else "",
            "better": better,
            "summary": summary.strip() if isinstance(summary, str) else "",
            "href": href.strip() if isinstance(href, str) else "",
        })
    out.sort(key=lambda t: t["id"])
    return (title.strip() if isinstance(title, str) else ""), out


def render_tile(tile):
    status, pct_text, arrow, word = delta_law(tile)
    caption_id = "it-cap-%s" % tile["id"]
    lab_id = "it-lab-%s" % tile["id"]
    values_id = "it-val-%s" % tile["id"]
    label_html = html.escape(tile["label"])
    if tile["href"]:
        label_html = '<a href="%s">%s</a>' % (html.escape(tile["href"], quote=True), label_html)
    before_txt = html.escape(_fmt_value(tile["before"], tile["unit"]))
    after_txt = html.escape(_fmt_value(tile["after"], tile["unit"]))
    summary = auto_summary(tile, status, pct_text, arrow, word)
    return (
        '<figure class="it-tile it-%s" role="group" aria-labelledby="%s">\n'
        '  <p class="it-label" id="%s">%s</p>\n'
        '  <p class="it-values" id="%s">%s <span class="it-arrow" aria-hidden="true">%s</span> %s'
        ' <span class="it-badge" aria-label="%s"><span aria-hidden="true">%s</span></span></p>\n'
        '  <figcaption class="it-summary" id="%s">%s</figcaption>\n'
        '</figure>'
        % (
            status,
            caption_id,
            lab_id,
            label_html,
            values_id,
            before_txt,
            ARROW_GLYPH[arrow],
            after_txt,
            html.escape("%s, %s is better" % (pct_text, tile["better"]), quote=True),
            html.escape(pct_text),
            caption_id,
            html.escape(summary),
        )
    )


def delta_law(tile):
    """Return (status, pct_text, arrow, direction_word).

    status: "good" | "bad" | "flat"
    pct_text: signed display of the move ("%g%%" or absolute "+X unit").
    arrow: "up" | "down" | "flat".
    """
    before, after, unit, better = tile["before"], tile["after"], tile["unit"], tile["better"]
    delta = after - before
    if delta == 0:
        return "flat", "0%", "flat", "held"
    arrow = "up" if delta > 0 else "down"
    word = "rose" if delta > 0 else "dropped"
    if before != 0:
        pct = delta / abs(before) * 100.0
        pct_text = "%s%s%%" % ("+" if pct > 0 else "\u2212", _fmt_pct(abs(pct)))
    else:
        pct_text = "%s%s" % ("+" if delta > 0 else "\u2212", _fmt_num(abs(delta)))
        if unit:
            pct_text += " %s" % unit
    improved = (before > after) if better == "lower" else (before < after)
    status = "good" if improved else "bad"
    return status, pct_text, arrow, word


def auto_summary(tile, status, pct_text, arrow, word):
    """Plain-English sentence naming label, move, delta, values, verdict."""
    if status == "flat":
        verdict = "no change"
    elif status == "good":
        verdict = "an improvement"
    else:
        verdict = "a regression"
    before_txt = _fmt_value(tile["before"], tile["unit"])
    after_txt = _fmt_value(tile["after"], tile["unit"])
    if arrow == "flat":
        move = "held at %s" % after_txt
    else:
        move = "%s %s (%s \u2192 %s)" % (word, pct_text, before_txt, after_txt)
    better_txt = "lower is better" if tile["better"] == "lower" else "higher is better"
    sentence = "%s %s; %s, so this is %s." % (tile["label"], move, better_txt, verdict)
    if tile["summary"]:
        sentence += " " + tile["summary"]
    return sentence


ARROW_GLYPH = {"up": "\u2191", "down": "\u2193", "flat": "\u2192"}


def render_fragment(doc):
    title, tiles = validate_document(doc)
    parts = ['<div class="impact-tiles">', STYLE]
    if title:
        parts.append('<h3 class="it-title">%s</h3>' % html.escape(title))
    parts.append('<div class="it-grid">')
    for tile in tiles:
        parts.append(render_tile(tile))
    parts.append('</div>')
    parts.append('<p class="it-note">impact tiles \u00b7 schema %s \u00b7 generated by '
                 'tools/impact_tile_html.py</p>' % SCHEMA)
    parts.append('</div>')
    return "\n".join(parts) + "\n"


def load_document(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            raw = fh.read()
    except OSError as exc:
        raise ValidationError("cannot read %s: %s" % (path, exc))
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValidationError("bad JSON in %s: %s" % (path, exc))


def atomic_write(path, text):
    directory = os.path.dirname(os.path.abspath(path)) or "."
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".it-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Plain-English metric-delta callout generator (JSON -> HTML impact tiles).")
    parser.add_argument("input", help="before/after benchmark JSON document")
    parser.add_argument("--out", help="write the HTML fragment to this path (atomic)")
    parser.add_argument("--json", action="store_true",
                        help="print a sha256/size/count payload instead of the fragment")
    args = parser.parse_args(argv)
    try:
        doc = load_document(args.input)
        fragment = render_fragment(doc)
    except ValidationError as exc:
        print("impact_tile_html: %s" % exc, file=sys.stderr)
        return 2
    if args.json:
        _tiles, = (validate_document(doc)[1],)
        payload = {
            "schema": SCHEMA,
            "html_sha256": hashlib.sha256(fragment.encode("utf-8")).hexdigest(),
            "html_bytes": len(fragment.encode("utf-8")),
            "tile_count": len(_tiles),
            "ids": [t["id"] for t in _tiles],
        }
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        sys.stdout.write(fragment)
    if args.out:
        atomic_write(args.out, fragment)
    return 0


if __name__ == "__main__":
    sys.exit(main())