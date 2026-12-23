#!/usr/bin/env python3
"""check_feed_validity.py — RSS/Atom feed validity auditor (XML -> MD).

The portfolio ships feeds; readers key on identifiers, dates and enclosures,
and a malformed one silently drops entries. This tool audits synthetic (or
real) Atom/RSS feed documents against six house laws and renders a Markdown
report plus a JSON envelope.

Schema: ``l3-portfolio/feed-validity-audit/v1``.

FINDINGS (rc 2):
  F1_entry_without_identifier
      An Atom entry has no ``<id>`` (or it is blank), or an RSS item has no
      ``<guid>`` (or blank). Atom has NO ``<guid>`` element — its identifier
      element is ``<id>``; a stray ``<guid>`` inside an Atom entry is IGNORED
      (documented approximation).
  F2_duplicate_identifier
      Two entries in the SAME file share one identifier (trimmed,
      CASE-SENSITIVE). ONE finding per duplicated value, attributed to the
      first occurrence; the detail lists every label. Per-file independence:
      the same value in two different files is NOT a finding (two feeds may
      legitimately reuse a guid).
  F3_bad_date
      Format law per feed type: Atom ``published``/``updated`` MUST be ISO8601
      (RFC3339) WITH a UTC offset (``Z`` or ``±HH:MM``); a naive date-time or
      an RFC822 date inside Atom is a finding. RSS ``pubDate`` MUST be RFC822
      (``email.utils`` grammar); an ISO8601 or garbage pubDate is a finding.
      Absent date elements are not judged (both optional per spec).
  F4_non_https_enclosure
      An enclosure (RSS ``<enclosure>`` or Atom ``<link rel="enclosure">``)
      whose url/href does not start with ``https://`` — http, ftp, relative
      or missing all fail. Multiple enclosures per entry are judged
      independently; one bad enclosure is one finding.

ADVISORIES (never move rc):
  A1_enclosure_incomplete
      An enclosure present but missing its ``type`` or ``length`` attribute
      (or blank). Readers cope; the spec asks for both.
  A2_feed_without_entries
      A feed document with zero entries — legal, but a reader shows nothing.

STRUCTURAL (rc 1, fail-closed): unreadable file, unparseable XML, or a root
that is neither an Atom ``feed`` (namespace ``http://www.w3.org/2005/Atom``)
nor ``rss``. One bad document fails the WHOLE run (documented divergence from
build_atom_reader_html.py, whose rc family renders structural errors as rc-2
findings; this tool keeps the W204/W206/W207 family 0/2/1).

MEASUREMENT LAWS:
  * Entry labels: the identifier text, else the entry/item ``title`` text,
    else ``entry[i]``/``item[i]`` — i is 1-BASED in human text, while the
    JSON ``index`` field is 0-BASED. Both pinned.
  * Identifier comparison: ``str.strip()`` only; case-sensitive; no
    normalization of URN/UUID forms.
  * ISO8601 check: ``Z``/``z`` suffix swapped to ``+00:00``, then
    ``datetime.fromisoformat``; ``tzinfo is None`` (naive) is a finding
    (RFC3339 requires an offset).
  * RFC822 check: ``email.utils.parsedate_to_datetime``; ValueError/TypeError
    is a finding. Two-digit years and ``-0000`` follow the stdlib grammar.
  * Findings are emitted in DOCUMENT order per file; F2 after the per-entry
    scan (grouped, first-occurrence order).
  * NO clock, NO hostname, NO randomness: identical input bytes -> identical
    output bytes (pinned with cmp).

DIVERGENCE: build_atom_reader_html.py validates Atom RENDERABILITY (lengths,
structure, zero-CDN output) and pins entry ``id`` uniqueness for cards;
build_atom_entries.py GENERATES entry XML from JSON. Neither audits guid
uniqueness as a ledger law, RFC822 vs ISO8601 FORMAT law per feed type, or
HTTPS enclosures across BOTH Atom and RSS. Disjoint judgment, new tool.

CLI (mirrors check_css_custom_properties.py / check_table_unit_alignment.py):
    FILE...            feed documents to audit
    --root DIR         audit every *.xml directly under DIR (repeatable,
                       sorted, NON-recursive)
    --json             print the machine envelope
    --md               force the Markdown report even with --quiet
    --out PATH         write the Markdown report (atomic); with --json also
                       write <stem>.json
    --quiet            suppress the Markdown report
    --title TEXT       override the report title

Exit codes: 0 clean / 2 findings / 1 usage-IO-structural error.
Stdlib only: argparse, datetime, email.utils, json, os, sys,
xml.etree.ElementTree. No network, no clock.
"""
from __future__ import annotations

import argparse
import datetime
import email.utils
import json
import os
import sys
import xml.etree.ElementTree as ET

TOOL_NAME = "tools/check_feed_validity.py"
SCHEMA = "l3-portfolio/feed-validity-audit/v1"
ATOM_NS = "{http://www.w3.org/2005/Atom}"

F1 = "F1_entry_without_identifier"
F2 = "F2_duplicate_identifier"
F3 = "F3_bad_date"
F4 = "F4_non_https_enclosure"
A1 = "A1_enclosure_incomplete"
A2 = "A2_feed_without_entries"


class FeedError(ValueError):
    """Structural failure: unparseable XML or unknown root (rc 1)."""


def _entry_label(identifier: str, title: str, kind: str, one_based_index: int) -> str:
    if identifier.strip():
        return identifier.strip()
    if title.strip():
        return title.strip()
    return "%s[%d]" % (kind, one_based_index)


def _check_iso8601(text: str):
    """(ok, note) for an Atom date element: RFC3339 WITH UTC offset."""
    t = text.strip()
    if not t:
        return False, "blank"
    s = t
    if s[-1] in ("Z", "z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.datetime.fromisoformat(s)
    except ValueError:
        return False, "not ISO8601"
    if dt.tzinfo is None:
        return False, "naive date-time (no UTC offset)"
    return True, ""


def _check_rfc822(text: str):
    """(ok, note) for an RSS pubDate: email.utils grammar."""
    t = text.strip()
    if not t:
        return False, "blank"
    try:
        email.utils.parsedate_to_datetime(t)
    except (TypeError, ValueError):
        return False, "not RFC822"
    return True, ""


def _parse(text: str):
    """Return (feed_kind, entries_elements). Raises FeedError (rc 1)."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise FeedError("unparseable XML: %s" % exc) from exc
    local = root.tag.split("}", 1)[-1]
    if local == "feed" and root.tag.startswith("{"):
        return "atom", root.findall(ATOM_NS + "entry")
    if local == "rss":
        channel = root.find("channel")
        if channel is None:
            return "rss", []
        return "rss", channel.findall("item")
    raise FeedError("root is <%s>, not an Atom feed or RSS 2.0" % root.tag)


def _enclosures(entry_el, atom: bool):
    out = []
    if atom:
        for link in entry_el.findall(ATOM_NS + "link"):
            if link.get("rel") == "enclosure":
                out.append({
                    "url": link.get("href") or "",
                    "type": link.get("type"),
                    "length": link.get("length"),
                })
    else:
        for enc in entry_el.findall("enclosure"):
            out.append({
                "url": enc.get("url") or "",
                "type": enc.get("type"),
                "length": enc.get("length"),
            })
    return out


def audit_file(path: str, findings: list, advisories: list, entries_out: list) -> dict:
    """Audit one feed document; append findings/advisories/entry records."""
    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read()
    kind, entry_els = _parse(text)
    atom = kind == "atom"
    kind_tag = "entry" if atom else "item"
    id_tag = ATOM_NS + "id" if atom else "guid"
    date_specs = (
        [("published", ATOM_NS + "published", "iso"),
         ("updated", ATOM_NS + "updated", "iso")]
        if atom else
        [("pubDate", "pubDate", "rfc822")]
    )

    seen: dict = {}  # identifier -> first occurrence (index, label)
    file_entries = []
    for i, el in enumerate(entry_els):
        identifier = (el.findtext(id_tag) or "").strip()
        title = (el.findtext(ATOM_NS + "title" if atom else "title") or "").strip()
        label = _entry_label(identifier, title, kind_tag, i + 1)

        date_recs = []
        for name, tag, law in date_specs:
            raw = el.findtext(tag)
            if raw is None:
                continue
            ok, note = _check_iso8601(raw) if law == "iso" else _check_rfc822(raw)
            date_recs.append({"element": name, "value": raw.strip(),
                              "law": law, "ok": ok, "note": note})
            if not ok:
                findings.append({
                    "law": F3, "file": path, "index": i, "entry_label": label,
                    "detail": "%s %r at %s:%d (%s)" % (name, raw.strip(),
                                                       os.path.basename(path),
                                                       i + 1, note),
                })

        enc_recs = []
        for enc in _enclosures(el, atom):
            url = enc["url"].strip()
            https = url.startswith("https://")
            type_missing = not (enc["type"] or "").strip()
            length_missing = not (enc["length"] or "").strip()
            enc_recs.append({"url": url, "https": https,
                             "type_missing": type_missing,
                             "length_missing": length_missing})
            if not https:
                findings.append({
                    "law": F4, "file": path, "index": i, "entry_label": label,
                    "detail": "enclosure url %r is not https at %s:%d" % (
                        url or "<missing>", os.path.basename(path), i + 1),
                })
            if type_missing or length_missing:
                advisories.append({
                    "law": A1, "file": path, "index": i, "entry_label": label,
                    "detail": "enclosure %r missing %s at %s:%d" % (
                        url or "<missing>",
                        " and ".join(filter(None, [
                            "type" if type_missing else "",
                            "length" if length_missing else ""])),
                        os.path.basename(path), i + 1),
                })

        if not identifier:
            findings.append({
                "law": F1, "file": path, "index": i, "entry_label": label,
                "detail": "%s without %s at %s:%d" % (
                    kind_tag, "id" if atom else "guid",
                    os.path.basename(path), i + 1),
            })
        elif identifier in seen:
            pass  # grouped below, after the per-entry scan
        else:
            seen[identifier] = (i, label)

        rec = {"file": path, "index": i, "label": label,
               "identifier": identifier, "dates": date_recs,
               "enclosures": enc_recs}
        file_entries.append(rec)
        entries_out.append(rec)

    # F2 grouped: one finding per duplicated value, first occurrence wins.
    dup_seen: set = set()
    for rec in file_entries:
        ident = rec["identifier"]
        if not ident or ident in dup_seen:
            continue
        group = [r for r in file_entries if r["identifier"] == ident]
        if len(group) > 1:
            dup_seen.add(ident)
            first = group[0]
            labels = ", ".join("%s (%s[%d])" % (r["label"], kind_tag, r["index"] + 1)
                               for r in group)
            findings.append({
                "law": F2, "file": first["file"], "index": first["index"],
                "entry_label": first["label"],
                "detail": "identifier %r repeated in %d entries: %s" % (
                    ident, len(group), labels),
            })

    if not file_entries:
        advisories.append({
            "law": A2, "file": path, "index": -1, "entry_label": "",
            "detail": "feed %s has zero entries" % os.path.basename(path),
        })

    return {"file": path, "kind": kind, "entries": len(file_entries),
            "findings": sum(1 for f in findings if f["file"] == path),
            "advisories": sum(1 for a in advisories if a["file"] == path)}


def audit(paths: list) -> dict:
    files, entries, findings, advisories = [], [], [], []
    for p in paths:
        files.append(audit_file(p, findings, advisories, entries))
    return {
        "schema": SCHEMA,
        "tool": TOOL_NAME,
        "files": files,
        "entries": entries,
        "findings": findings,
        "advisories": advisories,
        "counts": {
            "files": len(paths),
            "entries": len(entries),
            "findings": len(findings),
            "advisories": len(advisories),
        },
    }


def _entry_line(rec: dict) -> str:
    ident = rec["identifier"] or "\u2014"
    dates = "%d/%d ok" % (sum(1 for d in rec["dates"] if d["ok"]),
                          len(rec["dates"])) if rec["dates"] else "\u2014"
    encs = ("%d https" % sum(1 for e in rec["enclosures"] if e["https"])
            if rec["enclosures"] else "\u2014")
    return "| `%s` | %d | %s | %s | %s |" % (
        os.path.basename(rec["file"]), rec["index"] + 1, rec["label"],
        dates, encs)


def render_md(env: dict, title: str) -> str:
    c = env["counts"]
    lines = ["# %s" % title, ""]
    lines.append("Feed validity audit — schema `%s`, tool `%s`. No clock: "
                 "identical input bytes produce identical output." % (
                     env["schema"], env["tool"]))
    lines.append("")
    lines.append("## Counts")
    lines.append("")
    lines.append("| files | entries | findings | advisories |")
    lines.append("|---|---|---|---|")
    lines.append("| %d | %d | %d | %d |" % (c["files"], c["entries"],
                                            c["findings"], c["advisories"]))
    lines.append("")
    lines.append("## Entries")
    lines.append("")
    lines.append("| file | # | label | dates | enclosures |")
    lines.append("|---|---|---|---|---|")
    for rec in env["entries"]:
        lines.append(_entry_line(rec))
    lines.append("")
    lines.append("## Findings (%d)" % c["findings"])
    lines.append("")
    if env["findings"]:
        lines.append("| law | file | entry | detail |")
        lines.append("|---|---|---|---|")
        for f in env["findings"]:
            lines.append("| %s | `%s` | %s | %s |" % (
                f["law"], os.path.basename(f["file"]), f["entry_label"],
                f["detail"]))
    else:
        lines.append("None.")
    lines.append("")
    lines.append("## Advisories (%d)" % c["advisories"])
    lines.append("")
    if env["advisories"]:
        lines.append("| law | file | entry | detail |")
        lines.append("|---|---|---|---|")
        for a in env["advisories"]:
            lines.append("| %s | `%s` | %s | %s |" % (
                a["law"], os.path.basename(a["file"]), a["entry_label"],
                a["detail"]))
    else:
        lines.append("None.")
    lines.append("")
    return "\n".join(lines)


def _write_atomic(path: str, text: str) -> None:
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp = path + ".tmp-fva"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description="RSS/Atom feed validity auditor (XML -> MD).")
    ap.add_argument("files", nargs="*", help="feed documents to audit")
    ap.add_argument("--root", action="append", default=[],
                    help="directory whose *.xml files are audited "
                         "(repeatable, sorted, non-recursive)")
    ap.add_argument("--json", action="store_true",
                    help="print the machine envelope")
    ap.add_argument("--md", action="store_true",
                    help="force the Markdown report even with --quiet")
    ap.add_argument("--out", metavar="PATH",
                    help="write the Markdown report to PATH (atomic); with "
                         "--json also write <stem>.json")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the Markdown report")
    ap.add_argument("--title", metavar="TEXT", help="report title")
    args = ap.parse_args(argv)

    paths = list(args.files)
    for root in args.root:
        if not os.path.isdir(root):
            print("error: --root is not a directory: %s" % root, file=sys.stderr)
            return 1
        paths.extend(sorted(
            os.path.join(root, name) for name in os.listdir(root)
            if name.endswith(".xml")
            and os.path.isfile(os.path.join(root, name))))
    if not paths:
        print("error: no input files (pass FILE... or --root DIR)",
              file=sys.stderr)
        return 1
    for p in paths:
        if not os.path.isfile(p):
            print("error: not a file: %s" % p, file=sys.stderr)
            return 1

    try:
        env = audit(paths)
    except (OSError, FeedError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1

    title = args.title or (
        "Feed Validity Audit \u2014 %s" % os.path.basename(paths[0]))
    md = render_md(env, title)
    payload = json.dumps(env, indent=2)

    if args.json:
        print(payload)
    if not args.quiet or args.md:
        print(md, end="")
    if args.out:
        _write_atomic(args.out, md)
        if args.json:
            stem, _ext = os.path.splitext(args.out)
            _write_atomic(stem + ".json", payload + "\n")

    return 2 if env["counts"]["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
