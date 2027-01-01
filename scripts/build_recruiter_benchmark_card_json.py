#!/usr/bin/env python3
"""Build site/recruiter-benchmark-card.json from the HTML card (Wave 308).

The HTML card is the single source of truth: commands, Expect lines,
collect-count footnote, pinned-subset date, audit-90s page links, and
heading outline are extracted from it, never re-typed. `--check` verifies
the committed JSON is byte-identical to a fresh extraction, so a footnote
re-stamp or command edit that forgets the JSON fails loudly.
Stdlib only. Exit 0 = written / in sync, 1 = drift in --check mode.
"""
import argparse, html, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_benchmark_card import COUNT_RE, PRE_RE  # noqa: E402

PAGE = "site/recruiter-benchmark-card.html"
OUT = "site/recruiter-benchmark-card.json"
PINNED_RE = re.compile(r"(\d+) is the pinned offline-check subset verified "
                       r"(\d{4}-\d{2}-\d{2})")
HEADING_RE = re.compile(r"<h([1-6])[^>]*>(.*?)</h\1>", re.S | re.I)
LEAKS = ("GlassThorn", "192.168.", "10.0.", "172.16.")


def _strip_tags(fragment):
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def extract(text):
    """Return the JSON-serialisable card record parsed from HTML text."""
    pres = [html.unescape(re.sub(r"</?code>", "", p)).strip()
            for p in PRE_RE.findall(text)]
    if not pres:
        raise ValueError("no <pre> command block in card page")
    commands = [ln for pre in pres for ln in pre.splitlines() if ln.strip()]
    m_expect = re.search(r"Expect:\s*(.*?)</p>", text, re.S)
    if not m_expect:
        raise ValueError("Expect paragraph missing in card page")
    expects = [html.unescape(c).strip()
               for c in re.findall(r"<code>(.*?)</code>", m_expect.group(1), re.S)]
    if len(expects) != len(commands):
        raise ValueError(f"Expect has {len(expects)} entries, commands have {len(commands)}")
    # W920: every collect-count mention must agree (Boundary + Footnote),
    # mirroring the W916 checker law. First-match only let the JSON
    # silently keep 5,904 while both HTML mentions said 5,954.
    counts = COUNT_RE.findall(text)
    if not counts:
        raise ValueError("collect-count footnote missing in card page")
    if len(set(counts)) != 1:
        raise ValueError(f"collect-count mentions disagree: {counts}")
    m_count = counts[0]
    m_pinned = PINNED_RE.search(text)
    if not m_pinned:
        raise ValueError("pinned-subset verified date missing in card page")
    return {
        "schema_version": 1,
        "source": PAGE,
        "generated_by": "scripts/build_recruiter_benchmark_card_json.py",
        "commands": commands,
        "expect": expects,
        "footnote": {
            "tests_collected": int(m_count[0].replace(",", "")),
            "matcher_bench_collected": int(m_count[1]),
            "total_collected": int(m_count[0].replace(",", "")) + int(m_count[1]),
            "measured_date": m_count[2],
        },
        "pinned_subset": {
            "passed": int(m_pinned.group(1)),
            "verified_date": m_pinned.group(2),
        },
        "audit_90s_pages": sorted(set(re.findall(
            r'href="([a-z-]+\.html#audit-90s)"', text))),
        "heading_outline": [
            {"level": int(level), "text": _strip_tags(body)}
            for level, body in HEADING_RE.findall(text)
        ],
        "air_gap_leaks": [leak for leak in LEAKS if leak in text],
    }


def render(text):
    return json.dumps(extract(text), indent=2, sort_keys=True) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--check", action="store_true",
                    help="fail if the committed JSON differs from a fresh extraction")
    args = ap.parse_args(argv)
    root = Path(args.root)
    fresh = render((root / PAGE).read_text(encoding="utf-8"))
    if args.check:
        current = (root / OUT).read_text(encoding="utf-8") if (root / OUT).exists() else ""
        if current != fresh:
            print(f"{OUT}: DRIFT (regenerate: python3 scripts/build_recruiter_benchmark_card_json.py)")
            return 1
        print(f"{OUT}: OK")
        return 0
    (root / OUT).write_text(fresh, encoding="utf-8")
    print(f"{OUT}: written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
