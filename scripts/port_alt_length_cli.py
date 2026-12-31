#!/usr/bin/env python3
"""port_alt_length_cli.py — image ALT-LENGTH / filename-only / missing audit
across THREE local surfaces at once (W373 mm2). Read-only, stdlib-only,
offline: no network, no browser, no third-party parser, no image library.

WHY THIS IS NOT A SEVENTH GENERIC alt LINTER. Six alt tools ship in this repo
and their union covers the naive per-``<img>`` reading of "missing / short /
long / filename / role word / duplicate":

  * ``scripts/check_alt_text_quality.py`` (Q1-Q7, W-series) owns per-page alt
    CONTENT on HTML ``<img>`` with FIXED bounds 15/125 chars.
  * ``scripts/check_alt_coverage.py`` owns the strict coverage floor
    (no decorative allowance, width/height required).
  * ``scripts/check_accessibility_labels.py`` (W326) owns alt PRESENCE.
  * ``scripts/html_img_alt_length_lint_cli.py`` (W348) owns element scope
    (``img``/``area``/``input[type=image]``), length bands, speech time and
    cross-page duplicates — HTML ONLY.
  * ``scripts/img_alt_filename_redundancy_cli.py`` (W338) owns filename
    leakage and adjacent-text repetition — HTML ONLY.
  * ``scripts/portfolio_img_alt_quality_cli.py`` (W129) owns alt IN CONTEXT
    (link names, aria-label conflicts, figcaption restatement) — HTML ONLY.
  * ``scripts/showcase_img_alt_generic_cli.py`` owns generic-word alt and
    generic SOURCE names — HTML ONLY.
  * ``scripts/asset_budget_linter.py`` D4 owns manifest-alt PRESENCE only:
    it counts a non-empty ``alt``/``alt_text``/``altText`` and never judges
    what the string says, how long it is, or whether it is the file name.

The gaps measured in scripts/ before writing (grep ``!\\[`` across every alt
tool: only link/read-time tools touch markdown images, none grades their alt;
grep ``json`` in the four content linters: input manifests only, never an alt
population; grep caption-vs-alt on JSON entries: zero hits):

  G1 SURFACE SCOPE. Every alt-content linter above walks HTML. A portfolio
  ships the same image three ways — ``site/*.html``, ``docs/*.md`` case
  studies, and the JSON manifest a gallery renderer consumes — and only the
  first is graded. A 400-char alt or a bare ``chart-v3.png`` alt in the
  manifest is invisible to all six.
  G2 MARKDOWN HAS NO DECORATIVE ESCAPE HATCH. In HTML an empty alt is a
  legal decorative declaration when the tag says ``role="presentation"`` /
  ``aria-hidden="true"``. Markdown ``![](src)`` carries no attribute channel,
  so an empty bracket is an UNDECLARED blank name with no way to opt out —
  a different law (M3), not the HTML one.
  G3 CROSS-SOURCE DUPLICATES. Q6 is per-page, W348 L5 is cross-page but
  HTML-only. The same alt reused for two different images across an HTML page
  and a manifest entry is a defect no tool can see.
  G4 MANIFEST CAPTION RESTATEMENT. W129 A2 catches alt repeating its
  ``<figcaption>``. A manifest entry carrying both ``alt`` and
  ``caption``/``title``/``description`` with the same string is the same
  defect on a surface nobody reads.

LAWS (schema ``l3-portfolio/port-alt-length/v1``). Errors exit 1; advisories
pass unless ``--strict-advisories``:

  errors
    M1 alt_missing            image record carries no alt attribute/field at
                              all, and declares no decorative intent.
    M2 alt_blank_undeclared   alt present but blank/whitespace on a surface
                              that CAN declare decorative (HTML, JSON).
    M3 md_alt_empty           markdown ``![](src)`` — blank alt with no
                              attribute channel to declare decorative.
    F1 alt_filename_only      normalized alt IS the src stem, the basename,
                              or the raw src (with or without extension).
    V2 alt_over_hard          normalized alt longer than --hard-chars.
  advisories
    V1 alt_over_soft          normalized alt longer than --soft-chars.
    V3 alt_wordy              word count above --max-words.
    V4 alt_speech_slow        spoken duration above --max-speech-seconds at
                              --speech-wpm.
    X1 src_unresolvable       alt present, src missing/blank: F1 cannot be
                              evaluated for this record.
    X2 alt_duplicate_cross_source
                              one normalized alt used by >= 2 DISTINCT srcs
                              spanning >= 2 DIFFERENT source kinds
                              (html/md/json).
    X3 alt_restates_caption   manifest alt equals its own caption/title/
                              description field.
    D1 decorative_with_alt    record declares decorative intent but ships a
                              non-empty alt — the declaration and the string
                              contradict each other.

SOURCES (verified live 2026-12-29). WCAG sets NO character limit; the length
guidance is practitioner consensus, which is why V1 is advisory and only V2
convicts: NN/g "Alt Text: What to Write" caps at ~150 characters because a
screen-reader user cannot pause mid-alt without restarting
(https://www.nngroup.com/articles/write-alt-text); Google tech-writing asks
for "a short phrase or one or two sentences" and rejects "Image of" padding
(https://developers.google.com/tech-writing/accessibility/self-study/write-alt-text);
Illinois State's accessibility guide says "about 100-125 characters"
(https://help.illinoisstate.edu/accessibility/website-and-digital/accessible-content-overview/page-content/images/writing-alt-text-for-images);
Microsoft's style guide states plainly "Don't use the file name of an image
as alt text" (https://learn.microsoft.com/en-us/style-guide/accessibility/alternative-text)
— the F1 ground. Defaults here: --soft-chars 150 (NN/g), --hard-chars 250
(1.7x the soft cap: past this an alt is a paragraph, not a name).

EXIT CODES. 0 clean · 1 any error law (or any advisory with
--strict-advisories) · 2 input law (unreadable file, unparseable JSON,
non-object manifest entry, knob < 1, hard < soft, no --root) · 3 boundary law
(protected tree, raw RFC1918 dotted quad, banned explicit vocabulary) —
refusals are fail-closed and never echo the offending value.

Usage::

    port_alt_length_cli.py --root fixtures --json-out out.json --md-out out.md
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/port-alt-length/v1"

LAW_TEXT = {
    "M1": "alt_missing — no alt attribute/field and no decorative declaration",
    "M2": "alt_blank_undeclared — blank alt on a surface that can declare "
          "decorative (HTML/JSON)",
    "M3": "md_alt_empty — markdown image with an empty alt bracket; markdown "
          "has no attribute channel to declare decorative intent",
    "F1": "alt_filename_only — the alt IS the src stem, basename or raw src",
    "V2": "alt_over_hard — normalized alt longer than --hard-chars",
    "V1": "alt_over_soft — normalized alt longer than --soft-chars",
    "V3": "alt_wordy — alt word count above --max-words",
    "V4": "alt_speech_slow — spoken duration above --max-speech-seconds",
    "X1": "src_unresolvable — src missing/blank, so F1 is unverifiable",
    "X2": "alt_duplicate_cross_source — one alt, several distinct srcs, "
          "spanning more than one source kind",
    "X3": "alt_restates_caption — manifest alt equals its own caption/title/"
          "description",
    "D1": "decorative_with_alt — decorative declared but a non-empty alt "
          "ships anyway",
}
SEVERITY = {
    "M1": "error", "M2": "error", "M3": "error", "F1": "error", "V2": "error",
    "V1": "advisory", "V3": "advisory", "V4": "advisory", "X1": "advisory",
    "X2": "advisory", "X3": "advisory", "D1": "advisory",
}
ERROR_LAWS = tuple(k for k, v in SEVERITY.items() if v == "error")

ALT_KEYS = ("alt", "alt_text", "altText", "alternative_text")
SRC_KEYS = ("src", "image", "poster", "url", "path", "file", "image_src")
CAPTION_KEYS = ("caption", "title", "description", "figcaption")
DECORATIVE_KEYS = ("decorative", "is_decorative", "aria-hidden", "aria_hidden")
ENTRY_LIST_KEYS = ("entries", "items", "images", "records", "media", "cards")

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv",
             ".pytest_cache", "dist", "build"}
MAX_BYTES = 2 * 1024 * 1024
IMG_EXT = re.compile(r"\.(?:png|jpe?g|gif|webp|avif|svg|bmp|ico|tiff?)$", re.I)
MD_IMAGE = re.compile(r"!\[(?P<alt>[^\[\]]*)\]\(\s*(?P<src>[^)\s]+)")

DEFAULT_SOFT_CHARS = 150
DEFAULT_HARD_CHARS = 250
DEFAULT_MAX_WORDS = 30
DEFAULT_SPEECH_WPM = 180
DEFAULT_MAX_SPEECH_SECONDS = 10.0
DEFAULT_MIN_STEM = 4

# ---------------------------------------------------------------- boundary

PROTECTED_MARKERS = ("zwork", "probate", "mnt/backup", "mediafactory")
LAN = re.compile(
    r"(?<![0-9])(?:"
    r"10(?:\.(?:25[0-5]|2[0-4][0-9]|1?[0-9]?[0-9])){3}"
    r"|(?:192\.168|\b172\.(?:[12][0-9]|3[01]))"
    r"(?:\.(?:25[0-5]|2[0-4][0-9]|1?[0-9]?[0-9])){2}"
    r")(?![0-9])"
)
BANNED = re.compile(
    r"(?<![a-z])(?:n[s|f]\s*w?|porn(?:ographic)?|nsfw|explicit(?:ly)?|"
    r"adult\b|er(?:o|o)t(?:ic|ica)|x rated|x-rated|xxx)(?![a-z])",
    re.I,
)


class Boundary(Exception):
    """rc-3 refusal; the message never echoes the offending value."""


class InputError(Exception):
    """rc-2 input law."""


class NotAManifest(InputError):
    """A JSON object with no image-entry list. An input law when the file was
    named explicitly; a recorded skip when a directory walk merely met it."""


def guard_text(label: str, value: str) -> None:
    if LAN.search(value):
        raise Boundary(f"{label} contains a raw RFC1918 address")
    if BANNED.search(value):
        raise Boundary(f"{label} content matches banned explicit vocabulary "
                       "[redacted]")


def guard_path(label: str, raw: str) -> Path:
    p = Path(str(raw).strip())
    joined = "/".join(x.lower() for x in p.parts)
    for marker in PROTECTED_MARKERS:
        if marker in joined:
            raise Boundary(f"{label} points into a protected tree")
    if LAN.search(p.name.lower()):
        raise Boundary(f"{label} path segment is a raw RFC1918 address")
    return p


# ---------------------------------------------------------------- helpers

def norm_alt(raw) -> str:
    """Collapse whitespace; comparisons run on the lowercased form."""
    if raw is None:
        return ""
    return re.sub(r"\s+", " ", str(raw)).strip()


def squash(text: str) -> str:
    """Lowercase alnum-only form used for filename/caption equality."""
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def words_of(text: str) -> list:
    return [w for w in re.split(r"\s+", text) if w]


def speech_seconds(text: str, wpm: int) -> float:
    return round(len(words_of(text)) / float(wpm) * 60.0, 2)


def stem_of(src: str) -> str:
    base = src.split("#", 1)[0].split("?", 1)[0].rstrip("/")
    base = base.rsplit("/", 1)[-1]
    return IMG_EXT.sub("", base)


def filename_forms(src: str) -> set:
    """Every spelling of the src that would make an alt filename-only:
    the basename, the bare stem, and the src path as written."""
    stripped = src.split("#", 1)[0].split("?", 1)[0].rstrip("/")
    if stripped[:5].lower() == "data:":
        return set()        # an inline payload has no file name to leak
    base = stripped.rsplit("/", 1)[-1]
    out = {squash(base), squash(stem_of(src)), squash(stripped)}
    return {x for x in out if x}


def is_decorative(attrs: dict) -> bool:
    role = str(attrs.get("role", "")).strip().lower()
    if role in ("presentation", "none"):
        return True
    hidden = str(attrs.get("aria-hidden", attrs.get("aria_hidden", "")))
    if hidden.strip().lower() == "true":
        return True
    for key in ("decorative", "is_decorative"):
        if key in attrs:
            val = attrs[key]
            if isinstance(val, bool):
                if val:
                    return True
            elif str(val).strip().lower() in ("true", "1", "yes"):
                return True
    return False


# ---------------------------------------------------------------- parsers

class _ImgCollector(HTMLParser):
    """img / area / input[type=image] with their raw attributes."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.records = []

    def handle_starttag(self, tag, attrs):
        if tag not in ("img", "area", "input"):
            return
        a = {k.lower(): (v if v is not None else "") for k, v in attrs}
        if tag == "input" and a.get("type", "").strip().lower() != "image":
            return
        self.records.append((tag, a))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def parse_html(text: str) -> list:
    parser = _ImgCollector()
    parser.feed(text)
    parser.close()
    out = []
    for tag, attrs in parser.records:
        has_alt = "alt" in attrs
        out.append({
            "kind": "html",
            "where": f"<{tag}>",
            "src": attrs.get("src", "") or attrs.get("href", ""),
            "alt_present": has_alt,
            "alt": norm_alt(attrs.get("alt", "")) if has_alt else "",
            "decorative": is_decorative(attrs),
            "caption": "",
        })
    return out


def parse_md(text: str) -> list:
    out = []
    for match in MD_IMAGE.finditer(text):
        out.append({
            "kind": "md",
            "where": "![...](...)",
            "src": match.group("src"),
            "alt_present": True,          # the bracket always exists
            "alt": norm_alt(match.group("alt")),
            "decorative": False,          # no attribute channel in markdown
            "caption": "",
        })
    return out


def _entry_records(payload, path: Path) -> list:
    if isinstance(payload, list):
        entries = payload
    elif isinstance(payload, dict):
        entries = None
        for key in ENTRY_LIST_KEYS:
            if isinstance(payload.get(key), list):
                entries = payload[key]
                break
        if entries is None:
            raise NotAManifest(f"{path.name}: object manifest has no entry "
                               f"list (looked for "
                               f"{', '.join(ENTRY_LIST_KEYS)})")
    else:
        raise NotAManifest(f"{path.name}: manifest root is neither list nor "
                           "object")
    out = []
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise InputError(f"{path.name}: entry {idx} is not an object")
        lower = {str(k).lower(): v for k, v in entry.items()}
        alt_raw = None
        alt_present = False
        for key in ALT_KEYS:
            if key.lower() in lower:
                alt_present = True
                alt_raw = lower[key.lower()]
                break
        src = ""
        for key in SRC_KEYS:
            val = lower.get(key.lower())
            if isinstance(val, str) and val.strip():
                src = val.strip()
                break
        caption = ""
        for key in CAPTION_KEYS:
            val = lower.get(key.lower())
            if isinstance(val, str) and val.strip():
                caption = norm_alt(val)
                break
        out.append({
            "kind": "json",
            "where": f"entry[{idx}]",
            "src": src,
            "alt_present": alt_present,
            "alt": norm_alt(alt_raw) if alt_present else "",
            "decorative": is_decorative(lower),
            "caption": caption,
        })
    return out


def parse_json(text: str, path: Path) -> list:
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise InputError(f"{path.name}: unparseable JSON ({exc.msg} at line "
                         f"{exc.lineno})")
    return _entry_records(payload, path)


def collect(roots, kinds=("html", "md", "json")):
    """Walk roots, return (records, skipped). Deterministic order.

    A JSON object with no image-entry list is an input law (rc 2) when the
    caller named that file in --root, and a recorded skip when a directory
    walk merely met it — a site directory legitimately holds data payloads
    (chart matrices, layout specs) that are not image manifests."""
    records, skipped = [], []
    files = []
    explicit = set()
    for raw in roots:
        root = guard_path("--root", raw)
        if not root.exists():
            raise InputError(f"--root not found: {root.name}")
        if root.is_file():
            files.append(root)
            explicit.add(str(root))
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            for name in sorted(filenames):
                files.append(Path(dirpath) / name)
    files.sort(key=lambda p: str(p))
    for path in files:
        suffix = path.suffix.lower()
        kind = {".html": "html", ".htm": "html", ".md": "md",
                ".json": "json"}.get(suffix)
        if kind is None or kind not in kinds:
            continue
        guard_path("input file", str(path))
        try:
            if path.stat().st_size > MAX_BYTES:
                skipped.append({"file": path.name, "reason": "over 2 MiB"})
                continue
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise InputError(f"{path.name}: unreadable ({exc.strerror or exc})")
        except UnicodeDecodeError:
            skipped.append({"file": path.name, "reason": "not UTF-8"})
            continue
        if kind == "html":
            recs = parse_html(text)
        elif kind == "md":
            recs = parse_md(text)
        else:
            try:
                recs = parse_json(text, path)
            except NotAManifest:
                if str(path) in explicit:
                    raise
                skipped.append({"file": path.name,
                                "reason": "no image-entry list"})
                continue
        for rec in recs:
            rec["file"] = path.name
            src = str(rec["src"])
            # A data: URI is an opaque base64 payload, not prose or a path:
            # scanning it only yields random false hits (the site sweep hit
            # one on a real chart), so only its MIME prefix is guarded.
            guard_text(f"{path.name} src",
                       src.split(",", 1)[0] if src[:5].lower() == "data:"
                       else src)
            guard_text(f"{path.name} alt", rec["alt"])
            records.append(rec)
    return records, skipped


# ---------------------------------------------------------------- grading

def grade(records, knobs):
    findings = []
    by_law = {law: 0 for law in LAW_TEXT}
    census = {"records": len(records), "with_alt": 0, "decorative": 0,
              "by_kind": {"html": 0, "md": 0, "json": 0}}

    def add(law, rec, message):
        by_law[law] += 1
        findings.append({
            "law": law,
            "severity": SEVERITY[law],
            "file": rec["file"],
            "kind": rec["kind"],
            "where": rec["where"],
            "src": rec["src"],
            "alt_chars": len(rec["alt"]),
            "message": message,
        })

    alt_index = {}
    for rec in records:
        census["by_kind"][rec["kind"]] += 1
        alt = rec["alt"]
        if rec["decorative"]:
            census["decorative"] += 1
            if alt:
                add("D1", rec, "decorative declared but alt is non-empty")
            continue
        if alt:
            census["with_alt"] += 1
        if not rec["alt_present"]:
            add("M1", rec, "no alt attribute/field on this image record")
            continue
        if not alt:
            if rec["kind"] == "md":
                add("M3", rec, "markdown image has an empty alt bracket and "
                               "no way to declare decorative intent")
            else:
                add("M2", rec, "alt is blank and no decorative declaration "
                               "is present")
            continue
        if not rec["src"]:
            add("X1", rec, "src missing/blank: filename-only check skipped")
        else:
            if squash(alt) in filename_forms(rec["src"]):
                add("F1", rec, "alt is the src file name, not a description")
        if rec["caption"] and squash(alt) == squash(rec["caption"]):
            add("X3", rec, "alt restates the entry's own caption/title field")
        length = len(alt)
        if length > knobs["hard_chars"]:
            add("V2", rec, f"alt is {length} chars, over --hard-chars "
                           f"{knobs['hard_chars']}")
        elif length > knobs["soft_chars"]:
            add("V1", rec, f"alt is {length} chars, over --soft-chars "
                           f"{knobs['soft_chars']}")
        count = len(words_of(alt))
        if count > knobs["max_words"]:
            add("V3", rec, f"alt is {count} words, over --max-words "
                           f"{knobs['max_words']}")
        secs = speech_seconds(alt, knobs["speech_wpm"])
        if secs > knobs["max_speech_seconds"]:
            add("V4", rec, f"alt takes {secs}s to speak at "
                           f"{knobs['speech_wpm']} wpm, over "
                           f"--max-speech-seconds {knobs['max_speech_seconds']}")
        key = squash(alt)
        if key:
            alt_index.setdefault(key, []).append(rec)

    for key in sorted(alt_index):
        group = alt_index[key]
        srcs = {r["src"] for r in group if r["src"]}
        kinds = {r["kind"] for r in group}
        if len(srcs) >= 2 and len(kinds) >= 2:
            for rec in group:
                add("X2", rec, f"alt reused across {len(srcs)} distinct srcs "
                               f"and {len(kinds)} source kinds")

    findings.sort(key=lambda f: (f["file"], f["kind"], f["where"], f["law"]))
    return findings, by_law, census


def build_report(findings, by_law, census, skipped, knobs, roots):
    errors = sum(1 for f in findings if f["severity"] == "error")
    advisories = len(findings) - errors
    return {
        "schema": SCHEMA,
        "tool": "port_alt_length_cli.py",
        "roots": [Path(str(r)).name for r in roots],
        "knobs": knobs,
        "census": census,
        "skipped": skipped,
        "counts": {"findings": len(findings), "errors": errors,
                   "advisories": advisories},
        "by_law": {k: v for k, v in by_law.items() if v},
        "laws": {k: {"severity": SEVERITY[k], "text": LAW_TEXT[k]}
                 for k in sorted(LAW_TEXT)},
        "findings": findings,
    }


def render_md(report) -> str:
    lines = [
        "# Image alt-length / filename-only audit",
        "",
        f"- schema: `{report['schema']}`",
        f"- roots: {', '.join(report['roots']) or '(none)'}",
        f"- records: {report['census']['records']} "
        f"(html {report['census']['by_kind']['html']}, "
        f"md {report['census']['by_kind']['md']}, "
        f"json {report['census']['by_kind']['json']})",
        f"- with alt: {report['census']['with_alt']} · decorative: "
        f"{report['census']['decorative']}",
        f"- findings: {report['counts']['findings']} "
        f"({report['counts']['errors']} errors, "
        f"{report['counts']['advisories']} advisories)",
        "",
        "| law | severity | count |",
        "|---|---|---|",
    ]
    for law in sorted(report["by_law"]):
        lines.append(f"| {law} | {SEVERITY[law]} | {report['by_law'][law]} |")
    if not report["by_law"]:
        lines.append("| — | — | 0 |")
    lines += ["", "| file | kind | where | law | chars | message |",
              "|---|---|---|---|---|---|"]
    for f in report["findings"]:
        lines.append(f"| {f['file']} | {f['kind']} | {f['where']} | "
                     f"{f['law']} | {f['alt_chars']} | {f['message']} |")
    if not report["findings"]:
        lines.append("| — | — | — | — | — | clean |")
    lines.append("")
    return "\n".join(lines)


def atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


# ---------------------------------------------------------------- cli

def run(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="port_alt_length_cli.py",
        description="Audit image alt text for missing / filename-only / "
                    "overly verbose descriptions across HTML, Markdown and "
                    "JSON manifest surfaces.")
    ap.add_argument("--root", action="append", default=[],
                    help="directory or file to scan (repeatable, required)")
    ap.add_argument("--kinds", default="html,md,json",
                    help="comma list of surfaces to grade (default all three)")
    ap.add_argument("--soft-chars", type=int, default=DEFAULT_SOFT_CHARS)
    ap.add_argument("--hard-chars", type=int, default=DEFAULT_HARD_CHARS)
    ap.add_argument("--max-words", type=int, default=DEFAULT_MAX_WORDS)
    ap.add_argument("--speech-wpm", type=int, default=DEFAULT_SPEECH_WPM)
    ap.add_argument("--max-speech-seconds", type=float,
                    default=DEFAULT_MAX_SPEECH_SECONDS)
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also exit 1")
    ap.add_argument("--json-out", help="write the payload JSON here")
    ap.add_argument("--md-out", help="write the Markdown report here")
    args = ap.parse_args(argv)

    try:
        if not args.root:
            raise InputError("at least one --root is required")
        kinds = tuple(k.strip().lower() for k in args.kinds.split(",")
                      if k.strip())
        bad = [k for k in kinds if k not in ("html", "md", "json")]
        if not kinds or bad:
            raise InputError("--kinds accepts html, md, json only")
        for name, value in (("--soft-chars", args.soft_chars),
                            ("--hard-chars", args.hard_chars),
                            ("--max-words", args.max_words),
                            ("--speech-wpm", args.speech_wpm)):
            if value < 1:
                raise InputError(f"{name} must be >= 1")
        if args.max_speech_seconds <= 0:
            raise InputError("--max-speech-seconds must be > 0")
        if args.hard_chars < args.soft_chars:
            raise InputError("--hard-chars must be >= --soft-chars")
        knobs = {
            "soft_chars": args.soft_chars,
            "hard_chars": args.hard_chars,
            "max_words": args.max_words,
            "speech_wpm": args.speech_wpm,
            "max_speech_seconds": args.max_speech_seconds,
            "strict_advisories": bool(args.strict_advisories),
        }
        records, skipped = collect(args.root, kinds)
        findings, by_law, census = grade(records, knobs)
        report = build_report(findings, by_law, census, skipped, knobs,
                              args.root)
    except InputError as exc:
        print(f"input law: {exc}", file=sys.stderr)
        return 2

    for out, text in ((args.json_out,
                       json.dumps(report, indent=2, sort_keys=True) + "\n"),
                      (args.md_out, render_md(report))):
        if out:
            try:
                atomic_write(Path(out), text)
            except OSError as exc:
                print(f"output law: {exc.strerror or exc}", file=sys.stderr)
                return 2

    errors = report["counts"]["errors"]
    advisories = report["counts"]["advisories"]
    print(f"{SCHEMA}: {census['records']} records "
          f"({census['by_kind']['html']} html / {census['by_kind']['md']} md "
          f"/ {census['by_kind']['json']} json), {errors} errors, "
          f"{advisories} advisories")
    for law in sorted(report["by_law"]):
        print(f"  {law} {report['by_law'][law]:>4}  {SEVERITY[law]}")
    if errors or (args.strict_advisories and advisories):
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run())
    except Boundary as exc:
        print(f"boundary law: {exc}", file=sys.stderr)
        sys.exit(3)
