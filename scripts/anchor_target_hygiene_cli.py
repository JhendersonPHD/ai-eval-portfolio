#!/usr/bin/env python3
"""anchor_target_hygiene_cli.py — anchor TARGET-space hygiene audit.

Wave 329 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md: the
30s explainers add click-to-open Deep Dive panels whose links land on
`#section-*` anchors — an anchor that exists but is AMBIGUOUS lands the reader
somewhere the author never intended, and nothing in the fleet detects that).

WHY A NINTH LINK TOOL (stated, not hidden). The directive says "verify every
relative href, asset src, and #fragment anchor" — W325
``internal_link_anchor_integrity_cli.py`` (743 ln) already owns EXACTLY that
existence audit (B1 broken_file / B3 broken_fragment / E2 case_mismatch …),
and re-listing would duplicate it, so this CLI audits what an existence
check is structurally blind to: **the anchor target space itself**. W325
resolves a fragment by SET MEMBERSHIP over collected ids — a page with two
``id="intro"`` elements passes it, while the browser (HTML spec,
"find a potential indicated element": getElementById returns the FIRST
tree-order match) sends the reader to whichever element the author did not
mean. tools/heading_outline.py O3 catches duplicate slugs for Markdown
heading anchors only; tools/check_link_anchors.py `duplicate_anchor` covers
HEADING anchors of one page; scripts/check_anchor_jsonld.py (W75) flags
duplicate ids but never counts INBOUND damage, never sees ``<a name>``
shadowing, and carries the inverted legacy rc law. No incumbent connects a
duplicate/shadowed target to the links it corrupts, worst-first.

GROUNDING (HTML spec, fetched verbatim 2026-12-25 via
``ops/research/search_hub.py --fetch-url
https://html.spec.whatwg.org/multipage/dom.html#the-id-attribute``):
- ``id`` must be unique per document and non-empty, containing no whitespace
  (developers side of the W3C validator law at
  validator.w3.org/wiki/ErrorsWarningsAndTimings + vectraseo.com/seo/
  duplicate-element-ids: only the first element is reachable via #frag).
- ``<a name>`` is LEGACY: the fragment-navigation algorithm tries the id
  match first; an element carrying ``id=x`` therefore SHADOWS any
  ``<a name="x">`` on the same page (whatwg issue #8577 discussion,
  github.com/whatwg/html/issues/8577, confirms fragment lookup semantics).

SCHEMA ``l3-portfolio/anchor-target-hygiene/v1``. Read-only, stdlib only,
deterministic (no clock in payload), no network, no browser.

COLLECTION. One HTMLParser pass per page (same convention as W325/W324 —
refs from START TAGS ONLY, lowercased tag/attr names; ids from every element,
legacy anchors from ``<a name>`` only; script/style rawtext excluded, so an
``id="…"`` string inside JS never pollutes the target space). Inbound
fragments are collected from every ``href`` (``#frag`` same-page) and from
``page#frag`` / ``/page#frag`` cross-page refs, percent-decoding the fragment
per the W325/W340 double-lookup law (literal first, then decoded — both
count, since browsers search twice).

LAWS.

ERRORS (move the exit code):
``D1 duplicate_id``            two+ elements share one id on a page. Severity
                               scales with inbound: an ambiguous target that
                               NO link references is a validator complaint;
                               one that N links reference is a user-visible
                               mis-landing. Every D1 row lists all definition
                               lines and the inbound count.
``D2 name_shadowed_by_id``     ``<a name="x">`` with an element
                               ``id="x"`` on the same page: the legacy anchor
                               is unreachable via ``#x`` (id wins the spec
                               lookup). If links reference ``#x`` they land on
                               the id element — possibly fine, but never on
                               the author's ``<a name>``.

ADVISORIES (rc-neutral; ``--strict`` promotes):
``A1 invalid_id``              id empty or containing whitespace — SPEC-
                               INVALID (validator.w3.org: id must not
                               contain whitespace). It still RESOLVES via
                               getElementById (the fragment algorithm
                               matches any id string), so links to it are
                               not dead — but CSS ``#id`` selectors and
                               ``querySelector`` need escapes, and deep-
                               link tooling mangles it. Flagged, not errored.
``A2 duplicate_a_name``        two ``<a name>`` share a value (legacy-only
                               ambiguity; no id involved).

NO FRAGMENT-DEATH LAW (deliberate). An existence check for ``#frag`` targets
is W325 ``B3 broken_fragment``, verbatim: same collected sets (start-tag ids
+ ``<a name>``), same literal-then-percent-decoded double lookup (W340 law).
Re-implementing it here as "A3" would duplicate a shipped law for zero new
signal — so this CLI owns only what B3 cannot see: whether a target EXISTS
UNAMBIGUOUSLY (D1), WHETHER A LEGACY ANCHOR IS REACHABLE AT ALL (D2), and
HOW MANY INBOUND LINKS an ambiguous target corrupts (ambiguous_inbound).

RESOLUTION. Cross-page refs resolve the page path the same way the server
does (site root = ``site/``, relative refs against the referencing page's
directory, ``?query`` stripped, ``/``-prefixed against root). A ref whose
target file is missing contributes no inbound count (W325 B1 owns that).

Exit codes (W259/W262 fail-closed convention): 0 clean or advisories only ·
1 errors present (or advisories under --strict) · 2 usage/IO (root missing,
zero pages matched, output inside scanned root) · 3 banned tree
(/home/jonathon/ZWork, /home/jonathon/Probate) with nothing read.

Usage::

    python3 scripts/anchor_target_hygiene_cli.py                 # site/ md
    python3 scripts/anchor_target_hygiene_cli.py --json
    python3 scripts/anchor_target_hygiene_cli.py --root site --out reports/x.md
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.parse import unquote

SCHEMA = "l3-portfolio/anchor-target-hygiene/v1"

BANNED = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"))

ERROR_LAWS: Tuple[str, ...] = ("D1 duplicate_id", "D2 name_shadowed_by_id")
ADVISORY_LAWS: Tuple[str, ...] = (
    "A1 invalid_id",
    "A2 duplicate_a_name",
)

_SKIP_PREFIXES: Tuple[Tuple[str, str], ...] = (
    ("http://", "http"),
    ("https://", "https"),
    ("//", "protocol-relative"),
    ("mailto:", "mailto"),
    ("tel:", "tel"),
    ("javascript:", "javascript"),
    ("data:", "data"),
)

_MAX_REF = 4096
_WS_RE = re.compile(r"\s")


class _Page(HTMLParser):
    """Start-tag collector: ids, <a name>, href refs (same W325 convention)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: List[Tuple[int, str]] = []
        self.names: List[Tuple[int, str]] = []
        self.hrefs: List[Tuple[int, str]] = []
        # rawtext inside <script>/<style>/<textarea> is swallowed by
        # HTMLParser's CDATA mode -> handle_starttag never sees it, so an
        # id="..." string literal in JS cannot pollute the target space.

    def handle_starttag(self, tag: str, attrs: Sequence[Tuple[str, Optional[str]]]) -> None:
        bag: Dict[str, str] = {}
        for key, value in attrs:
            if key is not None and value is not None:
                bag.setdefault(key.lower(), value)
        line = self.getpos()[0]
        if "id" in bag:
            self.ids.append((line, bag["id"]))
        if tag.lower() == "a" and "name" in bag:
            self.names.append((line, bag["name"]))
        if "href" in bag:
            self.hrefs.append((line, bag["href"]))

    def handle_startendtag(self, tag: str, attrs: Sequence[Tuple[str, Optional[str]]]) -> None:
        self.handle_starttag(tag, attrs)


def _split_ref(value: str) -> Tuple[Optional[str], Optional[str]]:
    """(page_part, fragment) for an href value, or (None, None) if skipped.

    Skips absolute/protocol/scheme refs entirely (never ours). Returns
    ("", frag) for same-page ``#frag`` refs. Query is stripped from the page
    part BEFORE the fragment split would be ambiguous — order matches browser
    parsing: ``path?query#frag``.
    """
    v = value.strip()
    if not v or len(v) > _MAX_REF:
        return (None, None)
    low = v.lower()
    for prefix, _ in _SKIP_PREFIXES:
        if low.startswith(prefix):
            return (None, None)
    frag: Optional[str] = None
    if "#" in v:
        v, frag = v.split("#", 1)
    v = v.split("?", 1)[0]
    return (v, frag)


def _id_map(parser: _Page) -> Dict[str, List[int]]:
    """value -> definition lines, in document order, for every id attribute."""
    m: Dict[str, List[int]] = {}
    for line, i in parser.ids:
        m.setdefault(i, []).append(line)
    return m


def audit_site(root: Path, pattern: str = "**/*.html") -> Dict[str, Any]:
    """One pass: D1/D2 errors, A1/A2 advisories, inbound counts. Read-only."""
    site = root.resolve()
    pages = sorted(p for p in site.glob(pattern) if p.is_file())
    if not pages:
        raise FileNotFoundError(f"no pages matched {pattern!r} under {site}")

    parsed: Dict[str, _Page] = {}
    for p in pages:
        rel = p.relative_to(site).as_posix()
        parser = _Page()
        parser.feed(p.read_text(encoding="utf-8", errors="replace"))
        parser.close()
        parsed[rel] = parser

    target_state: Dict[str, Dict[str, List[int]]] = {
        rel: _id_map(parser) for rel, parser in parsed.items()}

    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    inbound_ids: Dict[Tuple[str, str], int] = {}
    census = {"pages": len(pages), "ids": 0, "a_names": 0, "href_refs": 0,
              "frag_refs": 0, "bare_hash": 0, "external_skipped": 0}

    # D1 / A1 / A2 target-space laws (per page, id then name order stable).
    for rel in sorted(parsed):
        parser = parsed[rel]
        census["ids"] += len(parser.ids)
        census["a_names"] += len(parser.names)
        id_map = target_state[rel]
        for i, lines in sorted(id_map.items()):
            if i == "" or _WS_RE.search(i):
                advisories.append({
                    "law": "A1", "kind": "invalid_id", "page": rel,
                    "anchor": i, "lines": lines,
                    "detail": "id is empty" if i == "" else "id contains whitespace",
                })
        for i, lines in sorted(id_map.items()):
            if len(lines) > 1:
                findings.append({
                    "law": "D1", "kind": "duplicate_id", "page": rel,
                    "anchor": i, "lines": lines, "inbound": 0,  # filled below
                    "detail": f"{len(lines)} elements share id {i!r}; browsers "
                              "reach only the first (getElementById tree order)",
                })
        name_map: Dict[str, List[int]] = {}
        for line, n in parser.names:
            name_map.setdefault(n, []).append(line)
        for n, lines in sorted(name_map.items()):
            if n in id_map:
                findings.append({
                    "law": "D2", "kind": "name_shadowed_by_id", "page": rel,
                    "anchor": n, "name_lines": lines,
                    "id_lines": id_map[n], "inbound": 0,
                    "detail": f"<a name={n!r}> is unreachable via #{n}: element "
                              f"id={n!r} wins the spec fragment lookup",
                })
            elif len(lines) > 1:
                advisories.append({
                    "law": "A2", "kind": "duplicate_a_name", "page": rel,
                    "anchor": n, "lines": lines,
                    "detail": f"{len(lines)} <a name> share {n!r}",
                })

    # Inbound fragments: count refs per (page, frag) cell for D1/D2 damage.
    for rel in sorted(parsed):
        parser = parsed[rel]
        dir_of = str(Path(rel).parent) if Path(rel).parent != Path(".") else ""
        for line, value in parser.hrefs:
            census["href_refs"] += 1
            page_part, frag = _split_ref(value)
            if page_part is None:
                census["external_skipped"] += 1
                continue
            if frag == "":
                census["bare_hash"] += 1
                continue
            if frag is None:
                continue  # ref without fragment: W325 B1 territory, not ours
            census["frag_refs"] += 1
            if page_part == "":
                target = rel
            elif page_part.startswith("/"):
                target = page_part.lstrip("/")
            else:
                target = (Path(dir_of) / page_part).as_posix() if dir_of else page_part
            # collapse ./ and ../ like the server resolves them; a path that
            # still starts with ../ leaves the root (W325 B2's finding)
            target = os.path.normpath(target).replace(os.sep, "/")
            if target.startswith("../"):
                continue
            if target not in parsed:
                continue  # missing file = W325 B1, not an anchor finding
            key = (target, frag)
            inbound_ids[key] = inbound_ids.get(key, 0) + 1
    # Inbound per D1/D2 row. A ref on any page hits anchor A on page P when
    # its fragment equals A literally OR equals A after ONE percent-decode —
    # the two lookups the browser's fragment algorithm makes, in that order.
    cells = list(inbound_ids.items())
    dup_anchors: Dict[Tuple[str, str], int] = {}
    for f in findings:
        cnt = sum(n for (pg, frag), n in cells
                  if pg == f["page"]
                  and (frag == f["anchor"] or unquote(frag) == f["anchor"]))
        f["inbound"] = cnt
        dup_anchors[(f["page"], f["anchor"])] = cnt

    ambiguity = sorted(
        ({"page": pg, "anchor": a, "inbound": n}
         for (pg, a), n in dup_anchors.items() if n > 0),
        key=lambda r: (-r["inbound"], r["page"], r["anchor"]))

    return {
        "schema": SCHEMA,
        "site_root": str(site),
        "pattern": pattern,
        "census": census,
        "findings": findings,
        "advisories": advisories,
        "ambiguous_inbound": ambiguity,
        "law_counts": {
            law: sum(1 for f in findings if law.startswith(f["law"]))
            for law in ERROR_LAWS
        },
        "advisory_counts": {
            law: sum(1 for a in advisories if law.startswith(a["law"]))
            for law in ADVISORY_LAWS
        },
        "clean": not findings,
    }


def render_md(payload: Dict[str, Any]) -> str:
    c = payload["census"]
    f = payload["law_counts"]
    ac = payload["advisory_counts"]
    lines = [
        "# Anchor target hygiene audit",
        "",
        f"- schema: `{payload['schema']}`",
        f"- site root: `{payload['site_root']}` · pattern: `{payload['pattern']}`",
        f"- pages: {c['pages']} · ids: {c['ids']} · `<a name>`: {c['a_names']}",
        f"- hrefs: {c['href_refs']} (fragment refs: {c['frag_refs']}, "
        f"bare `#`: {c['bare_hash']}, external skipped: {c['external_skipped']})",
        f"- **errors: {len(payload['findings'])}** "
        f"(D1 duplicate_id {f['D1 duplicate_id']}, "
        f"D2 name_shadowed_by_id {f['D2 name_shadowed_by_id']})",
        f"- advisories: {len(payload['advisories'])} "
        f"(A1 {ac['A1 invalid_id']}, A2 {ac['A2 duplicate_a_name']})",
        "",
    ]
    amb = payload["ambiguous_inbound"]
    lines.append("## Ambiguous targets with inbound links (worst-first)")
    lines.append("")
    if not amb:
        lines.append("_No duplicate or shadowed anchor carries an inbound fragment link._")
    else:
        lines.append("|page|anchor|inbound links|")
        lines.append("|---|---|---:|")
        for r in amb:
            lines.append(f"|`{r['page']}`|`#{r['anchor']}`|{r['inbound']}|")
    lines.append("")
    lines.append("## Findings")
    lines.append("")
    if not payload["findings"]:
        lines.append("_Clean: every anchor target on every page is unique and reachable._")
    else:
        lines.append("|law|kind|page|anchor|lines|inbound|")
        lines.append("|---|---|---|---|---|---:|")
        for x in payload["findings"]:
            lns = x.get("lines") or x.get("name_lines") or []
            ln_s = ", ".join(str(v) for v in lns)
            a = x["anchor"].replace("|", "\\|")
            lines.append(f"|{x['law']}|`{x['kind']}`|`{x['page']}`|`#{a}`|"
                         f"{ln_s}|{x['inbound']}|")
    lines.append("")
    lines.append("## Advisories")
    lines.append("")
    if not payload["advisories"]:
        lines.append("_None._")
    else:
        lines.append("|law|kind|page|anchor|detail|")
        lines.append("|---|---|---|---|---|")
        for x in payload["advisories"]:
            d = str(x.get("detail", "")).replace("|", "\\|")
            a = x["anchor"].replace("|", "\\|")
            lines.append(f"|{x['law']}|`{x['kind']}`|`{x['page']}`|`#{a}`|{d}|")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="site", help="site root to scan (default: site)")
    ap.add_argument("--pattern", default="**/*.html")
    ap.add_argument("--out", default=None, help="write Markdown to this path")
    ap.add_argument("--json", action="store_true", help="print JSON payload")
    ap.add_argument("--strict", action="store_true", help="advisories move the exit code")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(list(argv) if argv is not None else None)

    root = Path(args.root)
    if not root.exists():
        print(f"root not found: {root}", file=sys.stderr)
        return 2
    for b in BANNED:
        try:
            if root.resolve() == b or b in root.resolve().parents:
                print(f"refusing banned tree: {b}", file=sys.stderr)
                return 3
        except OSError:
            print(f"refusing banned tree: {b}", file=sys.stderr)
            return 3

    try:
        payload = audit_site(root, args.pattern)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"read error: {exc}", file=sys.stderr)
        return 2

    md = render_md(payload)
    if args.out:
        out = Path(args.out)
        try:
            if root.resolve() in out.resolve().parents:
                print("refusing output inside scanned root", file=sys.stderr)
                return 2
        except OSError:
            pass
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print(md)

    if payload["findings"] or (args.strict and payload["advisories"]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
