#!/usr/bin/env python3
"""showcase_md_fence_lang_cli.py — FT7 Wave 78: Markdown README fenced-code language-tag auditor.

Per local Markdown file, CommonMark-faithful fence grammar (backtick and
tilde fences, <=3 leading spaces, closing fence same char and >= opening
length, no info string on the closer). Laws:
  F1 missing language tag (empty/whitespace info string; --allow-untagged relaxes)
  F2 unknown language (first info token, case-insensitive, aliases resolved:
     py->python, js->javascript, ts->typescript, sh->bash, zsh->bash,
     yml->yaml, htm->html, cjs/mjs->javascript; --allowed replaces the set,
     --allow-unknown relaxes)
  F3 backtick fence whose info string contains a backtick
  F4 unclosed fence at EOF (reported on the opener line)
  F5 closing fence carrying an info string
  F6 empty block (no non-blank content lines)
  F7 malformed language token (chars outside [A-Za-z0-9_+-.])
Stdlib only; rc 0 clean / 1 findings / 2 usage-IO. Air-gap guard.
Ref: https://spec.commonmark.org/0.31.2/#fenced-code-blocks
Distinct from check_md_code_blocks.py (parses python/json bodies only,
backtick-only) and portfolio_code_lang_tag_cli.py (HTML-only language-* classes).
"""
from __future__ import annotations
import argparse, json, os, re, sys
from pathlib import Path

SCHEMA = "l3-portfolio/showcase-md-fence-lang/v1"
BANNED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
BANNED_NEEDLES = ("/mnt/backup",)
ALIASES = {"py": "python", "py3": "python", "python3": "python",
           "js": "javascript", "cjs": "javascript", "mjs": "javascript",
           "ts": "typescript", "sh": "bash", "zsh": "bash", "shell": "bash",
           "yml": "yaml", "htm": "html", "rb": "ruby", "rs": "rust",
           "go": "go", "cs": "csharp", "c++": "cpp", "cc": "cpp", "cxx": "cpp"}
KNOWN = {
    "python", "javascript", "typescript", "bash", "sh", "zsh", "shell",
    "json", "json5", "jsonc", "jsonl", "yaml", "toml", "xml", "html",
    "css", "scss", "less", "markdown", "md", "text", "txt", "sql",
    "dockerfile", "diff", "gitignore", "ini", "cfg", "conf", "env",
    "ruby", "rust", "go", "java", "kotlin", "swift", "c", "cpp", "csharp",
    "php", "r", "julia", "lua", "perl", "haskell", "scala", "elixir",
    "erlang", "clojure", "groovy", "powershell", "makefile", "cmake",
    "graphql", "protobuf", "regex", "http", "nginx", "vue", "svelte",
    "terraform", "hcl", "jinja", "latex", "bibtex", "csv", "tsv", "svg",
    "dart", "zig", "nim", "crystal", "fortran", "vhdl", "verilog",
    "solidity", "mermaid", "dot", "graphviz", "sed", "awk", "vim",
    "lisp", "scheme", "racket", "fsharp", "ocaml", "purescript",
    "idris", "agda", "lean", "coq", "promql", "kql", "cypher", "sparql",
    "ttl", "vtt", "srt", "openapi", "plantuml", "abnf", "ebnf", "peg",
    "emacs-lisp", "objectivec", "assembly", "wasm", "lock", "patch",
}
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
TOKEN_RE = re.compile(r"^[A-Za-z0-9_+\-.]+$")

class InputError(Exception):
    pass


def guard_path(path: str) -> Path:
    norm = os.path.normpath(os.path.abspath(os.path.expanduser(path)))
    if any(norm == p or norm.startswith(p + "/") for p in BANNED_PREFIXES) or any(n in norm for n in BANNED_NEEDLES):
        raise InputError(f"guarded path (L2/L3 air-gap): {path}")
    return Path(norm)


def _strip_frontmatter(lines):
    """Drop leading YAML frontmatter (--- ... ---) so it is never a fence."""
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() in ("---", "..."):
                return lines[i + 1:], 1 + i  # (remaining, offset of first kept line, 0-based)
    return lines, 0


def scan_file(path: Path, *, require_lang=True, allow_unknown=False, allowed=None) -> dict:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        raise InputError(f"{path}: {e}")
    lines = text.splitlines()
    lines, offset = _strip_frontmatter(lines)
    known = {ALIASES.get(a, a) for a in allowed} if allowed else KNOWN
    errors = []
    def add(law, line, msg):
        errors.append({"law": law, "line": line, "message": msg})
    open_fence = None  # (char, length, opener_line, info, content_nonblank)
    for idx, raw in enumerate(lines):
        lineno = idx + 1 + offset
        m = FENCE_RE.match(raw)
        if open_fence is None:
            if not m:
                continue
            char, run, info = m.group(1), m.group(1), m.group(2)
            if char[0] == "`" and "`" in info:
                add("F3", lineno, f"backtick fence info string contains a backtick: {info.strip()!r}")
            token = info.strip().split(None, 1)[0] if info.strip() else ""
            if not token:
                if require_lang:
                    add("F1", lineno, "fenced code block has no language tag")
            elif not TOKEN_RE.match(token):
                add("F7", lineno, f"malformed language token: {token!r}")
            elif not allow_unknown and ALIASES.get(token.lower(), token.lower()) not in known and token.lower() not in known:
                add("F2", lineno, f"unknown language tag: {token!r}")
            open_fence = (char[0], len(run), lineno, info, False)
        else:
            if m and m.group(1)[0] == open_fence[0] and len(m.group(1)) >= open_fence[1]:
                if m.group(2).strip():
                    add("F5", lineno, f"closing fence carries an info string: {m.group(2).strip()!r}")
                if not open_fence[4]:
                    add("F6", open_fence[2], "fenced code block is empty")
                open_fence = None
            elif raw.strip():
                open_fence = (*open_fence[:4], True)
    if open_fence is not None:
        add("F4", open_fence[2], f"unclosed fence opened here ({open_fence[0] * open_fence[1]})")
    return {"schema": SCHEMA, "file": str(path),
            "errors": sorted(errors, key=lambda e: (e["line"], e["law"]))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("targets", nargs="+", help="Markdown files to check")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--allow-untagged", action="store_true")
    ap.add_argument("--allow-unknown", action="store_true")
    ap.add_argument("--allowed", help="comma-separated language set replacing the default")
    args = ap.parse_args(argv)
    allowed = [a.strip().lower() for a in args.allowed.split(",") if a.strip()] if args.allowed else None
    try:
        results = [scan_file(guard_path(t), require_lang=not args.allow_untagged,
                             allow_unknown=args.allow_unknown, allowed=allowed) for t in args.targets]
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            for e in r["errors"]:
                print(f"{r['file']}:{e['line']} {e['law']} {e['message']}")
            print(f"{r['file']}: {len(r['errors'])} findings")
    return 1 if any(r["errors"] for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
