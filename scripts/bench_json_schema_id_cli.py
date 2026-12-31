#!/usr/bin/env python3
"""bench_json_schema_id_cli.py — benchmark result JSON *schema-identity* contract.

Wave 493 (mm4_ci_portfolio). Read-only, stdlib only, no clock, no network.

WHY THIS EXISTS
---------------
The lane already validates benchmark JSON eleven ways: ``check_benchmark_schema``
(W176) checks units / confidence intervals / non-negative timings,
``validate_eval_runs`` (W283) checks ids, bounds and rate ranges,
``check_json_precision`` (W299) checks NaN/Infinity tokens and precision,
``check_jsonl_records`` (W296) checks NDJSON records, ``eval_fixture_schema_summary_cli``
(W262) infers field presence. Every one of them is a statement about the
*contents* of a document. None of them asks what the document says it IS.

A benchmark artifact carries an identity claim in one of two spellings —
``"schema": "l3-portfolio/<slug>/v1"`` (100 live files) or
``"schema_version": "<slug>/1"`` (8 live files). That claim is what a Deep Dive
page, an explainer overlay or a downstream reader keys off. Nobody checks it,
so today the corpus contains: markers that do not parse under any grammar,
one marker claimed by three different run directories, a ``schema_version``
that is an integer instead of a string, and two ``results.json`` files that are
prose rather than JSON at all.

THE LAWS
--------
ERROR (rc 1):
  S1 ``marker_grammar``    — the declared marker is a string but does not match
                             ``<ns>/<slug>/v<major>`` (lowercase ns/slug, major
                             a positive integer). ``mm2.mobile_390_playwright/1``
                             has no ``v`` segment and fails.
  S2 ``marker_split_brain`` — the document declares BOTH ``schema`` and
                             ``schema_version``. Two identities for one file:
                             a reader keying off either one sees a different
                             answer than a reader keying off the other.
  S3 ``marker_collision``  — one marker string is claimed by more than one run
                             directory (cross-file law; ``--runs-dir`` only).
  S4 ``marker_type``       — the marker key is present but its value is not a
                             non-empty string (int ``1``, ``null``, ``""``).
  S5 ``both_result_names``  — one run directory holds BOTH ``results.json`` and
                             ``result.json``. The RESULT_NAMES law is a fallback
                             chain, so which file a reader picks is undefined and
                             the run has two possibly-different answers.
  D1 ``unparseable``       — the file is not JSON at all.
  D2 ``duplicate_member``  — an object repeats a member name. RFC 8259 section 4
                             says names "SHOULD be unique"; Python keeps the
                             LAST, most other parsers keep the FIRST or error,
                             so the artifact is not interoperable and the value
                             a reader sees is parser-dependent.
  D3 ``lone_surrogate``    — an unpaired ``\\uD800``-``\\uDFFF`` escape. RFC 8259
                             section 8.2 lets a parser accept it; the resulting
                             str cannot be encoded back to UTF-8, so the file is
                             not round-trippable.

ADVISORY (rc-neutral unless ``--strict-advisories``):
  A3 ``marker_grammar_split`` — the corpus declares markers under more than one
                             grammar (namespaced ``<ns>/<slug>/v1`` under
                             ``schema``, bare ``<slug>/1`` under
                             ``schema_version``). Each is legal on its own; a
                             consumer that does not know which to expect must
                             branch, so the split is surfaced, not failed.
  A1 ``marker_absent``     — neither marker key is present, so the document
                             makes no identity claim at all.
  A2 ``marker_unbacked``   — with ``--source-root``, the marker string appears
                             in no ``.py`` file under that root: nothing
                             produces or consumes the schema it claims.

Deliberately NOT re-implemented: NaN/Infinity tokens and float precision belong
to ``check_json_precision`` (W299). This CLI is byte-level for those two only
where the incumbent cannot see them (duplicate members, lone surrogates).

EXIT CODES
----------
0 clean (advisories allowed) · 1 any ERROR (or any advisory under
``--strict-advisories``) · 2 InputLaw (no input, root not a directory, zero
files, unreadable file, ``--max-examples < 1``, output path inside a scanned
root).

Input law: ``--file`` is repeatable and STRICT (a bad file is an ERROR, not a
skip). ``--runs-dir`` auto-scans ``DIR/*/results.json`` then
``DIR/*/result.json`` — the W261 RESULT_NAMES law — and a run directory holding
both names is itself an S3-class ambiguity, reported as ``both_result_names``.
Explicit ``--file`` wins over the broad scan.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA_ID = "l3-portfolio/bench-json-schema-id/v1"
RESULT_NAMES: Tuple[str, ...] = ("results.json", "result.json")
MARKER_KEYS: Tuple[str, ...] = ("schema", "schema_version")

# ``schema`` claims a namespaced identity ``<ns>/<slug>/v<major>``; the live
# ``schema_version`` spelling is ``<slug>/<major>`` (no ``v``, no namespace).
# Each key accepts its own grammar, so both spellings are legal — but never
# mixed inside one document (S2).
MARKER_RE = re.compile(
    r"^(?P<ns>[a-z0-9][a-z0-9._-]*)/(?P<slug>[a-z0-9][a-z0-9._-]*)/v(?P<major>[1-9][0-9]*)$"
)
VERSION_RE = re.compile(
    r"^(?:[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*/[1-9][0-9]*$"
)
GRAMMAR_OF = {"schema": ("namespaced <ns>/<slug>/v<major>", MARKER_RE),
              "schema_version": ("bare <slug>/<major>", VERSION_RE)}
ESCAPE_RE = re.compile(r"\\u([0-9a-fA-F]{4})")

LAWS: Dict[str, str] = {
    "S1": "marker_grammar",
    "S2": "marker_split_brain",
    "S3": "marker_collision",
    "S4": "marker_type",
    "D1": "unparseable",
    "D2": "duplicate_member",
    "D3": "lone_surrogate",
    "S5": "both_result_names",
    "A3": "marker_grammar_split",
    "A1": "marker_absent",
    "A2": "marker_unbacked",
}
ERROR_LAWS = ("S1", "S2", "S3", "S4", "S5", "D1", "D2", "D3")
ADVISORY_LAWS = ("A1", "A2", "A3")


class InputLaw(Exception):
    """Unusable invocation or corpus (maps to rc 2)."""


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _skip_string(text: str, i: int) -> int:
    """Return the index just past the JSON string literal starting at ``i``."""
    i += 1
    n = len(text)
    while i < n:
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == '"':
            return i + 1
        i += 1
    return n


def _scan_string(text: str, pos: int) -> Tuple[str, int]:
    """Return (decoded key, index just past it) for the JSON string at ``pos``."""
    if pos >= len(text) or text[pos] != '"':
        raise ValueError("expected a JSON string at offset %d" % pos)
    end = _skip_string(text, pos)
    return json.loads(text[pos:end]), end


def unpaired_surrogates(text: str) -> List[Tuple[int, str]]:
    """Return (offset, codepoint) for every ``\\uXXXX`` escape that is not part
    of a high+low surrogate pair.

    Only *real* escapes count: the scan walks JSON string literals and steps over
    every two-character escape sequence, so a doubled backslash followed by
    literal ``ud83e`` text is not mistaken for an escape. Escapes are consumed in
    source order, which is the order the JSON grammar presents them in.
    """
    seq: List[Tuple[int, int]] = []
    n = len(text)
    i = 0
    while i < n:
        if text[i] != '"':
            i += 1
            continue
        end = _skip_string(text, i)
        j = i + 1
        while j < end - 1:
            if text[j] != "\\":
                j += 1
                continue
            if j + 1 < end and text[j + 1] == "u" and j + 6 <= end - 1:
                try:
                    seq.append((j, int(text[j + 2:j + 6], 16)))
                except ValueError:
                    pass
                j += 6
                continue
            j += 2
        i = end

    out: List[Tuple[int, str]] = []
    k = 0
    while k < len(seq):
        pos, cp = seq[k]
        if 0xD800 <= cp <= 0xDBFF:
            if k + 1 < len(seq) and 0xDC00 <= seq[k + 1][1] <= 0xDFFF:
                k += 2
                continue
            out.append((pos, "U+%04X" % cp))
            k += 1
        elif 0xDC00 <= cp <= 0xDFFF:
            out.append((pos, "U+%04X" % cp))
            k += 1
        else:
            k += 1
    return out


def parse_strict(text: str) -> Tuple[Optional[Any], List[Tuple[str, int, int, str]], Optional[str]]:
    """Parse ``text`` rejecting RFC-8259-invalid constants, and return
    (document, duplicate members, error). Duplicate members are reported only
    when the document parses: a document that does not parse is D1 and nothing
    else is claimed about it."""
    def const(token: str) -> Any:
        raise ValueError("non-RFC-8259 token %s" % token)

    try:
        doc = json.loads(text, parse_constant=const)
    except ValueError as exc:
        return None, [], str(exc)
    return doc, duplicate_members(text), None


def duplicate_members(text: str) -> List[Tuple[str, int, int, str]]:
    """Walk the text once and emit ONE row per duplicated member name: its dotted
    path, the line of the last occurrence, and the occurrence count."""
    out: List[Tuple[str, int, int, str]] = []
    decoder = json.JSONDecoder()
    n = len(text)

    def walk(pos: int, path: str) -> int:
        while pos < n and text[pos] in " \t\r\n":
            pos += 1
        if pos >= n:
            return pos
        ch = text[pos]
        if ch == "{":
            order: List[str] = []
            lines: Dict[str, List[int]] = {}
            pos += 1
            while True:
                while pos < n and text[pos] in " \t\r\n,":
                    pos += 1
                if pos < n and text[pos] == "}":
                    pos += 1
                    break
                key, pos = _scan_string(text, pos)
                while pos < n and text[pos] in " \t\r\n":
                    pos += 1
                pos += 1  # ':'
                if key not in lines:
                    order.append(key)
                    lines[key] = []
                lines[key].append(line_of(text, pos))
                pos = walk(pos, path + "." + key)
            for key in order:
                if len(lines[key]) > 1:
                    out.append((path + "." + key, lines[key][-1],
                                len(lines[key]), key))
            return pos
        if ch == "[":
            pos += 1
            i = 0
            while True:
                while pos < n and text[pos] in " \t\r\n,":
                    pos += 1
                if pos < n and text[pos] == "]":
                    return pos + 1
                pos = walk(pos, "%s[%d]" % (path, i))
                i += 1
        _, pos = decoder.raw_decode(text, pos)
        return pos

    try:
        walk(0, "$")
    except (ValueError, IndexError):
        pass
    return out


def scan_text(text: str, rel: str) -> Dict[str, Any]:
    """Findings for one document. ``marker`` is the claimed identity or None."""
    errors: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []

    def add(bucket: List[Dict[str, Any]], law: str, line: int, where: str,
            detail: str) -> None:
        bucket.append({
            "law": law,
            "kind": LAWS[law],
            "file": rel,
            "line": line,
            "where": where,
            "detail": detail,
        })

    for off, cp in unpaired_surrogates(text):
        add(errors, "D3", line_of(text, off), "escape",
            "unpaired surrogate escape %s: RFC 8259 section 8.2 permits a parser "
            "to accept it, but the decoded string cannot be encoded back to "
            "UTF-8, so the document is not round-trippable" % cp)

    doc, dups, err = parse_strict(text)
    if doc is None:
        add(errors, "D1", 1, "document",
            "not JSON: %s" % (err or "parse failed"))
        return {"errors": errors, "advisories": advisories, "marker": None,
                "run": None, "grammars": []}

    for path, line, count, name in dups:
        add(errors, "D2", line, path,
            "member name %r appears %d times in one object: RFC 8259 section 4 "
            "says names SHOULD be unique — Python keeps the last, other "
            "parsers keep the first or error, so the value a reader sees is "
            "parser-dependent" % (name, count))

    marker: Optional[str] = None
    grammars: set = set()
    if not isinstance(doc, dict):
        return {"errors": errors, "advisories": advisories, "marker": None,
                "run": None, "grammars": []}

    present = [k for k in MARKER_KEYS if k in doc]
    if len(present) > 1:
        add(errors, "S2", 1, ",".join(present),
            "document declares both %s: two identities for one file, so a "
            "reader keying off either key sees a different answer"
            % " and ".join(present))

    for key in present:
        value = doc[key]
        if not isinstance(value, str) or not value.strip():
            add(errors, "S4", 1, key,
                "%s is %s (%r), not a non-empty string: the identity claim is "
                "unreadable to any consumer that expects the marker grammar"
                % (key, type(value).__name__, value))
            continue
        grammar_name, grammar = GRAMMAR_OF[key]
        if not grammar.match(value):
            add(errors, "S1", 1, key,
                "%s=%r does not match the %s grammar accepted for this key: a "
                "consumer cannot split the claim into name and major version"
                % (key, value, grammar_name))
        else:
            grammars.add(grammar_name)
        if marker is None:
            marker = value

    if not present:
        add(advisories, "A1", 1, "document",
            "neither %s is present: the document makes no identity claim, so "
            "it cannot be versioned or routed by a consumer"
            % " nor ".join(MARKER_KEYS))

    return {"errors": errors, "advisories": advisories, "marker": marker,
            "run": None, "grammars": sorted(grammars)}


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def collect(file_args: List[str], runs_dirs: List[str],
            ambiguous: Optional[List[str]] = None
            ) -> List[Tuple[Path, str, Optional[str]]]:
    """Return (path, rel, run_dir_name). Run directories holding both result
    names are appended to ``ambiguous`` when a list is supplied."""
    out: List[Tuple[Path, str, Optional[str]]] = []
    if file_args:
        for raw in file_args:
            p = Path(raw)
            if not p.is_file():
                raise InputLaw("--file %s is not a file" % raw)
            out.append((p, p.name, p.parent.name if p.parent.name else None))
        return out
    if not runs_dirs:
        raise InputLaw("no input: pass --file and/or --runs-dir")
    for raw in runs_dirs:
        root = Path(raw)
        if not root.is_dir():
            raise InputLaw("--runs-dir %s is not a directory" % raw)
        for child in sorted(p for p in root.iterdir() if p.is_dir()):
            found = [n for n in RESULT_NAMES if (child / n).is_file()]
            if not found:
                continue
            if len(found) > 1:
                if ambiguous is not None:
                    ambiguous.append(child.name)
                out.append((child / found[0],
                            "%s/%s" % (child.name, found[0]), child.name))
                out.append((child / found[1],
                            "%s/%s" % (child.name, found[1]), child.name))
                continue
            out.append((child / found[0],
                        "%s/%s" % (child.name, found[0]), child.name))
    if not out:
        raise InputLaw("zero result files under the given --runs-dir")
    return out


def scan(file_args: List[str], runs_dirs: List[str],
         source_root: Optional[str] = None) -> Dict[str, Any]:
    ambiguous: List[str] = []
    targets = collect(file_args, runs_dirs, ambiguous)
    errors: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    census = {"files": len(targets), "markers": 0, "absent_markers": 0,
              "distinct_markers": 0, "collisions": 0}
    by_marker: Dict[str, set] = {}
    all_grammars: set = set()

    for run in sorted(ambiguous):
        errors.append({
            "law": "S5", "kind": LAWS["S5"], "file": run, "line": 1,
            "where": "run",
            "detail": "run directory holds both %s: the RESULT_NAMES law is a "
                      "fallback chain, so which file a reader picks is "
                      "undefined and the run has two possibly-different answers"
                      % " and ".join(RESULT_NAMES)})

    corpus = ""
    if source_root:
        sr = Path(source_root)
        if not sr.is_dir():
            raise InputLaw("--source-root %s is not a directory" % source_root)
        parts = []
        for p in sorted(sr.rglob("*.py")):
            if "/build/lib/" in str(p) or "/.git/" in str(p):
                continue
            try:
                parts.append(p.read_text(errors="replace"))
            except OSError:
                continue
        corpus = "\n".join(parts)

    for path, rel, run in targets:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            errors.append({"law": "D1", "kind": LAWS["D1"], "file": rel,
                           "line": 1, "where": "document",
                           "detail": "unreadable as UTF-8: %s" % exc})
            continue
        res = scan_text(text, rel)
        errors.extend(res["errors"])
        advisories.extend(res["advisories"])
        all_grammars.update(res["grammars"])
        if res["marker"]:
            census["markers"] += 1
            by_marker.setdefault(res["marker"], set()).add(run or rel)
            if source_root and res["marker"] not in corpus:
                advisories.append({
                    "law": "A2", "kind": LAWS["A2"], "file": rel, "line": 1,
                    "where": "schema",
                    "detail": "marker %r appears in no .py file under the "
                              "source root: nothing produces or consumes the "
                              "schema this document claims" % res["marker"]})
        else:
            census["absent_markers"] += 1

    census["distinct_markers"] = len(by_marker)
    if len(all_grammars) > 1:
        advisories.append({
            "law": "A3", "kind": LAWS["A3"], "file": "<corpus>",
            "line": 1, "where": "corpus",
            "detail": "the corpus declares markers under %d grammars (%s): "
                      "each is legal for its own key, but a consumer that does "
                      "not know which to expect must branch"
                      % (len(all_grammars), ", ".join(sorted(all_grammars)))})
        census["grammar_split"] = 1
    else:
        census["grammar_split"] = 0
    for marker, runs in sorted(by_marker.items()):
        if len(runs) > 1:
            census["collisions"] += 1
            errors.append({
                "law": "S3", "kind": LAWS["S3"],
                "file": sorted(runs)[0], "line": 1, "where": "schema",
                "detail": "marker %r is claimed by %d run directories (%s): "
                          "the identity does not identify, so a consumer "
                          "routing on it cannot tell them apart"
                          % (marker, len(runs), ", ".join(sorted(runs)))})

    errors.sort(key=lambda f: (f["file"], f["law"], f["line"], f["where"], f["detail"]))
    advisories.sort(key=lambda f: (f["file"], f["law"], f["line"], f["where"], f["detail"]))
    return {"errors": errors, "advisories": advisories, "census": census}


def render(payload: Dict[str, Any], root_label: str, max_examples: int) -> str:
    c = payload["census"]
    by_law = {law: sum(1 for f in payload["errors"] if f["law"] == law)
              for law in ERROR_LAWS}
    lines = [
        "# Benchmark JSON schema-identity audit — `%s`" % root_label,
        "",
        "Schema `%s` · %d files · %d markers declared · %d distinct · "
        "%d absent · %d colliding"
        % (SCHEMA_ID, c["files"], c["markers"], c["distinct_markers"],
           c["absent_markers"], c["collisions"]),
        "",
        "**Errors** — " + " · ".join("%s: %d" % (law, by_law[law]) for law in ERROR_LAWS),
        "",
    ]
    if payload["errors"]:
        lines.append("## ERROR (%d)" % len(payload["errors"]))
        for f in payload["errors"][:max_examples]:
            lines.append("- `%s:%d` **%s %s** — %s"
                         % (f["file"], f["line"], f["law"], f["kind"], f["detail"]))
        if len(payload["errors"]) > max_examples:
            lines.append("- … %d more" % (len(payload["errors"]) - max_examples))
    else:
        lines.append("## ERROR (0)")
    lines.append("")
    if payload["advisories"]:
        lines.append("## ADVISORY (%d)" % len(payload["advisories"]))
        for f in payload["advisories"][:max_examples]:
            lines.append("- `%s:%d` **%s %s** — %s"
                         % (f["file"], f["line"], f["law"], f["kind"], f["detail"]))
        if len(payload["advisories"]) > max_examples:
            lines.append("- … %d more" % (len(payload["advisories"]) - max_examples))
    else:
        lines.append("_ADVISORY: none_")
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="bench_json_schema_id_cli.py",
        description="Validate the schema-identity claim of benchmark result JSON.")
    ap.add_argument("--file", action="append", default=[],
                    help="explicit result file (repeatable, strict)")
    ap.add_argument("--runs-dir", action="append", default=[],
                    help="scan DIR/*/results.json then DIR/*/result.json")
    ap.add_argument("--source-root", default=None,
                    help="root whose .py files back the A2 unbacked-marker advisory")
    ap.add_argument("--json", action="store_true", help="print the JSON payload")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--max-examples", type=int, default=20)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if args.max_examples < 1:
        print("error: --max-examples must be >= 1", file=sys.stderr)
        return 2

    roots = [Path(r) for r in args.runs_dir]
    for out in (args.json_out, args.md_out):
        if not out:
            continue
        op = Path(out)
        for r in roots:
            if _is_within(op, r):
                print("error: output path %s is inside scanned root %s"
                      % (out, r), file=sys.stderr)
                return 2

    label = ", ".join(args.runs_dir or args.file) or "(none)"
    try:
        payload = scan(args.file, args.runs_dir, args.source_root)
    except InputLaw as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2

    payload["schema"] = SCHEMA_ID
    payload["root"] = label
    payload["laws"] = LAWS

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(payload, indent=2) + "\n")
    if args.md_out:
        Path(args.md_out).write_text(render(payload, label, args.max_examples))
    if args.json:
        sys.stdout.write(json.dumps(payload, indent=2) + "\n")
    elif not args.quiet:
        sys.stdout.write(render(payload, label, args.max_examples))

    if payload["errors"]:
        return 1
    if args.strict_advisories and payload["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
