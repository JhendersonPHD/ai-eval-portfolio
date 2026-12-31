#!/usr/bin/env python3
"""W104 (mm2, 2026-12-24) — responsive srcset/sizes + image-existence audit.

Read-only stdlib CLI. Walks HTML under ``--root`` (default ``site``), parses
every ``<img>`` / ``<source>`` start tag with ``html.parser``, and audits the
``srcset`` / ``sizes`` attributes plus the on-disk existence of every local
image reference.

Laws (schema ``l3-portfolio/srcset-width-audit/v1``), all errors:

X1 candidate_missing_file    a local ``srcset`` candidate URL resolves to no
                             file on disk. A dead candidate is silently
                             dropped by the browser, so the breakpoint list
                             degrades without any visible error
                             (github.com/gjtorikian/html-proofer/issues/724).
X2 srcset_descriptor_invalid a candidate descriptor is not a positive ``NNw``
                             width or ``N.Nx`` density descriptor, or the
                             candidate list mixes width and density
                             descriptors, or ``sizes`` is present while a
                             candidate carries no width descriptor — the
                             validator rejects the whole attribute
                             (rocketvalidator.com/html-validation/bad-value-
                             for-attribute-srcset-on-element-img-expected-
                             width-descriptor-but-found-x-at-y-when-the-
                             sizes-attribute-is-present-all-image-candidate-
                             strings-must-specify-a-width). A
                             descriptor-less candidate inside a width list
                             defaults to 1x and is the same violation.
X3 widths_not_ascending      the ``NNw`` descriptors of one ``srcset`` must be
                             STRICTLY ascending. This is a hygiene rule, NOT
                             a spec violation: per html.spec.whatwg.org/
                             multipage/images.html the UA selects by
                             effective size regardless of order, so a
                             descending or duplicated list is legal but
                             unreadable and hides a copy-paste error. It
                             matches sibling tools/check_srcset.py S1.
X4 srcset_without_sizes      ``srcset`` with width descriptors and no
                             ``sizes``: the browser cannot compute the layout
                             width and falls back to the FIRST candidate,
                             defeating the list (html.spec.whatwg.org/
                             multipage/images.html#srcset-attribute;
                             rocketvalidator.com/html-validation/when-the-
                             srcset-attribute-has-any-image-candidate-string-
                             with-a-width-descriptor-the-sizes-attribute-
                             must-also-be-specified).
X5 sizes_invalid             ``sizes`` must parse as the source-size-list
                             grammar: comma-separated items, each an optional
                             parenthesized media condition followed by a
                             length with a CSS unit, or the ``auto`` keyword
                             (developer.mozilla.org/docs/Web/HTML/Element/img;
                             polytraffic.com/articles/responsive-images-
                             srcset-sizes-guide). ``calc()`` is NOT accepted —
                             the spec's sizes parser takes a plain CSS length.
X7 img_src_missing_file      a local plain ``src`` resolves to no file.

Advisories (rc-neutral):

Y1 density_only_srcset       ``srcset`` with only ``x`` descriptors — not
                             fluid; it selects by DPR, not layout width.
Y2 sizes_without_srcset      ``sizes`` declared with no ``srcset`` — a dead
                             declaration (nothing to select from).
Y3 img_no_srcset             a raster ``<img>`` at least ``--min-fluid-width``
                             (default 1200) CSS px wide with no ``srcset`` at
                             all — a phone downloads the full desktop asset
                             (web.dev/articles/responsive-images).
Y4 remote_candidate         an ``http(s)``/protocol-relative candidate or
                             ``src`` — not existence-checked here. ``data:``
                             and ``blob:`` refs are counted as
                             ``inline_refs`` and fire nothing: they are
                             inline by definition, not remote.
Y5 ref_outside_root          a local reference resolves outside ``--root``.

SFW fail-closed: every page path, every candidate URL, every ``src``, every
``sizes`` value and every ``alt`` is tokenized against the banned vocabulary;
a hit aborts BEFORE any report is produced — rc 3, nothing written. base64
payloads are opaque bytes rather than vocabulary, so a ``;base64,`` value is
not tokenized; percent-encoded ``data:`` URIs still are.

rc law: 0 clean (advisories allowed unless --strict-advisories), 1 errors,
2 bad invocation, 3 SFW violation.

Usage:
    check_srcset_width_audit.py [--root DIR] [--exclude GLOB]...
        [--min-fluid-width N] [--strict-advisories] [--json]
        [--md-out FILE] [--json-out FILE]

Verification (W104):
    python3 scripts/check_srcset_width_audit.py --root site --json
    python3 -m pytest test_check_srcset_width_audit.py -q
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import unquote

SCHEMA = "l3-portfolio/srcset-width-audit/v1"
DEFAULT_ROOT = "site"
DEFAULT_MIN_FLUID_WIDTH = 1200

LAWS: Dict[str, str] = {
    "X1": "candidate_missing_file",
    "X2": "srcset_descriptor_invalid",
    "X3": "widths_not_ascending",
    "X4": "srcset_without_sizes",
    "X5": "sizes_invalid",
    "X7": "img_src_missing_file",
    "Y1": "density_only_srcset",
    "Y2": "sizes_without_srcset",
    "Y3": "img_no_srcset",
    "Y4": "remote_candidate",
    "Y5": "ref_outside_root",
}

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")
_WIDTH_RE = re.compile(r"^(\d+)w$")
_DENSITY_RE = re.compile(r"^(\d+(?:\.\d+)?)x$")
_LENGTH_RE = re.compile(
    r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:px|em|rem|ex|ch|lh|rlh|vw|vh|vmin|vmax|"
    r"svw|svh|lvw|lvh|dvw|dvh|cm|mm|in|pt|pc|q|%)$", re.I)
_RASTER_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".webp", ".avif",
                              ".gif", ".bmp", ".tiff"})
_REMOTE_PREFIXES = ("http://", "https://", "//", "mailto:")
_MEDIA_TYPES = frozenset({"all", "screen", "print", "speech", "tty", "tv",
                          "projection", "handheld", "braille", "embossed",
                          "aural"})


class SfwViolation(Exception):
    """Raised before any report is produced when a banned token is found."""


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


# --------------------------------------------------------------- srcset parse

def parse_srcset(value: str) -> List[Tuple[str, str]]:
    """HTML-spec image candidate list -> [(url, descriptor)].

    Splits on commas that terminate a candidate; a URL ending in a comma has
    no descriptor. Commas inside a parenthesized descriptor are kept.
    """
    out: List[Tuple[str, str]] = []
    i, n = 0, len(value)
    while i < n:
        while i < n and (value[i].isspace() or value[i] == ","):
            i += 1
        if i >= n:
            break
        start = i
        while i < n and not value[i].isspace():
            i += 1
        url = value[start:i]
        if url.endswith(","):
            out.append((url.rstrip(","), ""))
            continue
        buf: List[str] = []
        depth = 0
        while i < n:
            ch = value[i]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth = max(0, depth - 1)
            elif ch == "," and depth == 0:
                i += 1
                break
            buf.append(ch)
            i += 1
        out.append((url, " ".join("".join(buf).split())))
    return out


def sizes_error(value: str) -> Optional[str]:
    """None when ``value`` is a valid source-size-list, else the reason."""
    if not value.strip():
        return "empty sizes"
    for item in value.split(","):
        item = item.strip()
        if not item:
            return "empty item in sizes list"
        rest = item
        if rest.startswith("("):
            depth = 0
            for idx, ch in enumerate(rest):
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        cond = rest[1:idx].strip()
                        rest = rest[idx + 1:].strip()
                        break
            else:
                return f"unclosed media condition in {item!r}"
            if ":" not in cond and cond.lower() not in _MEDIA_TYPES \
                    and not cond.lower().startswith(("not ", "not(")):
                return (f"media condition ({cond}) has no feature colon and "
                        "is not a media type")
        if not rest:
            return f"media condition without a length in {item!r}"
        if rest == "auto":
            continue
        if not _LENGTH_RE.match(rest):
            return f"{rest!r} is not a length with a CSS unit"
    return None


# ------------------------------------------------------------------ html scan

class _TagCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: List[dict] = []

    def _add(self, tag: str, attrs: list) -> None:
        if tag in ("img", "source"):
            self.tags.append({"tag": tag,
                              "attrs": {k.lower(): (v or "") for k, v in attrs},
                              "line": self.getpos()[0]})

    def handle_starttag(self, tag: str, attrs: list) -> None:
        self._add(tag, attrs)

    def handle_startendtag(self, tag: str, attrs: list) -> None:
        self._add(tag, attrs)


# ------------------------------------------------------------------- judging

def _short(url: str, n: int = 96) -> str:
    return url if len(url) <= n else url[:n] + f"...(+{len(url) - n} chars)"


def _resolve(base: Path, root: Path, url: str) -> Tuple[str, Optional[Path]]:
    """('inline'|'remote'|'outside'|'local', path or None)."""
    if url.startswith(("data:", "blob:")):
        return "inline", None
    if url.startswith(_REMOTE_PREFIXES):
        return "remote", None
    clean = unquote(url.split("#")[0].split("?")[0])
    if not clean:
        return "local", None
    target = (root / clean.lstrip("/")) if clean.startswith("/") \
        else (base / clean)
    try:
        resolved = target.resolve()
        resolved.relative_to(root.resolve())
    except (ValueError, OSError):
        return "outside", None
    return "local", resolved


def judge_root(root: Path, excludes: Tuple[str, ...] = (),
               min_fluid_width: int = DEFAULT_MIN_FLUID_WIDTH) -> dict:
    if not root.is_dir():
        raise FileNotFoundError(f"root is not a directory: {root}")
    pages = [p for p in sorted(root.rglob("*.html"))
             if p.is_file() and ".git" not in p.parts
             and not any(p.match(g) or str(p.relative_to(root)).startswith(
                 g.rstrip("/*") + "/") for g in excludes)]

    findings: List[dict] = []
    n_tags = n_srcset = n_candidates = n_local = n_remote = n_inline = 0

    def fire(where: str, code: str, detail: str) -> None:
        findings.append({"where": where, "law": LAWS[code],
                         "code": code,
                         "severity": "advisory" if code.startswith("Y")
                         else "error", "detail": detail})

    for page in pages:
        rel = str(page.relative_to(root))
        text = page.read_text(encoding="utf-8", errors="replace")
        hit = sfw_scan(rel)
        if hit:
            raise SfwViolation(f"{rel}: banned token {hit!r} in path")
        col = _TagCollector()
        col.feed(text)
        for t in col.tags:
            where = f"{rel}:{t['line']}"
            a = t["attrs"]
            n_tags += 1
            for key in ("src", "srcset", "sizes", "alt"):
                val = a.get(key, "")
                # base64 payloads are opaque bytes, not vocabulary: scanning
                # them only risks false hits. Percent-encoded data: URIs and
                # every plain attribute value ARE scanned.
                if val and ";base64," not in val[:64]:
                    hit = sfw_scan(val)
                    if hit:
                        raise SfwViolation(
                            f"{where}: banned token {hit!r} in {key}")
            src = a.get("src", "").strip()
            if src:
                kind, path = _resolve(page.parent, root, src)
                if kind == "remote":
                    n_remote += 1
                    fire(where, "Y4",
                         f"src={_short(src)!r} is remote; not checked")
                elif kind == "outside":
                    fire(where, "Y5",
                         f"src={_short(src)!r} resolves outside root")
                elif kind == "inline":
                    n_inline += 1
                elif path is None or not path.is_file():
                    fire(where, "X7", f"src={_short(src)!r} not on disk")
            srcset = a.get("srcset", "").strip()
            sizes = a.get("sizes", "").strip()
            if not srcset:
                if sizes:
                    fire(where, "Y2", "sizes declared with no srcset")
                if t["tag"] == "img" and src:
                    suffix = Path(src.split("?")[0].split("#")[0]).suffix.lower()
                    try:
                        w = int(a.get("width", "0") or 0)
                    except ValueError:
                        w = 0
                    if suffix in _RASTER_SUFFIXES and w >= min_fluid_width:
                        fire(where, "Y3",
                             f"{w}px raster with no srcset — a phone "
                             f"downloads the full {w}px asset")
                continue
            n_srcset += 1
            cands = parse_srcset(srcset)
            widths: List[int] = []
            has_density = False
            no_desc = 0
            bad_desc = False
            for url, desc in cands:
                n_candidates += 1
                if not url:
                    fire(where, "X2", "empty candidate URL")
                    bad_desc = True
                    continue
                kind, path = _resolve(page.parent, root, url)
                if kind == "remote":
                    n_remote += 1
                    fire(where, "Y4",
                         f"candidate {_short(url)!r} is remote; not checked")
                elif kind == "outside":
                    fire(where, "Y5",
                         f"candidate {_short(url)!r} resolves outside root")
                elif kind == "inline":
                    n_inline += 1
                else:
                    n_local += 1
                    if path is None or not path.is_file():
                        fire(where, "X1",
                             f"candidate {_short(url)!r} not on disk")
                if not desc:
                    no_desc += 1
                    if sizes:
                        fire(where, "X2",
                             f"candidate {_short(url)!r} has no width "
                             "descriptor "
                             "while sizes is present")
                        bad_desc = True
                    continue
                mw = _WIDTH_RE.match(desc)
                md = _DENSITY_RE.match(desc)
                if mw:
                    w = int(mw.group(1))
                    if w <= 0:
                        fire(where, "X2",
                             f"descriptor {desc!r} is not a positive width")
                        bad_desc = True
                    else:
                        widths.append(w)
                elif md:
                    if float(md.group(1)) <= 0:
                        fire(where, "X2",
                             f"descriptor {desc!r} is not a positive density")
                        bad_desc = True
                    else:
                        has_density = True
                else:
                    fire(where, "X2",
                         f"descriptor {desc!r} is neither NNw nor N.Nx")
                    bad_desc = True
            if widths and has_density:
                fire(where, "X2",
                     "candidate list mixes width and density descriptors")
            if widths and no_desc:
                fire(where, "X2",
                     f"{no_desc} descriptor-less candidate(s) default to 1x "
                     "inside a width-descriptor list")
            if widths and any(b <= a for a, b in zip(widths, widths[1:])):
                fire(where, "X3",
                     f"width descriptors {widths} are not strictly ascending")
            if widths and not sizes:
                fire(where, "X4",
                     f"srcset has {len(widths)} width descriptors but no "
                     "sizes — the browser can only use the first candidate")
            if sizes:
                err = sizes_error(sizes)
                if err:
                    fire(where, "X5", err)
            if not widths and not bad_desc:
                fire(where, "Y1",
                     "srcset has no width descriptors — selects by DPR, "
                     "not by layout width")

    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    errors = sum(1 for f in findings if f["severity"] == "error")
    return {
        "schema": SCHEMA,
        "root": str(root),
        "min_fluid_width": min_fluid_width,
        "html_files": len(pages),
        "image_tags": n_tags,
        "srcset_tags": n_srcset,
        "candidates": n_candidates,
        "local_candidates": n_local,
        "remote_refs": n_remote,
        "inline_refs": n_inline,
        "findings": findings,
        "summary": {"errors": errors,
                    "advisories": len(findings) - errors,
                    "by_law": dict(sorted(by_law.items()))},
        "clean": errors == 0,
        "clean_strict": not findings,
    }


def render_md(rep: dict) -> str:
    s = rep["summary"]
    head = (f"# srcset / sizes / image-existence audit — `{rep['root']}`\n\n"
            f"Schema `{rep['schema']}` · {rep['html_files']} html files · "
            f"{rep['image_tags']} img/source tags · {rep['srcset_tags']} with "
            f"srcset · {rep['candidates']} candidates "
            f"({rep['local_candidates']} local, {rep['remote_refs']} remote "
            f"refs) · fluid threshold {rep['min_fluid_width']}px\n\n")
    if not rep["findings"]:
        return head + ("**Clean** — every candidate resolves, every "
                       "descriptor is ordered, every srcset has sizes.\n")
    lines = [head, f"**{s['errors']} errors, {s['advisories']} advisories.**\n",
             "| where | law | severity | detail |", "|---|---|---|---|"]
    for f in rep["findings"]:
        lines.append(f"| `{f['where']}` | {f['law']} | {f['severity']} | "
                     f"{f['detail']} |")
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--min-fluid-width", type=int,
                    default=DEFAULT_MIN_FLUID_WIDTH)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    a = ap.parse_args(argv)
    if a.min_fluid_width < 1:
        print("--min-fluid-width must be >= 1", file=sys.stderr)
        return 2
    try:
        rep = judge_root(Path(a.root), tuple(a.exclude), a.min_fluid_width)
    except SfwViolation as exc:
        print(f"check_srcset_width_audit: SFW LAW VIOLATION — report NOT "
              f"written: {exc}", file=sys.stderr)
        return 3
    except (FileNotFoundError, OSError) as exc:
        print(f"check_srcset_width_audit: {exc}", file=sys.stderr)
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
