#!/usr/bin/env python3
"""Citation formatter: project metadata JSON -> deterministic BibTeX / CFF.

Pure Python, stdlib only. Accepts a JSON list, or an object with
``entries`` / ``projects`` / ``citations`` / ``items`` / ``cards``.
Each entry needs a title; authors may be a list of strings or
``{name}`` objects or a single string. Emits BibTeX (entry type from
``type``: article -> @article, conference/inproceedings -> @inproceedings,
else @misc) and/or CFF 1.2.0 YAML. Citation keys are deterministic:
explicit ``key``/``citation_key``, else first-author surname + year +
first title word, de-duplicated with a/b suffixes; entries are sorted
by key. BibTeX specials are escaped. --format bibtex|cff|both.
Exit 0 all titled, 1 some missing title, 2 bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path

_LIST_KEYS = ("entries", "projects", "citations", "items", "cards")
_TYPE_MAP = {"article": "article", "journal": "article",
             "conference": "inproceedings", "inproceedings": "inproceedings",
             "proceedings": "inproceedings", "software": "misc",
             "dataset": "misc", "misc": "misc", "report": "misc"}
_BIB_ESCAPES = {"\\": r"\textbackslash{}", "%": r"\%", "&": r"\&", "#": r"\#",
                "_": r"\_", "$": r"\$", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
                "^": r"\textasciicircum{}"}
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def _first(entry, keys):
    for key in keys:
        value = entry.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return value
    return None


def _authors(entry):
    raw = entry.get("authors") or entry.get("author")
    if isinstance(raw, str) and raw.strip():
        return [raw.strip()]
    if isinstance(raw, list):
        out = []
        for item in raw:
            if isinstance(item, str) and item.strip():
                out.append(item.strip())
            elif isinstance(item, dict):
                name = _first(item, ("name", "author", "full_name"))
                if name:
                    out.append(name)
        return out
    return []


def _slug(text):
    return _NON_ALNUM.sub("", text.lower())


def _surname(author):
    parts = author.strip().split()
    return parts[-1] if parts else "anon"


def _base_key(entry, authors):
    explicit = _first(entry, ("key", "citation_key"))
    if explicit:
        return _slug(explicit) or "entry"
    year = _first(entry, ("year", "date", "published"))
    year = re.search(r"\d{4}", str(year or "")) or ""
    surname = _slug(_surname(authors[0])) if authors else "anon"
    title = _first(entry, ("title",)) or ""
    word = _slug(next((w for w in re.split(r"\s+", title) if _slug(w)), ""))
    return f"{surname}{year.group() if year else ''}{word}" or "entry"


def assign_keys(entries):
    """Return {id(entry): key}, deterministic and unique, sorted by key."""
    used, keys = {}, {}
    for entry in entries:
        base = _base_key(entry, _authors(entry))
        key, suffix = base, ""
        while key in used:
            suffix = chr(ord("a") + len(suffix)) if not suffix else chr(ord(suffix) + 1)
            key = base + suffix
        used[key] = entry
        keys[id(entry)] = key
    return keys


def _bib_escape(text):
    return "".join(_BIB_ESCAPES.get(ch, ch) for ch in text)


def _bib_author(author):
    if "," in author:
        return author.strip()
    parts = author.strip().rsplit(None, 1)
    return f"{parts[-1]}, {' '.join(parts[:-1])}" if len(parts) == 2 else author.strip()


def to_bibtex(entry, key):
    entry_type = _TYPE_MAP.get(str(_first(entry, ("type",)) or "misc").lower(), "misc")
    fields = []
    title = _first(entry, ("title",))
    if title:
        fields.append(("title", _bib_escape(title)))
    authors = _authors(entry)
    if authors:
        fields.append(("author", " and ".join(_bib_escape(_bib_author(a)) for a in authors)))
    year = _first(entry, ("year", "date", "published"))
    year_match = re.search(r"\d{4}", str(year or ""))
    if year_match:
        fields.append(("year", year_match.group()))
    for key_name, source in (("url", ("url", "href")), ("doi", ("doi",)),
                             ("publisher", ("publisher", "institution", "organization")),
                             ("version", ("version",))):
        value = _first(entry, source)
        if value:
            fields.append((key_name, _bib_escape(value)))
    if entry_type == "misc":
        how = _first(entry, ("howpublished", "note"))
        if how:
            fields.append(("howpublished", _bib_escape(how)))
    lines = [f"@{entry_type}{{{key},"]
    for name, value in fields:
        lines.append(f"  {name} = {{{value}}},")
    lines.append("}")
    return "\n".join(lines)


def _split_name(name):
    if "," in name:
        family, _, given = name.partition(",")
        return family.strip(), given.strip()
    parts = name.strip().rsplit(None, 1)
    return (parts[-1], " ".join(parts[:-1])) if len(parts) == 2 else (name.strip(), "")


def _yaml_scalar(value):
    text = str(value)
    if any(ch in text for ch in ":{}[],#&*!|>'\"%@`") or text != text.strip() or text.lower() in ("true", "false", "null", "yes", "no"):
        return json.dumps(text)
    return text


def to_cff(entry):
    lines = ["cff-version: 1.2.0",
             "message: \"If you use this software, please cite it as below.\""]
    authors = _authors(entry)
    if authors:
        lines.append("authors:")
        for author in authors:
            family, given = _split_name(author)
            lines.append(f"  - family-names: {_yaml_scalar(family)}")
            if given:
                lines.append(f"    given-names: {_yaml_scalar(given)}")
    title = _first(entry, ("title",))
    if title:
        lines.append(f"title: {_yaml_scalar(title)}")
    for key_name, source in (("version", ("version",)), ("doi", ("doi",)),
                             ("url", ("url", "href")), ("license", ("license", "license_id"))):
        value = _first(entry, source)
        if value:
            lines.append(f"{key_name}: {_yaml_scalar(value)}")
    year = _first(entry, ("year", "date", "published"))
    year_match = re.search(r"\d{4}-\d{2}-\d{2}|\d{4}", str(year or ""))
    if year_match:
        lines.append(f"date-released: {_yaml_scalar(year_match.group())}")
    return "\n".join(lines) + "\n"


def extract_entries(data):
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        for key in _LIST_KEYS:
            if isinstance(data.get(key), list):
                rows = data[key]
                break
        else:
            return None, "expected a JSON list or an object with entries/projects/citations/items/cards"
    else:
        return None, "expected a JSON list or object"
    if not rows:
        return None, "no entries"
    if not all(isinstance(r, dict) for r in rows):
        return None, "every entry must be a JSON object"
    return rows, None


def format_entries(entries, fmt="both"):
    keys = assign_keys(entries)
    ordered = sorted(entries, key=lambda e: keys[id(e)])
    bibtex = "\n\n".join(to_bibtex(e, keys[id(e)]) for e in ordered)
    cff = "".join(to_cff(e) for e in ordered)
    return {"bibtex": bibtex + "\n" if bibtex else "", "cff": cff,
            "keys": sorted(keys.values()),
            "missing_title": [keys[id(e)] for e in ordered if not _first(e, ("title",))]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="project metadata JSON file")
    ap.add_argument("--format", choices=("bibtex", "cff", "both"), default="both")
    ap.add_argument("--out", help="write output here (bibtex for bibtex, cff for cff, both -> <out>.bib + <out>.cff)")
    args = ap.parse_args(argv)
    try:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    entries, error = extract_entries(data)
    if error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    result = format_entries(entries, args.format)
    if args.out:
        if args.format in ("bibtex", "both"):
            Path(args.out + ("" if args.format == "bibtex" else ".bib")).write_text(result["bibtex"], encoding="utf-8")
        if args.format in ("cff", "both"):
            Path(args.out + ("" if args.format == "cff" else ".cff")).write_text(result["cff"], encoding="utf-8")
    else:
        if args.format in ("bibtex", "both"):
            sys.stdout.write(result["bibtex"])
        if args.format in ("cff", "both"):
            if args.format == "both":
                sys.stdout.write("\n# CFF\n")
            sys.stdout.write(result["cff"])
    return 1 if result["missing_title"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
