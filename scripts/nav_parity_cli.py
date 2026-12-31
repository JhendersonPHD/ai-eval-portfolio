#!/usr/bin/env python3
"""nav_parity_cli.py — header/footer navigation link PARITY across pages (W488).

Read-only, stdlib-only, offline, deterministic (sorted everywhere, no clock,
no network, no mtime). Walks every ``*.html`` under ``--root`` (default
``site``), extracts each page's repeated CHROME regions — top nav and footer
— and verifies the WCAG "repeated components are identical" contract:
navigation mechanisms repeated across pages must lead to the same
destination, under the same label, in the same relative order (WCAG 2.2 SC
3.2.4 — https://www.w3.org/WAI/WCAG22/Understanding/consistent-navigation.html).

WHY THIS CLI EXISTS (incumbents read before writing; all stay in force)
----------------------------------------------------------------------
The repo has FIVE link tools and none of them joins chrome sets ACROSS
pages: ``check_internal_links.py`` (W282), ``check_link_anchor_graph.py``
(W247 L1-L3) and ``portfolio_link_graph_cli.py`` (W475 G1-G4) all ask
whether a reference RESOLVES — a nav pointing at a live file is clean to
them even when 40 pages label that destination "OSS Tools" and one says
"Open Source". ``favicon_link_parity_cli.py`` (W270) has "parity" in its
name but joins icon declarations to DISK, not pages to pages.
``sitemap_route_diff_cli.py`` (W482) diffs sitemap↔disk, never rendered
nav. ``aria_landmark_audit_cli``/``landmark_a11y_reachability_cli``
(W268/W461) own landmark markup shape and AT-tree reachability, not
destination identity. pa11y-family linters check single pages; site-wide
chrome consistency has no off-the-shelf checker — this CLI owns it.

REGIONS (structural, not class-name-dependent)
----------------------------------------------
A link is TOP chrome when it opens inside a ``<header>``/``<nav>`` that
STARTED before the page's first ``<main>``/``<h1>`` (the banner above body
content); FOOT chrome when it sits inside a ``<footer>`` element or a
``div/nav/section/aside`` whose class carries a ``footer``/``foot-nav``
token (``footnote`` never matches — token must be ``footer`` or end with
``-footer``, or be ``foot-nav``). A top link inside a foot frame is FOOT
(footers win). Region flags are snapshotted when ``<a>`` OPENS, so
``<nav><a>x</nav>`` malformed overlap still lands in top.

LAWS (severity; advisories never move rc unless ``--strict-advisories``):

  P1 label_destination_conflict  ERROR   one normalized label, used in the
                                          same region on >= 2 pages,
                                          resolves to >= 2 distinct
                                          destination keys — the literal
                                          SC 3.2.4 violation and the
                                          classic typo (footer "Videos" ->
                                          video.html while every other
                                          page ships videos.html).
  P2 destination_label_variants  ADVISORY one destination key carries >= 2
                                          normalized labels in a region
                                          across pages: the same function
                                          under two names.
  P3 chrome_membership_drift     ADVISORY a CANONICAL top label (present
                                          on >= ``--min-coverage`` of
                                          pages that have any comparable
                                          top link) missing from one such
                                          page's top region. Extras are
                                          census-only: a hub page adding a
                                          local link is design, not drift.
  P4 chrome_order_divergence     ADVISORY shared canonical labels appear
                                          in an order that disagrees with
                                          the reference page (SC 3.2.4's
                                          "same relative order");
                                          reference = top-chrome page with
                                          the most canonical labels, tie
                                          -> path order. One row per page,
                                          first inverted pair cited.
  P5 region_absent               ADVISORY page exposes no comparable top
                                          chrome links or no footer links
                                          at all. Census law: print
                                          sheets / embeds legitimately
                                          ship bare chrome.

DESTINATION KEY (pinned in tests): external (scheme or ``//``) and
utility (``mailto:``/``tel:``/``javascript:``/``data:``/``sms:``) hrefs are
skipped into ``external_skipped``; a PURE ``#fragment`` link is page-local
and skipped into ``fragment_links``; everything else is resolved against
the linking page's directory (RFC 3986) to a scan-root-relative key —
``../audit.html`` from ``case-studies/`` and ``audit.html`` from the root
are ONE destination, never a fake conflict. Keys stay case- and
slash-sensitive (``Videos.html`` vs ``videos.html`` IS drift);
``--fold-query`` / ``--fold-fragment`` collapse ``?``/``#`` for audits
that want page-level identity only (per-case deep links like
``playground.html?case=cs27`` are design, not drift). A label used for
>1 destination WITHIN one page is internally ambiguous (two menu entries
sharing a word): it is censused in ``ambiguous_labels`` and excluded from
P1 so it cannot fabricate cross-page conflicts. LABEL = ``aria-label``/
``title`` when present (icon links label via aria-label), else
whitespace-collapsed visible text, casefolded; empty label ->
``label_less`` census, never joined.

Input law: ``--root`` missing / not a directory, or zero HTML pages found ->
rc 2 on stderr, no traceback. Exit codes: 0 clean, 1 error-severity findings
(+advisories under ``--strict-advisories``), 2 input law. Pure functions
(``norm_label``, ``dest_key``, ``resolve_key``, ``extract_regions``,
``audit``) are importable for the pytest pins.

Usage:
  python3 scripts/nav_parity_cli.py --root site
  python3 scripts/nav_parity_cli.py --root site --min-coverage 0.7 --json-out r.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/nav-parity/v1"

_EXTERNAL = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//)", re.I)  # scheme or //host
_UTIL = re.compile(r"^(?:mailto:|tel:|javascript:|data:|sms:)", re.I)
_BODY_START = re.compile(r"<(?:main|h1)\b", re.I)
_FOOT_TOKEN = re.compile(r"^(?:footer|foot-nav)$|-footer$", re.I)
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"}
FOOT_TAGS = ("div", "nav", "section", "aside")


def norm_label(raw: str) -> str:
    """Whitespace-collapsed, casefolded link text for cross-page joins."""
    return " ".join(raw.split()).casefold()


def dest_key(href: str) -> Optional[str]:
    """Comparable destination key, or None = not cross-page comparable.

    None = empty, external/utility scheme, or pure ``#fragment`` (its
    meaning is page-local). Otherwise path+query+fragment kept verbatim
    (trimmed) — case- and slash-sensitive ON PURPOSE: ``Videos.html`` vs
    ``videos.html`` is exactly the drift this gate exists to print.
    """
    h = (href or "").strip()
    if not h or _UTIL.match(h) or _EXTERNAL.match(h):
        return None
    if h.startswith("#"):
        return None
    return h


def resolve_key(href: str, page_dir: str = "", fold_query: bool = False,
                fold_fragment: bool = False) -> Optional[str]:
    """Site-root-relative destination key (RFC 3986 relative resolution).

    ``dest_key`` is verbatim, which alone would report the same file twice:
    a page in ``case-studies/`` writes ``../audit.html`` while a root page
    writes ``audit.html`` — one destination, two strings, and a false P1.
    Resolving against the linking page's directory collapses those depth
    aliases, so a P1 conflict means the label really does lead somewhere
    different. ``/x`` is treated as site-root-relative (the site is deployed
    at the domain root). Keys stay case- and slash-sensitive otherwise.

    ``fold_query`` / ``fold_fragment`` collapse ``?``/``#`` onto the path:
    a nav that deep-links ``playground.html?case=cs27`` is a deliberate
    per-case entry, not drift. Off by default; enable to audit page-level
    consistency only.
    """
    h = dest_key(href)
    if h is None:
        return None
    frag = ""
    if "#" in h:
        h, frag = h.split("#", 1)
        frag = "#" + frag
    query = ""
    if "?" in h:
        h, query = h.split("?", 1)
        query = "?" + query
    h = h.strip()
    if h.startswith("/"):
        raw = h.lstrip("/")
    else:
        raw = (page_dir.rstrip("/") + "/" + h) if page_dir else h
    out: List[str] = []
    for tok in raw.split("/"):
        if tok in ("", "."):
            continue
        if tok == "..":
            if out:
                out.pop()
            continue
        out.append(tok)
    key = "/".join(out)
    if not fold_query:
        key += query
    if not fold_fragment:
        key += frag
    return key or "/"


# ---------------------------------------------------------------- extraction

def _is_foot_frame(tag: str, cls: str) -> bool:
    if tag == "footer":
        return True
    if tag in FOOT_TAGS and cls:
        return any(_FOOT_TOKEN.search(tok) for tok in cls.split())
    return False


class _PageChrome(HTMLParser):
    """Collect comparable top-chrome and footer-chrome links, one pass."""

    def __init__(self, body_pos: Optional[Tuple[int, int]], page_dir: str = "",
                 fold_query: bool = False, fold_fragment: bool = False) -> None:
        super().__init__(convert_charrefs=True)
        self._fold: Tuple[object, ...] = (page_dir, fold_query, fold_fragment)
        self.top: List[Dict[str, object]] = []
        self.foot: List[Dict[str, object]] = []
        self.fragment_links = 0
        self.external_skipped = 0
        self.label_less = 0
        self._body_pos = body_pos            # (line, col) of first <main>/<h1>
        self._stack: List[Tuple[str, bool, bool]] = []  # tag, top_f, foot_f
        self._top_depth = 0
        self._foot_depth = 0
        self._a: Optional[Dict[str, object]] = None
        self._buf: List[str] = []

    def handle_starttag(self, tag: str, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag in VOID:
            return  # void elements push nothing
        foot_f = _is_foot_frame(tag, a.get("class", ""))
        top_f = (not foot_f) and tag in ("header", "nav") and (
            self._body_pos is None or self.getpos() < self._body_pos)
        self._stack.append((tag, top_f, foot_f))
        if foot_f:
            self._foot_depth += 1
        elif top_f:
            self._top_depth += 1
        if tag == "a":
            self._finish_a()   # implicit close: browsers end the open <a>
            raw = a.get("href", "")
            key = dest_key(raw)
            if key is None:
                if raw.strip().startswith("#"):
                    self.fragment_links += 1
                elif raw.strip():
                    self.external_skipped += 1
            else:
                key = resolve_key(raw, str(self._fold[0]),
                                  bool(self._fold[1]), bool(self._fold[2]))
            self._a = {"href": raw, "dest": key, "line": self.getpos()[0],
                       "aria": (a.get("aria-label") or a.get("title") or "").strip(),
                       "in_top": self._top_depth > 0 and self._foot_depth == 0,
                       "in_foot": self._foot_depth > 0}
            self._buf = []

    def handle_startendtag(self, tag, attrs):
        if tag == "a":  # <a ... /> is valid XHTML-ish markup
            self.handle_starttag(tag, attrs)
            self.handle_endtag(tag)
        # other self-closed tags carry no collectable link state

    def handle_data(self, data):
        if self._a is not None:
            self._buf.append(data)

    def _finish_a(self) -> None:
        """Record the currently open <a>; called on </a> and at EOF."""
        if self._a is None:
            return
        a = self._a
        self._a = None
        label = norm_label(str(a["aria"]) or " ".join(self._buf))
        if a["dest"] is None:
            return
        if not label:
            self.label_less += 1
            return
        rec = {"label": label, "dest": str(a["dest"]),
               "href": a["href"], "line": a["line"]}
        if a["in_foot"]:
            self.foot.append(rec)
        elif a["in_top"]:
            self.top.append(rec)

    def handle_endtag(self, tag: str):
        if tag in VOID:
            return
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i][0] == tag:
                for _, tf, ff in self._stack[i:]:
                    if ff:
                        self._foot_depth = max(0, self._foot_depth - 1)
                    elif tf:
                        self._top_depth = max(0, self._top_depth - 1)
                del self._stack[i:]
                break
        if tag == "a":
            self._finish_a()

    def close(self):
        super().close()
        self._finish_a()   # an unclosed <a> at EOF still counts


def _off_to_pos(text: str, offset: int) -> Tuple[int, int]:
    line = text.count("\n", 0, offset) + 1
    col = offset - (text.rfind("\n", 0, offset) + 1)
    return (line, col)


def extract_regions(text: str, page_dir: str = "", fold_query: bool = False,
                    fold_fragment: bool = False) -> Dict[str, object]:
    """{'top', 'foot', 'fragment_links', 'external_skipped', 'label_less'}."""
    m = _BODY_START.search(text)
    body_pos = _off_to_pos(text, m.start()) if m else None
    p = _PageChrome(body_pos, page_dir, fold_query, fold_fragment)
    try:
        p.feed(text)
        p.close()
    except Exception:
        pass  # malformed HTML: keep whatever balanced
    return {"top": p.top, "foot": p.foot, "fragment_links": p.fragment_links,
            "external_skipped": p.external_skipped, "label_less": p.label_less}


# -------------------------------------------------------------------- audit

def _rel(base: Path, page: Path) -> str:
    try:
        return page.relative_to(base).as_posix()
    except ValueError:
        return page.name


def _page_dir(root: Path, page: Path) -> str:
    """Linking page's directory relative to its scan root (resolve_key base).

    Root-relative keys make ``/audit.html`` (from any depth) and
    ``../audit.html`` (from ``case-studies/``) collapse to the one key
    ``audit.html``. ``/x`` therefore means the scan root; scan one root per
    invocation (the default ``site``) for a site-wide audit.
    """
    d = _rel(root, page.parent)
    return "" if d == "." else d


def audit(roots: List[str], base: Path, min_coverage: float,
          allow: List[re.Pattern], fold_query: bool = False,
          fold_fragment: bool = False) -> Dict[str, object]:
    pages: List[Tuple[Path, Path]] = []
    for r in roots:
        root = base / r
        pages.extend((root, p) for p in sorted(root.rglob("*.html")))

    page_data: List[Dict[str, object]] = []
    census = {"fragment_links": 0, "external_skipped": 0, "label_less": 0}
    for root, page in pages:
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        reg = extract_regions(text, _page_dir(root, page), fold_query,
                              fold_fragment)
        for k in census:
            census[k] += int(reg[k])  # type: ignore[index]
        page_data.append({"page": _rel(base, page),
                          "top": reg["top"], "foot": reg["foot"]})

    findings: List[Dict[str, object]] = []

    def add(law: str, sev: str, detail: str, **kw: object) -> None:
        hay = str(kw.get("page", "")) + " " + detail
        if any(rx.search(hay) for rx in allow):
            return
        findings.append({"law": law, "severity": sev, "detail": detail, **kw})

    ambiguous_labels = 0
    for region in ("top", "foot"):
        by_label: Dict[str, Dict[str, set]] = {}
        by_dest: Dict[str, Dict[str, set]] = {}
        for pd in page_data:
            pg = str(pd["page"])
            seen: Dict[str, set] = {}
            for link in pd[region]:  # type: ignore[index]
                seen.setdefault(str(link["label"]), set()).add(str(link["dest"]))
            # A page that maps one label to >1 destination is internally
            # ambiguous (two menu entries sharing a word, or a label reused
            # for a section). Joining it across pages would fabricate
            # conflicts that do not exist, so such labels are censused and
            # excluded from P1; they still feed P2 and the link counts.
            ambiguous_labels += sum(1 for v in seen.values() if len(v) > 1)
            for lab, dsts in seen.items():
                if len(dsts) == 1:
                    by_label.setdefault(lab, {}) \
                            .setdefault(next(iter(dsts)), set()).add(pg)
            for link in pd[region]:  # type: ignore[index]
                by_dest.setdefault(str(link["dest"]), {}) \
                         .setdefault(str(link["label"]), set()).add(pg)
        for lab in sorted(by_label):
            dsts = by_label[lab]
            if len(dsts) > 1:
                pages_hit = sorted({p for v in dsts.values() for p in v})
                shown = " | ".join(f"{d} ({', '.join(sorted(v)[:3])})"
                                   for d, v in sorted(dsts.items(),
                                                      key=lambda kv: kv[0].lower()))
                add("P1", "error",
                    f'label "{lab}" carries {len(dsts)} destinations in '
                    f"{region} chrome: {shown}",
                    region=region, label=lab, destinations=sorted(dsts),
                    pages=pages_hit)
        for dst in sorted(by_dest):
            labs = by_dest[dst]
            if len(labs) > 1:
                add("P2", "advisory",
                    f"destination {dst} labelled {' / '.join(sorted(labs))} "
                    f"across {region} chrome",
                    region=region, dest=dst, labels=sorted(labs),
                    pages=sorted({p for v in labs.values() for p in v}))
    census["ambiguous_labels"] = ambiguous_labels

    # canonical top set = labels on >= min-coverage of top-chrome pages
    top_pages = [pd for pd in page_data if pd["top"]]  # type: ignore[index]
    n = len(top_pages)
    canonical: List[str] = []
    if n:
        lab_pages: Dict[str, set] = {}
        for pd in top_pages:
            for link in pd["top"]:  # type: ignore[index]
                lab_pages.setdefault(str(link["label"]), set()) \
                          .add(str(pd["page"]))
        # canonical order = most shared first, then alphabetical; ties make
        # the reference page the broadest chrome, which is the intent.
        canonical = sorted((l for l in sorted(lab_pages)
                           if len(lab_pages[l]) / n >= min_coverage),
                          key=lambda l: (-len(lab_pages[l]), l))
        for l in canonical:
            for pd in top_pages:
                labs = {str(x["label"]) for x in pd["top"]}  # type: ignore[index]
                if l not in labs:
                    add("P3", "advisory",
                        f'top chrome missing canonical "{l}" '
                        f"(on {len(lab_pages[l])}/{n} pages)",
                        page=str(pd["page"]), region="top", label=l)
        ref = min(top_pages,
                  key=lambda pd: (-sum(1 for x in pd["top"]  # type: ignore[index]
                                       if str(x["label"]) in canonical),
                                   str(pd["page"])))
        ref_order: List[str] = []
        for x in ref["top"]:  # type: ignore[index]
            l = str(x["label"])
            if l in canonical and l not in ref_order:
                ref_order.append(l)
        ref_pos = {l: i for i, l in enumerate(ref_order)}
        for pd in top_pages:
            if pd is ref:
                continue
            order: List[str] = []
            for x in pd["top"]:  # type: ignore[index]
                l = str(x["label"])
                if l in ref_pos and l not in order:
                    order.append(l)
            ranks = [ref_pos[l] for l in order]
            swapped = None
            for i in range(len(order)):
                for j in range(i + 1, len(order)):
                    if ranks[i] > ranks[j]:
                        swapped = (order[i], order[j])
                        break
                if swapped:
                    break
            if swapped:
                add("P4", "advisory",
                    f'top chrome order diverges from {ref["page"]}: '
                    f'"{swapped[0]}" before "{swapped[1]}"',
                    page=str(pd["page"]), region="top", swapped=list(swapped),
                    reference=str(ref["page"]))

    for pd in page_data:
        if not pd["top"]:  # type: ignore[index]
            add("P5", "advisory", "no comparable top-nav links detected",
                page=str(pd["page"]), region="top")
        if not pd["foot"]:  # type: ignore[index]
            add("P5", "advisory", "no footer chrome links detected",
                page=str(pd["page"]), region="foot")

    findings.sort(key=lambda f: (f["law"], str(f.get("page", "")),
                                 str(f.get("label", "")), str(f["detail"])))
    counts = {"P1": 0, "P2": 0, "P3": 0, "P4": 0, "P5": 0}
    for f in findings:
        counts[str(f["law"])] += 1
    errs = sum(1 for f in findings if f["severity"] == "error")
    return {
        "schema": SCHEMA,
        "summary": {
            "pages": len(page_data),
            "pages_with_top_chrome": n,
            "pages_with_footer_chrome": sum(1 for pd in page_data if pd["foot"]),  # type: ignore[index]
            "top_links": sum(len(pd["top"]) for pd in page_data),  # type: ignore[index]
            "footer_links": sum(len(pd["foot"]) for pd in page_data),  # type: ignore[index]
            "canonical_top_labels": len(canonical),
            "findings": len(findings), "errors": errs,
            "advisories": len(findings) - errs, "by_law": counts,
            "census": census,
        },
        "canonical_top": canonical,
        "findings": findings,
    }


# ----------------------------------------------------------------- reporting

def to_markdown(rep: Dict[str, object]) -> str:
    s = rep["summary"]  # type: ignore[index]
    lines = ["# header/footer nav link parity", ""]
    lines.append(f"- pages {s['pages']} · top-chrome pages "
                 f"{s['pages_with_top_chrome']} · footer-chrome pages "
                 f"{s['pages_with_footer_chrome']} · links top "
                 f"{s['top_links']} foot {s['footer_links']} · canonical "
                 f"labels {s['canonical_top_labels']}")
    lines.append(f"- findings: {s['findings']} (errors {s['errors']}, "
                 f"advisories {s['advisories']}) "
                 + " ".join(f"{k}={v}" for k, v in s["by_law"].items()))
    lines.append(f"- census: fragment links {s['census']['fragment_links']}, "
                 f"external/utility skipped {s['census']['external_skipped']}, "
                 f"label-less comparable links {s['census']['label_less']}")
    lines.append("")
    for f in rep["findings"]:  # type: ignore[index]
        lines.append(f"|{f['law']}|{f['severity']}|{f.get('page', '-')}|"
                     f"{f.get('region', '-')}|{f['detail']}|")
    if not rep["findings"]:  # type: ignore[index]
        lines.append("findings: none")
    return "\n".join(lines) + "\n"


def main(argv: List[str]) -> int:
    ap = argparse.ArgumentParser(description="header/footer nav link parity (W488)")
    ap.add_argument("--root", action="append", dest="roots", default=None,
                    help="directory under --base to scan (repeatable); default site")
    ap.add_argument("--base", type=Path, default=Path("."))
    ap.add_argument("--min-coverage", type=float, default=0.5,
                    help="fraction of top-chrome pages a label needs to be canonical")
    ap.add_argument("--allow", action="append", default=[],
                    help="regex; findings whose page+detail match are dropped (repeatable)")
    ap.add_argument("--fold-query", action="store_true",
                    help="fold ?query into the key: per-case deep links stop counting as drift")
    ap.add_argument("--fold-fragment", action="store_true",
                    help="fold #fragment into the key: in-page anchors stop splitting labels")
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true", help="print JSON to stdout")
    ap.add_argument("--json-out", type=Path, default=None)
    ap.add_argument("--md-out", type=Path, default=None)
    args = ap.parse_args(argv)

    roots = args.roots or ["site"]
    if not all((args.base / r).is_dir() for r in roots):
        print("input law: --root missing or not a directory", file=sys.stderr)
        return 2
    if not any(list((args.base / r).rglob("*.html")) for r in roots):
        print("input law: zero HTML pages under roots", file=sys.stderr)
        return 2
    try:
        allow = [re.compile(p) for p in args.allow]
    except re.error as e:
        print(f"input law: bad --allow regex: {e}", file=sys.stderr)
        return 2

    rep = audit(roots, args.base, args.min_coverage, allow,
                args.fold_query, args.fold_fragment)
    s = rep["summary"]
    print(f"{s['pages']} pages, top-chrome on {s['pages_with_top_chrome']}, "
          f"footer on {s['pages_with_footer_chrome']}, "
          f"{s['top_links']}/{s['footer_links']} top/foot comparable links, "
          f"{s['canonical_top_labels']} canonical labels")
    by = " ".join(f"{k}={v}" for k, v in s["by_law"].items() if v)
    print("findings: " + (by if by else "none"))
    for f in rep["findings"][:40]:  # type: ignore[index]
        print(f"  {f['law']} [{f['severity']}] {f.get('page', '-')} {f['detail']}")
    errs = sum(1 for f in rep["findings"]  # type: ignore[index]
               if f["severity"] == "error"
               or (args.strict_advisories and f["severity"] == "advisory"))
    rc = 1 if errs else 0
    payload = json.dumps(rep, indent=1, sort_keys=True)
    if args.json:
        print(payload)
    if args.json_out:
        args.json_out.write_text(payload, encoding="utf-8")
    if args.md_out:
        args.md_out.write_text(to_markdown(rep), encoding="utf-8")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
