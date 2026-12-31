#!/usr/bin/env python3
"""og_twitter_card_cli.py — share-card declaration TRUTH beyond presence/parity.

W491 (2026-12-28). Read-only, pure-stdlib, offline, deterministic. Schema
``l3-portfolio/og-twitter-card/v1``.

WHY THIS EXISTS — the incumbency carve (grep- and read-proven 2026-12-28)
------------------------------------------------------------------------
Eleven social-card CLIs already live in this repo; each owns a slice, and the
combined set still misses the four axes this tool measures:

  * presence/non-empty: ``check_open_graph_meta.py`` (W293),
    ``check_og_twitter_meta.py`` (W343, also the twitter:card token registry),
    ``check_social_card_completeness.py`` (W248, sitemap-scoped).
  * type/card REQUIRES: ``check_og_card_parity.py`` (W258 F1-F6: og:url,
    og:type vs DCTypes, player/app mandates, dup-conflict) and
    ``social_card_declaration_integrity_cli.py`` (W326: E2 dangling
    og:image:width/:height/:alt, A1 title==desc, placeholder values,
    after-</head>).
  * bytes/lengths: ``og_card_bounds_cli.py`` (W472 T1-T9/U1).
  * pixels: ``check_social_card_image_assets.py`` (W249),
    ``og_card_dimension_census_cli.py`` (W473), ``check_og_image_dims.py`` (W405).
  * effective declaration / dup channels: ``port_og_effective_decl_cli.py``
    (W465), ``port_share_surface_cli.py`` (W455).

Unowned, and caught only here:

  1. THE ATTRIBUTE NAMESPACE. OG properties are declared with ``property=``
     and Twitter cards with ``name=`` — the specs are asymmetric about it
     (twittercard.com/guides/twitter-vs-og-tags; X's own card processor is
     documented to fall back to og: *properties*). A tag written
     ``<meta property="twitter:card">`` or ``<meta name="og:image">`` is
     invisible to W465: its key = ``property or name`` (line 289) merges the
     namespaces, so the swap never surfaces as a missing or malformed key.
  2. LABEL/DATA PAIRS. X's oEmbed-style rich summary renders label1/data1...
     pairs; a label with no data (or data with no label) silently drops the
     row. No incumbent greps ``twitter:label`` at all (site has 0 today —
     the law exists for the day a page adds one; tests pin the behaviour).
  3. THE NUMERIC TYPING OF DECLARED HINTS. ``og:image:width="1200px"``,
     ``og:video:duration="2m"``: W473 gates its buckets on ``UINT_RE`` and
     SILENTLY SKIPS non-uint values (og_card_dimension_census_cli.py:262) —
     invalid never becomes a finding, it becomes absence.
  4. MEDIA-namespace DANGLING HINTS beyond the image trio: ``og:video:width``
     with no ``og:video``, ``og:audio:duration`` with no ``og:audio``. W326
     E2 owns exactly ``og:image:width|height|alt``; video/audio are free.

Laws (findings move rc to 1):

  O1 attr_namespace_swap   (ERROR)   ``property="twitter:*"`` or
                                     ``name="og:*"`` — the crawler that
                                     needs that namespace will not see it.
  O3 label_data_pair_orphan(ERROR)   ``twitter:label:N`` without a non-empty
                                     ``twitter:data:N`` (or vice versa): X
                                     renders neither half.
  O4 declared_hint_not_uint(ERROR)   an ``og:image:width/height``,
                                     ``og:video:width/height/duration``,
                                     ``og:audio:duration`` or
                                     ``twitter:player:width/height`` whose
                                     value is not ``^[1-9][0-9]{0,6}$``
                                     (includes empty/whitespace-only).

Advisories (rc 0 unless ``--strict``):

  O5 dangling_media_hint   an ``og:video:*`` / ``og:audio:*`` structured
                           property with no anchor in its family (og:image
                           hints excluded — W326 E2 owns them; a pair never
                           reports twice).
  O6 locale_format         ``og:locale``/``og:locale:alternate`` outside
                           ``language_TERRITORY`` (ogp.me); a hyphen gets its
                           own kind because it *usually* still renders.

Census keys (never affect rc): ``pages``, ``pages_with_social``,
``pages_with_card``, ``swapped_namespace_tags``, ``label_pair_slots``,
``numeric_hints_checked``, ``numeric_hints_bad``, ``dangling_media_hints``,
``locale_declared_pages``, ``sitename_declared_pages``, ``og_video_pages``.

Grounding (live-checked 2026-12-28):
  https://ogp.me/                         og:locale language_TERRITORY, default
      en_US; og:site_name; structured properties belong to their anchor.
  https://twittercard.com/guides/twitter-vs-og-tags
      twitter: tags use name=, og: tags use property=.
  https://devcommunity.x.com/t/card-error-unable-to-render-or-no-image-read-this-first/62736
      a card needs a valid twitter:card tag or OG fallback tags.
  https://developer.x.com/en/docs/twitter-for-websites/cards/guides/troubleshooting-cards
      app id must be an integer (no "id" prefix) — value typing breaks cards.

Usage:
  python3 scripts/og_twitter_card_cli.py [--root site ...] [--allow REGEX]...
      [--strict] [--json] [--json-out F] [--md-out F]
Exit: 0 clean, 1 findings (or advisories with --strict), 2 input law
(missing/non-directory root, invalid --allow regex).
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Pattern, Tuple

SCHEMA = "l3-portfolio/og-twitter-card/v1"

ERROR_LAWS = ("O1", "O3", "O4")
ADVISORY_LAWS = ("O5", "O6")
LAW_TEXT = {
    "O1": "attr_namespace_swap",
    "O3": "label_data_pair_orphan",
    "O4": "declared_hint_not_uint",
    "O5": "dangling_media_hint",
    "O6": "locale_format",
}

CENSUS_KEYS = (
    "pages", "pages_with_social", "pages_with_card", "swapped_namespace_tags",
    "label_pair_slots", "numeric_hints_checked", "numeric_hints_bad",
    "dangling_media_hints", "locale_declared_pages", "sitename_declared_pages",
    "og_video_pages",
)

_UINT_RE = re.compile(r"^[1-9][0-9]{0,6}$")
_LOCALE_RE = re.compile(r"^[a-z]{2,3}(_[A-Z]{2,4})?$")
_LOCALE_HYPHEN_RE = re.compile(r"^[a-z]{2,3}-[A-Za-z]{2,4}$")
_LABEL_SLOT_RE = re.compile(r"^twitter:(label|data)([0-9])$")

# keys whose content MUST be a bare unsigned integer > 0
NUMERIC_HINTS = (
    "og:image:width", "og:image:height",
    "og:video:width", "og:video:height", "og:video:duration",
    "og:audio:duration",
    "twitter:player:width", "twitter:player:height",
)

# structured-property families -> anchor key. og:image family deliberately
# absent: W326 E2 owns dangling og:image hints (a pair never reports twice).
MEDIA_FAMILIES = {
    "og:video": ("og:video:secure_url", "og:video:type", "og:video:width",
                 "og:video:height", "og:video:duration"),
    "og:audio": ("og:audio:secure_url", "og:audio:type", "og:audio:duration"),
}


class _MetaCollector(HTMLParser):
    """Collect one entry per namespace-bearing attribute of every <meta>.

    ``attr`` is 'property' or 'name'. A tag carrying BOTH attributes yields TWO
    entries, which is the point: O1 judges each key by the attribute it actually
    rode in on — exactly what W465's merge (``property or name``, line 289)
    collapses and therefore cannot see. A tag pairing a correct key with a
    correct attribute on each side is a legitimate dual declaration and fires
    nothing; any side whose key/attribute pairing is wrong fires on its own.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: List[Dict[str, Any]] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag != "meta":
            return
        amap = {}
        for k, v in attrs:
            if k in ("property", "name") and k not in amap:
                amap[k] = (v or "").strip().lower()
        if not amap:
            return
        content = ""
        for k, v in attrs:
            if k == "content":
                content = html.unescape(v or "")
                break
        line = self.getpos()[0]
        for attr, key in amap.items():
            if key:
                self.tags.append({"line": line, "attr": attr,
                                  "key": key, "value": content})


def _norm(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _audit_page(rel: str, text: str) -> Tuple[List[Dict[str, Any]],
                                              Dict[str, int]]:
    col = _MetaCollector()
    col.feed(text)
    col.close()

    findings: List[Dict[str, Any]] = []
    census = {k: 0 for k in CENSUS_KEYS}

    by_attr: Dict[str, Dict[str, List[Dict[str, Any]]]] = {
        "property": {}, "name": {}}
    for t in col.tags:
        by_attr[t["attr"]].setdefault(t["key"], []).append(t)

    def has_nonempty(table: Dict[str, List[Dict[str, Any]]], key: str) -> bool:
        return any(_norm(t["value"]) for t in table.get(key, []))

    social_keys = [t for t in col.tags
                   if t["key"].startswith(("og:", "twitter:", "fb:"))]
    census["pages"] = 1
    if social_keys:
        census["pages_with_social"] = 1
    if any(t["key"] == "twitter:card" and _norm(t["value"])
           for t in col.tags if t["attr"] == "name"):
        census["pages_with_card"] = 1

    # --- O1 + census: swapped attribute namespace --------------------------- #
    for t in social_keys:
        bad = None
        if t["attr"] == "property" and t["key"].startswith("twitter:"):
            bad = ('<meta property="{}"> should use name= — X reads twitter:* '
                   "from the name attribute".format(t["key"]))
        elif t["attr"] == "name" and t["key"].startswith("og:"):
            bad = ('<meta name="{}"> should use property= — OG properties '
                   "live in the property attribute".format(t["key"]))
        if bad:
            census["swapped_namespace_tags"] += 1
            findings.append({"law": "O1", "severity": "ERROR",
                             "location": f"{rel}:{t['line']}",
                             "kind": "swapped", "value": t["key"],
                             "detail": bad})

    # --- O3 label/data pairs ------------------------------------------------ #
    slots: Dict[int, Dict[str, Optional[Dict[str, Any]]]] = {}
    for t in col.tags:
        m = _LABEL_SLOT_RE.match(t["key"])
        if not m:
            continue
        side, n = m.group(1), int(m.group(2))
        slot = slots.setdefault(n, {"label": None, "data": None})
        if slot[side] is None or not _norm(slot[side]["value"]):
            slot[side] = t
    census["label_pair_slots"] = len(
        [n for n, s in slots.items()
         if s["label"] and s["data"] and _norm(s["label"]["value"])
         and _norm(s["data"]["value"])])
    for n in sorted(slots):
        s = slots[n]
        lab_ok = bool(s["label"] and _norm(s["label"]["value"]))
        dat_ok = bool(s["data"] and _norm(s["data"]["value"]))
        if lab_ok == dat_ok:
            continue
        present = s["label"] if lab_ok else s["data"]
        missing = "data" if lab_ok else "label"
        findings.append({"law": "O3", "severity": "ERROR",
                         "location": f"{rel}:{present['line']}",
                         "kind": f"orphan_{missing}",
                         "value": f"twitter:{'label' if lab_ok else 'data'}{n}",
                         "detail": f"twitter:{missing}{n} missing/empty while "
                                   f"twitter:{'label' if lab_ok else 'data'}{n} "
                                   "carries a value — X renders neither half "
                                   "of the row"})

    # --- O4 numeric hint typing --------------------------------------------- #
    for key in NUMERIC_HINTS:
        # the key must be read from its own namespace's attribute:
        table = by_attr["property" if key.startswith("og:") else "name"]
        for t in table.get(key, []):
            census["numeric_hints_checked"] += 1
            v = _norm(t["value"])
            if _UINT_RE.match(v):
                continue
            census["numeric_hints_bad"] += 1
            if not v:
                why = "empty/whitespace-only"
            elif re.match(r"^[-+]", v) or re.fullmatch(r"0+", v):
                why = "zero or negative"
            elif re.fullmatch(r"[0-9]+[a-zA-Z%]+", v):
                why = "has a unit suffix"
            elif re.fullmatch(r"[0-9]*\.[0-9]+", v):
                why = "not an integer (ogp.me: integer >=1)"
            else:
                why = "not a bare integer"
            findings.append({"law": "O4", "severity": "ERROR",
                             "location": f"{rel}:{t['line']}", "kind": why,
                             "value": f"{key}={v!r}",
                             "detail": f"{key} must be a positive integer "
                                       "(^[1-9][0-9]{{0,6}}$); {why} — "
                                       "W473's census skips it silently, so "
                                       "the hint is dead, not merely wrong"})

    # --- O5 dangling media hints (video/audio families) ---------------------- #
    prop_table = by_attr["property"]
    anchor_any: Dict[str, bool] = {}
    for anchor, members in MEDIA_FAMILIES.items():
        anchor_any[anchor] = any(_norm(t["value"])
                                 for t in prop_table.get(anchor, []))
    for anchor, members in MEDIA_FAMILIES.items():
        if anchor_any[anchor]:
            continue
        for member in members:
            for t in prop_table.get(member, []):
                if not _norm(t["value"]):
                    continue
                census["dangling_media_hints"] += 1
                findings.append({"law": "O5", "severity": "ADVISORY",
                                 "location": f"{rel}:{t['line']}",
                                 "kind": "no_anchor", "value": t["key"],
                                 "detail": f"{member} declared but {anchor} "
                                           "has no value — the structured "
                                           "property has no object to modify; "
                                           "ogp.me: properties belong to "
                                           "their anchor"})

    # --- O6 locale format ----------------------------------------------------- #
    for key in ("og:locale", "og:locale:alternate"):
        for t in prop_table.get(key, []):
            if key == "og:locale":
                census["locale_declared_pages"] = 1
            v = _norm(t["value"])
            if not v or _LOCALE_RE.match(v):
                continue
            kind = ("hyphen_delimiter" if _LOCALE_HYPHEN_RE.match(v)
                    else "malformed")
            findings.append({"law": "O6", "severity": "ADVISORY",
                             "location": f"{rel}:{t['line']}", "kind": kind,
                             "value": f"{key}={v!r}",
                             "detail": "ogp.me specifies language_TERRITORY "
                                       "with an underscore (default en_US); "
                                       + ("the hyphen form usually still "
                                          "renders but is not the spec"
                                          if kind == "hyphen_delimiter" else
                                          "crawlers fall back to en_US")})

    if has_nonempty(prop_table, "og:site_name"):
        census["sitename_declared_pages"] = 1
    if anchor_any["og:video"]:
        census["og_video_pages"] = 1

    return findings, census


def _collect_pages(roots: List[Path]) -> List[Tuple[str, Path]]:
    out: Dict[str, Path] = {}
    for root in roots:
        for p in sorted(root.rglob("*.html")):
            if "/.git/" in str(p) or "node_modules" in p.parts:
                continue
            try:
                rel = str(p.relative_to(root))
            except ValueError:  # pragma: no cover
                rel = p.name
            out.setdefault(rel, p)
    return sorted(out.items())


def _md(payload: Dict[str, Any]) -> str:
    lines = ["# OpenGraph / Twitter card declaration-truth audit", ""]
    lines.append(f"- schema: `{payload['schema']}`")
    lines.append(f"- roots: {', '.join('`' + r + '`' for r in payload['roots'])}")
    lines.append(f"- pages: **{payload['census']['pages']}** | social pages: "
                 f"{payload['census']['pages_with_social']} | card pages: "
                 f"{payload['census']['pages_with_card']}")
    lines.append(f"- errors: **{payload['counts']['ERROR']}**; advisories: "
                 f"**{payload['counts']['ADVISORY']}**; allowed-away: "
                 f"{payload['counts']['allowed_away']}")
    by_law = ", ".join("{}={}".format(k, v)
                       for k, v in sorted(payload["counts"]["by_law"].items()))
    lines.append(f"- by law: {by_law}")
    lines.append("")
    if payload["findings"]:
        lines.append("|L|sev|location|kind|value|detail|")
        lines.append("|-|-|-|-|-|-|")
        for f in payload["findings"]:
            lines.append(f"|{f['law']}|{f['severity']}|`{f['location']}`|"
                         f"{f['kind']}|`{f['value']}`|{f['detail']}|")
    else:
        lines.append("No findings.")
    lines.append("")
    lines.append("## Census")
    lines.append("")
    for k in CENSUS_KEYS:
        lines.append(f"- `{k}`: {payload['census'][k]}")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="og_twitter_card_cli",
                                 description=__doc__[:__doc__.find("\n\n")])
    ap.add_argument("--root", action="append", type=Path,
                    help="directory tree to scan (repeatable; default: site)")
    ap.add_argument("--allow", action="append", default=[],
                    metavar="REGEX",
                    help="suppress findings whose joined key "
                         "(law|kind|location|value|detail) matches REGEX")
    ap.add_argument("--strict", action="store_true",
                    help="advisories also move the exit code")
    ap.add_argument("--json", action="store_true", help="dump JSON payload")
    ap.add_argument("--json-out", type=Path, help="write JSON payload to file")
    ap.add_argument("--md-out", type=Path, help="write Markdown report to file")
    args = ap.parse_args(argv)

    roots = args.root or [Path("site")]
    for root in roots:
        if not root.is_dir():
            print(f"input law: not a directory: {root}", file=sys.stderr)
            return 2
    allow_res: List[Pattern[str]] = []
    for pat in args.allow:
        try:
            allow_res.append(re.compile(pat))
        except re.error as exc:
            print(f"input law: bad --allow regex {pat!r}: {exc}",
                  file=sys.stderr)
            return 2

    findings: List[Dict[str, Any]] = []
    census = {k: 0 for k in CENSUS_KEYS}
    pages = 0
    for rel, path in _collect_pages(roots):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            print(f"input law: cannot read {path}: {exc}", file=sys.stderr)
            return 2
        f, c = _audit_page(rel, text)
        findings.extend(f)
        for k in CENSUS_KEYS:
            if k == "pages":
                pages += 1
            else:
                census[k] += c[k]

    allowed = 0
    kept: List[Dict[str, Any]] = []
    for f in findings:
        key = "|".join(str(f[k]) for k in
                       ("law", "kind", "location", "value", "detail"))
        if any(rx.search(key) for rx in allow_res):
            allowed += 1
        else:
            kept.append(f)
    findings = sorted(kept, key=lambda f: (f["location"], f["law"],
                                           f["kind"], f["value"]))

    errors = [f for f in findings if f["severity"] == "ERROR"]
    advisories = [f for f in findings if f["severity"] == "ADVISORY"]
    by_law = {law: 0 for law in ("O1", "O3", "O4", "O5", "O6")}
    for f in findings:
        by_law[f["law"]] += 1
    payload = {
        "schema": SCHEMA,
        "roots": [str(r) for r in roots],
        "census": {**census, "pages": pages},
        "counts": {"ERROR": len(errors), "ADVISORY": len(advisories),
                   "allowed_away": allowed, "by_law": by_law},
        "findings": findings,
    }

    md = _md(payload)
    summary = (f"og_twitter_card_cli: pages={pages} social={census['pages_with_social']} "
               f"errors={len(errors)} advisories={len(advisories)} "
               f"allowed_away={allowed} "
               f"by_law={json.dumps(by_law, sort_keys=True)}")
    if args.md_out:
        args.md_out.parent.mkdir(parents=True, exist_ok=True)
        args.md_out.write_text(md, encoding="utf-8")
    elif not args.json:
        print(md)
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
    print(summary, file=sys.stderr)
    if errors or (args.strict and advisories):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
