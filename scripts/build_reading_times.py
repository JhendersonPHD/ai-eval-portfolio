#!/usr/bin/env python3
"""Wave 450: generate docs/READING-TIMES.md — word-count & read-time table.

Corpus: ``site/case-studies/*.html`` plus every ``site/*.html`` carrying
the case-study chrome (``cs-nav``). Counting reuses
``scripts/check_case_study_word_budget.py`` (W252) so this doc can never
drift from the audit: prose = visible words in <main>/<article> plus
un-nested prose; chrome (header/nav/footer/aside) and code are counted
separately, never charged as prose.

Badge rule: the published badge is the avg band — 238 wpm, Brysbaert &
Duñabeitia 2019 meta-analysis (190 studies, 18,573 participants) —
rounded half-up, minimum 1 min. Scan (200 wpm) and technical (175 wpm,
prose + half of code tokens) bands are shown for transparency.

Deterministic, stdlib only, no network. ``--check`` exits 1 when the
committed doc is stale (regenerate with no arguments)."""
import argparse
import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RATES = {"scan": 200.0, "avg": 238.0, "technical": 175.0}
AVG_WPM = 238
RATE_CITATION = (
    "Brysbaert & Duñabeitia 2019 meta-analysis (190 studies, "
    "18,573 participants): 238 wpm adult silent non-fiction rate"
)


def _load_word_budget():
    spec = importlib.util.spec_from_file_location(
        "check_case_study_word_budget",
        Path(__file__).resolve().parent / "check_case_study_word_budget.py",
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def discover_corpus(site: Path) -> list[Path]:
    """Case-study pages: site/case-studies/*.html + site/*.html with cs-nav."""
    pages = set((site / "case-studies").glob("*.html")) if (site / "case-studies").is_dir() else set()
    for page in site.glob("*.html"):
        if 'class="nav cs-nav"' in page.read_text(encoding="utf-8", errors="ignore"):
            pages.add(page)
    return sorted(pages, key=lambda p: p.relative_to(site).as_posix())


def badge_minutes(avg_minutes: int) -> int:
    """Published badge: avg-band minutes, never below 1."""
    return max(1, int(avg_minutes))


def build_rows(site: Path) -> list[dict]:
    wb = _load_word_budget()
    rows = []
    for page in discover_corpus(site):
        result = wb.audit_page(page, max_words=10**9, tolerance=25.0, rates=RATES)
        rows.append({
            "page": page.relative_to(site).as_posix(),
            "prose_words": result["prose_words"],
            "code_words": result["zone_words"]["code"],
            "chrome_words": result["zone_words"]["chrome"],
            "scan_min": result["minutes"]["scan"],
            "avg_min": result["minutes"]["avg"],
            "technical_min": result["minutes"]["technical"],
            "badge": f"{badge_minutes(result['minutes']['avg'])} min read",
        })
    rows.sort(key=lambda r: (-r["avg_min"], r["page"]))
    return rows


def render_doc(rows: list[dict]) -> str:
    lines = [
        "# Case-Study Reading Times",
        "",
        "Word counts and read times for every case-study page in the showcase,",
        "computed from the published HTML — not from draft notes. Regenerate",
        "with `python3 scripts/build_reading_times.py`; `--check` fails when",
        "this file is stale.",
        "",
        "## Method",
        "",
        f"- **Badge rate:** {AVG_WPM} wpm — {RATE_CITATION}.",
        "- **Prose words:** visible words in `<main>`/`<article>` plus un-nested",
        "  prose. Chrome (header/nav/footer/aside) and code are counted",
        "  separately and never charged as prose.",
        "- **Bands:** scan 200 wpm (prose only); avg 238 wpm (prose only);",
        "  technical 175 wpm (prose + half of code tokens). Minutes round",
        "  half-up; the badge is the avg band, minimum 1 min.",
        "- **Corpus:** `site/case-studies/*.html` plus `site/*.html` pages",
        "  carrying the case-study chrome. Counting reuses",
        "  `scripts/check_case_study_word_budget.py` (W252).",
        "",
        "## Reading-time table",
        "",
        "| Page | Prose words | Code words | Chrome words | Scan (200 wpm) | Avg (238 wpm) | Technical (175 wpm) | Badge |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| `{r['page']}` | {r['prose_words']} | {r['code_words']} | "
            f"{r['chrome_words']} | {r['scan_min']} min | {r['avg_min']} min | "
            f"{r['technical_min']} min | {r['badge']} |"
        )
    lines += [
        "",
        f"Corpus: {len(rows)} case-study pages. Badge = avg band, minimum 1 min.",
        "",
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=REPO, type=Path)
    ap.add_argument("--output", default=None, type=Path,
                    help="default: <root>/docs/READING-TIMES.md")
    ap.add_argument("--check", action="store_true",
                    help="exit 1 if the committed doc is stale; write nothing")
    args = ap.parse_args(argv)
    output = args.output or (args.root / "docs" / "READING-TIMES.md")
    doc = render_doc(build_rows(args.root / "site"))
    if args.check:
        current = output.read_text(encoding="utf-8") if output.is_file() else ""
        if current != doc:
            print(f"STALE {output}: regenerate with scripts/build_reading_times.py")
            return 1
        print(f"OK {output}: {len(doc.splitlines())} lines, up to date")
        return 0
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(doc, encoding="utf-8")
    print(f"wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
