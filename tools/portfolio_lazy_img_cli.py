#!/usr/bin/env python3
"""portfolio_lazy_img_cli.py — loading/priority HINT-VALIDITY auditor (HTML -> MD/JSON).

Wave 387 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md): the
video overhaul adds chapter-strip thumbnails and a 30s-explainer grid per case
study, i.e. many images plus several eager/high hints on one page. Before
writing this tool every image-priority owner in the lane was read; ALL of them
ask "does the right image DECLARE a hint". None asks the next question:
**does the declared hint actually reach the browser, and is it still a hint?**

  * ``scripts/check_html_media.py`` (W58) R2 — past the first N imgs need SOME
    loading attribute.
  * ``scripts/check_img_lazy_cls.py`` (FT5 w345) L1/L2 — lazy PRESENCE + box.
  * ``scripts/check_img_lazy_loading.py`` (W100) L1-L5 — strict below-fold lazy,
    async decode, ordinal-fold LCP risk, hero fetchpriority, lazy box.
  * ``scripts/check_img_loading_attrs.py`` (W113) A1/A2... — attribute VALUE
    legality ({lazy,eager} / {async,sync,sync-omitted}) + reserved-box truth,
    incl. ``loading=""`` -> auto.
  * ``scripts/check_img_lazy_policy.py`` (W200) E1/E2 — eager below-fold BYTE debt.
  * ``tools/check_image_hints.py`` (W360) I1/I2/I3/A1 — ordinal hero lazy,
    missing decoding=async, missing hero fetchpriority, lazy+high contradiction.
  * ``tools/check_img_lazy_policy.py`` (W365) F1-F5 — SIGNAL-based hero (class/id
    semantics) vs the positional fold model.
  * ``scripts/check_hero_media_preload_hint_cli.py`` (W214) — hero <-> <link
    rel=preload> hint join.

NOT OWNED by any of them, and therefore owned here (four laws):

  L1 priority_dilution          a page declares MORE THAN --max-high (default 1)
                                <img fetchpriority="high">. Every incumbent only
                                checks the hero HAS high (W360 I3, W100 L4);
                                none counts them. A priority hint that is applied
                                to everything is no longer a priority hint: the
                                browser has ONE LCP candidate, and N "high"
                                images compete for the same slots, so the hint
                                that exists to accelerate LCP is what delays it.
                                LIVE on the shipped site: site/videos.html
                                declares 3 (measured 2026-12-26).
  L2 inert_source_attribute     loading= / decoding= / fetchpriority= written on
                                <source> or <picture>. Per HTML those elements
                                carry no such content attribute; the hint is read
                                off the <img> that gets selected, so an author
                                who puts ``loading="lazy"`` on the winning
                                <source> believes the image is lazy while the
                                browser loads it eagerly (silent fail-open).
                                Nobody in the lane reads <source>/<picture> at
                                all — every incumbent's scan is an ``<img`` regex.
  L3 priority_shadowed          a DUPLICATE hint attribute on one tag
                                (loading=/decoding=/fetchpriority= twice). HTML
                                keeps the FIRST occurrence and drops subsequent
                                duplicates as a parse error, so the effective
                                value is the first one. Two incumbents build
                                ``dict(attrs)`` from html.parser — a dict keeps
                                the LAST key — so ``<img loading="eager"
                                loading="lazy">`` is audited as lazy while the
                                browser loads it eagerly, and
                                ``<img loading="lazy" loading="eager">`` is
                                audited as eager. The two directions differ in
                                risk: eager→lazy silences a gate (fail-open),
                                lazy→eager raises a finding on a compliant page
                                (false positive). This tool reports the FIRST
                                value (the browser's) and names the direction.
  L4 lazy_on_inlined_source      <img loading="lazy"> whose src is present and
                                is a ``data:`` URI, ``about:blank``, or the empty
                                string. The bytes are already inside the HTML
                                document, so deferral buys zero network savings
                                while the lazy machinery still keeps the picture
                                out of the first paint — pure cost, and it hides
                                a template bug where the lazy attribute was
                                applied to a placeholder. A MISSING src is not
                                counted here (that is W58 R8 unresolved-asset).

Counted, NEVER re-fired (stays with incumbents):
  lazy PRESENCE below the fold (W58 R2 / W100 L1 / W113 / W345 L1) · value
  LEGALITY incl. ``loading=""`` (W113) · box reservation / CLS (W345 L2, W100
  L5, W113 L4-L5) · byte debt of eager assets (W200 E1/E2) · hero-vs-fold
  signals (W360 I1-I3, W365 F1-F5) · preload join (W214) · srcset descriptors
  (W104) · alt + SFW token gate (W98/W99; this tool never reads alt text and
  never fetches a src target).

Input
  --fixture PATH   an HTML file (repeatable, checked in argument order)
  --root DIR       directory globbed recursively for *.html/*.htm (repeatable)
  --max-high N     fetchpriority="high" <img> per page allowed before L1 (>=1)
  At least one --fixture/--root required; otherwise rc 2.

Output
  --format md|json (default md), --json-out PATH. Findings sort by
  (page, line, law, detail) so two runs are byte-identical; no clock, no
  mtime, no network.

Exit codes
  0 clean · 1 findings · 2 input law (zero inputs, unsupported extension,
  unreadable input, --max-high < 1)

Schema: l3-portfolio/lazy-img-policy/v1

Facts this encodes (sources verified 2026-12-26):
  MDN fetchpriority — https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/fetchpriority
  (Baseline "newly available" since 2024-10-29 across Chrome/Edge/Firefox, so a
  high-hint is honoured by the whole fleet, not Chrome-only — the dilution law
  is real everywhere).
  Chrome LCP request discovery — https://developer.chrome.com/docs/performance/insights/lcp-discovery
  MDN img attribute list — https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img
  WHATWG HTML tokenizer, duplicate attribute = parse error, first kept —
  https://html.spec.whatwg.org/multipage/parsing.html#tokenizing
  web.dev lazy-load images and iframes — https://web.dev/learn/performance/lazy-load-images-and-iframe-elements
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/lazy-img-policy/v1"
HINT_ATTRS = ("loading", "decoding", "fetchpriority")
HIGH_KEYWORD = "high"
LAZY_KEYWORD = "lazy"
IMG_TAG = "img"
INERT_TAGS = ("source", "picture")
LAW_ORDER = ("L1", "L2", "L3", "L4")
LAW_TITLES = {
    "L1": "priority_dilution",
    "L2": "inert_source_attribute",
    "L3": "priority_shadowed",
    "L4": "lazy_on_inlined_source",
}
HTML_SUFFIXES = (".html", ".htm")


def is_inlined_src(value: str) -> bool:
    """True when the src costs no extra network request. Written as a predicate,
    not one regex: the obvious pattern with a trailing colon (``about:blank:``)
    silently misses ``about:blank``, which is the real URL."""
    v = (value or "").strip().lower()
    return v == "" or v.startswith("data:") or v.startswith("about:blank")


class Tag:
    """One opening tag with duplicate-preserving attribute reads."""

    __slots__ = ("name", "line", "attrs")

    def __init__(self, name: str, line: int, attrs: list) -> None:
        self.name = name
        self.line = line
        # (lowercase-name, lowercase-value, verbatim-value): hint keywords are
        # ASCII-case-insensitive so comparisons use the lowered value, but src is
        # reported verbatim — base64 payloads are case-sensitive and a lowered
        # evidence string would not match the file.
        self.attrs = [(str(k).lower(),
                       ("" if v is None else str(v)).strip().lower(),
                       ("" if v is None else str(v)).strip())
                      for k, v in attrs]

    def first_raw(self, key: str):
        """Verbatim first value (for evidence strings), None if absent."""
        for k, _low, raw in self.attrs:
            if k == key:
                return raw
        return None

    def first(self, key: str):
        """Browser semantics: the FIRST duplicate wins (spec drops the rest).
        Returns the lowered value — hint keywords are ASCII-case-insensitive."""
        for k, low, _raw in self.attrs:
            if k == key:
                return low
        return None

    def all_of(self, key: str) -> list:
        return [low for k, low, _raw in self.attrs if k == key]

    def all_raw(self, key: str) -> list:
        return [raw for k, _low, raw in self.attrs if k == key]

    def dups(self) -> list:
        """[(attr, lowered occurrences)] for hint attributes written >1 time."""
        out = []
        for a in HINT_ATTRS:
            vals = self.all_of(a)
            if len(vals) > 1:
                out.append((a, vals))
        return out


class Collector(HTMLParser):
    """Collects img/source/picture open tags. script/style bodies are CDATA to
    html.parser, so JS strings that look like markup are never counted."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[Tag] = []

    def handle_starttag(self, tag, attrs):
        if tag in (IMG_TAG,) + INERT_TAGS:
            self.tags.append(Tag(tag, self.getpos()[0], attrs))

    def handle_startendtag(self, tag, attrs):  # <img ... />
        self.handle_starttag(tag, attrs)


def parse_html(text: str) -> list:
    c = Collector()
    try:
        c.feed(text)
        c.close()
    except Exception:  # noqa: BLE001 - a broken page must not abort the audit
        pass
    return c.tags


def audit_page(relp: str, text: str, max_high: int) -> list:
    """All four laws for one document. Findings: dicts with page/law/key/line."""
    findings = []
    tags = parse_html(text)
    imgs = [t for t in tags if t.name == IMG_TAG]

    # L1 — page-level count of effective fetchpriority=high on <img>.
    high_lines = [t.line for t in imgs if t.first("fetchpriority") == HIGH_KEYWORD]
    if len(high_lines) > max_high:
        shown = ", ".join(str(n) for n in high_lines[:5])
        if len(high_lines) > 5:
            shown += ", ..."
        findings.append({
            "page": relp, "law": "L1", "key": LAW_TITLES["L1"],
            "line": high_lines[0],
            "detail": f"{len(high_lines)} <img fetchpriority=\"high\"> on one page "
                      f"(allowed {max_high}) at line(s) {shown}; the browser has one "
                      "LCP candidate, so the hints cancel out",
        })

    # L2 — hint attributes on elements that do not read them.
    for t in tags:
        if t.name not in INERT_TAGS:
            continue
        for a in HINT_ATTRS:
            for raw in t.all_raw(a):
                findings.append({
                    "page": relp, "law": "L2", "key": LAW_TITLES["L2"],
                    "line": t.line,
                    "detail": f"<{t.name}> carries {a}=\"{raw}\": no such attribute "
                              f"exists on <{t.name}> — the browser reads the hint off the "
                              "selected <img>, so the intended behaviour never applies",
                })

    # L3 — duplicate hint attributes: first wins (browser) vs last wins (dict).
    for t in tags:
        for a, vals in t.dups():
            note = ""
            if t.name == IMG_TAG and vals[0] != vals[-1]:
                # Direction matters: a dict read that sees the BROWSER's eager
                # value as lazy silences a below-fold-lazy gate (fail-open);
                # seeing lazy as eager raises a finding on a page that is
                # actually compliant (false positive). Both are wrong.
                risk = ("gate stays silent on a face the browser loads eagerly "
                        "(fail-open)" if vals[0] == "eager" and vals[-1] == "lazy"
                        else "gate fires on a page the browser already defers "
                             "(false positive)" if vals[0] == "lazy" and vals[-1] == "eager"
                        else "verdict depends on which value the gate reads")
                note = f" effective={vals[0]}; a dict(attrs) read sees {vals[-1]} -> {risk}"
            findings.append({
                "page": relp, "law": "L3", "key": LAW_TITLES["L3"],
                "line": t.line,
                "detail": f"<{t.name}> declares {a} {len(vals)} times "
                          f"({', '.join(repr(v) for v in vals)}){note}",
            })

    # L4 — lazy on a source that costs no network.
    for t in imgs:
        if t.first("loading") != LAZY_KEYWORD:
            continue
        src = t.first_raw("src")
        if src is not None and is_inlined_src(src):
            findings.append({
                "page": relp, "law": "L4", "key": LAW_TITLES["L4"],
                "line": t.line,
                "detail": "loading=\"lazy\" on an inlined source"
                          f" (src={src[:32] if src else '<empty>'}): the bytes are already "
                          "in the document, so deferral saves no request and only delays "
                          "paint (a missing src is W58 R8 territory, not counted here)",
            })
    return findings


def census_for(tags: list) -> dict:
    imgs = [t for t in tags if t.name == IMG_TAG]
    return {
        "imgs": len(imgs),
        "media_tags": len([t for t in tags if t.name in INERT_TAGS]),
        "loading_lazy": len([t for t in imgs if t.first("loading") == LAZY_KEYWORD]),
        "loading_eager": len([t for t in imgs if t.first("loading") == "eager"]),
        "fetchpriority_high": len([t for t in imgs if t.first("fetchpriority") == HIGH_KEYWORD]),
        "decoding_sync": len([t for t in imgs if t.first("decoding") == "sync"]),
        "duplicate_hint_tags": len([t for t in tags if t.dups()]),
    }


def iter_inputs(fixtures: list, roots: list) -> list:
    """Deterministic (relp, Path) list: fixtures in argument order, then roots
    sorted, deduped by resolved path."""
    seen = set()
    out = []
    for f in fixtures:
        p = Path(f)
        r = str(p.resolve()) if p.exists() else f
        if r in seen:
            continue
        seen.add(r)
        out.append((f, p))
    for root in roots:
        rd = Path(root)
        files = [q for q in sorted(rd.rglob("*")) if q.is_file()
                 and q.suffix.lower() in HTML_SUFFIXES]
        for q in files:
            r = str(q.resolve())
            if r in seen:
                continue
            seen.add(r)
            out.append((str(q), q))
    return out


def run(fixtures: list, roots: list, max_high: int) -> dict:
    findings = []
    census = {k: 0 for k in ("pages_scanned", "imgs", "media_tags", "loading_lazy",
                             "loading_eager", "fetchpriority_high", "decoding_sync",
                             "duplicate_hint_tags")}
    for relp, path in iter_inputs(fixtures, roots):
        text = path.read_text(encoding="utf-8", errors="replace")
        tags = parse_html(text)
        page = audit_page(relp, text, max_high)
        c = census_for(tags)
        census["pages_scanned"] += 1
        for k, v in c.items():
            census[k] += v
        findings.extend(page)
    findings.sort(key=lambda f: (f["page"], f["line"], f["law"], f["detail"]))
    by_law = {law: 0 for law in LAW_ORDER}
    for f in findings:
        by_law[f["law"]] += 1
    return {"findings": findings, "by_law": by_law, "census": census,
            "max_high": max_high}


def render_md(res: dict, source: str) -> str:
    lines = [f"# Lazy-image / priority-hint audit — {source}",
             f"schema `{SCHEMA}`", "",
             f"pages {res['census']['pages_scanned']} · imgs {res['census']['imgs']} · "
             f"lazy {res['census']['loading_lazy']} · explicit-eager "
             f"{res['census']['loading_eager']} · fetchpriority=high "
             f"{res['census']['fetchpriority_high']} · <source|picture> tags "
             f"{res['census']['media_tags']} · duplicate-hint tags "
             f"{res['census']['duplicate_hint_tags']}",
             f"threshold: max {res['max_high']} high hint(s) per page", "",
             "| law | name | page | line | detail |", "|---|---|---|---|---|"]
    if not res["findings"]:
        lines.append("| — | none | — | — | all hint declarations reach the browser |")
    for f in res["findings"]:
        lines.append(f"| {f['law']} | {f['key']} | {f['page']} | {f['line']} | "
                     f"{f['detail'].replace('|', '\\|')} |")
    lines += ["", "by_law: " + ", ".join(f"{k}={res['by_law'][k]}" for k in LAW_ORDER),
              "", "Counted only (owned elsewhere): below-fold lazy presence (W58 R2 / W100 L1 /",
              "W113 / W345 L1) · value legality (W113) · box reservation (W345 L2 / W100 L5 /",
              "W113 L4-L5) · eager byte debt (W200 E1/E2) · hero signal & preload join",
              "(W360 / W365 / W214)."]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="portfolio_lazy_img_cli.py",
        description="Audit loading=lazy / eager / fetchpriority HINT VALIDITY "
                    "across local HTML fixtures (L1 dilution, L2 inert on "
                    "source|picture, L3 shadowed duplicate, L4 lazy on data:).")
    ap.add_argument("--fixture", action="append", default=[], metavar="PATH")
    ap.add_argument("--root", action="append", default=[], metavar="DIR")
    ap.add_argument("--max-high", type=int, default=1, metavar="N")
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--json-out", metavar="PATH")
    args = ap.parse_args(argv)

    if not args.fixture and not args.root:
        print("input law: pass at least one --fixture or --root", file=sys.stderr)
        return 2
    if args.max_high < 1:
        print(f"input law: --max-high must be >= 1, got {args.max_high}", file=sys.stderr)
        return 2
    for f in args.fixture:
        p = Path(f)
        if not p.exists():
            print(f"input law: no such file: {f}", file=sys.stderr)
            return 2
        if p.suffix.lower() not in HTML_SUFFIXES:
            print(f"input law: unsupported extension (want .html/.htm): {f}",
                  file=sys.stderr)
            return 2
    for r in args.root:
        if not Path(r).is_dir():
            print(f"input law: not a directory: {r}", file=sys.stderr)
            return 2

    try:
        res = run(args.fixture, args.root, args.max_high)
    except OSError as exc:
        print(f"input law: unreadable input: {exc}", file=sys.stderr)
        return 2

    source = ", ".join(args.fixture + args.root) or "-"
    if args.format == "json":
        payload = {"schema_version": SCHEMA, "source": source, "rc_expected":
                   1 if res["findings"] else 0, **res}
        print(json.dumps(payload, sort_keys=True, indent=2))
    else:
        print(render_md(res, source))
    if args.json_out:
        payload = {"schema_version": SCHEMA, "source": source,
                   "rc_expected": 1 if res["findings"] else 0, **res}
        Path(args.json_out).write_text(
            json.dumps(payload, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return 1 if res["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
