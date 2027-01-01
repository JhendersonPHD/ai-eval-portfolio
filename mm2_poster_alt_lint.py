"""mm2_poster_alt_lint.py - poster / showcase image ALT-DESCRIPTION linter.

Schema ``l3-portfolio/mm2-poster-alt-lint/v1``. Pure stdlib (``html.parser`` +
``re`` + ``json`` + ``pathlib``), read-only, offline: no network, no browser,
no image decoder, no clock, no RNG. Deterministic: findings are sorted by
``(element_index, code)`` and every payload is JSON-serializable.

THE QUESTION
------------
A showcase ships the same poster asset on two surfaces: an ``<img>`` whose
description lives in ``alt``, and a ``<video poster=...>`` whose description
lives in ``aria-label``. Both must say what the picture *shows*. This gate
grades the DESCRIPTION CONTENT of both, on three axes the repo's existing alt
tooling does not own.

WHY THIS IS NOT A NINTH GENERIC alt LINTER (measured, not asserted)
-------------------------------------------------------------------
Eight alt tools ship in this repo. Each was executed against probe corpora in
``/tmp`` before this module was written; the counts below are their real
output, not a reading of their docstrings.

* ``scripts/check_alt_coverage.py`` - presence + width/height floor, char/word
  floors (C3 ``alt_not_descriptive``, default 12 chars / 2 words).
* ``scripts/check_alt_text_quality.py`` - Q1-Q7 content axis with FIXED 15/125
  char bounds, Q4 redundant role-word PREFIX, Q5 ``alt_is_filename`` (equality
  with the src stem / basename / raw ref only).
* ``scripts/check_accessibility_labels.py`` (W326) - alt presence.
* ``scripts/html_img_alt_length_lint_cli.py`` (W348) - element scope
  (``img``/``area``/``input[type=image]``), length bands, speech time, L4 role
  word anywhere (ADVISORY), L5 cross-page duplicate alt.
* ``scripts/img_alt_filename_redundancy_cli.py`` (W338) - E1 file-name token
  (extension, or the src stem VERBATIM inside a sentence), E2 tool default
  name, E3 adjacent-text repetition, A1 machine token.
* ``scripts/portfolio_img_alt_quality_cli.py`` (W129) - alt IN CONTEXT: link
  names, aria-label conflicts, figcaption restatement.
* ``scripts/showcase_img_alt_generic_cli.py`` - A3/A4 char bounds (8/200),
  A6/A7 alt EQUALS basename/stem, A8 alt CONTAINS the stem verbatim, A9 generic
  SOURCE name, A10 single generic word, A11 extension, A12 duplicate alt.
* ``scripts/port_alt_length_cli.py`` (W373) - the same axes across HTML,
  Markdown and JSON manifest surfaces.
* ``scripts/check_video_poster_alt_aspect_w361.py`` (W361) - for
  ``<video poster>``: ``aria-label`` >= 10 chars and not one of a handful of
  exact GENERIC words, plus declared-vs-intrinsic poster aspect. Regex parser,
  ``site/`` only.
* ``scripts/check_img_alt.py`` - extension in alt, exact generic alt, missing
  alt, 300-char ceiling.

Probe results that define this module's axis (all four probes in ``/tmp``):

1. TOKEN-SET SLUG ECHO - unowned. ``alt="Latency Cliff Kv Slo Hook"`` for
   ``kv_slo_latency_cliff_hook.webp`` (tokens reordered), ``alt="Poster frame:
   Lipsync Seam Flicker Hud"`` for ``h3ve_lipsync_seam_flicker_hud.webp``
   (leading token dropped), ``alt="Cua Ruler Bench"`` for
   ``cua-ruler-bench-hook-12s.webp`` (suffix dropped): W338 E1, showcase A8,
   check_img_alt, W348 and W129 all returned **0 findings** on all three. They
   need the stem VERBATIM (or equality); a permutation or subset of the stem's
   tokens is invisible to every one of them, and it is still a filename, not a
   description. WHATWG: "Markup generators should generally avoid using the
   image's own filename as the alternative text"
   (https://html.spec.whatwg.org/multipage/images.html#alt).
2. BOILERPLATE-ONLY - unowned. ``alt="Selected video poster frame"`` (27 chars,
   a REAL alt on ``site/videos.html``), ``alt="Chart image"``,
   ``alt="Poster frame for the video"``: every incumbent returned **0 errors**
   (W348 L4 advisory on the role word only; W129 "generic 3" census, 0
   findings). Char floors pass because the boilerplate is long. The alt names
   the MEDIUM and nothing else - W3C WAI's decision tree asks for "a brief
   description of the image in a way that conveys that meaning"
   (https://www.w3.org/WAI/tutorials/images/decision-tree/).
3. CONTENT-TERSE - unowned. An alt can clear every char floor and still carry
   one content token ("ROC curve" -> ``roc``). No incumbent counts content
   tokens; Q2/C3/A3 count characters and words.
4. POSTER NAME on ``<video poster>`` - W361 owns presence-ish (>= 10 chars, not
   an exact GENERIC word) and the aspect law. It does not grade the NAME's
   content, does not see ``aria-labelledby``/``title``, and does not compare
   the name to the poster file's own slug.

Deliberately NOT owned (census only, so the owners stay authoritative):
verbatim src-stem containment and image-extension tokens (W338 E1), char and
word floors (Q2 / C3 / A3), cross-page duplicate alt (W348 L5), a decorative
element that still carries a name (W129 A1), a missing ``poster`` attribute
(``scripts/media_poster_paths_cli.py``), declared-vs-intrinsic poster aspect
(W361).

Decorative convention shared with the family: ``role="presentation"`` /
``role="none"`` / ``aria-hidden="true"`` exempts an element from every law and
is counted in the census. A blank alt on a ``data:`` URI placeholder is
counted (``data_uri_blank``) and not graded - the lightbox sets that alt from
script at open time, the same exemption ``scripts/check_img_alt.py`` carries.

LAWS
----
errors
  PA01 alt_missing              ``<img>`` carries no ``alt`` attribute and
                                declares no decorative intent.
  PA02 alt_blank_undeclared     ``alt`` present but blank/whitespace with no
                                decorative declaration.
  PA03 alt_slug_token_echo      every content token of the alt is a token of
                                the src stem and there are >= 2 of them: the
                                description is the file name, permuted or
                                truncated. ``verbatim_stem`` on the record
                                says whether W338 E1 also sees this element.
  PA04 alt_boilerplate_only     zero content tokens survive the role/filler
                                vocabulary: the alt names the medium, not the
                                picture.
  PA06 poster_name_missing      ``<video poster=...>`` has no accessible name
                                (``aria-label``, ``aria-labelledby``, ``title``).
  PA07 poster_name_boilerplate  the poster's accessible name is boilerplate-only
                                (same content law as PA04).
  PA08 poster_name_slug_echo    the poster's accessible name is a token echo of
                                the ``poster`` file's stem.
  PA10 alt_duplicate_attribute  ``alt`` declared twice on one element: the
                                parser keeps the first, the second is dead
                                markup.
warnings
  PA05 alt_terse_content        at least one content token, but fewer than
                                ``min_content_tokens`` (default 2).
  PA09 alt_duplicate_across_assets
                                the same normalized alt describes two DIFFERENT
                                src assets in one audit.

Public API: ``check_markup``, ``check_path``, ``check_paths``, ``scan_elements``,
``content_tokens``, ``asset_tokens``, ``format_findings``.
"""
from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/mm2-poster-alt-lint/v1"

PA_MISSING = "PA01_alt_missing"
PA_BLANK = "PA02_alt_blank_undeclared"
PA_SLUG_ECHO = "PA03_alt_slug_token_echo"
PA_BOILERPLATE = "PA04_alt_boilerplate_only"
PA_TERSE = "PA05_alt_terse_content"
PA_POSTER_NO_NAME = "PA06_poster_name_missing"
PA_POSTER_BOILERPLATE = "PA07_poster_name_boilerplate"
PA_POSTER_SLUG_ECHO = "PA08_poster_name_slug_echo"
PA_DUP_ACROSS = "PA09_alt_duplicate_across_assets"
PA_DUP_ATTR = "PA10_alt_duplicate_attribute"

ERROR_CODES = (
    PA_MISSING,
    PA_BLANK,
    PA_SLUG_ECHO,
    PA_BOILERPLATE,
    PA_POSTER_NO_NAME,
    PA_POSTER_BOILERPLATE,
    PA_POSTER_SLUG_ECHO,
    PA_DUP_ATTR,
)
WARNING_CODES = (PA_TERSE, PA_DUP_ACROSS)

LAWS = {
    PA_MISSING: "img carries no alt attribute and declares no decorative intent",
    PA_BLANK: "alt present but blank with no decorative declaration",
    PA_SLUG_ECHO: "every content token of the alt is a src-stem token (>= 2): "
                  "the description is the file name, permuted or truncated",
    PA_BOILERPLATE: "zero content tokens survive the role/filler vocabulary",
    PA_TERSE: "fewer than min_content_tokens content tokens",
    PA_POSTER_NO_NAME: "video poster has no accessible name",
    PA_POSTER_BOILERPLATE: "poster accessible name is boilerplate-only",
    PA_POSTER_SLUG_ECHO: "poster accessible name is a token echo of the poster stem",
    PA_DUP_ACROSS: "the same alt describes two different src assets",
    PA_DUP_ATTR: "alt declared twice on one element (first wins, second is dead)",
}

# Words that name the MEDIUM or the element's role. A screen reader already
# announces the role, and none of these says what the picture shows.
ROLE_WORDS = frozenset("""
alt banner bar card chart clip curve diagram figure frame graphic graph heatmap
histogram hook icon illustration image img line map photo photograph pic picture
placeholder plot poster preview render rendering scatter screenshot snapshot
spacer still table thumbnail video
""".split())

# Words with no referent of their own: articles, prepositions, copulas and the
# verbs that introduce a description without adding one.
FILLER_WORDS = frozenset("""
a an and are as at be been being between by compared compares comparing
depicting depicts displayed displaying displays for from illustrating illustrates
in into is it its of on or over rendered selected showing shown shows that the
these this those through to under was were with within
""".split())

_TOKEN_RE = re.compile(r"[^0-9a-z]+")
_EXT_RE = re.compile(r"\.(?:jpe?g|png|webp|avif|gif|svg|bmp|tiff?)\b", re.I)
_RAW_TEXT_RE = re.compile(
    r"(<(script|style)\b[^>]*>)(.*?)(</\2\s*>)", re.I | re.S)
_DECORATIVE_ROLES = frozenset({"presentation", "none"})
_NAME_ATTRS = ("aria-label", "aria-labelledby", "title")


def _tokens(text):
    """Lowercase alphanumeric tokens of length >= 2, in document order."""
    return [t for t in _TOKEN_RE.split((text or "").lower()) if len(t) >= 2]


def content_tokens(text):
    """Tokens of ``text`` that are neither role words nor filler."""
    return [t for t in _tokens(text) if t not in ROLE_WORDS and t not in FILLER_WORDS]


def asset_tokens(src):
    """Tokens of an asset's file stem: query/fragment and extension removed.

    ``data:`` URIs have no stem and yield ``[]``.
    """
    ref = (src or "").strip()
    if not ref or ref[:5].lower() == "data:":
        return []
    ref = ref.split("#", 1)[0].split("?", 1)[0]
    base = ref.rsplit("/", 1)[-1]
    stem = base.rsplit(".", 1)[0] if "." in base else base
    return _tokens(stem)


def _normalize(text):
    return "".join(_tokens(text))


def is_slug_echo(text, src, min_overlap=2):
    """True when every content token of ``text`` is a token of ``src``'s stem
    and at least ``min_overlap`` tokens are present."""
    content = set(content_tokens(text))
    if len(content) < min_overlap:
        return False
    return content <= set(asset_tokens(src))


def _blank_raw_text(markup):
    """Blank ``<script>``/``<style>`` bodies, preserving newline counts.

    A JS template string that happens to contain ``<img ...>`` is not DOM.
    """
    def repl(match):
        body = match.group(3)
        return match.group(1) + ("\n" * body.count("\n")) + match.group(4)
    return _RAW_TEXT_RE.sub(repl, markup)


class _Scanner(HTMLParser):
    """Collect ``<img>`` and ``<video>`` start tags in document order."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.elements = []

    def handle_starttag(self, tag, attrs):
        if tag not in ("img", "video"):
            return
        pairs = [(k.lower(), "" if v is None else v) for k, v in attrs]
        names = [k for k, _ in pairs]
        first = {}
        for k, v in pairs:
            first.setdefault(k, v)
        self.elements.append({
            "tag": tag,
            "line": self.getpos()[0],
            "attrs": first,
            "duplicates": sorted({k for k in names if names.count(k) > 1}),
        })

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def scan_elements(markup):
    """Every ``<img>``/``<video>`` of ``markup``, in document order."""
    scanner = _Scanner()
    scanner.feed(_blank_raw_text(markup))
    scanner.close()
    for index, element in enumerate(scanner.elements):
        element["index"] = index
    return scanner.elements


def _decorative(attrs):
    role = (attrs.get("role") or "").strip().lower()
    hidden = (attrs.get("aria-hidden") or "").strip().lower()
    return role in _DECORATIVE_ROLES or hidden == "true"


def _finding(code, record, message):
    return {
        "code": code,
        "severity": "error" if code in ERROR_CODES else "warning",
        "element_index": record["index"],
        "line": record["line"],
        "tag": record["tag"],
        "src": record["src"],
        "source": record.get("source", ""),
        "message": message,
    }


def _describe(record, text, src, prefix, echo_code, boiler_code, terse_code,
              min_overlap):
    """Grade one description string, appending findings to ``record``."""
    content = content_tokens(text)
    stem = asset_tokens(src)
    record["content_tokens"] = content
    record["content_token_count"] = len(content)
    record["stem_tokens"] = stem
    # W338 E1 sees only the stem VERBATIM; this flag says the same element is
    # also owned there, so the two gates never claim it twice without saying so.
    record["verbatim_stem"] = bool(stem) and "".join(stem) in _normalize(text)
    record["extension_token"] = bool(_EXT_RE.search(text or ""))
    if not content:
        record["findings"].append(_finding(
            boiler_code, record,
            f"{prefix} {text!r} names the medium only: no content token "
            "survives the role/filler vocabulary"))
        return
    if is_slug_echo(text, src, min_overlap):
        record["findings"].append(_finding(
            echo_code, record,
            f"{prefix} {text!r} is a token echo of the src stem "
            f"{' '.join(stem)!r}: a file name is not a description"))
        return
    if terse_code and len(set(content)) < record["min_content_tokens"]:
        record["findings"].append(_finding(
            terse_code, record,
            f"{prefix} {text!r} carries {len(set(content))} content token(s) "
            f"({', '.join(sorted(set(content))) or 'none'}), below "
            f"{record['min_content_tokens']}"))


def _audit(elements, source, min_content_tokens, min_overlap):
    records = []
    findings = []
    census = {
        "elements": len(elements),
        "imgs": 0,
        "videos": 0,
        "videos_with_poster": 0,
        "decorative": 0,
        "decorative_named": 0,
        "data_uri_blank": 0,
        "alt_present": 0,
        "alt_missing": 0,
        "alt_blank": 0,
        "alt_duplicate_attribute": 0,
        "names_present": 0,
        "names_missing": 0,
        "names_via_labelledby": 0,
        "verbatim_stem": 0,
        "extension_token": 0,
        "slug_echo": 0,
        "boilerplate_only": 0,
        "content_token_total": 0,
        "chars_total": 0,
    }
    for element in elements:
        attrs = element["attrs"]
        record = {
            "index": element["index"],
            "tag": element["tag"],
            "line": element["line"],
            "src": "",
            "source": element.get("source", ""),
            "state": "ok",
            "text": "",
            "name_source": "",
            "min_content_tokens": min_content_tokens,
            "findings": [],
        }
        decorative = _decorative(attrs)
        record["decorative"] = decorative
        # The asset reference is resolved first so every finding on this
        # element, including PA10, names the asset it is about.
        record["src"] = (
            (attrs.get("src") or attrs.get("data-src") or "").strip()
            if element["tag"] == "img"
            else (attrs.get("poster") or "").strip())
        if "alt" in element["duplicates"]:
            census["alt_duplicate_attribute"] += 1
            record["findings"].append(_finding(
                PA_DUP_ATTR, record,
                "alt is declared more than once on this element: the parser "
                "keeps the first declaration, the rest is dead markup"))
        if element["tag"] == "img":
            census["imgs"] += 1
            src = record["src"]
            has_alt = "alt" in attrs
            text = (attrs.get("alt") or "").strip()
            record["text"] = text
            if decorative:
                census["decorative"] += 1
                if text:
                    census["decorative_named"] += 1
                record["state"] = "decorative"
            elif not has_alt:
                census["alt_missing"] += 1
                record["state"] = "missing"
                record["findings"].append(_finding(
                    PA_MISSING, record,
                    f"img has no alt attribute (src={src!r})"))
            elif not text:
                if src[:5].lower() == "data:":
                    census["data_uri_blank"] += 1
                    record["state"] = "data_uri_blank"
                else:
                    census["alt_blank"] += 1
                    record["state"] = "blank"
                    record["findings"].append(_finding(
                        PA_BLANK, record,
                        f"alt is blank with no decorative declaration "
                        f"(src={src!r})"))
            else:
                census["alt_present"] += 1
                _describe(record, text, src, "alt", PA_SLUG_ECHO,
                          PA_BOILERPLATE, PA_TERSE, min_overlap)
        else:
            census["videos"] += 1
            poster = record["src"]
            if poster:
                census["videos_with_poster"] += 1
            name_source = next(
                (a for a in _NAME_ATTRS if (attrs.get(a) or "").strip()), "")
            text = (attrs.get(name_source) or "").strip() if name_source else ""
            record["text"] = text
            record["name_source"] = name_source
            if decorative:
                census["decorative"] += 1
                record["state"] = "decorative"
            elif not name_source:
                census["names_missing"] += 1
                record["state"] = "missing"
                if poster:
                    record["findings"].append(_finding(
                        PA_POSTER_NO_NAME, record,
                        f"video poster {poster!r} has no accessible name "
                        "(aria-label, aria-labelledby or title)"))
            else:
                census["names_present"] += 1
                if name_source == "aria-labelledby":
                    census["names_via_labelledby"] += 1
                    record["state"] = "labelledby"
                elif poster:
                    _describe(record, text, poster, "poster name",
                              PA_POSTER_SLUG_ECHO, PA_POSTER_BOILERPLATE,
                              None, min_overlap)
        if record["state"] == "ok" or record["state"] == "labelledby":
            census["content_token_total"] += record.get("content_token_count", 0)
            census["chars_total"] += len(record["text"])
            if record.get("verbatim_stem"):
                census["verbatim_stem"] += 1
            if record.get("extension_token"):
                census["extension_token"] += 1
        if any(f["code"] in (PA_SLUG_ECHO, PA_POSTER_SLUG_ECHO)
               for f in record["findings"]):
            census["slug_echo"] += 1
        if any(f["code"] in (PA_BOILERPLATE, PA_POSTER_BOILERPLATE)
               for f in record["findings"]):
            census["boilerplate_only"] += 1
        records.append(record)
        findings.extend(record["findings"])

    by_alt = {}
    for record in records:
        if record["tag"] != "img" or record["state"] != "ok":
            continue
        key = _normalize(record["text"])
        if key:
            by_alt.setdefault(key, {}).setdefault(record["src"], []).append(record)
    for key, assets in sorted(by_alt.items()):
        if len(assets) < 2:
            continue
        for src, group in sorted(assets.items()):
            for record in group:
                others = sorted(s for s in assets if s != src)
                record["findings"].append(_finding(
                    PA_DUP_ACROSS, record,
                    f"alt {record['text']!r} also describes {len(others)} other "
                    f"asset(s): {', '.join(others[:3])}"))
                findings.append(record["findings"][-1])

    for record in records:
        record["findings"] = sorted(
            record["findings"], key=lambda f: (f["element_index"], f["code"]))
    findings = sorted(findings, key=lambda f: (f["element_index"], f["code"]))
    counts = {}
    for finding in findings:
        counts[finding["code"]] = counts.get(finding["code"], 0) + 1
    errors = sum(1 for f in findings if f["severity"] == "error")
    return {
        "schema": SCHEMA,
        "source": source,
        "bounds": {
            "min_content_tokens": min_content_tokens,
            "min_slug_overlap": min_overlap,
        },
        "census": census,
        "records": records,
        "findings": findings,
        "counts": counts,
        "errors": errors,
        "warnings": len(findings) - errors,
        "ok": not findings,
    }


def _validate_bounds(min_content_tokens, min_slug_overlap):
    if min_content_tokens < 1:
        raise ValueError("min_content_tokens must be >= 1")
    if min_slug_overlap < 1:
        raise ValueError("min_slug_overlap must be >= 1")


def check_markup(markup, *, source="<markup>", min_content_tokens=2,
                 min_slug_overlap=2):
    """Audit one HTML string. Returns the report dict."""
    _validate_bounds(min_content_tokens, min_slug_overlap)
    return _audit(scan_elements(markup), source, min_content_tokens,
                  min_slug_overlap)


def check_path(path, *, min_content_tokens=2, min_slug_overlap=2):
    """Audit one HTML file."""
    p = Path(path)
    return check_markup(
        p.read_text(encoding="utf-8", errors="replace"),
        source=str(p), min_content_tokens=min_content_tokens,
        min_slug_overlap=min_slug_overlap)


def check_paths(paths, *, min_content_tokens=2, min_slug_overlap=2):
    """Audit several HTML files as ONE population (PA09 spans files)."""
    _validate_bounds(min_content_tokens, min_slug_overlap)
    elements = []
    for path in paths:
        p = Path(path)
        for element in scan_elements(p.read_text(encoding="utf-8",
                                                 errors="replace")):
            element = dict(element)
            element["index"] = len(elements)
            element["source"] = str(p)
            elements.append(element)
    report = _audit(elements, f"{len(paths)} file(s)", min_content_tokens,
                    min_slug_overlap)
    return report


def format_findings(report):
    """One ``source:line CODE message`` line per finding."""
    lines = []
    for finding in report["findings"]:
        source = finding.get("source") or report["source"]
        lines.append(
            f"{source}:{finding['line']} {finding['code']} "
            f"{finding['message']}")
    return lines


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(
        description="poster / showcase image alt-description linter")
    parser.add_argument("paths", nargs="*", help="HTML files to audit")
    parser.add_argument("--min-content-tokens", type=int, default=2)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if not args.paths:
        parser.error("at least one path is required")
    report = check_paths(args.paths,
                         min_content_tokens=args.min_content_tokens)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        for line in format_findings(report):
            print(line)
        census = report["census"]
        print(f"{census['elements']} elements ({census['imgs']} img, "
              f"{census['videos']} video) - {report['errors']} errors, "
              f"{report['warnings']} warnings")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
