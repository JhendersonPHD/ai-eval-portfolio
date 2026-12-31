#!/usr/bin/env python3
"""svg_path_complexity_cli.py — W319 SVG PATH-DATA complexity + redundant
transform gate. Read-only, pure stdlib, offline, byte-deterministic.

WHY THIS CLI EXISTS (collision disclosed, not implied)
------------------------------------------------------
Siblings in this lane grade the SVG *box* and the SVG *name*; none ever opens
the geometry payload:

  * ``scripts/check_svg_viewbox_budget.py`` (W103) — V1/V2 viewBox PRESENCE and
    well-formedness, V3 a BYTE budget. A 3 KB file whose single path carries
    9 000 commands passes V3 untouched.
  * ``scripts/portfolio_svg_viewbox_audit_cli.py`` (W128), ``check_svg_viewbox_
    aspect_cli.py`` (W213), ``scripts/svg_asset_fixture_gate_cli.py`` (W309
    G1/G2/G3) — box magnitude, ratio, scalability. W309 states the pixel
    MAGNITUDE axis was ungated; it is ungated in the same way one level down,
    for the number of drawing COMMANDS.
  * ``tools/check_inline_svg_budget.py`` — inline ``<svg>`` BYTES and attribute
    presence. Bytes are a weak proxy: ``M0 0`` and ``M0 0 L1 1`` cost the same
    per digit, and a command count is what predicts render/parse cost.
  * ``scripts/port_svg_viewbox_cli.py`` — treats an element carrying a
    ``transform`` as OPAQUE and stops (line 390: "re-mapped: ... or any
    transform"). Nothing in either tree asks whether that transform is a no-op.

So the unowned axes are: (a) how many path commands an asset asks a renderer
to execute, (b) transforms that provably do nothing, and (c) the compound of a
heavy path inside an asset that also cannot scale.

viewBox PRESENCE is deliberately NOT re-judged: W103 V1, W128, W213 and W309 G2
already error on it. It is counted here as ``routed_missing_viewbox`` census so
the compound law can be reported without a duplicate error.

Laws (schema ``l3-portfolio/svg-path-complexity/v1``)
----------------------------------------------------
  P1 path_command_excess     [error]    a ``<path>`` whose ``d`` data holds more
       than ``--max-commands`` (default 800) drawing commands. Each command is
       one curve/line the renderer must tessellate; matplotlib and design-tool
       exports routinely emit thousands when a shape should be a handful of
       primitives. Threshold is a knob because "too many" is a rendering-cost
       judgement, not a spec constant.
  P2 heavy_path_unscalable   [error]    P1 fired AND the owning ``<svg>`` root
       declares no ``viewBox``: the expensive asset is also pinned to authored
       pixels. Nobody files the compound today — W309 G2 needs an absolute
       width/height, which a ``d``-only asset does not have.
  T1 redundant_transform     [error]    a ``transform`` attribute whose every
       function is the identity (``translate(0 0)``, ``scale(1)``,
       ``rotate(0)``, ``matrix(1 0 0 1 0 0)``, ``skewX(0)``) or which is empty.
       A no-op transform still creates a coordinate-system boundary: it is the
       usual residue of a hand-edited or re-exported asset and it silently
       defeats any tool that treats "has a transform" as "was repositioned"
       (``port_svg_viewbox_cli.py`` included).

Advisories (rc-neutral unless ``--strict-advisories``)
------------------------------------------------------
  A1 path_command_warn        command count above ``--warn-commands`` (default
       250) but at or under ``--max-commands``.
  A2 transform_chain_excess   one element stacking more than ``--max-transforms``
       (default 3) transform functions — usually a flattened group that should
       have been baked into the path data.
  A3 dead_path                ``<path>`` with an empty or whitespace-only ``d``
       (or no ``d`` at all): renders nothing, still costs a DOM node.
  A4 unparsed_transform       a transform function this CLI cannot classify
       (unknown name or non-numeric arguments). Census, never an error: the
       gate refuses to guess that an unfamiliar transform is a no-op.

Parsing contract (pinned by tests, not assumed)
-----------------------------------------------
* ``/* ... */`` CSS comments and ``<!-- ... -->`` blocks are blanked IN PLACE
  (newlines preserved), so line numbers stay real.
* Tags are matched by a scanner over the blanked text; attribute values are
  read with quote-aware regexes, so a ``>`` inside a quoted value does not end
  the tag early (pinned).
* Command counting is over ``[MmLlHhVvCcSsQqTtAaZz]`` in the ``d`` value only;
  a letter inside an ``id`` or ``aria-label`` never counts.
* Identity classification is numeric: ``rotate(360)`` and ``rotate(0)`` are
  both no-ops, ``rotate(0.0001)`` is not.
* Inline ``<svg>`` in ``.html`` is in scope; line numbers are absolute in the
  HTML file. Standalone ``.svg`` files are in scope. Nothing else is opened.

rc: 0 clean (advisories only) | 1 any P1/P2/T1 error, or any advisory under
``--strict-advisories`` | 2 usage (no --root, --root not a directory, bad
knob) | 3 boundary: --root or an output path is or is under a protected tree,
refused before any read; the path is never echoed.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/svg-path-complexity/v1"
VERSION = "1.0.0"

DEFAULT_MAX_COMMANDS = 800
DEFAULT_WARN_COMMANDS = 250
DEFAULT_MAX_TRANSFORMS = 3

PROTECTED = ("/home/jonathon/ZWork", "/home/jonathon/Probate")

PATH_CMD_RE = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]")
CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
TAG_RE = re.compile(r"<([A-Za-z][A-Za-z0-9:-]*)((?:\"[^\"]*\"|'[^']*'|[^>\"'])*)>", re.S)
ATTR_RE = re.compile(r"([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)")
TRANSFORM_FN_RE = re.compile(r"([A-Za-z][A-Za-z0-9]*)\s*\(([^)]*)\)")
NUM_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


# --------------------------------------------------------------------------
# blanking / scanning
# --------------------------------------------------------------------------
def blank(text: str) -> str:
    """Replace comment bytes with spaces, preserving newlines and offsets."""
    def sub(m: re.Match) -> str:
        return "".join("\n" if ch == "\n" else " " for ch in m.group(0))
    out = CSS_COMMENT_RE.sub(sub, text)
    return HTML_COMMENT_RE.sub(sub, out)


def line_of(text: str, off: int) -> int:
    return text.count("\n", 0, off) + 1


def attrs_of(tag_body: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for m in ATTR_RE.finditer(tag_body):
        val = m.group(2)
        if len(val) >= 2 and val[0] in "\"'" and val[-1] == val[0]:
            val = val[1:-1]
        out.setdefault(m.group(1).lower(), val)
    return out


def elements(text: str) -> List[Tuple[str, Dict[str, str], int, int]]:
    """(tagname, attrs, line, offset) for every tag in blanked text."""
    b = blank(text)
    res = []
    for m in TAG_RE.finditer(b):
        res.append((m.group(1).lower(), attrs_of(m.group(2)), line_of(b, m.start()), m.start()))
    return res


# --------------------------------------------------------------------------
# transform classification
# --------------------------------------------------------------------------
def _nums(s: str) -> Optional[List[float]]:
    body = s.strip()
    if not body:
        return []
    toks = [t for t in re.split(r"[\s,]+", body) if t]
    vals: List[float] = []
    for t in toks:
        try:
            vals.append(float(t))
        except ValueError:
            return None
    return vals


def classify_transform(value: str) -> Tuple[str, int, int]:
    """Return (kind, n_functions, n_identity) where kind is one of
    ``empty`` | ``identity`` | ``effective`` | ``unparsed``."""
    if not value.strip():
        return "empty", 0, 0
    fns = TRANSFORM_FN_RE.finditer(value)
    n = 0
    ident = 0
    unknown = False
    for m in fns:
        name = m.group(1).lower()
        nums = _nums(m.group(2))
        n += 1
        if nums is None:
            unknown = True
            continue
        is_id = False
        if name == "translate":
            is_id = len(nums) >= 1 and all(abs(v) < 1e-12 for v in nums[:2])
        elif name == "scale":
            is_id = len(nums) >= 1 and all(abs(v - 1.0) < 1e-12 for v in nums[:2])
        elif name in ("rotate", "skewx", "skewy"):
            is_id = len(nums) >= 1 and abs(nums[0] % 360.0) < 1e-12
        elif name == "matrix":
            is_id = (len(nums) == 6
                     and abs(nums[0] - 1) < 1e-12 and abs(nums[1]) < 1e-12
                     and abs(nums[2]) < 1e-12 and abs(nums[3] - 1) < 1e-12
                     and abs(nums[4]) < 1e-12 and abs(nums[5]) < 1e-12)
        else:
            unknown = True  # unknown function name: never assume a no-op
            continue
        if is_id:
            ident += 1
    if n == 0 or unknown:
        return "unparsed", n, ident
    if ident == n:
        return "identity", n, ident
    return "effective", n, ident


# --------------------------------------------------------------------------
# audit
# --------------------------------------------------------------------------
def audit_file(path: Path, root: Path, opts) -> Tuple[List[dict], dict]:
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return [], {"file": label(path, root), "read_error": str(exc.__class__.__name__)}
    try:
        label_s = label(path, root)
    except ValueError:
        label_s = path.name
    findings: List[dict] = []
    census = {
        "file": label_s,
        "svg_roots": 0,
        "paths": 0,
        "paths_with_d": 0,
        "command_total": 0,
        "max_commands": 0,
        "elements_with_transform": 0,
        "identity_transforms": 0,
        "unparsed_transforms": 0,
        "routed_missing_viewbox": 0,
    }
    roots: List[Tuple[int, bool]] = []  # (offset, has_viewbox) innermost-last
    for tag, at, line, off in elements(raw):
        if tag == "svg":
            census["svg_roots"] += 1
            has_vb = bool(at.get("viewbox", "").strip())
            if not has_vb:
                census["routed_missing_viewbox"] += 1
            roots.append((off, has_vb))
        if "transform" in at:
            census["elements_with_transform"] += 1
            kind, nfn, nident = classify_transform(at["transform"])
            if kind == "unparsed":
                census["unparsed_transforms"] += 1
                findings.append({
                    "law": "A4", "rule": "unparsed_transform", "severity": "advisory",
                    "file": label_s, "line": line, "element": tag,
                    "detail": f"transform={at['transform'][:60]!r} not classifiable",
                })
                continue
            if kind in ("identity", "empty"):
                census["identity_transforms"] += 1
                findings.append({
                    "law": "T1", "rule": "redundant_transform", "severity": "error",
                    "file": label_s, "line": line, "element": tag,
                    "detail": (f"{kind} transform {at['transform'][:60]!r} — a no-op still "
                               "creates a coordinate-system boundary"),
                })
            if nfn > opts.max_transforms:
                findings.append({
                    "law": "A2", "rule": "transform_chain_excess", "severity": "advisory",
                    "file": label_s, "line": line, "element": tag,
                    "detail": f"{nfn} transform functions stacked (max {opts.max_transforms})",
                })
        if tag != "path":
            continue
        census["paths"] += 1
        d = at.get("d", "")
        if not d.strip():
            findings.append({
                "law": "A3", "rule": "dead_path", "severity": "advisory",
                "file": label_s, "line": line, "element": "path",
                "detail": "path with no usable d data renders nothing",
            })
            continue
        census["paths_with_d"] += 1
        ncmd = len(PATH_CMD_RE.findall(d))
        census["command_total"] += ncmd
        census["max_commands"] = max(census["max_commands"], ncmd)
        if ncmd > opts.max_commands:
            findings.append({
                "law": "P1", "rule": "path_command_excess", "severity": "error",
                "file": label_s, "line": line, "element": "path",
                "detail": f"{ncmd} drawing commands (max {opts.max_commands})",
            })
            owner = [r for r in roots if r[0] <= off]
            if owner and not owner[-1][1]:
                findings.append({
                    "law": "P2", "rule": "heavy_path_unscalable", "severity": "error",
                    "file": label_s, "line": line, "element": "path",
                    "detail": (f"{ncmd} commands inside an svg root with no viewBox "
                               "(viewBox presence routed to W103 V1/W128/W213/W309 G2)"),
                })
        elif ncmd > opts.warn_commands:
            findings.append({
                "law": "A1", "rule": "path_command_warn", "severity": "advisory",
                "file": label_s, "line": line, "element": "path",
                "detail": f"{ncmd} drawing commands (warn {opts.warn_commands})",
            })
    return findings, census


def label(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def protected(p: Path) -> bool:
    s = os.path.realpath(str(p))
    return any(s == pr or s.startswith(pr + os.sep) for pr in PROTECTED)


def atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def collect(root: Path, includes: List[str], excludes: List[str]) -> List[Path]:
    import fnmatch
    out = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in (".svg", ".html", ".htm"):
            continue
        rel = p.relative_to(root).as_posix()
        if includes and not any(fnmatch.fnmatch(rel, g) for g in includes):
            continue
        if any(fnmatch.fnmatch(rel, g) for g in excludes):
            continue
        out.append(p)
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="SVG path-data complexity + redundant transform gate")
    ap.add_argument("--root", action="append", default=None, help="scan root (repeatable)")
    ap.add_argument("--include", action="append", default=[])
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--max-commands", type=int, default=DEFAULT_MAX_COMMANDS)
    ap.add_argument("--warn-commands", type=int, default=DEFAULT_WARN_COMMANDS)
    ap.add_argument("--max-transforms", type=int, default=DEFAULT_MAX_TRANSFORMS)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--version", action="store_true")
    args = ap.parse_args(argv)

    if args.version:
        print(f"svg_path_complexity_cli.py {VERSION} schema {SCHEMA}")
        return 0
    roots = args.root or []
    if not roots:
        print("usage: --root DIR required", file=sys.stderr)
        return 2
    if args.max_commands < 1 or args.warn_commands < 0 or args.max_transforms < 1:
        print("usage: bad knob (--max-commands>=1, --warn-commands>=0, --max-transforms>=1)",
              file=sys.stderr)
        return 2
    if args.warn_commands > args.max_commands:
        print("usage: --warn-commands must not exceed --max-commands", file=sys.stderr)
        return 2

    root_paths: List[Path] = []
    for r in roots:
        rp = Path(r)
        if protected(rp):
            print("refused: protected tree", file=sys.stderr)
            return 3
        if not rp.is_dir():
            print("usage: --root is not a directory", file=sys.stderr)
            return 2
        root_paths.append(rp)
    for out in (args.json_out, args.md_out):
        if out and protected(Path(out)):
            print("refused: protected tree", file=sys.stderr)
            return 3

    findings: List[dict] = []
    census: List[dict] = []
    files: List[str] = []
    for rp in root_paths:
        for f in collect(rp, args.include, args.exclude):
            fs, cs = audit_file(f, rp, args)
            findings.extend(fs)
            census.append(cs)
            files.append(cs["file"])
    findings.sort(key=lambda f: (f["file"], f["line"], f["law"], f["detail"]))
    errors = [f for f in findings if f["severity"] == "error"]
    advisories = [f for f in findings if f["severity"] == "advisory"]
    totals = {
        "files": len(files),
        "svg_roots": sum(c["svg_roots"] for c in census),
        "paths": sum(c["paths"] for c in census),
        "paths_with_d": sum(c["paths_with_d"] for c in census),
        "command_total": sum(c["command_total"] for c in census),
        "max_commands": max([c["max_commands"] for c in census] or [0]),
        "elements_with_transform": sum(c["elements_with_transform"] for c in census),
        "identity_transforms": sum(c["identity_transforms"] for c in census),
        "unparsed_transforms": sum(c["unparsed_transforms"] for c in census),
        "routed_missing_viewbox": sum(c["routed_missing_viewbox"] for c in census),
    }
    payload = {
        "schema": SCHEMA,
        "version": VERSION,
        "options": {
            "max_commands": args.max_commands,
            "warn_commands": args.warn_commands,
            "max_transforms": args.max_transforms,
            "strict_advisories": args.strict_advisories,
            "include": sorted(args.include),
            "exclude": sorted(args.exclude),
        },
        "counts": totals,
        "errors": len(errors),
        "advisories": len(advisories),
        "findings": findings,
        "documents": census,
    }
    js = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if args.json_out:
        atomic_write(Path(args.json_out), js)
    if args.md_out:
        md = ["# SVG path-complexity + redundant-transform audit", "",
              f"schema `{SCHEMA}` v{VERSION}", "",
              f"- files: {totals['files']} | svg roots: {totals['svg_roots']} | "
              f"paths: {totals['paths']} (with d: {totals['paths_with_d']})",
              f"- commands total: {totals['command_total']} | max per path: "
              f"{totals['max_commands']} (max {args.max_commands}, warn {args.warn_commands})",
              f"- transform elements: {totals['elements_with_transform']} | identity: "
              f"{totals['identity_transforms']} | unparsed: {totals['unparsed_transforms']}",
              f"- routed viewBox-missing roots (W103/W128/W213/W309): "
              f"{totals['routed_missing_viewbox']}",
              f"- errors: {len(errors)} | advisories: {len(advisories)}", ""]
        if findings:
            md += ["| file | line | law | rule | detail |", "|---|---|---|---|---|"]
            for f in findings:
                md.append(f"| {f['file']} | {f['line']} | {f['law']} | {f['rule']} | "
                          f"{f['detail'].replace('|', '/')} |")
        else:
            md.append("_no findings_")
        atomic_write(Path(args.md_out), "\n".join(md) + "\n")
    if args.json:
        sys.stdout.write(js)
    elif not args.quiet:
        for f in findings:
            print(f"{f['severity']:8} {f['law']} {f['file']}:{f['line']} {f['rule']} — {f['detail']}")
        print(f"files={totals['files']} paths={totals['paths']} "
              f"max_commands={totals['max_commands']} errors={len(errors)} "
              f"advisories={len(advisories)}")
    if errors:
        return 1
    if advisories and args.strict_advisories:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
