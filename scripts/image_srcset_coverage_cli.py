#!/usr/bin/env python3
"""W117 (mm2, 2026-12-24) — image srcset / sizes / hint COVERAGE report.

Read-only stdlib CLI. Walks HTML under ``--root`` (default ``site``), parses
every ``<img>`` / ``<source>`` / ``<picture>`` with ``html.parser``, and
reports the PRESENCE coverage of three axes — ``srcset``, ``sizes`` and
``width``+``height`` hints — plus the element-context legality laws that no
sibling auditor owns.

Why a coverage tool and not a fifth srcset linter: the lane already has
``check_srcset_width_audit.py`` (W104), which validates the VALUE of a
``srcset``/``sizes`` pair that IS present, and
``check_img_loading_attrs.py`` (W113), which lints loading/decoding legality
and box truth. Neither answers "what fraction of images are responsive at
all", and both have scope limits this CLI deliberately spans:

* W104's ``Y3 img_no_srcset`` advisory only fires for a raster ``<img>`` at
  least ``--min-fluid-width`` (1200) CSS px wide, so a narrower raster with
  no ``srcset`` is invisible to it. ``A1`` here fires at ANY declared width
  and the census splits the count at W104's own 1200px threshold, so the
  owner can read exactly which rows W104 already reports and which it
  cannot. (Live ``site`` 2026-12-24: all 43 no-srcset rasters are >=1200px,
  so the under-gate half is 0 today — the axis is real, the rows are not.)
* W113 skips fragments (pages with no ``<html>``) and suppresses every
  ``<img>`` inside ``noscript`` / ``template`` / ``dialog`` / ``hidden`` /
  ``aria-hidden="true"`` / ``display:none``. This CLI counts those imgs
  (``suppressed_imgs``; fragments are counted per page in
  ``fragment_pages``) and lints their hints, so a template that ships an
  unsized hero inside a ``<dialog>`` is not silently outside every
  auditor's denominator.
* No sibling tracks the PARENT of a ``<source>``. W104 collects ``<source>``
  tags but never looks at what contains them, so it cannot see the
  media-vs-picture attribute rules below.

Laws (schema ``l3-portfolio/image-srcset-coverage/v1``).

Errors (rc 1):

E1 source_attr_not_allowed       a ``<source>`` whose parent is ``<video>``
                                 or ``<audio>`` carrying ``srcset``,
                                 ``sizes``, ``width`` or ``height``: those
                                 four are "Not allowed if the parent is
                                 <audio> or <video>" (developer.mozilla.org/
                                 docs/Web/HTML/Reference/Elements/source,
                                 fetched live 2026-12-24). A stray copy-
                                 pasted ``srcset`` on a video source is
                                 inert, and a ``width``/``height`` there is
                                 silently ignored.
E2 picture_source_missing_srcset a ``<source>`` whose parent is ``<picture>``
                                 with no ``srcset`` — srcset is "Required if
                                 the parent of <source> is <picture>" (same
                                 MDN page). The source contributes nothing
                                 and the picture silently degrades to its
                                 ``<img>`` fallback.
E3 picture_source_src_not_allowed a ``<source>`` under ``<picture>`` carrying
                                 ``src`` — "Not allowed if the parent is
                                 <picture>" (same page).
E4 picture_without_img           a ``<picture>`` with no ``<img>`` child:
                                 "you must always include an <img> with a
                                 fallback image" (same page). Without it
                                 there is no fallback and no alt text.
E5 source_no_resource            a ``<source>`` under a media parent (or an
                                 unknown parent, i.e. malformed markup) with
                                 neither ``src`` nor ``srcset`` — a dead
                                 element the browser skips. Under
                                 ``<picture>`` the more specific E2 fires
                                 instead, so this never double-reports.

Advisories (rc-neutral unless ``--strict-advisories``):

A1 raster_img_no_srcset          a LOCAL raster ``<img>`` (.png .jpg .jpeg
                                 .webp .avif .gif .bmp .tiff) with no
                                 ``srcset`` at all, at any declared width —
                                 a phone downloads the full asset
                                 (web.dev/articles/responsive-images). The
                                 detail states whether W104's 1200px Y3 gate
                                 already reports the row. Vector (``.svg``)
                                 and inline (``data:``/``blob:``) sources are
                                 exempt: an SVG scales by definition and an
                                 inline payload is already in the document.
                                 Remote rasters are counted in the census but
                                 never fire A1 — this CLI does not fetch, so
                                 it cannot know whether a CDN serves a
                                 responsive derivative.
A2 img_hint_missing              an ``<img>`` that reserves no box: missing
                                 ``width`` and/or ``height`` (or a value that
                                 is not a positive integer) with no inline
                                 ``aspect-ratio`` in ``style`` — the browser
                                 cannot compute the intrinsic ratio before
                                 the bytes land, so the page reflows
                                 (web.dev/articles/optimize-cls). Overlaps
                                 W113's ``L4`` on the imgs W113 does see;
                                 this CLI adds the suppressed and fragment
                                 remainder and distinguishes an ABSENT
                                 attribute from an INVALID one (``width="100%"``
                                 is present and still reserves nothing).

rc law: 0 clean (advisories allowed unless ``--strict-advisories``), 1 errors,
2 bad invocation / IO fault, 3 SFW violation.

SFW fail-closed: every page path and every ``src`` / ``srcset`` / ``sizes`` /
``alt`` / ``type`` / ``media`` value is tokenized against the banned
vocabulary; a hit aborts BEFORE any report is produced — rc 3, nothing
written. ``;base64,`` payloads are opaque bytes rather than vocabulary and are
not tokenized; percent-encoded ``data:`` URIs still are.

Determinism: findings sort by (page, line, code, detail); pages sort by path;
two runs over the same tree are byte-identical.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/image-srcset-coverage/v1"
VERSION = "1.0.0"
DEFAULT_ROOT = "site"
# Mirrors check_srcset_width_audit.py DEFAULT_MIN_FLUID_WIDTH: below this
# declared width W104's Y3 advisory cannot fire, so a raster with no srcset
# is outside every sibling auditor's denominator. Not a CLI knob — it is
# W104's threshold, and a second value here would only mislabel the split.
W104_Y3_GATE = 1200

LAWS: Dict[str, str] = {
    "E1": "source_attr_not_allowed",
    "E2": "picture_source_missing_srcset",
    "E3": "picture_source_src_not_allowed",
    "E4": "picture_without_img",
    "E5": "source_no_resource",
    "A1": "raster_img_no_srcset",
    "A2": "img_hint_missing",
}

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")
_INT_RE = re.compile(r"^\s*(\d+)\s*$")
_ASPECT_INLINE_RE = re.compile(r"aspect-ratio\s*:", re.I)
_HIDDEN_RE = re.compile(r"display\s*:\s*none", re.I)
_RASTER_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".webp", ".avif",
                              ".gif", ".bmp", ".tiff"})
_INLINE_PREFIXES = ("data:", "blob:")
_REMOTE_PREFIXES = ("http://", "https://", "//")
_VOID_ELEMENTS = frozenset({
    "img", "br", "hr", "input", "meta", "link", "source", "area", "base",
    "col", "embed", "param", "track", "wbr",
})
_NOLOAD_PARENTS = frozenset({"noscript", "template", "dialog"})
_MEDIA_PARENTS = frozenset({"video", "audio"})
_MEDIA_ILLEGAL_ATTRS = ("srcset", "sizes", "width", "height")
_SCANNED_ATTRS = ("src", "srcset", "sizes", "alt", "type", "media")


class SfwViolation(Exception):
    """Raised before any report is produced when a banned token is found."""


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def _short(url: str, n: int = 96) -> str:
    return url if len(url) <= n else url[:n] + f"...(+{len(url) - n} chars)"


def _positive_int(value: Optional[str]) -> int:
    m = _INT_RE.match(value or "")
    return int(m.group(1)) if m and int(m.group(1)) > 0 else 0


def _md(text: str) -> str:
    """Escape a value for a Markdown table cell."""
    return text.replace("\\", "\\\\").replace("|", "\\|").replace(
        "\n", " ").replace("\r", " ")


# ------------------------------------------------------------------ collector

class Collector(HTMLParser):
    """Tag collector that keeps the parent context W104 discards."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.has_html = False
        self.imgs: List[Dict[str, Any]] = []
        self.sources: List[Dict[str, Any]] = []
        self.pictures: List[Dict[str, Any]] = []
        self._stack: List[str] = []
        self._supp: Optional[int] = None
        self._pic_at: Dict[int, Dict[str, Any]] = {}

    def _open_picture(self) -> Optional[Dict[str, Any]]:
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i] == "picture":
                return self._pic_at.get(i)
        return None

    def handle_starttag(self, tag: str, attrs: List[Any]) -> None:
        merged = {k.lower(): (v or "") for k, v in attrs}
        line = self.getpos()[0]
        if tag == "html":
            self.has_html = True
        parent = self._stack[-1] if self._stack else None
        if tag == "img":
            self.imgs.append({"attrs": merged, "line": line,
                              "suppressed": self._supp is not None})
            pic = self._open_picture()
            if pic is not None:
                pic["has_img"] = True
            return
        if tag == "source":
            self.sources.append({"attrs": merged, "line": line,
                                 "parent": parent})
            pic = self._open_picture()
            if pic is not None:
                pic["sources"] += 1
            return
        if tag == "picture":
            rec = {"line": line, "has_img": False, "sources": 0}
            self.pictures.append(rec)
            self._pic_at[len(self._stack)] = rec
        if tag in _VOID_ELEMENTS:
            return
        self._stack.append(tag)
        hide_here = (tag in _NOLOAD_PARENTS
                     or "hidden" in merged
                     or (merged.get("aria-hidden") or "").strip().lower()
                     == "true"
                     or bool(_HIDDEN_RE.search(merged.get("style") or "")))
        if hide_here and self._supp is None:
            self._supp = len(self._stack)

    def handle_startendtag(self, tag: str, attrs: List[Any]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if not self._stack or self._stack[-1] != tag:
            return
        self._stack.pop()
        self._pic_at.pop(len(self._stack), None)
        if self._supp is not None and len(self._stack) < self._supp:
            self._supp = None


# --------------------------------------------------------------------- judge

def _classify_src(src: str) -> str:
    """'none' | 'inline' | 'remote' | 'local'."""
    if not src:
        return "none"
    low = src.lower()
    if low.startswith(_INLINE_PREFIXES):
        return "inline"
    if src.startswith(_REMOTE_PREFIXES):
        return "remote"
    return "local"


def _suffix(src: str) -> str:
    return Path(src.split("?")[0].split("#")[0]).suffix.lower()


def judge_page(rel: str, col: Collector) -> Tuple[List[Dict[str, Any]],
                                                  Dict[str, int]]:
    findings: List[Dict[str, Any]] = []
    cen = {"imgs": len(col.imgs), "with_srcset": 0, "with_sizes": 0,
           "with_hints": 0, "raster_imgs": 0, "vector_imgs": 0,
           "inline_imgs": 0, "remote_imgs": 0, "no_src_imgs": 0,
           "suppressed_imgs": 0, "raster_no_srcset": 0,
           "raster_no_srcset_under_gate": 0, "sources": len(col.sources),
           "sources_under_picture": 0, "sources_under_media": 0,
           "pictures": len(col.pictures)}

    def fire(line: int, code: str, detail: str) -> None:
        findings.append({"where": f"{rel}:{line}", "page": rel, "line": line,
                         "code": code, "law": LAWS[code],
                         "severity": "advisory" if code.startswith("A")
                         else "error", "detail": detail})

    for img in col.imgs:
        a = img["attrs"]
        line = img["line"]
        for key in _SCANNED_ATTRS:
            val = a.get(key, "")
            if val and ";base64," not in val[:64]:
                hit = sfw_scan(val)
                if hit:
                    raise SfwViolation(
                        f"{rel}:{line}: banned token {hit!r} in img {key}")
        src = a.get("src", "").strip()
        srcset = a.get("srcset", "").strip()
        sizes = a.get("sizes", "").strip()
        kind = _classify_src(src)
        if img["suppressed"]:
            cen["suppressed_imgs"] += 1
        if srcset:
            cen["with_srcset"] += 1
        if sizes:
            cen["with_sizes"] += 1

        w_raw, h_raw = a.get("width"), a.get("height")
        w_val, h_val = _positive_int(w_raw), _positive_int(h_raw)
        if w_val and h_val:
            cen["with_hints"] += 1
        inline_ar = bool(_ASPECT_INLINE_RE.search(a.get("style") or ""))

        if kind == "none":
            cen["no_src_imgs"] += 1
        elif kind == "inline":
            cen["inline_imgs"] += 1
        elif kind == "remote":
            cen["remote_imgs"] += 1
        else:
            if _suffix(src) in _RASTER_SUFFIXES:
                cen["raster_imgs"] += 1
            else:
                cen["vector_imgs"] += 1

        # --- A1: local raster with no srcset, at any width
        if kind == "local" and _suffix(src) in _RASTER_SUFFIXES and not srcset:
            cen["raster_no_srcset"] += 1
            if w_val >= W104_Y3_GATE:
                note = ("also reported by W104 Y3 at its "
                        f"{W104_Y3_GATE}px gate")
            else:
                cen["raster_no_srcset_under_gate"] += 1
                note = (f"below W104's {W104_Y3_GATE}px Y3 gate — no sibling "
                        f"auditor reports it")
            desc = f"{w_val}px" if w_val else "unwidthed"
            fire(line, "A1",
                 f"{desc} raster src={_short(src)!r} has no srcset — {note}")

        # --- A2: no reserved box
        if not (w_val and h_val) and not inline_ar:
            absent = [n for n, raw in (("width", w_raw), ("height", h_raw))
                      if raw is None or not raw.strip()]
            invalid = [n for n, raw, val in (("width", w_raw, w_val),
                                             ("height", h_raw, h_val))
                       if raw is not None and raw.strip() and not val]
            parts: List[str] = []
            if absent:
                parts.append("absent " + " and ".join(absent))
            for name in invalid:
                raw = a.get(name, "")
                parts.append(f"invalid {name}={_short(raw.strip(), 32)!r} "
                             f"(not a positive integer)")
            fire(line, "A2",
                 f"<img src={_short(src or '(none)', 48)!r}> reserves no box: "
                 f"{'; '.join(parts)} and no inline aspect-ratio")

    for s in col.sources:
        a = s["attrs"]
        line = s["line"]
        parent = s["parent"]
        for key in _SCANNED_ATTRS:
            val = a.get(key, "")
            if val and ";base64," not in val[:64]:
                hit = sfw_scan(val)
                if hit:
                    raise SfwViolation(
                        f"{rel}:{line}: banned token {hit!r} in source {key}")
        src = a.get("src", "").strip()
        srcset = a.get("srcset", "").strip()
        if parent in _MEDIA_PARENTS:
            cen["sources_under_media"] += 1
            bad = [k for k in _MEDIA_ILLEGAL_ATTRS if a.get(k, "").strip()]
            if bad:
                fire(line, "E1",
                     f"<source> under <{parent}> carries "
                     f"{', '.join(bad)} — not allowed on a media source")
            if not src and not srcset:
                fire(line, "E5",
                     f"<source> under <{parent}> has neither src nor srcset — "
                     f"a dead element the browser skips")
        elif parent == "picture":
            cen["sources_under_picture"] += 1
            if not srcset:
                fire(line, "E2",
                     "<source> under <picture> has no srcset — srcset is "
                     "required there, so the source contributes nothing")
            if src:
                fire(line, "E3",
                     f"<source> under <picture> carries src="
                     f"{_short(src)!r} — not allowed on a picture source")
        else:
            if not src and not srcset:
                where = f"<{parent}>" if parent else "no open parent"
                fire(line, "E5",
                     f"<source> under {where} has neither src nor srcset — a "
                     f"dead element the browser skips")

    for pic in col.pictures:
        if not pic["has_img"]:
            fire(pic["line"], "E4",
                 f"<picture> with {pic['sources']} source(s) and no <img> "
                 f"child — no fallback image and no alt text")

    return findings, cen


def _pct(part: int, whole: int) -> float:
    return round(100.0 * part / whole, 1) if whole else 0.0


def judge_root(root: Path, excludes: Tuple[str, ...] = ()) -> Dict[str, Any]:
    if not root.is_dir():
        raise FileNotFoundError(f"root is not a directory: {root}")
    pages = [p for p in sorted(root.rglob("*.html"))
             if p.is_file() and ".git" not in p.parts
             and not any(p.match(g) or str(p.relative_to(root)).startswith(
                 g.rstrip("/*") + "/") for g in excludes)]

    findings: List[Dict[str, Any]] = []
    per_page: List[Dict[str, Any]] = []
    totals: Dict[str, int] = {}
    fragment_pages = 0
    for page in pages:
        rel = page.relative_to(root).as_posix()
        hit = sfw_scan(rel)
        if hit:
            raise SfwViolation(f"{rel}: banned token {hit!r} in page path")
        text = page.read_text(encoding="utf-8", errors="replace")
        col = Collector()
        try:
            col.feed(text)
            col.close()
        except Exception:
            pass
        if not col.has_html:
            fragment_pages += 1
        page_findings, cen = judge_page(rel, col)
        findings.extend(page_findings)
        for k, v in cen.items():
            totals[k] = totals.get(k, 0) + v
        if cen["imgs"] or cen["sources"] or cen["pictures"]:
            per_page.append({"page": rel, **cen})

    findings.sort(key=lambda f: (f["page"], f["line"], f["code"],
                                 f["detail"]))
    per_page.sort(key=lambda r: r["page"])
    errors = sum(1 for f in findings if f["severity"] == "error")
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1

    imgs = totals.get("imgs", 0)
    census = {
        **totals,
        "srcset_pct": _pct(totals.get("with_srcset", 0), imgs),
        "sizes_pct": _pct(totals.get("with_sizes", 0), imgs),
        "hints_pct": _pct(totals.get("with_hints", 0), imgs),
    }
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "root": str(root),
        "fluid_gate": W104_Y3_GATE,
        "html_files": len(pages),
        "fragment_pages": fragment_pages,
        "census": census,
        "pages": per_page,
        "findings": findings,
        "summary": {"errors": errors,
                    "advisories": len(findings) - errors,
                    "by_law": dict(sorted(by_law.items()))},
        "clean": errors == 0,
        "clean_strict": not findings,
    }


# ------------------------------------------------------------------- render

def render_md(rep: Dict[str, Any]) -> str:
    c = rep["census"]
    s = rep["summary"]
    out = [f"# image srcset / sizes / hint coverage — `{rep['root']}`\n",
           f"Schema `{rep['schema']}` v{rep['version']} · "
           f"{rep['html_files']} html files "
           f"({rep['fragment_pages']} fragments) · {c.get('imgs', 0)} imgs · "
           f"{c.get('sources', 0)} sources · {c.get('pictures', 0)} pictures "
           f"· fluid gate {rep['fluid_gate']}px\n",
           "## Coverage\n",
           "| axis | covered | total | pct |", "|---|---|---|---|",
           f"| srcset | {c.get('with_srcset', 0)} | {c.get('imgs', 0)} | "
           f"{c['srcset_pct']}% |",
           f"| sizes | {c.get('with_sizes', 0)} | {c.get('imgs', 0)} | "
           f"{c['sizes_pct']}% |",
           f"| width+height hints | {c.get('with_hints', 0)} | "
           f"{c.get('imgs', 0)} | {c['hints_pct']}% |",
           "",
           f"imgs: {c.get('raster_imgs', 0)} local raster · "
           f"{c.get('vector_imgs', 0)} vector · "
           f"{c.get('inline_imgs', 0)} inline · "
           f"{c.get('remote_imgs', 0)} remote · "
           f"{c.get('no_src_imgs', 0)} no src · "
           f"{c.get('suppressed_imgs', 0)} suppressed "
           f"(noscript/template/dialog/hidden) · "
           f"{rep['fragment_pages']} on fragment pages",
           f"raster imgs with no srcset: {c.get('raster_no_srcset', 0)} "
           f"({c.get('raster_no_srcset_under_gate', 0)} below the "
           f"{rep['fluid_gate']}px W104 Y3 gate)",
           f"sources: {c.get('sources_under_picture', 0)} under <picture> · "
           f"{c.get('sources_under_media', 0)} under <video>/<audio> · "
           f"pictures: {c.get('pictures', 0)}\n"]
    if rep["pages"]:
        out += ["## Per-page coverage\n",
                "| page | imgs | srcset | sizes | hints | raster | "
                "raster no-srcset | sources |", "|---|---|---|---|---|---|---|---|"]
        for r in rep["pages"]:
            out.append(f"| `{_md(r['page'])}` | {r['imgs']} | "
                       f"{r['with_srcset']} | {r['with_sizes']} | "
                       f"{r['with_hints']} | {r['raster_imgs']} | "
                       f"{r['raster_no_srcset']} | {r['sources']} |")
        out.append("")
    if not rep["findings"]:
        out.append("**Clean** — every source is legal for its parent and "
                   "every local raster declares a srcset.\n")
        return "\n".join(out)
    out += ["## Findings\n", f"**{s['errors']} errors, {s['advisories']} "
            f"advisories.**\n",
            "| where | law | severity | detail |", "|---|---|---|---|"]
    for f in rep["findings"]:
        out.append(f"| `{_md(f['where'])}` | {f['law']} | {f['severity']} | "
                   f"{_md(f['detail'])} |")
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    a = ap.parse_args(argv)
    try:
        rep = judge_root(Path(a.root), tuple(a.exclude))
    except SfwViolation as exc:
        print(f"image_srcset_coverage_cli: SFW LAW VIOLATION — report NOT "
              f"written: {exc}", file=sys.stderr)
        return 3
    except (FileNotFoundError, OSError) as exc:
        print(f"image_srcset_coverage_cli: {exc}", file=sys.stderr)
        return 2
    if a.json_out:
        Path(a.json_out).write_text(
            json.dumps(rep, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if a.md_out:
        Path(a.md_out).write_text(render_md(rep), encoding="utf-8")
    if a.json:
        print(json.dumps(rep, indent=1, sort_keys=True))
    else:
        print(render_md(rep), end="")
    if not rep["clean"]:
        return 1
    if a.strict_advisories and not rep["clean_strict"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
