#!/usr/bin/env python3
"""port_showcase_card_cta_cli.py — showcase CARD CTAs: broken internal
hrefs, unusable labels, duplicate deep-dive targets (W464).

Read-only, stdlib-only, deterministic (no clock, no network). Parses every
HTML page under --root, finds CARD regions (any element whose class carries
the token `card` or `bento`, e.g. `explainer-card`, `class="card reveal"`,
`bento accent-cy`), tracks the live element stack so each card ends where
its element closes, and audits every internal ``<a href>`` inside each card
as the card's CTA surface — plus the card affordance itself when the card
is JS-clickable (`role=button` / `tabindex`) with no anchor.

WHY THIS AXIS — measured against the incumbents in this repo:
  scripts/check_internal_links.py (W282) — every href/src/poster on disk,
    page-scoped. It knows `/case-studies/x.html` resolves; it has NO concept
    of a card, so a deep-dive CTA that points back at the page you are
    already on (a self-loop that silently does nothing) is a VALID link to
    it, and two cards announcing the SAME deep dive is invisible.
  scripts/internal_link_anchor_integrity_cli.py (W325) — ref authenticity +
    fragments (B3/E3); also card-blind.
  scripts/check_accessibility_labels.py (W326) — A4 control_label_missing
    accumulates names for <a>/<button> TAGS only. A JS-clickable
    `<article role="button" tabindex="0">` showcase card (the bento grid on
    site/index.html: 8 such articles, 0 anchors inside each) is outside its
    law set; W349 covers dangling labelledby on such nodes, not unnamed.
  scripts/check_flagship_explainer_coverage.py (W344) — the 12 named flagship
    targets only; never audits non-flagship cards, never compares two cards'
    targets, never reads CTA text.
  scripts/check_demo_links_summary.py (W428) — case-study demo/repo hrefs.
Nothing here answers: does each CTA inside each card LAND on a different
real HTML route, is its name usable by a keyboard/screen-reader user, and
does an anchorless clickable card at least have a name? That is exactly what
PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md keeps adding: 30s explainers +
click-to-open Deep Dives, i.e. more cards, more CTAs, more chances two cards
open the same panel or a CTA opens nothing.

Laws (findings; each moves rc to 1):
  C1 cta_broken_target     an internal card href that resolves to no file
                           under --root (relative to the page dir;
                           `/`-anchored to root). CTA-scoped twin of W282,
                           reported per card with id/class/line for triage.
  C2 cta_target_not_html   the href lands on an existing non-.html/.htm file
                           AND the CTA label claims a page (deep dive / case
                           study / read / guide / walkthrough / audit / …).
                           Media CTAs (Watch MP4 -> .mp4) are the video
                           galleries' design, W325's media-fragment stance;
                           an asset under a label that claims neither page
                           nor media is advisory A3, not a finding.
  C3 cta_self_link         the CTA resolves to the page hosting it — the
                           "Open Deep Dive" button that re-opens the current
                           page. Valid to every file-existence checker; dead
                           as a call-to-action.
  C4 cta_label_unusable    accumulated accessible name (text nodes, non-empty
                           alt on a descendant <img>, aria-label override per
                           the W3C accname step 2F —
                           https://www.w3.org/WAI/ARIA/apg/practices/names-
                           and-descriptions/ ; entities unescaped, decorative
                           arrows/punct stripped) is empty, glyph-only, or
                           boilerplate (here / click here / more / read more /
                           learn more / link / details / this / open) —
                           WCAG 2.4.6.
  C5 duplicate_cta_target  two DISTINCT cards expose the exact same DOOR —
                           same normalised route AND same #fragment AND same
                           label (first card wins): copy-pasted cards that
                           both open one deep dive. Same route under
                           different labels or fragments (the playground's
                           15 #csNN pointers, a study reached from a chart
                           tile and a pointer card) is intentional site
                           architecture, not a finding.
  C6 card_unnamed_actionable
                           a card with role=button or tabindex (keyboard-
                           reachable affordance) with NO internal CTA and NO
                           accessible name (no aria-label, no text):
                           invisible to non-mouse users.

Advisories (rc-neutral unless --strict):
  A1 identical_label_split_targets
                           ONE visible CTA label on a page maps to 2+
                           distinct targets — WCAG 2.4.4: link lists built
                           by screen readers show the same words going to
                           different places. (The live index ships 14x
                           "Open Deep Dive"; design choice, advisory only.)
  A2 intra_card_duplicate_cta
                           two CTAs INSIDE one card share target (visible
                           redundancy; may be an intentional label pair).
  A3 asset_cta_ambiguous_label
                           a card CTA opens a non-HTML asset but the label
                           claims neither a page nor media ("One-pager" ->
                           .pdf): ambiguous intent, not provably dead.

Target normalisation: urlsplit path with %xx decoded; `?query` dropped; the
`#fragment` is kept SEPARATELY (C5's door needs it; the fragment target
itself is W340/W325's law); empty path (frag- or query-only href) skipped as
a card CTA; remote/mailto/tel/data/javascript skipped; relative to the page
dir, `/`-anchored to root; a trailing `/` or a missing extension resolves to
`index.html` (the static-route convention W325 uses). `href="#"` skipped.

rc 0 clean / 1 findings (--strict: or advisories) / 2 input law (missing
root, --page escaping root or missing, zero pages, zero cards, unreadable
page). Findings sort by (page, law, target, card); the Markdown report is
clock-free -> byte-identical re-runs.
"""
from __future__ import annotations

import argparse
import json
import posixpath
import re
import sys
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import unquote, urlsplit

SCHEMA = "l3-portfolio/showcase-card-cta/v1"

CARD_TOKENS = {"card", "bento"}
BOILERPLATE = {"here", "click here", "more", "read more", "learn more",
               "link", "details", "this", "this link", "open"}
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input",
             "link", "meta", "param", "source", "track", "wbr"}
RAWTEXT_TAGS = {"script", "style", "textarea", "title"}
HTML_SUFFIXES = {".html", ".htm"}
# labels that claim a media file is fair game for a card CTA (the video
# galleries link mp4s on purpose); a NON-media label onto an asset is a C2.
MEDIA_INTENT_RE = re.compile(
    r"\b(watch|play|clip|hook|reel|video|mp4|webm|download|stream|trailer)\b")
PAGE_CLAIM_RE = re.compile(
    r"\b(deep dive|dive|case stud|study|read|open|view|guide|walkthrough|"
    r"article|report|proof|matrix|audit|sow|pack|details)\b")
# leading/trailing glyphs decorating CTA text: arrows, chevrons, dots, pipes
TRIM_CHARS = " \t\r\n\u00a0\u2013\u2014\u2022\u2192\u2190\u2191\u2193" \
             "\u25b8\u203a\u00bb>:+*/-|"

EMPTY_RE = re.compile(r"^[\s\W]*$", re.UNICODE)


class InputLaw(Exception):
    """Unusable inputs; maps to rc 2."""


def class_is_card(cls: str) -> bool:
    toks = [t for t in re.split(r"[\s_]+", (cls or "").lower()) if t]
    return any(t in CARD_TOKENS or t.endswith("card") for t in toks)


def norm_label(text: str) -> str:
    """Collapse whitespace, unescape entities, strip decorative arrows/punct."""
    s = re.sub(r"\s+", " ", unescape(text or "")).strip()
    return s.strip(TRIM_CHARS).strip()


def norm_target(href: str, page_rel: str) -> Optional[str]:
    """Normalise an internal href to a root-relative posix route.
    None for skipped classes (remote, mailto, pure fragment, query-only)."""
    if not href or href.startswith("#"):
        return None
    parts = urlsplit(href.strip())
    if parts.scheme in ("mailto", "tel", "data", "javascript") or parts.netloc:
        return None
    path = unquote(parts.path)
    if not path:
        return None  # ?query-only or #frag-only hrefs are not page CTAs
    base = "" if path.startswith("/") else posixpath.dirname(page_rel)
    joined = posixpath.normpath(
        posixpath.join(base, path.lstrip("/")) if base or path.startswith("/")
        else path).lstrip("./").lstrip("/")
    tail = path  # trailing-slash intent survives normpath only via raw path
    if tail.endswith("/") or not posixpath.splitext(posixpath.basename(joined))[1]:
        joined = posixpath.join(joined, "index.html")
    return joined.replace("\\", "/")


class CardParser(HTMLParser):
    """One pass: card regions from the live element stack + CTA anchors.

    Card identity lives on the element node, so a stray end tag or an
    auto-closed <p> can never pop the wrong card. Anchors belong to the
    INNERMOST open card; an ``<a class="*card*">`` that is itself a card and
    has no parent card owns its own href as its single CTA."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.stack: List[Dict[str, Any]] = []
        self.cards: List[Dict[str, Any]] = []
        self._rawtext: Optional[str] = None
        self._seq = 0

    def _mk_anchor(self, ad: Dict[str, str]) -> Dict[str, Any]:
        return {"href": ad.get("href", ""), "aria": ad.get("aria-label", ""),
                "cls": ad.get("class", ""), "text": [], "alts": [],
                "depth": len(self.stack)}

    def handle_starttag(self, tag, attrs):
        ad = {k.lower(): (v if v is not None else "") for k, v in attrs}
        if tag in RAWTEXT_TAGS:
            self._rawtext = tag
        cls = ad.get("class", "")
        node: Dict[str, Any] = {"tag": tag, "cls": cls, "card": None,
                                "anchor": None}
        anchor = self._mk_anchor(ad) if tag == "a" else None
        card = None
        if tag not in VOID_TAGS and class_is_card(cls):
            self._seq += 1
            card = {"id": ad.get("id") or f"seq{self._seq}", "cls": cls,
                    "tag": tag, "aria": ad.get("aria-label", ""),
                    "actionable": ad.get("role", "").lower() == "button"
                    or "tabindex" in ad, "text": [], "anchors": [],
                    "line": self.getpos()[0]}
        if anchor is not None:
            parent = None
            for n in reversed(self.stack):
                if n["card"] is not None:
                    parent = n["card"]
                    break
            if parent is not None:
                parent["anchors"].append(anchor)
            elif card is not None:
                card["anchors"].append(anchor)   # <a class=card> is its own CTA
            else:
                anchor = None                    # bare top-level link: W282's
        if anchor is not None:
            node["anchor"] = anchor
        if card is not None:
            node["card"] = card
            self.cards.append(card)
        if tag in VOID_TAGS:
            if tag == "img" and ad.get("alt", "").strip():
                self._add_alt(ad["alt"])
            return                 # void tags never enter the stack
        self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag == "a" and self.stack and self.stack[-1]["anchor"] is not None:
            self.handle_endtag("a")

    def _add_alt(self, alt: str) -> None:
        """Void <img alt> inside an <a> contributes to that anchor's name;
        inside an open card it contributes to the card's accumulated text."""
        for node in reversed(self.stack):
            if node["anchor"] is not None:
                node["anchor"]["alts"].append(alt)
                break
        for node in reversed(self.stack):
            if node["card"] is not None:
                node["card"]["text"].append(unescape(alt))
                break

    def handle_endtag(self, tag):
        if self._rawtext == tag:
            self._rawtext = None
            return
        # pop until (and including) the matching element; implicit closes of
        # non-card, non-anchor nodes are harmless
        for i in range(len(self.stack) - 1, -1, -1):
            node = self.stack[i]
            if node["tag"] == tag:
                del self.stack[i:]
                return
        # no matching opener (stray end tag): ignore

    def handle_data(self, data):
        if self._rawtext or not data:
            return
        for node in reversed(self.stack):   # innermost <a> owns the text
            if node["anchor"] is not None:
                node["anchor"]["text"].append(data)
                break
        for node in self.stack:             # every open card accumulates
            if node["card"] is not None:
                node["card"]["text"].append(data)

    def finish(self) -> List[Dict[str, Any]]:
        for card in self.cards:
            card["text"] = "".join(card["text"])
            for a in card["anchors"]:
                a["text"] = "".join(a["text"])
        return self.cards


def collect_cards(html_text: str, page_rel: str) -> List[Dict[str, Any]]:
    """Parse one page -> cards with normalised CTA records."""
    p = CardParser()
    p.feed(html_text)
    p.close()
    cards = p.finish()
    for card in cards:
        for a in card["anchors"]:
            a["target"] = norm_target(a["href"], page_rel)
            a["frag"] = urlsplit((a["href"] or "").strip()).fragment.lower()
            raw = a["aria"] or "".join(a["text"]) or " ".join(a["alts"])
            a["name"] = norm_label(raw)
            a["bad_name"] = (not a["name"]) or EMPTY_RE.match(a["name"]) \
                or a["name"].lower() in BOILERPLATE
    return cards


def dedupe_cards(cards: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Parse leniency can emit identical (line,cls,id) signatures once; this
    is a stable backstop against double-registering the same element."""
    seen: Set[Tuple[int, str, str]] = set()
    out = []
    for c in cards:
        sig = (c["line"], c["cls"], c["id"])
        if sig not in seen:
            seen.add(sig)
            out.append(c)
    return out


def audit_page(page_rel: str, cards: List[Dict[str, Any]],
               root: Path) -> Tuple[List[Dict[str, str]], List[Dict[str, str]]]:
    findings: List[Dict[str, str]] = []
    advisories: List[Dict[str, str]] = []

    def add(bucket: List[Dict[str, str]], law: str, card: str,
            detail: str, target: str = "") -> None:
        bucket.append({"law": law, "page": page_rel, "card": card,
                       "target": target, "detail": detail})

    label_map: Dict[str, List[str]] = {}
    # C5 door signature: route+fragment+label. Two cards repeating the SAME
    # door (same target AND same label) is the copy-paste defect; one route
    # reached under different labels is an intentional multi-door page.
    owner: Dict[Tuple[str, str, str], str] = {}
    for card in cards:
        cid = f"{card['cls']}@{card['line']}#{card['id']}"
        ctas = [a for a in card["anchors"] if a["target"] is not None]
        for a in ctas:
            t = a["target"]
            frag = a.get("frag", "")
            name = a["name"].lower()
            fspath = root / t
            if fspath.is_dir():
                pass  # route dir without index.html fails C1 below
            if not fspath.is_file():
                add(findings, "C1 cta_broken_target", cid,
                    f"href {a['href']!r} resolves to {t}, absent under root", t)
            elif t == page_rel:
                add(findings, "C3 cta_self_link", cid,
                    f"href {a['href']!r} opens the page it is printed on", t)
            elif fspath.suffix.lower() not in HTML_SUFFIXES:
                if MEDIA_INTENT_RE.search(name):
                    pass  # honest media CTA (Watch MP4 -> .mp4): by design
                elif PAGE_CLAIM_RE.search(name):
                    add(findings, "C2 cta_target_not_html", cid,
                        f"label {a['name']!r} promises a page but lands on "
                        f"{t}, a {fspath.suffix or 'extensionless'} file", t)
                else:
                    add(advisories, "A3 asset_cta_ambiguous_label", cid,
                        f"CTA opens {t}; label {a['name']!r} claims neither "
                        "page nor media", t)
            if a["bad_name"]:
                add(findings, "C4 cta_label_unusable", cid,
                    f"label {a['name']!r} names nothing a screen reader can "
                    "act on", t)
            else:
                label_map.setdefault(name, []).append(t)
            sig = (t, frag, name)
            prev = owner.get(sig)
            if prev is not None and prev != cid:
                add(findings, "C5 duplicate_cta_target", cid,
                    "repeats the exact target+label door already exposed "
                    f"by {prev}", t)
            elif prev is None:
                owner[sig] = cid
        dup_in_card = _dup_targets(ctas)
        for t in dup_in_card:
            add(advisories, "A2 intra_card_duplicate_cta", cid,
                "two CTAs in one card share target", t)
        card_name = norm_label(card["aria"] or card["text"])
        if not ctas and card["actionable"] and not card_name:
            add(findings, "C6 card_unnamed_actionable", cid,
                "role=button/tabindex card with no CTA and no accessible name")
    for label in sorted(label_map):
        if len(set(label_map[label])) > 1:
            add(advisories, "A1 identical_label_split_targets", "-",
                f"label {label!r} leads to {len(set(label_map[label]))} "
                "different targets", ",".join(sorted(set(label_map[label]))))
    return findings, advisories


def _dup_targets(ctas: List[Dict[str, Any]]) -> List[str]:
    counts: Dict[str, int] = {}
    for a in ctas:
        counts[a["target"]] = counts.get(a["target"], 0) + 1
    return sorted(t for t, n in counts.items() if n > 1)


def audit(root: Path, pages: List[Path]) -> Dict[str, Any]:
    findings: List[Dict[str, str]] = []
    advisories: List[Dict[str, str]] = []
    pages_with_cards = 0
    cards_total = anchors_total = 0
    for p in pages:
        rel = p.relative_to(root).as_posix()
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw(f"unreadable page {rel}: {exc}") from exc
        if "card" not in text and "bento" not in text:
            continue
        cards = dedupe_cards(collect_cards(text, rel))
        if not cards:
            continue
        pages_with_cards += 1
        cards_total += len(cards)
        anchors_total += sum(len(c["anchors"]) for c in cards)
        f, a = audit_page(rel, cards, root)
        findings.extend(f)
        advisories.extend(a)
    if cards_total == 0:
        raise InputLaw(f"zero showcase cards found under {root}")
    key = lambda d: (d["page"], d["law"], d["target"], d["card"])
    findings.sort(key=key)
    advisories.sort(key=key)
    return {"schema": SCHEMA, "root": str(root), "pages_scanned": len(pages),
            "pages_with_cards": pages_with_cards, "cards": cards_total,
            "card_anchors": anchors_total,
            "findings": findings, "advisories": advisories}


def render_md(r: Dict[str, Any]) -> str:
    lines = [
        "# showcase card CTA audit (W464)",
        "",
        f"- schema: `{r['schema']}` · root: `{r['root']}`",
        f"- pages scanned: {r['pages_scanned']} · pages with cards: "
        f"{r['pages_with_cards']} · cards: {r['cards']} · card anchors: "
        f"{r['card_anchors']}",
        f"- findings: {len(r['findings'])} · advisories: {len(r['advisories'])}",
        "",
    ]
    for title, bucket in (("Findings", "findings"), ("Advisories", "advisories")):
        lines += [f"## {title}", ""]
        if not r[bucket]:
            lines.append("_none_")
        else:
            lines.append("|law|page|card|target|detail|")
            lines.append("|---|---|---|---|---|")
            for f in r[bucket]:
                detail = f["detail"].replace("|", "\\|")
                lines.append(f"|{f['law']}|{f['page']}|{f['card']}|"
                             f"`{f['target']}`|{detail}|")
        lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="site", help="site root directory")
    ap.add_argument("--page", action="append", default=None,
                    help="audit only these root-relative pages (repeatable)")
    ap.add_argument("--strict", action="store_true",
                    help="advisories also move rc to 1")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"input law: root not found: {root}", file=sys.stderr)
        return 2
    if args.page:
        pages = []
        for rel in sorted(set(args.page)):
            p = (root / rel).resolve()
            if not str(p).startswith(str(root) + "/") or not p.is_file():
                print(f"input law: --page escapes root or missing: {rel}",
                      file=sys.stderr)
                return 2
            pages.append(p)
    else:
        pages = sorted(root.rglob("*.html"))
    if not pages:
        print(f"input law: zero HTML pages under {root}", file=sys.stderr)
        return 2
    try:
        result = audit(root, pages)
    except InputLaw as exc:
        print(f"input law: {exc}", file=sys.stderr)
        return 2
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(result, indent=2) + "\n",
                                       encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(result), encoding="utf-8")
    for f in result["findings"]:
        print(f"FINDING {f['law']} {f['page']} [{f['card']}] {f['target']} "
              f"— {f['detail']}")
    for f in result["advisories"]:
        print(f"advisory {f['law']} {f['page']} — {f['detail']}")
    print(f"card-cta: {result['pages_scanned']} pages, {result['cards']} "
          f"cards, {result['card_anchors']} anchors, "
          f"{len(result['findings'])} findings, "
          f"{len(result['advisories'])} advisories")
    n, m = len(result["findings"]), len(result["advisories"])
    return 1 if (n or (args.strict and m)) else 0


if __name__ == "__main__":
    sys.exit(main())
