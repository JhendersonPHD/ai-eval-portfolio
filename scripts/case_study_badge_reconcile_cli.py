#!/usr/bin/env python3
"""case_study_badge_reconcile_cli.py — declared read-time badge vs actual
narrative word count, across the local HTML case studies.

Read-only, stdlib-only, offline, no clock, no RNG, byte-deterministic.
Schema: ``l3-portfolio/case-study-badge-reconcile/v1``.

Why this tool and not another law on a sibling (measured overlap, 2026-12-26):
  scripts/check_case_study_word_budget.py (W252) — computes per-zone words and
    three wpm bands from HTML, and audits an IN-PAGE "N min read" string
    (B1_claim_mismatch). It never opens the badge INDEX, so it cannot see a
    badge that lives in a data file rather than in the page body.
  scripts/check_case_study_reading_cards.py (W336) — one card per HTML page,
    230 wpm, FK grade, h2 density. Computes only; asserts nothing about any
    declared number.
  scripts/case_study_readtime_cli.py (W116) — pairs case-studies/*.md to
    site/case-studies/*.html and audits source->published drift. Never reads a
    declared badge either.
  tools/estimate_reading_time.py — prices SOURCE Markdown drafts, one
    positional document per invocation; never enumerates, never opens HTML.
  The declared badges actually shipped to the browser live in
  ``site/case-study-taxonomy-lab-data.js`` (``case_study_index.entries[]``:
  ``word_count`` + ``reading_time_minutes``, wpm 200). NO existing tool
  reconciles that index against the pages it describes, so a badge can drift
  from its page forever without a single finding. This CLI owns exactly that
  reconciliation, and it re-uses the index's OWN counting law rather than
  inventing a fifth convention.

Counting law: IMPORTED, never retyped. ``tools/case_study_index.py`` (schema
``l3-portfolio/case-study-index/v1``) is the builder that produced the index,
so it is the only authority on what a "word" and a "minute" mean here: words =
whitespace-split tokens of visible BODY text (heading text INCLUDED) containing
>= 1 alphanumeric char; script/style/noscript/nav/footer/aside excluded;
entities decoded (convert_charrefs); ``minutes = max(1, ceil(words / wpm))``.
``parse_page`` and ``reading_time`` are called directly, so this CLI can never
drift from the badge generator it audits. A local re-implementation was
measured and discarded: it agreed on all six pages only by coincidence of
chunk boundaries, and two conventions on one law is the defect this tool exists
to catch.

Laws:
  D1 declared_words_drift      SEVERE   declared word_count vs recomputed
                               words, beyond --tolerance-pct (default 10).
  D2 declared_minutes_mismatch SEVERE   declared reading_time_minutes vs
                               recomputed minutes, beyond --max-minute-delta
                               (default 1).
  D3 badge_self_inconsistent   SEVERE   the badge contradicts ITSELF: declared
                               minutes != max(1, ceil(declared_words / wpm)).
  D4 page_missing              SEVERE   a declared path has no file on disk.
  D5 inpage_claim_conflict     SEVERE   an in-page "N min read" string
                               disagrees with the index badge (W252 owns
                               claim-vs-computed; claim-vs-index is new).
  A1 page_without_badge        ADVISORY an HTML case study absent from the
                               index carries no badge at all.
  A2 badge_understates         ADVISORY recomputed minutes exceed declared
                               (direction census; the direction that breaks a
                               "30s explainer + deep dive" promise).

Exit codes: 0 clean, 1 findings, 2 usage/IO/shape error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional

TOOLS = Path(__file__).resolve().parent.parent / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

# The badge generator IS the counting law; import it, never retype it.
import case_study_index as index_law  # noqa: E402

SCHEMA = "l3-portfolio/case-study-badge-reconcile/v1"
INDEX_JS = "site/case-study-taxonomy-lab-data.js"
INDEX_KEY = "window.CASE_STUDY_TAXONOMY_LAB_DATA"
HTML_DIR = "site/case-studies"

# W252's claim regex, reused verbatim (noun-guard keeps "30-min Readout" out).
CLAIM_RE = re.compile(
    r"\b(\d+(?:\.\d+)?)\s*[-\u2010-\u2015]?\s*(?:min|minute|mins|minutes)\b"
    r"[^\w\d]{0,4}read(?![\-\w])", re.IGNORECASE)

SEVERITY = {
    "D1_declared_words_drift": "SEVERE",
    "D2_declared_minutes_mismatch": "SEVERE",
    "D3_badge_self_inconsistent": "SEVERE",
    "D4_page_missing": "SEVERE",
    "D5_inpage_claim_conflict": "SEVERE",
    "A1_page_without_badge": "ADVISORY",
    "A2_badge_understates": "ADVISORY",
}
VIOLATING = ("SEVERE",)
CODES = tuple(SEVERITY)

ZERO_STATE = "No declared badges — nothing to reconcile."


class InputError(Exception):
    """Usage/IO/shape error -> rc 2, one stderr line."""


# Claim-scan only: these constants decide which text the D5 in-page claim regex
# may see. They are NOT a word-count law — word counting is delegated to
# index_law.parse_page above, and these must never be used to count words.
CLAIM_SKIP_TAGS = {"head", "script", "style", "noscript", "nav", "footer",
                   "aside"}
CLAIM_VOID_TAGS = {"img", "br", "hr", "meta", "link", "input", "source",
                   "track", "wbr", "col", "base", "area", "embed", "param"}


class BodyText(HTMLParser):
    """Visible body text for the D5 claim scan only (never for counting)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.parts: List[str] = []

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag in CLAIM_VOID_TAGS:
            return
        if tag in CLAIM_SKIP_TAGS:
            self.skip += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in CLAIM_SKIP_TAGS and self.skip:
            self.skip -= 1

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.parts.append(data)


def page_text(src: str) -> str:
    p = BodyText()
    p.feed(src)
    p.close()
    return " ".join(p.parts)


def minutes_for(words: int, wpm: int) -> int:
    """Index law, delegated: max(1, ceil(words / wpm))."""
    return index_law.reading_time(words, wpm)


def load_index(path: Path) -> Dict[str, Any]:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputError(str(exc)) from exc
    i = raw.find(INDEX_KEY)
    if i < 0:
        raise InputError(f"{path.name}: no {INDEX_KEY} assignment")
    j = raw.index("=", i) + 1
    body = raw[j:].rstrip().rstrip(";")
    try:
        data = json.loads(body)
    except json.JSONDecodeError as exc:
        raise InputError(f"{path.name}: index payload is not JSON: {exc}"
                         ) from exc
    idx = data.get("case_study_index") if isinstance(data, dict) else None
    if not isinstance(idx, dict):
        raise InputError(f"{path.name}: no case_study_index object")
    entries = idx.get("entries")
    if not isinstance(entries, list):
        raise InputError(f"{path.name}: case_study_index.entries is not a list")
    wpm = idx.get("wpm")
    if not isinstance(wpm, int) or isinstance(wpm, bool) or wpm <= 0:
        raise InputError(f"{path.name}: case_study_index.wpm must be a "
                         "positive int")
    return {"wpm": wpm, "entries": entries}


def reconcile(root: Path, entries: List[Any], wpm: int, tol_pct: float,
              max_delta: int) -> Dict[str, Any]:
    findings: List[Dict[str, str]] = []
    rows: List[Dict[str, Any]] = []
    declared_paths = set()

    for pos, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise InputError(f"entries[{pos}] must be an object")
        slug = entry.get("id")
        rel = entry.get("path")
        if not isinstance(slug, str) or not slug.strip():
            raise InputError(f"entries[{pos}] needs a non-empty id")
        if not isinstance(rel, str) or not rel.strip():
            raise InputError(f"entries[{pos}] ({slug}) needs a path")
        words = entry.get("word_count")
        mins = entry.get("reading_time_minutes")
        for name, val in (("word_count", words),
                          ("reading_time_minutes", mins)):
            if not isinstance(val, int) or isinstance(val, bool) or val < 0:
                raise InputError(f"entries[{pos}] ({slug}) {name} must be a "
                                 "non-negative int")
        declared_paths.add(rel)

        page = root / rel
        if not page.is_file():
            findings.append({"code": "D4_page_missing", "page": rel,
                             "detail": f"{slug}: declared path {rel} has no "
                                       "file on disk"})
            rows.append({"id": slug, "path": rel, "declared_words": words,
                         "declared_minutes": mins, "actual_words": None,
                         "actual_minutes": None, "drift_pct": None,
                         "minute_delta": None})
            continue

        try:
            actual_words = index_law.parse_page(page)["word_count"]
        except ValueError as exc:          # no h1 / empty heading set
            raise InputError(str(exc)) from exc
        src = page.read_text(encoding="utf-8")
        actual_mins = minutes_for(actual_words, wpm)
        drift = (actual_words - words) / words * 100.0 if words else None
        delta = actual_mins - mins

        if drift is None or abs(drift) > tol_pct:
            findings.append({
                "code": "D1_declared_words_drift", "page": rel,
                "detail": f"{slug}: declared {words} words, page carries "
                          f"{actual_words} ({drift:+.1f}% vs "
                          f"{tol_pct:g}% tolerance)" if drift is not None else
                          f"{slug}: declared 0 words, page carries "
                          f"{actual_words}"})
        if abs(delta) > max_delta:
            findings.append({
                "code": "D2_declared_minutes_mismatch", "page": rel,
                "detail": f"{slug}: badge says {mins} min, page reads "
                          f"{actual_mins} min at {wpm} wpm (delta {delta:+d}, "
                          f"tolerance ±{max_delta})"})
        if minutes_for(words, wpm) != mins:
            findings.append({
                "code": "D3_badge_self_inconsistent", "page": rel,
                "detail": f"{slug}: declared {words} words at {wpm} wpm is "
                          f"{minutes_for(words, wpm)} min, badge says {mins}"})
        claim = CLAIM_RE.search(page_text(src))
        if claim:
            claimed = float(claim.group(1))
            if abs(claimed - mins) > 0.001:
                findings.append({
                    "code": "D5_inpage_claim_conflict", "page": rel,
                    "detail": f"{slug}: page body claims {claim.group(0)!r} "
                              f"but the index badge says {mins} min"})
        if delta > 0:
            findings.append({
                "code": "A2_badge_understates", "page": rel,
                "detail": f"{slug}: page reads {actual_mins} min, badge "
                          f"publishes {mins} min (understates by {delta})"})
        rows.append({"id": slug, "path": rel, "declared_words": words,
                     "declared_minutes": mins, "actual_words": actual_words,
                     "actual_minutes": actual_mins, "drift_pct": drift,
                     "minute_delta": delta})

    for page in sorted((root / HTML_DIR).glob("*.html")):
        rel = f"{HTML_DIR}/{page.name}"
        if rel not in declared_paths:
            findings.append({"code": "A1_page_without_badge", "page": rel,
                             "detail": f"{page.name}: published case study "
                                       "carries no badge in the index"})

    counts = {f"code_{c}": sum(1 for f in findings if f["code"] == c)
              for c in CODES}
    counts["findings_total"] = len(findings)
    counts["violators"] = sum(1 for f in findings
                              if SEVERITY[f["code"]] in VIOLATING)
    counts["pages"] = len(rows)
    counts["missing_pages"] = sum(1 for r in rows
                                  if r["actual_words"] is None)
    counts["declared_words_total"] = sum(r["declared_words"] for r in rows)
    counts["actual_words_total"] = sum(r["actual_words"] or 0 for r in rows)
    if not rows:
        findings.append({"code": "A1_page_without_badge", "page": "-",
                         "detail": ZERO_STATE})
        counts["findings_total"] = len(findings)
        counts["code_A1_page_without_badge"] = 1
    return {"wpm": wpm, "tolerance_pct": tol_pct, "max_minute_delta": max_delta,
            "rows": rows, "findings": findings, "counts": counts,
            "clean": counts["violators"] == 0,
            "exit_code": 1 if counts["violators"] else 0}


def render_markdown(res: Dict[str, Any]) -> str:
    c = res["counts"]
    out = ["# Case-study read-time badge reconciliation", "",
           f"- schema: `{SCHEMA}` · wpm: {res['wpm']} "
           f"(index law: max(1, ceil(words / wpm)))",
           f"- tolerance: ±{res['tolerance_pct']:g}% words, "
           f"±{res['max_minute_delta']} min",
           f"- badges: {c['pages']} · declared words: "
           f"{c['declared_words_total']} · actual words: "
           f"{c['actual_words_total']} · findings: {c['findings_total']} "
           f"· verdict: {'CLEAN' if res['clean'] else 'VIOLATIONS'}",
           ""]
    if not res["rows"]:
        out += [ZERO_STATE, ""]
    else:
        out += ["| page | declared words | actual words | drift | badge min | "
                "actual min |", "|---|---:|---:|---:|---:|---:|"]
        for r in res["rows"]:
            drift = "—" if r["drift_pct"] is None else f"{r['drift_pct']:+.1f}%"
            aw = "—" if r["actual_words"] is None else str(r["actual_words"])
            am = "—" if r["actual_minutes"] is None else str(r["actual_minutes"])
            out.append(f"| {r['id']} | {r['declared_words']} | {aw} | {drift} "
                       f"| {r['declared_minutes']} | {am} |")
        out.append("")
    out += ["## Findings", ""]
    for f in res["findings"]:
        out.append(f"- [{SEVERITY[f['code']]}] {f['detail']}")
    if not res["findings"]:
        out.append("- (none)")
    out += ["", "## Zero-write", "",
            "Read-only reconciliation: zero site/page bytes written, zero "
            "network, zero clock, zero hostnames or credentials in output.",
            ""]
    return "\n".join(out)


def render_json(res: Dict[str, Any]) -> str:
    face = dict(res)
    face["schema"] = SCHEMA
    face["severity"] = dict(SEVERITY)
    return json.dumps(face, indent=2)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="case_study_badge_reconcile_cli.py",
        description="Reconcile declared read-time badges against actual "
                    "narrative word counts (read-only, offline, stdlib).")
    ap.add_argument("--root", default="",
                    help="repo root (default: parents[1] of this file)")
    ap.add_argument("--index", default="",
                    help=f"badge index JS (default: <root>/{INDEX_JS})")
    ap.add_argument("--wpm", type=int, default=0,
                    help="override the index wpm (0 = use the index value)")
    ap.add_argument("--tolerance-pct", type=float, default=10.0)
    ap.add_argument("--max-minute-delta", type=int, default=1)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)

    root = Path(args.root) if args.root else Path(__file__).resolve().parents[1]
    index_path = Path(args.index) if args.index else root / INDEX_JS
    if args.tolerance_pct < 0 or args.max_minute_delta < 0 or args.wpm < 0:
        print(f"{SCHEMA}: tolerances and --wpm must be non-negative",
              file=sys.stderr)
        return 2
    try:
        idx = load_index(index_path)
        wpm = args.wpm or idx["wpm"]
        res = reconcile(root, idx["entries"], wpm, args.tolerance_pct,
                        args.max_minute_delta)
        res["source"] = str(index_path.name)
        rendered = render_json(res) if args.json else render_markdown(res)
    except InputError as exc:
        print(f"{SCHEMA}: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"{SCHEMA}: {exc}", file=sys.stderr)
        return 2
    if args.out:
        Path(args.out).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return res["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
