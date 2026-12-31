#!/usr/bin/env python3
"""Offline requirements.txt specifier linter.

Flags unpinned (no version specifier), duplicate (PEP 503-normalized name),
and invalid-specifier requirements. Comments, blank lines, and option lines
(-r, -e, --index-url, ...) are skipped. Extras (pkg[extra]) and environment
markers (; python_version < "3.12") are handled.

Exit: 0 clean, 1 issues found, 2 missing/unreadable file.
--strict also treats unpinned as an issue (default: unpinned reported but
still counts as issue; use --allow-unpinned to downgrade to info).
"""
from __future__ import annotations

import argparse, json, re, sys
from pathlib import Path

SCHEMA = "continuous/requirements-lint/v1"
_NAME_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*[A-Za-z0-9]|[A-Za-z0-9])")
_SPEC_RE = re.compile(r"^(===|==|!=|<=|>=|~=|<|>)\s*[A-Za-z0-9][^\s;]*$")

def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()

def parse_line(line: str) -> dict | None:
    s = line.split("#", 1)[0].strip()
    if not s or s.startswith("-") or s.startswith("--"):
        return None
    base = s.split(";", 1)[0].strip()
    m = _NAME_RE.match(base)
    if not m:
        return {"raw": s, "name": None, "error": "unparseable"}
    name = m.group(1)
    rest = base[m.end():].strip()
    if rest.startswith("["):
        end = rest.find("]")
        if end < 0:
            return {"raw": s, "name": name, "error": "unterminated extras"}
        rest = rest[end + 1:].strip()
    spec = rest
    valid = bool(spec) and all(_SPEC_RE.match(p.strip()) for p in spec.split(",") if p.strip())
    return {"raw": s, "name": name, "specifier": spec, "pinned": bool(spec), "valid": valid}

def lint(path: Path) -> dict:
    issues, entries, seen = [], [], {}
    for lineno, line in enumerate(path.read_text().splitlines(), 1):
        parsed = parse_line(line)
        if parsed is None:
            continue
        parsed = {**parsed, "line": lineno}
        entries.append(parsed)
        if parsed.get("error"):
            issues.append({"line": lineno, "kind": "unparseable", "name": parsed.get("name"), "raw": parsed["raw"]})
            continue
        norm = normalize(parsed["name"])
        if norm in seen:
            issues.append({"line": lineno, "kind": "duplicate", "name": parsed["name"],
                           "first_line": seen[norm], "raw": parsed["raw"]})
        else:
            seen[norm] = lineno
        if not parsed["pinned"]:
            issues.append({"line": lineno, "kind": "unpinned", "name": parsed["name"], "raw": parsed["raw"]})
        elif not parsed["valid"]:
            issues.append({"line": lineno, "kind": "invalid", "name": parsed["name"], "raw": parsed["raw"]})
    return {"schema": SCHEMA, "file": str(path), "entries": len(entries),
            "issues": issues, "ok": not issues}

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", help="requirements.txt path")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--allow-unpinned", action="store_true", help="drop unpinned issues")
    args = ap.parse_args(argv)
    p = Path(args.file)
    if not p.is_file():
        print(f"missing: {p}", file=sys.stderr)
        return 2
    result = lint(p)
    if args.allow_unpinned:
        result["issues"] = [i for i in result["issues"] if i["kind"] != "unpinned"]
        result["ok"] = not result["issues"]
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for i in result["issues"]:
            print(f"{i['line']}: {i['kind']} {i.get('name') or ''}  {i['raw']}")
        print(f"{result['entries']} entries, {len(result['issues'])} issues")
    return 0 if result["ok"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
