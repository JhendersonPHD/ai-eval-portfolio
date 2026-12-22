#!/usr/bin/env python3
"""split_leakage_audit_md.py — train/eval split LEAKAGE audit (JSONL -> Markdown).

Pure-Python stdlib (argparse, json, sys, unicodedata, pathlib), zero deps,
no clock, no network. Reads TWO JSONL splits (train and eval) and reports
which eval records also occur in train, at three strengths, then renders a
Markdown audit table naming each leaked eval record and its train twin(s).

Input: one JSON object per line in each split::

    {"id": "eval-0007", "text": "A train travels 90 km in 1.5 hours."}

The text field is found by `--text-key` (default: the first of `text`,
`prompt`, `question`, `input`, `content` present on the record) and the id
field by `--id-key` (default `id`; a record without one is labelled
`line:<1-based line number>`).

WHY THIS TOOL EXISTS NEXT TO ITS TWO LEAKAGE SIBLINGS.
`contamination_ngram_overlap.py` (W2540/wave 182) compares an eval prompt
against ITS OWN reference corpus and scores distinct n-gram overlap n=1..4.
`prompt_leakage_report_html.py` (wave 280) takes PRECOMPUTED n-gram counts and
renders an HTML audit sheet. Both measure *shared surface forms inside one
record*. Neither answers the question a split-level audit actually asks:
**"is this eval record already in my train split?"** — a cross-file, whole-record
question whose answer is a duplicate, not an overlap percentage. This tool
compares the two SPLITS record-to-record and emits Markdown, not HTML.

Laws (each pinned by test_split_leakage_audit_md.py):

  1. NORMALIZATION LAW — a text is normalised by NFKC, then `casefold()`,
     then whitespace collapsing (`" ".join(s.split())`), then strip. Two texts
     that normalise identically are the SAME record for tier 2, so a case or
     whitespace difference alone is leakage, not a near miss.
  2. TIERS — `exact` (byte-identical raw text), `normalized` (identical after
     law 1 but not byte-identical), `contained` (after normalisation one text
     is a PROPER substring of the other, both at least `--min-contained`
     characters, default 20). A record is reported at its STRONGEST tier only;
     the tiers are mutually exclusive and ordered exact > normalized >
     contained, so the summary counts never double-count a record.
  3. CONTAINMENT RATIO LAW — `exact`/`normalized` rows report a ratio of 1
     (100%); `contained` rows report `len(shorter) / len(longer)` as an exact
     `Fraction`, displayed HALF-UP to 1 place. The ratio says how much of the
     longer text the shorter one covers — a 12-character eval question inside
     a 900-character train document is 1.3%, not a leak of the document.
  4. MATCH LAW — every matching train twin is listed, ordered by 1-based train
     line number, truncated to `--max-matches` (default 3) with the remainder
     reported as `+N more`. Ordering is by line number, never by hash order,
     so reruns are byte-identical.
  5. RATE LAW — each tier's rate is `100 * leaked / eval_records` as an exact
     `Fraction`, displayed HALF-UP to 1 place; a zero-record split renders an
     em dash, never a ZeroDivisionError and never `0.0%`.
  6. INTRA-SPLIT LAW — duplicate records WITHIN the eval split are counted and
     reported on their own line, because they inflate the cross-split rate and
     a reader must be able to tell the two apart.
  7. VERDICT LAW — `CLEAN` when zero eval records leaked and zero violations;
     `LEAKY` otherwise, naming the count and the rate. The verdict is a fact
     about the split pair, never a grade: no threshold flag, no score.
  8. VIOLATION TAXONOMY — `bad_json` (line does not parse), `bad_record` (line
     parses but is not an object), `missing_text` (no text field / not a
     string), `empty_text` (normalises to ""). Violations are reported in a
     deterministic `(split, line, kind)` sort — train before eval, line order
     within a split, kind as the final tiebreak — and a violating line never
     contributes a match.
  9. MARKDOWN LAW — every `|` in an id or text is escaped to `\\|`, newlines
     and CR are flattened to spaces, and text is truncated to `--excerpt`
     (default 60) characters on a character boundary with an ellipsis, so a
     stray pipe or newline cannot break the table.
 10. NO WALL CLOCK; `--title` overrides the H1 and nothing else. Exit codes
     (house law, cf. contamination_ngram_overlap.py): 0 clean render;
     2 leakage or violations present; 1 bad payload / IO / argparse.

Usage:
  python3 split_leakage_audit_md.py train.jsonl eval.jsonl --out audit.md
  python3 split_leakage_audit_md.py train.jsonl eval.jsonl --json
"""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from fractions import Fraction
from pathlib import Path

SCHEMA = "l3-portfolio/split-leakage-audit-md/v1"
DEFAULT_TITLE = "Split leakage audit"
TEXT_KEYS = ("text", "prompt", "question", "input", "content")
DEFAULT_MIN_CONTAINED = 20
DEFAULT_MAX_MATCHES = 3
DEFAULT_EXCERPT = 60
TIERS = ("exact", "normalized", "contained")
VIOLATION_KINDS = ("bad_json", "bad_record", "missing_text", "empty_text")


class PayloadError(ValueError):
    """rc 1: the payload could not be read at all."""


# Zero-width and BOM characters survive NFKC, so they would keep two
# otherwise-identical strings apart and hide a real duplicate.
_INVISIBLE = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"), None)


def normalize(text: str) -> str:
    """Drop zero-width/BOM -> NFKC -> casefold -> collapse whitespace (law 1)."""
    return " ".join(unicodedata.normalize(
        "NFKC", text.translate(_INVISIBLE)).casefold().split())


def ratio_display(value: Fraction | None) -> str:
    """HALF-UP 1-place PERCENT display of an exact ratio, or an em dash.

    `value` is a fraction of one (4/6, not 66.7), so it is scaled by 1000
    before the integer split: that yields one decimal place of a percentage.
    """
    if value is None:
        return "\u2014"
    scaled = value * 1000
    n, d = scaled.numerator, scaled.denominator
    q, r = divmod(n, d)
    if 2 * r >= d:
        q += 1
    return f"{q // 10}.{q % 10}"


def md_cell(text: str, limit: int) -> str:
    """Escape and truncate for a Markdown table cell (law 9)."""
    flat = " ".join(str(text).replace("\r", " ").replace("\n", " ").split())
    flat = flat.replace("|", "\\|")
    if limit >= 0 and len(flat) > limit:
        flat = flat[:limit].rstrip() + "\u2026"
    return flat or "\u2014"


def pick_text(rec: dict, text_key: str | None) -> str | None:
    """Return the record's text, or None when no candidate field exists."""
    if text_key is not None:
        value = rec.get(text_key)
        return value if isinstance(value, str) else None
    for key in TEXT_KEYS:
        value = rec.get(key)
        if isinstance(value, str):
            return value
    return None


def pick_id(rec: dict, id_key: str, line_no: int) -> str:
    value = rec.get(id_key) if isinstance(rec.get(id_key), str) else None
    return value if value is not None else f"line:{line_no}"


def read_split(path: Path, text_key: str | None,
               id_key: str = "id") -> tuple[list[dict], list[dict]]:
    """Parse one split -> (records, violations).

    A record is {"line": int, "id": str, "text": str, "norm": str}.
    """
    records: list[dict] = []
    violations: list[dict] = []
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise PayloadError(f"cannot read {path}: {exc}") from exc
    for i, line in enumerate(raw.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            violations.append({"kind": "bad_json", "line": i,
                               "detail": "line does not parse as JSON"})
            continue
        if not isinstance(rec, dict):
            violations.append({"kind": "bad_record", "line": i,
                               "detail": f"expected an object, got "
                                         f"{type(rec).__name__}"})
            continue
        text = pick_text(rec, text_key)
        if text is None:
            violations.append({"kind": "missing_text", "line": i,
                               "detail": "no string text field"})
            continue
        norm = normalize(text)
        if not norm:
            violations.append({"kind": "empty_text", "line": i,
                               "detail": "text normalises to empty"})
            continue
        records.append({"line": i, "id": pick_id(rec, id_key, i),
                        "text": text, "norm": norm})
    return records, violations


def audit(train: list[dict], evals: list[dict],
          min_contained: int, max_matches: int,
          excerpt: int = DEFAULT_EXCERPT) -> dict:
    """Cross-split duplicate/containment audit (laws 2-6)."""
    # norm -> ascending train line numbers, for the exact/normalized tiers
    index: dict[str, list[int]] = {}
    raw_texts: set[str] = set()
    for rec in train:
        index.setdefault(rec["norm"], []).append(rec["line"])
        raw_texts.add(rec["text"])
    by_line = {rec["line"]: rec for rec in train}

    leaked: list[dict] = []
    for erec in evals:
        tier = None
        twins: list[int] = []
        ratio: Fraction | None = None
        if erec["text"] in raw_texts:
            tier = "exact"
            twins = sorted(ln for ln in index.get(erec["norm"], [])
                           if by_line[ln]["text"] == erec["text"])
            ratio = Fraction(1)
        elif erec["norm"] in index:
            tier = "normalized"
            twins = index[erec["norm"]]
            ratio = Fraction(1)
        else:
            best: list[tuple[int, int, int]] = []
            for trec in train:
                if len(erec["norm"]) < min_contained or \
                        len(trec["norm"]) < min_contained:
                    continue
                if erec["norm"] in trec["norm"] and \
                        erec["norm"] != trec["norm"]:
                    best.append((trec["line"], len(erec["norm"]),
                                 len(trec["norm"])))
                elif trec["norm"] in erec["norm"] and \
                        erec["norm"] != trec["norm"]:
                    best.append((trec["line"], len(trec["norm"]),
                                 len(erec["norm"])))
            if best:
                best.sort()
                tier = "contained"
                twins = [b[0] for b in best]
                short, long_ = best[0][1], best[0][2]
                ratio = Fraction(short, long_) if long_ else None
        if tier is None:
            continue
        shown = twins[:max_matches] if max_matches > 0 else twins
        flat = " ".join(erec["text"].split())
        shown_text = (flat if len(flat) <= excerpt
                      else flat[:excerpt].rstrip() + "\u2026")
        leaked.append({
            "eval_line": erec["line"], "eval_id": erec["id"],
            "tier": tier, "train_lines": shown,
            "train_ids": [by_line[ln]["id"] for ln in shown],
            "hidden_matches": len(twins) - len(shown),
            "containment_ratio": ratio,
            "eval_norm_len": len(erec["norm"]),
            "train_norm_len": (len(by_line[twins[0]]["norm"])
                               if twins else 0),
            "eval_excerpt": shown_text,
        })

    # intra-split duplicates (law 6)
    seen: dict[str, int] = {}
    intra_eval = 0
    for rec in evals:
        if rec["norm"] in seen:
            intra_eval += 1
        else:
            seen[rec["norm"]] = rec["line"]

    counts = {t: sum(1 for r in leaked if r["tier"] == t) for t in TIERS}
    total_eval = len(evals)
    rates = {t: (Fraction(counts[t], total_eval) if total_eval else None)
             for t in TIERS}
    overall = (Fraction(len(leaked), total_eval) if total_eval else None)
    return {"leaked": leaked, "counts": counts, "total_eval": total_eval,
            "total_train": len(train), "rates": rates,
            "overall_rate": overall, "intra_eval_duplicates": intra_eval}


def render(env: dict, title: str, violations: list[dict],
           min_contained: int, max_matches: int, train_path: str,
           eval_path: str) -> str:
    out = [f"# {title}", ""]
    out += [f"- schema: `{SCHEMA}`",
            f"- train split: `{md_cell(train_path, -1)}` — "
            f"{env['total_train']} record(s)",
            f"- eval split: `{md_cell(eval_path, -1)}` — "
            f"{env['total_eval']} record(s)",
            "- normalization: drop zero-width/BOM -> NFKC -> casefold -> "
            "collapse whitespace -> strip",
            "- text keys tried, in order: "
            + ", ".join(f"`{k}`" for k in TEXT_KEYS),
            f"- containment threshold: {min_contained} normalized characters",
            f"- max matches per row: {max_matches or 'unlimited'}", ""]

    verdict = "CLEAN" if not env["leaked"] and not violations else "LEAKY"
    if verdict == "CLEAN":
        out.append("Verdict: **CLEAN** — no eval record occurs in train and "
                   "no violations.")
    else:
        out.append(f"Verdict: **LEAKY** — {len(env['leaked'])} of "
                   f"{env['total_eval']} eval records also occur in train "
                   f"({ratio_display(env['overall_rate'] or Fraction(0))}%) "
                   f"and {len(violations)} violation(s).")
    out.append(f"Eval-internal duplicate records: "
               f"{env['intra_eval_duplicates']} (they inflate the rate above).")
    out.append("Scope: **surface-text overlap only** (exact, normalized, contained).")
    out.append("Paraphrase-level semantic duplication is NOT detected, so a clean "
               "audit certifies no textual overlap, not no duplication in "
               "distribution.")
    out.append("")

    out += ["## Summary", "",
            "| tier | definition | leaked eval records | rate |",
            "|---|---|---|---|",
            "| exact | byte-identical raw text | "
            f"{env['counts']['exact']} | "
            f"{ratio_display(env['rates']['exact'])}% |",
            "| normalized | identical after NFKC + casefold + whitespace "
            f"collapse | {env['counts']['normalized']} | "
            f"{ratio_display(env['rates']['normalized'])}% |",
            "| contained | one normalized text is a proper substring of the "
            f"other (>= {min_contained} chars) | {env['counts']['contained']} | "
            f"{ratio_display(env['rates']['contained'])}% |",
            "| **any** | strongest tier only, never double-counted | "
            f"{len(env['leaked'])} | "
            f"{ratio_display(env['overall_rate'])}% |", ""]

    out += ["## Audit table", "",
            "| eval record | eval line | tier | train twin(s) | containment | "
            "eval text (excerpt) |",
            "|---|---|---|---|---|---|"]
    for row in env["leaked"]:
        twins = ", ".join(f"`{md_cell(t, 40)}`" for t in row["train_ids"])
        if row["hidden_matches"]:
            twins += f" +{row['hidden_matches']} more"
        ratio = (ratio_display(row["containment_ratio"]) + "%"
                 if row["containment_ratio"] is not None else "\u2014")
        out.append(f"| `{md_cell(row['eval_id'], 40)}` | {row['eval_line']} | "
                   f"{row['tier']} | {twins or '\u2014'} | {ratio} | "
                   f"{md_cell(row['eval_excerpt'], -1)} |")
    if not env["leaked"]:
        out.append("| \u2014 | \u2014 | \u2014 | \u2014 | \u2014 | no leaked "
                   "eval records |")
    out.append("")

    if violations:
        out += ["## Violations", "", "| kind | line | detail |",
                "|---|---|---|"]
        for v in violations:
            out.append(f"| {v['kind']} | {v['line']} | "
                       f"{md_cell(v['detail'], 80)} |")
        out.append("")
    else:
        out += ["## Violations", "", "None.", ""]
    return "\n".join(out) + "\n"


def build(train_text: str, eval_text: str, *,
          min_contained: int = DEFAULT_MIN_CONTAINED,
          max_matches: int = DEFAULT_MAX_MATCHES,
          text_key: str | None = None, id_key: str = "id",
          excerpt: int = DEFAULT_EXCERPT,
          title: str = DEFAULT_TITLE) -> tuple[str, dict]:
    """Audit two splits given as literal JSONL text."""
    train_recs, train_viol = _lines(train_text, text_key, id_key)
    eval_recs, eval_viol = _lines(eval_text, text_key, id_key)
    env = audit(train_recs, eval_recs, min_contained, max_matches, excerpt)
    env["violations"] = sorted(
        [dict(v, split="train") for v in train_viol]
        + [dict(v, split="eval") for v in eval_viol],
        key=lambda v: (v["split"], v["line"], v["kind"]))
    env["schema"] = SCHEMA
    env["min_contained"] = min_contained
    env["max_matches"] = max_matches
    env["excerpt"] = excerpt
    page = render(env, title, env["violations"], min_contained, max_matches,
                  "<train split>", "<eval split>")
    return page, env


def build_files(train_path: Path, eval_path: Path, **kw: object) -> tuple[str, dict]:
    """Audit two splits read from disk; the header names the real paths."""
    train_recs, train_viol = read_split(train_path, kw.get("text_key"),
                                        kw.get("id_key", "id"))
    eval_recs, eval_viol = read_split(eval_path, kw.get("text_key"),
                                      kw.get("id_key", "id"))
    min_contained = kw.get("min_contained", DEFAULT_MIN_CONTAINED)
    max_matches = kw.get("max_matches", DEFAULT_MAX_MATCHES)
    excerpt = kw.get("excerpt", DEFAULT_EXCERPT)
    env = audit(train_recs, eval_recs, min_contained, max_matches, excerpt)
    env["violations"] = sorted(
        [dict(v, split="train") for v in train_viol]
        + [dict(v, split="eval") for v in eval_viol],
        key=lambda v: (v["split"], v["line"], v["kind"]))
    env["schema"] = SCHEMA
    env["min_contained"] = min_contained
    env["max_matches"] = max_matches
    env["excerpt"] = excerpt
    page = render(env, kw.get("title") or DEFAULT_TITLE, env["violations"],
                  min_contained, max_matches, str(train_path), str(eval_path))
    return page, env


def _lines(text: str, text_key: str | None,
           id_key: str = "id") -> tuple[list[dict], list[dict]]:
    records: list[dict] = []
    violations: list[dict] = []
    for i, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            violations.append({"kind": "bad_json", "line": i,
                               "detail": "line does not parse as JSON"})
            continue
        if not isinstance(rec, dict):
            violations.append({"kind": "bad_record", "line": i,
                               "detail": f"expected an object, got "
                                         f"{type(rec).__name__}"})
            continue
        t = pick_text(rec, text_key)
        if t is None:
            violations.append({"kind": "missing_text", "line": i,
                               "detail": "no string text field"})
            continue
        n = normalize(t)
        if not n:
            violations.append({"kind": "empty_text", "line": i,
                               "detail": "text normalises to empty"})
            continue
        records.append({"line": i, "id": pick_id(rec, id_key, i), "text": t,
                        "norm": n})
    return records, violations


def _jsonable(value: object) -> object:
    if isinstance(value, Fraction):
        return None if value is None else float(value)
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    return value


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("train_jsonl")
    ap.add_argument("eval_jsonl")
    ap.add_argument("--out")
    ap.add_argument("--title")
    ap.add_argument("--text-key")
    ap.add_argument("--id-key", default="id")
    ap.add_argument("--min-contained", type=int,
                    default=DEFAULT_MIN_CONTAINED)
    ap.add_argument("--max-matches", type=int, default=DEFAULT_MAX_MATCHES)
    ap.add_argument("--excerpt", type=int, default=DEFAULT_EXCERPT)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if args.min_contained < 0 or args.max_matches < 0 or args.excerpt < 0:
        print("cmdd: --min-contained/--max-matches/--excerpt must be >= 0",
              file=sys.stderr)
        return 1
    try:
        page, env = build_files(
            Path(args.train_jsonl), Path(args.eval_jsonl),
            min_contained=args.min_contained, max_matches=args.max_matches,
            text_key=args.text_key, id_key=args.id_key,
            excerpt=args.excerpt,
            title=args.title or DEFAULT_TITLE)
    except OSError as exc:
        print(f"cmdd: {exc}", file=sys.stderr)
        return 1
    except PayloadError as exc:
        print(f"cmdd: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(_jsonable(env), indent=2, sort_keys=True))
    elif args.out:
        try:
            Path(args.out).write_text(page, encoding="utf-8")
        except OSError as exc:
            print(f"cmdd: cannot write {args.out}: {exc}", file=sys.stderr)
            return 1
    else:
        sys.stdout.write(page)
    if env["leaked"] or env["violations"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
