#!/usr/bin/env python3
"""case_study_readtime_cli.py — W116 case-study readtime card CLI.

Read-only, stdlib-only, no network, no clock, byte-deterministic.
Schema: ``l3-portfolio/case-study-readtime-card/v1``.

Reads the case-study MARKDOWN SOURCES (``case-studies/*.md``) and the
PUBLISHED companions (``site/case-studies/*.html``), and emits one readtime
card per document plus the source->published PAIRING verdict.

Why this tool and not another law on a sibling (measured overlap, 2026-12-24):
  scripts/check_case_study_word_budget.py (W252) — HTML only, per-zone word
    budget at 200/238/175 wpm. Never opens the Markdown sources.
  scripts/check_case_study_reading_cards.py (W336) — HTML only, one card per
    page at 230 wpm, Flesch-Kincaid. Never opens the Markdown sources.
  scripts/check_case_study_readability.py (W177) — HTML only, flat 200 wpm,
    nav/footer counted, <pre> charged as words.
  tools/estimate_reading_time.py (schema l3-portfolio/reading-time-badges/v1)
    DOES price SOURCE Markdown, one document per invocation: prose words at
    230 wpm, code words separately, Medium's decaying image curve, FLOOR
    minutes. It is a per-draft badge estimator, so it takes positional paths
    and never enumerates ``case-studies/*.md``.
  None of the four pairs a source document to its published page, so none can
  see that a published companion has no source, or that the published page no
  longer carries the reading weight of the document it was rendered from.
  This CLI owns the ENUMERATION and the PAIRING; it re-uses the W252 average
  rate and W252's tokenizer/zone priority rather than inventing a fourth band.
  Known divergence from tools/estimate_reading_time.py on the SAME 33 sources:
  this CLI counts 50,263 prose words where that tool counts 62,530 (worst
  43.8% on case-study-27), because this CLI prices inline `` `code` `` spans as
  code (matching W252's <code> zone) while that tool deliberately keeps inline
  spans in prose. Both are defensible; the numbers are not interchangeable, so
  the report names which convention produced them.

Reading-time model (every constant cited, none tuned):
  words / WPM, WPM default 238 — adult silent non-fiction rate, Brysbaert &
    Dunabeitia 2019 meta-analysis, 190 studies / 18,573 readers
    (https://gwern.net/doc/psychology/linguistics/2019-brysbaert.pdf).
  + 12 s per image and + 30 s per fenced/<pre> code block — the editorial
    dwell adjustment used by reading-time estimators
    (https://induwara.lk/tools/reading-time-estimator,
     https://onlinecalculator.ae/miscellaneous/reading-time-calculator/).
  Code-block words are EXCLUDED from the prose word count (they are read at
  the dwell rate, not the prose rate) and reported separately.

Laws:
  E1 companion_readtime_drift — a paired source/published pair whose word
     counts differ by more than --drift-pct (default 25): the published page
     no longer carries the reading weight of its source.
  E2 published_without_source — a published companion with no Markdown source.
  A1 source_unpublished — a Markdown source with no published companion.
  A2 readtime_over_cap — card minutes above --cap-min (default 15; the site's
     own "30s explainer + deep-dive link" convention, W252 docstring).
  A3 thin_source — a Markdown source under 200 prose words (W177's C1 floor).

Exit codes: 0 clean, 1 errors (or any finding with --strict-advisories),
2 InputLaw, 3 SFW fail-closed, 4 usage.
"""

from __future__ import annotations

import argparse
import html as html_mod
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional

SCHEMA = "l3-portfolio/case-study-readtime-card/v1"
TAG = "W116"

WPM_DEFAULT = 238.0
IMAGE_DWELL_S = 12.0
CODE_BLOCK_DWELL_S = 30.0
CAP_MIN_DEFAULT = 15.0
DRIFT_PCT_DEFAULT = 25.0
THIN_WORDS = 200

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")
# Whitespace-delimited tokens containing at least one alphanumeric — the same
# tokenizer as check_case_study_word_budget.py (W252), so one page yields one
# prose count across the portfolio's reading-time tools.
_TOKEN_RE = re.compile(r"\S*[A-Za-z0-9]\S*")

_MD_FENCE = re.compile(r"```.*?```", re.S)
_MD_COMMENT = re.compile(r"<!--.*?-->", re.S)
_MD_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_MD_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_MD_INLINE = re.compile(r"(?<!`)`[^`\n]+`(?!`)")
_MD_BARE_URL = re.compile(r"https?://\S+")
_MD_DELIM_ROW = re.compile(r"^\s*\|?[\s:|-]+\|[\s:|-]*$", re.M)

_HTML_DROP = re.compile(
    r"<(script|style|noscript|template|svg|head)\b.*?</\1>", re.I | re.S)
# Zone priority matches W252's stack (code > chrome > prose): a reader scans
# <pre>/<code> line-by-line and skips nav/footer/aside, so neither is prose.
_HTML_PRE = re.compile(r"<pre\b.*?</pre>", re.I | re.S)
_HTML_CODE = re.compile(r"<code\b[^>]*>.*?</code>", re.I | re.S)
_HTML_CHROME = re.compile(
    r"<(header|nav|footer|aside)\b.*?</\1>", re.I | re.S)
_HTML_IMG = re.compile(r"<img\b[^>]*>", re.I)
_HTML_TAG = re.compile(r"<[^>]+>")


class InputLaw(Exception):
    """Unusable scan input; maps to rc 2."""


class SfwViolation(Exception):
    """Raised before any report is produced when a banned token is found."""


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def count_words(text: str) -> int:
    return len(_TOKEN_RE.findall(text))


def slug_of(name: str) -> str:
    """`case-study-25-foo.md` and `foo.html` both slug to `foo`."""
    stem = name.rsplit(".", 1)[0]
    return re.sub(r"^case-study-\d+-", "", stem)


def read_md(path: Path) -> Dict[str, int]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    text = _MD_COMMENT.sub(" ", raw)
    blocks = _MD_FENCE.findall(text)
    text = _MD_FENCE.sub(" ", text)
    spans = _MD_INLINE.findall(text)
    text = _MD_INLINE.sub(" ", text)
    images = len(_MD_IMAGE.findall(text))
    text = _MD_IMAGE.sub(" ", text)
    text = _MD_LINK.sub(r"\1", text)
    text = _MD_BARE_URL.sub(" ", text)
    text = _MD_DELIM_ROW.sub(" ", text)
    return {"prose_words": count_words(text),
            "code_words": count_words(" ".join(blocks + spans)),
            "code_blocks": len(blocks),
            "inline_code": len(spans),
            "chrome_words": 0,
            "images": images}


def read_html(path: Path) -> Dict[str, int]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    text = _HTML_DROP.sub(" ", raw)
    blocks = _HTML_PRE.findall(text)
    text = _HTML_PRE.sub(" ", text)
    spans = _HTML_CODE.findall(text)
    text = _HTML_CODE.sub(" ", text)
    chrome_words = count_words(html_mod.unescape(_HTML_TAG.sub(" ", " ".join(
        mo.group(0) for mo in _HTML_CHROME.finditer(text)))))
    text = _HTML_CHROME.sub(" ", text)
    images = len(_HTML_IMG.findall(text))
    text = _HTML_IMG.sub(" ", text)
    text = html_mod.unescape(_HTML_TAG.sub(" ", text))
    return {"prose_words": count_words(text),
            "code_words": count_words(" ".join(blocks + spans)),
            "code_blocks": len(blocks),
            "inline_code": len(spans),
            "chrome_words": chrome_words,
            "images": images}


def minutes_for(m: Dict[str, int], wpm: float) -> float:
    dwell = m["images"] * IMAGE_DWELL_S + m["code_blocks"] * CODE_BLOCK_DWELL_S
    return round(m["prose_words"] / wpm + dwell / 60.0, 2)


def build_report(md_dir: Path, html_dir: Path, wpm: float, cap_min: float,
                 drift_pct: float, only: Optional[str]) -> Dict:
    if not md_dir.is_dir():
        raise InputLaw(f"markdown source dir not found: {md_dir}")
    if not html_dir.is_dir():
        raise InputLaw(f"published dir not found: {html_dir}")
    md_files = sorted(md_dir.glob("*.md"))
    html_files = sorted(html_dir.glob("*.html"))
    if only:
        md_files = [p for p in md_files if only in p.name]
        html_files = [p for p in html_files if only in p.name]
    for p in md_files + html_files:
        hit = sfw_scan(p.name) or sfw_scan(p.read_text(
            encoding="utf-8", errors="replace"))
        if hit:
            raise SfwViolation(hit)

    cards: List[Dict] = []
    by_slug: Dict[str, Dict[str, Dict]] = {}
    for kind, files, reader in (("source", md_files, read_md),
                                ("published", html_files, read_html)):
        for p in files:
            m = reader(p)
            card = {"kind": kind, "name": p.name, "slug": slug_of(p.name),
                    "prose_words": m["prose_words"],
                    "code_words": m["code_words"],
                    "code_blocks": m["code_blocks"],
                    "inline_code": m["inline_code"],
                    "chrome_words": m["chrome_words"],
                    "images": m["images"],
                    "minutes": minutes_for(m, wpm)}
            cards.append(card)
            by_slug.setdefault(card["slug"], {})[kind] = card

    errors: List[Dict] = []
    advisories: List[Dict] = []
    pairs = 0
    for slug in sorted(by_slug):
        both = by_slug[slug]
        src, pub = both.get("source"), both.get("published")
        if src and pub:
            pairs += 1
            hi = max(src["prose_words"], pub["prose_words"])
            lo = min(src["prose_words"], pub["prose_words"])
            drift = 0.0 if hi == 0 else round((hi - lo) / hi * 100.0, 1)
            src["drift_pct"], pub["drift_pct"] = drift, drift
            if drift > drift_pct:
                errors.append({
                    "code": "E1", "law": "companion_readtime_drift",
                    "slug": slug, "drift_pct": drift,
                    "source_words": src["prose_words"],
                    "published_words": pub["prose_words"],
                    "source": src["name"], "published": pub["name"]})
        elif pub:
            pub["drift_pct"] = None
            errors.append({"code": "E2", "law": "published_without_source",
                           "slug": slug, "published": pub["name"],
                           "published_words": pub["prose_words"]})
        else:
            src = both["source"]  # a slug lacking "published" always has "source"
            src["drift_pct"] = None
            advisories.append({"code": "A1", "law": "source_unpublished",
                               "slug": slug, "source": src["name"],
                               "source_words": src["prose_words"]})
    for card in cards:
        if card["minutes"] > cap_min:
            advisories.append({"code": "A2", "law": "readtime_over_cap",
                               "name": card["name"], "kind": card["kind"],
                               "minutes": card["minutes"], "cap_min": cap_min})
        if card["kind"] == "source" and card["prose_words"] < THIN_WORDS:
            advisories.append({"code": "A3", "law": "thin_source",
                               "name": card["name"],
                               "prose_words": card["prose_words"],
                               "floor": THIN_WORDS})
    errors.sort(key=lambda f: (f["code"], f.get("slug", f.get("name", ""))))
    advisories.sort(key=lambda f: (f["code"], f.get("slug", f.get("name", ""))))
    cards.sort(key=lambda c: (-c["minutes"], c["kind"], c["name"]))

    census = {
        "sources_md": sum(1 for c in cards if c["kind"] == "source"),
        "published_html": sum(1 for c in cards if c["kind"] == "published"),
        "paired_slugs": pairs,
        "published_without_source": sum(1 for f in errors if f["code"] == "E2"),
        "source_unpublished": sum(1 for f in advisories if f["code"] == "A1"),
        "prose_words_total": sum(c["prose_words"] for c in cards),
        "code_words_total": sum(c["code_words"] for c in cards),
        "chrome_words_total": sum(c["chrome_words"] for c in cards),
        "inline_code_total": sum(c["inline_code"] for c in cards),
        "images_total": sum(c["images"] for c in cards),
        "code_blocks_total": sum(c["code_blocks"] for c in cards),
        "minutes_total": round(sum(c["minutes"] for c in cards), 2),
        "wpm": wpm,
        "image_dwell_s": IMAGE_DWELL_S,
        "code_block_dwell_s": CODE_BLOCK_DWELL_S,
    }
    counts: Dict[str, int] = {}
    for f in errors + advisories:
        counts[f["code"]] = counts.get(f["code"], 0) + 1
    return {"schema": SCHEMA, "md_dir": str(md_dir), "html_dir": str(html_dir),
            "census": census, "cards": cards, "errors": errors,
            "advisories": advisories,
            "summary": {"errors": len(errors), "advisories": len(advisories),
                        "counts": dict(sorted(counts.items()))},
            "_errors": errors, "_advisories": advisories}


def render_md(rep: Dict) -> str:
    c = rep["census"]
    out = [f"# Case-Study Readtime Cards ({SCHEMA})", "",
           f"- markdown sources: {c['sources_md']}  |  published companions: "
           f"{c['published_html']}  |  paired slugs: {c['paired_slugs']}",
           f"- published without source: {c['published_without_source']}  |  "
           f"source unpublished: {c['source_unpublished']}",
           f"- prose words: {c['prose_words_total']}  |  code words: "
           f"{c['code_words_total']} ({c['inline_code_total']} inline spans, "
           f"{c['code_blocks_total']} blocks; excluded from prose rate)  |  "
           f"chrome words skipped: {c['chrome_words_total']}  |  images: "
           f"{c['images_total']}",
           f"- reading model: words / {c['wpm']:g} wpm + "
           f"{c['image_dwell_s']:g}s/image + "
           f"{c['code_block_dwell_s']:g}s/code block",
           "- word-count convention: inline `code` / <code> spans are CODE "
           "(W252 zone priority), not prose. tools/estimate_reading_time.py "
           "keeps inline spans in prose, so its per-source counts run higher "
           "and are not interchangeable with these.",
           f"- findings: {rep['summary']['errors']} error / "
           f"{rep['summary']['advisories']} advisory", "",
           "## Cards (slowest first)", "",
           "|kind|document|prose words|code words|chrome|inline|images|"
           "blocks|minutes|drift %|",
           "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for card in rep["cards"]:
        drift = "—" if card.get("drift_pct") is None else f"{card['drift_pct']:.1f}"
        out.append(f"|{card['kind']}|{card['name']}|{card['prose_words']}|"
                   f"{card['code_words']}|{card['chrome_words']}|"
                   f"{card['inline_code']}|{card['images']}|"
                   f"{card['code_blocks']}|{card['minutes']:.2f}|{drift}|")
    if rep["errors"]:
        out += ["", "## Errors", ""]
        for f in rep["errors"]:
            if f["code"] == "E1":
                out.append(f"- **E1** `{f['slug']}` drift {f['drift_pct']}% — "
                           f"source {f['source_words']} words vs published "
                           f"{f['published_words']} words")
            else:
                out.append(f"- **E2** `{f['slug']}` published without source "
                           f"({f['published']}, {f['published_words']} words)")
    if rep["advisories"]:
        out += ["", "## Advisories", ""]
        for f in rep["advisories"]:
            if f["code"] == "A1":
                out.append(f"- **A1** `{f['slug']}` source unpublished "
                           f"({f['source']}, {f['source_words']} words)")
            elif f["code"] == "A2":
                out.append(f"- **A2** `{f['name']}` {f['minutes']} min > "
                           f"{f['cap_min']:g} min cap ({f['kind']})")
            else:
                out.append(f"- **A3** `{f['name']}` {f['prose_words']} prose "
                           f"words < {f['floor']} floor")
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="case_study_readtime_cli.py",
        description="Readtime cards for case-study Markdown sources and their "
                    "published HTML companions; flags pairing drift.")
    ap.add_argument("--md-dir", default="case-studies")
    ap.add_argument("--html-dir", default="site/case-studies")
    ap.add_argument("--file", default=None, help="substring name filter")
    ap.add_argument("--wpm", type=float, default=WPM_DEFAULT)
    ap.add_argument("--cap-min", type=float, default=CAP_MIN_DEFAULT)
    ap.add_argument("--drift-pct", type=float, default=DRIFT_PCT_DEFAULT)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true", dest="json_stdout")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    try:
        args = ap.parse_args(argv)
    except SystemExit:
        return 4
    if args.wpm <= 0 or args.cap_min <= 0 or args.drift_pct < 0:
        print("usage: --wpm > 0, --cap-min > 0, --drift-pct >= 0",
              file=sys.stderr)
        return 4
    try:
        rep = build_report(Path(args.md_dir), Path(args.html_dir), args.wpm,
                           args.cap_min, args.drift_pct, args.file)
    except InputLaw as exc:
        print(f"InputLaw: {exc}", file=sys.stderr)
        return 2
    except SfwViolation:
        print("SFW fail-closed: banned token in scope. No report written.",
              file=sys.stderr)
        return 3

    errors, advisories = rep["_errors"], rep["_advisories"]
    exit_code = 1 if errors else 0
    if args.strict_advisories and (errors or advisories):
        exit_code = 1
    payload = {k: v for k, v in rep.items() if not k.startswith("_")}
    payload["exit_code"] = exit_code
    md = render_md(rep)
    if sfw_scan(md) or sfw_scan(json.dumps(payload, sort_keys=True)):
        print("SFW fail-closed: banned token in report. No report written.",
              file=sys.stderr)
        return 3
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if not args.quiet:
        if args.json_stdout:
            print(json.dumps(payload, indent=1, sort_keys=True))
        else:
            print(md, end="")
            c = rep["census"]
            print(f"{TAG} census: sources={c['sources_md']} "
                  f"published={c['published_html']} pairs={c['paired_slugs']} "
                  f"errors={rep['summary']['errors']} "
                  f"advisories={rep['summary']['advisories']}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
