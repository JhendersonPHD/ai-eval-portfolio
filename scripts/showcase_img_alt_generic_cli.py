#!/usr/bin/env python3
"""showcase_img_alt_generic_cli.py — FT7 Wave 79: image alt-text length + generic-filename detector.

Whole-page <img> audit (local HTML fixtures). Distinct from showcase_alt_len_cli.py
(length/punctuation shape) and showcase_alt_text_cli.py (presence/duplicate/filename):
this one keys on whether the alt text is *derived from a generic source filename*
(camera/phone/sequence names) or is itself a generic placeholder, plus length in
both characters and words. Laws:
  A1 missing alt attribute, A2 empty/whitespace alt,
  A3 alt < --min-len (default 8 chars) / A4 alt > --max-len (default 200 chars),
  A5 alt word count > --max-words (default 30),
  A6 alt equals src basename (with extension), A7 alt equals src filename stem,
  A8 alt contains src stem (stem >= 4 chars, normalized),
  A9 src filename is generic (IMG_/DSC_/Screenshot/WhatsApp/download/untitled/
     file<N>/pic<N>/image<N>/photo<N> patterns),
  A10 alt is a single generic word (image/photo/picture/screenshot/download/
     untitled/placeholder/alt/img/pic/graphic),
  A11 alt contains an image extension (.jpg/.jpeg/.png/.webp/.avif/.gif/.svg),
  A12 duplicate alt for different src.
Decorative images (role=presentation|none, aria-hidden=true) exempt from all laws.
Stdlib HTMLParser; rc 0 clean / 1 findings / 2 usage-IO. Air-gap guard.
Ref: https://www.w3.org/WAI/standards-guidelines/wcag/ (alt text should describe
content, not repeat the filename).
"""
from __future__ import annotations
import argparse, json, os, re, sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/showcase-img-alt-generic/v1"
BANNED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
BANNED_NEEDLES = ("/mnt/backup",)
GENERIC_WORDS = {"image", "photo", "picture", "screenshot", "download", "untitled",
                 "placeholder", "alt", "img", "pic", "graphic", "file", "image1"}
GENERIC_SRC = re.compile(
    r"^(img|dsc|dscn|pic|photo|image|file|download|untitled|screenshot|whatsapp[ _-]?image|"
    r"p\d{4,}|screenshot[ _-]?\(?\d)[ _-]?\d*[ _-]*(\.\w+)?$", re.I)
GENERIC_SRC2 = re.compile(
    r"^(img|dsc|pic|photo|image|file|download|untitled|screenshot)[ _-]?\d+(\.\w+)?$", re.I)
EXT_RE = re.compile(r"\.(jpe?g|png|webp|avif|gif|svg)$", re.I)
VOID = {"img", "br", "hr", "input", "meta", "link", "source", "track", "wbr",
        "area", "base", "col", "embed"}


class InputError(Exception):
    pass


def guard_path(path: str) -> Path:
    norm = os.path.normpath(os.path.abspath(os.path.expanduser(path)))
    if any(norm == p or norm.startswith(p + "/") for p in BANNED_PREFIXES) or any(n in norm for n in BANNED_NEEDLES):
        raise InputError(f"guarded path (L2/L3 air-gap): {path}")
    return Path(norm)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def _basename(src: str) -> str:
    return src.split("?")[0].split("#")[0].rstrip("/").rsplit("/", 1)[-1]


def _stem(base: str) -> str:
    return base.rsplit(".", 1)[0] if "." in base else base


class ImgParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.imgs = []  # (line, attrs dict)
    def handle_starttag(self, tag, attrs):
        if tag == "img":
            self.imgs.append((self.getpos()[0], dict(attrs)))


def scan_file(path: Path, *, min_len=8, max_len=200, max_words=30) -> dict:
    if min_len < 0 or max_len < min_len or max_words < 1:
        raise InputError("--min-len/--max-len/--max-words out of range")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        raise InputError(f"{path}: {e}")
    p = ImgParser(); p.feed(text)
    errors = []
    def add(law, line, msg):
        errors.append({"law": law, "line": line, "message": msg})
    seen_alt = {}  # normalized alt -> first (src, line)
    for line, attrs in p.imgs:
        if (attrs.get("role") or "").strip().lower() in ("presentation", "none") \
                or (attrs.get("aria-hidden") or "").strip().lower() == "true":
            continue
        src = (attrs.get("src") or "").strip()
        base = _basename(src) if src else ""
        stem = _stem(base) if base else ""
        if "alt" not in attrs:
            add("A1", line, f"missing alt (src={src!r})")
            continue
        alt = attrs.get("alt") or ""
        stripped = alt.strip()
        if not stripped:
            add("A2", line, f"empty alt (src={src!r})")
            continue
        if len(stripped) < min_len:
            add("A3", line, f"alt too short ({len(stripped)} < {min_len}): {stripped!r}")
        if len(stripped) > max_len:
            add("A4", line, f"alt too long ({len(stripped)} > {max_len})")
        if len(stripped.split()) > max_words:
            add("A5", line, f"alt too many words ({len(stripped.split())} > {max_words})")
        if base:
            if stripped.lower() == base.lower():
                add("A6", line, f"alt equals src basename {base!r}")
            elif stem and stripped.lower() == stem.lower():
                add("A7", line, f"alt equals src filename stem {stem!r}")
            elif len(_norm(stem)) >= 4 and stem.lower() in stripped.lower():
                add("A8", line, f"alt contains src stem {stem!r}: {stripped!r}")
            if GENERIC_SRC.match(base) or GENERIC_SRC2.match(base) or re.match(r"^(screenshot|whatsapp)", base, re.I):
                add("A9", line, f"generic source filename: {base!r}")
        if stripped.lower() in GENERIC_WORDS or re.fullmatch(r"(image|photo|picture|pic|img|file)\d+", stripped, re.I):
            add("A10", line, f"generic alt: {stripped!r}")
        if EXT_RE.search(stripped):
            add("A11", line, f"alt contains image extension: {stripped!r}")
        key = _norm(stripped)
        if key in seen_alt and seen_alt[key][0] != src:
            add("A12", line, f"duplicate alt for different src (first at line {seen_alt[key][1]}): {stripped!r}")
        else:
            seen_alt.setdefault(key, (src, line))
    return {"schema": SCHEMA, "file": str(path),
            "images": len(p.imgs),
            "errors": sorted(errors, key=lambda e: (e["line"], e["law"]))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("targets", nargs="+", help="HTML files to check")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--min-len", type=int, default=8)
    ap.add_argument("--max-len", type=int, default=200)
    ap.add_argument("--max-words", type=int, default=30)
    args = ap.parse_args(argv)
    try:
        results = [scan_file(guard_path(t), min_len=args.min_len, max_len=args.max_len,
                             max_words=args.max_words) for t in args.targets]
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            for e in r["errors"]:
                print(f"{r['file']}:{e['line']} {e['law']} {e['message']}")
            print(f"{r['file']}: {r['images']} images, {len(r['errors'])} findings")
    return 1 if any(r["errors"] for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
