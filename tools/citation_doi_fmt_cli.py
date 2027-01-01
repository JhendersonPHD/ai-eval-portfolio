#!/usr/bin/env python3
"""Citation entry format audit: JSON or BibTeX reference manifests.

Each entry needs a title, author(s), a 4-digit year, and a venue
(``venue``/``journal``/``booktitle``/``publisher``; ``--venue-optional``
relaxes it). Present ``doi`` values must match ``10.<registrant>/<suffix>``
(an ``https://doi.org/`` prefix is accepted); present ``url`` values must be
absolute http(s) URLs. JSON input: a list, or
``{references|citations|entries|bibliography: [...]}``. BibTeX input: parsed
``@type{key, field = value}`` entries. ``--json`` prints findings + summary.
Exit 0 clean, 1 findings, 2 bad input. Stdlib only.
"""
import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/citation-doi-fmt/v1"
_LIST_KEYS = ("references", "citations", "entries", "bibliography")
_VENUE_KEYS = ("venue", "journal", "booktitle", "publisher")
_DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
_YEAR_RE = re.compile(r"^(19|20)\d{2}$")
_ENTRY_RE = re.compile(r"@(\w+)\s*\{\s*([^,\s}]+)\s*,")
_FIELD_RE = re.compile(r"(\w+)\s*=\s*(\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}|\"[^\"]*\"|[^\s,]+)", re.DOTALL)


class InputError(ValueError):
    pass


def _nonempty(value):
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple)):
        return any(isinstance(v, str) and v.strip() for v in value)
    return False


def _year_ok(value):
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return 1900 <= value <= 2100
    return isinstance(value, str) and bool(_YEAR_RE.match(value.strip()))


def _doi_ok(value):
    if not isinstance(value, str):
        return False
    doi = value.strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if doi.lower().startswith(prefix):
            doi = doi[len(prefix):]
            break
    return bool(_DOI_RE.match(doi))


def _url_ok(value):
    if not isinstance(value, str):
        return False
    parts = urlsplit(value.strip())
    return parts.scheme in ("http", "https") and bool(parts.netloc)


def _check(entry, where, venue_required):
    findings = []
    if not _nonempty(entry.get("title")):
        findings.append({"entry": where, "kind": "missing-title", "detail": "title missing or empty"})
    if not _nonempty(entry.get("author", entry.get("authors"))):
        findings.append({"entry": where, "kind": "missing-author", "detail": "author missing or empty"})
    if "year" not in entry or entry.get("year") in (None, ""):
        findings.append({"entry": where, "kind": "missing-year", "detail": "year missing"})
    elif not _year_ok(entry["year"]):
        findings.append({"entry": where, "kind": "bad-year", "detail": f"year {entry['year']!r} not a 4-digit year"})
    if venue_required and not any(_nonempty(entry.get(k)) for k in _VENUE_KEYS):
        findings.append({"entry": where, "kind": "missing-venue",
                         "detail": "no venue/journal/booktitle/publisher"})
    if "doi" in entry and entry.get("doi") not in (None, "") and not _doi_ok(entry["doi"]):
        findings.append({"entry": where, "kind": "bad-doi", "detail": f"doi {entry['doi']!r} malformed"})
    if "url" in entry and entry.get("url") not in (None, "") and not _url_ok(entry["url"]):
        findings.append({"entry": where, "kind": "bad-url", "detail": f"url {entry['url']!r} not absolute http(s)"})
    return findings


def _json_entries(text):
    data = json.loads(text)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        entries = next((data[k] for k in _LIST_KEYS if isinstance(data.get(k), list)), None)
        if entries is not None:
            return entries
    raise InputError("JSON must be a list or an object with references/citations/entries/bibliography")


def _bibtex_entries(text):
    entries = []
    for match in _ENTRY_RE.finditer(text):
        if match.group(1).lower() in ("comment", "string", "preamble"):
            continue
        start = match.end()
        depth, i = 1, start
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        body = text[start:i - 1] if depth == 0 else text[start:]
        fields = {}
        for field in _FIELD_RE.finditer(body):
            value = field.group(2).strip()
            if value.startswith("{") and value.endswith("}"):
                value = value[1:-1]
            elif value.startswith('"') and value.endswith('"'):
                value = value[1:-1]
            fields[field.group(1).lower()] = value.strip()
        entries.append((match.group(2), fields))
    return entries


def audit_text(text, source="<input>", venue_required=True):
    """Return (findings, summary) for a JSON or BibTeX manifest."""
    if source.endswith(".bib") or (not source.endswith(".json") and not text.lstrip().startswith(("[", "{"))):
        parsed = _bibtex_entries(text)
        if not parsed:
            raise InputError("no BibTeX entries found")
        findings = []
        for key, fields in parsed:
            findings.extend(_check(fields, key, venue_required))
        total = len(parsed)
    else:
        entries = _json_entries(text)
        if not entries:
            raise InputError("no entries")
        findings = []
        for i, entry in enumerate(entries, 1):
            if not isinstance(entry, dict):
                raise InputError(f"entry {i}: object required")
            findings.extend(_check(entry, entry.get("key") or entry.get("id") or f"entry {i}", venue_required))
        total = len(entries)
    summary = {"schema": SCHEMA, "entries": total, "findings": len(findings), "clean": not findings}
    return findings, summary


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="references JSON or BibTeX file, or - for stdin")
    ap.add_argument("--venue-optional", action="store_true", help="do not require a venue")
    ap.add_argument("--json", action="store_true", help="print findings + summary as JSON")
    ap.add_argument("--out", help="write output to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        findings, summary = audit_text(text, source=args.input, venue_required=not args.venue_optional)
    except (InputError, OSError, json.JSONDecodeError) as exc:
        print(f"citation_doi_fmt: {exc}", file=sys.stderr)
        return 2
    if args.json:
        payload = json.dumps({"findings": findings, **summary}, indent=2) + "\n"
    else:
        lines = [f"{f['entry']}: [{f['kind']}] {f['detail']}" for f in findings]
        lines.append(f"{summary['findings']} findings over {summary['entries']} entries")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
