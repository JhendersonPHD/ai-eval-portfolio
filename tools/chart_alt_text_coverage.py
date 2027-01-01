#!/usr/bin/env python3
"""Chart alt-text coverage: figure/SVG manifests -> descriptive alt + caption.

Pure Python, stdlib only. Audits a JSON manifest (a list, or an object
with ``figures`` / ``charts`` / ``assets`` / ``entries`` / ``items``)
where each entry identifies a figure via ``src`` / ``path`` / ``file`` /
``id`` and carries alt text via ``alt`` / ``alt_text`` / ``aria_label``
and a caption via ``caption`` / ``description``. Flags missing/empty
alt, generic alt (chart/graph/...), filename alt, alt shorter than
--min-alt-chars (default 10), missing/empty caption (unless
--no-require-caption), caption shorter than --min-caption-chars
(default 20), duplicate alt for different sources, and missing source
identifiers. --json emits schema l3-portfolio/chart-alt-text-coverage/v1.
Exit 0 all covered, 1 issues, 2 bad input.
"""
import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SCHEMA = "l3-portfolio/chart-alt-text-coverage/v1"
_LIST_KEYS = ("figures", "charts", "assets", "entries", "items")
_ALT_KEYS = ("alt", "alt_text", "aria_label", "title")
_CAPTION_KEYS = ("caption", "description")
_SOURCE_KEYS = ("src", "path", "file", "id")
_GENERIC = {"chart", "graph", "plot", "figure", "diagram", "image",
            "img", "photo", "picture", "screenshot", "visualization",
            "visualisation", "chart image", "graph image"}
_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".avif", ".bmp")


def _first(entry, keys):
    for key in keys:
        value = entry.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _norm(text):
    return " ".join(text.lower().split())


def check_entry(entry, min_alt_chars=10, min_caption_chars=20, require_caption=True):
    """Return (label, issues) for one manifest entry."""
    source = _first(entry, _SOURCE_KEYS)
    label = source or f"entry[{entry.get('_index', '?')}]"
    issues = []
    if source is None:
        issues.append(f"{label}: missing source identifier (src/path/file/id)")
    alt = _first(entry, _ALT_KEYS)
    if alt is None:
        issues.append(f"{label}: missing alt text")
    else:
        if _norm(alt) in _GENERIC:
            issues.append(f"{label}: generic alt {alt!r}")
        if _norm(alt).endswith(_EXTENSIONS) or (source and _norm(alt) == Path(source).name.lower()):
            issues.append(f"{label}: filename alt {alt!r}")
        if len(alt) < min_alt_chars:
            issues.append(f"{label}: alt too short ({len(alt)} chars < {min_alt_chars})")
    caption = _first(entry, _CAPTION_KEYS)
    if require_caption:
        if caption is None:
            issues.append(f"{label}: missing caption")
        elif len(caption) < min_caption_chars:
            issues.append(f"{label}: caption too short ({len(caption)} chars < {min_caption_chars})")
    return label, issues


def check_entries(entries, min_alt_chars=10, min_caption_chars=20, require_caption=True):
    issues, seen_alt = [], {}
    for index, entry in enumerate(entries):
        entry = dict(entry, _index=index)
        label, entry_issues = check_entry(entry, min_alt_chars, min_caption_chars, require_caption)
        issues.extend(entry_issues)
        alt = _first(entry, _ALT_KEYS)
        source = _first(entry, _SOURCE_KEYS)
        if alt and source:
            if _norm(alt) in seen_alt and seen_alt[_norm(alt)] != source:
                issues.append(f"{label}: duplicate alt {alt!r} (also used for {seen_alt[_norm(alt)]})")
            seen_alt.setdefault(_norm(alt), source)
    return issues


def extract_entries(data):
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        for key in _LIST_KEYS:
            if isinstance(data.get(key), list):
                rows = data[key]
                break
        else:
            return None, "expected a JSON list or an object with figures/charts/assets/entries/items"
    else:
        return None, "expected a JSON list or object"
    if not rows:
        return None, "no figures"
    if not all(isinstance(r, dict) for r in rows):
        return None, "every figure must be a JSON object"
    return rows, None


def build_report(entries, min_alt_chars=10, min_caption_chars=20, require_caption=True):
    issues = check_entries(entries, min_alt_chars, min_caption_chars, require_caption)
    return {
        "schema": SCHEMA,
        "figure_count": len(entries),
        "issue_count": len(issues),
        "issues": issues,
        "min_alt_chars": min_alt_chars,
        "min_caption_chars": min_caption_chars,
        "require_caption": require_caption,
    }


def manifest_from_svgs(paths):
    """Build a manifest from real SVG files: <title> -> alt, <desc> -> caption."""
    manifest = []
    for path in paths:
        try:
            root = ET.parse(path).getroot()
        except (ET.ParseError, OSError):
            manifest.append({"src": str(path)})
            continue
        entry = {"src": str(path)}
        for elem in root.iter():
            local = elem.tag.rsplit("}", 1)[-1]
            if local == "title" and "alt" not in entry:
                entry["alt"] = "".join(elem.itertext()).strip()
            elif local == "desc" and "caption" not in entry:
                entry["caption"] = "".join(elem.itertext()).strip()
        manifest.append(entry)
    return manifest


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="figure manifest JSON file")
    ap.add_argument("--min-alt-chars", type=int, default=10)
    ap.add_argument("--min-caption-chars", type=int, default=20)
    ap.add_argument("--no-require-caption", action="store_true")
    ap.add_argument("--json", action="store_true", help="emit the JSON report")
    ap.add_argument("--out", help="write the JSON report here (implies --json)")
    args = ap.parse_args(argv)
    if args.min_alt_chars < 0 or args.min_caption_chars < 0:
        print("error: min lengths must be >= 0", file=sys.stderr)
        return 2
    try:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    entries, error = extract_entries(data)
    if error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    report = build_report(entries, args.min_alt_chars, args.min_caption_chars,
                          not args.no_require_caption)
    if args.json or args.out:
        payload = json.dumps(report, indent=2) + "\n"
        if args.out:
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(payload, encoding="utf-8")
        else:
            sys.stdout.write(payload)
    else:
        for issue in report["issues"]:
            print(issue)
        print(f"{report['figure_count']} figure(s): {report['issue_count']} issue(s)")
    return 1 if report["issues"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
