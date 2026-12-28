#!/usr/bin/env python3
"""port_og_effective_decl_cli.py — the share card as a crawler actually sees it (W465).

Read-only, stdlib-only, deterministic (no clock, no network). Parses every HTML
page under --root with the real HTML tokenizer (`html.parser`) and audits the
og:/twitter:/canonical surfaces a social crawler will actually read — not the
strings a regex scan happens to find.

WHY THIS AXIS — measured against the incumbents in this repo:
  scripts/check_social_card_completeness.py (W248) — sitemap-scoped C1-C3
    presence/missing/empty via a raw-text regex. It returns a value for an
    og:image that lives only inside an HTML comment (verified by execution:
    `surface_value(text, 'og_image')` -> ('https://x/y.png', 1) for a
    commented-out tag), so a page can pass it while posting a blank card.
  scripts/check_og_canonical_parity.py (W327) — P1/P2/P3/P5 parity via
    `pattern.search` on the raw text: the FIRST textual match wins, so a
    stale commented-out og:title above the live one is the string it
    compares against <title>. It also reads an og:title emitted inside a
    <script> string (verified: extract() -> 'Sneaky' from document.write).
  scripts/check_open_graph_meta.py (W293) / check_og_twitter_meta.py (W343)
    / canonical_url_audit_cli.py (W264) / check_og_card_parity.py (W258) —
    all raw-text regex too; none distinguish a live element from a comment,
    a script string, or a <template> fragment.
  scripts/check_og_asset_declaration_parity.py (W204) / check_og_image_dims.py
    (W405) / check_social_card_image_assets.py (W249) — asset bytes/dims/MIME
    truth of the og:image URL itself; they never ask whether the tag is live.
  scripts/og_jsonld_parity_cli.py (W330) — og <-> JSON-LD cross-namespace.
Nothing here answers the overhaul's real question: after the video-overhaul
injectors (check_video_meta_parity.py --inject, build_h3_social_gallery.py)
rewrite head blocks, does the card a crawler scrapes still match the page?
A commented-out old og:image above a new live one, a document.write'd card,
a `{{PAGE_TITLE}}` template token that never rendered — all pass every
incumbent and all post a broken card. The Open Graph protocol places the
tags in <head> and gives the FIRST tag preference on conflicts (ogp.me),
so declaration position and liveness are the law, not just presence.

Laws (findings; each moves rc to 1):
  E1 surface_phantom_only  a required surface (og:title, og:description,
                           og:image, canonical) appears in the raw text but
                           ONLY inside a comment / <script> / <style> /
                           <template> — no live element anywhere. Crawlers
                           see nothing; every regex incumbent counts it.
  E2 stale_shadow          the same surface has a phantom declaration
                           EARLIER in the document than its first live one
                           with a DIFFERENT value, so raw-first-match tools
                           (W327 extract, W248 surface_value) read the stale
                           string. Equal values -> advisory A1 instead.
  E3 placeholder_value     a LIVE declaration carries an unrendered template
                           token or filler: {{...}}, ${...}, %s, TODO, TBD,
                           CHANGEME, FIXME, example.com, your-domain, lorem,
                           Untitled, null, undefined, or the property name
                           itself. Non-empty, so W248/W293 pass it.
  E4 canonical_ogurl_effective_mismatch
                           the LIVE first-wins canonical and LIVE first-wins
                           og:url disagree (trailing-slash / host-case /
                           index.html normalisation applied). Computed on
                           live values only, so a phantom canonical cannot
                           poison the comparison the way it poisons W327 P3.
Advisories (rc-neutral unless --strict):
  A1 identical_leftover    phantom + live with the SAME value: dead markup,
                           harmless but the old copy should be deleted.
  A2 declaration_outside_head
                           a live og:/twitter:/canonical element sits in
                           <body> with no head twin. The spec places the
                           tags in <head>; scrapers read head first.
  A3 double_encoded_value  a live value still contains `&amp;` after one
                           unescape pass — the source double-encoded it, so
                           URLs with query params fetch wrong.

Input laws (rc 2): --root missing / not a directory, --page escaping --root,
zero HTML pages, unreadable page. --page audits exactly those pages (still
under --root). --strict promotes advisories to findings. --json-out /
--md-out write the bundle; stdout prints the JSON report.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/og-effective-decl/v1"
DEFAULT_BASE_URL = "https://jonathonhendersonphd.com"

# Surfaces audited for liveness. canonical is a <link rel=canonical>.
REQUIRED_SURFACES = ("og:title", "og:description", "og:image", "canonical")
# Every surface tracked for shadow/placeholder/outside-head laws.
TRACKED_PREFIXES = ("og:", "twitter:")

_PLACEHOLDER_STRUCT = [
    re.compile(r"\{\{.*?\}\}"),          # {{PAGE_TITLE}} / {{ og.image }}
    re.compile(r"\$\{.*?\}"),            # ${title}
    re.compile(r"%s|%\([^)]+\)s"),        # %s / %(title)s
    re.compile(r"<%=\s*[^>]+%>"),        # <%= title %> (ERB)
]
# Filler WORDS. Only conclusive when the whole value is token-shaped: the
# live site's og:image:alt prose ("...prompt placeholder audit...") is a
# real card value, and word-matching it produced a false E3 (W465).
_PLACEHOLDER_WORDS = [
    re.compile(r"\b(TODO|TBD|CHANGEME|FIXME|PLACEHOLDER|REPLACEME)\b", re.I),
    re.compile(r"\b(example\.com|yourdomain|your-domain|your-site)\b", re.I),
    re.compile(r"\b(lorem ipsum|untitled|placeholder)\b", re.I),
    re.compile(r"^(null|undefined|none|n/a|tbd)$", re.I),
]
_TOKEN_SHAPED_MAX_LEN = 64
_TOKEN_SHAPED_MAX_WORDS = 6
# Phantom-region text scan: a meta/link tag string inside comment/script/
# style/template raw text. Attribute order both ways, like the incumbents.
_PHANTOM_META_RE = re.compile(
    r'<meta\b[^>]*\b(?:property|name)=["\']([^"\']+)["\'][^>]*'
    r'\bcontent=["\']([^"\']*)["\']', re.I)
_PHANTOM_META_RE2 = re.compile(
    r'<meta\b[^>]*\bcontent=["\']([^"\']*)["\'][^>]*'
    r'\b(?:property|name)=["\']([^"\']+)["\']', re.I)
_PHANTOM_LINK_RE = re.compile(
    r'<link\b[^>]*\brel=["\']canonical["\'][^>]*\bhref=["\']([^"\']*)["\']', re.I)
_PHANTOM_LINK_RE2 = re.compile(
    r'<link\b[^>]*\bhref=["\']([^"\']*)["\'][^>]*\brel=["\']canonical["\']', re.I)


def norm(value: str) -> str:
    """Whitespace-collapse + entity-unescape, like the incumbent norm law."""
    return re.sub(r"\s+", " ", html.unescape(value)).strip()


def is_placeholder(value: str) -> bool:
    """True when a live value is an unrendered template token / filler.

    Two tiers: structural tokens ({{x}}, ${x}, %s, <%= x %>) are
    conclusive anywhere in the value; filler WORDS only count when the
    whole value is token-shaped (short, few words), so real card prose
    that merely mentions the word is not flagged.
    """
    v = norm(value)
    if not v:
        return False
    if any(p.search(v) for p in _PLACEHOLDER_STRUCT):
        return True
    token_shaped = (len(v) <= _TOKEN_SHAPED_MAX_LEN
                    and len(v.split()) <= _TOKEN_SHAPED_MAX_WORDS)
    if token_shaped and any(p.search(v) for p in _PLACEHOLDER_WORDS):
        return True
    # The property name itself as the value: content="og:title".
    return v.lower() in ("og:title", "og:description", "og:image",
                         "og:url", "canonical")


def norm_url(value: str) -> str:
    """Normalise a URL for parity: lowercase scheme+host, drop a trailing
    slash on a bare directory, and map `/x/index.html` to `/x/` (the
    canonical law shared with W327's expected_canonical). Query and
    fragment are preserved — a canonical with a query is still a mismatch
    against a query-less og:url, and that is what E4 wants to say."""
    v = norm(value)
    m = re.match(r"^([a-z][a-z0-9+.-]*)://([^/?#]+)(.*)$", v, re.I)
    if not m:
        return v
    scheme, host, rest = m.group(1).lower(), m.group(2).lower(), m.group(3)
    if rest.endswith("/index.html"):
        rest = rest[: -len("index.html")]
    if rest in ("", "/"):
        rest = "/"
    elif len(rest) > 1 and rest.endswith("/") and "?" not in rest and "#" not in rest:
        rest = rest[:-1]
    return f"{scheme}://{host}{rest}"


class Decl:
    """One declaration occurrence: a live element or a phantom text match."""

    __slots__ = ("key", "value", "kind", "region", "line", "seq")

    def __init__(self, key: str, value: str, kind: str, region: str,
                 line: int, seq: int) -> None:
        self.key = key          # og:title / og:description / canonical ...
        self.value = value      # raw content/href (parser-unescaped for live)
        self.kind = kind        # "live" | "phantom"
        self.region = region    # head | body | comment | script | style | template
        self.line = line
        self.seq = seq          # document order across live + phantom

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return (f"Decl({self.key!r}, {self.value!r}, {self.kind}, "
                f"{self.region}, L{self.line}, #{self.seq})")


class CardParser(HTMLParser):
    """Collects live meta/link elements and phantom tag strings in raw text.

    Live = a real starttag event (HTMLParser only fires those for actual
    elements; comments go to handle_comment, script/style/template text to
    handle_data). Region is tracked from <head>/<body> boundaries; a
    declaration before <body> is treated as head (some templates omit
    <head> entirely and put metas straight under <html>).
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.decls: List[Decl] = []
        self._seq = 0
        self._in_head = False
        self._in_body = False
        self._in_script = False
        self._in_style = False
        self._in_template = False

    def _next_seq(self) -> int:
        self._seq += 1
        return self._seq

    def _region(self) -> str:
        if self._in_script:
            return "script"
        if self._in_style:
            return "style"
        if self._in_template:
            return "template"
        if self._in_body:
            return "body"
        return "head"

    def _add(self, key: str, value: str, kind: str, region: str) -> None:
        line, _ = self.getpos()
        self.decls.append(Decl(key, value, kind, region, line, self._next_seq()))

    def _scan_phantom_text(self, text: str, region: str) -> None:
        for m in _PHANTOM_META_RE.finditer(text):
            self._add(m.group(1).lower(), m.group(2), "phantom", region)
        for m in _PHANTOM_META_RE2.finditer(text):
            self._add(m.group(2).lower(), m.group(1), "phantom", region)
        for m in _PHANTOM_LINK_RE.finditer(text):
            self._add("canonical", m.group(1), "phantom", region)
        for m in _PHANTOM_LINK_RE2.finditer(text):
            self._add("canonical", m.group(1), "phantom", region)

    # -- element events -------------------------------------------------
    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        tag = tag.lower()
        if tag == "head":
            self._in_head = True
        elif tag == "body":
            self._in_body = True
        elif tag == "script":
            self._in_script = True
        elif tag == "style":
            self._in_style = True
        elif tag == "template":
            self._in_template = True
        if tag == "meta":
            self._handle_meta(attrs)
        elif tag == "link":
            self._handle_link(attrs)

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        # Self-closing <meta .../> and <link .../> — same handling.
        if tag.lower() == "meta":
            self._handle_meta(attrs)
        elif tag.lower() == "link":
            self._handle_link(attrs)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "head":
            self._in_head = False
        elif tag == "script":
            self._in_script = False
        elif tag == "style":
            self._in_style = False
        elif tag == "template":
            self._in_template = False

    def handle_comment(self, data: str) -> None:
        self._scan_phantom_text(data, "comment")

    def handle_data(self, data: str) -> None:
        region = self._region()
        if region in ("script", "style", "template") and "<meta" in data.lower() \
                or region in ("script", "style", "template") and "<link" in data.lower():
            self._scan_phantom_text(data, region)

    # -- declaration extraction -----------------------------------------
    def _handle_meta(self, attrs: List[Tuple[str, Optional[str]]]) -> None:
        amap = {k.lower(): (v or "") for k, v in attrs}
        key = (amap.get("property") or amap.get("name") or "").strip().lower()
        if not key or not key.startswith(TRACKED_PREFIXES):
            return
        if "content" not in amap:
            return
        # <template> content parses as real starttags but lives in a
        # DocumentFragment — no crawler reads it as the card.
        kind, region = ("phantom", "template") if self._in_template \
            else ("live", self._region())
        self._add(key, amap["content"], kind, region)

    def _handle_link(self, attrs: List[Tuple[str, Optional[str]]]) -> None:
        amap = {k.lower(): (v or "") for k, v in attrs}
        if "canonical" not in amap.get("rel", "").lower().split():
            return
        if "href" not in amap:
            return
        kind, region = ("phantom", "template") if self._in_template \
            else ("live", self._region())
        self._add("canonical", amap["href"], kind, region)


def _finding(page: str, law: str, kind: str, line: int, detail: str,
             value: str = "") -> Dict[str, object]:
    return {"page": page, "law": law, "kind": kind, "line": line,
            "detail": detail, "value": value}


def audit_text(text: str, rel: str) -> Tuple[List[Dict[str, object]],
                                              List[Dict[str, object]],
                                              Dict[str, int]]:
    """Audit one page's text. Returns (findings, advisories, census)."""
    parser = CardParser()
    parser.feed(text)
    parser.close()
    decls = parser.decls
    findings: List[Dict[str, object]] = []
    advisories: List[Dict[str, object]] = []
    census: Dict[str, int] = {
        "live_declarations": 0, "phantom_declarations": 0,
        "required_live": 0, "required_phantom_only": 0,
    }
    for d in decls:
        if d.kind == "live":
            census["live_declarations"] += 1
        else:
            census["phantom_declarations"] += 1

    by_key: Dict[str, List[Decl]] = {}
    for d in decls:
        by_key.setdefault(d.key, []).append(d)

    # E1 / E2 / E3 / A1 / A2 / A3 — per surface.
    for key in sorted(by_key):
        group = sorted(by_key[key], key=lambda d: d.seq)
        live = [d for d in group if d.kind == "live"]
        phantom = [d for d in group if d.kind == "phantom"]
        head_live = [d for d in live if d.region == "head"]

        if key in REQUIRED_SURFACES:
            census["required_live"] += 1 if head_live else 0
            if phantom and not live:
                census["required_phantom_only"] += 1
                first = phantom[0]
                findings.append(_finding(
                    rel, "E1", "surface_phantom_only", first.line,
                    f"{key} appears only inside a {first.region} "
                    f"(no live element) — crawlers see no {key}; "
                    f"regex incumbents count it present",
                    value=norm(first.value)))
            elif phantom and live:
                first_phantom = phantom[0]
                first_live = live[0]
                if first_phantom.seq < first_live.seq \
                        and norm(first_phantom.value) != norm(first_live.value):
                    findings.append(_finding(
                        rel, "E2", "stale_shadow", first_phantom.line,
                        f"{key}: phantom {first_phantom.region} value "
                        f"{norm(first_phantom.value)!r} precedes the live "
                        f"value {norm(first_live.value)!r} — raw-first-match "
                        f"tools read the stale string",
                        value=norm(first_phantom.value)))
                elif norm(first_phantom.value) == norm(first_live.value):
                    advisories.append(_finding(
                        rel, "A1", "identical_leftover", first_phantom.line,
                        f"{key} declared identically in a {first_phantom.region} "
                        f"and live — dead markup, delete the leftover",
                        value=norm(first_phantom.value)))

        # E3 placeholder — live values only.
        for d in live:
            if is_placeholder(d.value):
                findings.append(_finding(
                    rel, "E3", "placeholder_value", d.line,
                    f"live {key} value {norm(d.value)!r} is an unrendered "
                    f"template token / filler, not a card value",
                    value=norm(d.value)))
            # A3 double-encoded.
            if "&amp;" in d.value or "&#38;" in d.value.lower():
                advisories.append(_finding(
                    rel, "A3", "double_encoded_value", d.line,
                    f"live {key} value {norm(d.value)!r} still contains "
                    f"'&amp;' after one unescape — source double-encoded it",
                    value=norm(d.value)))

        # A2 body-zone declaration with no head twin.
        if not head_live:
            for d in live:
                if d.region == "body":
                    advisories.append(_finding(
                        rel, "A2", "declaration_outside_head", d.line,
                        f"live {key} is declared in <body> with no <head> "
                        f"twin — the spec places card tags in <head>",
                        value=norm(d.value)))
                    break

    # E4 — live first-wins canonical vs live first-wins og:url.
    canon = [d for d in by_key.get("canonical", []) if d.kind == "live"]
    ogurl = [d for d in by_key.get("og:url", []) if d.kind == "live"]
    if canon and ogurl:
        if norm_url(canon[0].value) != norm_url(ogurl[0].value):
            findings.append(_finding(
                rel, "E4", "canonical_ogurl_effective_mismatch", canon[0].line,
                f"live canonical {norm(canon[0].value)!r} != live og:url "
                f"{norm(ogurl[0].value)!r} (live first-wins values)",
                value=norm(canon[0].value)))

    findings.sort(key=lambda f: (f["law"], f["line"], f["kind"]))
    advisories.sort(key=lambda a: (a["law"], a["line"], a["kind"]))
    return findings, advisories, census


def iter_pages(root: Path, pages: List[str]) -> Tuple[List[Path], Optional[str]]:
    """Resolve the page set. Returns (pages, input-law error or None)."""
    if not root.is_dir():
        return [], f"--root {root} is not a directory"
    if pages:
        out: List[Path] = []
        for p in pages:
            target = (root / p).resolve()
            if target != root.resolve() and root.resolve() not in target.parents:
                return [], f"--page {p} escapes --root"
            if not target.is_file():
                return [], f"--page {p} is not a file under --root"
            out.append(target)
        return sorted(out), None
    found = sorted(root.rglob("*.html"))
    if not found:
        return [], f"no HTML pages under --root {root}"
    return found, None


def run(root: Path, pages: List[str]) -> Tuple[Dict[str, object], Optional[str]]:
    selected, err = iter_pages(root, pages)
    if err:
        return {}, err
    all_findings: List[Dict[str, object]] = []
    all_advisories: List[Dict[str, object]] = []
    total_census = {"live_declarations": 0, "phantom_declarations": 0,
                    "required_live": 0, "required_phantom_only": 0}
    for page in selected:
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            return {}, f"unreadable page {page}: {exc}"
        rel = str(page.relative_to(root)) if page.is_relative_to(root) \
            else str(page)
        f, a, c = audit_text(text, rel)
        all_findings.extend(f)
        all_advisories.extend(a)
        for k in total_census:
            total_census[k] += c[k]
    all_findings.sort(key=lambda x: (x["page"], x["law"], x["line"]))
    all_advisories.sort(key=lambda x: (x["page"], x["law"], x["line"]))
    result: Dict[str, object] = {
        "schema": SCHEMA,
        "root": str(root),
        "pages_scanned": len(selected),
        "census": total_census,
        "findings": all_findings,
        "advisories": all_advisories,
    }
    return result, None


def render_md(result: Dict[str, object]) -> str:
    lines = [
        f"# W465 — OG effective-declaration audit ({result['root']})",
        "",
        f"Schema `{SCHEMA}`. Pages scanned: {result['pages_scanned']}. "
        f"Findings: {len(result['findings'])}; advisories: "
        f"{len(result['advisories'])}.",
        "",
        "## Findings",
        "",
    ]
    if not result["findings"]:
        lines.append("None — every required surface is a live head element "
                     "and the live canonical/og:url pair agrees.")
    for f in result["findings"]:
        lines.append(f"- **{f['law']} {f['kind']}** `{f['page']}:{f['line']}` "
                     f"— {f['detail']}")
    lines += ["", "## Advisories", ""]
    if not result["advisories"]:
        lines.append("None.")
    for a in result["advisories"]:
        lines.append(f"- **{a['law']} {a['kind']}** `{a['page']}:{a['line']}` "
                     f"— {a['detail']}")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="site",
                    help="HTML tree to audit (default: site)")
    ap.add_argument("--page", action="append", default=[],
                    help="audit exactly this page under --root (repeatable)")
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL,
                    help="site base URL (context only; parity is live-vs-live)")
    ap.add_argument("--strict", action="store_true",
                    help="promote advisories to findings for the exit code")
    ap.add_argument("--json-out", default="",
                    help="write the JSON report to this path")
    ap.add_argument("--md-out", default="",
                    help="write the Markdown report to this path")
    args = ap.parse_args(argv)

    root = Path(args.root)
    result, err = run(root, args.page)
    if err:
        print(f"input law: {err}", file=sys.stderr)
        return 2
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(result, indent=2) + "\n",
                                       encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(result), encoding="utf-8")
    print(json.dumps(result, indent=2))
    n = len(result["findings"])
    m = len(result["advisories"])
    return 1 if (n or (args.strict and m)) else 0


if __name__ == "__main__":
    raise SystemExit(main())
