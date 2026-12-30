#!/usr/bin/env python3
"""Wave 309: every *-walkthrough.html opens with an exec summary.

BLUF before detail: exactly one <section class="exec-summary">, placed
after the <h1> (inside/after the header) and before the first <h2> after
the <h1>, citing at least one number, with no sentence over 35 words
(reuses check_exec_summary_sentences), and every <table> inside a
horizontal-scroll wrapper (reuses check_table_wraps). Stdlib only.
Exit 0 = all walkthroughs pass, 1 = issues (one line per issue).
"""
import argparse, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_exec_summary_sentences import long_sentences, exec_summary_issues  # noqa: E402
from check_table_wraps import check_page as bare_table_lines  # noqa: E402


def check_text(text, name="<page>"):
    issues = []
    if text.count('<section class="exec-summary"') != 1:
        issues.append(f"{name}: expected exactly one exec-summary section, "
                      f"found {text.count('<section class=\"exec-summary\"')}")
        return issues
    exec_pos = text.index('<section class="exec-summary"')
    h1_pos = text.find("<h1")
    if h1_pos == -1 or exec_pos < h1_pos:
        issues.append(f"{name}: exec-summary must come after the <h1>")
    first_h2 = text.find("<h2", h1_pos + 1) if h1_pos != -1 else -1
    if first_h2 != -1 and exec_pos > first_h2:
        issues.append(f"{name}: exec-summary must come before the first <h2>")
    for f in long_sentences(text):
        issues.append(f"{name}: exec-summary sentence {f['words']} words over 35")
    for f in exec_summary_issues(text):
        issues.append(f"{name}: exec-summary cites no number")
    for line in bare_table_lines(text):
        issues.append(f"{name}: bare <table> at line {line} (needs .tw scroll wrapper)")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1] / "site"))
    ap.add_argument("--pages", nargs="*", default=None,
                    help="limit to these filenames (default: all *-walkthrough.html)")
    args = ap.parse_args(argv)
    root = Path(args.root)
    files = sorted(root.glob("*-walkthrough.html")) if not args.pages \
        else [root / p for p in args.pages]
    all_issues = []
    for f in files:
        if f.exists():
            all_issues += check_text(f.read_text(encoding="utf-8", errors="ignore"), f.name)
    for issue in all_issues:
        print(issue)
    print(f"checked {len(files)} walkthrough page(s), {len(all_issues)} issue(s)")
    return 0 if not all_issues else 1


if __name__ == "__main__":
    raise SystemExit(main())
