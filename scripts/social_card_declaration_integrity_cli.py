#!/usr/bin/env python3
"""social_card_declaration_integrity_cli.py — DECLARATION TRUTH for share cards.

Wave 326 (2026-12-25). Read-only, stdlib-only, deterministic, offline.

WHY THIS EXISTS (the incumbency split, grep- and read-proven 2026-12-25)
-----------------------------------------------------------------------
Presence/completeness of og:title, og:description, og:image, twitter:card and
canonical is ALREADY owned, three times over:

  * W248 scripts/check_social_card_completeness.py — sitemap-scoped C1-C5
    missing/empty per PUBLIC page + X1/X2 cross-page card identity.
  * W293 scripts/check_open_graph_meta.py — all-page presence/non-empty,
    canonical absoluteness (canonical_relative).
  * W343 scripts/check_og_twitter_meta.py — M1 og t/d/img, M2 card value
    validity, M3 image fallback, M4 canonical absolute.
  * Agreement/parity: W170 check_social_card_parity.py (og<->twitter values),
    W327 check_og_canonical_parity.py (og vs title/desc/canonical/sitemap/file),
    W258 check_og_card_parity.py (og:url, og:type, player/app mandates,
    F6 duplicate-surface conflict, A1 large-card-without-ALT).
  * Assets: W249 check_social_card_image_assets.py (A1-A8 bytes/format/
    size/ratio per card type, B1 missing declared pair), W405
    check_og_image_dims.py + scripts/open_graph_image_dims_cli.py (actual
    pixels vs the 1200x630 guideline), W365 tools/check_og_card.py and
    tools/check_og_card_lengths.py (per-file sanity, char caps — note its
    SURFACE_CAPS table caps twitter:image:alt at 420 but NOT og:image:alt).

None of them asks the question this CLI owns: **is each DECLARATION true to
the page it sits on?**  A card can pass every incumbent while lying:

  E1 declared_dims_mismatch  og:image:width/height vs the ACTUAL decoded
       dimensions of the referenced asset. W405/dims_cli judge actual pixels
       against a guideline; W249 B1 / W365 I2 judge the pair's ABSENCE; W365
       I3 only that the hint is a positive integer. No incumbent ever compares
       hint to reality. Grounding: the hints exist so crawlers lay out the
       card before fetching — a wrong hint is reserved space for the wrong
       box (CLS, cropped preview)
       (https://opengraph.to/articles/missing-image-dimensions, cited by W365;
       https://ogp.me/ property table).
  E2 dangling_social_hint    og:image:width / og:image:height / og:image:alt
       carries a value while og:image itself is absent-or-empty: metadata
       describing an image that no card surface declares. W249 B1 only fires
       when og:image IS present (inverse); W258 A1 only fires card-with-image-
       without-alt (inverse again). Nothing judges a hint with no subject.
  E3 placeholder_declaration a required surface present but literally
       unfilled template junk (TODO / lorem ipsum / {{curly}} / example.com
       host in canonical or og:image / "your title" / untitled / changeme).
       Presence checkers count a non-empty placeholder as PASSING; no
       incumbent greps the VALUE for template residue.

  Advisory (never moves rc unless --strict; W262 split):
  A1 same_value_pair         normalized og:title == normalized og:description
         — the card renders two identical rows. W170/W327 only compare
         og<->twitter/canonical, never og:title against its own description.
  A2 orphan_alt              og:image:alt or twitter:image:alt carries a value
         while NEITHER og:image nor twitter:image does — alt text describing
         nothing (W258 A1 is the inverse: image without alt).
  A3 og_image_alt_oversized  og:image:alt > 420 chars — the Open Graph alt
         surface shares X's 420-char cap (https://ogp.me/ og:image:alt "The
         alternative text of the og:image … 420 characters maximum";
         https://twittercard.com/guides/image-alt-text/ "the 420-character
         limit", live 2026-12-25). tools/check_og_card_lengths.py caps
         twitter:image:alt but its SURFACE_CAPS table omits og:image:alt.
  A4 meta_outside_head       an og:/twitter: meta or rel=canonical tag appears
         AFTER the first </head>: WHATWG allows <meta name> in body ONLY for
         application-name / generator / keywords / description — property-
         namespaced OG tags there are invalid markup and head-slicing linters
         (W258 head_of) silently never see them
         (https://html.spec.whatwg.org/multipage/semantics.html#the-meta-element).

COLLECTION LAW (the W325 lesson, applied): every tag is collected by
HTMLParser START TAGS, not a regex over raw text — a `<meta property="og:title"`
inside a <script> template literal is NOT a declaration, and the phantom is
counted in the census instead of satisfying a law. Complete <script>/<style>
rawtext is tracked so phantom social tags are reported (A-census) but never
judged. CPython 86155 (https://github.com/python/cpython/issues/86155):
HTMLParser.close() historically drops an unclosed rawtext buffer — super()
.close() runs FIRST, then the pending body is flushed, so an unterminated
<script> at EOF is still excluded.

Public scope: --sitemap (default site/sitemap.xml when present) selects PUBLIC
pages for the FINDING laws exactly like W248's S0 (any http(s) host, path
only, "/" -> index.html); sitemap-missing pages stay in the census
(`non_public_pages`) and never move rc. With no readable sitemap every page is
treated public (documented fallback, counted).

Dimension probes are DELEGATED to scripts/check_og_image_dims.dims_of via
importlib (the open_graph_image_dims_cli.py W405-reuse precedent, wave 326) —
PNG IHDR / JPEG SOFn / GIF LSD / WebP VP8* / SVG viewBox, no image libraries.
Asset that is missing/undecodable is NOT this CLI's error (W405 G3/G4, W249
A1/A3 own it): E1 is skipped and counted `asset_unjudged`.

CLI:  --root PATH (default site/)  --sitemap PATH  --pattern GLOB
      --out MD  --json-out PATH  --json  --strict  --quiet
Schema: l3-portfolio/social-card-declaration-integrity/v1
Library entry: scan(root, sitemap=None, pattern=None, site_rel_base=None)
              -> payload dict.

rc: 0 clean (advisories tolerated) | 1 findings, or advisories under --strict
    | 2 usage (missing root, not a dir, zero pages matched, --out inside root)
    | 3 banned tree (--root under /home/jonathon/ZWork or /home/jonathon/Probate).

Read-only: never writes inside --root; zero site/* edits; fail-closed on the
banned trees. Deterministic: findings sorted (page, law, kind, line, detail);
zero clock; byte-identical md+json across runs.
"""
from __future__ import annotations

import argparse
import fnmatch
import html
import json
import re
import sys
from importlib import util as _ilu
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote, urlsplit

SCHEMA = "l3-portfolio/social-card-declaration-integrity/v1"

REPO = Path(__file__).resolve().parent.parent
DEFAULT_ROOT = REPO / "site"
BANNED_TREES = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"))

# Surfaces whose PRESENCE this CLI censuses (laws owned by W248/W293/W343 —
# this file must not re-claim them; presence gaps are census rows here).
REQUIRED_SURFACES = ("og:title", "og:description", "og:image",
                     "twitter:card", "canonical")
HINT_SURFACES = ("og:image:width", "og:image:height", "og:image:alt")
ALT_SURFACES = ("og:image:alt", "twitter:image:alt")


# E3 placeholder law — tight token set, lowercase substring tests chosen to
# avoid prose false positives (the W325 data-* lesson: a loose rule on real
# copy manufactures findings). "your title"/"your page"/"your description"
# are template residues, not sentences a portfolio would ship.
_PLACEHOLDER_TOKENS = (
    "todo", "tbd", "fixme", "lorem ipsum", "placeholder", "{{", "}}",
    "changeme", "insert ", "untitled", "your title", "your page title",
    "your description", "xxx",
)
_PLACEHOLDER_HOSTS = ("example.com", "example.org", "example.net",
                      "localhost", "127.0.0.1", "yoursite", "site.example")
# A4 is structural: only og:/twitter: meta and rel=canonical reach
# body_meta, so WHATWG body-allowed names (description, keywords, ...)
# can never fire it.

_URL_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.\-]*:")


def norm(value: str) -> str:
    """Site comparison law (W327/W293): entity-decode + collapse whitespace."""
    return " ".join(html.unescape(value or "").split())


def _banned(root: Path) -> bool:
    for tree in BANNED_TREES:
        try:
            root.relative_to(tree)
            return True
        except ValueError:
            continue
    return False


# ------------------------------------------------------------------ probing

_probe_cache: Dict[str, Optional[Tuple[int, int]]] = {}
_dims_fn = None


def _load_probe():
    """Delegate to W405 dims_of via importlib (open_graph_image_dims_cli
    precedent). Returns None when the probe module is absent — E1 then degrades
    to asset_unjudged, never a false mismatch."""
    global _dims_fn
    if _dims_fn is None:
        mod_path = Path(__file__).resolve().parent / "check_og_image_dims.py"
        if not mod_path.is_file():
            return None
        spec = _ilu.spec_from_file_location("_w405_dims", mod_path)
        if spec is None or spec.loader is None:
            return None
        mod = _ilu.module_from_spec(spec)
        try:
            spec.loader.exec_module(mod)  # type: ignore[union-attr]
        except Exception:
            return None
        _dims_fn = getattr(mod, "dims_of", None)
    return _dims_fn


def actual_dims(path: Path) -> Optional[Tuple[int, int]]:
    key = str(path)
    if key in _probe_cache:
        return _probe_cache[key]
    fn = _load_probe()
    dims: Optional[Tuple[int, int]] = None
    if fn is not None:
        try:
            dims = fn(path)
        except Exception:
            dims = None
    _probe_cache[key] = dims
    return dims


# ---------------------------------------------------------------- collection

class _Collect:
    """HTMLParser start-tag collector (W325 pattern): real nodes only.

    social: property-or-name -> [(line, content)] for meta tags declaring
    og:/twitter: names, plus 'canonical' -> [(line, href)] for link tags.
    phantom: count of social-tag literals inside <script>/<style> rawtext
    or comments (collected from COMPLETE bodies, then regexed).
    """

    _SOCIAL_RE = re.compile(
        r"<meta\b[^>]*?\b(?:property|name)\s*=\s*[\"']"
        r"((?:og|twitter):[^\"']+)[\"'][^>]*?>", re.I)
    _CANON_PHANTOM_RE = re.compile(
        r"<link\b[^>]*?\brel\s*=\s*[\"']canonical[\"'][^>]*?>", re.I)

    def __init__(self) -> None:
        from html.parser import HTMLParser

        class _P(HTMLParser):  # type: ignore[misc]
            def __init__(inner) -> None:
                super().__init__(convert_charrefs=True)
                inner.raw = ""
                inner.in_raw = 0

            def handle_starttag(inner, tag, attrs):
                self.start(tag, dict(attrs), inner.getpos()[0])
                if tag in ("script", "style"):
                    inner.in_raw += 1

            def handle_startendtag(inner, tag, attrs):
                self.start(tag, dict(attrs), inner.getpos()[0])

            def handle_endtag(inner, tag):
                self.end(tag, inner.getpos()[0])
                if tag in ("script", "style") and inner.in_raw:
                    inner.in_raw -= 1
                    self.rawtext += inner.raw
                    inner.raw = ""

            def handle_data(inner, data):
                if inner.in_raw:
                    inner.raw += data

            def handle_comment(inner, data):
                self.rawtext += data

        self._parser_cls = _P
        self.social: Dict[str, List[Tuple[int, str]]] = {}
        self.canonical: List[Tuple[int, str]] = []
        self.body_meta: List[Tuple[int, str]] = []
        self.head_end: Optional[int] = None
        self.rawtext = ""

    def add(self, name: str, line: int, value: str) -> None:
        self.social.setdefault(name.lower(), []).append((line, value))

    def start(self, tag: str, attrs: Dict[str, str], line: int) -> None:
        low = tag.lower()
        if low == "meta":
            name = ""
            for k in ("property", "name"):
                if attrs.get(k):
                    name = attrs[k]
                    break
            nl = name.lower()
            if nl.startswith("og:") or nl.startswith("twitter:"):
                self.add(nl, line, attrs.get("content", ""))
                if self.head_end is not None and line > self.head_end:
                    self.body_meta.append((line, "meta " + nl))
        elif low == "link":
            rel = (attrs.get("rel") or "").lower().split()
            if "canonical" in rel:
                href = attrs.get("href", "")
                self.canonical.append((line, href))
                if self.head_end is not None and line > self.head_end:
                    self.body_meta.append((line, "link canonical"))

    def end(self, tag: str, line: int) -> None:
        if tag.lower() == "head" and self.head_end is None:
            self.head_end = line

    def collect(self, text: str) -> None:
        p = self._parser_cls()
        try:
            p.feed(text)
        except Exception:
            pass
        p.close()  # CPython 86155: flush rawtext AFTER super().close()
        if p.raw:
            self.rawtext += p.raw

    def phantoms(self) -> int:
        n = len(self._SOCIAL_RE.findall(self.rawtext))
        n += len(self._CANON_PHANTOM_RE.findall(self.rawtext))
        return n



def has_value(items: List[Tuple[int, str]]) -> Optional[Tuple[int, str]]:
    """First DECLARATION carrying a non-blank value (presence vs emptiness is
    W293/W343 law; here a whitespace-only surface counts as NO VALUE, matching
    their empty-rule so E2/A2 never fire on an _empty_ image the incumbents
    already report)."""
    for line, v in items:
        if norm(v):
            return (line, v)
    return None


# ------------------------------------------------------------- sitemap scope

def sitemap_public(sitemap: Path) -> Optional[set]:
    if not sitemap.is_file():
        return None
    try:
        text = sitemap.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    locs = set(re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", text, re.I))
    rels = set()
    for loc in locs:
        m = re.match(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://[^/]+/?(.*)$", loc)
        if not m:
            continue
        p = unquote(m.group(1)).strip("/")
        rels.add("index.html" if p == "" else p)
    return rels


# --------------------------------------------------------------------- scan

def _resolve_asset(image_url: str, page_rel: str, root: Path) -> Optional[Path]:
    """Host-independent mapping (dims_cli H1 law): absolute URL path ->
    root/<path>; relative URL -> page directory. data:/other schemes unresolvable."""
    u = image_url.strip()
    if not u or u.startswith("data:"):
        return None
    if _URL_RE.match(u):
        path = urlsplit(u).path
        if not path:
            return None
        cand = root / path.lstrip("/")
    else:
        cand = (root / page_rel).parent / unquote(u)
    try:
        cand.resolve().relative_to(root.resolve())
    except (ValueError, OSError):
        return None
    return cand if cand.is_file() else None


def _pos_int(v: str) -> Optional[int]:
    v = norm(v)
    if re.fullmatch(r"\d+", v):
        n = int(v)
        return n if n > 0 else None
    return None


def scan(root: Path, sitemap: Optional[Path] = None,
         pattern: Optional[str] = None) -> Dict[str, Any]:
    root = Path(root)
    if not root.is_dir():
        raise ValueError(f"root not a directory: {root}")
    pages = sorted(
        p for p in root.rglob("*.html")
        if not any(part.startswith(".") for part in p.parts))
    if pattern:
        pages = [p for p in pages
                 if fnmatch.fnmatch(p.relative_to(root).as_posix(), pattern)]
    if not pages:
        raise ValueError(f"no pages matched under {root}")

    smap = sitemap if sitemap is not None else root / "sitemap.xml"
    public = sitemap_public(smap) if smap else None
    public_rel = public if public is not None else None

    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []

    def add(bucket: List[Dict[str, Any]], page: str, line: int, law: str,
            detail: str, kind: str = "") -> None:
        bucket.append({"page": page, "law": law, "kind": kind, "line": line,
                       "detail": detail})

    census = {"pages_scanned": len(pages), "public_pages": 0,
              "non_public_pages": 0, "sitemap_used": public_rel is not None,
              "surface_unset": {s: 0 for s in REQUIRED_SURFACES},
              "declared_pairs": 0, "hint_no_image": 0, "alt_surfaces": 0,
              "phantom_social_tags": 0, "asset_unjudged": 0,
              "asset_judged": 0, "placeholder_hits": 0, "body_meta_tags": 0}

    for path in pages:
        rel = path.relative_to(root).as_posix()
        is_public = True if public_rel is None else (rel in public_rel)
        if public_rel is not None and not is_public:
            census["non_public_pages"] += 1
            continue
        census["public_pages"] += 1
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            add(findings, rel, 0, "R0 read_error", "page unreadable")
            continue

        col = _Collect()
        col.collect(text)
        ph = col.phantoms()
        census["phantom_social_tags"] += ph

        # presence census (laws owned by W248/W293/W343 — census only here)
        canon = has_value(col.canonical) if col.canonical else None
        for s in REQUIRED_SURFACES:
            got = canon if s == "canonical" else has_value(col.social.get(s, []))
            if got is None:
                census["surface_unset"][s] += 1

        og_img = has_value(col.social.get("og:image", []))
        tw_img = has_value(col.social.get("twitter:image", []))
        w_items = col.social.get("og:image:width", [])
        h_items = col.social.get("og:image:height", [])
        pair = (has_value(w_items), has_value(h_items))
        if all(pair):
            census["declared_pairs"] += 1
        if og_img is None:
            # E2 dangling hints (hint present, subject absent) — judged per
            # hint; a lone og:image:alt with no w/h pair still dangles.
            for surf, items in (("og:image:width", w_items),
                                ("og:image:height", h_items),
                                ("og:image:alt",
                                 col.social.get("og:image:alt", []))):
                hv = has_value(items)
                if hv:
                    add(findings, rel, hv[0], "E2 dangling_social_hint",
                        f"{surf} declares {hv[1]!r} but og:image carries no "
                        "value — metadata with no subject", "dangling_hint")
                    census["hint_no_image"] += 1
        for s in ALT_SURFACES:
            if has_value(col.social.get(s, [])):
                census["alt_surfaces"] += 1

        # E1 declared-vs-actual hint truth
        if all(pair) and og_img:
            asset = _resolve_asset(og_img[1], rel, root)
            dims = actual_dims(asset) if asset else None
            if dims is None:
                census["asset_unjudged"] += 1
            else:
                census["asset_judged"] += 1
                dw, dh = _pos_int(pair[0][1]), _pos_int(pair[1][1])  # type: ignore[index]
                if dw is None or dh is None:
                    add(findings, rel, pair[0][0], "E1 declared_dims_mismatch",  # type: ignore[index]
                        f"hint not a positive integer (w={pair[0][1]!r} "      # type: ignore[index]
                        f"h={pair[1][1]!r}); actual {dims[0]}x{dims[1]} — "     # type: ignore[index]
                        "invalid hint cannot be trusted for layout",
                        "hint_invalid")
                elif (dw, dh) != dims:
                    add(findings, rel, pair[0][0], "E1 declared_dims_mismatch",
                        f"declared {dw}x{dh} but asset {asset.name if asset else '?'} "
                        f"decodes {dims[0]}x{dims[1]} — crawlers reserve the "
                        "wrong box from the hint", "hint_stale")

        # E3 placeholder declarations
        for surf, line, value in (
                ("og:title", *(has_value(col.social.get("og:title", [])) or (0, ""))),
                ("og:description", *(has_value(col.social.get("og:description", [])) or (0, "")))):
            if not line:
                continue
            low = value.lower()
            hit = next((t for t in _PLACEHOLDER_TOKENS if t in low), None)
            if hit:
                add(findings, rel, line, "E3 placeholder_declaration",
                    f"{surf} is template residue {hit!r}: {value[:70]!r}",
                    "placeholder")
                census["placeholder_hits"] += 1
        for surf, got in (("og:image", og_img), ("canonical", canon)):
            if not got:
                continue
            low = got[1].lower()
            hit = next((t for t in _PLACEHOLDER_HOSTS if t in low), None) or \
                next((t for t in ("todo", "placeholder", "{{") if t in low), None)
            if hit:
                add(findings, rel, got[0], "E3 placeholder_declaration",
                    f"{surf} points at placeholder host/token {hit!r}: "
                    f"{got[1][:70]!r}", "placeholder")
                census["placeholder_hits"] += 1

        # A1 same-value pair
        t = has_value(col.social.get("og:title", []))
        d = has_value(col.social.get("og:description", []))
        if t and d and norm(t[1]) and norm(t[1]) == norm(d[1]):
            add(advisories, rel, t[0], "A1 same_value_pair",
                f"og:title == og:description ({norm(t[1])[:60]!r}) — the card "
                "renders two identical rows", "dup_value")

        # A2 orphan alt — twitter side only: og:image:alt with no og:image
        # is E2's finding (dangling hint); a pair never reports twice.
        img_any = og_img or tw_img
        if not img_any:
            alt_v = has_value(col.social.get("twitter:image:alt", []))
            if alt_v:
                add(advisories, rel, alt_v[0], "A2 orphan_alt",
                    "twitter:image:alt carries alt text while neither "
                    "og:image nor twitter:image declares an image",
                    "orphan_alt")

        # A3 og:image:alt 420-char cap
        oa = has_value(col.social.get("og:image:alt", []))
        if oa and len(norm(oa[1])) > 420:
            add(advisories, rel, oa[0], "A3 og_image_alt_oversized",
                f"og:image:alt is {len(norm(oa[1]))} chars; the cap is 420 "
                "(ogp.me; X truncates) — platform drops the tail",
                "alt_oversized")

        # A4 meta outside head
        if col.body_meta:
            census["body_meta_tags"] += len(col.body_meta)
            for line, label in col.body_meta:
                add(advisories, rel, line, "A4 meta_outside_head",
                    f"{label} declared after </head> — WHATWG forbids "
                    "property-namespaced meta in body; head-slicing linters "
                    "never see it", "placement")

        if ph:
            add(advisories, rel, 0, "A0 phantom_social_tags",
                f"{ph} social tag literal(s) live in <script>/<style>/comment "
                "rawtext — collected for census, judged by nothing (W325 law)",
                "phantom")

    findings.sort(key=lambda f: (f["page"], f["law"], f["kind"], f["line"],
                                 f["detail"]))
    advisories.sort(key=lambda f: (f["page"], f["law"], f["kind"], f["line"],
                                   f["detail"]))
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    by_adv: Dict[str, int] = {}
    for f in advisories:
        by_adv[f["law"]] = by_adv.get(f["law"], 0) + 1

    return {
        "schema": SCHEMA,
        "root": str(root),
        "census": census,
        "findings": findings,
        "advisories": advisories,
        "by_law": by_law,
        "by_advisory": by_adv,
        "clean": not findings,
    }


# -------------------------------------------------------------------- render

def render_md(payload: Dict[str, Any]) -> str:
    c = payload["census"]
    out = [
        "# Social-card declaration integrity (`l3-portfolio/social-card-declaration-integrity/v1`)",
        "",
        f"- root: `{payload['root']}` · pages scanned {c['pages_scanned']} · "
        f"public {c['public_pages']} · non-public (census-excluded) "
        f"{c['non_public_pages']} · sitemap scoping "
        f"{'on' if c['sitemap_used'] else 'off (no sitemap)'}",
        f"- FINDINGS {len(payload['findings'])} · advisories "
        f"{len(payload['advisories'])} · "
        f"by_law `{json.dumps(payload['by_law'], sort_keys=True)}` · "
        f"by_advisory `{json.dumps(payload['by_advisory'], sort_keys=True)}`",
        "- presence census (unset per public page): "
        + ", ".join(f"{k}={v}" for k, v in sorted(c["surface_unset"].items())),
        f"- declared pairs {c['declared_pairs']} · hints w/o image "
        f"{c['hint_no_image']} · alt surfaces {c['alt_surfaces']} · asset "
        f"judged {c['asset_judged']} · asset unjudgable {c['asset_unjudged']} "
        f"· placeholder hits {c['placeholder_hits']} · phantom social tags "
        f"{c['phantom_social_tags']} · body-meta tags {c['body_meta_tags']}",
        "",
    ]
    out.append("## Findings")
    out.append("")
    if not payload["findings"]:
        out.append("_none_")
    else:
        out.append("| page | law | line | detail |")
        out.append("|---|---|---|---|")
        for f in payload["findings"]:
            out.append(f"| {f['page']} | {f['law']} | {f['line']} | "
                       f"{f['detail'].replace('|', '\\|')} |")
    out += ["", "## Advisories", ""]
    if not payload["advisories"]:
        out.append("_none_")
    else:
        out.append("| page | law | line | detail |")
        out.append("|---|---|---|---|")
        for f in payload["advisories"]:
            out.append(f"| {f['page']} | {f['law']} | {f['line']} | "
                       f"{f['detail'].replace('|', '\\|')} |")
    out.append("")
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="social_card_declaration_integrity_cli.py",
        description="Read-only social-card DECLARATION TRUTH auditor "
                    "(hint-vs-actual, dangling hints, placeholder values, "
                    "same-value pairs, orphan alt, alt cap, body placement).")
    ap.add_argument("--root", default=str(DEFAULT_ROOT))
    ap.add_argument("--sitemap", default=None)
    ap.add_argument("--pattern", default=None)
    ap.add_argument("--out", default=None, help="write Markdown here (never inside --root)")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true",
                    help="advisories move rc")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if _banned(root.resolve()):
        print(f"REFUSED: --root under banned tree {root}", file=sys.stderr)
        return 3
    try:
        smap = Path(args.sitemap) if args.sitemap else None
        payload = scan(root, sitemap=smap, pattern=args.pattern)
    except ValueError as e:
        print(f"usage error: {e}", file=sys.stderr)
        return 2

    md = render_md(payload)
    if args.out:
        outp = Path(args.out)
        try:
            if outp.resolve().relative_to(root.resolve()):
                print("usage error: --out inside --root", file=sys.stderr)
                return 2
        except ValueError:
            pass
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(md, encoding="utf-8")
    if args.json_out:
        jp = Path(args.json_out)
        try:
            if jp.resolve().relative_to(root.resolve()):
                print("usage error: --json-out inside --root", file=sys.stderr)
                return 2
        except ValueError:
            pass
        jp.parent.mkdir(parents=True, exist_ok=True)
        jp.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n",
                      encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=1, sort_keys=True))
    elif not args.quiet:
        print(md)

    c = payload["census"]
    if payload["findings"]:
        return 1
    if args.strict and (payload["advisories"]
                        or c["phantom_social_tags"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
