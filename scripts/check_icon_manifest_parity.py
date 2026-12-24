#!/usr/bin/env python3
"""W106 (mm2, 2026-12-24) — favicon / apple-touch-icon / manifest icon parity.

Read-only stdlib CLI. Walks HTML under ``--root`` (default ``site``), parses
every ``<link>`` start tag with ``html.parser``, collects the icon relations
(``icon``, ``shortcut icon``, ``apple-touch-icon``, ``apple-touch-icon-precomposed``,
``mask-icon``, ``manifest``), follows each manifest, and audits every icon
reference for existence, non-emptiness and image validity. It then checks
that the whole page set agrees on one icon set.

Laws (schema ``l3-portfolio/icon-manifest-parity/v1``), all errors:

I1 icon_ref_missing_file      a local icon ``href`` (or manifest ``src``)
                              resolves to no file on disk. A dead icon is a
                              silent 404: the browser falls back to
                              ``/favicon.ico`` and the tab, bookmark and home
                              screen show a blank or default glyph.
I2 icon_file_empty            the resolved file is zero bytes — served with a
                              200 and rendered as nothing.
I3 icon_file_not_image        the bytes do not match any known image
                              signature (PNG / JPEG / GIF / ICO / WebP / BMP /
                              SVG), or an ``.svg`` file is not well-formed XML
                              with an ``<svg>`` root. A ``.png`` that is really
                              HTML (a soft-404 or a GitHub Pages error page)
                              is the common case and is invisible to every
                              link checker.
I4 icon_type_mismatch         a declared ``type`` (link attribute or manifest
                              ``type``) contradicts the sniffed type, or the
                              file extension contradicts the sniffed type. The
                              UA skips a candidate whose declared type it
                              cannot support, so a wrong ``type`` silently
                              removes the icon from selection.
I5 icon_sizes_invalid         a ``sizes`` token is neither ``any`` nor a
                              positive ``WxH`` pair, or one ``sizes``
                              attribute repeats a token. Per
                              developer.mozilla.org/docs/Web/HTML/Reference/
                              Elements/link the attribute is a space-separated
                              list of ``WxH`` or ``any``; the manifest
                              ``sizes`` member uses the same format
                              (developer.mozilla.org/docs/Web/Manifest/icons).
I6 manifest_unparseable       ``<link rel="manifest">`` resolves to a file that
                              is not a JSON object, or whose ``icons`` member
                              is present and is not an array of objects.
I7 icon_ref_outside_root      a local reference resolves outside ``--root``.

Advisories (rc-neutral):

A1 no_apple_touch_icon        no ``apple-touch-icon`` anywhere in the page set.
                              iOS ignores ``rel="icon"`` for the home screen
                              and screenshots the page instead; MDN's link
                              reference documents ``apple-touch-icon`` as the
                              platform-specific relation for this.
A2 no_manifest_link           no ``<link rel="manifest">`` in the page set, so
                              there is no installable-icon set at all.
A3 raster_icon_without_sizes  a raster icon carries no ``sizes``. MDN: "For
                              raster formats like PNG, specifying the exact
                              available sizes is recommended"; without it the
                              UA may pick a candidate too small and upscale.
A4 svg_icon_sizes_not_any     a vector icon whose ``sizes`` is not ``any``.
                              MDN: "For vector formats like SVG, you can use
                              ``any`` to indicate scalability."
A5 icon_set_mismatch          pages disagree on their icon set. The minority
                              pages are listed; a page missing an icon the
                              rest of the site ships is a copy-paste omission,
                              not a design choice.
A6 manifest_icon_purpose_invalid
                              a manifest icon ``purpose`` is not a
                              space-separated subset of ``any`` / ``maskable``
                              / ``monochrome``. MDN: an icon whose purposes
                              are all unrecognized is ignored entirely.
A7 remote_icon_ref            an ``http(s)`` / protocol-relative icon
                              reference — not existence-checked here.
A8 icon_ref_inline            a ``data:`` / ``blob:`` icon reference — inline
                              by definition, not checked.

SFW fail-closed: every page path, every href / src, every ``sizes`` and
``type`` value and every manifest icon string is tokenized against the banned
vocabulary; a hit aborts BEFORE any report is produced — rc 3, nothing
written. base64 payloads are opaque bytes rather than vocabulary, so a
``;base64,`` value is not tokenized; percent-encoded ``data:`` URIs still are.

Strict gates (W110): ``--require-manifest`` promotes the site-level ``A2``
(no ``<link rel=manifest>``) advisory and ``--require-apple-touch-icon``
promotes ``A1`` (no ``apple-touch-icon``) from rc-neutral to rc-1. Chrome's
installability check needs a manifest with icons
(developer.chrome.com/docs/lighthouse/pwa/manual-icon-audit) and iOS
Add-to-Home-Screen falls back to a page screenshot without an
apple-touch-icon (developer.apple.com/design/human-interface-guidelines/icons),
so in a PWA gate these are failures, not advice. Only A1/A2 are promoted:
other advisories (A3..A8) stay advisory even under the gates, and under
``--strict-advisories`` everything is promoted as before. The report carries
``strict_gates`` with the active flag names and the promoted finding count.

rc law: 0 clean (advisories allowed unless --strict-advisories; gates add
"no promoted advisory"), 1 errors or promoted gate advisories,
2 bad invocation, 3 SFW violation.

Usage:
    check_icon_manifest_parity.py [--root DIR] [--exclude GLOB]...
        [--strict-advisories] [--require-manifest] [--require-apple-touch-icon]
        [--json] [--md-out FILE] [--json-out FILE]

Verification (W106):
    python3 scripts/check_icon_manifest_parity.py --root site --json
    python3 -m pytest test_check_icon_manifest_parity.py -q
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import unquote

SCHEMA = "l3-portfolio/icon-manifest-parity/v1"
DEFAULT_ROOT = "site"

LAWS: Dict[str, str] = {
    "I1": "icon_ref_missing_file",
    "I2": "icon_file_empty",
    "I3": "icon_file_not_image",
    "I4": "icon_type_mismatch",
    "I5": "icon_sizes_invalid",
    "I6": "manifest_unparseable",
    "I7": "icon_ref_outside_root",
    "A1": "no_apple_touch_icon",
    "A2": "no_manifest_link",
    "A3": "raster_icon_without_sizes",
    "A4": "svg_icon_sizes_not_any",
    "A5": "icon_set_mismatch",
    "A6": "manifest_icon_purpose_invalid",
    "A7": "remote_icon_ref",
    "A8": "icon_ref_inline",
}
ERROR_CODES = frozenset(k for k in LAWS if k.startswith("I"))
ADVISORY_CODES = frozenset(k for k in LAWS if k.startswith("A"))

# W110 strict gates: CLI flag -> advisory code promoted to rc-1.
GATE_CODES: Dict[str, str] = {
    "--require-manifest": "A2",
    "--require-apple-touch-icon": "A1",
}

ICON_RELS = frozenset({
    "icon", "shortcut icon", "apple-touch-icon",
    "apple-touch-icon-precomposed", "mask-icon",
})
MANIFEST_REL = "manifest"
VALID_PURPOSES = frozenset({"any", "maskable", "monochrome"})

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")
_SIZE_RE = re.compile(r"^(\d+)x(\d+)$")
_REMOTE_PREFIXES = ("http://", "https://", "//")
_INLINE_PREFIXES = ("data:", "blob:")

# sniffed type -> (canonical mime, extensions that may declare it)
_SIGNATURES: List[Tuple[bytes, str]] = [
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"BM", "image/bmp"),
]
_EXT_MIME: Dict[str, str] = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".gif": "image/gif", ".bmp": "image/bmp", ".webp": "image/webp",
    ".ico": "image/x-icon", ".svg": "image/svg+xml",
}
_RASTER_MIMES = frozenset({
    "image/png", "image/jpeg", "image/gif", "image/bmp", "image/webp",
    "image/x-icon", "image/vnd.microsoft.icon",
})
_MIME_ALIASES = {
    "image/vnd.microsoft.icon": "image/x-icon",
    "image/icon": "image/x-icon",
    "image/x-png": "image/png",
    "image/jpg": "image/jpeg",
}


class SfwViolation(Exception):
    """Raised before any report is produced when a banned token is found."""


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


# ------------------------------------------------------------------- sniffing

def sniff_mime(head: bytes, path: Path) -> Tuple[Optional[str], Optional[str]]:
    """Return ``(mime, error)``. ``mime`` is None when unrecognised."""
    for sig, mime in _SIGNATURES:
        if head.startswith(sig):
            return mime, None
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp", None
    if head[:4] == b"\x00\x00\x01\x00":
        return "image/x-icon", None
    text = head.decode("utf-8", "replace").lstrip("\ufeff").lstrip()
    if text.startswith("<"):
        try:
            root = ET.fromstring(path.read_bytes())
        except ET.ParseError as exc:
            return None, "svg not well-formed XML: %s" % exc
        tag = root.tag.rsplit("}", 1)[-1].lower()
        if tag != "svg":
            return None, "xml root is <%s>, not <svg>" % tag
        return "image/svg+xml", None
    return None, "no known image signature"


def norm_mime(value: str) -> str:
    v = value.strip().lower()
    return _MIME_ALIASES.get(v, v)


def sizes_error(value: str) -> Optional[str]:
    """None when ``value`` is a valid icon sizes list, else the reason."""
    tokens = value.split()
    if not tokens:
        return "empty sizes"
    seen: Set[str] = set()
    for tok in tokens:
        if tok in seen:
            return "duplicate size token %r" % tok
        seen.add(tok)
        if tok == "any":
            continue
        m = _SIZE_RE.match(tok)
        if not m:
            return "size token %r is neither 'any' nor WxH" % tok
        if int(m.group(1)) <= 0 or int(m.group(2)) <= 0:
            return "size token %r has a non-positive dimension" % tok
    return None


# ------------------------------------------------------------------ collecting

class IconLinkParser(HTMLParser):
    """Collect ``<link>`` start tags whose rel is an icon or manifest rel."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: List[Dict[str, Optional[str]]] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag != "link":
            return
        a = {k.lower(): (v or "") for k, v in attrs}
        rel = " ".join(a.get("rel", "").lower().split())
        if rel in ICON_RELS or rel == MANIFEST_REL:
            self.links.append({
                "rel": rel,
                "href": a.get("href", "").strip(),
                "sizes": a.get("sizes", "").strip(),
                "type": a.get("type", "").strip(),
            })


def iter_pages(root: Path, excludes: List[str]) -> List[Path]:
    import fnmatch
    out: List[Path] = []
    for p in sorted(root.rglob("*.html")):
        rel = p.relative_to(root).as_posix()
        if any(fnmatch.fnmatch(rel, pat) for pat in excludes):
            continue
        out.append(p)
    return out


def resolve(base_dir: Path, ref: str, root: Path) -> Tuple[Optional[Path], Optional[str]]:
    """Local ref -> (path, error_code). Remote/inline -> (None, None)."""
    if not ref:
        return None, "I1"
    low = ref.lower()
    if low.startswith(_REMOTE_PREFIXES):
        return None, None
    if low.startswith(_INLINE_PREFIXES):
        return None, None
    target = unquote(ref.split("#", 1)[0].split("?", 1)[0])
    if not target:
        return None, "I1"
    p = (base_dir / target).resolve()
    try:
        p.relative_to(root.resolve())
    except ValueError:
        return p, "I7"
    return p, None


class Auditor:
    def __init__(self, root: Path, excludes: List[str]) -> None:
        self.root = root
        self.excludes = excludes
        self.findings: List[Dict[str, Any]] = []
        self.checked: Dict[str, Dict[str, object]] = {}
        self.icon_sets: Dict[Tuple[Tuple[str, str], ...], List[str]] = {}
        self.manifests: Set[str] = set()
        self.apple_touch = 0
        self.pages = 0
        self.manifest_icons = 0

    def add(self, code: str, page: str, ref: str, detail: str) -> None:
        self.findings.append({
            "code": code, "law": LAWS[code], "page": page,
            "ref": ref, "detail": detail,
            "severity": "error" if code in ERROR_CODES else "advisory",
        })

    # -- per file ---------------------------------------------------------
    def check_file(self, path: Path, declared_type: str, page: str,
                   ref: str, sizes: str) -> Optional[str]:
        """Audit one resolved icon file. Returns the sniffed mime or None."""
        if not path.is_file():
            self.add("I1", page, ref, "resolves to no file: %s" % path)
            return None
        if path.stat().st_size == 0:
            self.add("I2", page, ref, "file is zero bytes: %s" % path)
            return None
        mime, err = sniff_mime(path.read_bytes()[:4096], path)
        if mime is None:
            self.add("I3", page, ref, "%s (%s)" % (err, path.name))
            return None
        ext_mime = _EXT_MIME.get(path.suffix.lower())
        if ext_mime and norm_mime(ext_mime) != mime:
            self.add("I4", page, ref,
                     "extension %s implies %s but bytes are %s"
                     % (path.suffix, ext_mime, mime))
        if declared_type and norm_mime(declared_type) != mime:
            self.add("I4", page, ref,
                     "declared type %s but bytes are %s" % (declared_type, mime))
        if mime in _RASTER_MIMES and not sizes:
            self.add("A3", page, ref,
                     "raster %s icon declares no sizes" % mime)
        if mime == "image/svg+xml" and sizes and sizes != "any":
            self.add("A4", page, ref,
                     "vector icon sizes %r is not 'any'" % sizes)
        return mime

    # -- manifest ---------------------------------------------------------
    def check_manifest(self, path: Path, page: str, ref: str) -> None:
        if not path.is_file():
            self.add("I1", page, ref, "manifest resolves to no file: %s" % path)
            return
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            self.add("I6", page, ref, "manifest is not JSON: %s" % exc)
            return
        if not isinstance(doc, dict):
            self.add("I6", page, ref, "manifest root is not an object")
            return
        icons = doc.get("icons")
        if icons is None:
            return
        if not isinstance(icons, list) or any(not isinstance(i, dict) for i in icons):
            self.add("I6", page, ref, "manifest icons is not an array of objects")
            return
        for entry in icons:
            self.manifest_icons += 1
            src = str(entry.get("src", "")).strip()
            sizes = str(entry.get("sizes", "")).strip()
            mtype = str(entry.get("type", "")).strip()
            purpose = str(entry.get("purpose", "")).strip()
            label = "manifest:%s" % (src or "<no src>")
            if sfw_scan(src) or sfw_scan(sizes) or sfw_scan(mtype) or sfw_scan(purpose):
                raise SfwViolation("manifest icon field")
            if not src:
                self.add("I1", page, label, "manifest icon has no src")
                continue
            if purpose and not set(purpose.split()) <= VALID_PURPOSES:
                self.add("A6", page, label,
                         "purpose %r is not a subset of any/maskable/monochrome"
                         % purpose)
            if sizes:
                err = sizes_error(sizes)
                if err:
                    self.add("I5", page, label, err)
            p, code = resolve(path.parent, src, self.root)
            if code == "I7":
                self.add("I7", page, label, "resolves outside root: %s" % src)
                continue
            if p is None:
                self.add("A7" if src.lower().startswith(_REMOTE_PREFIXES) else "A8",
                         page, label, "not existence-checked: %s" % src)
                continue
            self.check_file(p, mtype, page, label, sizes)

    # -- pages ------------------------------------------------------------
    def run(self) -> None:
        for page in iter_pages(self.root, self.excludes):
            self.pages += 1
            rel_page = page.relative_to(self.root).as_posix()
            if sfw_scan(rel_page):
                raise SfwViolation(rel_page)
            parser = IconLinkParser()
            parser.feed(page.read_text(encoding="utf-8", errors="replace"))
            parser.close()
            entries: List[Tuple[str, str]] = []
            for link in parser.links:
                rel, href = link["rel"] or "", link["href"] or ""
                sizes, mtype = link["sizes"] or "", link["type"] or ""
                if sfw_scan(href) or sfw_scan(sizes) or sfw_scan(mtype):
                    raise SfwViolation(href or rel)
                if rel == MANIFEST_REL:
                    self.manifests.add(href)
                    p, code = resolve(page.parent, href, self.root)
                    if code == "I7":
                        self.add("I7", rel_page, href, "resolves outside root")
                    elif p is None:
                        self.add("A7" if href.lower().startswith(_REMOTE_PREFIXES)
                                 else "A8", rel_page, href, "not checked: %s" % href)
                    else:
                        self.check_manifest(p, rel_page, href)
                    continue
                if rel.startswith("apple-touch-icon"):
                    self.apple_touch += 1
                if sizes:
                    err = sizes_error(sizes)
                    if err:
                        self.add("I5", rel_page, href, err)
                p, code = resolve(page.parent, href, self.root)
                if code == "I7":
                    self.add("I7", rel_page, href, "resolves outside root")
                    continue
                if p is None:
                    self.add("A7" if href.lower().startswith(_REMOTE_PREFIXES)
                             else "A8", rel_page, href, "not checked: %s" % href)
                    continue
                self.check_file(p, mtype, rel_page, href, sizes)
                entries.append((rel, p.relative_to(self.root.resolve()).as_posix()))
            self.icon_sets.setdefault(tuple(sorted(entries)), []).append(rel_page)
        self.finalize()

    def finalize(self) -> None:
        if self.pages and not self.apple_touch:
            self.add("A1", "<site>", "", "no apple-touch-icon in %d pages" % self.pages)
        if self.pages and not self.manifests:
            self.add("A2", "<site>", "", "no <link rel=manifest> in %d pages" % self.pages)
        if len(self.icon_sets) > 1:
            ranked = sorted(self.icon_sets.items(), key=lambda kv: -len(kv[1]))
            majority = ranked[0]
            for sig, pages in ranked[1:]:
                missing = sorted(set(majority[0]) - set(sig))
                self.add("A5", pages[0], "",
                         "%d/%d pages use a different icon set; missing %s"
                         % (len(pages), self.pages, missing or "nothing"))
                for pg in pages[1:]:
                    self.add("A5", pg, "",
                             "same minority icon set as %s" % pages[0])


def build_report(auditor: Auditor, strict: bool,
                 require_manifest: bool = False,
                 require_apple_touch_icon: bool = False) -> Dict[str, Any]:
    errors = [f for f in auditor.findings if f["severity"] == "error"]
    advisories = [f for f in auditor.findings if f["severity"] == "advisory"]
    by_code: Dict[str, int] = {}
    for f in auditor.findings:
        by_code[str(f["law"])] = by_code.get(str(f["law"]), 0) + 1
    gates = {
        "--require-manifest": require_manifest,
        "--require-apple-touch-icon": require_apple_touch_icon,
    }
    active = sorted(k for k, on in gates.items() if on)
    wanted = {GATE_CODES[k] for k in active}
    promoted = [f for f in advisories if f["code"] in wanted]
    return {
        "schema": SCHEMA,
        "root": auditor.root.as_posix(),
        "pages": auditor.pages,
        "manifests": sorted(auditor.manifests),
        "manifest_icons": auditor.manifest_icons,
        "icon_sets": [
            {"refs": [list(r) for r in sig], "pages": len(pgs)}
            for sig, pgs in sorted(auditor.icon_sets.items(), key=lambda kv: -len(kv[1]))
        ],
        "errors": len(errors),
        "advisories": len(advisories),
        "strict_gates": {
            "active": active,
            "promoted": len(promoted),
            "promoted_codes": sorted({str(f["code"]) for f in promoted}),
        },
        "finding_codes": dict(sorted(by_code.items())),
        "findings": auditor.findings,
        "rc": 1 if errors or promoted or (strict and advisories) else 0,
    }


def render_md(rep: Dict[str, Any]) -> str:
    lines = ["# Icon / manifest parity audit", "",
             "- schema: `%s`" % rep["schema"],
             "- root: `%s`" % rep["root"],
             "- pages: %d | manifests: %d | manifest icons: %d"
             % (rep["pages"], len(rep["manifests"]), rep["manifest_icons"]),
             "- errors: %d | advisories: %d" % (rep["errors"], rep["advisories"]),
             ("- strict gates: %s (%d promoted)"
              % (", ".join(rep["strict_gates"]["active"]) or "none",
                 rep["strict_gates"]["promoted"]))
             if rep.get("strict_gates", {}).get("active") else "",
             "", "| code | law | page | ref | detail |", "|---|---|---|---|---|"]
    for f in rep["findings"]:
        lines.append("| %s | %s | `%s` | `%s` | %s |" % (
            f["code"], f["law"], f["page"], f["ref"],
            str(f["detail"]).replace("|", "\\|")))
    lines += ["", "## Icon sets", ""]
    for s in rep["icon_sets"]:
        refs = ", ".join("%s=%s" % (r[0], r[1]) for r in s["refs"]) or "(none)"
        lines.append("- %d page(s): %s" % (s["pages"], refs))
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--require-manifest", action="store_true",
                    help="exit 1 when A2 (no manifest link) fires")
    ap.add_argument("--require-apple-touch-icon", action="store_true",
                    help="exit 1 when A1 (no apple-touch-icon) fires")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print("root is not a directory: %s" % root, file=sys.stderr)
        return 2
    auditor = Auditor(root, args.exclude)
    try:
        auditor.run()
    except SfwViolation as exc:
        print("SFW violation, nothing written: %s" % exc, file=sys.stderr)
        return 3
    rep = build_report(auditor, args.strict_advisories,
                       require_manifest=args.require_manifest,
                       require_apple_touch_icon=args.require_apple_touch_icon)
    if args.md_out:
        Path(args.md_out).write_text(render_md(rep), encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(rep, indent=1, ensure_ascii=True) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(rep, indent=1, ensure_ascii=True))
    else:
        print("icon parity: %d pages, %d errors, %d advisories"
              % (rep["pages"], rep["errors"], rep["advisories"]))
        for code, n in rep["finding_codes"].items():
            print("  %-32s %d" % (code, n))
    return int(rep["rc"])


if __name__ == "__main__":
    sys.exit(main())
