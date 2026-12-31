#!/usr/bin/env python3
"""W953: five-way benchmark-card Copy parity.

Distinct from W899 (4 audit-90s pages, forward+reverse) and W928
(standalone Copy-All == <pre>): one law over all 5 pages against the
JSON card — every data-copy-cmd is a single JSON command or the
combined block, every page carries the combined Copy-All, and a page
with single-command buttons must carry all 3 (no partial set).
Stdlib only. Exit 0 = aligned, 1 = drift.
"""
import argparse, html, json, re, sys
from pathlib import Path

PAGES = ["index.html", "proof-matrix.html", "recruiter-pack.html",
         "eval-reproduction-guide.html", "recruiter-benchmark-card.html"]
COPY_RE = re.compile(r'data-copy-cmd="([^"]+)"')


def check_page(text, card):
    """Return issue list for one page against the JSON card dict."""
    commands = card["commands"]
    combined = "\n".join(commands)
    allowed = set(commands) | {combined}
    values = [html.unescape(v) for v in COPY_RE.findall(text)]
    if not values:
        return ["no data-copy-cmd buttons"]
    issues = []
    for v in values:
        if v not in allowed:
            issues.append(f"data-copy-cmd not a JSON command or combined block: {v!r}")
    if combined not in values:
        issues.append("no combined Copy-All data-copy-cmd")
    singles = [v for v in values if v in commands]
    if singles and set(singles) != set(commands):
        issues.append(f"partial single-command set: {sorted(set(singles))} != all 3")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = ap.parse_args(argv)
    root = Path(args.root)
    card = json.loads((root / "site" / "recruiter-benchmark-card.json").read_text(encoding="utf-8"))
    rc = 0
    for name in PAGES:
        p = root / "site" / name
        issues = check_page(p.read_text(encoding="utf-8"), card) if p.is_file() else ["page missing"]
        print(("OK  " if not issues else "DRIFT ") + f"site/{name}" + ("" if not issues else ": " + "; ".join(issues)))
        rc = rc or bool(issues)
    return rc


if __name__ == "__main__":
    sys.exit(main())
