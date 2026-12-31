#!/usr/bin/env python3
"""ft7 Wave 370 — OpenGraph / Twitter Card parity for site/*.html.

Every page needs og:title, og:description, and twitter:card. When a
twitter:card is present, twitter:title and twitter:description are
required too. Twitter copy is hand-paraphrased for card limits, so
parity means topic continuity: twitter:title must share the og:title
lead word (case-insensitive) and twitter:description must be present
and non-empty. Pure stdlib, offline.
Exit 0 = parity, 1 = findings, 2 = usage.
"""
import argparse
import re
import sys
from pathlib import Path


def meta(text: str, kind: str, key: str):
    m = re.search(rf'<meta[^>]+(?:property|name)="{kind}:{key}"[^>]*>', text, re.I)
    if not m:
        return None
    c = re.search(r'content="([^"]*)"', m.group(0), re.I)
    return c.group(1) if c else None


def parity_ok(twitter: str, og: str) -> bool:
    tw, ogw = twitter.split(), og.split()
    return bool(tw and ogw and tw[0].lower().strip(",") == ogw[0].lower().strip(","))


def check_text(name: str, text: str) -> list[str]:
    findings = []
    og_title, og_desc = meta(text, "og", "title"), meta(text, "og", "description")
    card = meta(text, "twitter", "card")
    if not og_title:
        findings.append(f"{name}:OG_TITLE_MISSING")
    if not og_desc:
        findings.append(f"{name}:OG_DESCRIPTION_MISSING")
    if not card:
        findings.append(f"{name}:TWITTER_CARD_MISSING")
    if card:
        tw_title, tw_desc = meta(text, "twitter", "title"), meta(text, "twitter", "description")
        if not tw_title:
            findings.append(f"{name}:TWITTER_TITLE_MISSING")
        elif og_title and not parity_ok(tw_title, og_title):
            findings.append(f"{name}:TWITTER_TITLE_DRIFT")
        if not tw_desc:
            findings.append(f"{name}:TWITTER_DESCRIPTION_MISSING")
        elif not tw_desc.strip():
            findings.append(f"{name}:TWITTER_DESCRIPTION_EMPTY")
    return findings


def check_dir(d: Path) -> list[str]:
    findings = []
    for p in sorted(d.glob("*.html")):
        findings += check_text(p.name, p.read_text(encoding="utf-8", errors="replace"))
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(Path(__file__).resolve().parents[1] / "site"))
    args = ap.parse_args(argv)
    d = Path(args.dir)
    if not d.is_dir():
        print(f"dir not found: {d}", file=sys.stderr)
        return 2
    findings = check_dir(d)
    for f in findings:
        print(f)
    print("OG_TWITTER_PARITY_OK" if not findings else "OG_TWITTER_DRIFT")
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
