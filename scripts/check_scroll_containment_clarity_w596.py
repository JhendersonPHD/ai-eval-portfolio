#!/usr/bin/env python3
"""Wave 596: scroll CONTAINMENT (not just scrollability) + an exec plainness floor.

Two existing laws already cover this bucket's ground, and neither one covers
this defect class:

* `check_all_tables_scroll.py` / `check_long_table_scrollport_site_wide.py`
  prove a wide table HAS a scrollport (a `.tw` wrapper, or a capped
  `data-long-table` box). They never ask what happens when that scrollport
  reaches its end.
* `check_exec_bluf_ratchet_w589.py` caps exec sentence LENGTH. It never asks
  whether the vocabulary is plain.

The gap on the CSS side is chaining. Per MDN, a scroll container only stops
handing its leftover scroll delta to its parent when the container ITSELF
declares `overscroll-behavior[-x|-y]`; an ancestor's declaration does not
protect it, and the default `auto` lets the gesture continue in the page.

  https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/overscroll-behavior-x

So on a phone, dragging a `.tw` table to its right edge can keep scrolling the
document sideways: the reader loses their place in the page while trying to
read a row. `style.css` learned this and contains `.tw` (style.css:426) plus
the `:not(.tw table)` mobile fallback rules; the forty-odd per-lab sheets that
were spun off afterwards never got the second half of the pattern. They ship a
scroller without a boundary.

Honesty about what this gate can and cannot prove (adversary pass, 2026-12-31,
verdict SUSPECT): a static scan cannot show that a given wrapper actually
overflows at a given viewport, and chaining only fires at the scroll boundary.
So S1/S2 are NOT defect claims — they are an undeclared-containment ratchet,
the same shape W589 chose: today's measured counts are frozen per file, no
file may get worse, no new file may join, and an improvement FAILS until the
entry is deleted. The ceiling only ever moves down.

S3 is a straight floor, not a ratchet. Flesch Reading Ease (Flesch 1948; the
plain-language benchmark the Australian Government Style Manual and the WHO
reader-information standard are written against) over the PARAGRAPH prose of
every exec zone on the site. No exec block may drop below the floor, which
freezes today's vocabulary-plainness best and makes any later jargon dump red.

  https://www.stylemanual.gov.au/writing-and-designing-content/clear-language-and-writing-style
  https://www.who.int/publications/i/item/9789240063258

Advisories (never fail the gate, always printed): A1 = non-table scroll
containers with no containment (nav strips, `pre`/`code` blocks, chart
scrollers) — the same class, but whether chaining is undesirable there is a
design call, not a law; A2 = a page shipping tables with no exec zone at all.

Zone extraction is NOT re-implemented: S3 runs through the incumbent
`check_all_tables_scroll.exec_zones` (W413), so this gate and the two existing
exec gates can never disagree about what an exec summary is.

Stdlib only, read-only, deterministic (`generated_utc: null`; no timestamps, no
dict-order leakage). Exit 0 clean, 1 violations, 2 usage.

  python3 scripts/check_scroll_containment_clarity_w596.py
      [--root site] [--floor 44.0] [--min-words 8]
      [--strict] [--verbose] [--json-out PATH]
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "l3-portfolio/scroll-containment-clarity/v1"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_all_tables_scroll import exec_zones  # noqa: E402

# ---------------------------------------------------------------- CSS scanning

COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
STRING_RE = re.compile(r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'")
STYLE_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.S | re.I)

# @-rules whose bodies are declarations/keys, never selectable scroll boxes.
NON_RULE_AT = re.compile(r"^@(keyframes|-webkit-keyframes|-moz-keyframes|font-face|page|viewport|import|charset|namespace)")
# @-rules whose bodies DO contain ordinary rules; recurse into them.
CONDITIONAL_AT = re.compile(r"^@(media|supports|layer|container|scope)")

# A selector in the table-scroller family. The sheets spell the wrappers five
# ways (.tw, *-table-wrap, *-table-scroll, *-scrollport, *-table-shell), and the
# W218 mobile fallback scrolls the BARE table (`main table:not(.tw table)`), so
# any rule whose selector names a table / .tw / scrollport counts.
TABLE_WRAP_RE = re.compile(r"(?i)(?:\.tw(?![\w-])|\btable\w*|scrollport)")
OVERFLOW_X_RE = re.compile(r"(?i)overflow-x\s*:\s*(auto|scroll)")
OVERFLOW_Y_RE = re.compile(r"(?i)overflow-y\s*:\s*(auto|scroll)")
OVERFLOW_BOTH_RE = re.compile(r"(?i)(?:^|[;{\s])overflow\s*:\s*(auto|scroll)\s*(?:;|\s|$)")
OVERSCROLL_RE = re.compile(r"(?i)overscroll-behavior")
DECL_SPLIT_RE = re.compile(r"[;{}]")


def css_rules(css: str, base: int = 0):
    """Yield (selector, declarations, offset) for every *rule* in a stylesheet.

    `offset` is the character index of the selector, so callers can report a
    1-based line. Braces are matched by counting, so `@media`/`@supports`
    wrappers are unwrapped and their inner rules reported with their own
    selectors and true offsets. Keyframes, `@font-face` and `@page` bodies are
    skipped: they can never be a scroller. A bare declaration list in a
    conditional prelude has no selector and is dropped with the wrapper.
    """
    out = []
    i, n = 0, len(css)
    while i < n:
        open_at = css.find("{", i)
        if open_at < 0:
            break
        selector = css[i:open_at].strip().split("}")[-1].split(";")[-1].strip()
        depth, j = 1, open_at + 1
        while j < n and depth:
            if css[j] == "{":
                depth += 1
            elif css[j] == "}":
                depth -= 1
            j += 1
        body = css[open_at + 1 : j - 1]
        if NON_RULE_AT.match(selector) or selector.startswith("@") and not CONDITIONAL_AT.match(selector):
            i = j
            continue
        if CONDITIONAL_AT.match(selector):
            out.extend(css_rules(body, base + open_at + 1))
        elif selector:
            out.append((selector, body, base + css.rfind(selector[0], i, open_at)))
        i = j
    return out


def axis_of(body: str):
    """Which axes this declaration block scrolls on ('x', 'y', or None)."""
    decls = [d for d in DECL_SPLIT_RE.split(body) if ":" in d]
    x = any(OVERFLOW_X_RE.search(d) for d in decls)
    y = any(OVERFLOW_Y_RE.search(d) for d in decls)
    if OVERFLOW_BOTH_RE.search(body.replace("\n", ";")):
        x = y = True
    return ("x" if x else "") + ("y" if y else "") or None


def scan_sources(root: Path):
    """One row per scrolling CSS rule across the site.

    `source` is a site-relative posix path: a .css file, or the .html page whose
    inline <style> carried the rule. `line` is the 1-based line of the selector.
    """
    rows = []
    html_pages = [p for p in sorted(root.rglob("*.html")) if STYLE_RE.search(p.read_text(errors="ignore"))]
    for path in sorted(root.rglob("*.css")) + html_pages:
        text = path.read_text(errors="ignore")
        chunks = []
        if path.suffix == ".css":
            chunks.append((text, 1))
        else:
            for m in STYLE_RE.finditer(text):
                chunks.append((m.group(1), text[: m.start(1)].count("\n") + 1))
        for css, line_offset in chunks:
            blanked = COMMENT_RE.sub(lambda m: " " * len(m.group(0)), css)
            blanked = STRING_RE.sub(lambda m: " " * len(m.group(0)), blanked)
            for selector, body, off in css_rules(blanked):
                axis = axis_of(body)
                if not axis:
                    continue
                rows.append(
                    {
                        "source": path.relative_to(root).as_posix(),
                        "line": line_offset + blanked.count("\n", 0, off),
                        "selector": " ".join(selector.split())[:160],
                        "family": "table" if TABLE_WRAP_RE.search(selector) else "other",
                        "axis": axis,
                        "contained": bool(OVERSCROLL_RE.search(body)),
                    }
                )
    return rows


# ------------------------------------------------------------- Flesch reading ease

SENT_RE = re.compile(r"[^.!?]*[.!?]+|[^.!?]+$")
WORD_RE = re.compile(r"[A-Za-z]+(?:['\u2019][A-Za-z]+)*")
VOWEL_RUN_RE = re.compile(r"[aeiouy]+")
PARA_RE = re.compile(r"<p\b[^>]*>(.*?)</p>", re.S | re.I)
TAG_RE = re.compile(r"<[^>]+>")


def syllables(word: str) -> int:
    """English vowel-run heuristic: count runs, drop a trailing silent 'e',
    fold a consonant+le ending onto the preceding run. Never below 1."""
    w = word.lower()
    if len(w) <= 3:
        return 1
    n = len(VOWEL_RUN_RE.findall(w))
    if w.endswith("e") and not w.endswith(("le", "ee", "ye")):
        n -= 1
    if w.endswith("es") or w.endswith("ed"):
        if not w.endswith(("sed", "ted")):
            n -= 1
    return max(1, n)


def flesch(words: int, sentences: int, syll: int) -> float:
    """Flesch Reading Ease, higher = plainer. 206.835 - 1.015*ASL - 84.6*ASW."""
    if not words or not sentences:
        return 0.0
    return round(206.835 - 1.015 * (words / sentences) - 84.6 * (syll / words), 1)


def prose_of(markup: str):
    """(words, sentences, syllables) for the paragraph prose inside a zone."""
    words = sents = syll = 0
    for m in PARA_RE.finditer(markup):
        text = html.unescape(TAG_RE.sub(" ", m.group(1)))
        for piece in SENT_RE.findall(text):
            ws = WORD_RE.findall(piece)
            if not ws:
                continue
            sents += 1
            words += len(ws)
            syll += sum(syllables(w) for w in ws)
    return words, sents, syll


def exec_scores(root: Path, min_words: int):
    """Score every exec-zone paragraph block on the site.

    Returns (scored, skipped) where scored is a list of dicts and skipped counts
    zones with no prose of at least `min_words` (a table-only exec block has no
    vocabulary to grade).
    """
    scored, skipped = [], 0
    for page in sorted(root.rglob("*.html")):
        zones = exec_zones(page.read_text(errors="ignore"))
        if not zones:
            continue
        for label, markup in zones:
            words, sents, syll = prose_of(markup)
            if words < min_words or sents == 0:
                skipped += 1
                continue
            scored.append(
                {
                    "page": page.relative_to(root).as_posix(),
                    "zone": label,
                    "words": words,
                    "sentences": sents,
                    "flesch": flesch(words, sents, syll),
                }
            )
    return scored, skipped


# ---------------------------------------------------------------------- ledger
# Measured 2026-12-31 by this script over site/ (63 uncontained table-scroller
# rules across 61 sources; style.css itself is clean — .tw and the :not(.tw
# table) mobile fallbacks all declare containment). Key = (site-relative
# source, axes). NEVER raise a number; DELETE an entry the moment its rules
# gain `overscroll-behavior`. Sources absent from the ledger must be at zero —
# a NEW uncontained table scroller is red on arrival.
LEDGER = {
    ("a11y-landmark-motion-lab.css", "x"): 1,
    ("agent-safety-lab.css", "x"): 1,
    ("agent-trajectory-lab.css", "xy"): 1,
    ("asset-budget-citation-lab.css", "x"): 1,
    ("benchmark-playgrounds.css", "x"): 1,
    ("benchmark-promptdiff-telemetry-lab.css", "x"): 1,
    ("benchmark-repro-oss-lab.css", "x"): 2,
    ("benchmark-seed-delta-h3-lra-pacing-lab.css", "x"): 1,
    ("calibration-pareto-lab.css", "x"): 1,
    ("calibration-pareto-safety-eval-lab.css", "x"): 1,
    ("canonical-csp-keyboard-lab.css", "x"): 1,
    ("casestudy-jsonld-atom-syndication-lab.css", "x"): 1,
    ("cli-mobile-telemetry-lab.css", "x"): 1,
    ("client-kit.css", "x"): 2,
    ("crawl-canonical-jsonld-lab.css", "x"): 1,
    ("cua-grounding-lab.css", "x"): 1,
    ("cwv-csp-print-hygiene-lab.css", "x"): 1,
    ("datalist-dialog-time-output-contrast-lab.css", "x"): 1,
    ("eval-monitor-studio.css", "x"): 1,
    ("eval-pareto-ci-tiebreak-h3-telemetry-lab.css", "x"): 1,
    ("eval-reliability-lab.css", "x"): 1,
    ("eval-schema-transcript-lab.css", "x"): 1,
    ("exec-brief-grant-evidence-budget-lab.css", "x"): 1,
    ("grounding-overlay-lab.css", "x"): 1,
    ("h3t.css", "x"): 1,
    ("hallucination-frontier-lab.css", "x"): 1,
    ("img-policy-budget-canonical-csp-videoobject-lab.css", "x"): 1,
    ("inference-economics-lab.css", "x"): 1,
    ("jsonld-sitemap-readability-lab.css", "x"): 1,
    ("jsonld-social-schema-lab.css", "x"): 1,
    ("judge-drift-lab.css", "x"): 1,
    ("kappa-calculator.css", "x"): 1,
    ("kv-slo-sim.css", "x"): 1,
    ("landing.css", "x"): 1,
    ("landmark-font-og-print-anchor-governance-lab.css", "x"): 1,
    ("link-social-css-jsonld-og-inventory-lab.css", "x"): 1,
    ("media-font-budget-lab.css", "x"): 1,
    ("media-video-qa-lab.css", "x"): 1,
    ("mobile-cls-weight-a11y-lab.css", "x"): 1,
    ("og-cue-sheet-js-budget-lab.css", "x"): 1,
    ("og-jsonld-webvitals-rel-heading-css-lab.css", "x"): 1,
    ("oss-rag-cua-h3-showcase-lab.css", "x"): 1,
    ("oss-tools/rag-injection-fuzz/rag-attack-matrix.html", "x"): 1,
    ("picture-svg-srcset-figcaption-a11y-lab.css", "x"): 1,
    ("print-checklist.html", "x"): 1,
    ("print-viewport-iframe-nav-a11y-lab.css", "x"): 1,
    ("rag-grounding-lab.css", "x"): 1,
    ("release-gate-sim.css", "x"): 1,
    ("responsive-srcset-fieldset-lab.css", "x"): 1,
    ("security-redaction-lab.css", "x"): 1,
    ("semantic-html-csp-lab.css", "x"): 1,
    ("seo-route-budget-observatory.css", "x"): 1,
    ("static-site-observatory.css", "x"): 1,
    ("svg-css-print-a11y-lab.css", "x"): 1,
    ("svg-picture-zindex-a11y-lab.css", "x"): 1,
    ("svg-table-lang-form-details-canonical-lab.css", "x"): 1,
    ("table-wrap-grid-lazy-button-type-lab.css", "x"): 1,
    ("video-og-link-aspect-lab.css", "x"): 1,
    ("video-storyboard-pareto-glossary-lab.css", "x"): 1,
    ("visual-qa-viewport-lab.css", "xy"): 1,
    ("web-governance-eval-lab.css", "x"): 1,
}


def ratchet(rows, ledger, strict, root=None):
    """S1/S2: undeclared-containment table scrollers, frozen per source file.

    With `root`, only LEDGER entries whose source still exists are enforced —
    otherwise a renamed or deleted sheet would report every other file's
    baseline as an 'improvement', and fixture roots would be buried in it.
    """
    if root is not None:
        ledger = {k: v for k, v in ledger.items() if (Path(root) / k[0]).exists()}
    measured = {}
    for r in rows:
        if r["family"] != "table" or r["contained"]:
            continue
        key = (r["source"], r["axis"])
        measured[key] = measured.get(key, 0) + 1
    violations = []
    for source, axis in sorted(set(measured) | set(ledger)):
        now, allowed = measured.get((source, axis), 0), ledger.get((source, axis), 0)
        if strict:
            if now:
                violations.append(f"STRICT {source} axis={axis}: {now} uncontained table scroller(s)")
        elif now > allowed:
            violations.append(
                f"{source} axis={axis}: {now} uncontained table scroller(s), ceiling {allowed} "
                "(ratchet: containment must be declared, never added as a new gap)"
            )
        elif now < allowed:
            violations.append(
                f"{source} axis={axis}: improved to {now} (ceiling {allowed}) — "
                "delete the LEDGER entry so the ceiling only ever tightens"
            )
    return measured, violations


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(ROOT / "site"))
    ap.add_argument("--floor", type=float, default=44.0, help="S3 Flesch Reading Ease floor")
    ap.add_argument("--min-words", type=int, default=8, help="smallest exec prose block to grade")
    ap.add_argument("--strict", action="store_true", help="fail on ANY uncontained table scroller")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"usage error: --root {root} is not a directory", file=sys.stderr)
        return 2

    rows = scan_sources(root)
    measured, rv = ratchet(rows, LEDGER, args.strict, root=root)
    scored, skipped = exec_scores(root, args.min_words)

    below = [s for s in scored if s["flesch"] < args.floor]
    s3 = [
        f"{s['page']} [{s['zone']}] Flesch {s['flesch']} below floor {args.floor} "
        f"({s['words']} words / {s['sentences']} sentences)"
        for s in sorted(below, key=lambda s: (s["flesch"], s["page"]))
    ]

    a1 = [r for r in rows if r["family"] != "table" and not r["contained"]]
    tabled = {r["source"] for r in rows if r["family"] == "table"}
    a2 = []
    for page in sorted(root.rglob("*.html")):
        rel = page.relative_to(root).as_posix()
        text = page.read_text(errors="ignore")
        if "<table" in text.lower() and not exec_zones(text) and rel not in tabled:
            a2.append(rel)

    violations = rv + s3
    payload = {
        "schema": SCHEMA,
        "generated_utc": None,
        "root": root.relative_to(ROOT).as_posix() if root.is_relative_to(ROOT) else str(root),
        "rules": {
            "S1": "table-wrapper rule scrolls on x with no overscroll-behavior declaration (chaining to the page)",
            "S2": "table-wrapper rule scrolls on y with no overscroll-behavior declaration",
            "S3": f"exec-zone paragraph prose >= Flesch Reading Ease {args.floor}",
        },
        "summary": {
            "css_sources_scanned": len({r["source"] for r in rows}),
            "scroller_rules": len(rows),
            "table_scrollers": sum(1 for r in rows if r["family"] == "table"),
            "uncontained_table_scrollers": sum(measured.values()),
            "exec_zones_scored": len(scored),
            "exec_zones_skipped_no_prose": skipped,
            "min_flesch": min((s["flesch"] for s in scored), default=None),
            "advisory_uncontained_other_scrollers": len(a1),
            "advisory_pages_with_tables_no_exec_zone": len(a2),
        },
        "findings": {
            "S1_S2_uncontained_table_scrollers": [
                {"source": src, "axis": axis, "count": n, "ceiling": LEDGER.get((src, axis), 0)}
                for (src, axis), n in sorted(measured.items())
            ],
            "S3_below_floor": sorted(below, key=lambda s: (s["flesch"], s["page"])),
        },
        "advisories": {
            "A1_uncontained_other_scrollers": sorted(
                ({"source": r["source"], "line": r["line"], "selector": r["selector"], "axis": r["axis"]} for r in a1),
                key=lambda d: (d["source"], d["selector"]),
            ),
            "A2_pages_with_tables_no_exec_zone": a2,
        },
        "violations": violations,
        "exit": 1 if violations else 0,
    }

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    for v in violations:
        print("VIOLATION", v)
    if args.verbose:
        for f in payload["findings"]["S1_S2_uncontained_table_scrollers"]:
            print(f"S1/S2 {f['source']} axis={f['axis']} {f['count']}/{f['ceiling']}")
        for s in sorted(scored, key=lambda s: s["flesch"])[:10]:
            print(f"FLESCH {s['flesch']:5.1f} {s['page']} [{s['zone']}] {s['words']}w/{s['sentences']}s")
        for a in payload["advisories"]["A1_uncontained_other_scrollers"]:
            print(f"A1 {a['source']}:{a['line']} axis={a['axis']} {a['selector'][:90]}")
    print(
        f"{payload['summary']['uncontained_table_scrollers']} uncontained table scrollers / "
        f"{payload['summary']['table_scrollers']} total; "
        f"min Flesch {payload['summary']['min_flesch']} over {payload['summary']['exec_zones_scored']} exec blocks; "
        f"{len(violations)} violations; "
        f"advisories A1={payload['summary']['advisory_uncontained_other_scrollers']} "
        f"A2={payload['summary']['advisory_pages_with_tables_no_exec_zone']}"
    )
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
