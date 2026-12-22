#!/usr/bin/env python3
"""Wave 173 (2026-12-22) — image aspect-ratio & crop auditor.

Static HTML hides two classes of image defect that no markup checker sees:
an image forced into a fixed-ratio box that silently **crops** it
(``object-fit: cover``) or **letterboxes** it (``object-fit: contain``), and
an image stretched into a box whose ratio is not its own with no
``object-fit`` at all, so the UA default ``fill`` distorts it non-uniformly.
Neither is visible in the attributes: the ``width``/``height`` pair can be
perfectly self-consistent and still describe a box the image does not have.

This CLI resolves, per ``<img>``, the **box ratio the page actually gives the
image** (own ``aspect-ratio`` → ancestor ``aspect-ratio`` when the image fills
its parent → declared ``width``/``height`` attributes → intrinsic ratio when
the height is ``auto``), decodes the asset's **intrinsic** size from the file
header (PNG/JPEG/GIF/WebP/SVG, including ``data:`` URIs), and compares the two
under the effective ``object-fit``.

Divergence (stated, not implied): ``check_html_media.py`` (W58) owns R4
``aspect_ratio_mismatch`` — declared attributes vs intrinsic ratio — and
**skips** every image whose matching rule sets ``object-fit``, which is exactly
the population this tool judges. ``check_alt_text_quality.py`` (W169) owns the
alt text of the same images. This CLI owns *box ratio vs intrinsic ratio under
an explicit fit mode*.

Laws:

  C1 crop_axis_loss          [finding]   ``object-fit: cover`` into a box whose
                                         ratio differs from the intrinsic
                                         ratio, discarding more than
                                         ``--max-crop`` percent of one axis.
  C2 fill_distortion         [finding]   the image is constrained into a box
                                         whose ratio differs from intrinsic and
                                         no ``object-fit`` is declared anywhere
                                         in the chain, so the UA default ``fill``
                                         scales the axes non-uniformly.
  C3 letterbox_gap           [finding]   ``object-fit: contain`` into a box
                                         whose ratio differs from intrinsic by
                                         more than ``--max-crop`` percent: more
                                         of the card is empty bars than image.
  A1 letterbox_waste_minor   [advisory]  ``contain`` with bars at or below
                                         ``--max-crop`` percent: intentional
                                         padding, reported with the waste.
  A2 crop_applied_minor      [advisory]  ``cover`` with a loss at or below
                                         ``--max-crop``: intentional, reported.
  A3 attr_ratio_overridden   [advisory]  ``width``/``height`` attributes present
                                         while CSS constrains both axes, so the
                                         UA's attribute-derived ``aspect-ratio``
                                         reservation is defeated.

Boundary: only local images are judged (``http(s)`` refs are counted as
skipped — W172 owns the external axis). ``<video>``, ``<picture>`` sources and
``background-image`` are out of scope. CSS matching is a deliberate subset:
descendant/child combinators, ``tag``/``.class``/``#id``/``[attr]``/``[attr=v]``
compounds, ``@media`` width queries resolved against ``--viewport``; rules
carrying pseudo-classes/pseudo-elements, ``prefers-*`` queries, ``@supports``,
container queries and layout-dependent boxes (flex/grid track sizing, ancestor
``max-height``) are **not** applied, and an image whose box cannot be resolved
statically is reported as unresolved rather than guessed.

Exit codes: 0 no findings · 2 findings · 1 usage / IO error. Advisories never
change the exit code.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import struct
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import unquote, urlsplit

SCHEMA = "l3-portfolio/image-crop-fit/v1"
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"}
REMOTE_PREFIXES = ("http://", "https://", "//")
DATA_PREFIX = "data:"
AUTO_VALUES = {"", "auto", "initial", "unset", "revert", "revert-layer",
               "inherit", "fit-content"}


# --------------------------------------------------------------- asset decode
def intrinsic_size(head: bytes, suffix: str) -> Optional[Tuple[int, int]]:
    """(width, height) in px decoded from an asset header, or None."""
    if head.startswith(b"\x89PNG\r\n\x1a\n") and len(head) >= 24:
        w, h = struct.unpack(">II", head[16:24])
        return (w, h) if w and h else None
    if head[:6] in (b"GIF87a", b"GIF89a") and len(head) >= 10:
        w, h = struct.unpack("<HH", head[6:10])
        return (w, h) if w and h else None
    if head.startswith(b"\xff\xd8"):
        i = 2
        while i + 9 < len(head):
            if head[i] != 0xFF:
                i += 1
                continue
            marker = head[i + 1]
            if marker in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", head[i + 5:i + 9])
                return (w, h) if w and h else None
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            i += 2 + int.from_bytes(head[i + 2:i + 4], "big")
        return None
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        chunk = head[12:16]
        if chunk == b"VP8 " and len(head) >= 30:
            w, h = struct.unpack("<HH", head[26:30])
            return (w & 0x3FFF, h & 0x3FFF) or None
        if chunk == b"VP8L" and len(head) >= 25:
            bits = int.from_bytes(head[21:25], "little")
            return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
        if chunk == b"VP8X" and len(head) >= 30:
            return (int.from_bytes(head[24:27], "little") + 1,
                    int.from_bytes(head[27:30], "little") + 1)
        return None
    if suffix == ".svg":
        text = head.decode("utf-8", errors="ignore")
        wm = re.search(r"\bwidth=[\"'](\d+(?:\.\d+)?)", text, re.I)
        hm = re.search(r"\bheight=[\"'](\d+(?:\.\d+)?)", text, re.I)
        if wm and hm and float(wm.group(1)) and float(hm.group(1)):
            return (int(float(wm.group(1))), int(float(hm.group(1))))
        vb = re.search(r"\bviewBox=[\"']\s*[\d.-]+[\s,]+[\d.-]+[\s,]+"
                       r"([\d.]+)[\s,]+([\d.]+)", text, re.I)
        if vb and float(vb.group(1)) and float(vb.group(2)):
            return (int(float(vb.group(1))), int(float(vb.group(2))))
    return None


def decode_ref(ref: str, page: Path, root: Path) -> Tuple[Optional[Tuple[int, int]], str]:
    """Intrinsic size for an ``<img src>``; second item is the reason when None."""
    ref = (ref or "").strip()
    if not ref:
        return None, "empty_src"
    low = ref.lower()
    if low.startswith(DATA_PREFIX):
        meta, _, payload = ref.partition(",")
        if ";base64" in meta.lower():
            try:
                raw = base64.b64decode(payload + "=" * (-len(payload) % 4))
            except Exception:
                return None, "data_uri_undecodable"
        else:
            raw = unquote(payload).encode("utf-8", "replace")
        suffix = ".svg" if "svg" in meta.lower() else ""
        return intrinsic_size(raw[:65536], suffix), "data_uri_undecodable"
    if low.startswith(REMOTE_PREFIXES) or low.startswith("mailto:") \
            or low.startswith("javascript:"):
        return None, "remote"
    path = urlsplit(ref).path
    if not path:
        return None, "empty_src"
    target = (page.parent / unquote(path)).resolve()
    try:
        target.relative_to(root.resolve())
    except ValueError:
        return None, "outside_root"
    if not target.is_file():
        return None, "missing_asset"
    try:
        head = target.read_bytes()[:65536]
    except OSError:
        return None, "unreadable"
    return intrinsic_size(head, target.suffix.lower()), "undecodable"


# ------------------------------------------------------------------ CSS model
def parse_decls(block: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for part in block.split(";"):
        name, sep, value = part.partition(":")
        if not sep:
            continue
        name = name.strip().lower()
        value = re.sub(r"\s*!important\s*$", "", value.strip(), flags=re.I)
        if name and value:
            out[name] = value
    return out


def _matching_brace(text: str, open_idx: int) -> int:
    depth = 0
    for i in range(open_idx, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return len(text)


def parse_css(text: str) -> List[Tuple[Tuple[str, ...], str, Dict[str, str]]]:
    """[(media_stack, selector, declarations)] — @media nesting preserved."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    rules: List[Tuple[Tuple[str, ...], str, Dict[str, str]]] = []
    stack: List[str] = []
    prelude = ""
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "{":
            head = prelude.strip()
            prelude = ""
            close = _matching_brace(text, i)
            if head.startswith("@"):
                if re.match(r"@media\b", head, re.I):
                    stack.append(head)
                    i += 1
                    continue
                i = close + 1          # @font-face / @supports / @keyframes
                continue
            decls = parse_decls(text[i + 1:close])
            for sel in split_selectors(head):
                rules.append((tuple(stack), sel, decls))
            i = close + 1
            continue
        if ch == "}":
            if stack:
                stack.pop()
            prelude = ""
            i += 1
            continue
        prelude += ch
        i += 1
    return rules


def split_selectors(head: str) -> List[str]:
    out, depth, buf = [], 0, ""
    for ch in head:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(buf.strip())
            buf = ""
            continue
        buf += ch
    if buf.strip():
        out.append(buf.strip())
    return [s for s in out if s]


def media_ok(stack: Sequence[str], viewport: int) -> bool:
    for query in stack:
        if not any(_query_ok(q, viewport) for q in split_selectors(query[len("@media"):])):
            return False
    return True


def _query_ok(query: str, viewport: int) -> bool:
    q = query.strip().lower()
    if not q:
        return True
    if "print" in q or "prefers-" in q or "hover" in q or "pointer" in q:
        return False
    if not re.fullmatch(r"[\s()a-z0-9.:,\-/*]*", q):
        return False
    ok = True
    for m in re.finditer(r"\(\s*(min|max)-width\s*:\s*(\d+(?:\.\d+)?)px\s*\)", q):
        bound = float(m.group(2))
        if m.group(1) == "max" and viewport > bound:
            ok = False
        if m.group(1) == "min" and viewport < bound:
            ok = False
    if re.search(r"\(\s*[^)]*\)", q) and not re.search(r"width", q):
        return False                      # height / orientation / unknown feature
    return ok


class Compound:
    __slots__ = ("tag", "classes", "ids", "attrs")

    def __init__(self, text: str) -> None:
        self.tag: Optional[str] = None
        self.classes: List[str] = []
        self.ids: List[str] = []
        self.attrs: List[Tuple[str, Optional[str]]] = []
        i, n = 0, len(text)
        while i < n:
            ch = text[i]
            if ch == "*":
                i += 1
            elif ch in ".#":
                j = i + 1
                while j < n and (text[j].isalnum() or text[j] in "-_"):
                    j += 1
                (self.classes if ch == "." else self.ids).append(text[i + 1:j])
                i = j
            elif ch == "[":
                j = text.index("]", i) if "]" in text[i:] else n
                name, _, val = text[i + 1:j].partition("=")
                self.attrs.append((name.strip().lower(),
                                   val.strip().strip("\"'") or None))
                i = j + 1
            else:
                j = i
                while j < n and (text[j].isalnum() or text[j] == "-"):
                    j += 1
                if j == i:
                    j = i + 1
                self.tag = text[i:j].lower()
                i = j

    def matches(self, el: Dict[str, object]) -> bool:
        if self.tag and self.tag != el["tag"]:
            return False
        classes = el["classes"]
        for c in self.classes:
            if c not in classes:
                return False
        for i in self.ids:
            if i != el["id"]:
                return False
        attrs = el["attrs"]
        for name, val in self.attrs:
            if name not in attrs or (val is not None and attrs[name] != val):
                return False
        return True

    def specificity(self) -> Tuple[int, int, int]:
        return (len(self.ids), len(self.classes) + len(self.attrs),
                1 if self.tag else 0)


def compile_selector(sel: str) -> Optional[List[Tuple[str, Compound]]]:
    sel = sel.strip()
    if not sel or ":" in sel or "@" in sel or "+" in sel or "~" in sel:
        return None                      # states, pseudo-elements, sibling combinators
    chain: List[Tuple[str, Compound]] = []
    for m in re.finditer(r"\s*(>)?\s*([^\s>]+)", sel):
        comb = ">" if (m.group(1) or (chain and chain[-1][0] == ">")) else " "
        chain.append((comb, Compound(m.group(2))))
    return chain or None


def match_chain(chain: Sequence[Tuple[str, Compound]],
                path: Sequence[Dict[str, object]]) -> bool:
    """Right-to-left selector match; ``chain[i][0]`` is the combinator that
    relates ``chain[i - 1]`` to ``chain[i]``."""
    idx = len(path) - 1
    if idx < 0 or not chain[-1][1].matches(path[idx]):
        return False
    for i in range(len(chain) - 1, 0, -1):
        comb = chain[i][0]
        comp = chain[i - 1][1]
        if comb == ">":
            idx -= 1
            if idx < 0 or not comp.matches(path[idx]):
                return False
            continue
        while idx >= 0 and not comp.matches(path[idx]):
            idx -= 1
        if idx < 0:
            return False
        idx -= 1
    return True


class StyleSheet:
    def __init__(self) -> None:
        self.rules: List[Tuple[Tuple[str, ...], List[Tuple[str, Compound]], Dict[str, str]]] = []

    def add(self, text: str) -> None:
        for media, sel, decls in parse_css(text):
            chain = compile_selector(sel)
            if chain:
                self.rules.append((media, chain, decls))

    def cascade(self, path: Sequence[Dict[str, object]], viewport: int) -> Dict[str, str]:
        best: Dict[str, Tuple[Tuple[Tuple[int, int, int], int], str]] = {}
        for order, (media, chain, decls) in enumerate(self.rules):
            if not media_ok(media, viewport):
                continue
            if not match_chain(chain, path):
                continue
            spec = (sum(c.specificity()[0] for _, c in chain),
                    sum(c.specificity()[1] for _, c in chain),
                    sum(c.specificity()[2] for _, c in chain))
            for name, value in decls.items():
                key = (spec, order)
                cur = best.get(name)
                if cur is None or key >= cur[0]:
                    best[name] = (key, value)
        return {k: v for k, (_, v) in best.items()}


# ------------------------------------------------------------------ HTML walk
class _Doc(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: List[Dict[str, object]] = []
        self.imgs: List[Dict[str, object]] = []
        self.styles: List[str] = []
        self.sheets: List[str] = []
        self._in_style = False
        self._buf: List[str] = []

    def _el(self, tag: str, attrs) -> Dict[str, object]:
        d = {k.lower(): (v if v is not None else "") for k, v in attrs}
        return {"tag": tag.lower(), "attrs": d,
                "id": d.get("id", ""),
                "classes": set((d.get("class") or "").split()),
                "inline": parse_decls(d.get("style", ""))}

    def handle_starttag(self, tag: str, attrs) -> None:
        el = self._el(tag, attrs)
        if tag.lower() == "img":
            self.imgs.append({"el": el, "path": list(self.stack) + [el]})
            return
        if tag.lower() == "style":
            self._in_style = True
            self._buf = []
        if tag.lower() == "link":
            rel = (el["attrs"].get("rel") or "").lower().split()
            href = el["attrs"].get("href", "")
            if "stylesheet" in rel and href:
                self.sheets.append(href)
        if tag.lower() not in VOID:
            self.stack.append(el)

    def handle_startendtag(self, tag: str, attrs) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "style" and self._in_style:
            self._in_style = False
            self.styles.append("".join(self._buf))
        if t not in VOID and self.stack:
            for i in range(len(self.stack) - 1, -1, -1):
                if self.stack[i]["tag"] == t:
                    del self.stack[i:]
                    break

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self._buf.append(data)


# --------------------------------------------------------------- ratio logic
def parse_ratio(value: Optional[str]) -> Optional[float]:
    if not value:
        return None
    v = value.strip().lower()
    v = re.sub(r"\bauto\b", "", v).strip()
    if not v:
        return None
    if "/" in v:
        a, _, b = v.partition("/")
        try:
            fa, fb = float(a), float(b)
        except ValueError:
            return None
        return fa / fb if fa > 0 and fb > 0 else None
    try:
        f = float(v)
    except ValueError:
        return None
    return f if f > 0 else None


def _constrained(value: Optional[str]) -> bool:
    return value is not None and value.strip().lower() not in AUTO_VALUES


def _num(value: Optional[str]) -> Optional[float]:
    if value is None:
        return None
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*", value)
    return float(m.group(1)) if m else None


def resolve_box(img: Dict[str, object], path: Sequence[Dict[str, object]],
                sheet: StyleSheet, viewport: int,
                intrinsic: Optional[Tuple[int, int]]
                ) -> Tuple[Optional[float], str, Dict[str, str], Optional[str]]:
    """(box_ratio, box_source, img_props, fit) — ratio None when unresolved."""
    props = sheet.cascade(path, viewport)
    props.update(img["inline"])
    own = parse_ratio(props.get("aspect-ratio"))
    fit = props.get("object-fit", "").strip().lower() or None
    if fit is None:
        for el in reversed(path[:-1]):
            anc = sheet.cascade(list(path[:path.index(el) + 1]), viewport)
            anc.update(el["inline"])
            f = anc.get("object-fit", "").strip().lower()
            if f:
                fit = f
                break
    if own:
        return own, "css_aspect_ratio", props, fit
    w_constrained = _constrained(props.get("width"))
    h_constrained = _constrained(props.get("height"))
    if w_constrained and h_constrained:
        for idx in range(len(path) - 2, -1, -1):
            anc = sheet.cascade(path[:idx + 1], viewport)
            anc.update(path[idx]["inline"])
            r = parse_ratio(anc.get("aspect-ratio"))
            if r:
                return r, f"ancestor_aspect_ratio:{path[idx]['tag']}", props, fit
        return None, "unresolved_fixed_box", props, fit
    dw, dh = _num(img["attrs"].get("width")), _num(img["attrs"].get("height"))
    if dw and dh:
        return dw / dh, "width_height_attributes", props, fit
    if intrinsic:
        return intrinsic[0] / intrinsic[1], "intrinsic_auto_height", props, fit
    return None, "unresolved", props, fit


def crop_loss(box: float, iw: int, ih: int) -> Tuple[float, str]:
    """Fraction (0-1) of the intrinsic image discarded by ``object-fit: cover``.

    Normalise the box to width 1 / height ``1/box`` and the image to ratio
    ``r = iw/ih`` at height 1. ``cover`` scales by ``max(1/r, 1/box)``, so the
    axis that overflows is cropped and the visible fraction of the image on
    that axis is ``min(r/box, box/r)``. A box wider than the image crops
    height; a narrower box crops width.
    """
    r = iw / ih
    loss = 1.0 - min(r / box, box / r)
    return loss, "width" if box < r else "height"


def letterbox_waste(box: float, iw: int, ih: int) -> float:
    """Fraction (0-1) of the box area left empty by ``object-fit: contain``.

    ``contain`` scales by ``min(1/r, 1/box)``; the drawn area over the box area
    is the same ``min(r/box, box/r)``, so the waste is its complement.
    """
    r = iw / ih
    return max(0.0, 1.0 - min(r / box, box / r))


def audit_page(page: Path, root: Path, sheet: StyleSheet, viewport: int,
               max_crop: float, tolerance: float) -> Dict[str, object]:
    src = page.read_text(encoding="utf-8", errors="replace")
    doc = _Doc()
    doc.feed(src)
    page_sheet = StyleSheet()
    page_sheet.rules = list(sheet.rules)
    for text in doc.styles:
        page_sheet.add(text)
    for href in doc.sheets:
        href_low = href.lower()
        if href_low.startswith(REMOTE_PREFIXES):
            continue
        target = (page.parent / unquote(urlsplit(href).path))
        if target.is_file():
            try:
                page_sheet.add(target.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                pass
    findings: List[Dict[str, object]] = []
    advisories: List[Dict[str, object]] = []
    skipped: List[Dict[str, str]] = []
    images: List[Dict[str, object]] = []
    for item in doc.imgs:
        el = item["el"]
        path = item["path"]
        ref = el["attrs"].get("src", "")
        if not ref and el["attrs"].get("data-src"):
            ref = el["attrs"]["data-src"]
        size, reason = decode_ref(ref, page, root)
        rel = page.name
        label = _label(ref)
        if size is None:
            skipped.append({"page": rel, "src": label, "reason": reason})
            continue
        iw, ih = size
        intrinsic_ratio = iw / ih
        box, box_source, props, fit = resolve_box(el, path, page_sheet,
                                                  viewport, size)
        row = {"page": rel, "src": label, "intrinsic": [iw, ih],
               "intrinsic_ratio": round(intrinsic_ratio, 4),
               "box_ratio": round(box, 4) if box else None,
               "box_source": box_source, "object_fit": fit or "fill(default)"}
        images.append(row)
        has_attrs = bool(_num(el["attrs"].get("width"))
                         and _num(el["attrs"].get("height")))
        if has_attrs and _constrained(props.get("width")) \
                and _constrained(props.get("height")):
            advisories.append({"code": "A3", "page": rel, "src": label,
                               "detail": "width/height attributes overridden by "
                                         "CSS on both axes; the UA aspect-ratio "
                                         "reservation is defeated"})
        if not box:
            continue
        drift = abs(box - intrinsic_ratio) / intrinsic_ratio
        row["ratio_drift"] = round(drift, 4)
        if drift <= tolerance:
            continue
        if fit == "cover":
            loss, axis = crop_loss(box, iw, ih)
            row["crop_loss_pct"] = round(loss * 100, 2)
            row["crop_axis"] = axis
            entry = {"page": rel, "src": label, "axis": axis,
                     "loss_pct": round(loss * 100, 2),
                     "box_ratio": round(box, 4), "intrinsic_ratio": round(intrinsic_ratio, 4),
                     "detail": f"object-fit:cover discards {loss * 100:.1f}% of the "
                               f"intrinsic {axis}"}
            if loss * 100 > max_crop:
                findings.append(dict(entry, code="C1"))
            else:
                advisories.append(dict(entry, code="A2"))
        elif fit == "contain":
            waste = letterbox_waste(box, iw, ih)
            row["letterbox_waste_pct"] = round(waste * 100, 2)
            entry = {"page": rel, "src": label,
                     "waste_pct": round(waste * 100, 2),
                     "box_ratio": round(box, 4),
                     "intrinsic_ratio": round(intrinsic_ratio, 4),
                     "detail": f"object-fit:contain leaves {waste * 100:.1f}% "
                               f"of the box empty"}
            if waste * 100 > max_crop:
                findings.append(dict(entry, code="C3"))
            else:
                advisories.append(dict(entry, code="A1"))
        elif box_source in ("css_aspect_ratio",) or box_source.startswith("ancestor_aspect_ratio"):
            row["distortion_pct"] = round(drift * 100, 2)
            findings.append({"code": "C2", "page": rel, "src": label,
                             "box_ratio": round(box, 4),
                             "intrinsic_ratio": round(intrinsic_ratio, 4),
                             "distortion_pct": round(drift * 100, 2),
                             "detail": f"no object-fit declared; UA default fill scales "
                                       f"the axes non-uniformly ({drift * 100:.1f}% "
                                       f"ratio drift)"})
    return {"page": rel_of(page, root), "images": images, "findings": findings,
            "advisories": advisories, "skipped": skipped}


def rel_of(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.name



def _label(ref: str, limit: int = 72) -> str:
    """Readable image identity: mime for data URIs, unquoted path otherwise."""
    ref = (ref or "").strip()
    if ref.lower().startswith(DATA_PREFIX):
        meta = ref[len(DATA_PREFIX):].partition(",")[0]
        mime = meta.partition(";")[0] or "data"
        kind = "base64" if ";base64" in meta.lower() else "url-encoded"
        return f"data:{mime},{kind}"
    out = unquote(urlsplit(ref).path or ref)
    return out if len(out) <= limit else out[:limit] + "…"


def audit(root: Path, glob_pat: str, viewport: int, max_crop: float,
          tolerance: float) -> Dict[str, object]:
    pages = sorted(root.glob(glob_pat))
    findings: List[Dict[str, object]] = []
    advisories: List[Dict[str, object]] = []
    skipped: List[Dict[str, str]] = []
    images: List[Dict[str, object]] = []
    page_rows: List[Dict[str, object]] = []
    for page in pages:
        res = audit_page(page, root, StyleSheet(), viewport, max_crop, tolerance)
        page_rows.append({"page": res["page"], "images": len(res["images"]),
                          "findings": len(res["findings"]),
                          "advisories": len(res["advisories"])})
        findings.extend(res["findings"])
        advisories.extend(res["advisories"])
        skipped.extend(res["skipped"])
        images.extend(res["images"])
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["code"]] = by_law.get(f["code"], 0) + 1
    adv_by_law: Dict[str, int] = {}
    for a in advisories:
        adv_by_law[a["code"]] = adv_by_law.get(a["code"], 0) + 1
    return {"schema": SCHEMA, "root": str(root), "glob": glob_pat,
            "viewport_px": viewport, "max_crop_pct": max_crop,
            "ratio_tolerance": tolerance,
            "pages": len(pages), "images": len(images),
            "findings_total": len(findings), "advisories_total": len(advisories),
            "skipped_total": len(skipped),
            "by_law": by_law, "advisories_by_law": adv_by_law,
            "findings": findings, "advisories": advisories,
            "skipped": skipped, "image_rows": images, "page_rows": page_rows}


def render_md(data: Dict[str, object]) -> str:
    lines = ["# Image aspect-ratio & crop audit", "",
             f"- schema: `{data['schema']}`",
             f"- root: `{data['root']}` · glob `{data['glob']}`",
             f"- viewport: {data['viewport_px']}px · max crop "
             f"{data['max_crop_pct']}% · tolerance {data['ratio_tolerance']}",
             f"- pages {data['pages']} · images judged {data['images']} · "
             f"skipped {data['skipped_total']}",
             f"- findings {data['findings_total']} {data['by_law']} · "
             f"advisories {data['advisories_total']} {data['advisories_by_law']}",
             ""]
    if data["findings"]:
        lines += ["## Findings", "", "| law | page | src | box | intrinsic | note |",
                  "|---|---|---|---|---|---|"]
        for f in data["findings"]:
            note = f.get("detail", "")
            if f["code"] == "C1":
                note = f"{f['loss_pct']}% of {f['axis']} cropped"
            if f["code"] == "C3":
                note = f"{f['waste_pct']}% of the box left empty"
            lines.append(f"| {f['code']} | {f['page']} | `{f['src']}` | "
                         f"{f.get('box_ratio')} | {f.get('intrinsic_ratio')} | {note} |")
        lines.append("")
    if data["advisories"]:
        lines += ["## Advisories", "", "| law | page | src | box | intrinsic | note |",
                  "|---|---|---|---|---|---|"]
        for a in data["advisories"]:
            note = a.get("detail", "")
            if a["code"] == "A1":
                note = f"{a['waste_pct']}% of box empty"
            if a["code"] == "A2":
                note = f"{a['loss_pct']}% of {a['axis']} cropped (under threshold)"
            lines.append(f"| {a['code']} | {a['page']} | `{a['src']}` | "
                         f"{a.get('box_ratio')} | {a.get('intrinsic_ratio')} | {note} |")
        lines.append("")
    if data["skipped"]:
        lines += ["## Skipped", "", "| page | src | reason |", "|---|---|---|"]
        for s in data["skipped"]:
            lines.append(f"| {s['page']} | `{s['src']}` | {s['reason']} |")
        lines.append("")
    if data["image_rows"]:
        lines += ["## Images", "",
                  "| page | src | intrinsic | box | source | fit | drift |",
                  "|---|---|---|---|---|---|---|"]
        for r in data["image_rows"]:
            lines.append(f"| {r['page']} | `{r['src']}` | {r['intrinsic'][0]}x"
                         f"{r['intrinsic'][1]} | {r['box_ratio']} | {r['box_source']} | "
                         f"{r['object_fit']} | {r.get('ratio_drift', '—')} |")
        lines.append("")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default="site", help="site root (default: site)")
    ap.add_argument("--glob", default="*.html", help="page glob under root")
    ap.add_argument("--viewport", type=int, default=1280,
                    help="viewport width used to resolve @media width queries")
    ap.add_argument("--max-crop", type=float, default=20.0,
                    help="percent of one axis a cover crop may discard before C1")
    ap.add_argument("--ratio-tolerance", type=float, default=0.01,
                    help="relative ratio drift treated as equal")
    ap.add_argument("--json", dest="json_out", help="write JSON report here")
    ap.add_argument("--md", dest="md_out", help="write Markdown report here")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"error: --root not a directory: {root}", file=sys.stderr)
        return 1
    try:
        data = audit(root, args.glob, args.viewport, args.max_crop,
                     args.ratio_tolerance)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    md = render_md(data)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(data, indent=2) + "\n",
                                       encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(md + "\n", encoding="utf-8")
    if not args.quiet:
        print(md)
    return 2 if data["findings_total"] else 0


if __name__ == "__main__":
    sys.exit(main())
