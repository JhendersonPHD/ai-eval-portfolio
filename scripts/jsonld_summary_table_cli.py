#!/usr/bin/env python3
"""W328 (2026-12-25) mm4_ci_portfolio — JSON-LD **summary table** CLI: one
roll-up row per (page, @type) and one per (site, @type), scored against
Google Search Central's TWO-TIER property contract (required + recommended),
emitted as Markdown (or JSON). Read-only, pure stdlib, deterministic (no
wall clock, no network).

WHY THIS EXISTS NEXT TO THE JSON-LD SIBLINGS (the axis is aggregate
readiness; nothing here duplicates an incumbent):

  * ``jsonld_node_summary_cli.py`` (W324) owns the NODE LISTING axis — one
    row per typed node (page, block line, json path, depth, @id, name
    excerpt, property keys) plus the S1/S2 ``@id`` identity laws. This CLI
    REUSES its parser and walker (``_LdCollector``, ``iter_typed``,
    ``type_members`` — one HTML-parsing convention shared, not forked) but
    aggregates instead of listing, and judges no identity.
  * ``check_jsonld_fields.py`` (W346) and ``check_jsonld.py`` (W263) own
    per-node required-field ERRORS (J1/V2) with a hand-maintained map.
  * ``check_videoobject_jsonld.py`` (W343) owns the twelve VideoObject
    laws V1–V12 (ISO-8601 shape, URL absoluteness, site-wide name
    uniqueness, manifest duration parity); its ``A1`` advisory flags a
    missing VideoObject recommended property (description / duration /
    contentUrl|embedUrl) by KEY PRESENCE, per node.
  * ``jsonld_type_coverage_cli.py`` (W307, outer lane) owns the context
    scoping / ``@type`` shape / ``<video>``-element-without-VideoObject
    join — this CLI NEVER reports a missing-type coverage gap; it scores
    the fill of types the site already declares.
  * ``portfolio_jsonld_types_cli.py`` (W273, outer lane) is a depth-aware
    ``{type: count}`` census with no property tier at all.

Two axes only this CLI provides:

  1. **Two-tier fill measurement, beyond VideoObject.** Google separates
     REQUIRED from RECOMMENDED properties (and the article doc ships *no*
     required table — eligibility is by recommendation alone). W346's map
     is required-only; W343 A1 is the fleet's ONLY recommended-tier check
     and covers VideoObject alone, by key presence. A slot here counts as
     filled when the node carries the key with a non-``null`` value that
     is not a blank string and not an empty list/object — ``duration:
     null`` fills nothing, W343 A1 would stay silent on it. Value
     VALIDITY (date format, absolute URL, uniqueness) is W343/W346's law
     axis, never re-derived here.
  2. **Aggregate readiness ranking.** Per-page (page x type) rows answer
     "which case-study page's VideoObject is thin"; the site table answers
     "how far is the whole site from the video rich-result bar" —
     worst-first. This is the queue the MiniMax-M4 video overhaul
     (PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22) feeds from.

Google's stated alternatives are modelled as ONE slot each: VideoObject
``playable`` = contentUrl OR embedUrl ("If contentUrl isn't available,
provide embedUrl as an alternative"); SoftwareApplication
``rating_or_review`` = aggregateRating OR review ("You must include one of
the following properties"); Person/Organization ``name_or_alternate`` =
name OR alternateName ("If the name property isn't available, you can
provide the alternateName property to fulfill this requirement").

Contract map — grounded verbatim in the Google docs fetched 2026-12-25
through the fleet search hub (developers.google.com/search/docs/
appearance/structured-data/<doc>):

  VideoObject       req name, thumbnailUrl, uploadDate
                    rec description, duration, playable(contentUrl|embedUrl)
                    [video]
  Article,          req —(none)  rec author, dateModified, datePublished,
  TechArticle,                   headline [article]
  BlogPosting,
  NewsArticle
  BreadcrumbList    req itemListElement [breadcrumb]
  ListItem          req position, name, item [breadcrumb]  — see NOTE 2
  ProfilePage       req mainEntity; rec dateCreated, dateModified
                    [profile-page]
  Person,           req name_or_alternate(name|alternateName)
  Organization      rec alternateName, agentInteractionStatistic
                    [profile-page]
  WebApplication,   req name, offers, rating_or_review(aggregateRating|
  SoftwareApplication   review); rec applicationCategory, operatingSystem
                    [software-app]  — see NOTE 3

  UNMAPPED types (CreativeWork, WebSite, WebPage, ItemList, Offer, Service,
  FAQPage, …) still get census counts — nodes, pages, declared/embedded —
  with a dash in both tier columns. Required-name coverage for them is
  W346's map; this CLI never duplicates it, and Google silence here is not
  read as Google indifference.

Exit codes: 0 for any well-formed run (this is a REPORT tool; gaps are
content backlog, not CLI failure) · 2 usage/IO (root missing, no page
matched, output inside the scanned root, unwritable output) · 3 banned tree
(/home/jonathon/ZWork, /home/jonathon/Probate) — fail-closed, nothing read,
nothing written.

Usage::

    python3 scripts/jsonld_summary_table_cli.py                    # MD stdout
    python3 scripts/jsonld_summary_table_cli.py --json             # payload
    python3 scripts/jsonld_summary_table_cli.py --root site \
        --out reports/jsonld-summary-table.md
    python3 scripts/jsonld_summary_table_cli.py --type VideoObject
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import jsonld_node_summary_cli as w324  # noqa: E402

SCHEMA = "ai-eval-portfolio/jsonld-summary-table/v1"
DEFAULT_ROOT = w324.DEFAULT_ROOT
BANNED = w324.BANNED
HTML_GATE = re.compile(r"<html[\s>]", re.I)
MISSING_CELL = 6  # longest gap-list before the cell wraps with +N more

# A slot is a property name (str) or a Google-stated alternative pair
# ((label, (alt, …)) — filled by ANY member).
Slot = Any

# type -> (family label, required slots, recommended slots, doc slug)
CONTRACT: Dict[str, Tuple[str, List[Slot], List[Slot], str]] = {
    "VideoObject": ("VideoObject",
                    ["name", "thumbnailUrl", "uploadDate"],
                    ["description", "duration",
                     ("playable", ("contentUrl", "embedUrl"))],
                    "video"),
    "Article": ("Article family", [],
                ["author", "dateModified", "datePublished", "headline"],
                "article"),
    "TechArticle": ("Article family", [],
                    ["author", "dateModified", "datePublished", "headline"],
                    "article"),
    "BlogPosting": ("Article family", [],
                    ["author", "dateModified", "datePublished", "headline"],
                    "article"),
    "NewsArticle": ("Article family", [],
                    ["author", "dateModified", "datePublished", "headline"],
                    "article"),
    "BreadcrumbList": ("BreadcrumbList", ["itemListElement"], [],
                       "breadcrumb"),
    "ListItem": ("ListItem", ["position", "name", "item"], [],
                 "breadcrumb"),
    "ProfilePage": ("ProfilePage", ["mainEntity"],
                    ["dateCreated", "dateModified"], "profile-page"),
    "Person": ("Person/Organization",
               [("name_or_alternate", ("name", "alternateName"))],
               ["alternateName", "agentInteractionStatistic"],
               "profile-page"),
    "Organization": ("Person/Organization",
                     [("name_or_alternate", ("name", "alternateName"))],
                     ["alternateName", "agentInteractionStatistic"],
                     "profile-page"),
    "SoftwareApplication": ("SoftwareApplication",
                            ["name", "offers",
                             ("rating_or_review",
                              ("aggregateRating", "review"))],
                            ["applicationCategory", "operatingSystem"],
                            "software-app"),
    "WebApplication": ("SoftwareApplication",
                       ["name", "offers",
                        ("rating_or_review", ("aggregateRating", "review"))],
                       ["applicationCategory", "operatingSystem"],
                       "software-app"),
}


def slot_label(prop: Slot) -> str:
    return prop if isinstance(prop, str) else prop[0]


def slot_members(prop: Slot) -> Tuple[str, ...]:
    return (prop,) if isinstance(prop, str) else prop[1]


def value_present(node: Dict[str, Any], key: str) -> bool:
    """Google-contract presence: key carried with a non-null value that is
    not a blank string and not an empty list/object. Shape only — the
    VALUE's validity (ISO-8601, absolute URL, uniqueness) is W343/W346."""
    if key not in node:
        return False
    value = node[key]
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict)):
        return bool(value)
    return True


def score_slots(node: Dict[str, Any], slots: Sequence[Slot]
                ) -> Tuple[int, List[str]]:
    """(filled_count, [missing slot labels]) in contract order."""
    hit = 0
    missing: List[str] = []
    for slot in slots:
        if any(value_present(node, k) for k in slot_members(slot)):
            hit += 1
        else:
            missing.append(slot_label(slot))
    return hit, missing


def pct(hit: int, total: int) -> Optional[float]:
    if total <= 0:
        return None
    return round(100.0 * hit / total, 1)


def iter_nodes(root: Path, pattern: str = "**/*.html"
               ) -> Iterable[Tuple[str, int, Any, Dict[str, Any]]]:
    """Yield (rel_page, depth, node, block_line) for EVERY ``@type`` node
    under ``root`` — the same collector + walker + page-eligibility rules
    as W324 (fragments skipped; ``@graph`` transparent), but carrying the
    NODE itself so slot scoring sees values, not key names."""
    pages = sorted((p for p in root.glob(pattern) if p.is_file()),
                   key=lambda p: p.relative_to(root).as_posix())
    for page in pages:
        rel = page.relative_to(root).as_posix()
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if not HTML_GATE.search(text):
            continue  # include-fragment partial (W346/W324 convention)
        collector = w324._LdCollector()
        collector.feed(text)
        collector.close()
        for line, body in collector.blocks:
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                continue  # census: W324 scan() counts it; laws own it
            for _path, depth, node in w324.iter_typed(data):
                yield rel, depth, node, line


def scan_census(root: Path, pattern: str) -> Dict[str, Any]:
    """Page/block/node counts delegated to W324's scan() (one source of
    truth for the census numbers; its findings are never read here)."""
    return w324.scan(root, pattern)


def aggregate(nodes: Iterable[Tuple[str, int, Dict[str, Any], int]]
              ) -> Dict[str, Any]:
    """Fold the node stream into (page, type) cells and site (type) buckets.

    A node with N @type members counts once in EACH of the N buckets —
    the same multi-type semantics as W324's rollup. Nodes whose type list
    is empty never arrive (iter_typed only yields @type carriers).
    """
    per_page: Dict[Tuple[str, str], Dict[str, Any]] = {}
    per_type: Dict[str, Dict[str, Any]] = {}
    for rel, depth, node, _line in nodes:
        kind = "declared" if depth == 1 else "embedded"
        for t in w324.type_members(node):
            contract = CONTRACT.get(t)
            cell = per_page.get((rel, t))
            if cell is None:
                cell = {"page": rel, "type": t, "nodes": 0, "declared": 0,
                        "embedded": 0, "req_hit": 0, "req_slots": 0,
                        "rec_hit": 0, "rec_slots": 0, "missing": {}}
                per_page[(rel, t)] = cell
            bucket = per_type.get(t)
            if bucket is None:
                bucket = {"type": t,
                          "family": contract[0] if contract else t,
                          "grounded": contract is not None,
                          "doc": contract[3] if contract else "",
                          "nodes": 0, "pages": set(), "declared": 0,
                          "embedded": 0, "req_hit": 0, "req_slots": 0,
                          "rec_hit": 0, "rec_slots": 0, "missing": {}}
                per_type[t] = bucket
            cell["nodes"] += 1
            cell[kind] += 1
            bucket["nodes"] += 1
            bucket["pages"].add(rel)
            bucket[kind] += 1
            if contract is None:
                continue
            _fam, req, rec, _doc = contract
            rh, rmiss = score_slots(node, req)
            ch, cmiss = score_slots(node, rec)
            cell["req_hit"] += rh
            cell["req_slots"] += len(req)
            cell["rec_hit"] += ch
            cell["rec_slots"] += len(rec)
            bucket["req_hit"] += rh
            bucket["req_slots"] += len(req)
            bucket["rec_hit"] += ch
            bucket["rec_slots"] += len(rec)
            for label in rmiss + cmiss:
                cell["missing"][label] = cell["missing"].get(label, 0) + 1
                bucket["missing"][label] = bucket["missing"].get(label, 0) + 1

    page_rows = []
    for (rel, t), cell in per_page.items():
        row = _row(cell, CONTRACT.get(t))
        row["req_pct"] = pct(row["req_hit"], row["req_slots"])
        row["rec_pct"] = pct(row["rec_hit"], row["rec_slots"])
        page_rows.append(row)
    page_rows.sort(key=lambda r: (r["req_pct"] if r["req_pct"] is not None
                                  else 101.0,
                                  r["rec_pct"] if r["rec_pct"] is not None
                                  else 101.0,
                                  r["page"], r["type"]))

    type_rows = []
    for t, bucket in per_type.items():
        row = {"type": t, "family": bucket["family"],
               "grounded": bucket["grounded"], "doc": bucket["doc"],
               "nodes": bucket["nodes"], "pages": len(bucket["pages"]),
               "declared": bucket["declared"], "embedded": bucket["embedded"],
               "req_slots": bucket["req_slots"], "req_hit": bucket["req_hit"],
               "rec_slots": bucket["rec_slots"], "rec_hit": bucket["rec_hit"],
               "req_pct": pct(bucket["req_hit"], bucket["req_slots"]),
               "rec_pct": pct(bucket["rec_hit"], bucket["rec_slots"]),
               "gaps": _gap_text(bucket["missing"], CONTRACT.get(t))}
        type_rows.append(row)
    type_rows.sort(key=lambda r: (r["req_pct"] if r["req_pct"] is not None
                                  else 101.0,
                                  r["rec_pct"] if r["rec_pct"] is not None
                                  else 101.0,
                                  r["type"]))
    return {"page_rows": page_rows, "type_rows": type_rows}


def _row(cell: Dict[str, Any],
         contract: Optional[Tuple[str, List[Slot], List[Slot], str]]
         ) -> Dict[str, Any]:
    row = {k: cell[k] for k in ("page", "type", "nodes", "declared",
                                "embedded", "req_hit", "req_slots",
                                "rec_hit", "rec_slots")}
    row["gaps"] = _gap_text(cell["missing"], contract)
    return row


def _gap_text(missing: Dict[str, int],
              contract: Optional[Tuple[str, List[Slot], List[Slot], str]]
              ) -> str:
    """``uploadDate x2, duration x1`` in contract order (required first),
    capped at MISSING_CELL labels."""
    if not missing:
        return "—"
    order: List[str] = []
    if contract is not None:
        order = [slot_label(s) for s in contract[1]] + \
                [slot_label(s) for s in contract[2]]
    labels = [l for l in order if l in missing] + \
             sorted(k for k in missing if k not in order)
    parts = [f"{l} x{missing[l]}" for l in labels]
    if len(parts) > MISSING_CELL:
        return ", ".join(parts[:MISSING_CELL]) + \
            f", +{len(parts) - MISSING_CELL} more"
    return ", ".join(parts)


def render_md(payload: Dict[str, Any], type_filter: str) -> str:
    out: List[str] = []
    push = out.append
    push("# JSON-LD structured-data summary table")
    push("")
    push(f"Root `{payload['root']}` · pages scanned "
         f"**{payload['pages_scanned']}** · ld+json blocks "
         f"**{payload['blocks']}** (unparseable "
         f"{payload['blocks_unparseable']}) · typed nodes "
         f"**{payload['nodes']}** (declared {payload['declared']} / "
         f"embedded {payload['embedded']})")
    push("")
    push("Two-tier fill scored against Google Search Central required + "
         "recommended property tables (contract map in this file's "
         "docstring; docs fetched 2026-12-25). Filled = key present with a "
         "non-null, non-blank value. Value validity and ``@id`` identity "
         "are W343/W346/W324 law axes — never re-derived here.")
    push("")
    push("Readiness % = filled slots / contract slots, summed over nodes; "
         "worst-first. `—` = outside the Google-contract map (census only; "
         "required-name coverage lives in W346).")
    if type_filter:
        push("")
        push(f"_Filtered to `@type = {type_filter}`._")
    push("")

    push("## Site rollup by type")
    push("")
    push("| @type | nodes | pages | declared | embedded | req | req % "
         "| rec | rec % | missing slots |")
    push("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in payload["type_rows"]:
        if type_filter and r["type"] != type_filter:
            continue
        push(f"| `{r['type']}` | {r['nodes']} | {r['pages']} "
             f"| {r['declared']} | {r['embedded']} "
             f"| {_frac(r['req_hit'], r['req_slots'])} | {_pc(r['req_pct'])} "
             f"| {_frac(r['rec_hit'], r['rec_slots'])} | {_pc(r['rec_pct'])} "
             f"| {_cell(r['gaps'])} |")
    push("")

    push("## Pages by type (worst readiness first)")
    push("")
    push("| page | @type | nodes | dec/emb | req % | rec % | missing slots |")
    push("|---|---|---:|---:|---:|---:|---|")
    for r in payload["page_rows"]:
        if type_filter and r["type"] != type_filter:
            continue
        push(f"| {r['page']} | `{r['type']}` | {r['nodes']} "
             f"| {r['declared']}/{r['embedded']} "
             f"| {_pc(r['req_pct'])} | {_pc(r['rec_pct'])} "
             f"| {_cell(r['gaps'])} |")
    push("")
    push("## Notes")
    push("")
    push("1. Article family: Google lists **no required properties** — "
         "req `—` is contract, not gap.")
    push("2. ListItem `item` is exempt for the LAST trail element; the "
         "aggregate does not track list position, so a `!item` gap on a "
         "tail node may be legitimate.")
    push("3. Software-app `offers` is counted at node level; Google's "
         "doc nests the requirement in `offers.price` — nested price "
         "VALIDITY is W346's map axis, not this table's.")
    push("4. Google-stated alternatives collapse to one slot: `playable` "
         "(contentUrl|embedUrl), `rating_or_review` "
         "(aggregateRating|review), `name_or_alternate` (name|alternateName).")
    push("5. Pages lacking a type ENTIRELY (e.g. a `<video>` with no "
         "VideoObject node) are W307's coverage axis; this table scores "
         "only declared nodes.")
    return "\n".join(out) + "\n"


def _frac(hit: int, slots: int) -> str:
    return "—" if slots <= 0 else f"{hit}/{slots}"


def _pc(value: Optional[float]) -> str:
    return "—" if value is None else f"{value:.1f}%"


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def _inside(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def build_payload(root: Path, pattern: str,
                  type_filter: str) -> Dict[str, Any]:
    census = scan_census(root, pattern)
    agg = aggregate(iter_nodes(root, pattern))
    if type_filter:
        agg = {"page_rows": [r for r in agg["page_rows"]
                             if r["type"] == type_filter],
               "type_rows": [r for r in agg["type_rows"]
                             if r["type"] == type_filter]}
    return {
        "schema": SCHEMA,
        "root": str(root),
        "pages_scanned": census["pages_scanned"],
        "pages_with_nodes": census["pages_with_nodes"],
        "blocks": census["blocks"],
        "blocks_unparseable": census["blocks_unparseable"],
        "nodes": census["nodes"],
        "declared": census["declared"],
        "embedded": census["embedded"],
        "type_filter": type_filter or None,
        "contract_types": sorted(CONTRACT),
        "type_rows": agg["type_rows"],
        "page_rows": agg["page_rows"],
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Aggregate JSON-LD @type nodes into a Google-contract "
                    "two-tier readiness summary table (Markdown/JSON).")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT,
                        help="site root to scan (default: repo site/)")
    parser.add_argument("--pattern", default="**/*.html",
                        help="glob under --root (default: **/*.html)")
    parser.add_argument("--type", default="", dest="type_filter",
                        help="restrict both tables to one @type")
    parser.add_argument("--out", type=Path, help="write Markdown here")
    parser.add_argument("--json-out", type=Path,
                        help="write JSON payload here")
    parser.add_argument("--json", action="store_true",
                        help="print JSON instead of Markdown")
    parser.add_argument("--quiet", action="store_true",
                        help="suppress stdout report")
    args = parser.parse_args(argv)

    root: Path = args.root
    if any(str(root).startswith(b) for b in BANNED):
        print(f"jsonld-summary-table: banned tree, nothing read: {root}",
              file=sys.stderr)
        return 3
    if not root.is_dir():
        print(f"jsonld-summary-table: root not found: {root}",
              file=sys.stderr)
        return 2
    for target in (args.out, args.json_out):
        if target is not None and _inside(target, root):
            print(f"jsonld-summary-table: output inside scanned root: "
                  f"{target}", file=sys.stderr)
            return 2

    payload = build_payload(root, args.pattern, args.type_filter)
    if not payload["pages_scanned"]:
        print(f"jsonld-summary-table: no page matched {args.pattern!r} "
              f"under {root}", file=sys.stderr)
        return 2

    try:
        if args.out is not None:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(render_md(payload, args.type_filter),
                                encoding="utf-8")
        if args.json_out is not None:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            args.json_out.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8")
    except OSError as exc:
        print(f"jsonld-summary-table: cannot write output: {exc}",
              file=sys.stderr)
        return 2

    if not args.quiet:
        if args.json:
            print(json.dumps(payload, indent=2, ensure_ascii=False))
        else:
            print(render_md(payload, args.type_filter), end="")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
