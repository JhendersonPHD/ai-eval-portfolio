#!/usr/bin/env python3
"""Wave 1570 (et1): exec-summary label-order + distinctness gate.

The index exec-summary carried a 'So what' that restated the Bottom line
verbatim ('every claim re-runs offline in 90 seconds' vs 'every number
re-runnable offline in 90 seconds'), so the 15-second scan taught the
reader nothing new in its last two paragraphs. This gate pins the shape
that prevents that drift, plus the mobile table-scroll rule it relies on:

  * labels appear in order: Bottom line, What, Evidence, Boundary,
    So what, Next (each as <strong>Label:</strong>);
  * no two labelled paragraphs are near-duplicates (token Jaccard > 0.5);
  * 'What' names a role family (AI Eval / Safety / Red-Team / evaluation)
    so a hiring reader knows who the page is for;
  * style.css keeps the <=640px `main table:not(.tw table)` overflow-x:auto
    rule, so bare (non-.tw-wrapped) tables scroll inside the box on phones
    instead of widening the page.

Usage: python3 scripts/check_exec_summary_labels.py [--file site/index.html]
Exit 0 = pass, 1 = any issue, 2 = usage error.
"""
import argparse, html, re, sys
from pathlib import Path

LABELS = ["Bottom line", "What", "Evidence", "Boundary", "So what", "Next"]
ROLE_TERMS = ("AI Eval", "Safety", "Red-Team", "evaluation")
MAX_JACCARD = 0.5


def _text(fragment):
    return html.unescape(re.sub(r"<[^>]+>", " ", fragment)).strip()


def _tokens(text):
    return set(re.findall(r"[a-z0-9]+", text.lower())) - {"the", "a", "an", "in", "of", "to", "and", "for", "no", "not"}


def check_labels(page_text):
    """Return list of issue strings for one page's exec-summary block."""
    m = re.search(r'class="exec-summary".*?</section>', page_text, re.S)
    if not m:
        return ["no exec-summary section found"]
    block = m.group(0)
    paras = re.findall(r"<p[^>]*>(.*?)</p>", block, re.S)
    labelled = []
    for p in paras:
        lm = re.match(r"\s*<strong>([^<]+):</strong>(.*)", p, re.S)
        if lm:
            labelled.append((lm.group(1).strip(), _text(lm.group(2))))
    issues = []
    found = [label for label, _ in labelled]
    if found != LABELS:
        issues.append(f"label order {found} != expected {LABELS}")
    by_label = dict(labelled)
    if "What" in by_label and not any(t in by_label["What"] for t in ROLE_TERMS):
        issues.append("'What' names no role family (AI Eval / Safety / Red-Team / evaluation)")
    for i, (la, ta) in enumerate(labelled):
        for lb, tb in labelled[i + 1:]:
            a, b = _tokens(ta), _tokens(tb)
            if a and b and len(a & b) / len(a | b) > MAX_JACCARD:
                issues.append(f"'{la}' and '{lb}' near-duplicate (Jaccard > {MAX_JACCARD})")
    return issues


def check_mobile_table_scroll(css_text):
    """The <=640px bare-table scroll rule must survive refactors."""
    idx = css_text.find("main table:not(.tw table)")
    if idx < 0:
        return ["style.css: no 'main table:not(.tw table)' mobile scroll selector"]
    window = css_text[idx:idx + 300]
    if "overflow-x:auto" not in window or "display:block" not in window:
        return ["style.css: bare-table rule lost display:block/overflow-x:auto"]
    return []


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="site/index.html")
    ap.add_argument("--css", default="site/style.css")
    args = ap.parse_args(argv)
    if not Path(args.file).is_file() or not Path(args.css).is_file():
        print(f"missing: {args.file} or {args.css}"); return 2
    issues = check_labels(Path(args.file).read_text(errors="ignore"))
    issues += check_mobile_table_scroll(Path(args.css).read_text(errors="ignore"))
    for issue in issues:
        print(f"{args.file}: {issue}")
    print(f"{len(issues)} issue(s)" if issues else "OK: exec-summary labels ordered, distinct, role-named; mobile tables scroll")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
