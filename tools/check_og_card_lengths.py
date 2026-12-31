#!/usr/bin/env python3
"""check_og_card_lengths.py — social card LENGTH + URL-scheme matrix (HTML -> MD).

W205 (mm4_ci_portfolio / neon_1_ci_portfolio, 2026-12-23). Pure stdlib
(argparse, html, json, os, re, sys, html.parser, pathlib), read-only, offline,
deterministic, NO CLOCK. Schema ``l3-portfolio/og-card-lengths/v1``.

WHAT THIS TOOL OWNS (and nothing else in the repo owns)
-------------------------------------------------------
The repo already has five social-meta auditors, and none of them measures
LENGTHS per platform or the URL scheme of every url-bearing property:

  * ``scripts/check_open_graph_meta.py``   (W293) — tag PRESENCE / empty.
  * ``scripts/check_og_twitter_meta.py``   (W343) — twitter:card validity,
    twitter:image resolution, og fallback advisories. No lengths.
  * ``scripts/check_og_canonical_parity.py`` (W327) — cross-surface PARITY
    (og:title == <title>, canonical == og:url, sitemap, og:image on disk).
  * ``tools/og_image_budget.py``           (W353) — image MANIFEST ratio,
    byte cap, format. JSON in, not HTML.
  * ``tools/check_og_card.py``             (W365) — og:title <= 60 and
    og:description <= 160 as ONE convention, plus og:image dims/ratio and
    canonical https. No twitter:* lengths, no per-platform grid, and its
    https law is applied to ``canonical`` only.

This CLI adds the two axes those five leave open:

  1. A PER-SURFACE, PER-PLATFORM LENGTH MATRIX. Every cited cap is a
     different number for a different platform (X truncates twitter:title at
     70; the cross-platform convention is 60 for og:title; X allows 200
     characters of twitter:description; twitter:image:alt is capped at 420).
     The report shows, for every surface that IS present, which platforms cut
     it and by how many characters — instead of one blanket rule applied to
     every surface. A surface with no published cap is recorded as UNJUDGED
     rather than silently passed.

  2. THE URL-SCHEME LAW APPLIED TO EVERY URL-BEARING PROPERTY
     (``og:url``, ``og:image``, ``og:image:secure_url``, ``twitter:image``,
     ``twitter:player``), not just to ``canonical``: ``http://`` is a
     finding, a page-relative value is a finding, and a protocol-relative
     ``//host/x`` is an advisory.

Laws
----
Findings (move the exit code):
  L1 ``title_oversized``             og:title > 60 chars or twitter:title > 70.
  L2 ``description_oversized``       og:description > 160 or
                                     twitter:description > 200.
  L3 ``image_alt_oversized``         twitter:image:alt > 420.
  U1 ``url_scheme_not_https``        a url-bearing property is ``http://``.
  U2 ``url_not_absolute``            a url-bearing property is page-relative
                                     (no scheme, no leading ``//``).
  C1 ``card_type_invalid``           ``twitter:card`` is not one of summary,
                                     summary_large_image, app, player.
  C1 ``card_type_required_tag_missing``
                                     ``twitter:card=player`` without
                                     ``twitter:player`` and both
                                     ``twitter:player:width``/``:height``;
                                     ``twitter:card=app`` without
                                     ``twitter:app:id:iphone`` or
                                     ``twitter:app:id:googleplay``. X skips
                                     the card and shows a text-only fallback
                                     when a required tag for the declared
                                     type is absent.
Advisories (never move the exit code):
  A1 ``title_within_platform_band``  over the strict 60 but within the
                                     60-90 band most platforms tolerate.
  A2 ``description_within_platform_band``
                                     over the strict 160 but within the
                                     155-200 band most platforms tolerate.
  A3 ``surface_unjudged_no_cap``     ``<title>`` or ``meta[name=description]``
                                     is present but carries no published cap,
                                     so this tool neither passes nor fails it.
  A4 ``url_protocol_relative``       a url-bearing property is ``//host/x``:
                                     scheme-relative is legal and resolves to
                                     the page's own scheme, but an absolute
                                     https URL is what crawlers prefer.

Measurement laws (each pinned)
------------------------------
  * LENGTH IS CODE POINTS OF THE DECODED VALUE. ``html.unescape()`` runs
    first, so ``&amp;`` counts as ONE character — the platform truncates what
    the reader sees, not what the source contains. Python ``len`` on a
    ``str`` counts code points, so an accented ``\u00e9`` is 1 and an emoji
    is 1; UTF-8 BYTES and grapheme clusters are deliberately NOT used.
  * FIRST-WINS. A repeated property keeps the FIRST value (repo convention,
    W327/W365), and the finding anchors at that first tag's line.
  * WHITESPACE-ONLY COUNTS AS EMPTY, NOT MISSING (W293 law): the surface is
    absent for length purposes, so it produces no matrix row.
  * ``twitter:card`` is compared CASE-INSENSITIVELY (W343 law) and its value
    is lower-cased before the C1 type check.
  * Findings and advisories are sorted by ``(page, law, kind, line, detail)``
    and the JSON payload is dumped with ``sort_keys=True``, so two runs over
    the same input are byte-identical.

Citations (fetched live 2026-12-23 via ops/research/search_hub.py)
------------------------------------------------------------------
  * https://seology.ai/blog/twitter-card-meta-tags-guide-2026 (updated May
    2026) — the four card types; "twitter:title — Title of the page (max 70
    chars; longer titles are truncated)"; "twitter:description — Description
    (max 200 chars)"; summary cards require "twitter:image — URL to the
    image (HTTPS, 1 MB max, aspect ratio 1:1 to 2:1)" and "twitter:image:alt
    — Alt text for the image (for accessibility; max 420 chars)"; app cards
    require ``twitter:app:id:iphone`` / ``twitter:app:name:iphone``; player
    cards require ``twitter:player`` plus ``twitter:player:width`` /
    ``twitter:player:height``; "Missing tags cause X to skip the card and
    show a text-only fallback"; "Without them, X falls back to OpenGraph
    tags."
  * https://codefrog.app/quality-engineering/seo/meta-tags-og-twitter (2026)
    — og:title "around 60-90 characters works well across most platforms.
    Longer titles will be truncated."; og:description "Aim for 155-200
    characters."; og:image "must be an absolute URL (starting with
    https://), not a relative path"; og:url is the canonical absolute URL;
    recommended OG image 1200x630, ratio 1.91:1.
  * Repo convention carried forward from ``tools/check_og_card.py`` (W365):
    og:title <= 60, og:description <= 160 — the strictest published pair, so
    it is the finding threshold while the 60-90 / 155-200 bands stay
    advisories.

Exit codes: 0 clean, 1 findings, 2 usage / IO / parse error (fail-closed).
The 0/1/2 ordering follows the nearest sibling in this family
(``tools/check_og_card.py``, W365) rather than the 0/2/1 lane-dominant
ordering used by ``tools/check_chart_palette_contrast.py`` (W204); the
divergence is deliberate and recorded in the wave JSON.

CLI::

    check_og_card_lengths.py --file PAGE.html [--file PAGE.html ...]
                             [--root DIR] [--json] [--md] [--out PATH]
                             [--quiet]
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/og-card-lengths/v1"

# ---------------------------------------------------------------- caps
# Every cap below is cited in the module docstring. A surface with NO cap is
# absent from this table and is reported as UNJUDGED (law A3), never passed.
SURFACE_CAPS = {
    "og:title": 60,
    "twitter:title": 70,
    "og:description": 160,
    "twitter:description": 200,
    "twitter:image:alt": 420,
}
# Surfaces that exist on a page but carry no published cap.
UNCAPPED_SURFACES = ("title", "meta_description")
# "Most platforms" bands, used only for advisories A1/A2.
TITLE_BAND = (60, 90)
DESCRIPTION_BAND = (155, 200)

TITLE_SURFACES = ("og:title", "twitter:title", "title")
DESCRIPTION_SURFACES = ("og:description", "twitter:description",
                        "meta_description")
URL_SURFACES = ("og:url", "og:image", "og:image:secure_url",
                "twitter:image", "twitter:player")
CARD_TYPES = ("summary", "summary_large_image", "app", "player")
CARD_REQUIRED = {
    "player": ("twitter:player", "twitter:player:width",
               "twitter:player:height"),
    "app": ("twitter:app:id:iphone", "twitter:app:id:googleplay"),
}

_META_NAME_ATTRS = ("property", "name", "itemprop")


class _MetaCollector(HTMLParser):
    """Collect meta/link/title facts. Attribute order agnostic, first wins."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = {}          # key -> (value, line)
        self.canonical = None   # (value, line)
        self.title = None       # (value, line)
        self._in_title = False
        self._title_parts = []
        self._title_line = 0

    def _record(self, key, value, line):
        if key not in self.meta:            # FIRST-WINS
            self.meta[key] = (value, line)

    def handle_starttag(self, tag, attrs):
        line = self.getpos()[0]
        attr = dict(attrs)
        if tag == "meta":
            key = None
            for name_attr in _META_NAME_ATTRS:
                if attr.get(name_attr):
                    key = attr[name_attr].strip().lower()
                    break
            content = attr.get("content")
            if key and content is not None:
                self._record(key, content, line)
        elif tag == "link":
            rel = (attr.get("rel") or "").strip().lower()
            if rel == "canonical" and attr.get("href") is not None:
                if self.canonical is None:  # FIRST-WINS
                    self.canonical = (attr["href"], line)
        elif tag == "title":
            self._in_title = True
            self._title_line = line
            self._title_parts = []

    def handle_endtag(self, tag):
        if tag == "title" and self._in_title:
            self._in_title = False
            value = html.unescape("".join(self._title_parts))
            if self.title is None:          # FIRST-WINS
                self.title = (value, self._title_line)

    def handle_data(self, data):
        if self._in_title:
            self._title_parts.append(data)

    def error(self, message):               # py<3.10 compat, unused
        pass


def _norm_key(key):
    """Normalise a meta key so ``OG:TITLE`` and ``og:title`` agree."""
    return key.strip().lower()


def extract(html_text):
    """Return the flat surface dict for one page. Pure function.

    Keys: every meta property/name found, plus ``title``,
    ``meta_description`` and ``canonical``. Values are ``(value, line)`` with
    ``line`` 1-based.
    """
    collector = _MetaCollector()
    collector.feed(html_text)
    collector.close()
    surfaces = {}
    for key, (value, line) in collector.meta.items():
        surfaces[_norm_key(key)] = (value, line)
    if collector.title is not None:
        surfaces.setdefault("title", collector.title)
    description = surfaces.get("description")
    if description is not None:
        surfaces.setdefault("meta_description", description)
    if collector.canonical is not None:
        surfaces["canonical"] = collector.canonical
    return surfaces


def _display_length(value):
    """Code points of the DECODED value — what a platform actually truncates."""
    return len(html.unescape(value))


def _is_empty(value):
    return value is None or html.unescape(value).strip() == ""


def _surface_value(surfaces, key):
    """``(value, line)`` for a surface, or ``(None, 0)`` when absent/empty."""
    entry = surfaces.get(key)
    if entry is None or _is_empty(entry[0]):
        return None, 0
    return entry[0], entry[1]


def _stat(value, limit=80):
    flat = " ".join(html.unescape(value).split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "\u2026"


def _row(page, law, kind, detail, line=0, value=None, limit=None):
    return {"page": page, "law": law, "kind": kind, "detail": detail,
            "line": line, "value": value, "limit": limit}


def audit_page(html_text, page="page.html"):
    """Audit one page's HTML text. Pure function of its arguments."""
    surfaces = extract(html_text)
    findings, advisories, matrix = [], [], []

    def cell(page_name, surface, length, cap, verdict, line):
        matrix.append({"page": page_name, "surface": surface,
                       "length": length, "cap": cap, "verdict": verdict,
                       "line": line})

    # ---------------------------------------------------------- lengths
    for surface in TITLE_SURFACES + DESCRIPTION_SURFACES:
        value, line = _surface_value(surfaces, surface)
        if value is None:
            continue
        length = _display_length(value)
        cap = SURFACE_CAPS.get(surface)
        if cap is None:
            advisories.append(_row(
                page, "A3", "surface_unjudged_no_cap",
                f"{surface}: {length} characters, but no published cap "
                "exists for this surface, so this tool neither passes nor "
                "fails it", line, length, None))
            cell(page, surface, length, None, "unjudged", line)
            continue
        if length > cap:
            overflow = length - cap
            law = "L1" if surface.endswith("title") else "L2"
            kind = ("title_oversized" if law == "L1" else "description_oversized")
            findings.append(_row(
                page, law, kind,
                f"{surface}: {length} characters exceeds the {cap}-character "
                f"cap by {overflow}; the platform truncates at "
                f"{_stat(value[:cap])}\u2026", line, length, cap))
            cell(page, surface, length, cap, f"truncated_by_{overflow}", line)
        else:
            cell(page, surface, length, cap, "fits", line)
        # Band advisories: over the strict convention's number but inside the
        # band most platforms tolerate, so only the strict rule calls it long.
        if surface == "og:title" and TITLE_BAND[0] < length <= TITLE_BAND[1]:
            advisories.append(_row(
                page, "A1", "title_within_platform_band",
                f"og:title: {length} characters is over the strict 60 but "
                f"inside the {TITLE_BAND[0]}-{TITLE_BAND[1]} band most "
                "platforms tolerate; only the strict convention truncates it",
                line, length, TITLE_BAND[1]))
        if (surface == "og:description"
                and DESCRIPTION_BAND[0] < length <= DESCRIPTION_BAND[1]):
            advisories.append(_row(
                page, "A2", "description_within_platform_band",
                f"og:description: {length} characters is over the strict 160 "
                f"but inside the {DESCRIPTION_BAND[0]}-{DESCRIPTION_BAND[1]} "
                "band most platforms tolerate", line, length,
                DESCRIPTION_BAND[1]))

    value, line = _surface_value(surfaces, "twitter:image:alt")
    if value is not None:
        length = _display_length(value)
        cap = SURFACE_CAPS["twitter:image:alt"]
        if length > cap:
            findings.append(_row(
                page, "L3", "image_alt_oversized",
                f"twitter:image:alt: {length} characters exceeds the {cap}-"
                f"character cap by {length - cap}", line, length, cap))
            cell(page, "twitter:image:alt", length, cap,
                 f"truncated_by_{length - cap}", line)
        else:
            cell(page, "twitter:image:alt", length, cap, "fits", line)

    # ------------------------------------------------------ url scheme
    for surface in URL_SURFACES:
        value, line = _surface_value(surfaces, surface)
        if value is None:
            continue
        raw = html.unescape(value).strip()
        if raw.startswith("//"):
            advisories.append(_row(
                page, "A4", "url_protocol_relative",
                f"{surface}: {raw} is scheme-relative — legal, and it "
                "resolves to the page's own scheme, but crawlers prefer an "
                "absolute https URL", line, raw, None))
        elif not re.match(r"^[A-Za-z][A-Za-z0-9+.\-]*:", raw):
            findings.append(_row(
                page, "U2", "url_not_absolute",
                f"{surface}: {raw} is page-relative; a share crawler needs "
                "an absolute URL with a scheme", line, raw, None))
        elif raw.lower().startswith("http://"):
            findings.append(_row(
                page, "U1", "url_scheme_not_https",
                f"{surface}: {raw} is http:// — the card image and the share "
                "URL should both be https", line, raw, "https"))

    # ------------------------------------------------------ card type
    card_value, card_line = _surface_value(surfaces, "twitter:card")
    if card_value is not None:
        card = card_value.strip().lower()
        if card not in CARD_TYPES:
            findings.append(_row(
                page, "C1", "card_type_invalid",
                f"twitter:card: '{card_value}' is not one of "
                + ", ".join(CARD_TYPES), card_line, card_value, None))
        else:
            missing = [name for name in CARD_REQUIRED.get(card, ())
                       if _surface_value(surfaces, name)[0] is None]
            if missing:
                findings.append(_row(
                    page, "C1", "card_type_required_tag_missing",
                    f"twitter:card={card} requires " + ", ".join(missing)
                    + "; X skips the card and shows a text-only fallback",
                    card_line, card, None))

    def _key(row):
        return (row["page"], row["law"], row["kind"], row["line"],
                str(row["detail"]))

    findings.sort(key=_key)
    advisories.sort(key=_key)
    matrix.sort(key=lambda m: (m["page"], m["surface"], m["line"]))
    return {"page": page, "findings": findings, "advisories": advisories,
            "matrix": matrix}


def audit_pages(pages):
    """Audit ``[(page, html_text), ...]``. Pure function."""
    results = [audit_page(text, page) for page, text in pages]
    payload = {"schema": SCHEMA, "pages": len(results), "results": results}
    for field in ("findings", "advisories", "matrix"):
        rows = [row for r in results for row in r[field]]
        if field == "matrix":
            rows.sort(key=lambda m: (m["page"], m["surface"], m["line"]))
        else:
            rows.sort(key=lambda r: (r["page"], r["law"], r["kind"], r["line"],
                                     str(r["detail"])))
        payload[field] = rows
    return payload


def render_md(payload):
    """Render the payload as a Markdown report. Deterministic."""
    out = [f"# Social card lengths & URL schemes — {payload['pages']} page(s)",
           "",
           f"_Schema: {SCHEMA} · caps: og:title 60, twitter:title 70, "
           "og:description 160, twitter:description 200, "
           "twitter:image:alt 420 · length = decoded code points_", ""]
    out += ["## Length matrix", "",
            "| page | surface | line | length | cap | verdict |",
            "|---|---|---:|---:|---:|---|"]
    for row in payload["matrix"]:
        cap = "\u2014" if row["cap"] is None else str(row["cap"])
        out.append(f"| `{row['page']}` | {row['surface']} | {row['line']} | "
                   f"{row['length']} | {cap} | {row['verdict']} |")
    out += ["", "## Findings", ""]
    if not payload["findings"]:
        out += ["_none_", ""]
    else:
        out += ["| page | law | kind | line | value | limit | detail |",
                "|---|---|---|---:|---:|---:|---|"]
        for f in payload["findings"]:
            value = "" if f["value"] is None else str(f["value"])
            limit = "" if f["limit"] is None else str(f["limit"])
            out.append(f"| `{f['page']}` | {f['law']} | {f['kind']} | "
                       f"{f['line']} | {value} | {limit} | {f['detail']} |")
        out.append("")
    out += ["## Advisories", ""]
    if not payload["advisories"]:
        out += ["_none_", ""]
    else:
        out += ["| page | law | kind | line | detail |", "|---|---|---|---:|---|"]
        for a in payload["advisories"]:
            out.append(f"| `{a['page']}` | {a['law']} | {a['kind']} | "
                       f"{a['line']} | {a['detail']} |")
        out.append("")
    out.append(f"_Total: {len(payload['findings'])} finding(s), "
               f"{len(payload['advisories'])} advisory(ies)._")
    out.append("")
    return "\n".join(out)


def _collect(root):
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            if name.endswith(".html"):
                found.append(os.path.join(dirpath, name))
    return found


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--root")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    paths = list(args.file)
    if args.root:
        if not os.path.isdir(args.root):
            print(f"error: root not a directory: {args.root}", file=sys.stderr)
            return 2
        paths += _collect(args.root)
    if not paths:
        print("error: pass --root and/or --file", file=sys.stderr)
        return 2
    for path in paths:
        if not os.path.isfile(path):
            print(f"error: not a file: {path}", file=sys.stderr)
            return 2

    pages = []
    for path in paths:
        try:
            text = Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            print(f"error: cannot read {path}: {exc}", file=sys.stderr)
            return 2
        pages.append((path, text))

    payload = audit_pages(pages)
    markdown = render_md(payload)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            if args.out.lower().endswith(".json"):
                json.dump(payload, handle, indent=2, sort_keys=True)
                handle.write("\n")
            else:
                handle.write(markdown)
    # Output contract: --json prints the payload; markdown prints by default;
    # --quiet suppresses markdown; --md forces markdown alongside --json.
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    if args.md or (not args.json and not args.quiet):
        print(markdown, end="")
    return 1 if payload["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())