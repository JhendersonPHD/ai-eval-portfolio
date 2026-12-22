#!/usr/bin/env python3
"""check_cli_flag_parity.py — CLI help-text vs README flag-doc parity (JSON -> MD).

The lane's THIRD ops/qa/ tool (after w333 audit_html_fixes.py and w334
check_jsonld_fields.py). Reads ONE JSON spec describing a CLI's ``--help``
output and its README usage tables, parses BOTH sides, and emits ONE
prioritized Markdown fix table of undocumented / stale / duplicated flags.

SPEC (JSON, ``--spec PATH``):
  {"cli": str,            # display name (optional, "(unnamed cli)")
   "help_text": str,      # raw --help output (REQUIRED, string)
   "readme_md": str,      # raw README markdown    (REQUIRED, string)
   "readme_path": str}    # optional display field

KINDS (priority law):
  P1 undocumented_flag        — flag in --help, absent from every README
                                flag row (the docs under-document the CLI).
  P1 stale_flag               — flag in a README flag row, absent from
                                --help (the docs promise a dead flag).
  P2 help_duplicate_flag      — same flag token more than once on ONE help
                                line. argparse's usage-summary repetition
                                (usage line + options section, DIFFERENT
                                lines) is structural, NOT a duplicate.
  P2 readme_duplicate_flag    — same flag token documented in more than one
                                README flag row, or twice inside one row's
                                flag cell.
  P3 readme_flag_no_description — a README flag row whose description cell
                                (the LAST cell) is blank, or the row has no
                                description column at all (single cell).

FLAG TOKEN LAW:
  ``(?<![A-Za-z0-9_-])(-{1,2}[A-Za-z][A-Za-z0-9-]*)(?![A-Za-z0-9-])`` —
  long (``--flag``, ``--flag=VALUE`` yields ``--flag``) and short (``-f``)
  tokens anywhere in help text; bracketed usage (``[-h]``) included.
  Comparison is by flag AS WRITTEN (case-sensitive; ``--JSON`` != ``--json``).
  Prose words like ``self-evident`` do NOT match (lookbehind/lookahead).

README ROW LAW:
  A row = a line whose stripped form starts AND ends with ``|``; cells =
  naive ``|``-split, stripped (escaped ``\\|`` is NOT unescaped — documented
  limitation). Separator rows (every cell ``^:?-+:?$``) and flag-less rows
  are skipped. A row's flags = every token in its FIRST cell that contains a
  flag token (``-f, --file`` yields both; ``--root DIR`` yields ``--root``;
  backticks/bold wrappers are free). Description = the LAST cell, stripped of
  whitespace/backticks/asterisks; blank or absent -> P3.

ORDER: rows sort (priority, flag, kind, side, found) — byte-identical re-runs.
NO CLOCK.

MARKDOWN: header + separator pinned; pipe-escaped cells (| -> \\|); summary
counts line; CLEAN notice at zero findings (both-sides-empty variant).

RC: 0 clean / 2 findings / 1 spec missing, unreadable, invalid JSON,
non-dict, or non-string help_text/readme_md.

PAYLOAD (--json): {schema: l3-portfolio/check-cli-flag-parity/v1, cli,
help_flags, readme_flags, findings, counts_by_kind, counts_by_priority} —
help_flags/readme_flags are UNIQUE, first-occurrence ordered.

--out writes the same bytes to a path (file = stdout minus the print newline).

Pure stdlib: argparse, json, os, re, sys. ZERO deps.
"""

from __future__ import annotations

import argparse
import json
import re
import sys

SCHEMA = "l3-portfolio/check-cli-flag-parity/v1"

FLAG_RE = re.compile(
    r"(?<![A-Za-z0-9_-])(-{1,2}[A-Za-z][A-Za-z0-9-]*)(?![A-Za-z0-9-])")

PRIORITY_OF_KIND = {
    "undocumented_flag": "P1",
    "stale_flag": "P1",
    "help_duplicate_flag": "P2",
    "readme_duplicate_flag": "P2",
    "readme_flag_no_description": "P3",
}


# --------------------------------------------------------------------------
# extraction
# --------------------------------------------------------------------------

def extract_help_flags(help_text: str) -> list[str]:
    """Every flag token in help text, in order (duplicates kept)."""
    return FLAG_RE.findall(help_text)


def extract_help_lines(help_text: str) -> list[str]:
    return [ln for ln in help_text.splitlines()]


def _row_cells(line: str):
    """-> list of stripped cells for a pipe row, or None if not a row."""
    s = line.strip()
    if not (s.startswith("|") and s.endswith("|")):
        return None
    return [c.strip() for c in s[1:-1].split("|")]


def _is_separator(cells) -> bool:
    return bool(cells) and all(re.fullmatch(r":?-+:?", c) for c in cells)


def _strip_decor(cell: str) -> str:
    return cell.strip().strip("`").strip("*").strip()


def extract_readme_rows(readme_md: str) -> list[dict]:
    """-> [{"line": str, "flags": list[str], "desc": str|None}, ...] in order.

    A row qualifies when any cell contains a flag token; the row's flags are
    the tokens of its FIRST such cell; desc is the last cell (None when the
    row has a single cell).
    """
    rows = []
    for line in readme_md.splitlines():
        cells = _row_cells(line)
        if cells is None or _is_separator(cells):
            continue
        flag_cell = None
        for c in cells:
            if FLAG_RE.search(c):
                flag_cell = c
                break
        if flag_cell is None:
            continue
        flags = FLAG_RE.findall(flag_cell)
        desc = None if len(cells) < 2 else cells[-1]
        rows.append({"line": line, "flags": flags, "desc": desc})
    return rows


def _unique_ordered(tokens: list[str]) -> list[str]:
    seen: dict[str, None] = {}
    for t in tokens:
        seen.setdefault(t)
    return list(seen)


# --------------------------------------------------------------------------
# parity
# --------------------------------------------------------------------------

def parity_findings(spec: dict):
    """-> (help_flags_unique, readme_flags_unique, findings sorted)."""
    help_text = spec["help_text"]
    readme_md = spec["readme_md"]
    help_all = extract_help_flags(help_text)
    rows = extract_readme_rows(readme_md)
    readme_all = [f for r in rows for f in r["flags"]]
    help_u = _unique_ordered(help_all)
    readme_u = _unique_ordered(readme_all)
    help_set = set(help_u)
    readme_set = set(readme_u)

    findings = []

    def add(kind, flag, side, found, fix):
        findings.append({
            "priority": PRIORITY_OF_KIND[kind],
            "kind": kind,
            "flag": flag,
            "side": side,
            "found": found,
            "fix": fix,
        })

    def _snippet(text, flag):
        for ln in text.splitlines():
            if flag in FLAG_RE.findall(ln):
                return ln.strip()[:80]
        return flag

    # P1 set laws.
    for flag in help_u:
        if flag not in readme_set:
            add("undocumented_flag", flag, "help",
                _snippet(help_text, flag),
                f"document {flag} in the README usage table")
    for flag in readme_u:
        if flag not in help_set:
            add("stale_flag", flag, "readme",
                _snippet(readme_md, flag),
                f"remove {flag} from the README usage table "
                "(absent from --help)")

    # P2 duplicate laws: same-line in help (usage-vs-options repetition is
    # structural, different lines), cross-row or same-cell in readme.
    seen_lines: set[str] = set()
    for ln in extract_help_lines(help_text):
        counts: dict[str, int] = {}
        for f in FLAG_RE.findall(ln):
            counts[f] = counts.get(f, 0) + 1
        for f, n in counts.items():
            if n > 1 and (f, ln) not in seen_lines:
                seen_lines.add((f, ln))
                add("help_duplicate_flag", f, "help",
                    f"{n} occurrences", f"list {f} once on the help line")
    r_counts: dict[str, int] = {}
    for f in readme_all:
        r_counts[f] = r_counts.get(f, 0) + 1
    for f in _unique_ordered(readme_all):
        if r_counts[f] > 1:
            add("readme_duplicate_flag", f, "readme",
                f"{r_counts[f]} occurrences",
                f"document {f} in exactly one README row")

    # P3 description law: one finding per offending row.
    for r in rows:
        desc = r["desc"]
        blank = (desc is None
                 or not _strip_decor(desc))
        if blank:
            joined = ", ".join(r["flags"])
            add("readme_flag_no_description", r["flags"][0], "readme",
                f"row flags: {joined}"[:80],
                "add a description cell to the row")

    findings.sort(key=lambda f: (f["priority"], f["flag"], f["kind"],
                                 f["side"], f["found"]))
    return help_u, readme_u, findings


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------

def _cell(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ").replace("\r", " ")


HEADER = ("| Pri | Flag | Kind | Side | Found | Fix |\n"
          "|-----|------|------|------|-------|-----|\n")


def render_markdown(spec, help_u, readme_u, findings) -> str:
    cli = spec.get("cli") or "(unnamed cli)"
    lines = [f"# CLI flag parity — `{cli}`", ""]
    lines.append(
        f"{len(help_u)} help flag(s); {len(readme_u)} readme flag(s); "
        f"{len(findings)} finding(s).")
    lines.append("")
    if not findings:
        if not help_u and not readme_u:
            lines += ["CLEAN — no flags on either side.", ""]
        else:
            lines += [
                "CLEAN — every --help flag is documented and every README "
                "flag exists in --help.", ""]
        return "\n".join(lines)
    by_kind: dict[str, int] = {}
    for f in findings:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1
    summary = ", ".join(f"{k} x{n}" for k, n in sorted(by_kind.items()))
    lines.append(f"Summary: {summary}")
    lines.append("")
    lines.append(HEADER)
    for f in findings:
        lines.append(
            f"| {f['priority']} | {f['flag']} | {f['kind']} "
            f"| {f['side']} | {_cell(f['found'])} | {_cell(f['fix'])} |")
    lines.append("")
    return "\n".join(lines)


def build_payload(spec, help_u, readme_u, findings) -> dict:
    by_kind: dict[str, int] = {}
    by_pri: dict[str, int] = {}
    for f in findings:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1
        by_pri[f["priority"]] = by_pri.get(f["priority"], 0) + 1
    return {
        "schema": SCHEMA,
        "cli": spec.get("cli") or "(unnamed cli)",
        "help_flags": help_u,
        "readme_flags": readme_u,
        "findings": findings,
        "counts_by_kind": dict(sorted(by_kind.items())),
        "counts_by_priority": dict(sorted(by_pri.items())),
    }


def _load_spec(path: str):
    """-> (spec, error_message). error_message None on success."""
    try:
        with open(path, encoding="utf-8") as fh:
            raw = fh.read()
    except OSError as exc:
        return None, f"spec unreadable: {exc}"
    try:
        spec = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, f"spec not valid JSON: {exc}"
    if not isinstance(spec, dict):
        return None, "spec must be a JSON object"
    for key in ("help_text", "readme_md"):
        if key not in spec or not isinstance(spec[key], str):
            return None, f"spec[{key!r}] must be a string"
    return spec, None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--spec", required=True,
                    help="JSON spec {cli?, help_text, readme_md, readme_path?}")
    ap.add_argument("--json", action="store_true",
                    help="emit the JSON payload instead of Markdown")
    ap.add_argument("--out", default=None,
                    help="write output to this path (byte parity with stdout)")
    args = ap.parse_args(argv)

    spec, err = _load_spec(args.spec)
    if err is not None:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1
    help_u, readme_u, findings = parity_findings(spec)
    if args.json:
        out = json.dumps(build_payload(spec, help_u, readme_u, findings),
                         indent=2)
    else:
        out = render_markdown(spec, help_u, readme_u, findings)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(out)
    print(out)
    return 2 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
