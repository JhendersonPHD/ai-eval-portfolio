#!/usr/bin/env python3
"""Poster format coverage audit (stdlib only).

Verifies image manifest entries pair a PNG fallback with a compact
WebP/AVIF alternate: formats come from a ``formats``/``alternates``/
``variants`` list (``{format, src, bytes}`` or plain filenames) or
direct ``png``/``webp``/``avif``/``jpg`` keys. Flags missing PNG,
missing modern format, alternates not smaller than the PNG,
duplicate/unknown formats, missing alt text, and strict L3 air-gap
leaks. Exit 0/1/2, --json/--out.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/poster-webp-chk/v1"
_KNOWN = {"png", "webp", "avif", "jpg", "jpeg", "gif", "svg"}
_LIST_KEYS = ("formats", "alternates", "variants")


class InputError(ValueError):
    pass


def _ext_of(src):
    if not isinstance(src, str):
        return None
    match = re.search(r"\.([A-Za-z0-9]+)(?:[?#].*)?$", src.strip())
    return match.group(1).lower() if match else None


def _collect_formats(entry):
    """Return {format: (src, bytes)} for one manifest entry."""
    formats = {}
    for key in _LIST_KEYS:
        if isinstance(entry.get(key), list):
            for item in entry[key]:
                if isinstance(item, str):
                    fmt, src, size = _ext_of(item), item, None
                elif isinstance(item, dict):
                    fmt = str(item.get("format") or item.get("ext") or
                              _ext_of(item.get("src") or item.get("path") or "") or "").lower()
                    src = item.get("src") or item.get("path")
                    size = item.get("bytes") or item.get("size")
                else:
                    continue
                if fmt:
                    formats.setdefault(fmt, (src, size))
    for fmt in ("png", "webp", "avif", "jpg", "jpeg", "gif", "svg"):
        if isinstance(entry.get(fmt), (str, dict)):
            value = entry[fmt]
            if isinstance(value, dict):
                formats.setdefault(fmt, (value.get("src") or value.get("path"),
                                         value.get("bytes") or value.get("size")))
            else:
                formats.setdefault(fmt, (value, None))
    return formats


def audit_entries(data, require_avif=False, max_ratio=1.0):
    if isinstance(data, dict):
        entries = next((data[k] for k in ("posters", "entries", "assets", "images")
                        if isinstance(data.get(k), list)), None)
    elif isinstance(data, list):
        entries = data
    else:
        entries = None
    if not entries:
        raise InputError("input must be {posters: [...]} or a bare entry list")
    rows = []
    for index, entry in enumerate(entries, 1):
        if not isinstance(entry, dict):
            raise InputError(f"entry {index}: object required")
        entry_id = entry.get("id") or entry.get("name") or entry.get("src")
        if not isinstance(entry_id, str) or not entry_id.strip():
            raise InputError(f"entry {index}: non-empty id/name/src required")
        formats = _collect_formats(entry)
        issues = []
        for fmt in formats:
            if fmt not in _KNOWN:
                issues.append({"kind": "unknown_format", "detail": f"{fmt} is not a known image format"})
        if "png" not in formats:
            issues.append({"kind": "missing_png", "detail": "no PNG fallback"})
        modern = [f for f in ("webp", "avif") if f in formats]
        if not modern:
            issues.append({"kind": "missing_modern", "detail": "no WebP/AVIF alternate"})
        if require_avif and "avif" not in formats:
            issues.append({"kind": "missing_avif", "detail": "no AVIF alternate (--require-avif)"})
        png_size = formats.get("png", (None, None))[1]
        if isinstance(png_size, (int, float)) and not isinstance(png_size, bool):
            for fmt in modern:
                size = formats[fmt][1]
                if isinstance(size, (int, float)) and not isinstance(size, bool) \
                        and size > max_ratio * png_size:
                    issues.append({"kind": "not_compact", "detail":
                                   f"{fmt} {size:g} bytes is not < {max_ratio:g}x PNG {png_size:g} bytes"})
        alt = entry.get("alt") or entry.get("alt_text")
        if not isinstance(alt, str) or not alt.strip():
            issues.append({"kind": "missing_alt", "detail": "no alt text"})
        elif re.search(r"\bL2\b|GlassThorn", alt, re.IGNORECASE):
            issues.append({"kind": "air_gap", "detail": "L2 reference breaks the strict L3 air-gap"})
        rows.append({"id": entry_id.strip(), "ok": not issues, "issues": issues,
                     "formats": sorted(formats)})
    summary = {"schema": SCHEMA, "entries": len(rows),
               "pass": sum(r["ok"] for r in rows), "fail": sum(not r["ok"] for r in rows)}
    return rows, summary


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="image manifest JSON file, or - for stdin")
    ap.add_argument("--require-avif", action="store_true")
    ap.add_argument("--max-ratio", type=float, default=1.0,
                    help="modern format must be <= this fraction of PNG bytes (default 1.0)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write JSON report to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.max_ratio <= 0:
        print("poster_webp_chk: --max-ratio must be > 0", file=sys.stderr)
        return 2
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        rows, summary = audit_entries(json.loads(text), args.require_avif, args.max_ratio)
    except (InputError, OSError, json.JSONDecodeError) as exc:
        print(f"poster_webp_chk: {exc}", file=sys.stderr)
        return 2
    if args.json:
        payload = json.dumps({"rows": rows, **summary}, indent=2) + "\n"
    else:
        lines = [f"{r['id']}: {'PASS' if r['ok'] else 'FAIL'}"
                 + (f" ({'; '.join(i['detail'] for i in r['issues'])})" if r["issues"] else "")
                 for r in rows]
        lines.append(f"{summary['pass']}/{summary['entries']} entries pass")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if summary["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
