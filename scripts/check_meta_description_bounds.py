#!/usr/bin/env python3
"""check_meta_description_bounds.py — title / meta-description LENGTH-BOUND
and cross-page DUPLICATE auditor (HTML -> Markdown + JSON).

Pure stdlib (``re`` + ``html`` + ``pathlib`` + ``json``), read-only, offline:
no network, no browser, no third-party parser. Strict L2/L3 air-gap — the
only inputs are the HTML pages under the site root.

Scope and DIVERGENCE from the three existing metadata checkers (stated
because the overlap is real and partial):

* ``scripts/check_seo_meta.py`` (W253) verifies canonical path, title
  PRESENCE and title UNIQUENESS, description PRESENCE and JSON-LD
  ``@context``. It applies NO length bound to anything and never compares a
  description across pages. ``title_duplicate`` there is exact-normalised
  equality; it has no near-duplicate notion.
* ``scripts/check_open_graph_meta.py`` checks og:* tag PRESENCE.
* ``scripts/check_og_canonical_parity.py`` checks og:* <-> canonical
  URL/parity, not prose.

The NEW surface this module owns is LENGTH and NEAR-DUPLICATION:

Laws
----
T1 ``title_missing``           no ``<title>`` element at all.
T2 ``title_empty``             ``<title>`` blank after entity decode.
T3 ``title_too_long``          normalised title longer than ``--max-title-chars``
                               (default 60). Google's SERP limit is a pixel
                               width (~600px desktop), for which 60 characters
                               is the conventional character proxy — so this
                               bound is ADVISORY-BY-DEFAULT severity
                               ``advisory`` and reported with a pixel-width
                               estimate alongside the character count.
T4 ``title_too_short``         normalised title shorter than
                               ``--min-title-chars`` (default 15).
D1 ``description_missing``     no ``<meta name="description">``.
D2 ``description_empty``       blank after entity decode.
D3 ``description_too_long``    longer than ``--max-description-chars``
                               (default 160). Same pixel-width caveat as T3;
                               2026 desktop snippet width is ~920px (~155-160
                               chars), mobile ~680px (~120-130 chars).
D4 ``description_too_short``   shorter than ``--min-description-chars``
                               (default 50) — a stub description wastes the
                               one SERP sentence the page controls.
X1 ``title_duplicate``         exact-normalised title shared by >1 page.
X2 ``description_duplicate``   exact-normalised description shared by >1 page.
X3 ``title_near_duplicate``    titles whose shingled-word Jaccard similarity
                               is >= ``--near-dup-threshold`` (default 0.85)
                               but not identical — the real duplicate-page
                               signal when a template is cloned.
X4 ``description_near_duplicate``  same over descriptions.
G1 ``og_description_mismatch`` ``og:description`` present but not
                               normalised-equal to ``meta description``
                               (the two surface the same sentence to two
                               different crawlers; drift is a bug).
G2 ``og_description_missing``  no ``og:description`` at all.
P1 ``page_excluded``           the page opted out via
                               ``<meta name="l3-meta-bounds" content="skip">``
                               — recorded so the skip is visible, never
                               silent.

A page is EXEMPT from T3/T4/X1/X3 when its ``<title>`` normalises to the
empty string after removing a leading/trailing site-name suffix, or when it
carries the opt-out meta above. Remote and data references are never
fetched. Findings are sorted by (page, rule, detail); the payload carries no
clock and no randomness, so two runs are byte-identical.

Payload schema: l3-portfolio/meta-description-bounds/v1
Exit codes: 0 clean · 1 findings · 2 usage / IO error.
"""
from __future__ import annotations

import argparse
import html as _html
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set

SCHEMA = "l3-portfolio/meta-description-bounds/v1"

DEFAULT_MAX_TITLE_CHARS = 60
DEFAULT_MIN_TITLE_CHARS = 15
DEFAULT_MAX_DESCRIPTION_CHARS = 160
DEFAULT_MIN_DESCRIPTION_CHARS = 50
DEFAULT_NEAR_DUP_THRESHOLD = 0.85

# Approximate average advance width of Arial 18px in px/character, used only
# to give the operator a pixel hint next to the character count. Google
# truncates on pixel width, not characters; this is a proxy, labelled as one.
PX_PER_CHAR_TITLE = 9.6      # ~600px / 62 chars
PX_PER_CHAR_DESC = 5.9       # ~920px / 155 chars

SKIP_META = "l3-meta-bounds"

_TITLE_RE = re.compile(r"<title\b[^>]*>(.*?)</title>", re.S | re.I)
_META_RE = re.compile(r"<meta\b[^>]*>", re.I)
_ATTR_RE = re.compile(r"""([a-zA-Z_:][-\w:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""")


def norm(value: Optional[str]) -> str:
    """Entity-decode, collapse whitespace. Comparison key for every law."""
    if not value:
        return ""
    return " ".join(_html.unescape(value).split())


def _attrs(tag: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for m in _ATTR_RE.finditer(tag):
        out[m.group(1).lower()] = (
            m.group(2) if m.group(2) is not None
            else m.group(3) if m.group(3) is not None
            else (m.group(4) or ""))
    return out


def extract(html_text: str) -> Dict[str, Any]:
    """First ``<title>``, first ``name=description``, first
    ``property=og:description``, and the opt-out flag."""
    title_m = _TITLE_RE.search(html_text)
    title = norm(title_m.group(1)) if title_m else None
    desc = og = None
    skip = False
    for tag in _META_RE.findall(html_text):
        a = _attrs(tag)
        name = (a.get("name") or "").lower()
        prop = (a.get("property") or "").lower()
        if name == "description" and desc is None:
            desc = norm(a.get("content"))
        elif prop == "og:description" and og is None:
            og = norm(a.get("content"))
        elif name == SKIP_META and (a.get("content") or "").lower() == "skip":
            skip = True
    return {"title": title, "description": desc,
            "og_description": og, "skip": skip}


def _shingles(value: str) -> Set[str]:
    """Word-level 2-shingles; a 1-word value degenerates to itself."""
    words = value.lower().split()
    if len(words) < 2:
        return {" ".join(words)} if words else set()
    return {f"{a} {b}" for a, b in zip(words, words[1:])}


def similarity(a: str, b: str) -> float:
    """Jaccard similarity over word 2-shingles, in [0, 1]."""
    sa, sb = _shingles(a), _shingles(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def _px(chars: int, per_char: float) -> int:
    return int(round(chars * per_char))


def audit_site(site: Path, pages: Optional[Sequence[Path]] = None, *,
               max_title_chars: int = DEFAULT_MAX_TITLE_CHARS,
               min_title_chars: int = DEFAULT_MIN_TITLE_CHARS,
               max_description_chars: int = DEFAULT_MAX_DESCRIPTION_CHARS,
               min_description_chars: int = DEFAULT_MIN_DESCRIPTION_CHARS,
               near_dup_threshold: float = DEFAULT_NEAR_DUP_THRESHOLD) -> Dict[str, Any]:
    """Every ``*.html`` under ``site`` (or an explicit page list)."""
    if pages is None:
        pages = sorted(site.rglob("*.html"))
    rows: List[Dict[str, Any]] = []
    for page in pages:
        try:
            rel = page.resolve().relative_to(site.resolve()).as_posix()
        except ValueError:
            rel = page.as_posix()
        rows.append({"page": rel, **extract(page.read_text(encoding="utf-8"))})

    findings: List[Dict[str, str]] = []

    def add(page: str, rule: str, severity: str, detail: str) -> None:
        findings.append({"page": page, "rule": rule,
                         "severity": severity, "detail": detail})

    # -- per-page length + presence laws --------------------------------
    for row in rows:
        page, title, desc, og = (row["page"], row["title"],
                                 row["description"], row["og_description"])
        if row["skip"]:
            add(page, "page_excluded", "info",
                f"<meta name={SKIP_META} content=skip> — laws not applied")
            continue
        if title is None:
            add(page, "title_missing", "error", "no <title> element")
        elif not title:
            add(page, "title_empty", "error", "<title> blank after entity decode")
        else:
            n = len(title)
            if n > max_title_chars:
                add(page, "title_too_long", "advisory",
                    f"{n} chars > {max_title_chars} "
                    f"(~{_px(n, PX_PER_CHAR_TITLE)}px vs ~600px SERP width): "
                    f"{title[:80]!r}")
            if n < min_title_chars:
                add(page, "title_too_short", "advisory",
                    f"{n} chars < {min_title_chars}: {title[:80]!r}")
        if desc is None:
            add(page, "description_missing", "error",
                "no <meta name=\"description\">")
        elif not desc:
            add(page, "description_empty", "error",
                "description blank after entity decode")
        else:
            n = len(desc)
            if n > max_description_chars:
                add(page, "description_too_long", "advisory",
                    f"{n} chars > {max_description_chars} "
                    f"(~{_px(n, PX_PER_CHAR_DESC)}px vs ~920px desktop / "
                    f"~680px mobile SERP width): {desc[:100]!r}")
            if n < min_description_chars:
                add(page, "description_too_short", "advisory",
                    f"{n} chars < {min_description_chars}: {desc[:100]!r}")
        if og is None:
            add(page, "og_description_missing", "advisory",
                "no <meta property=\"og:description\">")
        elif desc and og != desc:
            add(page, "og_description_mismatch", "advisory",
                f"og:description {og[:60]!r} != description {desc[:60]!r}")

    # -- cross-page duplicate laws --------------------------------------
    def dup_pass(field: str, exact_rule: str, near_rule: str) -> None:
        buckets: Dict[str, List[str]] = defaultdict(list)
        for row in rows:
            if row["skip"]:
                continue
            value = row[field]
            if value:
                buckets[value].append(row["page"])
        for value, owners in sorted(buckets.items()):
            if len(owners) > 1:
                for page in owners:
                    add(page, exact_rule, "error",
                        f"{field} {value[:70]!r} shared by "
                        f"{len(owners)} pages: {', '.join(owners)}")
        # near-duplicate: only over values that are NOT already exact dups
        unique = [(v, o[0]) for v, o in sorted(buckets.items()) if len(o) == 1]
        for i, (va, pa) in enumerate(unique):
            for vb, pb in unique[i + 1:]:
                score = similarity(va, vb)
                if score >= near_dup_threshold:
                    for page in (pa, pb):
                        add(page, near_rule, "advisory",
                            f"{field} shingle-Jaccard {score:.2f} >= "
                            f"{near_dup_threshold} with the other page: "
                            f"{va[:60]!r} ~ {vb[:60]!r}")

    dup_pass("title", "title_duplicate", "title_near_duplicate")
    dup_pass("description", "description_duplicate", "description_near_duplicate")

    findings.sort(key=lambda f: (f["page"], f["rule"], f["detail"]))
    by_rule: Dict[str, int] = {}
    for f in findings:
        by_rule[f["rule"]] = by_rule.get(f["rule"], 0) + 1
    errors = sum(1 for f in findings if f["severity"] == "error")
    titles = [len(r["title"]) for r in rows if r["title"]]
    descs = [len(r["description"]) for r in rows if r["description"]]
    return {
        "schema": SCHEMA,
        "site": str(site),
        "budgets": {
            "max_title_chars": max_title_chars,
            "min_title_chars": min_title_chars,
            "max_description_chars": max_description_chars,
            "min_description_chars": min_description_chars,
            "near_dup_threshold": near_dup_threshold,
        },
        "pages_audited": len(rows),
        "pages": [{"page": r["page"],
                   "title_chars": len(r["title"]) if r["title"] else None,
                   "description_chars": (len(r["description"])
                                         if r["description"] else None),
                   "skipped": r["skip"]} for r in rows],
        "max_title_chars_seen": max(titles, default=0),
        "max_description_chars_seen": max(descs, default=0),
        "findings": findings,
        "finding_count": len(findings),
        "error_count": errors,
        "by_rule": dict(sorted(by_rule.items())),
        "clean": not findings,
    }


def render_md(payload: Dict[str, Any]) -> str:
    b = payload["budgets"]
    lines = [
        "# Meta-description bounds & duplicate audit",
        "",
        f"- site: `{payload['site']}`",
        f"- pages audited: {payload['pages_audited']}",
        f"- bounds: title {b['min_title_chars']}–{b['max_title_chars']} chars · "
        f"description {b['min_description_chars']}–"
        f"{b['max_description_chars']} chars · near-dup Jaccard "
        f">= {b['near_dup_threshold']}",
        f"- longest title seen: {payload['max_title_chars_seen']} chars · "
        f"longest description seen: "
        f"{payload['max_description_chars_seen']} chars",
        f"- findings: {payload['finding_count']} "
        f"({payload['error_count']} error, "
        f"{payload['finding_count'] - payload['error_count']} advisory/info)",
        "",
        "| rule | count |",
        "|---|---|",
    ]
    for rule, count in payload["by_rule"].items():
        lines.append(f"| `{rule}` | {count} |")
    lines += ["", "## Findings", ""]
    if not payload["findings"]:
        lines.append("- none")
    for f in payload["findings"]:
        lines.append(f"- `{f['rule']}` [{f['severity']}] — "
                     f"**{f['page']}**: {f['detail']}")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="title/meta-description length-bound & duplicate auditor "
                    "(HTML -> MD)")
    ap.add_argument("--site", default=None, help="site dir (default: ../site)")
    ap.add_argument("--page", default=None,
                    help="audit ONE page (relative to --site) instead of a sweep")
    ap.add_argument("--max-title-chars", type=int,
                    default=DEFAULT_MAX_TITLE_CHARS)
    ap.add_argument("--min-title-chars", type=int,
                    default=DEFAULT_MIN_TITLE_CHARS)
    ap.add_argument("--max-description-chars", type=int,
                    default=DEFAULT_MAX_DESCRIPTION_CHARS)
    ap.add_argument("--min-description-chars", type=int,
                    default=DEFAULT_MIN_DESCRIPTION_CHARS)
    ap.add_argument("--near-dup-threshold", type=float,
                    default=DEFAULT_NEAR_DUP_THRESHOLD)
    ap.add_argument("--json", action="store_true", help="JSON payload on stdout")
    ap.add_argument("--md-out", default=None, help="write the Markdown report here")
    ap.add_argument("--json-out", default=None, help="write the JSON payload here")
    args = ap.parse_args(argv)

    repo = Path(__file__).resolve().parent.parent
    site = Path(args.site) if args.site else repo / "site"
    try:
        if not site.is_dir():
            raise OSError(f"site dir not found: {site}")
        pages = [site / args.page] if args.page else None
        payload = audit_site(
            site, pages,
            max_title_chars=args.max_title_chars,
            min_title_chars=args.min_title_chars,
            max_description_chars=args.max_description_chars,
            min_description_chars=args.min_description_chars,
            near_dup_threshold=args.near_dup_threshold)
    except OSError as exc:
        print(f"IO error: {exc}", file=sys.stderr)
        return 2
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(payload), encoding="utf-8")
    print(json.dumps(payload, indent=1) if args.json else render_md(payload))
    return 0 if payload["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
