#!/usr/bin/env python3
"""check_case_study_word_budget.py — visible-word & reading-time budget audit.

Schema: l3-portfolio/word-budget-reading-time/v1

W252. Read-only, stdlib-only, no network, no clock, deterministic. For every
long-form page (default ``site/case-studies/*.html`` + any positional FILE),
it computes what a READER actually pays: per-zone visible word counts
(main prose / chrome / code / other) and reading-time minutes at three bands:

  scan  200 wpm  — skim/f-pattern readers
  avg   238 wpm  — adult silent non-fiction rate, Brysbaert & Duñabeitia 2019
                   meta-analysis, 190 studies / 18,573 participants
                   (https://gwern.net/doc/psychology/linguistics/2019-brysbaert.pdf)
  tech  175 wpm  — technical prose with code: slower than 238; Rayner et al.
                   2016 show no comprehension-preserving rate above ~500 and
                   dense technical text lands near 150-200.

Divergence (why a new tool, not another law on a sibling):
  scripts/check_case_study_readability.py (W177) counts ALL visible words
    (nav/footer included, <pre> code charged as words) at ONE flat 200 wpm and
    caps at 15 min as an ADVISORY. W177's own docstring admits nav/footer text
    counts. It answers "how big is the page"; this answers "how much READING
    does the reader pay, split by what they skip (chrome), skim (prose), or
    scan line-by-line (code)".
  scripts/check_case_study_reading_cards.py (W336) owns per-h2 density and FK
    grade on the same flat-count body.
  tools/estimate_reading_time.py prices the SOURCE Markdown draft, not HTML.
  NO existing tool audits a PUBLISHED "N min read" claim against the computed
  truth, none separates chrome/code from prose, none enforces an UPPER word
  budget for the video-overhaul era (a 60-90s explainer cannot summarize a
  3,000-word page; the budget number is what the editor needs).

Text model: head/script/style/noscript/template/svg/title/meta/button are
never visible; void tags never nest. A zone is the whole tag stack by
priority skip > code(pre|code) > chrome(header|nav|footer|aside) >
main(main|article); un-nested prose is 'other'. Words = whitespace tokens
containing at least one letter/digit. Sentences split on [.!?]+ before
whitespace + [A-Z0-9"'(] or end (W177's pinned quirk; decimals, "e.g. x" and
"vLLM-style" do not split).

Laws — findings (rc=2):
  B1_claim_mismatch     — a published reading-time claim ("N min read",
     "N-minute read", "reading time: N min") that disagrees with the avg-band
     estimate by more than ±tolerance (default 25%). Claim text inside code/
     chrome is ignored. "30-min Readout" and "10-minute read-only" are NOT
     claims (the noun after "read" must not be a modifier).
  B2_over_word_budget   — prose words (main+other, code excluded) above
     --max-words (default 2500 ≈ 10.5 min at 238 wpm).
  B3_code_dominance     — code words > prose words on the page: the reader is
     meant to skim, and a 30s visual explainer must show the result, not the
     code. Advisory-shaped but a finding: it breaks the video spec premise.
  B4_no_visible_prose   — a case-study page with 0 prose words (skeleton).

Advisories (never gate):
  A1_no_main_landmark   — page has no <main>/<article>: prose is 'other',
     zone split rests on body order only.
  A2_no_reading_time_claim — no published claim found (census; the fix for a
     too-long page is a 30s explainer + deep-dive link, not an honest badge).
  A3_claim_present      — published claim found and consistent (census).
  A4_under_200_words    — prose below 200 (census mirror; W177 C1 owns the
     finding so we never double-punish).
  A5_outlier_vs_median  — corpus has >=3 pages and this page's prose words
     are >=3x the median (portfolio-level editing signal).
  A6_band_spread        — scan-vs-tech minute spread >=5 min: the page length
     makes band choice material, so the published badge must state its rate.

Output: Markdown tables (per page + corpus summary) to stdout, --md/--json to
fixed report paths; rc 0 clean / 2 findings / 1 bad root or no pages matched.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/word-budget-reading-time/v1"
DEFAULT_HOST_DIR = Path(__file__).resolve().parent.parent
DEFAULT_GLOB = "site/case-studies/*.html"
SKIP_TAGS = {"head", "script", "style", "noscript", "template", "svg", "title",
             "meta", "button", "link"}
ZONE_TAGS = {"pre": "code", "code": "code", "header": "chrome", "nav": "chrome",
             "footer": "chrome", "aside": "chrome", "main": "main",
             "article": "main"}
VOID_TAGS = {"img", "br", "hr", "meta", "link", "input", "source", "track",
             "wbr", "col", "base", "area", "embed", "param"}
WORD_RE = re.compile(r"\S*[A-Za-z0-9]\S*")
SENT_SPLIT_RE = re.compile(r"[.!?]+(?=\s+[A-Z0-9\"'(]|\s*$)")
# "N min read" badges. noun-guard: NOT "30-min Readout", NOT "read-only".
CLAIM_RE = re.compile(
    r"\b(\d+(?:\.\d+)?)\s*[-\u2010-\u2015]?\s*(?:min|minute|mins|minutes)\b"
    r"[^\w\d]{0,4}read(?![\-\w])", re.IGNORECASE)
CLAIM2_RE = re.compile(
    r"reading\s*time[:\s]*\D{0,6}(\d+(?:\.\d+)?)\s*(?:min|minute)",
    re.IGNORECASE)

BANDS = (("scan", 200.0), ("avg", 238.0), ("technical", 175.0))


class ZoneText(HTMLParser):
    """Collect visible text per zone; zone = stack priority, not innermost tag."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str | None] = []
        self.parts: dict[str, list[str]] = {
            "main": [], "chrome": [], "code": [], "other": []}

    def handle_starttag(self, tag, attrs):
        if tag in VOID_TAGS:
            return
        if tag in SKIP_TAGS:
            self.stack.append("skip")
        else:
            self.stack.append(ZONE_TAGS.get(tag))

    def handle_startendtag(self, tag, attrs):
        pass  # void self-closers carry no text

    def handle_endtag(self, tag):
        if tag in VOID_TAGS or not self.stack:
            return
        want = "skip" if tag in SKIP_TAGS else ZONE_TAGS.get(tag)
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i] == want:
                del self.stack[i:]
                return
        # unbalanced closer: ignore (browsers do too)

    def _zone(self) -> str | None:
        for lvl in ("skip", "code", "chrome", "main"):
            if lvl in self.stack:
                return lvl
        return "other"

    def handle_data(self, data):
        z = self._zone()
        if z != "skip":
            self.parts[z].append(data)


def words_of(text: str) -> int:
    return len(WORD_RE.findall(" ".join(text.split())))


def split_sentences(text: str) -> list[str]:
    out, start = [], 0
    for mm in SENT_SPLIT_RE.finditer(text):
        out.append(text[start:mm.end()])
        start = mm.end()
    out.append(text[start:])
    return [p.strip() for p in out if p.strip()]


def half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def band_minutes(prose_words: int, code_words: int,
                 rates: dict[str, float]) -> dict[str, int]:
    """scan/avg price prose only; technical prices prose + half of code tokens
    (a reader scans code line-by-line; half-weight is the documented model)."""
    out = {}
    out["scan"] = half_up(prose_words / rates["scan"])
    out["avg"] = half_up(prose_words / rates["avg"])
    out["technical"] = half_up((prose_words + code_words / 2.0)
                               / rates["technical"])
    return out


def find_claims(zone_parts: dict[str, list[str]]) -> list[dict]:
    """Published reading-time claims from PROSE zones only (a code sample or
    nav label quoting '5 min read' is not this page's claim)."""
    text = " ".join(" ".join(zone_parts["main"] + zone_parts["other"]).split())
    found: list[dict] = []
    for rx, src in ((CLAIM_RE, "min read"), (CLAIM2_RE, "reading time")):
        for mm in rx.finditer(text):
            found.append({"minutes": float(mm.group(1)), "pattern": src,
                          "raw": mm.group(0)[:60]})
    # dedupe overlapping spans between the two patterns
    uniq: list[dict] = []
    seen: set[float] = set()
    for f in sorted(found, key=lambda d: d["minutes"]):
        if f["minutes"] not in seen:
            seen.add(f["minutes"])
            uniq.append(f)
    return uniq


def audit_page(path: Path, max_words: int, tolerance: float,
               rates: dict[str, float]) -> dict:
    parser = ZoneText()
    parser.feed(path.read_text(encoding="utf-8", errors="replace"))
    counts = {z: words_of(" ".join(v)) for z, v in parser.parts.items()}
    prose = counts["main"] + counts["other"]
    total = sum(counts.values())
    sentences = split_sentences(" ".join(parser.parts["main"]
                                         + parser.parts["other"]))
    claims = find_claims(parser.parts)
    minutes = band_minutes(prose, counts["code"], rates)
    findings: list[dict] = []
    advisories: list[dict] = []

    tol = tolerance / 100.0
    for cl in claims:
        if cl["minutes"] <= 0:
            continue
        dev = ((cl["minutes"] - minutes["avg"]) / minutes["avg"]
               if minutes["avg"] else 1.0)
        if abs(dev) > tol:
            findings.append({
                "law": "B1_claim_mismatch", "claim_min": cl["minutes"],
                "computed_avg_min": minutes["avg"], "pattern": cl["pattern"],
                "detail": f"page claims {cl['minutes']:g} min, avg-band "
                          f"(238 wpm) computes {minutes['avg']} "
                          f"(dev {dev * 100:+.0f}%, tol ±{tolerance:g}%): "
                          f"'{cl['raw']}'"})
        else:
            advisories.append({
                "law": "A3_claim_present",
                "detail": f"claim {cl['minutes']:g} min consistent with "
                          f"computed {minutes['avg']} (±{tolerance:g}%)"})

    if prose > max_words:
        findings.append({
            "law": "B2_over_word_budget",
            "detail": f"prose words {prose} > budget {max_words} "
                      f"({minutes['avg']} min at avg band)"})
    if counts["code"] > prose and counts["code"] > 0:
        findings.append({
            "law": "B3_code_dominance",
            "detail": f"code words {counts['code']} > prose words {prose}"})
    if prose == 0:
        findings.append({
            "law": "B4_no_visible_prose",
            "detail": f"0 prose words (total visible {total})"})
    if not counts["main"]:
        advisories.append({
            "law": "A1_no_main_landmark",
            "detail": "no <main>/<article> text; prose charged to 'other'"})
    if not claims:
        advisories.append({
            "law": "A2_no_reading_time_claim",
            "detail": f"no published 'N min read' claim (avg {minutes['avg']} min)"})
    if 0 < prose < 200:
        advisories.append({
            "law": "A4_under_200_words",
            "detail": f"prose words {prose} < 200 (W177 C1 owns the finding)"})
    spread = abs(minutes["technical"] - minutes["scan"])
    if spread >= 5:
        advisories.append({
            "law": "A6_band_spread",
            "detail": f"scan {minutes['scan']} vs technical {minutes['technical']} "
                      f"min: spread {spread} >= 5, badge must state rate"})
    return {
        "path": str(path), "zone_words": counts, "prose_words": prose,
        "total_visible_words": total, "sentence_count": len(sentences),
        "avg_sentence_words": round(prose / len(sentences), 1) if sentences else 0.0,
        "minutes": minutes, "claims": claims, "had_main": bool(counts["main"]),
        "findings": findings, "advisories": advisories,
    }


def median(xs: list[float]) -> float:
    s = sorted(xs)
    n = len(s)
    if not n:
        return 0.0
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def audit(root: Path, globs: list[str], files: list[Path], max_words: int,
          tolerance: float, rates: dict[str, float]) -> dict:
    pages: list[Path] = []
    for g in globs:
        pages.extend(sorted(root.glob(g)))
    pages.extend(sorted(set(files)))
    pages = sorted({p.resolve() for p in pages if p.is_file()})
    if not pages:
        raise FileNotFoundError(f"no pages matched under {root} for {globs}")
    results = [audit_page(p, max_words, tolerance, rates) for p in pages]

    prose_counts = [r["prose_words"] for r in results if r["prose_words"]]
    med = median(prose_counts)
    if len(prose_counts) >= 3 and med > 0:
        for r in results:
            if r["prose_words"] >= 3 * med:
                r["advisories"].append({
                    "law": "A5_outlier_vs_median",
                    "detail": f"prose {r['prose_words']} >= 3x corpus median "
                              f"{med:g}"})
    findings = [{"page": r["path"], **f} for r in results for f in r["findings"]]
    advisories = [{"page": r["path"], **a} for r in results for a in r["advisories"]]
    law_counts: dict[str, int] = {}
    for f in findings:
        law_counts[f["law"]] = law_counts.get(f["law"], 0) + 1
    adv_counts: dict[str, int] = {}
    for a in advisories:
        adv_counts[a["law"]] = adv_counts.get(a["law"], 0) + 1
    return {
        "schema": SCHEMA,
        "root": str(root), "globs": sorted(globs),
        "rates_wpm": rates, "max_words": max_words, "tolerance_pct": tolerance,
        "pages": len(results),
        "prose_median": med,
        "totals": {
            "prose_words": sum(r["prose_words"] for r in results),
            "code_words": sum(r["zone_words"]["code"] for r in results),
            "chrome_words": sum(r["zone_words"]["chrome"] for r in results),
            "avg_band_minutes": sum(r["minutes"]["avg"] for r in results),
        },
        "findings": findings, "advisories": advisories,
        "law_counts": law_counts, "advisory_counts": adv_counts,
        "per_page": [{k: r[k] for k in
                      ("path", "zone_words", "prose_words", "sentence_count",
                       "avg_sentence_words", "minutes", "claims")}
                     for r in results],
    }


def to_md(rep: dict) -> str:
    lines = ["# Case-study visible-word & reading-time budget audit (W252)", ""]
    t = rep["totals"]
    lines.append("```")
    lines.append(
        f"pages={rep['pages']} prose_words={t['prose_words']} "
        f"code={t['code_words']} chrome={t['chrome_words']} "
        f"avg-min={t['avg_band_minutes']} | findings={len(rep['findings'])} "
        f"advisories={len(rep['advisories'])} (median prose {rep['prose_median']:g})")
    lines.append("```")
    lines.append("")
    lines.append("|page|prose|code|chrome|scan 200|avg 238|tech 175|claim|")
    lines.append("|---|---|---|---|---|---|---|---|")
    for r in rep["per_page"]:
        name = Path(r["path"]).name.replace(".html", "")
        claim = (" ".join(f"{c['minutes']:g}m" for c in r["claims"])) or "—"
        z = r["zone_words"]
        lines.append(
            f"|{name}|{r['prose_words']}|{z['code']}|{z['chrome']}"
            f"|{r['minutes']['scan']}|{r['minutes']['avg']}"
            f"|{r['minutes']['technical']}|{claim}|")
    lines.append("")
    if rep["findings"]:
        lines.append("## Findings (rc 2)")
        for f in rep["findings"]:
            lines.append(f"- **{f['law']}** `{Path(f['page']).name}` — {f['detail']}")
        lines.append("")
    if rep["advisories"]:
        lines.append("## Advisories")
        for a in rep["advisories"]:
            lines.append(f"- {a['law']} `{Path(a['page']).name}` — {a['detail']}")
        lines.append("")
    lines.append(
        "Rates: scan 200 / avg 238 wpm (Brysbaert & Duñabeitia 2019, "
        "190 studies, 18,573 participants, non-fiction) / technical 175 wpm "
        "prose+0.5×code. Rayner et al. 2016: no comprehension-preserving "
        "rate >~500 wpm. Bands integerized half-up.")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="visible-word + reading-time budget audit (read-only)")
    ap.add_argument("files", nargs="*", type=Path,
                    help="extra HTML files to audit (positional)")
    ap.add_argument("--root", type=Path, default=DEFAULT_HOST_DIR)
    ap.add_argument("--glob", action="append", dest="globs")
    ap.add_argument("--max-words", type=int, default=2500)
    ap.add_argument("--tolerance-pct", type=float, default=25.0)
    ap.add_argument("--wpm-scan", type=float, default=200.0)
    ap.add_argument("--wpm-avg", type=float, default=238.0)
    ap.add_argument("--wpm-technical", type=float, default=175.0)
    ap.add_argument("--json", action="store_true", help="JSON to stdout")
    ap.add_argument("--md", action="store_true",
                    help=f"write reports/word-budget-reading-time-audit.{{md,json}}")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    root = args.root
    if not root.is_dir():
        print(f"rc1: root not a directory: {root}", file=sys.stderr)
        return 1
    globs = args.globs or [DEFAULT_GLOB]
    rates = {"scan": args.wpm_scan, "avg": args.wpm_avg,
             "technical": args.wpm_technical}
    if min(rates.values()) <= 0:
        print("rc1: wpm rates must be positive", file=sys.stderr)
        return 1
    try:
        rep = audit(root, globs, args.files, args.max_words,
                    args.tolerance_pct, rates)
    except FileNotFoundError as e:
        print(f"rc1: {e}", file=sys.stderr)
        return 1

    rc = 2 if rep["findings"] else 0
    if args.md:
        base = root / "reports" / "word-budget-reading-time-audit"
        base.parent.mkdir(parents=True, exist_ok=True)
        base.with_suffix(".md").write_text(to_md(rep), encoding="utf-8")
        base.with_suffix(".json").write_text(
            json.dumps(rep, indent=1, ensure_ascii=True, sort_keys=True) + "\n",
            encoding="utf-8")
        if not args.quiet:
            print(str(base.with_suffix(".md")))
    elif args.json:
        print(json.dumps(rep, indent=1, ensure_ascii=True, sort_keys=True))
    elif not args.quiet:
        print(to_md(rep), end="")
    return rc


if __name__ == "__main__":
    sys.exit(main())
