#!/usr/bin/env python3
"""W950: five-way benchmark-card snippet alignment.

Distinct from W947 (standalone JSON <-> HTML only) and W914 (standalone
Expect/Footnote proximity): every one of the 5 card pages must carry the
JSON commands in order -- either as one combined <pre> block or as
per-command <pre> blocks (recruiter-pack) -- each command's Expect line
within 1200 chars after its block, and every collect-census mention on
the page must equal the JSON footnote tuple. Stdlib only.
Exit 0 = aligned, 1 = drift.
"""
import argparse, html, json, re, sys
from pathlib import Path

PAGES = ["index.html", "proof-matrix.html", "recruiter-pack.html",
         "eval-reproduction-guide.html", "recruiter-benchmark-card.html"]
COLLECT_RE = re.compile(r"\(([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, measured (\d{4}-\d{2}-\d{2})\)")
PRE_RE = re.compile(r"<pre[^>]*>(.*?)</pre>", re.S)
PROXIMITY = 1200


def _text(fragment):
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def check_page(text, card):
    """Return issue list for one page against the JSON card dict."""
    issues = []
    commands, expects = card["commands"], card["expect"]
    found = []  # (command, expect, block_end_offset) in document order
    for m in PRE_RE.finditer(text):
        for line in _text(m.group(1)).splitlines():
            line = line.strip()
            if line in commands:
                found.append((line, expects[commands.index(line)], m.end()))
    if [c for c, _, _ in found] != commands:
        issues.append(f"command sequence {[c for c, _, _ in found]} != JSON {commands}")
    for cmd, expect, end in found:
        if expect not in html.unescape(text[end:end + PROXIMITY]):
            issues.append(f"Expect for {cmd!r} not within {PROXIMITY} chars after its <pre>")
    foot = card["footnote"]
    want = (str(foot["tests_collected"]), str(foot["matcher_bench_collected"]), foot["measured_date"])
    mentions = COLLECT_RE.findall(text)
    if not mentions:
        issues.append("no collect-census mention")
    for got in mentions:
        got = (got[0].replace(",", ""), got[1], got[2])
        if got != want:
            issues.append(f"collect mention {got} != JSON footnote {want}")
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
