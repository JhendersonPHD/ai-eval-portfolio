#!/usr/bin/env python3
"""Benchmark citation completeness audit.

Input JSON: a benchmark-card manifest — one object, an array, or
{"cards": [...]}. Each card must cite, under any alias:
  dataset source  (dataset_source/dataset/source/dataset_url/citation)
  license         (license/dataset_license/licence)
  evaluation metric (metric/metrics/evaluation_metric/primary_metric)
Values must be non-empty strings (or a non-empty list of strings, or
an object with name/url for dataset source); placeholders
(TBD/TODO/unknown/n/a) count as missing. --require-field adds extra
required alias groups (comma-separated aliases per field, repeatable).
Exit 0 all cards complete, 1 some missing, 2 bad input. Stdlib only.
"""
import argparse, json, sys
from pathlib import Path

SCHEMA = "l3-portfolio/cite-audit/v1"
REQUIRED = {
    "dataset_source": ("dataset_source", "dataset", "source", "dataset_url", "citation"),
    "license": ("license", "dataset_license", "licence"),
    "metric": ("metric", "metrics", "evaluation_metric", "primary_metric"),
}
PLACEHOLDERS = {"", "tbd", "todo", "unknown", "n/a", "na", "-", "none"}


class InputError(ValueError):
    pass


def _present(v):
    if isinstance(v, str):
        return v.strip().lower() not in PLACEHOLDERS
    if isinstance(v, list):
        return any(isinstance(x, str) and _present(x) for x in v)
    if isinstance(v, dict):
        return any(isinstance(v.get(k), str) and _present(v[k]) for k in ("name", "url", "id"))
    return v is not None


def _find(card, aliases):
    for a in aliases:
        if a in card and _present(card[a]):
            return a, card[a]
    return None, None


def ingest(text):
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise InputError(f"bad JSON: {e}")
    cards = data.get("cards", data.get("manifests", data)) if isinstance(data, dict) else data
    if isinstance(cards, dict):
        cards = [cards]
    if not isinstance(cards, list) or not cards or not all(isinstance(c, dict) for c in cards):
        raise InputError("expected one object, an array, or {\"cards\": [...]} of objects")
    return cards


def audit(cards, extra_required=None):
    required = dict(REQUIRED)
    for aliases in extra_required or []:
        required[aliases[0]] = tuple(aliases)
    results = []
    for i, card in enumerate(cards):
        name = next((card[k] for k in ("name", "id", "benchmark", "title") if isinstance(card.get(k), str)), f"card[{i}]")
        missing, found = [], {}
        for field, aliases in required.items():
            key, value = _find(card, aliases)
            (found.__setitem__(field, key) if key else missing.append(field))
        results.append({"card": name, "complete": not missing, "missing": missing,
                        "found_via": found, "completeness": round(1 - len(missing) / len(required), 12)})
    return {"schema": SCHEMA, "n_cards": len(cards),
            "n_complete": sum(r["complete"] for r in results),
            "cards": results, "ok": all(r["complete"] for r in results)}


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON manifest file, or '-' for stdin")
    ap.add_argument("--require-field", action="append", default=[],
                    help="extra required field: comma-separated aliases, e.g. 'version,release'")
    ap.add_argument("--json", action="store_true")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8-sig")
        result = audit(ingest(text), [tuple(x.split(",")) for x in args.require_field])
    except (InputError, OSError) as e:
        print(f"cite_audit_cli: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"{result['n_complete']}/{result['n_cards']} cards complete")
        for r in result["cards"]:
            if not r["complete"]:
                print(f"  {r['card']}: missing {', '.join(r['missing'])}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
