#!/usr/bin/env python3
"""Eval methodology index: citation + reproducibility cards -> portfolio Markdown.

Input JSON: a list of entries, or ``{"entries"|"citations"|"cards"|"projects"|
"items": [...]}``. Each entry needs a ``title`` (alias ``name``); optional
fields are resolved through aliases (see ``_FIELDS``) and only rendered when
present. Entries are deduplicated by slug (``slug``/``id``/title slug),
sorted by year descending (missing year last, then title), and rendered as:
an index table, then one ``##`` section per entry with a plain-text citation
and a reproducibility checklist (seed, dataset hash, scoring version).
``--strict`` additionally requires license and metric. ``--json`` prints a
summary instead. Exit 0 all titled (and strict-complete), 1 gaps, 2 bad input.
Stdlib only.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/citation-index/v1"
_LIST_KEYS = ("entries", "citations", "cards", "projects", "items")
_YEAR_RE = re.compile(r"(?:19|20)\d{2}")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")
# field -> (aliases, nested key for dict values)
_FIELDS = {
    "authors": (("authors", "author"), None),
    "url": (("url", "link"), None),
    "dataset": (("dataset", "dataset_name", "dataset_id", "source"), "name"),
    "license": (("license", "licence"), None),
    "metric": (("metric", "evaluation_metric", "metrics"), None),
    "model": (("model", "model_id", "model_name"), None),
    "seed": (("seed", "random_seed", "rng_seed"), None),
    "dataset_hash": (("dataset_hash", "dataset_sha256", "data_hash", "sha256"), "hash"),
    "scoring_version": (("scoring_version", "scorer_version", "score_version", "version"), "version"),
}
_REPRO_FIELDS = ("seed", "dataset_hash", "scoring_version")
_STRICT_FIELDS = _REPRO_FIELDS + ("license", "metric")


class InputError(ValueError):
    pass


def _first(entry, aliases):
    for key in aliases:
        if entry.get(key) not in (None, ""):
            return entry[key]
    return None


def _get(entry, field):
    aliases, nested = _FIELDS[field]
    value = _first(entry, aliases)
    if isinstance(value, dict) and nested:
        value = value.get(nested)
    if value is None and nested:
        for container in ("dataset", "scoring", "scorer"):
            if isinstance(entry.get(container), dict) and entry[container].get(nested) not in (None, ""):
                return entry[container][nested]
    return value


def _slug(text):
    return _NON_ALNUM.sub("-", str(text).lower()).strip("-") or "entry"


def _year(entry):
    raw = _first(entry, ("year", "published", "date", "benchmark_date"))
    if isinstance(raw, int) and not isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        match = _YEAR_RE.search(raw)
        if match:
            return int(match.group())
    return None


def _authors(entry):
    raw = _get(entry, "authors")
    if isinstance(raw, list):
        return [str(a).strip() for a in raw if str(a).strip()]
    if isinstance(raw, str) and raw.strip():
        return [part.strip() for part in raw.split(";") if part.strip()] or [raw.strip()]
    return []


def _is_hex(value, min_len=16):
    return isinstance(value, str) and len(value) >= min_len \
        and all(c in "0123456789abcdefABCDEF" for c in value)


def normalize(entry, index):
    if not isinstance(entry, dict):
        raise InputError(f"entry {index}: object required")
    title = _first(entry, ("title", "name"))
    if not isinstance(title, str) or not title.strip():
        raise InputError(f"entry {index}: non-empty title required")
    card = {"title": title.strip(),
            "slug": _slug(_first(entry, ("slug", "id")) or title),
            "year": _year(entry), "authors": _authors(entry)}
    for field in _FIELDS:
        if field == "authors":
            continue
        value = _get(entry, field)
        if value not in (None, ""):
            card[field] = value
    if "seed" in card and (not isinstance(card["seed"], int) or isinstance(card["seed"], bool)):
        del card["seed"]
    if "dataset_hash" in card and not _is_hex(card["dataset_hash"]):
        del card["dataset_hash"]
    card["repro_complete"] = all(f in card for f in _REPRO_FIELDS)
    card["missing"] = [f for f in _STRICT_FIELDS if f not in card]
    return card


def extract_entries(data):
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        rows = next((data[k] for k in _LIST_KEYS if isinstance(data.get(k), list)), None)
        if rows is None:
            raise InputError("input must be a list or an object with entries/citations/cards/projects/items")
    else:
        raise InputError("input must be a JSON list or object")
    if not rows:
        raise InputError("no entries")
    return rows


def build_index(data):
    """Normalized, deduplicated, sorted cards plus summary counts."""
    seen, cards = set(), []
    for i, entry in enumerate(extract_entries(data), 1):
        card = normalize(entry, i)
        if card["slug"] in seen:
            continue
        seen.add(card["slug"])
        cards.append(card)
    cards.sort(key=lambda c: (c["year"] is None, -(c["year"] or 0), c["title"].lower()))
    return {"schema": SCHEMA, "cards": cards, "n": len(cards),
            "repro_complete": sum(1 for c in cards if c["repro_complete"]),
            "duplicates_dropped": len(extract_entries(data)) - len(cards)}


def _md_cell(value):
    return "—" if value in (None, "") else str(value).replace("|", "\\|").replace("\n", " ")


def _citation(card):
    who = ", ".join(card["authors"]) if card["authors"] else "Unknown authors"
    year = f" ({card['year']})" if card["year"] else ""
    cite = f"{who}{year}. {card['title']}."
    if card.get("url"):
        cite += f" {card['url']}"
    return cite


def render_markdown(index, title="Eval Methodology Index"):
    cards = index["cards"]
    rows = []
    for card in cards:
        rows.append(
            f"| [{_md_cell(card['title'])}](#{_md_cell(card['slug'])}) | "
            f"{_md_cell(card['year'])} | {_md_cell(card.get('dataset'))} | "
            f"{_md_cell(card.get('license'))} | "
            f"{'complete' if card['repro_complete'] else 'partial'} |")
    lines = [f"# {title}", "",
             f"{index['n']} benchmark citation card(s); "
             f"{index['repro_complete']} reproducibility-complete"
             + (f"; {index['duplicates_dropped']} duplicate(s) dropped." if index["duplicates_dropped"] else "."),
             "", "| Title | Year | Dataset | License | Reproducibility |",
             "|---|---|---|---|---|", *rows, ""]
    for card in cards:
        lines += [f"## {card['title']}", "", f"- **Citation:** {_citation(card)}"]
        for field, label in (("authors", "Authors"), ("url", "URL"), ("dataset", "Dataset"),
                             ("license", "License"), ("metric", "Metric"), ("model", "Model")):
            if field == "authors":
                if card["authors"]:
                    lines.append(f"- **Authors:** {', '.join(card['authors'])}")
            elif card.get(field):
                lines.append(f"- **{label}:** {card[field]}")
        lines += ["", "- **Reproducibility:**"]
        for field, label in (("seed", "Seed"), ("dataset_hash", "Dataset hash"),
                             ("scoring_version", "Scoring version")):
            lines.append(f"  - [{'x' if field in card else ' '}] {label}"
                         + (f": `{card[field]}`" if field in card else ""))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON entries file, or - for stdin")
    ap.add_argument("--title", default="Eval Methodology Index")
    ap.add_argument("--strict", action="store_true",
                    help="exit 1 unless every card has seed, dataset hash, scoring version, license, and metric")
    ap.add_argument("--json", action="store_true", help="print summary JSON instead of Markdown")
    ap.add_argument("--out", help="write Markdown to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        index = build_index(json.loads(text))
    except (InputError, OSError, json.JSONDecodeError) as exc:
        print(f"citation_index_md: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({k: index[k] for k in ("schema", "n", "repro_complete", "duplicates_dropped")}, indent=2))
    else:
        page = render_markdown(index, args.title)
        if args.out:
            Path(args.out).write_text(page, encoding="utf-8")
        else:
            print(page, end="")
    if args.strict:
        return 0 if all(not c["missing"] for c in index["cards"]) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
