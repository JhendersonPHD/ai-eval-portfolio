#!/usr/bin/env python3
"""asset_weight_budget.py — per-breakpoint asset weight budgets (JSON -> report).

Schema: ``l3-portfolio/asset-weight-budget/v1``. Pure stdlib, offline,
read-only, no clock. Scans ``--root`` for manifest JSON documents, or takes
``--only`` names.

WHY THIS EXISTS
---------------
A byte budget that is not tied to a device class is not a budget a mobile
visitor can feel. web.dev's "Your first performance budget" splits the same
site into device rows and gives each its own ceilings — Slow 3G / Moto G4:
images 30 KB, total ~170 KB; Slow 4G / Moto G4: images 50 KB, total ~345 KB;
WiFi / Desktop: images 250 KB, total ~750 KB — and warns that "the median page
weight on both desktop and mobile is over 1MB according to the HTTP Archive
data", so a budget must aim well below the median
(<https://web.dev/articles/your-first-performance-budget>). The Web Almanac
Page Weight chapter (<https://almanac.httparchive.org/en/2024/page-weight>)
reports request counts per device, not per-device byte ceilings. This tool
machine-checks the per-breakpoint half of that table on a local media manifest.

WHAT THIS DOES NOT DUPLICATE
----------------------------
* ``tools/check_img_srcset_ladder.py`` (W220) audits srcset ladder GEOMETRY:
  rung widths, step ratios, bottom rung, duplicate rung, ``sizes`` pairing.
  It never reads a byte count.
* ``tools/route_weight_budget.py`` (W192) checks a declared manifest against
  per-KIND ceilings and one per-route total. It has no breakpoint dimension.
* ``tools/check_site_size_budget.py`` measures real text-family bytes on disk.
  No device class.
* ``tools/og_image_budget.py`` (W353) owns the open-graph aspect + one cap.
* ``tools/video_poster_budget.py`` (W347) owns MP4/poster metadata budgets.
* ``tools/asset_manifest.py`` (W455) inventories a tree. No budgets.
The open axis is: the SAME asset set budgeted per BREAKPOINT, with the
narrower class required to actually ship a lighter variant.

MANIFEST SHAPE
--------------
::

    {"kb_base": 1000,                     # 1000 (default) or 1024
     "breakpoints": [
       {"name": "mobile",  "max_width": 767,  "per_asset_kb": 30,  "total_kb": 170},
       {"name": "desktop", "min_width": 768,  "per_asset_kb": 250, "total_kb": 750}],
     "assets": [
       {"id": "hero",
        "variants": [
          {"breakpoint": "mobile",  "file": "hero-480.avif",  "bytes": 24000},
          {"breakpoint": "desktop", "file": "hero-1200.avif", "bytes": 180000}]}]}

``assets`` may also be spelled ``media`` / ``entries`` / ``items``;
``breakpoints`` may be spelled ``viewports`` / ``devices``. Budgets may be
declared in KB (``per_asset_kb`` / ``total_kb``) or bytes (``per_asset_bytes`` /
``total_bytes``) but never both for the same ceiling.

LAWS (schema ``l3-portfolio/asset-weight-budget/v1``)
----------------------------------------------------
Errors (exit 1):

  E2 ``bytes_invalid``          a variant's ``bytes`` is missing, non-numeric,
                                a bool, negative, NaN or infinite.
  E3 ``budget_invalid``         a ceiling is non-numeric, non-positive, or
                                declared in BOTH KB and bytes for one ceiling.
  E4 ``budget_exceeded``        a variant's bytes exceed its breakpoint's
                                per-asset ceiling, or a breakpoint's summed
                                bytes exceed its total ceiling. Compared
                                EXACTLY (Fraction), never on a rounded KB.
  E5 ``variant_missing``        an asset declares no variant for a declared
                                breakpoint, so that class silently ships
                                whatever the markup falls back to.
  E6 ``breakpoint_unknown``     a variant names a breakpoint the manifest
                                never declares.
  E7 ``variant_duplicate``      two variants of one asset claim the same
                                breakpoint; which file ships is undefined.
  E8 ``variant_not_smaller``    an ordered (narrower, wider) breakpoint pair
                                where the narrower variant declares a
                                DIFFERENT file yet is not lighter. Only fires
                                on different files: the same file in both
                                classes is advisory A6, not an error.
  E9 ``file_size_mismatch``     with ``--assets-root``, the real file size
                                disagrees with the declared ``bytes``. A
                                manifest that lies about its own weights
                                cannot be budgeted.
  E10 ``file_outside_root``     a variant ``file`` is absolute or escapes
                                ``--assets-root``; refused, never read.

Advisories (exit 0 unless ``--strict-advisories``):

  A1 ``near_budget``            bytes reach ``--near-pct`` (default 90) of a
                                ceiling without exceeding it.
  A2 ``budget_undeclared``      a breakpoint declares neither a per-asset nor
                                a total ceiling; its weight is unbudgeted.
  A3 ``file_missing``           with ``--assets-root``, the declared file is
                                not on disk. No budget verdict is possible.
  A4 ``budget_inverted``        a narrower breakpoint's ceiling is larger than
                                a wider one's — almost always swapped keys.
  A5 ``breakpoint_unorderable`` a breakpoint declares neither ``max_width`` nor
                                ``min_width``, so no narrow/wide relation can
                                be derived. Pairs involving it are skipped,
                                never guessed.
  A6 ``shared_variant``         one file is declared for two breakpoints: the
                                responsive variant does not exist, though the
                                per-class budgets still apply.

Reported, never a finding: per-breakpoint ``total_bytes``, ``headroom_bytes``,
``assets`` count, and the resolved ``kb_base``.

ORDERING IS DERIVED, NEVER ASSUMED
----------------------------------
Breakpoints are ordered narrow -> wide by ``max_width`` when present, else
``min_width``; ties keep declaration order. A breakpoint with neither is
unorderable (A5) and is excluded from E8/A4 rather than placed arbitrarily.

KB BASE IS EXPLICIT
-------------------
``kb_base`` comes from the manifest, else ``--kb-base``, else 1000. A base
other than 1000 or 1024 is E3. Budgets are converted to exact Fractions once
and every comparison is made in bytes, so a 30720-byte asset is inside a
30 KB budget at base 1024 and outside it at base 1000 — the report prints the
base it used so that verdict is auditable.

Exit codes: 0 clean (advisories pass unless ``--strict-advisories``), 1 any
error (or any advisory under ``--strict-advisories``), 2 input law (missing
root, unreadable file, unparseable JSON, bad flag), 3 refused: a path inside
a protected archive is rejected before it is read.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

SCHEMA = "l3-portfolio/asset-weight-budget/v1"
VERSION = "1.0.0"

BANNED_TREES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
KB_BASES = (1000, 1024)

BREAKPOINT_KEYS = ("breakpoints", "viewports", "devices")
ASSET_KEYS = ("assets", "media", "entries", "items")
VARIANT_KEYS = ("variants", "renditions", "sources")
PER_ASSET_KB = ("per_asset_kb", "asset_kb", "max_asset_kb")
PER_ASSET_BYTES = ("per_asset_bytes", "asset_bytes", "max_asset_bytes")
TOTAL_KB = ("total_kb", "page_kb", "max_total_kb")
TOTAL_BYTES = ("total_bytes", "page_bytes", "max_total_bytes")
WIDTH_MAX = ("max_width", "max_viewport", "upto")
WIDTH_MIN = ("min_width", "min_viewport", "from")

PRUNE_DIRS = {"node_modules", "__pycache__", ".git", "venv", ".venv"}
MANIFEST_GLOBS = ("*manifest*.json", "*budget*.json", "*weight*.json",
                  "*breakpoint*.json", "*example*.json")


class InputError(Exception):
    """Bad usage: missing root, unreadable file, unparseable JSON, bad flag."""


def _finding(law, key, detail, count=1):
    severity = "advisory" if law.startswith("A") else "error"
    return {"law": law, "severity": severity, "key": key, "detail": detail,
            "count": count}


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) \
        and math.isfinite(float(value))


def _exact(value):
    """Exact Fraction for a JSON number, via its shortest decimal repr."""
    return Fraction(str(value))


def _first(mapping, keys):
    for key in keys:
        if key in mapping:
            return key, mapping[key]
    return None, None


def _parse_kb_base(doc, override):
    """Return (base, source, problem). An unusable declaration degrades to the
    default base and is reported as E3 — never silently accepted, and never
    allowed to abort the rest of the audit."""
    raw = doc.get("kb_base")
    source = "manifest"
    if override is not None:
        raw, source = override, "--kb-base"
    if raw is None:
        return 1000, "default", None
    if isinstance(raw, bool) or not isinstance(raw, int):
        return 1000, "default", f"kb_base must be an integer, got {raw!r}"
    if raw not in KB_BASES:
        return 1000, "default", (f"kb_base must be one of {KB_BASES}, got "
                                 f"{raw!r}")
    return raw, source, None


def _ceiling(breakpoint, kb_keys, byte_keys, kb_base, label, findings):
    """Return an exact byte ceiling, or None when undeclared."""
    kb_key, kb_value = _first(breakpoint, kb_keys)
    byte_key, byte_value = _first(breakpoint, byte_keys)
    if kb_key and byte_key:
        findings.append(_finding(
            "E3", kb_key,
            f"breakpoint {breakpoint.get('name')!r}: {label} declared as both "
            f"{kb_key}={kb_value!r} and {byte_key}={byte_value!r}; exactly one "
            "unit may be declared"))
        return None
    if byte_key:
        if not _is_number(byte_value) or float(byte_value) <= 0:
            findings.append(_finding(
                "E3", byte_key,
                f"breakpoint {breakpoint.get('name')!r}: {label} {byte_key}="
                f"{byte_value!r} must be a positive number"))
            return None
        return _exact(byte_value)
    if kb_key:
        if not _is_number(kb_value) or float(kb_value) <= 0:
            findings.append(_finding(
                "E3", kb_key,
                f"breakpoint {breakpoint.get('name')!r}: {label} {kb_key}="
                f"{kb_value!r} must be a positive number"))
            return None
        return _exact(kb_value) * kb_base
    return None


def _order_key(breakpoint, index):
    """(width, declaration_index) or None when no geometry is declared."""
    _, max_width = _first(breakpoint, WIDTH_MAX)
    _, min_width = _first(breakpoint, WIDTH_MIN)
    width = max_width if _is_number(max_width) else (
        min_width if _is_number(min_width) else None)
    if width is None:
        return None
    return (float(width), index)


def _resolve_file(assets_root, declared):
    """Return (path, error) where error is None, 'outside' or 'missing'."""
    if not declared:
        return None, None
    candidate = Path(declared)
    if candidate.is_absolute():
        return None, "outside"
    root = assets_root.resolve()
    target = (root / candidate).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return None, "outside"
    if not target.is_file():
        return None, "missing"
    return target, None


def _detect(doc):
    """Return (breakpoints, breakpoints_key, assets, assets_key) or None."""
    if not isinstance(doc, dict):
        return None
    bp_key, breakpoints = _first(doc, BREAKPOINT_KEYS)
    asset_key, assets = _first(doc, ASSET_KEYS)
    if not bp_key or not asset_key:
        return None
    if not isinstance(breakpoints, list) or not breakpoints:
        return None
    if not all(isinstance(bp, dict) and bp.get("name") for bp in breakpoints):
        return None
    if not isinstance(assets, list) or not assets:
        return None
    if not all(isinstance(asset, dict) for asset in assets):
        return None
    return breakpoints, bp_key, assets, asset_key


def lint_document(doc, assets_root=None, kb_base=None, near_pct=90.0):
    """Audit one manifest document. Returns a record dict."""
    detected = _detect(doc)
    if detected is None:
        return {"format": "json", "in_scope": False, "assets": 0,
                "variants": 0, "findings": []}
    breakpoints, bp_key, assets, asset_key = detected
    findings = []

    base, base_source, base_problem = _parse_kb_base(doc, kb_base)
    if base_problem is not None:
        findings.append(_finding(
            "E3", "kb_base",
            f"{base_problem}; falling back to base {base} for this run"))

    declared_names = []
    for index, breakpoint in enumerate(breakpoints):
        name = breakpoint["name"]
        if name in declared_names:
            findings.append(_finding(
                "E6", bp_key,
                f"breakpoint name {name!r} is declared twice (rows "
                f"{declared_names.index(name)} and {index}); a variant cannot "
                "resolve which one it means"))
        declared_names.append(name)

    per_asset = {}
    total_budget = {}
    for breakpoint in breakpoints:
        name = breakpoint["name"]
        per_asset[name] = _ceiling(breakpoint, PER_ASSET_KB, PER_ASSET_BYTES,
                                   base, "per-asset ceiling", findings)
        total_budget[name] = _ceiling(breakpoint, TOTAL_KB, TOTAL_BYTES,
                                      base, "total ceiling", findings)
        if per_asset[name] is None and total_budget[name] is None:
            findings.append(_finding(
                "A2", bp_key,
                f"breakpoint {name!r} declares neither a per-asset nor a total "
                "ceiling; its weight is unbudgeted"))

    order = []
    for index, breakpoint in enumerate(breakpoints):
        key = _order_key(breakpoint, index)
        if key is None:
            findings.append(_finding(
                "A5", bp_key,
                f"breakpoint {breakpoint['name']!r} declares neither max_width "
                "nor min_width, so no narrow/wide relation can be derived; "
                "pairs involving it are skipped"))
        else:
            order.append((key, breakpoint["name"]))
    order.sort(key=lambda pair: pair[0])
    ordered_names = [name for _, name in order]
    unorderable = {bp["name"] for bp in breakpoints} - set(ordered_names)

    totals = {name: Fraction(0) for name in declared_names}
    counted = {name: 0 for name in declared_names}
    variant_count = 0
    per_asset_rows = []

    for asset_index, asset in enumerate(assets):
        asset_id = asset.get("id", asset.get("name", f"asset#{asset_index}"))
        var_key, variants = _first(asset, VARIANT_KEYS)
        if not isinstance(variants, list) or not variants:
            findings.append(_finding(
                "E5", asset_key,
                f"asset {asset_id!r} declares no variants, so no breakpoint "
                "class has a file to budget"))
            continue

        seen = {}
        resolved = {}
        for variant_index, variant in enumerate(variants):
            if not isinstance(variant, dict):
                findings.append(_finding(
                    "E2", var_key or asset_key,
                    f"asset {asset_id!r} variant {variant_index} is not an "
                    "object"))
                continue
            variant_count += 1
            bp_name = variant.get("breakpoint", variant.get("device"))
            if bp_name not in totals:
                findings.append(_finding(
                    "E6", "breakpoint",
                    f"asset {asset_id!r} variant {variant_index} names "
                    f"breakpoint {bp_name!r}, which the manifest does not "
                    "declare"))
                continue
            if bp_name in seen:
                findings.append(_finding(
                    "E7", "breakpoint",
                    f"asset {asset_id!r} declares breakpoint {bp_name!r} twice "
                    f"(variants {seen[bp_name]} and {variant_index}); which "
                    "file ships is undefined"))
                continue
            seen[bp_name] = variant_index

            raw = variant.get("bytes", variant.get("size_bytes"))
            if not _is_number(raw) or float(raw) < 0:
                findings.append(_finding(
                    "E2", "bytes",
                    f"asset {asset_id!r} breakpoint {bp_name!r}: bytes="
                    f"{raw!r} must be a non-negative finite number"))
                continue
            size = _exact(raw)
            resolved[bp_name] = (size, variant.get("file"))

            if assets_root is not None:
                target, problem = _resolve_file(assets_root, variant.get("file"))
                if problem == "outside":
                    findings.append(_finding(
                        "E10", "file",
                        f"asset {asset_id!r} breakpoint {bp_name!r}: file "
                        f"{variant.get('file')!r} escapes --assets-root; "
                        "refused, never read"))
                elif problem == "missing":
                    findings.append(_finding(
                        "A3", "file",
                        f"asset {asset_id!r} breakpoint {bp_name!r}: declared "
                        f"file {variant.get('file')!r} is not on disk, so no "
                        "budget verdict is possible"))
                elif target is not None:
                    actual = target.stat().st_size
                    if actual != int(size):
                        findings.append(_finding(
                            "E9", "bytes",
                            f"asset {asset_id!r} breakpoint {bp_name!r}: "
                            f"declared bytes={int(size)} but "
                            f"{variant.get('file')!r} is {actual} bytes on "
                            "disk"))

            ceiling = per_asset.get(bp_name)
            if ceiling is not None:
                if size > ceiling:
                    findings.append(_finding(
                        "E4", "bytes",
                        f"asset {asset_id!r} breakpoint {bp_name!r}: "
                        f"{int(size)} bytes exceeds the per-asset ceiling "
                        f"{int(ceiling)} bytes ({float(ceiling):.4f} KB at base "
                        f"{base})"))
                elif size >= ceiling * Fraction(str(near_pct)) / 100:
                    findings.append(_finding(
                        "A1", "bytes",
                        f"asset {asset_id!r} breakpoint {bp_name!r}: "
                        f"{int(size)} bytes is {float(size / ceiling * 100):.1f}"
                        f"% of the {int(ceiling)}-byte per-asset ceiling"))
            totals[bp_name] += size
            counted[bp_name] += 1
            per_asset_rows.append({"asset": asset_id, "breakpoint": bp_name,
                                   "bytes": int(size)})

        for name in declared_names:
            if name not in seen:
                findings.append(_finding(
                    "E5", "breakpoint",
                    f"asset {asset_id!r} declares no variant for breakpoint "
                    f"{name!r}, so that class silently ships whatever the "
                    "markup falls back to"))

        for narrow, wide in zip(ordered_names, ordered_names[1:]):
            if narrow == wide or narrow not in resolved or wide not in resolved:
                continue
            narrow_size, narrow_file = resolved[narrow]
            wide_size, wide_file = resolved[wide]
            if narrow_file is None or wide_file is None:
                continue  # no file evidence: cannot tell shared from distinct
            if narrow_file == wide_file:
                findings.append(_finding(
                    "A6", "file",
                    f"asset {asset_id!r}: {narrow_file!r} is declared for both "
                    f"{narrow!r} and {wide!r}; no responsive variant exists"))
            elif narrow_size >= wide_size:
                findings.append(_finding(
                    "E8", "bytes",
                    f"asset {asset_id!r}: the {narrow!r} variant "
                    f"({narrow_file!r}, {int(narrow_size)} bytes) is not "
                    f"lighter than the {wide!r} variant ({wide_file!r}, "
                    f"{int(wide_size)} bytes); the narrower class over-fetches"))

    for narrow, wide in zip(ordered_names, ordered_names[1:]):
        if narrow == wide:
            continue  # one name declared twice: E6 already reported it
        for label, table in (("per-asset", per_asset), ("total", total_budget)):
            narrow_budget, wide_budget = table.get(narrow), table.get(wide)
            if narrow_budget is None or wide_budget is None:
                continue
            if narrow_budget > wide_budget:
                findings.append(_finding(
                    "A4", "budget",
                    f"the narrower breakpoint {narrow!r} has a larger {label} "
                    f"ceiling ({int(narrow_budget)} bytes) than the wider "
                    f"{wide!r} ({int(wide_budget)} bytes) — almost always "
                    "swapped keys"))

    breakpoint_rows = []
    for name in declared_names:
        ceiling = total_budget.get(name)
        total = totals[name]
        row = {"name": name, "assets": counted[name],
               "total_bytes": int(total)}
        if ceiling is not None:
            row["total_budget_bytes"] = int(ceiling)
            row["headroom_bytes"] = int(ceiling - total)
            if total > ceiling:
                findings.append(_finding(
                    "E4", "bytes",
                    f"breakpoint {name!r}: summed {int(total)} bytes across "
                    f"{counted[name]} asset(s) exceeds the total ceiling "
                    f"{int(ceiling)} bytes ({float(ceiling):.4f} KB at base "
                    f"{base})"))
            elif total >= ceiling * Fraction(str(near_pct)) / 100:
                findings.append(_finding(
                    "A1", "bytes",
                    f"breakpoint {name!r}: {int(total)} bytes is "
                    f"{float(total / ceiling * 100):.1f}% of the "
                    f"{int(ceiling)}-byte total ceiling"))
        breakpoint_rows.append(row)

    findings.sort(key=lambda f: (f["law"], f["key"], f["detail"]))
    return {
        "format": "json",
        "in_scope": True,
        "kb_base": base,
        "kb_base_source": base_source,
        "breakpoints_key": bp_key,
        "assets_key": asset_key,
        "assets": len(assets),
        "variants": variant_count,
        "order": ordered_names,
        "unorderable": sorted(unorderable),
        "breakpoint_rows": breakpoint_rows,
        "variant_rows": per_asset_rows,
        "findings": findings,
    }


def lint_file(path, assets_root=None, kb_base=None, near_pct=90.0):
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputError(f"cannot read {path.name}: {exc}") from exc
    try:
        doc = json.loads(text)
    except ValueError as exc:
        record = {"format": "json", "in_scope": False, "assets": 0,
                  "variants": 0,
                  "findings": [_finding("E0", path.name,
                                        f"unparseable JSON: {exc}")]}
    else:
        try:
            record = lint_document(doc, assets_root, kb_base, near_pct)
        except InputError as exc:
            record = {"format": "json", "in_scope": False, "assets": 0,
                      "variants": 0,
                      "findings": [_finding("E3", "kb_base", str(exc))]}
    record = dict(record)
    record["file"] = path.name
    return record


def _manifest_paths(root, max_files):
    seen = set()
    overflow = 0
    for pattern in MANIFEST_GLOBS:
        for path in sorted(root.rglob(pattern)):
            if any(part in PRUNE_DIRS or part.startswith(".")
                   for part in path.relative_to(root).parts[:-1]):
                continue
            if not path.is_file() or path in seen:
                continue
            seen.add(path)
            if len(seen) > max_files:
                overflow += 1
    return sorted(seen)[:max_files], overflow


def _refuse_banned(path):
    resolved = str(Path(path).resolve())
    for banned in BANNED_TREES:
        if resolved == banned or resolved.startswith(banned + "/"):
            raise InputError(f"refused: {banned} is a protected archive")
    return resolved


def lint_tree(root, max_files=2000, assets_root=None, kb_base=None,
              near_pct=90.0):
    root = Path(_refuse_banned(root))
    if not root.is_dir():
        raise InputError(f"not a directory: {root}")
    if assets_root is not None:
        assets_root = Path(_refuse_banned(assets_root))
        if not assets_root.is_dir():
            raise InputError(f"--assets-root is not a directory: {assets_root}")
    paths, overflow = _manifest_paths(root, max_files)
    records = []
    for path in paths:
        try:
            records.append(lint_file(path, assets_root, kb_base, near_pct))
        except InputError as exc:
            records.append({"file": path.name, "format": "json",
                            "in_scope": False, "assets": 0, "variants": 0,
                            "findings": [_finding("E0", path.name, str(exc))]})
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "root": str(root),
        "assets_root": str(assets_root) if assets_root is not None else None,
        "counts": {
            "files": len(records),
            "in_scope": sum(1 for r in records if r["in_scope"]),
            "out_of_scope": sum(1 for r in records if not r["in_scope"]),
            "errors": sum(1 for r in records for f in r["findings"]
                          if f["severity"] == "error"),
            "advisories": sum(1 for r in records for f in r["findings"]
                              if f["severity"] == "advisory"),
            "overflow": overflow,
        },
        "files": records,
    }


def render_text(report):
    counts = report["counts"]
    lines = [f"{SCHEMA}  root={report['root']}"]
    if report["assets_root"]:
        lines.append(f"assets_root={report['assets_root']}")
    lines.append("files={files}  in_scope={in_scope}  out_of_scope={out_of_scope}"
                 "  errors={errors}  advisories={advisories}  overflow={overflow}"
                 .format(**counts))
    for record in report["files"]:
        if not record["findings"] and not record["in_scope"]:
            continue
        lines.append(f"{record['file']}  ({record['assets']} assets, "
                     f"{record['variants']} variants)")
        if record["in_scope"]:
            lines.append(f"  kb_base={record['kb_base']} "
                         f"({record['kb_base_source']})  order="
                         + " < ".join(record["order"]))
            for row in record["breakpoint_rows"]:
                ceiling = row.get("total_budget_bytes")
                suffix = (f" / {ceiling} budget, headroom "
                          f"{row['headroom_bytes']}" if ceiling is not None
                          else " (unbudgeted)")
                lines.append(f"  {row['name']}: {row['assets']} asset(s), "
                             f"{row['total_bytes']} bytes{suffix}")
        for finding in record["findings"]:
            lines.append(f"  {finding['law']} [{finding['severity']}] "
                         f"{finding['key']}: {finding['detail']}"
                         + (f" (x{finding['count']})" if finding["count"] > 1
                            else ""))
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent),
                        help="directory scanned for manifest JSON documents")
    parser.add_argument("--only", action="append", default=None,
                        help="audit only this file name (repeatable)")
    parser.add_argument("--assets-root", default=None,
                        help="directory the declared variant files live under; "
                             "enables E9/A3/E10 disk checks")
    parser.add_argument("--kb-base", type=int, default=None,
                        help="override the manifest kb_base (1000 or 1024)")
    parser.add_argument("--near-pct", type=float, default=90.0,
                        help="advisory threshold as a percentage of a ceiling")
    parser.add_argument("--json", action="store_true",
                        help="machine report on stdout")
    parser.add_argument("--strict-advisories", action="store_true",
                        help="advisories become errors (exit 1)")
    parser.add_argument("--max-files", type=int, default=2000)
    parser.add_argument("--quiet", action="store_true", help="suppress stdout")
    parser.add_argument("--version", action="store_true")
    args = parser.parse_args(argv)

    if args.version:
        print(json.dumps({"schema": SCHEMA, "version": VERSION}, sort_keys=True))
        return 0
    if args.max_files < 1:
        print("ERROR: --max-files must be >= 1", file=sys.stderr)
        return 2
    if not 0 < args.near_pct <= 100:
        print("ERROR: --near-pct must be in (0, 100]", file=sys.stderr)
        return 2
    if args.kb_base is not None and args.kb_base not in KB_BASES:
        print(f"ERROR: --kb-base must be one of {KB_BASES}", file=sys.stderr)
        return 2

    try:
        if args.only:
            root = Path(_refuse_banned(args.root))
            if not root.is_dir():
                raise InputError(f"not a directory: {root}")
            assets_root = None
            if args.assets_root is not None:
                assets_root = Path(_refuse_banned(args.assets_root))
                if not assets_root.is_dir():
                    raise InputError(f"--assets-root is not a directory: "
                                     f"{assets_root}")
            records = []
            for name in args.only:
                target = root / name
                if not target.is_file():
                    raise InputError(f"no such manifest: {name}")
                records.append(lint_file(target, assets_root, args.kb_base,
                                         args.near_pct))
            report = {
                "schema": SCHEMA, "version": VERSION, "root": str(root),
                "assets_root": str(assets_root) if assets_root else None,
                "counts": {
                    "files": len(records),
                    "in_scope": sum(1 for r in records if r["in_scope"]),
                    "out_of_scope": sum(1 for r in records if not r["in_scope"]),
                    "errors": sum(1 for r in records for f in r["findings"]
                                  if f["severity"] == "error"),
                    "advisories": sum(1 for r in records for f in r["findings"]
                                      if f["severity"] == "advisory"),
                    "overflow": 0,
                },
                "files": records,
            }
        else:
            report = lint_tree(args.root, args.max_files, args.assets_root,
                               args.kb_base, args.near_pct)
    except InputError as exc:
        message = str(exc)
        print(f"ERROR: {message}", file=sys.stderr)
        return 3 if message.startswith("refused:") else 2

    counts = report["counts"]
    if args.json:
        if not args.quiet:
            print(json.dumps(report, indent=2, sort_keys=True))
    elif not args.quiet:
        print(render_text(report))

    if counts["errors"]:
        return 1
    if args.strict_advisories and counts["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
