#!/usr/bin/env python3
"""port_share_surface_cli.py — W455 share-declaration CONFLICT gate (stdlib, read-only).

SCHEMA l3-portfolio/share-surface-conflicts/v1

WHAT THE STANDING GATES ALREADY OWN (stated so no law is double-owned)
---------------------------------------------------------------------
  * ``check_og_canonical_parity.py`` (W327) — cross-SURFACE parity: og:title vs
    <title>, og:description vs meta description, canonical == og:url ==
    SITE_BASE + relpath, og:image absolute + on disk.
  * ``check_open_graph_meta.py`` (W293) / ``check_og_twitter_meta.py`` (W343) —
    PRESENCE + non-empty of the four share surfaces.
  * ``canonical_url_audit_cli.py`` (W264) K3 — >=2 ``rel=canonical`` in a page.
  * ``check_canonical_https_consistency.py`` (W210) — canonical vs og:url vs
    sitemap ``<loc>`` vs Atom link as CONSOLIDATING channels.
  * ``social_card_declaration_integrity_cli.py`` (W326) — card-type REQUIRED
    attributes; ``port_html_head_doc_cli.py`` (W453) — head document contract.

THE GAP, MEASURED
-----------------
Every incumbent above resolves a surface with a FIRST-MATCH search
(``re.search`` / ``lines["og_url"]``). A page therefore gets an invisible
second declaration of the same surface: whichever scraper's parser wins decides
what the shared card shows. Google states the same failure mode for canonicals
— "When more than one is specified, all rel=canonical links will be ignored"
(5 common mistakes with rel=canonical, 2013-04) — and the identical hazard
applies to ``og:*``/``twitter:*``, which no incumbent counts. Second gap: a
PARITY gate compares surfaces to each other, so consistent garbage passes it —
a template expression or stub host in every share value is "in agreement" and
ships a literal ``{{SITE_BASE}}/og.png`` to the Facebook scraper.

LAWS (errors move rc to 1, advisories never do unless --strict)
---------------------------------------------------------------
  E1 duplicate_surface_conflict  >=2 declarations of one surface whose values
                                  differ AFTER identity normalisation
  E2 alias_split                 one surface declared under BOTH ``property=``
                                  and ``name=`` (platforms disagree on which
                                  attribute is authoritative)
  E3 placeholder_leak            a share value carrying an unresolved template
                                  expression or stub host (parity-satisfiable
                                  garbage this gate alone can see)
  E4 value_blank                 a declared value that is empty once stripped
                                  (attribute present, content blank/whitespace/
                                  entity-only)
  A1 duplicate_surface_identical >=2 byte-identical declarations (template smell)
  A2 surface_outside_head        share declaration outside ``<head>``
  A3 near_equivalent_urls        one surface declared >1x with values differing ONLY
                                  by trailing slash / ``index.html`` / default port /
                                  fragment / query order: the same resource spelled
                                  twice (normalise the emission, do not rewrite it)

Exit codes: 0 clean · 1 findings at error level (or advisory with --strict) ·
2 usage / unreadable input. Deterministic: same bytes in, same report out.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import urlsplit, urlunsplit

SCHEMA = "l3-portfolio/share-surface-conflicts/v1"
ERROR_LAWS = ("E1_duplicate_surface_conflict", "E2_alias_split",
              "E3_placeholder_leak", "E4_value_blank")
ADVISORY_LAWS = ("A1_duplicate_surface_identical", "A2_surface_outside_head",
                 "A3_near_equivalent_urls")
SUPPORTED_LAWS = ERROR_LAWS + ADVISORY_LAWS
LAW_TITLES = {
    "E1_duplicate_surface_conflict": "same surface declared twice with different values",
    "E2_alias_split": "same surface under both property= and name=",
    "E3_placeholder_leak": "share value is an unresolved template or stub host",
    "E4_value_blank": "share value present but blank after stripping",
    "A1_duplicate_surface_identical": "identical surface declared more than once",
    "A2_surface_outside_head": "share declaration outside <head>",
    "A3_near_equivalent_urls": "the same resource declared twice under two spellings",
}

# Surfaces judged. (attr-kind, attribute value) pairs both map to one surface id.
OG_SURFACES = ("og:title", "og:description", "og:url", "og:image", "og:type",
               "og:image:width", "og:image:height", "og:site_name")
TW_SURFACES = ("twitter:card", "twitter:title", "twitter:description",
               "twitter:image", "twitter:site", "twitter:creator", "twitter:url")
CANONICAL = "canonical"

_TAG_RE = re.compile(r"<(meta|link)\b([^>]*)>", re.I)
_ATTR_RE = re.compile(r"""([a-zA-Z:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""")
_HEAD_RE = re.compile(r"<head\b[^>]*>", re.I)
_HEAD_CLOSE_RE = re.compile(r"</head\s*>", re.I)

# Two leak classes. UNIVERSAL ones cannot appear in an honest declaration of
# any kind (unresolved templating). URLISH ones are impossible in a value a
# crawler must resolve, but DO appear in legitimate prose — the real site's
# og:description for the viseme case study quotes ``<video key={clip}>`` on
# purpose, and its case-study title asks "Can Your Judge Make the Same Call
# Twice?". Firing on prose is how an audit gate gets switched off.
_LEAK_UNIVERSAL = (
    re.compile(r"\{\{\s*[\w.\[\]-]+\s*\}\}"),      # jinja / handlebars / nunjucks
    re.compile(r"\$\{[^}]{1,60}\}"),                # JS template literal
    re.compile(r"%(?:[sd]|\(\w+\))"),               # python %-format leftovers
    re.compile(r"\b(TODO|FIXME|XXX|PLACEHOLDER|CHANGEME|TBD)\b"),  # caps only
    re.compile(r"\bYOUR(?:_[A-Z]+|[A-Z]+|[- ][A-Z]+)\b"),          # YOUR-SITE, YOUR DOMAIN
)
_URLISH_LEAKS = (
    re.compile(r"<[a-zA-Z/!]"),                     # markup leaked into an attribute
    re.compile(r"(?i)\bexample\.(?:com|org|net|test)\b"),   # reserved-for-docs host
    re.compile(r"(?i)://(?:localhost|127\.0\.0\.1|0\.0\.0\.0)\b"),
    re.compile(r"(?i)\byour[-_]?(?:domain|site|host|url)\b"),
)
_ENT_ONLY_RE = re.compile(r"^(?:&(?:[a-zA-Z]+|#\d+);|\s)*$")


@dataclass(frozen=True)
class Finding:
    law: str
    where: str
    detail: str


@dataclass
class Decl:
    surface: str
    value: str
    kind: str          # 'property' | 'name' | 'rel'
    line: int
    in_head: bool
    raw: str
    has_attr: bool     # content/href attribute present at all


def parse_attrs(blob: str) -> Dict[str, str]:
    """First spelling of each attribute name wins, like a browser's parser."""
    out: Dict[str, str] = {}
    for m in _ATTR_RE.finditer(blob):
        key = m.group(1).lower()
        out.setdefault(key, next((g for g in m.groups()[1:] if g is not None), ""))
    return out


def surface_of(attrs: Dict[str, str]) -> Optional[Tuple[str, str]]:
    """(surface_id, declaring-attribute-kind) or None when not a share surface."""
    prop = (attrs.get("property") or "").strip().lower()
    name = (attrs.get("name") or "").strip().lower()
    rel = (attrs.get("rel") or "").strip().lower()
    if prop in OG_SURFACES:
        return prop, "property"
    if prop in TW_SURFACES:
        return prop, "property"
    if name in TW_SURFACES:
        return name, "name"
    if name in OG_SURFACES:
        return name, "name"
    if rel and any(t == "canonical" for t in re.split(r"\s+", rel)):
        return CANONICAL, "rel"
    return None


def norm_value(v: str) -> str:
    """Decode entities + collapse whitespace: what a scraper actually reads."""
    return re.sub(r"\s+", " ", html.unescape(v or "")).strip()


def norm_url(v: str) -> str:
    """Identity form of a URL: scheme+host case-folded, default port and a
    trailing slash dropped, index.html folded to '/', fragment dropped,
    query params sorted."""
    s = norm_value(v)
    if not s or re.match(r"^(mailto:|tel:|javascript:|#)", s, re.I):
        return s.lower()
    try:
        p = urlsplit(s if "//" in s else "//" + s)
    except ValueError:
        return s.lower()
    scheme = (p.scheme or "").lower()
    host = (p.netloc or "").lower()
    if host.endswith(":443") and scheme in ("http", "https"):
        host = host[:-4]
    if host.endswith(":80") and scheme == "http":
        host = host[:-4]
    path = p.path or ""
    if path.endswith("/index.html"):
        path = path[: -len("index.html")]
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/") or "/"
    q = "&".join(sorted(x for x in (p.query or "").split("&") if x))
    return urlunsplit((scheme, host, path, q, "")) if scheme else urlunsplit(("", host, path, q, ""))


def head_span(text: str) -> Tuple[int, int]:
    h = _HEAD_RE.search(text)
    if not h:
        return (-1, -1)
    c = _HEAD_CLOSE_RE.search(text, h.end())
    return (h.end(), c.start() if c else len(text))


def collect_decls(text: str) -> List[Decl]:
    hs, he = head_span(text)
    out: List[Decl] = []
    for m in _TAG_RE.finditer(text):
        attrs = parse_attrs(m.group(2))
        got = surface_of(attrs)
        if not got:
            continue
        surface, kind = got
        val_attr = "href" if kind == "rel" else "content"
        raw_val = attrs.get(val_attr)
        has_attr = raw_val is not None
        if raw_val is None:                       # attribute omitted entirely
            raw_val = attrs.get("content" if val_attr == "href" else "href")
            has_attr = raw_val is not None
        out.append(Decl(surface, norm_value(raw_val or ""), kind,
                        text.count("\n", 0, m.start()) + 1,
                        (hs <= m.start() < he) if hs >= 0 else False,
                        raw_val or "", has_attr))
    return out


def _is_url(surface: str, value: str) -> bool:
    """URL-valued surfaces get URL normalisation; text surfaces get text."""
    if surface in ("canonical", "og:url", "og:image", "twitter:image", "twitter:url"):
        return True
    return bool(re.match(r"^(?:https?:)?//", value or "", re.I))


def check_page(path: Path, text: str) -> Tuple[List[Finding], Dict[str, object]]:
    findings: List[Finding] = []
    name = path.name
    decls = collect_decls(text)
    by_surface: Dict[str, List[Decl]] = {}
    for d in decls:
        by_surface.setdefault(d.surface, []).append(d)

    for surface in sorted(by_surface):
        group = by_surface[surface]
        lines = sorted(d.line for d in group)
        for d in group:
            if not d.in_head:
                findings.append(Finding("A2_surface_outside_head", name,
                                        f"{surface} declared at line {d.line}, outside <head>"))
            if not d.has_attr:
                continue                      # attribute omitted: W293/W343 own presence
            if not d.value:
                findings.append(Finding("E4_value_blank", name,
                                        f"{surface} (line {d.line}) declares an empty value"
                                        + (" — entity/whitespace only"
                                           if _ENT_ONLY_RE.match(d.raw) else "")))
                continue
            rx_sets = (("universal", _LEAK_UNIVERSAL),
                       ("url", _URLISH_LEAKS)) if _is_url(surface, d.value) \
                else (("universal", _LEAK_UNIVERSAL),)
            hit = next(((cls, rx) for cls, rx in rx_sets
                        for rx in rx if rx.search(d.value)), None)
            if hit:
                cls, rx = hit
                findings.append(Finding("E3_placeholder_leak", name,
                                        f"{surface} (line {d.line}) value {d.value[:70]!r} is not a "
                                        f"resolvable declaration — {cls} leak /{rx.pattern}/"))
        kinds = {d.kind for d in group if d.kind in ("property", "name")}
        if "property" in kinds and "name" in kinds:
            findings.append(Finding("E2_alias_split", name,
                                    f"{surface} declared under BOTH property= and name= (lines {lines}); "
                                    f"platforms disagree on which attribute is authoritative"))
        vals = [d.value for d in group if d.value]
        if len(vals) < 2:
            continue
        uniq = sorted(set(vals))
        if len(uniq) == 1:
            findings.append(Finding("A1_duplicate_surface_identical", name,
                                    f"{surface} declared {len(vals)}x identically (lines {lines})"))
            continue
        if surface == CANONICAL:
            findings.append(Finding("A1_duplicate_surface_identical", name,
                                    f"canonical declared {len(vals)}x as {uniq} — Google ignores ALL "
                                    f"conflicting canonicals (W264 K3 owns this as an error)"))
            continue
        key = norm_url if _is_url(surface, uniq[0]) else norm_value
        if len({key(v) for v in uniq}) == 1:
            findings.append(Finding("A3_near_equivalent_urls", name,
                                    f"{surface} spelled {uniq} — one resource, {len(uniq)} spellings; "
                                    f"normalise the emission"))
        else:
            findings.append(Finding("E1_duplicate_surface_conflict", name,
                                    f"{surface} declared {len(vals)}x with conflicting values {uniq} "
                                    f"— which card a platform renders depends on its parser"))

    stats: Dict[str, object] = {
        "surfaces": sorted(by_surface),
        "decls": len(decls),
        "missing": [s for s in (CANONICAL, "og:url", "og:description", "og:image")
                    if s not in by_surface],
    }
    return findings, stats


def scan(paths: Sequence[Path]) -> Tuple[List[Tuple[str, Finding]], List[Dict[str, object]]]:
    rows: List[Tuple[str, Finding]] = []
    census: List[Dict[str, object]] = []
    for p in sorted(paths):
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise SystemExit(f"cannot read {p}: {exc}")
        findings, stats = check_page(p, text)
        for f in findings:
            rows.append((str(p), f))
        stats["path"] = str(p)
        census.append(stats)
    return rows, census


def render_md(rows, census, source: str, strict: bool) -> str:
    errs = [f for _, f in rows if f.law.startswith("E")]
    advs = [f for _, f in rows if f.law.startswith("A")]
    L = [f"# Share-surface conflict report — {source}", "",
         f"schema: `{SCHEMA}` · generated: "
         f"{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}", ""]
    L += ["|law|severity|count|what it catches|", "|---|---|---|---|"]
    for law in SUPPORTED_LAWS:
        n = sum(1 for _, f in rows if f.law == law)
        L.append(f"|{law}|{'error' if law.startswith('E') else 'advisory'}|{n}"
                 f"|{LAW_TITLES[law]}|")
    L += ["", f"pages={len(census)} declarations={sum(int(c['decls']) for c in census)} "
              f"errors={len(errs)} advisories={len(advs)}", ""]
    L += ["|page|law|detail|", "|---|---|---|"]
    for path, f in sorted(rows, key=lambda r: (r[0], r[1].law, r[1].where, r[1].detail))[:80]:
        L.append("|%s|%s|%s|" % (Path(path).name, f.law, f.detail.replace("|", "\\|")))
    if not rows:
        L.append("|-|-|no findings|")
    incomplete = [c for c in census if c["missing"]]
    L += ["", "## Absent share surfaces (W293/W343 own presence; listed, not judged)", ""]
    for c in incomplete[:20]:
        L.append(f"- `{c['path']}`: {', '.join(c['missing'])}")
    if not incomplete:
        L.append("- none")
    L += ["", f"strict={strict}", ""]
    return "\n".join(L)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Share-declaration conflict gate (read-only).")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--root", help="directory scanned recursively for *.html")
    g.add_argument("--page", help="one HTML file")
    g.add_argument("--fixture-dir", help="directory of HTML fixtures")
    ap.add_argument("--md", help="write the Markdown report here")
    ap.add_argument("--strict", action="store_true", help="advisories alone fail the gate")
    ap.add_argument("--json", action="store_true", help="machine-readable summary to stdout")
    args = ap.parse_args(argv)

    base = Path(args.root or args.fixture_dir or args.page)
    if args.page:
        paths = [Path(args.page)]
    else:
        if not base.is_dir():
            print(f"not a directory: {base}", file=sys.stderr)
            return 2
        paths = list(base.rglob("*.html"))
        if not paths:
            print(f"no *.html under {base}", file=sys.stderr)
            return 2
    try:
        rows, census = scan(paths)
    except SystemExit as exc:
        print(str(exc), file=sys.stderr)
        return 2
    errs = [f for _, f in rows if f.law.startswith("E")]
    advs = [f for _, f in rows if f.law.startswith("A")]
    rc = 1 if (errs or (args.strict and advs)) else 0
    print(f"pages={len(census)} declarations={sum(int(c['decls']) for c in census)} "
          f"errors={len(errs)} advisories={len(advs)} rc={rc}")
    for _, f in sorted(rows, key=lambda r: (r[0], r[1].law, r[1].detail)):
        print(f"  {'ERROR' if f.law.startswith('E') else 'ADVISORY'} {f.law} [{f.where}] {f.detail}")
    if args.json:
        print(json.dumps({"schema": SCHEMA, "errors": len(errs), "advisories": len(advs),
                          "pages": len(census), "rc": rc}, sort_keys=True))
    if args.md:
        out = Path(args.md)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_md(rows, census, str(base), args.strict), encoding="utf-8")
        print(f"report: {out}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
