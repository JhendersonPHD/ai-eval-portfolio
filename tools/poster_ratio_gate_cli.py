#!/usr/bin/env python3
"""Poster ratio gate: showcase poster manifests vs target aspect ratios.

Input JSON: a list, or ``{posters|entries|assets|images: [...]}``. Each entry
needs an identity (``src``/``path``/``file``/``id``/``name``) and declared
dimensions: ``width``/``height`` (aliases ``w``/``h``, ``declared_width``/
``declared_height``; numeric strings coerced) or a ``dimensions``/``size``
string ``"1200x630"``. Target comes from ``kind``/``type``/``usage``
(``og`` = 1200x630, ``card`` = 16:9, ``square`` = 1:1, ``portrait`` = 9:16)
or an explicit ``aspect``/``target_aspect`` ``"W:H"``. A row passes when its
relative ratio deviation is within ``--tolerance`` (default 1%). ``--json``
prints rows + summary. Exit 0 all pass, 1 any fail, 2 bad input. Stdlib only.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/poster-ratio-gate/v1"
_LIST_KEYS = ("posters", "entries", "assets", "images")
_ID_KEYS = ("src", "path", "file", "id", "name")
_KIND_KEYS = ("kind", "type", "usage")
_ASPECT_KEYS = ("aspect", "target_aspect")
_TARGETS = {"og": (1200, 630), "card": (16, 9), "square": (1, 1), "portrait": (9, 16)}
_DIM_RE = re.compile(r"^\s*(\d+)\s*[x×]\s*(\d+)\s*$")
_ASPECT_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*:\s*(\d+(?:\.\d+)?)\s*$")


class InputError(ValueError):
    pass


def _positive_int(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value > 0:
        return value
    if isinstance(value, str) and value.strip().isdigit() and int(value) > 0:
        return int(value)
    return None


def _dims(entry):
    width = next((_positive_int(entry[k]) for k in ("width", "declared_width", "w")
                  if k in entry), None)
    height = next((_positive_int(entry[k]) for k in ("height", "declared_height", "h")
                   if k in entry), None)
    if width and height:
        return width, height
    for key in ("dimensions", "size"):
        if isinstance(entry.get(key), str):
            match = _DIM_RE.match(entry[key])
            if match and int(match.group(1)) > 0 and int(match.group(2)) > 0:
                return int(match.group(1)), int(match.group(2))
    return None


def _target(entry):
    for key in _ASPECT_KEYS:
        if isinstance(entry.get(key), str):
            match = _ASPECT_RE.match(entry[key])
            if match and float(match.group(1)) > 0 and float(match.group(2)) > 0:
                return float(match.group(1)), float(match.group(2)), entry[key].strip()
    kind = next((str(entry[k]).strip().lower() for k in _KIND_KEYS if entry.get(k)), None)
    if kind in _TARGETS:
        w, h = _TARGETS[kind]
        return float(w), float(h), f"{w}:{h}" + (f" ({w}x{h})" if kind == "og" else "")
    return None, None, kind or None


def check_entries(data, tolerance=0.01):
    """Return (rows, summary) for a poster manifest document."""
    if isinstance(data, list):
        rows_in = data
    elif isinstance(data, dict):
        rows_in = next((data[k] for k in _LIST_KEYS if isinstance(data.get(k), list)), None)
        if rows_in is None:
            raise InputError("input must be a list or an object with posters/entries/assets/images")
    else:
        raise InputError("input must be a JSON list or object")
    if not rows_in:
        raise InputError("no posters")
    if tolerance < 0:
        raise InputError("--tolerance must be >= 0")
    rows = []
    for i, entry in enumerate(rows_in, 1):
        if not isinstance(entry, dict):
            raise InputError(f"poster {i}: object required")
        identity = next((entry[k] for k in _ID_KEYS if isinstance(entry.get(k), str) and entry[k].strip()), None)
        if not identity:
            raise InputError(f"poster {i}: non-empty src/path/file/id/name required")
        target_w, target_h, target_label = _target(entry)
        dims = _dims(entry)
        if target_w is None:
            rows.append({"src": identity, "width": dims[0] if dims else None,
                         "height": dims[1] if dims else None, "target": target_label,
                         "ratio": round(dims[0] / dims[1], 6) if dims else None,
                         "deviation": None, "status": "unknown-kind"})
        elif dims is None:
            rows.append({"src": identity, "width": None, "height": None, "target": target_label,
                         "ratio": None, "deviation": None, "status": "missing-dims"})
        else:
            ratio = dims[0] / dims[1]
            deviation = abs(ratio - target_w / target_h) / (target_w / target_h)
            rows.append({"src": identity, "width": dims[0], "height": dims[1],
                         "target": target_label, "ratio": round(ratio, 6),
                         "deviation": round(deviation, 6),
                         "status": "pass" if deviation <= tolerance else "ratio-off"})
    summary = {"schema": SCHEMA, "posters": len(rows), "pass": sum(r["status"] == "pass" for r in rows),
               "fail": sum(r["status"] != "pass" for r in rows), "tolerance": tolerance}
    return rows, summary


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="poster manifest JSON file, or - for stdin")
    ap.add_argument("--tolerance", type=float, default=0.01,
                    help="max relative ratio deviation (default 0.01 = 1%%)")
    ap.add_argument("--json", action="store_true", help="print rows + summary as JSON")
    ap.add_argument("--out", help="write output to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        rows, summary = check_entries(json.loads(text), tolerance=args.tolerance)
    except (InputError, OSError, json.JSONDecodeError) as exc:
        print(f"poster_ratio_gate: {exc}", file=sys.stderr)
        return 2
    if args.json:
        payload = json.dumps({"rows": rows, **summary}, indent=2) + "\n"
    else:
        lines = [f"{r['src']}: {r['width']}x{r['height']} target {r['target']} "
                 f"ratio {r['ratio']} deviation {r['deviation']} — {r['status']}" for r in rows]
        lines.append(f"{summary['pass']}/{summary['posters']} posters pass")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if summary["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
