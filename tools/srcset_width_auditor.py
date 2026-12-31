#!/usr/bin/env python3
"""Wave 63 — responsive image srcset width-descriptor auditor CLI (HTML -> MD).

Checks synthetic/real HTML <img> tags for three responsive-image laws and
emits a Markdown audit (violation rows + per-file summary):
  - ASCENDING-WIDTHS law: width-descriptor candidates must be STRICTLY
    ascending (a descent or a duplicate flags `non_ascending_widths`), so
    the browser's candidate picker sees a monotonic ladder.
  - SIZES law: a srcset with any `w` descriptor REQUIRES a `sizes`
    attribute (rocketvalidator.com/html-validation: "When the srcset
    attribute has any image candidate string with a width descriptor, the
    sizes attribute must also be specified"); an `x`-only srcset needs no
    sizes and is NOT flagged.
  - INTRINSIC-ASPECT law: every <img> declares width AND height so the
    intrinsic aspect ratio is known before load (CLS guard); a missing or
    non-positive attribute flags `missing_aspect`.
  - plus the DESCRIPTOR law: every srcset candidate string carries a w or
    x descriptor (a bare URL flags `missing_descriptor`).

Grounded on https://polytraffic.com/articles/responsive-images-srcset-sizes-guide
and the rocketvalidator validation rule above.

Laws fenced by test_srcset_width_auditor_pins.py: the four check laws, the
multi-violation-per-img law, the line law (getpos of the img tag), the img
identity law (the src column), the MD + summary laws, rc 0/2/1,
determinism, the example census and the md-escape law.

Usage:
  srcset_width_auditor.py --html A.html [B.html ...] [--out audit.md]
"""

from __future__ import annotations

import argparse
import sys
from html.parser import HTMLParser
from pathlib import Path


# ------------------------------------------------------------------ parsing

def parse_srcset(value: str) -> list[tuple[str, str | None]]:
    """[(url, descriptor_or_None)] preserving source order."""
    out: list[tuple[str, str | None]] = []
    for entry in value.split(","):
        entry = entry.strip()
        if not entry:
            continue
        parts = entry.split()
        if len(parts) == 1:
            out.append((parts[0], None))
        else:
            out.append((" ".join(parts[:-1]), parts[-1]))
    return out


def descriptor_width(desc: str | None) -> int | None:
    if desc and desc.endswith("w"):
        try:
            return int(desc[:-1])
        except ValueError:
            return None
    return None


def _md_cell(text: str) -> str:
    """Pipe-safe, tag-safe markdown cell."""
    return text.replace("|", "\\|").replace("<", "&lt;").replace(">", "&gt;")


# ------------------------------------------------------------------ audit

class _ImgCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.imgs: list[dict] = []

    def handle_starttag(self, tag, attrs):
        if tag != "img":
            return
        a = dict(attrs)
        self.imgs.append({"line": self.getpos()[0],
                          "src": a.get("src", "?"),
                          "srcset": a.get("srcset", ""),
                          "sizes": a.get("sizes", ""),
                          "width": a.get("width"),
                          "height": a.get("height")})


def audit_html(name: str, html_text: str) -> tuple[list[dict], int]:
    collector = _ImgCollector()
    collector.feed(html_text)
    rows: list[dict] = []
    for img in collector.imgs:
        src, line = img["src"], img["line"]
        cands = parse_srcset(img["srcset"]) if img["srcset"] else []
        for url, desc in cands:
            if desc is None:
                rows.append({"file": name, "line": line, "img": src,
                             "kind": "missing_descriptor",
                             "detail": f"candidate '{url}' has no w/x descriptor"})
        widths = [w for w in (descriptor_width(d) for _u, d in cands)
                  if w is not None]
        has_w = bool(widths)
        if has_w and any(widths[i] >= widths[i + 1]
                         for i in range(len(widths) - 1)):
            rows.append({"file": name, "line": line, "img": src,
                         "kind": "non_ascending_widths",
                         "detail": f"widths {widths} not strictly ascending"})
        if has_w and not img["sizes"].strip():
            rows.append({"file": name, "line": line, "img": src,
                         "kind": "missing_sizes",
                         "detail": "w-descriptor srcset without a sizes attribute"})
        w_attr, h_attr = img["width"], img["height"]
        if not (w_attr and h_attr and w_attr.isdigit() and h_attr.isdigit()
                and int(w_attr) > 0 and int(h_attr) > 0):
            rows.append({"file": name, "line": line, "img": src,
                         "kind": "missing_aspect",
                         "detail": f"width={w_attr!r} height={h_attr!r} "
                                   f"declare no intrinsic ratio"})
    rows.sort(key=lambda r: (r["file"], r["line"], r["kind"], r["img"]))
    return rows, len(collector.imgs)


# ------------------------------------------------------------------ output

def render_md(rows: list[dict], counts: list[tuple[str, int, int]]) -> str:
    lines = ["# Srcset width-descriptor auditor", "",
             "| file | line | img | kind | detail |",
             "|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {_md_cell(r['file'])} | {r['line']} | "
                     f"{_md_cell(r['img'])} | {r['kind']} | "
                     f"{_md_cell(r['detail'])} |")
    lines += ["", "## Summary", "",
              "| file | imgs | violations |", "|---|---|---|"]
    for name, imgs, violations in counts:
        lines.append(f"| {_md_cell(name)} | {imgs} | {violations} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--html", nargs="+", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    rows: list[dict] = []
    counts: list[tuple[str, int, int]] = []
    try:
        for path in args.html:
            r, n = audit_html(path, Path(path).read_text(encoding="utf-8"))
            rows += r
            counts.append((path, n, len(r)))
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    md = render_md(rows, counts)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
    else:
        sys.stdout.write(md)
    return 2 if rows else 0


if __name__ == "__main__":
    sys.exit(main())