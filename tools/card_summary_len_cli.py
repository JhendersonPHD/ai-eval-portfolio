#!/usr/bin/env python3
"""Showcase card summary length + active-verb checker (stdlib only).

Input: ``{"cards": [...]}`` or a bare list of ``{"id"/"title",
"summary"/"blurb"/"description"/"excerpt"}``. Each blurb is checked
against a mobile truncation cap (default 120 chars) and a desktop cap
(default 280), a minimum length (default 40), and an active-verb rule:
at least one present-tense action verb (builds, measures, audits, ...)
and no passive ``is/are/was/were ... -ed/-en`` construction. Strict L3
only: L2/GlassThorn and lorem placeholders fail. Rows report char/word
counts and, when over a cap, the truncated preview a surface would
show. Exit 0 all pass, 1 any fail, 2 bad input. ``--json``/``--out``.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/card-summary-len/v1"
_ID_KEYS = ("id", "slug", "title", "name")
_SUMMARY_KEYS = ("summary", "blurb", "description", "excerpt")
_ACTIVE_VERBS = {
    "audits", "benchmarks", "builds", "catches", "checks", "classifies",
    "compares", "detects", "evaluates", "estimates", "explains", "exports",
    "flags", "generates", "improves", "measures", "predicts", "prevents",
    "ranks", "reduces", "renders", "reports", "runs", "scores", "ships",
    "tests", "tracks", "validates", "verifies", "warns", "writes",
}
_PASSIVE_RE = re.compile(
    r"\b(?:is|are|was|were|be|been|being|gets?|got)\s+(?:\w+ly\s+)?\w+(?:ed|en)\b",
    re.IGNORECASE)
_WORD_RE = re.compile(r"[A-Za-z][A-Za-z'-]*")


class InputError(ValueError):
    pass


def _normalize(text):
    return " ".join(text.split())


def active_verbs(text):
    """Present-tense action verbs found in ``text`` (base forms)."""
    found = set()
    for word in _WORD_RE.findall(text.lower()):
        if word in _ACTIVE_VERBS:
            found.add(word)
        elif word.endswith("s") and word[:-1] in _ACTIVE_VERBS:
            found.add(word[:-1])
    return sorted(found)


def audit_cards(data, mobile_max=120, desktop_max=280, min_chars=40):
    """Return (rows, summary) for a card index document."""
    if not 1 <= min_chars <= mobile_max <= desktop_max:
        raise InputError("need 1 <= --min-chars <= --mobile-max <= --desktop-max")
    rows_data = data["cards"] if isinstance(data, dict) and isinstance(data.get("cards"), list) else data
    if not isinstance(rows_data, list) or not rows_data:
        raise InputError("input must be a non-empty list of cards or {cards: [...]}")
    rows = []
    for n, card in enumerate(rows_data, 1):
        if not isinstance(card, dict):
            raise InputError(f"card {n}: object required")
        card_id = next((card[k] for k in _ID_KEYS
                        if isinstance(card.get(k), str) and card[k].strip()), None)
        if not card_id:
            raise InputError(f"card {n}: non-empty id/title required")
        raw = next((card[k] for k in _SUMMARY_KEYS if isinstance(card.get(k), str)), None)
        if raw is None:
            raise InputError(f"{card_id}: summary/blurb/description required")
        summary = _normalize(raw)
        if not summary:
            raise InputError(f"{card_id}: summary is empty")
        issues = []
        if len(summary) < min_chars:
            issues.append({"kind": "too_short", "detail": f"{len(summary)} chars < min {min_chars}"})
        if len(summary) > mobile_max:
            issues.append({"kind": "over_mobile", "detail": f"{len(summary)} chars > mobile cap {mobile_max}"})
        if len(summary) > desktop_max:
            issues.append({"kind": "over_desktop", "detail": f"{len(summary)} chars > desktop cap {desktop_max}"})
        verbs = active_verbs(summary)
        if summary and not verbs:
            issues.append({"kind": "no_active_verb", "detail": "no present-tense action verb found"})
        passive = _PASSIVE_RE.search(summary)
        if passive:
            issues.append({"kind": "passive_voice", "detail": f"passive construction {passive.group(0)!r}"})
        if re.search(r"\bL2\b|GlassThorn", summary, re.IGNORECASE):
            issues.append({"kind": "air_gap", "detail": "L2 reference breaks the strict L3 air-gap"})
        if re.search(r"lorem|todo|placeholder", summary, re.IGNORECASE):
            issues.append({"kind": "placeholder", "detail": "placeholder text in summary"})
        row = {"id": card_id.strip(), "chars": len(summary),
               "words": len(_WORD_RE.findall(summary)), "active_verbs": verbs,
               "mobile_ok": len(summary) <= mobile_max,
               "desktop_ok": len(summary) <= desktop_max, "ok": not issues,
               "issues": issues}
        if len(summary) > mobile_max:
            row["mobile_preview"] = summary[:mobile_max].rstrip() + "…"
        if len(summary) > desktop_max:
            row["desktop_preview"] = summary[:desktop_max].rstrip() + "…"
        rows.append(row)
    summary_out = {"schema": SCHEMA, "cards": len(rows),
                   "pass": sum(r["ok"] for r in rows), "fail": sum(not r["ok"] for r in rows),
                   "mobile_max": mobile_max, "desktop_max": desktop_max,
                   "min_chars": min_chars}
    return rows, summary_out


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="card index JSON file, or - for stdin")
    ap.add_argument("--mobile-max", type=int, default=120)
    ap.add_argument("--desktop-max", type=int, default=280)
    ap.add_argument("--min-chars", type=int, default=40)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write JSON report to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        rows, summary = audit_cards(json.loads(text), args.mobile_max,
                                    args.desktop_max, args.min_chars)
    except (InputError, OSError, json.JSONDecodeError) as exc:
        print(f"card_summary_len: {exc}", file=sys.stderr)
        return 2
    if args.json:
        payload = json.dumps({"rows": rows, **summary}, indent=2) + "\n"
    else:
        lines = [f"{r['id']}: {r['chars']} chars, {r['words']} words, "
                 f"verbs={r['active_verbs'] or '-'} — {'PASS' if r['ok'] else 'FAIL'}"
                 + (f" ({'; '.join(i['detail'] for i in r['issues'])})" if r["issues"] else "")
                 for r in rows]
        lines.append(f"{summary['pass']}/{summary['cards']} cards pass")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if summary["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
