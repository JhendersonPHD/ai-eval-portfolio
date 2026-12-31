#!/usr/bin/env python3
"""W212 (mm2, 2026-12-26) — OG image ALT TEXT BUDGET linter.

Read-only, pure-stdlib, offline. Walks HTML under ``--root`` (repeatable,
default ``site``) and audits the ``og:image:alt`` / ``twitter:image:alt``
population against three questions no sibling CLI owns:

Divergence. ``check_og_card_parity.py`` A1 flags missing alt ONLY when
``twitter:card=summary_large_image`` (a card-type completeness rule); a page
declaring og:image under a different or absent card value is invisible to it.
``asset_budget_linter.py`` D4 gates alt on MANIFEST entries (gallery data),
not HTML meta tags. ``check_og_image_dims.py`` / ``check_og_twitter_meta.py``
own URL/dims/handle axes, zero alt. This CLI owns the META-TAG ALT axis:
presence per image declaration, length budget, and cross-page uniqueness.

Laws (schema ``l3-portfolio/og-alt-text-budget/v1``), findings:

B1 alt_missing_for_image    page declares og:image and/or twitter:image (or
                            the twitter:image:src alias) but carries NO
                            non-blank alt on either surface. Card-type
                            agnostic — the W208 A1 hole.
B2 alt_over_hard_limit      alt longer than --alt-max (default 420: X's
                            stated twitter:image:alt limit,
                            thatdevpro.com/reference/html-twitter-cards;
                            developers.facebook.com webmasters docs define
                            og:image:alt without a hard cap — 420 is the
                            strictest shared budget, so it bounds both).

Advisories (rc-neutral):

B3 alt_over_soft_budget     alt length in (--alt-soft, --alt-max]: most
                            clients visually truncate around 125 chars, so
                            the tail is unseen (altkit/supapost 2026 limit
                            sheets; WCAG alt-text guidance 125-150).
B4 duplicate_alt_across_pages  the same normalized alt string labels the
                            image of >= --dup-min DIFFERENT pages: a
                            templated description cannot describe two
                            different images (alt should identify the page's
                            card). Same-page og/twitter agreeing is PARITY,
                            not duplication, and never fires here.
A1 og_vs_twitter_alt_mismatch  both surfaces present on one page, both
                            non-blank, normalized texts differ — the two
                            networks will narrate the same image differently
                            (advisory only: deliberate per-network copy is
                            legal).

Blank/whitespace-only content counts as MISSING (B1), not as a short alt.
``<link rel="image_src">`` legacy is counted in census, never gated.

CLI: ``--root`` (repeatable) ``--out`` ``--json-out`` ``--max-examples``
``--alt-soft`` ``--alt-max`` ``--dup-min`` ``--quiet``. rc: 0 no findings,
1 >= 1 finding, 2 input law (missing root / no HTML, --alt-max < 1,
--alt-soft < 1 or >= --alt-max, --dup-min < 2, output path inside a scanned
root). Deterministic byte output; zero writes under scanned trees.
"""
import argparse
import json
import os
import re
import sys
from html.parser import HTMLParser

TOOL = "check_og_alt_text_budget_cli.py"
VERSION = "1.0.0"
SCHEMA = "l3-portfolio/og-alt-text-budget/v1"

IMG_KEYS = ("og:image", "twitter:image", "twitter:image:src")
ALT_KEYS = ("og:image:alt", "twitter:image:alt")


class Gather(HTMLParser):
    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.metas = []   # (prop_lower, content, line)
        self.link_img = 0

    def handle_starttag(self, tag, attrs):
        a = {str(k).lower(): v for k, v in attrs if v is not None}
        if tag == "meta":
            prop = (a.get("property") or a.get("name") or "").strip().lower()
            if prop in IMG_KEYS or prop in ALT_KEYS:
                self.metas.append((prop, a.get("content") or "",
                                   self.getpos()[0]))
        elif tag == "link" and (a.get("rel") or "").lower() == "image_src":
            self.link_img += 1


def norm(text):
    return re.sub(r"\s+", " ", text or "").strip().lower()


def collect(roots):
    pages = {}
    legacy = 0
    for root in roots:
        for dirpath, dirnames, names in os.walk(root):
            dirnames.sort()
            for name in sorted(names):
                if not name.lower().endswith((".html", ".htm")):
                    continue
                path = os.path.join(dirpath, name)
                try:
                    html = open(path, encoding="utf-8",
                                errors="replace").read()
                except OSError:
                    continue
                g = Gather()
                g.feed(html)
                legacy += g.link_img
                if not g.metas:
                    continue
                rel = os.path.relpath(path)
                cur = pages.setdefault(rel, {"imgs": [], "alts": []})
                for prop, content, line in g.metas:
                    if prop in IMG_KEYS:
                        cur["imgs"].append((prop, content, line))
                    else:
                        cur["alts"].append((prop, content, line))
    return pages, legacy


def scan(roots, alt_soft=125, alt_max=420, dup_min=2):
    pages, legacy = collect(roots)
    findings, advisories = [], []
    census = {"pages_with_meta": len(pages), "image_decls": 0,
              "alt_decls": 0, "blank_alts": 0, "legacy_link_image_src": legacy,
              "pages_with_alt": 0, "pages_alt_mismatch": 0}

    def note(bucket, code, rel, line, detail, stat):
        row = {"code": code, "file": rel, "line": line, "detail": detail,
               "stat": stat[:160]}
        (findings if bucket == "f" else advisories).append(row)

    alt_by_page = {}
    for rel in sorted(pages):
        p = pages[rel]
        census["image_decls"] += len(p["imgs"])
        census["alt_decls"] += len(p["alts"])
        real = [(k, v, ln) for k, v, ln in p["alts"] if norm(v)]
        census["blank_alts"] += len(p["alts"]) - len(real)
        if real:
            census["pages_with_alt"] += 1
        if p["imgs"] and not real:
            note("f", "B1", rel, p["imgs"][0][2],
                 "page declares %s but carries no non-blank og/twitter "
                 "image alt" % ",".join(sorted({k for k, _v, _l in p["imgs"]})),
                 real and "" or p["imgs"][0][1])
        for k, v, ln in real:
            n = len(norm(v))
            alt_by_page.setdefault(norm(v), []).append((rel, ln, n))
            if n > alt_max:
                note("f", "B2", rel, ln,
                     "%s alt is %d chars, above the %d hard cap (X stated "
                     "limit; strictest shared budget)" % (k, n, alt_max), v)
            elif n > alt_soft:
                note("a", "B3", rel, ln,
                     "%s alt is %d chars: past the %d visible-truncation "
                     "soft budget, below the %d hard cap"
                     % (k, n, alt_soft, alt_max), v)
        og = [norm(v) for k, v, _l in real if k == "og:image:alt"]
        tw = [norm(v) for k, v, _l in real if k == "twitter:image:alt"]
        if og and tw and og[0] != tw[0]:
            census["pages_alt_mismatch"] += 1
            note("a", "A1", rel, p["alts"][0][2],
                 "og:image:alt and twitter:image:alt differ — the same card "
                 "image gets two different narrations",
                 og[0][:80] + " | " + tw[0][:80])

    for text in sorted(alt_by_page):
        rows = alt_by_page[text]
        pageset = sorted({rel for rel, _l, _n in rows})
        if len(pageset) >= dup_min:
            rel, ln, n = rows[0]
            note("a", "B4", rel, ln,
                 "identical %d-char alt labels the image of %d distinct "
                 "pages (%s%s)" % (n, len(pageset), ", ".join(pageset[:3]),
                                   ", …" if len(pageset) > 3 else ""), text)

    order = lambda r: (r["file"], r["line"], r["code"])
    return (sorted(findings, key=order), sorted(advisories, key=order),
            census)


def render_md(findings, advisories, census, totals, rc):
    L = ["# og image alt-text budget (W212)", ""]
    L.append("schema `%s` v%s · read-only stdlib · presence (B1), hard cap "
             "(B2), soft budget (B3), cross-page dupes (B4), og×twitter "
             "mismatch (A1)" % (SCHEMA, VERSION))
    L.append("")
    L.append("|census|value|")
    L.append("|---|---|")
    for k in sorted(census):
        L.append("|%s|%s|" % (k, census[k]))
    L.append("")
    L.append("**Findings:** %d  |  **Advisories:** %d  |  **rc:** %d"
             % (totals["findings"], totals["advisories"], rc))
    L.append("")
    for r in findings:
        L.append("- (%s) %s:%d %s" % (r["code"], r["file"], r["line"],
                                      r["detail"]))
    for r in advisories:
        L.append("- (%s) %s:%d %s" % (r["code"], r["file"], r["line"],
                                      r["detail"]))
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="W212 og image alt-text budget "
                                 "linter (read-only stdlib, offline)")
    ap.add_argument("--root", action="append", default=None)
    ap.add_argument("--out")
    ap.add_argument("--json-out")
    ap.add_argument("--max-examples", type=int, default=20)
    ap.add_argument("--alt-soft", type=int, default=125)
    ap.add_argument("--alt-max", type=int, default=420)
    ap.add_argument("--dup-min", type=int, default=2)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    roots = args.root or ["site"]

    def bail(msg):
        sys.stderr.write("%s: error: %s\n" % (TOOL, msg))
        return 2

    if args.max_examples < 1:
        return bail("--max-examples must be >= 1")
    if args.alt_max < 1:
        return bail("--alt-max must be >= 1")
    if args.alt_soft < 1 or args.alt_soft >= args.alt_max:
        return bail("--alt-soft must be in [1, --alt-max)")
    if args.dup_min < 2:
        return bail("--dup-min must be >= 2 (cross-page needs 2+)")
    for r in roots:
        if not os.path.isdir(r):
            return bail("root not a directory: %s" % r)
    any_html = False
    for r in roots:
        for _d, _n, names in os.walk(r):
            if any(n.lower().endswith((".html", ".htm")) for n in names):
                any_html = True
                break
    if not any_html:
        return bail("no HTML under roots: %s" % ", ".join(roots))
    scanned = [os.path.abspath(r) for r in roots]
    for out in (args.out, args.json_out):
        if out:
            ab = os.path.abspath(out)
            if any(ab == s or ab.startswith(s + os.sep) for s in scanned):
                return bail("output path inside scanned root: %s" % out)

    findings, advisories, census = scan(roots, args.alt_soft, args.alt_max,
                                        args.dup_min)
    totals = {c: sum(1 for f in findings if f["code"] == c)
              for c in ("B1", "B2")}
    totals.update({c: sum(1 for a in advisories if a["code"] == c)
                   for c in ("B3", "B4", "A1")})
    totals["findings"] = len(findings)
    totals["advisories"] = len(advisories)
    rc = 1 if findings else 0
    payload = {"tool": TOOL, "version": VERSION, "schema": SCHEMA,
               "roots": roots, "alt_soft": args.alt_soft,
               "alt_max": args.alt_max, "dup_min": args.dup_min,
               "exit_code": rc, "totals": totals, "census": census,
               "findings": findings[:args.max_examples],
               "findings_total": len(findings),
               "advisories": advisories[:args.max_examples],
               "advisories_total": len(advisories)}
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=1, sort_keys=True)
            fh.write("\n")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(render_md(payload["findings"], payload["advisories"],
                               census, totals, rc))
    if not args.quiet:
        print("W212 og alt budget: pages=%d alts=%d findings=%d (B1=%d B2=%d) "
              "advisories=%d (B3=%d B4=%d A1=%d) rc=%d"
              % (census["pages_with_meta"], census["alt_decls"],
                 totals["findings"], totals["B1"], totals["B2"],
                 totals["advisories"], totals["B3"], totals["B4"],
                 totals["A1"], rc))
    return rc


if __name__ == "__main__":
    sys.exit(main())
