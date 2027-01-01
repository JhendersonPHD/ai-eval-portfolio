#!/usr/bin/env python3
"""README CLI flag cross-check (stdlib only, read-only).

Compares documented argparse flags in a showcase README against the
flags actually defined in its Python code. Documented flags are taken
from fenced code blocks and inline backtick spans only (prose mentions
do not count); code flags come from ``add_argument(...)`` calls. The
implicit ``-h``/``--help`` pair is always excluded. Reports flags
documented but not defined (``doc_only``) and defined but not
documented (``code_only``), plus strict L3 air-gap leaks in flag names.
Pass one ``README CODE`` positional pair or repeated ``--readme`` /
``--code`` pairs. Exit 0/1/2, --json/--out.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/demo-cli-flag/v1"
_FLAG_RE = re.compile(r"--[a-z][a-z0-9-]*|-[a-zA-Z]")
_FENCE_RE = re.compile(r"^\s*(?:```|~~~)")
_INLINE_RE = re.compile(r"`([^`\n]+)`")
_ADD_ARG_RE = re.compile(r"\.add_argument\((.*?)\)", re.S)
_QUOTED_RE = re.compile(r"""(["'])(--?[a-zA-Z][a-zA-Z0-9-]*)\1""")


class InputError(ValueError):
    pass


def documented_flags(readme_text):
    """Flags mentioned in fenced blocks or backtick spans of a README."""
    flags, in_fence = set(), False
    for line in readme_text.splitlines():
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            flags.update(_FLAG_RE.findall(line))
        else:
            for span in _INLINE_RE.findall(line):
                flags.update(_FLAG_RE.findall(span))
    return flags


def defined_flags(code_text):
    """Flags declared via add_argument(...) in Python source."""
    flags = set()
    for call in _ADD_ARG_RE.findall(code_text):
        flags.update(m.group(2) for m in _QUOTED_RE.finditer(call))
    return flags


def _relevant(flags):
    return {f for f in flags if f not in ("-h", "--help")}


def check_pair(readme_text, code_text, readme_path="", code_path=""):
    documented, defined = _relevant(documented_flags(readme_text)), \
        _relevant(defined_flags(code_text))
    issues = []
    for flag in sorted(documented - defined):
        issues.append({"kind": "doc_only", "flag": flag,
                       "detail": f"{flag} documented but not defined in code"})
    for flag in sorted(defined - documented):
        issues.append({"kind": "code_only", "flag": flag,
                       "detail": f"{flag} defined in code but not documented"})
    for flag in sorted(documented | defined):
        if re.search(r"\bL2\b|GlassThorn", flag, re.I):
            issues.append({"kind": "air_gap", "flag": flag,
                           "detail": "L2 reference breaks the strict L3 air-gap"})
    return {"readme": str(readme_path), "code": str(code_path),
            "documented": sorted(documented), "defined": sorted(defined),
            "ok": not issues, "issues": issues}


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pair", nargs="*", help="single README CODE positional pair")
    ap.add_argument("--readme", action="append", default=[], help="README path (repeatable)")
    ap.add_argument("--code", action="append", default=[], help="code path (repeatable)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write JSON report to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.readme or args.code:
        if len(args.readme) != len(args.code) or not args.readme:
            print("demo_cli_flag: --readme and --code counts must match", file=sys.stderr)
            return 2
        pairs = list(zip(args.readme, args.code))
    elif len(args.pair) == 2:
        pairs = [tuple(args.pair)]
    else:
        print("demo_cli_flag: give README CODE or repeated --readme/--code", file=sys.stderr)
        return 2
    try:
        records = [check_pair(Path(r).read_text(encoding="utf-8"),
                              Path(c).read_text(encoding="utf-8"), r, c)
                   for r, c in pairs]
    except OSError as exc:
        print(f"demo_cli_flag: {exc}", file=sys.stderr)
        return 2
    summary = {"schema": SCHEMA, "pairs": len(records),
               "pass": sum(r["ok"] for r in records),
               "fail": sum(not r["ok"] for r in records),
               "findings": sum(len(r["issues"]) for r in records)}
    if args.json:
        payload = json.dumps({"results": records, **summary}, indent=2) + "\n"
    else:
        lines = [f"{r['readme']} <-> {r['code']}: {'PASS' if r['ok'] else 'FAIL'} "
                 f"({len(r['issues'])} findings)" for r in records]
        lines.append(f"{summary['pass']}/{summary['pairs']} pairs pass, "
                     f"{summary['findings']} findings")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if summary["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
