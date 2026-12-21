#!/usr/bin/python3
"""build_atom_entries.py — JSON -> Atom entry XML block generator.

Synthetic release metadata manifest:

    {"entries": [{"id": str, "title": str, "updated": str,
                  "link"?: str, "category"?: str, "summary"?: str}]}

-> one deterministic XML block per entry using native RFC 4287
   ``<entry>`` semantics (escaped text + attributes, zero deps).

Laws:
- Schema law: top level must be an object with an ``entries`` list;
  absent or wrong type -> ``entries_missing`` violation + rc 1. Empty
  list -> rc 2 with a "No entries" notice on stderr (w315
  structural-vs-empty law).
- Entry laws: each entry must be an object (``entry_not_object``,
  skipped). Required fields ``id``, ``title``, ``updated`` must be
  non-empty strings (``id_missing``/``title_missing``/``updated_missing``
  skip the entry); ``id`` containing whitespace -> ``id_invalid`` + skip
  (IRI law); ``updated`` must match the RFC 3339 date/datetime form
  (``YYYY-MM-DD`` with optional ``T HH:MM:SS[.fff]`` + ``Z``/offset)
  else ``updated_invalid`` + skip; rendered verbatim, never reformatted.
- Optional-field degrade laws: ``link``/``category``/``summary`` present
  but not a non-empty string -> ``link_invalid``/``category_invalid``/
  ``summary_invalid`` violation and the element is DROPPED (entry still
  renders); absent -> nothing emitted.
- Element order law (RFC 4287 recommended order, pinned byte-stably):
  ``<id>``, ``<title>``, ``<updated>``, ``<link href=".." rel="alternate"/>``
  (self-closing), ``<category term=".."/>``, ``<summary>``; 2-space
  indent; ``<entry>``/``</entry>`` fences; blocks newline-separated;
  trailing newline.
- Escape law: ``html.escape(value, quote=False)`` for text content
  (``& < >``); ``html.escape(value, quote=True)`` for attribute values
  (``& < > "``).
- rc laws: 0 clean; 1 unreadable/bad-JSON/not-object/entries_missing;
  2 missing arg or no entries.
- ``--out`` writes the snippet to a file else stdout; ``--report``
  prints a stderr JSON payload {schema, n_entries, violations,
  xml_sha256} (schema ``l3-portfolio/atom-entries-xml/v1``, sort_keys).
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys

DATE_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}(?:[Tt ]\d{2}:\d{2}:\d{2}(?:\.\d+)?"
    r"(?:[Zz]|[+-]\d{2}:\d{2})?)?$")


def _esc_text(value) -> str:
    return html.escape(str(value), quote=False)


def _esc_attr(value) -> str:
    return html.escape(str(value), quote=True)


def compute(payload) -> tuple[list[dict], list[dict]]:
    """Return (entries in document order, violations sorted by (kind, detail))."""
    violations: list[dict] = []
    entries: list[dict] = []
    if not isinstance(payload, dict):
        return entries, [{"kind": "entries_missing", "detail": "top level not an object"}]
    raw_entries = payload.get("entries")
    if not isinstance(raw_entries, list):
        return entries, [{"kind": "entries_missing", "detail": "entries absent or not a list"}]
    for index, item in enumerate(raw_entries):
        if not isinstance(item, dict):
            violations.append({"kind": "entry_not_object", "detail": f"index {index}"})
            continue
        ident = item.get("id")
        title = item.get("title")
        updated = item.get("updated")
        if not isinstance(ident, str) or not ident.strip():
            violations.append({"kind": "id_missing", "detail": f"index {index}"})
            continue
        if re.search(r"\s", ident):
            violations.append({"kind": "id_invalid", "detail": f"index {index}"})
            continue
        if not isinstance(title, str) or not title.strip():
            violations.append({"kind": "title_missing", "detail": f"index {index}"})
            continue
        if not isinstance(updated, str):
            violations.append({"kind": "updated_missing", "detail": f"index {index}"})
            continue
        if not DATE_RE.match(updated):
            violations.append({"kind": "updated_invalid", "detail": f"index {index}"})
            continue
        entry = {"id": ident, "title": title, "updated": updated}
        link = item.get("link")
        if link is not None:
            if isinstance(link, str) and link.strip():
                entry["link"] = link
            else:
                violations.append({"kind": "link_invalid", "detail": f"index {index}"})
        category = item.get("category")
        if category is not None:
            if isinstance(category, str) and category.strip():
                entry["category"] = category
            else:
                violations.append({"kind": "category_invalid",
                                   "detail": f"index {index}"})
        summary = item.get("summary")
        if summary is not None:
            if isinstance(summary, str) and summary.strip():
                entry["summary"] = summary
            else:
                violations.append({"kind": "summary_invalid",
                                   "detail": f"index {index}"})
        entries.append(entry)
    violations.sort(key=lambda violation: (violation["kind"], violation["detail"]))
    return entries, violations


def render(entries: list[dict]) -> str:
    blocks: list[str] = []
    for entry in entries:
        lines = [
            "<entry>",
            f"  <id>{_esc_text(entry['id'])}</id>",
            f"  <title>{_esc_text(entry['title'])}</title>",
            f"  <updated>{_esc_text(entry['updated'])}</updated>",
        ]
        if "link" in entry:
            lines.append(
                f'  <link href="{_esc_attr(entry["link"])}" rel="alternate"/>')
        if "category" in entry:
            lines.append(f'  <category term="{_esc_attr(entry["category"])}"/>')
        if "summary" in entry:
            lines.append(f"  <summary>{_esc_text(entry['summary'])}</summary>")
        lines.append("</entry>")
        blocks.append("\n".join(lines))
    return "\n".join(blocks) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Atom entry XML block generator (JSON -> XML)")
    parser.add_argument("manifest", help="release metadata JSON manifest path")
    parser.add_argument("--out", default=None, help="write the snippet to FILE")
    parser.add_argument("--report", action="store_true",
                        help="print a stderr JSON payload")
    args = parser.parse_args(argv)

    try:
        with open(args.manifest, encoding="utf-8") as handle:
            payload = json.load(handle)
    except OSError as exc:
        print(f"error: cannot read {args.manifest}: {exc}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"error: bad JSON: {exc}", file=sys.stderr)
        return 1

    entries, violations = compute(payload)
    if not entries:
        kinds = {violation["kind"] for violation in violations}
        if "entries_missing" in kinds:
            return 1
        print("No entries", file=sys.stderr)
        return 2

    snippet = render(entries)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(snippet)
    else:
        sys.stdout.write(snippet)

    if args.report:
        report = {
            "schema": "l3-portfolio/atom-entries-xml/v1",
            "n_entries": len(entries),
            "violations": violations,
            "xml_sha256": hashlib.sha256(snippet.encode("utf-8")).hexdigest(),
        }
        print(json.dumps(report, sort_keys=True), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
