#!/usr/bin/env python3
"""Wave 259 — glossary tooltip definition builder.

Reads ``notes/plain-english-glossary.json`` (schema
``l3-portfolio/plain-english-glossary/v1``), resolves a requested term list
(term OR alias, case-insensitive), re-enforces the glossary style law on every
resolved entry, and emits a deterministic tooltip-definitions document
(schema ``l3-portfolio/tooltip-definitions/v1``) ready for site JS injection.

Modes
  default    build and write ``--out`` (default ``notes/tooltip-definitions.json``)
  --check    build in memory, compare against ``--out``; never writes
  --stdout   print the document; never writes

Exit codes
  0  ok (build written, or --check in sync)
  1  --check drift (missing, or different from a fresh build)
  2  fail-closed violation: missing/ambiguous term, style-law break,
     where_used path missing on disk, unknown glossary schema, bad usage/IO

Stdlib only. Deterministic: no timestamps in the document, sorted keys,
requested term order preserved.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA_OUT = "l3-portfolio/tooltip-definitions/v1"
SCHEMA_IN = "l3-portfolio/plain-english-glossary/v1"
WAVE = 259
BUILDER = "scripts/build_glossary_tooltips.py"
DEFAULT_TERMS = ["ECE", "Brier", "ASR", "TTFT", "MTP"]


def load_glossary(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def resolve(glossary: dict, needle: str):
    """Resolve one requested term. Returns ``(entry, matched_alias)`` on a
    unique hit, else ``(None, "missing"|"ambiguous")``. Matching is on the
    canonical term or any alias, case-insensitive."""
    low = needle.strip().lower()
    hits = []
    for t in glossary.get("terms", []):
        if not isinstance(t, dict):
            continue
        term = str(t.get("term", ""))
        aliases = [str(a) for a in t.get("aliases", [])]
        if low == term.lower():
            hits.append((t, None))
        elif low in [a.lower() for a in aliases]:
            hits.append((t, next(a for a in aliases if a.lower() == low)))
    if not hits:
        return None, "missing"
    if len(hits) > 1:
        return None, "ambiguous"
    return hits[0]


def style_violations(entry: dict, style_law: dict, needle: str) -> list[str]:
    """Re-enforce the glossary style law (mirrors the W258 pins)."""
    term = str(entry.get("term", ""))
    expl = str(entry.get("explanation", ""))
    aliases = [str(a) for a in entry.get("aliases", [])]
    v: list[str] = []
    if not term or not aliases:
        v.append(f"{needle}: term/aliases missing")
    body = expl.strip()
    if not body:
        v.append(f"{needle}: empty explanation")
        return v
    if not body.endswith("."):
        v.append(f"{needle}: no terminal period")
    if body.count(".") != 1:
        v.append(f"{needle}: interior period (not one sentence)")
    if ";" in body:
        v.append(f"{needle}: semicolon")
    limit = int(style_law.get("max_words_per_explanation", 30))
    n = len(body.split())
    if n > limit:
        v.append(f"{needle}: {n} words > {limit}")
    low = body.lower()
    for banned in [term, *aliases]:
        if banned and banned.lower() in low:
            v.append(f"{needle}: recursive jargon {banned!r}")
    for tok in style_law.get("banned_tokens", []):
        if str(tok).lower() in low:
            v.append(f"{needle}: banned token {tok!r}")
    if "\n" in expl:
        v.append(f"{needle}: newline in explanation")
    if "http" in expl:
        v.append(f"{needle}: URL in explanation")
    if "**" in expl:
        v.append(f"{needle}: markdown in explanation")
    return v


def where_used_violations(entry: dict, repo: Path) -> list[str]:
    term = str(entry.get("term", ""))
    wu = entry.get("where_used")
    if not isinstance(wu, list) or not wu:
        return [f"{term}: where_used empty or not a list"]
    v: list[str] = []
    for w in wu:
        if not isinstance(w, str) or not w:
            v.append(f"{term}: bad where_used entry {w!r}")
            continue
        if not (repo / w).exists():
            v.append(f"{term}: where_used {w!r} missing on disk")
    return v


def build_document(glossary: dict, terms: list[str], repo: Path):
    """Build the tooltip document. Returns ``(doc, violations)``; ``doc`` is
    ``None`` when any violation fires (fail-closed)."""
    v: list[str] = []
    if glossary.get("schema") != SCHEMA_IN:
        v.append(f"glossary schema {glossary.get('schema')!r} != {SCHEMA_IN!r}")
    style_law = glossary.get("style_law", {})
    records: list[dict] = []
    seen: set[str] = set()
    for needle in terms:
        key = needle.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        entry, matched = resolve(glossary, needle)
        if entry is None:
            v.append(f"{needle}: term not in glossary ({matched})")
            continue
        v.extend(style_violations(entry, style_law, needle))
        v.extend(where_used_violations(entry, repo))
        records.append(
            {
                "term": str(entry["term"]),
                "aliases": [str(a) for a in entry["aliases"]],
                "explanation": str(entry["explanation"]),
                "where_used": [str(w) for w in entry["where_used"]],
            }
        )
    if v:
        return None, v
    doc = {
        "schema": SCHEMA_OUT,
        "wave": WAVE,
        "builder": BUILDER,
        "source": {
            "schema": glossary.get("schema"),
            "wave": glossary.get("wave"),
            "path": "notes/plain-english-glossary.json",
        },
        "style_law": style_law,
        "terms": records,
        "term_count": len(records),
    }
    return doc, []


def serialize(doc: dict) -> str:
    return json.dumps(doc, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    repo_default = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(
        description="Build tooltip-definitions JSON from the plain-English glossary."
    )
    ap.add_argument("--glossary", type=Path, default=repo_default / "notes" / "plain-english-glossary.json")
    ap.add_argument("--out", type=Path, default=None,
                    help="output path (default: <repo>/notes/tooltip-definitions.json)")
    ap.add_argument("--terms", default=",".join(DEFAULT_TERMS),
                    help="comma-separated term list (term or alias; default: " + ",".join(DEFAULT_TERMS) + ")")
    ap.add_argument("--check", action="store_true",
                    help="compare against --out without writing; rc 0 sync / 1 drift")
    ap.add_argument("--stdout", action="store_true", help="print the document; never write")
    args = ap.parse_args(argv)

    glossary_path: Path = args.glossary
    repo = glossary_path.resolve().parent.parent
    out: Path = args.out if args.out is not None else repo / "notes" / "tooltip-definitions.json"
    terms = [t for t in (s.strip() for s in args.terms.split(",")) if t]
    if not terms:
        print("no terms requested", file=sys.stderr)
        return 2
    try:
        glossary = load_glossary(glossary_path)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"glossary unreadable: {exc}", file=sys.stderr)
        return 2
    doc, violations = build_document(glossary, terms, repo)
    if violations:
        for line in violations:
            print(line, file=sys.stderr)
        return 2
    text = serialize(doc)
    if args.stdout:
        sys.stdout.write(text)
        return 0
    if args.check:
        if not out.exists():
            print(f"DRIFT: {out} missing", file=sys.stderr)
            return 1
        if out.read_text(encoding="utf-8") != text:
            print(f"DRIFT: {out} differs from a fresh build", file=sys.stderr)
            return 1
        print(f"in sync: {out} ({doc['term_count']} terms)")
        return 0
    out.write_text(text, encoding="utf-8")
    print(f"wrote {out.relative_to(repo)}: {doc['term_count']} terms -> {SCHEMA_OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())