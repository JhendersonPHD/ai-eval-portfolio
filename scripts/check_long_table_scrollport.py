#!/usr/bin/env python3
"""Long-table scrollport + exec-summary distinctness (Wave 328).

Two readability laws, both previously unenforced as one threshold:

1. Every `.tw` wrapper holding >=10 `<tr>` rows must carry `max-h` (or
   `data-long-table`) so style.css `.tw.max-h` caps it at
   `min(480px,70vh)` with `overflow-y:auto` — otherwise the sticky
   `thead th` rule is inert and the table runs the full page height on
   mobile. Print resets the cap (style.css media print), so marking is
   safe everywhere.
2. Every exec-summary `So what:` paragraph must be distinct from its
   `Bottom line:` (token Jaccard < 0.45) and every `Evidence:` paragraph
   must be grounded — a digit, or a pointer to on-page proof (below,
   log, script, table, chart, fixture, run, artifact, command, receipt,
   census) — so the exec block reads as claim -> proof -> consequence,
   not a repeated claim.

W435 gate-integrity fix: the exec law used to search the raw string
`exec-summary.*?</section>`, which is blind to `<div class="exec-summary">`
blocks with no </section> at all (site/oss-tools/status.html) and starts at
the FIRST textual occurrence — a CSS selector on 6 pages. It also only ran
over `site/*.html`, never the 8 nested pages (site/case-studies/*, the six
flagship exec-summary documents, included). Both holes closed: structural
open-tag match + rglob.
Stdlib only. Exit 0 = clean, 1 = drift (one line per issue).
"""
import argparse, re, sys
from pathlib import Path

TW_RE = re.compile(r'<div class="([^"]*\btw\b[^"]*)"[^>]*>')
MIN_ROWS = 10
EXEC_OPEN_RE = re.compile(
    r'<(section|div|article)\b[^>]*\bclass="[^"]*\bexec-summary\b[^"]*"[^>]*>',
    re.I)


def _tw_segments(text):
    """Yield (opening_match, segment_text) per .tw wrapper."""
    starts = list(TW_RE.finditer(text))
    for i, m in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
        seg = text[m.end():end]
        seg = re.split(r"</main>|<h1[\s>]", seg, maxsplit=1)[0]
        yield m, seg


def check_long_tables(text):
    issues = []
    for m, seg in _tw_segments(text):
        rows = seg.count("<tr")
        if rows >= MIN_ROWS and "max-h" not in m.group(1) \
                and "data-long-table" not in m.group(0):
            issues.append(f".tw with {rows} rows lacks max-h/data-long-table "
                          f"(sticky header inert, full-height on mobile)")
    return issues


def _strip(fragment):
    return re.sub(r"<[^>]+>", "", fragment).strip().lower()


def _toks(text):
    return set(re.findall(r"[a-z][a-z\-]{2,}", text))


def _exec_bodies(text):
    """Yield the inner HTML of every exec-summary element (W435)."""
    for m in EXEC_OPEN_RE.finditer(text):
        close = f"</{m.group(1)}>"
        end = text.find(close, m.end())
        yield text[m.end():] if end == -1 else text[m.end():end]


def check_exec_distinct(text):
    issues = []
    for body in _exec_bodies(text):
        bottom = re.search(r"<strong>Bottom line:</strong>\s*(.*?)</p>", body, re.S)
        so_what = re.search(r"<strong>So what:</strong>\s*(.*?)</p>", body, re.S)
        evidence = re.search(r"<strong>Evidence:</strong>\s*(.*?)</p>", body, re.S)
        if evidence:
            txt = _strip(evidence.group(1))
            if not re.search(r"\d", txt) and not re.search(
                    r"\b(below|logs?|scripts?|tables?|charts?|fixtures?|runs?|"
                    r"artifacts?|commands?|receipts?|census)\b", txt):
                issues.append("Evidence paragraph is ungrounded: no digit or on-page pointer")
        if bottom and so_what:
            bt, st = _toks(_strip(bottom.group(1))), _toks(_strip(so_what.group(1)))
            if bt and st:
                jaccard = len(bt & st) / len(bt | st)
                if jaccard >= 0.45:
                    issues.append(f"So what repeats Bottom line (Jaccard {jaccard:.2f})")
    return issues


def check_page(text):
    return check_long_tables(text) + check_exec_distinct(text)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root = Path(args.root)
    total = 0
    for page in sorted((root / "site").rglob("*.html")):
        for issue in check_page(page.read_text(encoding="utf-8", errors="ignore")):
            print(f"{page.relative_to(root / 'site')}: {issue}")
            total += 1
    print(f"checked {len(list((root / 'site').rglob('*.html')))} pages, {total} issue(s)")
    return 0 if total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
