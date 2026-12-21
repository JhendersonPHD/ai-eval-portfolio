#!/usr/bin/env python3
"""Wave 58 (2026-12-21) — offline HTML responsive-breakpoint & image-aspect auditor.

Static HTML ships layout-shift bugs that no unit test catches: an `<img>` with no
reserved box, a below-the-fold chart fetched eagerly, an inline `<svg>` with no
viewBox, or a page whose CSS has no mobile breakpoint at all. This CLI finds those
without a browser, offline, stdlib only.

Rules (severity in brackets):

  R1 img_missing_dimensions    [error]    `<img>` without BOTH `width` and `height`
                                          attributes and with no CSS `aspect-ratio`
                                          reservation. Per web.dev
                                          <https://web.dev/articles/optimize-cls> and
                                          <https://web.dev/articles/serve-images-with-correct-dimensions>,
                                          the UA derives `aspect-ratio` from the
                                          attributes and reserves the box before the
                                          bytes arrive; without them the content
                                          below the image jumps.
  R2 img_missing_lazy          [error]    `<img>` past the first `--fold-imgs` images
                                          with no `loading` attribute. Exempt:
                                          `data:` URIs (already in-document, so
                                          `loading=lazy` is a no-op), subtrees inside
                                          `<dialog>` / `[hidden]` / `aria-hidden`
                                          (never in the first viewport), explicit
                                          `loading="eager"`, and `fetchpriority="high"`
                                          (an LCP candidate must not be deferred).
  R3 img_not_responsive        [error]    `width` attribute wider than
                                          `--mobile-viewport` with no CSS clamp
                                          (`width:100%` / `max-width:100%`) from a
                                          matching rule or an inline style: the image
                                          overflows a phone viewport.
  R4 aspect_ratio_mismatch     [error]    declared `width`/`height` ratio disagrees
                                          with the local asset's intrinsic ratio
                                          beyond `--ratio-tolerance`. Skipped when a
                                          matching rule sets `object-fit`, because then
                                          the intrinsic ratio is intentionally
                                          overridden and the attributes are decorative.
  R5 inline_svg_missing_viewbox[error]    inline `<svg>` with no parseable `viewBox`
                                          (4 finite numbers, positive w/h): it cannot
                                          scale with its container.
  R6 page_missing_breakpoints [error]    the page's CSS (linked + inline) declares no
                                          `@media (max-width: …)` query, so nothing
                                          adapts below the desktop width.
  R7 inline_svg_oversized      [advisory] inline `<svg>` serialised above
                                          `--max-inline-svg-bytes`: candidate for
                                          extraction to a cacheable file.
  R8 img_asset_unresolved      [advisory] local `src` that does not resolve on disk, so
                                          R4 cannot be judged.

Exit codes: `0` = no error-severity violations, `1` = errors (or advisories too under
`--strict`), `2` = usage / IO error. Pure functions (`intrinsic_size`,
`parse_css_rules`, `audit_html`, `audit_site`) are importable for pytest pins.

Selector matching is a deliberate approximation: descendant combinators and `>` are
both matched as "some ancestor, in order"; `:not()`, attribute selectors and
pseudo-classes other than the ones listed are ignored, and a rule whose selector
cannot be decided is treated as NOT matching. That biases the auditor toward silence
rather than false positives.
"""

from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "mm2.html_media_audit/1"
DEFAULT_SITE = Path(__file__).resolve().parents[1] / "site"

VOID_TAGS = {"img", "br", "hr", "meta", "link", "input", "source", "track", "wbr", "area", "base", "col", "embed", "param"}
HIDDEN_CONTAINERS = {"dialog", "template"}

_NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
_LENGTH = re.compile(rf"^\s*({_NUM})\s*(px|pt|pc|mm|cm|in|em|rem|%)?\s*$", re.I)
_UNIT_PX = {"px": 1.0, "pt": 96 / 72, "pc": 16.0, "in": 96.0, "cm": 96 / 2.54, "mm": 96 / 25.4}


def _to_px(value: str) -> Optional[float]:
    m = _LENGTH.match(value or "")
    if not m:
        return None
    n = float(m.group(1))
    unit = (m.group(2) or "px").lower()
    if unit == "%":
        return None
    return n * _UNIT_PX.get(unit, 1.0)


# --------------------------------------------------------------------------- assets

def _png_size(b: bytes) -> Optional[Tuple[float, float]]:
    if len(b) < 24 or b[:8] != b"\x89PNG\r\n\x1a\n" or b[12:16] != b"IHDR":
        return None
    w, h = struct.unpack(">II", b[16:24])
    return (float(w), float(h)) if w and h else None


def _gif_size(b: bytes) -> Optional[Tuple[float, float]]:
    if len(b) < 10 or b[:6] not in (b"GIF87a", b"GIF89a"):
        return None
    w, h = struct.unpack("<HH", b[6:10])
    return (float(w), float(h)) if w and h else None


def _jpeg_size(b: bytes) -> Optional[Tuple[float, float]]:
    if len(b) < 4 or b[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 9 < len(b):
        if b[i] != 0xFF:
            i += 1
            continue
        marker = b[i + 1]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h, w = struct.unpack(">HH", b[i + 5:i + 9])
            return (float(w), float(h)) if w and h else None
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        if i + 4 > len(b):
            return None
        i += 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
    return None


def _webp_size(b: bytes) -> Optional[Tuple[float, float]]:
    if len(b) < 30 or b[:4] != b"RIFF" or b[8:12] != b"WEBP":
        return None
    chunk = b[12:16]
    if chunk == b"VP8X":
        w = int.from_bytes(b[24:27], "little") + 1
        h = int.from_bytes(b[27:30], "little") + 1
        return (float(w), float(h))
    if chunk == b"VP8 " and len(b) >= 30:
        w, h = struct.unpack("<HH", b[26:30])
        return (float(w & 0x3FFF), float(h & 0x3FFF))
    if chunk == b"VP8L" and len(b) >= 25:
        bits = int.from_bytes(b[21:25], "little")
        w = (bits & 0x3FFF) + 1
        h = ((bits >> 14) & 0x3FFF) + 1
        return (float(w), float(h))
    return None


def _svg_size(text: str) -> Optional[Tuple[float, float]]:
    m = re.search(r"<svg\b[^>]*>", text, re.I | re.S)
    if not m:
        return None
    tag = m.group(0)
    vb = re.search(r"""\bviewBox\s*=\s*["']([^"']+)["']""", tag, re.I)
    if vb:
        parts = re.split(r"[\s,]+", vb.group(1).strip())
        if len(parts) == 4:
            try:
                w, h = float(parts[2]), float(parts[3])
            except ValueError:
                return None
            return (w, h) if w > 0 and h > 0 else None
    w = _to_px((re.search(r"""\bwidth\s*=\s*["']([^"']+)["']""", tag, re.I) or [None, ""])[1] or "")
    h = _to_px((re.search(r"""\bheight\s*=\s*["']([^"']+)["']""", tag, re.I) or [None, ""])[1] or "")
    return (w, h) if w and h and w > 0 and h > 0 else None


def intrinsic_size(path: Path) -> Optional[Tuple[float, float]]:
    """Intrinsic (width, height) of a local image asset, or None if undecidable."""
    try:
        head = path.read_bytes()[:65536]
    except OSError:
        return None
    for probe in (_png_size, _gif_size, _jpeg_size, _webp_size):
        size = probe(head)
        if size:
            return size
    if path.suffix.lower() == ".svg" or head.lstrip()[:5].lower() == b"<svg " or b"<svg" in head[:512].lower():
        try:
            return _svg_size(head.decode("utf-8", "replace"))
        except (UnicodeDecodeError, ValueError):
            return None
    return None


# --------------------------------------------------------------------------- CSS

def parse_css_rules(css: str) -> List[Dict[str, str]]:
    """Flatten CSS into `{"selector", "body", "media"}` records.

    At-rule preludes (`@media`, `@supports`, `@keyframes`, …) are tracked so a rule
    nested in a media query keeps its condition; `@keyframes` inner selectors are
    dropped because they are not element selectors.
    """
    css = re.sub(r"/\*.*?\*/", " ", css, flags=re.S)
    rules: List[Dict[str, str]] = []
    stack: List[str] = []
    buf: List[str] = []
    for ch in css:
        if ch == "{":
            prelude = "".join(buf).strip()
            buf = []
            if prelude.startswith("@"):
                stack.append(prelude)
                if re.match(r"@(-\w+-)?keyframes\b", prelude, re.I):
                    stack.append("@keyframes-body")
            else:
                media = " ".join(s for s in stack if s.startswith("@") and "keyframes" not in s.lower())
                if "@keyframes-body" not in stack:
                    rules.append({"selector": " ".join(prelude.split()),
                                  "body": "", "media": media.strip()})
                    stack.append("@rule")
        elif ch == "}":
            if stack:
                popped = stack.pop()
                if popped == "@rule" and rules:
                    rules[-1]["body"] = " ".join(rules[-1]["body"].split())
            buf = []
        else:
            if stack and stack[-1] == "@rule" and rules:
                rules[-1]["body"] += ch
            else:
                buf.append(ch)
    return [r for r in rules if r["selector"] and r["body"]]


def _decl(body: str, prop: str) -> Optional[str]:
    m = re.search(rf"(?:^|;)\s*{re.escape(prop)}\s*:\s*([^;]+)", body, re.I)
    return m.group(1).strip() if m else None


class _Simple:
    __slots__ = ("tag", "classes", "ids", "hidden", "aria_hidden", "raw")

    def __init__(self, tag: str, attrs: Dict[str, str], raw: str = ""):
        self.tag = tag
        self.classes = set((attrs.get("class") or "").split())
        self.ids = {attrs["id"]} if attrs.get("id") else set()
        self.hidden = "hidden" in attrs
        self.aria_hidden = (attrs.get("aria-hidden") or "").lower() == "true"
        self.raw = raw

    def matches(self, compound: str) -> bool:
        if compound.startswith(":"):
            return False
        m = re.match(r"^([a-zA-Z][\w-]*|\*)?((?:[.#][\w-]+)*)$", compound)
        if not m:
            return False
        tag, rest = m.group(1), m.group(2) or ""
        if tag and tag != "*" and tag.lower() != self.tag:
            return False
        for token in re.findall(r"[.#][\w-]+", rest):
            if token[0] == "." and token[1:] not in self.classes:
                return False
            if token[0] == "#" and token[1:] not in self.ids:
                return False
        return True


def _selector_matches(selector: str, el: _Simple, chain: Sequence[_Simple]) -> bool:
    """True if any comma-separated selector matches `el` given its ancestor chain."""
    for sel in selector.split(","):
        parts = [p for p in re.split(r"\s+", sel.replace(">", " ").strip()) if p and p != "*"]
        if not parts or not el.matches(parts[-1]):
            continue
        if len(parts) == 1:
            return True
        i = len(parts) - 2
        for anc in reversed(chain):
            if i < 0:
                break
            if anc.matches(parts[i]):
                i -= 1
        if i < 0:
            return True
    return False


def _matching_bodies(rules: Sequence[Dict[str, str]], el: _Simple,
                     chain: Sequence[_Simple]) -> List[str]:
    return [r["body"] for r in rules if _selector_matches(r["selector"], el, chain)]


# --------------------------------------------------------------------------- HTML

class _Doc(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: List[_Simple] = []
        self.imgs: List[Dict[str, Any]] = []
        self.svgs: List[Dict[str, Any]] = []
        self.css_links: List[str] = []
        self.styles: List[str] = []
        self._svg_depth = 0
        self._svg_buf: List[str] = []
        self._svg_start: Optional[Dict[str, Any]] = None

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        el = _Simple(tag.lower(), a)
        if tag.lower() == "img":
            self.imgs.append({
                "attrs": a, "raw": self.get_starttag_text() or "",
                "chain": list(self.stack), "hidden": self._hidden(),
            })
            return
        if tag.lower() == "svg":
            if self._svg_depth == 0:
                self._svg_start = {"attrs": a, "raw": self.get_starttag_text() or "",
                                   "chain": list(self.stack), "hidden": self._hidden()}
                self._svg_buf = [self._svg_start["raw"]]
            self._svg_depth += 1
            return
        if self._svg_depth:
            self._svg_buf.append(self.get_starttag_text() or "")
            return
        if tag.lower() == "link" and "stylesheet" in (a.get("rel") or "").lower() and a.get("href"):
            self.css_links.append(a["href"])
        if tag.lower() == "style":
            self._in_style = True
        if tag.lower() not in VOID_TAGS:
            self.stack.append(el)

    def handle_startendtag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag.lower() == "svg":
            self.svgs.append({"attrs": a, "raw": self.get_starttag_text() or "",
                              "chain": list(self.stack), "hidden": self._hidden(),
                              "bytes": len((self.get_starttag_text() or "").encode())})

    def handle_endtag(self, tag):
        t = tag.lower()
        if t == "svg":
            if self._svg_depth:
                self._svg_depth -= 1
                self._svg_buf.append("</svg>")
                if self._svg_depth == 0 and self._svg_start is not None:
                    payload = "".join(self._svg_buf)
                    self.svgs.append({**self._svg_start, "raw": payload,
                                      "bytes": len(payload.encode())})
                    self._svg_start = None
                    self._svg_buf = []
            return
        if self._svg_depth:
            self._svg_buf.append(f"</{t}>")
            return
        if t == "style":
            self._in_style = False
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i].tag == t:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self._svg_depth:
            self._svg_buf.append(data)
        elif getattr(self, "_in_style", False):
            self.styles.append(data)

    def _hidden(self) -> bool:
        for el in self.stack:
            if el.tag in HIDDEN_CONTAINERS or el.hidden or el.aria_hidden:
                return True
        return False


def _page_css(doc: _Doc, page_dir: Path) -> str:
    parts: List[str] = list(doc.styles)
    for href in doc.css_links:
        if href.startswith(("http://", "https://", "//", "data:")):
            continue
        f = (page_dir / href.split("?", 1)[0].split("#", 1)[0]).resolve()
        try:
            parts.append(f.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    return "\n".join(parts)


def _ratio(w: Optional[float], h: Optional[float]) -> Optional[float]:
    return w / h if w and h and w > 0 and h > 0 else None


def audit_html(html: str, page: str, page_dir: Path,
               fold_imgs: int = 3, mobile_viewport: float = 390.0,
               max_inline_svg_bytes: int = 4096, ratio_tolerance: float = 0.02) -> Dict[str, Any]:
    doc = _Doc()
    doc.feed(html)
    doc.close()
    css = _page_css(doc, page_dir)
    rules = parse_css_rules(css)
    violations: List[Dict[str, Any]] = []

    def add(rule: str, severity: str, element: str, detail: str) -> None:
        violations.append({"rule": rule, "severity": severity, "element": element, "detail": detail})

    breakpoints = sorted({r["media"] for r in rules if re.search(r"max-width", r["media"], re.I)})
    if not breakpoints:
        add("page_missing_breakpoints", "error", "page",
            "no @media (max-width: …) query in linked or inline CSS")

    for ordinal, img in enumerate(doc.imgs):
        a = img["attrs"]
        raw = " ".join(img["raw"].split())
        el = _Simple("img", a)
        bodies = _matching_bodies(rules, el, img["chain"])
        if (a.get("style") or ""):
            bodies.append(" ".join(a["style"].split()))
        src = a.get("src") or ""
        is_data = src.startswith("data:")
        reserved_by_css = any(
            (ar := _decl(b, "aspect-ratio")) is not None and "auto" not in ar.lower()
            for b in bodies)
        clamped = any(
            (_decl(b, "max-width") or "").replace(" ", "") in ("100%", "100vw")
            or (_decl(b, "width") or "").replace(" ", "") in ("100%", "100vw")
            for b in bodies)
        object_fit = any(_decl(b, "object-fit") for b in bodies)

        w = _to_px(a.get("width", ""))
        h = _to_px(a.get("height", ""))
        element = f"img[{ordinal}] src={src[:70] or '(none)'}"

        if (w is None or h is None) and not reserved_by_css:
            add("img_missing_dimensions", "error", element,
                f"width={a.get('width') or None} height={a.get('height') or None} and no CSS aspect-ratio")
        if not a.get("loading") and not is_data and not img["hidden"] \
                and (a.get("loading") or "").lower() != "eager" \
                and (a.get("fetchpriority") or "").lower() != "high" \
                and ordinal >= fold_imgs:
            add("img_missing_lazy", "error", element,
                f"image #{ordinal} is past the first {fold_imgs} and has no loading attribute")
        if w is not None and w > mobile_viewport and not clamped:
            add("img_not_responsive", "error", element,
                f"declared width {w:g}px > {mobile_viewport:g}px with no width/max-width:100% clamp")

        if src and not is_data and not re.match(r"^[a-zA-Z][\w+.-]*:", src):
            asset = (page_dir / src.split("?", 1)[0].split("#", 1)[0]).resolve()
            size = intrinsic_size(asset) if asset.is_file() else None
            if size is None:
                add("img_asset_unresolved", "advisory", element,
                    f"asset not resolvable/decodable on disk: {src[:70]}")
            elif not object_fit:
                declared, real = _ratio(w, h), _ratio(*size)
                if declared and real and abs(declared - real) / real > ratio_tolerance:
                    add("aspect_ratio_mismatch", "error", element,
                        f"declared {w:g}x{h:g} (ratio {declared:.4f}) vs intrinsic "
                        f"{size[0]:g}x{size[1]:g} (ratio {real:.4f})")

    for ordinal, svg in enumerate(doc.svgs):
        raw = " ".join(svg["raw"].split())
        element = f"svg[{ordinal}] {raw[:70]}"
        vb = re.search(r"""\bviewBox\s*=\s*["']([^"']+)["']""", svg["raw"], re.I)
        ok = False
        if vb:
            parts = re.split(r"[\s,]+", vb.group(1).strip())
            if len(parts) == 4:
                try:
                    ok = float(parts[2]) > 0 and float(parts[3]) > 0
                except ValueError:
                    ok = False
        if not ok:
            add("inline_svg_missing_viewbox", "error", element,
                "no parseable viewBox with positive width/height")
        if svg["bytes"] > max_inline_svg_bytes:
            add("inline_svg_oversized", "advisory", element,
                f"{svg['bytes']} bytes > {max_inline_svg_bytes} inline budget")

    violations.sort(key=lambda v: (v["rule"], v["severity"], v["element"], v["detail"]))
    return {
        "page": page,
        "violations": violations,
        "counts": {
            "imgs": len(doc.imgs),
            "inline_svgs": len(doc.svgs),
            "css_rules": len(rules),
            "breakpoints": len(breakpoints),
        },
        "breakpoints": breakpoints,
    }


def resolve_pages(site: Path, files: Optional[Sequence[str]]) -> List[Path]:
    if files:
        return [site / f for f in files]
    return sorted(p for p in site.rglob("*.html") if p.is_file())


def audit_site(site: Path, files: Optional[Sequence[str]] = None, **kw) -> Dict[str, Any]:
    pages = resolve_pages(site, files)
    if not pages:
        raise FileNotFoundError(f"no HTML pages under {site}")
    reports: List[Dict[str, Any]] = []
    by_rule: Dict[str, int] = {}
    for p in pages:
        if not p.is_file():
            raise FileNotFoundError(f"page not found: {p}")
        rel = p.relative_to(site).as_posix() if p.is_relative_to(site) else p.name
        rep = audit_html(p.read_text(encoding="utf-8", errors="replace"), rel, p.parent, **kw)
        reports.append(rep)
        for v in rep["violations"]:
            by_rule[v["rule"]] = by_rule.get(v["rule"], 0) + 1
    errors = sum(1 for r in reports for v in r["violations"] if v["severity"] == "error")
    advisories = sum(1 for r in reports for v in r["violations"] if v["severity"] == "advisory")
    return {
        "schema": SCHEMA,
        "site": str(site),
        "pages": reports,
        "summary": {
            "pages": len(reports),
            "imgs": sum(r["counts"]["imgs"] for r in reports),
            "inline_svgs": sum(r["counts"]["inline_svgs"] for r in reports),
            "errors": errors,
            "advisories": advisories,
            "by_rule": dict(sorted(by_rule.items())),
            "clean": errors == 0,
        },
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--site", default=str(DEFAULT_SITE), help="site root (default: repo site/)")
    ap.add_argument("--files", nargs="*", default=None, help="page paths relative to --site")
    ap.add_argument("--fold-imgs", type=int, default=3,
                    help="images treated as in-viewport candidates (default 3)")
    ap.add_argument("--mobile-viewport", type=float, default=390.0,
                    help="viewport width for R3 (default 390)")
    ap.add_argument("--max-inline-svg-bytes", type=int, default=4096,
                    help="inline <svg> advisory budget (default 4096)")
    ap.add_argument("--ratio-tolerance", type=float, default=0.02,
                    help="allowed declared-vs-intrinsic ratio drift (default 0.02)")
    ap.add_argument("--strict", action="store_true", help="advisories also fail the run")
    ap.add_argument("--json", action="store_true", help="JSON report on stdout")
    args = ap.parse_args(argv)

    site = Path(args.site).resolve()
    try:
        report = audit_site(site, args.files, fold_imgs=args.fold_imgs,
                            mobile_viewport=args.mobile_viewport,
                            max_inline_svg_bytes=args.max_inline_svg_bytes,
                            ratio_tolerance=args.ratio_tolerance)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, indent=1, sort_keys=True))
    else:
        s = report["summary"]
        print(f"pages={s['pages']} imgs={s['imgs']} inline_svgs={s['inline_svgs']} "
              f"errors={s['errors']} advisories={s['advisories']} clean={s['clean']}")
        for pr in report["pages"]:
            for v in pr["violations"]:
                print(f"  {pr['page']}: [{v['severity']}/{v['rule']}] {v['element']} — {v['detail']}")
        if s["by_rule"]:
            print("by_rule=" + json.dumps(s["by_rule"], sort_keys=True))
    failed = report["summary"]["errors"] or (args.strict and report["summary"]["advisories"])
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
