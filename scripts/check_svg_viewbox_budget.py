#!/usr/bin/env python3
"""W103 — SVG viewBox + byte-budget + SFW audit (read-only, stdlib only).

Scans standalone ``*.svg`` files and inline ``<svg>`` blocks inside HTML
for a valid ``viewBox``, a byte budget, and banned explicit vocabulary.
No XML parser, no network, no writes except the two report flags.

Laws
----
V1  viewbox_missing      [error]    no viewBox attribute on the root tag.
R1  viewbox_runtime      [advisory] no static viewBox, but the same file
                                    sets one at runtime (setAttribute /
                                    .viewBox =) — statically unverifiable.
V2  viewbox_malformed    [error]    viewBox present but not exactly four
                                    numbers, or width/height <= 0.
V3  over_budget          [advisory] file bytes > --max-file-bytes
                                    (default 120_000) or inline block
                                    chars > --max-inline-chars
                                    (default 15_000).
R2  viewbox_templated    [advisory] viewBox value is a JS template
                                    literal/concat (``${...}``, ``'+W+'``)
                                    — the rendered value is not statically
                                    verifiable; never a false V2 error.
V4  svg_unparsable       [error]    a .svg file with no <svg> root tag.

Budget rationale (cited 2026-12-24): MDN viewBox reference (a missing
viewBox makes an SVG unscalable; html-eslint svg-require-viewbox makes it
a lint rule) and web.dev image-performance / compress-images — inline SVG
ships as HTML bytes on the critical path, so per-block weight is budgeted
like any other above-the-fold asset. Chart SVGs carry data, so the file
tier is looser than the inline tier.

SFW fail-closed: every scanned path and every inline block is tokenized
against the banned vocabulary; a hit aborts BEFORE any report is
produced — rc 3, nothing written.

rc law: 0 clean (advisories allowed unless --strict-advisories),
1 errors, 2 bad invocation, 3 SFW violation.

Usage:
    check_svg_viewbox_budget.py [--root DIR] [--exclude GLOB]...
    check_svg_viewbox_budget.py --json
    check_svg_viewbox_budget.py --md-out R.md --json-out R.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/svg-viewbox-budget/v1"
DEFAULT_MAX_FILE_BYTES = 120_000
DEFAULT_MAX_INLINE_CHARS = 15_000

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})

LAWS = {
    "V1": "viewbox_missing",
    "R1": "viewbox_runtime",
    "R2": "viewbox_templated",
    "V2": "viewbox_malformed",
    "V3": "over_budget",
    "V4": "svg_unparsable",
}

_WORD_RE = re.compile(r"[a-z]+")
_ROOT_TAG_RE = re.compile(r"<svg\b[^>]*>", re.I | re.S)
_BLOCK_RE = re.compile(r"<svg\b[^>]*>.*?</svg\s*>|<svg\b[^>]*/>",
                       re.I | re.S)
_VIEWBOX_RE = re.compile(r"""viewBox\s*=\s*("([^"]*)"|'([^']*)')""", re.I)
_RUNTIME_RE = re.compile(r"""setAttribute\(\s*["']viewBox["']"""
                         r"""|\.viewBox\s*=""", re.I)
_NUM_RE = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")
_TEMPLATED_RE = re.compile(r"""\$\{|['"]\s*\+|\+\s*['"]""")


class SfwViolation(RuntimeError):
    """Banned explicit vocabulary in an SVG path/block; nothing written."""


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def parse_viewbox(value: str) -> Tuple[bool, str]:
    """(ok, reason) for a viewBox attribute value."""
    parts = [p for p in re.split(r"[\s,]+", value.strip()) if p]
    if len(parts) != 4:
        return False, f"{len(parts)} components, need 4"
    for p in parts:
        if not _NUM_RE.match(p):
            return False, f"non-numeric component {p!r}"
    w, h = float(parts[2]), float(parts[3])
    if w <= 0 or h <= 0:
        return False, f"non-positive size {w}x{h}"
    return True, ""


def _root_tag(block: str) -> str:
    m = _ROOT_TAG_RE.search(block)
    return m.group(0) if m else ""


def _judge_block(where: str, kind: str, block: str, size: int,
                 runtime: bool, limit: int, limit_name: str) -> List[dict]:
    out: List[dict] = []
    tag = _root_tag(block)
    m = _VIEWBOX_RE.search(tag)
    if m is None:
        if kind == "file" and not tag:
            out.append({"where": where, "law": LAWS["V4"],
                        "severity": "error",
                        "detail": "no <svg> root tag in .svg file"})
            return out
        if runtime:
            out.append({"where": where, "law": LAWS["R1"],
                        "severity": "advisory",
                        "detail": "no static viewBox; set at runtime"})
        else:
            out.append({"where": where, "law": LAWS["V1"],
                        "severity": "error",
                        "detail": f"no viewBox on {kind} root tag"})
    else:
        raw = m.group(2) if m.group(2) is not None else m.group(3)
        if _TEMPLATED_RE.search(raw):
            out.append({"where": where, "law": LAWS["R2"],
                        "severity": "advisory",
                        "detail": f"viewBox={raw!r} is JS-templated; not "
                                  "statically verifiable"})
        else:
            ok, why = parse_viewbox(raw)
            if not ok:
                out.append({"where": where, "law": LAWS["V2"],
                            "severity": "error",
                            "detail": f"viewBox={raw!r}: {why}"})
    if size > limit:
        out.append({"where": where, "law": LAWS["V3"], "severity": "advisory",
                    "detail": f"{size} {limit_name} > budget {limit}"})
    return out


def judge_root(root: Path, excludes: Tuple[str, ...] = (),
               max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
               max_inline_chars: int = DEFAULT_MAX_INLINE_CHARS) -> dict:
    """Audit one tree. Raises SfwViolation before returning any finding."""
    if not root.is_dir():
        raise FileNotFoundError(str(root))
    files: List[Path] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or ".git" in p.parts:
            continue
        rel = str(p.relative_to(root))
        if any(p.match(g) or rel.startswith(g.rstrip("/*") + "/")
               for g in excludes):
            continue
        if p.suffix.lower() in (".svg", ".html", ".htm"):
            files.append(p)

    findings: List[dict] = []
    n_files = n_inline = 0
    file_bytes = 0
    inline_chars = 0
    for p in files:
        rel = str(p.relative_to(root))
        text = p.read_text(encoding="utf-8", errors="replace")
        hit = sfw_scan(rel)
        if hit:
            raise SfwViolation(f"{rel}: banned token {hit!r}")
        runtime = bool(_RUNTIME_RE.search(text))
        if p.suffix.lower() == ".svg":
            hit = sfw_scan(text)
            if hit:
                raise SfwViolation(f"{rel}: banned token {hit!r} in svg body")
            n_files += 1
            file_bytes += len(text.encode("utf-8"))
            findings += _judge_block(rel, "file", text,
                                     len(text.encode("utf-8")), runtime,
                                     max_file_bytes, "bytes")
            continue
        for m in _BLOCK_RE.finditer(text):
            block = m.group(0)
            hit = sfw_scan(block)
            if hit:
                raise SfwViolation(f"{rel}: banned token {hit!r} in inline svg")
            n_inline += 1
            inline_chars += len(block)
            line = text.count("\n", 0, m.start()) + 1
            findings += _judge_block(f"{rel}:{line}", "inline", block,
                                     len(block), runtime, max_inline_chars,
                                     "chars")
    findings.sort(key=lambda f: (f["where"], f["law"]))
    errors = [f for f in findings if f["severity"] == "error"]
    advisories = [f for f in findings if f["severity"] == "advisory"]
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    return {
        "schema": SCHEMA,
        "root": root.name,
        "max_file_bytes": max_file_bytes,
        "max_inline_chars": max_inline_chars,
        "excludes": list(excludes),
        "svg_files": n_files,
        "inline_blocks": n_inline,
        "svg_file_bytes": file_bytes,
        "inline_chars": inline_chars,
        "findings": findings,
        "summary": {"findings": len(findings), "errors": len(errors),
                    "advisories": len(advisories), "by_law": by_law},
        "clean": not errors,
        "clean_strict": not findings,
    }


def _md(rep: dict) -> str:
    s = rep["summary"]
    out = [f"# SVG viewBox / weight / SFW audit — `{rep['root']}`", "",
           f"Schema `{SCHEMA}` · {rep['svg_files']} svg files "
           f"({rep['svg_file_bytes']:,} B, budget "
           f"{rep['max_file_bytes']:,} B each) · {rep['inline_blocks']} inline "
           f"blocks ({rep['inline_chars']:,} chars, budget "
           f"{rep['max_inline_chars']:,} each)", ""]
    if s["findings"]:
        out.append(f"**{s['findings']} findings** — {s['errors']} errors, "
                   f"{s['advisories']} advisories.")
    else:
        out.append("**Clean** — every root tag carries a valid viewBox and "
                   "every asset is inside budget.")
    out.append("")
    if s["by_law"]:
        out += ["|Law|Count|", "|---|---:|"]
        out += [f"|`{law}`|{n}|" for law, n in sorted(s["by_law"].items())]
        out.append("")
    if rep["findings"]:
        out += ["|Where|Law|Sev|Detail|", "|---|---|---|---|"]
        out += [f"|`{f['where']}`|`{f['law']}`|{f['severity']}|{f['detail']}|"
                for f in rep["findings"]]
        out.append("")
    if rep["excludes"]:
        out.append("Excluded by flag: " + ", ".join(f"`{e}`"
                                                    for e in rep["excludes"]))
        out.append("")
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="SVG viewBox / byte-budget / SFW audit (read-only).")
    ap.add_argument("--root", default=".")
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--max-file-bytes", type=int,
                    default=DEFAULT_MAX_FILE_BYTES)
    ap.add_argument("--max-inline-chars", type=int,
                    default=DEFAULT_MAX_INLINE_CHARS)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--json-out", default=None)
    a = ap.parse_args(argv)
    if a.max_file_bytes < 1000 or a.max_inline_chars < 100:
        print("check_svg_viewbox_budget: budgets too small "
              "(--max-file-bytes >= 1000, --max-inline-chars >= 100)",
              file=sys.stderr)
        return 2
    try:
        rep = judge_root(Path(a.root), tuple(a.exclude), a.max_file_bytes,
                         a.max_inline_chars)
    except FileNotFoundError:
        print(f"check_svg_viewbox_budget: not a directory: {a.root}",
              file=sys.stderr)
        return 2
    except SfwViolation as e:
        print(f"check_svg_viewbox_budget: SFW LAW VIOLATION — report NOT "
              f"written: {e}", file=sys.stderr)
        return 3
    md, js = _md(rep), json.dumps(rep, indent=1, sort_keys=True)
    if a.md_out:
        Path(a.md_out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.md_out).write_text(md, encoding="utf-8")
    if a.json_out:
        Path(a.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json_out).write_text(js + "\n", encoding="utf-8")
    print(js if a.json else md, end="" if a.json else "\n")
    errs = rep["summary"]["errors"]
    advs = rep["summary"]["advisories"]
    return 1 if (errs or (a.strict_advisories and advs)) else 0


if __name__ == "__main__":
    sys.exit(main())
