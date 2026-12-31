#!/usr/bin/env python3
"""W956: five-way benchmark-card footnote parity.

Distinct from W950 (visible <pre>/Expect/census mentions) and W953
(data-copy-cmd values): the Footnote paragraph itself, on all 5
pages, must carry the JSON footnote's measured_date, formatted
tests_collected (6,242), and matcher_bench_collected (5) — and the
JSON pinned_subset verified_date must equal measured_date.
Stdlib only. Exit 0 = aligned, 1 = drift.
"""
import argparse, html, json, re, sys
from pathlib import Path

PAGES = ["index.html", "proof-matrix.html", "recruiter-pack.html",
         "eval-reproduction-guide.html", "recruiter-benchmark-card.html"]
FOOTNOTE_RE = re.compile(r"Footnote:\s*(.*?)(?=<h[23]\b|</p>|</section|</main)", re.S)


def _text(fragment):
    return html.unescape(re.sub(r"<[^>]+>", " ", fragment))


def check_page(text, card):
    """Return issue list for one page against the JSON card dict."""
    fn = card["footnote"]
    m = FOOTNOTE_RE.search(text)
    if not m:
        return ["no Footnote: paragraph"]
    body = _text(m.group(1))
    issues = []
    if fn["measured_date"] not in body:
        issues.append(f"Footnote missing measured_date {fn['measured_date']}")
    formatted = f"{fn['tests_collected']:,}"
    if formatted not in body:
        issues.append(f"Footnote missing tests_collected {formatted}")
    if not re.search(rf"\b{fn['matcher_bench_collected']}\b", body):
        issues.append(f"Footnote missing matcher_bench_collected {fn['matcher_bench_collected']}")
    return issues


def check_card(card):
    """JSON-internal consistency: pinned verified_date == measured_date."""
    if card["pinned_subset"]["verified_date"] != card["footnote"]["measured_date"]:
        return [f"pinned verified_date {card['pinned_subset']['verified_date']} "
                f"!= measured_date {card['footnote']['measured_date']}"]
    return []


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = ap.parse_args(argv)
    root = Path(args.root)
    card = json.loads((root / "site" / "recruiter-benchmark-card.json").read_text(encoding="utf-8"))
    rc = 0
    for issue in check_card(card):
        print("DRIFT JSON:", issue); rc = 1
    for name in PAGES:
        p = root / "site" / name
        issues = check_page(p.read_text(encoding="utf-8"), card) if p.is_file() else ["page missing"]
        print(("OK  " if not issues else "DRIFT ") + f"site/{name}" + ("" if not issues else ": " + "; ".join(issues)))
        rc = rc or bool(issues)
    return rc


if __name__ == "__main__":
    sys.exit(main())
