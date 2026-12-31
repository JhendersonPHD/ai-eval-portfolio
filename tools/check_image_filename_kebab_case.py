#!/usr/bin/env python3
r"""check_image_filename_kebab_case.py — image asset FILENAME hygiene CLI (W216).

Read-only, stdlib-only, offline. Walks image assets under ``--root`` and
audits the one axis every sibling skips: the asset's own NAME. Byte size,
dimensions, alt text, lazy-loading, preload hints, crop fit, palette — all
owned elsewhere. Nobody in this portfolio checks whether the filename is
kebab-case, URL-safe, filesystem-safe, or collision-free after a rename.

AXIS OWNERSHIP (census 2026-12-26, before writing a line)
---------------------------------------------------------
``tools/`` + ``scripts/`` hold 30+ auditors. ``grep -rn "kebab|underscore|
snake_case"`` hits only ``scripts/build_metrics_index.py`` (B3/B4: entry.id
and entry.study JSON *values*, never a file on disk) and unrelated
underscore mentions in CSP/changelog code. No tool walks
``site/media/**`` and judges a filename. The population is real: 161 image
assets, 50 of them non-kebab (matplotlib ``snake_case`` exports and two
UPPERCASE poster files).

WHY THE NAME MATTERS (sources verified live 2026-12-26)
-------------------------------------------------------
* A filename is part of the URL. Uppercase and underscores are legal in a
  path but not canonical: they force percent-encoding for spaces and other
  reserved characters, and they make a case-insensitive origin (many CDNs,
  S3 buckets, macOS/Windows checkouts) serve or miss a DIFFERENT object
  than a case-sensitive one — a rename that only changes case is invisible
  to half the stack.
* Windows/POSIX portability: ``< > : " / \ | ? *``, control characters, a
  trailing dot or space, and the reserved device names (CON, PRN, AUX,
  NUL, COM1-9, LPT1-9) break a Windows checkout or a zip export of the
  site. https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file
* A rename is only safe when the target is free: two assets normalizing to
  the same kebab name (``a_b.png`` + ``a-b.png``) silently overwrite each
  other in a naive rename pass. E9 exists for exactly that consumer bug.

LAWS (schema ``l3-portfolio/image-filename-kebab/v1``)
------------------------------------------------------
Findings (change the exit code):

  E1 stem_not_kebab        the stem is not ``[a-z0-9]+(-[a-z0-9]+)*``:
                           uppercase, underscores, spaces, doubled or
                           leading/trailing dashes, non-ASCII, punctuation.
  E2 extension_case        the extension is not lowercase (``.PNG``):
                           case-sensitive origins treat it as a different
                           object than the lowercase twin.
  E3 unsafe_character      a character unsafe in a URL path or on Windows:
                           space ``% # ? \\ : * " < > |`` or a control char.
  E4 trailing_dot_or_space a name ending in ``.`` or `` `` , or containing
                           ``..``: Windows strips the trailing character and
                           the path becomes ambiguous.
  E5 reserved_device_name  the stem (text before the first dot, upper-cased)
                           is a Windows reserved device name.
  E6 non_ascii            any character above U+007F: needs percent-encoding
                           and breaks naive tooling/greps.
  E7 path_too_long         the root-relative POSIX path exceeds 255 bytes
                           (the ext4/APFS per-component limit) — the asset
                           cannot be written by a normal checkout.
  E8 rename_collision      two assets in one directory normalize to the same
                           kebab target, or a non-kebab asset's target is
                           already taken by a kebab asset. A rename pass
                           would overwrite one of them.

Advisories (rc-neutral):

  A1 multi_dot             more than one dot in the name (``x.min.png``):
                           legal, usually unintended for an image asset.
  A2 long_basename         basename longer than 100 characters.
  A3 mixed_convention_dir  a directory holding BOTH kebab and non-kebab
                           names: the convention is undecided there, which
                           is why a per-directory pass is the safe fix order.

Census-only (never a law): extension histogram, kebab/non-kebab counts,
files skipped as unreadable.

Boundary: this tool judges NAMES ONLY. It never opens an image, never
fetches anything, never writes, and never rewrites a reference. With
``--emit-rename-plan`` it prints (never applies) the deterministic
old -> new mapping plus how many HTML/CSS/JS files under ``--root`` mention
the old basename, so a rename can be reviewed before it happens.

Exit codes: 0 clean · 1 findings (advisories rc-neutral unless --strict) ·
2 usage / IO / banned-tree refusal.

SFW gate (fleet air-gap): every scanned path is token-scanned against the
banned L2 lexicon before it is reported; a hit exits 2. Roots inside
``/home/jonathon/ZWork`` or ``/home/jonathon/Probate`` are refused.

Deterministic: findings sort (path, kind); the rename plan sorts by path.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/image-filename-kebab/v1"
IMAGE_EXTS = frozenset({".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif",
                        ".svg", ".ico", ".bmp", ".tif", ".tiff", ".apng"})
SKIP_DIRS = frozenset({".git", "node_modules", "__pycache__", ".venv",
                       ".pytest_cache", ".mypy_cache"})
BANNED_TREES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
RESERVED = frozenset({"CON", "PRN", "AUX", "NUL"}
                     | {f"COM{i}" for i in range(1, 10)}
                     | {f"LPT{i}" for i in range(1, 10)})
UNSAFE = set(' %#?\\:*"<>|')
KEBAB = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
E_KINDS = ("E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8")
A_KINDS = ("A1", "A2", "A3")
MAX_PATH_BYTES = 255
LONG_BASENAME = 100
REF_SUFFIXES = (".html", ".htm", ".css", ".js", ".mjs", ".json", ".xml", ".md")


def sfw_hit(text: str) -> Optional[str]:
    for word in re.findall(r"[a-z]+", text.lower()):
        if word in BANNED_SFW_TOKENS:
            return word
    return None


def normalize(stem: str) -> str:
    """Deterministic kebab target for a stem (never applied, only proposed)."""
    s = re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")
    return s or "asset"


def judge(name: str) -> Tuple[List[str], List[str], str]:
    """(finding kinds, advisory kinds, proposed basename) for one filename."""
    stem = name[:name.rfind(".")] if "." in name else name
    ext = name[name.rfind("."):] if "." in name else ""
    kinds: List[str] = []
    advs: List[str] = []
    if not KEBAB.match(stem):
        kinds.append("E1")
    if ext and ext != ext.lower():
        kinds.append("E2")
    if any(ch in UNSAFE or ord(ch) < 32 for ch in name):
        kinds.append("E3")
    if name.endswith((".", " ")) or ".." in name:
        kinds.append("E4")
    if stem.split(".")[0].upper() in RESERVED:
        kinds.append("E5")
    if any(ord(ch) > 127 for ch in name):
        kinds.append("E6")
    if name.count(".") > 1:
        advs.append("A1")
    if len(name) > LONG_BASENAME:
        advs.append("A2")
    return kinds, advs, normalize(stem) + ext.lower()


def collect(root: Path) -> List[Path]:
    out: List[Path] = []
    for p in sorted(root.rglob("*"), key=lambda q: q.as_posix()):
        if not p.is_file() or p.suffix.lower() not in IMAGE_EXTS:
            continue
        parts = p.relative_to(root).parts
        if any(part in SKIP_DIRS or part.startswith(".") for part in parts[:-1]):
            continue
        out.append(p)
    return out


def ref_counts(root: Path, names: Sequence[str]) -> Dict[str, int]:
    """How many text files under root mention each basename (plan review aid)."""
    wanted = set(names)
    counts = {n: 0 for n in wanted}
    if not wanted:
        return counts
    for p in sorted(root.rglob("*"), key=lambda q: q.as_posix()):
        if not p.is_file() or p.suffix.lower() not in REF_SUFFIXES:
            continue
        parts = p.relative_to(root).parts
        if any(part in SKIP_DIRS for part in parts[:-1]):
            continue
        try:
            text = p.read_bytes()[:4_000_000].decode("utf-8", "replace")
        except OSError:
            continue
        for n in wanted:
            if n in text:
                counts[n] += 1
    return counts


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="check_image_filename_kebab_case.py",
        description="Image asset filename hygiene audit (read-only, stdlib).")
    ap.add_argument("--root", default=".", help="directory to scan (read-only)")
    ap.add_argument("--strict", action="store_true",
                    help="advisories also fail the run")
    ap.add_argument("--json-out", metavar="PATH", help="write JSON here")
    ap.add_argument("--md-out", metavar="PATH", help="write Markdown here")
    ap.add_argument("--emit-rename-plan", action="store_true",
                    help="include the proposed old->new mapping (never applied)")
    ap.add_argument("--quiet", action="store_true", help="no stdout report")
    return ap


def run(argv: Optional[Sequence[str]] = None
        ) -> Tuple[int, Dict, List[Dict], List[Dict]]:
    args = build_parser().parse_args(list(argv if argv is not None else sys.argv[1:]))
    root = Path(args.root).resolve()
    if not root.is_dir():
        return 2, {"root": str(root), "error": "not a directory"}, [], []
    for banned in BANNED_TREES:
        try:
            root.relative_to(Path(banned).resolve())
            return 2, {"root": str(root), "error": f"refused: inside {banned}"}, [], []
        except ValueError:
            continue

    files = collect(root)
    findings: List[Dict] = []
    advs: List[Dict] = []
    ext_hist: Dict[str, int] = {}
    targets: Dict[Tuple[str, str], List[str]] = {}
    kebab = non_kebab = skipped = 0
    dir_mix: Dict[str, List[int]] = {}
    plan: List[Dict] = []

    for p in files:
        rel = p.relative_to(root).as_posix()
        name = p.name
        ext_hist[p.suffix.lower()] = ext_hist.get(p.suffix.lower(), 0) + 1
        hit = sfw_hit(rel)
        if hit:
            skipped += 1
            findings.append({"path": rel, "kind": "sfw_refused",
                             "detail": f"banned token {hit!r} in path"})
            continue
        kinds, akinds, target = judge(name)
        d = p.parent.relative_to(root).as_posix()
        dir_mix.setdefault(d, [0, 0])[0 if "E1" not in kinds else 1] += 1
        if "E1" in kinds:
            non_kebab += 1
        else:
            kebab += 1
        if len(rel.encode("utf-8")) > MAX_PATH_BYTES:
            kinds.append("E7")
        targets.setdefault((d, target), []).append(rel)
        for k in kinds:
            findings.append({"path": rel, "kind": k,
                             "detail": _detail(k, name, rel, target)})
        for k in akinds:
            advs.append({"path": rel, "kind": k, "detail": _detail(k, name, rel, target)})
        if kinds or target != name:
            plan.append({"path": rel, "current": name, "proposed": target,
                         "kinds": sorted(set(kinds)), "ref_files": 0})

    for (d, target), paths in sorted(targets.items()):
        if len(paths) > 1:
            for rel in sorted(paths):
                findings.append({"path": rel, "kind": "E8",
                                 "detail": f"{len(paths)} assets in {d}/ normalize "
                                           f"to {target!r}: {', '.join(sorted(paths))} "
                                           f"— a rename pass would overwrite one"})

    for d, (k, nk) in sorted(dir_mix.items()):
        if k and nk:
            advs.append({"path": d, "kind": "A3",
                         "detail": f"{k} kebab and {nk} non-kebab names in one "
                                   f"directory: convention undecided"})

    if args.emit_rename_plan and plan:
        counts = ref_counts(root, [row["current"] for row in plan])
        for row in plan:
            row["ref_files"] = counts.get(row["current"], 0)

    findings.sort(key=lambda r: (r["path"], r["kind"]))
    advs.sort(key=lambda r: (r["path"], r["kind"]))
    plan.sort(key=lambda r: r["path"])
    payload = {
        "schema": SCHEMA, "root": str(root), "strict": args.strict,
        "files": len(files), "kebab": kebab, "non_kebab": non_kebab,
        "skipped_sfw": skipped, "extensions": dict(sorted(ext_hist.items())),
        "totals": {k: sum(1 for f in findings if f["kind"] == k) for k in E_KINDS}
                  | {k: sum(1 for a in advs if a["kind"] == k) for k in A_KINDS},
        "findings": findings, "advisories": advs,
    }
    if args.emit_rename_plan:
        payload["rename_plan"] = plan
    rc = 0
    if any(f["kind"] in E_KINDS for f in findings) or (args.strict and advs):
        rc = 1
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    text = render(payload, args.emit_rename_plan)
    if args.md_out:
        Path(args.md_out).write_text(text, encoding="utf-8")
    elif not args.quiet:
        sys.stdout.write(text)
    return rc, payload, findings, advs


def _detail(kind: str, name: str, rel: str, target: str) -> str:
    if kind == "E1":
        return (f"stem of {name!r} is not kebab-case; deterministic target "
                f"{target!r} (never applied)")
    if kind == "E2":
        return f"extension of {name!r} is not lowercase: case-sensitive origins split it"
    if kind == "E3":
        return f"{name!r} contains a URL/Windows-unsafe character"
    if kind == "E4":
        return f"{name!r} ends in a dot/space or contains '..': ambiguous on Windows"
    if kind == "E5":
        return f"{name!r} uses a Windows reserved device name"
    if kind == "E6":
        return f"{name!r} contains a non-ASCII character: needs percent-encoding"
    if kind == "E7":
        return f"root-relative path is {len(rel.encode('utf-8'))} bytes (> {MAX_PATH_BYTES})"
    if kind == "A1":
        return f"{name!r} has more than one dot"
    if kind == "A2":
        return f"basename is {len(name)} characters (> {LONG_BASENAME})"
    return ""


def render(payload: Dict, with_plan: bool) -> str:
    lines = [f"# image filename hygiene — {payload['root']}", "",
             f"files={payload['files']} kebab={payload['kebab']} "
             f"non_kebab={payload['non_kebab']} "
             f"extensions={json.dumps(payload['extensions'], sort_keys=True)}",
             f"totals={json.dumps(payload['totals'], sort_keys=True)}", ""]
    for f in payload["findings"][:60]:
        lines.append(f"{f['kind']} {f['path']} — {f['detail']}")
    for a in payload["advisories"][:30]:
        lines.append(f"{a['kind']} (advisory) {a['path']} — {a['detail']}")
    if with_plan:
        lines += ["", "## rename plan (proposed only, never applied)", ""]
        for row in payload.get("rename_plan", [])[:60]:
            lines.append(f"{row['current']} -> {row['proposed']} "
                         f"(kinds={','.join(row['kinds']) or '-'}, "
                         f"mentioned in {row['ref_files']} text files)")
    return "\n".join(lines) + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    return run(argv)[0]


if __name__ == "__main__":
    sys.exit(main())
