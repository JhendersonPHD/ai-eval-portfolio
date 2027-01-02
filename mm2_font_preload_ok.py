"""mm2_font_preload_ok.py — font preload hint gate: type + crossorigin (W562).

Pure stdlib (``html.parser``), offline, no clock, byte-deterministic. Answers
one question the incumbents only answer in pieces: **does every
``<link rel="preload" as="font">`` hint actually survive the browser's own
preload gates, so the font is fetched once and reused?**

Why this is not a re-run of the neighbours (collision map, all read first):

* ``tools/check_font_preload_attrs.py`` (W364) owns F1 type-vs-extension
  mismatch, F2 destination/type swap, F3 *invalid* ``crossorigin`` keyword,
  F4 ``as`` missing for a font href, F5 multi-token ``rel``, F6 duplicate
  attribute drift; its ``FONT_TYPE_RE`` is ``^font/[a-z0-9.+-]+$``, i.e. it
  accepts **any** ``font/*`` subtype and therefore passes ``font/truetype``,
  ``font/eot`` and ``font/collection`` — all of which Blink and WebKit skip.
* ``scripts/font_preload_coverage_cli.py`` (W266) owns F1 preload without a
  matching ``@font-face``, F3 ``crossorigin`` *presence*, F4 "type is not
  ``font/*``", F5 unresolvable href, A1 ``as`` != font.
* ``tools/check_preload_font_budget.py`` (W298) owns P1 duplicate hints,
  P2 missing ``as``, P3 font preload with no ``crossorigin`` (site law).
* ``scripts/font_preload_selected_src_cli.py`` owns the MIME -> ``format()``
  map; ``scripts/port_preload_usage_parity_cli.py`` (W497) the consumer-typed
  join; ``scripts/port_preload_hint_audit_cli.py`` (W466) U1 + A3
  duplicate-media-split; ``scripts/check_font_preload_parity.py`` (W203)
  ``@font-face`` <-> on-disk parity.

This module therefore judges **only axes nobody owns**: whether the declared
``type`` is one the engines will actually accept for ``as=font``, whether the
``crossorigin`` *value* matches the credentials mode a font fetch uses, and
whether the hint is positioned/media-gated so it can ever fire.

Laws (population = ``<link>`` whose ``rel`` token list contains ``preload``
and whose ``as`` is ``font``, ASCII case-insensitive):

  1. FP01_type_unsupported_font_mime (ERROR) — ``type`` present, well-formed,
     but not a MIME either engine accepts for a font preload. Blink
     ``PreloadHelper::IsSupportedType`` routes ``ResourceType::kFont`` to
     ``MIMETypeRegistry::IsSupportedFontMIMEType``, which requires a
     ``font/`` prefix (ASCII case-insensitive) and an ASCII-lowercased
     subtype exactly equal to one of ``woff woff2 otf ttf sfnt``; WebKit's
     ``MIMETypeRegistry::isSupportedFontMIMEType`` is the same five subtypes
     behind the same ``fontLength = 5`` prefix test. ``PreloadIfNeeded``
     emits "has an unsupported `type` value" and **returns without
     fetching**. So ``font/truetype``, ``font/opentype``, ``font/eot``,
     ``font/svg``, ``font/woff3`` and ``font/collection`` all silently
     disable the hint. (``net/base/mime_util.cc``'s ``kStandardFontTypes``
     also lists ``font/collection``, but that table is MIME *sniffing*, not
     the preload gate — the Blink/WebKit gate is the five above.)
  2. FP02_type_legacy_alias (ERROR) — ``type`` is a pre-RFC-8081 spelling
     (``application/font-woff``, ``application/x-font-ttf``,
     ``application/vnd.ms-fontobject``, ...). No ``font/`` prefix, so both
     engines skip the hint; RFC 8081 registers the ``font`` top-level type
     and deprecates these.
  3. FP03_type_parameters (ERROR) — ``type`` carries parameters or stray
     whitespace (``font/woff2; charset=utf-8``, ``" font/woff2"``). The gate
     is exact string equality on the subtype, so anything appended or
     padded makes the hint a no-op.
  4. FP04_credentials_mode_mismatch (ERROR) — ``crossorigin="use-credentials"``
     on ``as=font``. The keyword is valid (W364 F3 only rejects *invalid*
     keywords, so it passes there), but a font fetch is CORS-mode with
     ``same-origin`` credentials, so the preload entry can never be reused by
     the ``@font-face`` request: the font is downloaded twice.
  5. FP05_preload_not_in_head (WARNING) — hint outside ``<head>``. The
     parser discovers it after the CSS that triggers the font request, so it
     arrives too late to help.
  6. FP06_media_excludes_screen (WARNING) — a ``media`` attribute whose every
     comma-separated query provably cannot match a screen device (e.g.
     ``print``, ``only print``, ``not screen``, ``not all``). Blink
     evaluates ``MediaMatches`` before the type gate and returns early when
     it is false, so the hint never fetches. Feature-only queries
     (``(min-width: 600px)``), ``screen``, ``all``, ``not print`` and
     *unknown* media types are treated as possibly matching — the classifier
     only fires on types known to exclude screen.

rc-neutral census (reported, never a finding, with the owning tool recorded
in ``policy.owners``): missing ``crossorigin`` (W298 P3 / W266 F3 / W364 A1),
missing ``type`` (optional — the gate treats an empty type as "no gate"),
type-vs-extension mismatch (W364 F1), invalid ``crossorigin`` keyword
(W364 F3), duplicate attribute drift (W364 F6 — this module reads
first-occurrence-wins, per the HTML parser, and does not judge it).

Public API:
  * ``scan_font_preloads(markup)``   -> link records, document order
  * ``type_verdict(value)``          -> FP01/FP02/FP03 classification
  * ``media_verdict(value)``         -> FP06 classification
  * ``font_preload_findings(recs)``  -> FP01-FP06 findings
  * ``inspect_markup(markup, ...)``  -> full report dict
  * ``inspect_path(path)``           -> report over a UTF-8 file
  * ``format_report(report)``        -> CI log lines (no clock)
  * ``inspect_files(paths)``         -> multi-file aggregate
  * ``main(argv)``                   -> CLI; exit 0 pass / 1 errors / 2 usage

Schema: ``l3-portfolio/mm2-font-preload-ok/v1``.

Citations (fetched 2027-01-01):
  * chromium.googlesource.com/chromium/src/+/main/third_party/blink/renderer/
    platform/network/mime/mime_type_registry.cc — ``IsSupportedFontMIMEType``
    (``kFontLen = 5``, subtypes woff/woff2/otf/ttf/sfnt)
  * chromium.googlesource.com/chromium/src/+/main/third_party/blink/renderer/
    core/loader/preload_helper.cc — ``IsSupportedType`` /
    ``PreloadIfNeeded`` gate order: href -> ``MediaMatches`` -> ``as`` ->
    ``IsSupportedType`` -> "has an unsupported `type` value" + return
  * github.com/WebKit/WebKit/blob/main/Source/WebCore/platform/
    MIMETypeRegistry.cpp — ``isSupportedFontMIMEType`` (same five subtypes)
  * rfc-editor.org/rfc/rfc8081 — ``font`` top-level type, deprecated aliases
  * developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/preload
    — font/fetch preloads require ``crossorigin``; the attribute must match
    the resource's CORS and credentials mode; fonts use anonymous-mode CORS
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/mm2-font-preload-ok/v1"

FP_TYPE_UNSUPPORTED = "FP01_type_unsupported_font_mime"
FP_TYPE_LEGACY = "FP02_type_legacy_alias"
FP_TYPE_PARAMETERS = "FP03_type_parameters"
FP_CREDENTIALS = "FP04_credentials_mode_mismatch"
FP_NOT_IN_HEAD = "FP05_preload_not_in_head"
FP_MEDIA_EXCLUDES = "FP06_media_excludes_screen"

ERROR_CODES = frozenset({FP_TYPE_UNSUPPORTED, FP_TYPE_LEGACY,
                         FP_TYPE_PARAMETERS, FP_CREDENTIALS})
WARNING_CODES = frozenset({FP_NOT_IN_HEAD, FP_MEDIA_EXCLUDES})
ALL_CODES = ERROR_CODES | WARNING_CODES

#: subtypes accepted by Blink ``IsSupportedFontMIMEType`` and WebKit
#: ``isSupportedFontMIMEType`` behind a ``font/`` prefix (exact match).
ENGINE_FONT_SUBTYPES = frozenset({"woff", "woff2", "otf", "ttf", "sfnt"})

#: pre-RFC-8081 / vendor spellings: no ``font/`` prefix => both engines skip.
LEGACY_FONT_ALIASES = frozenset({
    "application/font-woff", "application/font-woff2",
    "application/font-sfnt", "application/font-otf", "application/font-ttf",
    "application/font-eot", "application/x-font-woff",
    "application/x-font-woff2", "application/x-font-ttf",
    "application/x-font-truetype", "application/x-font-opentype",
    "application/x-font-otf", "application/x-woff", "application/x-ttf",
    "application/vnd.ms-fontobject", "application/woff", "application/woff2",
    "application/ttf", "application/otf",
})

#: media types that provably never match a screen device.
NON_SCREEN_MEDIA_TYPES = frozenset({
    "print", "speech", "tty", "tv", "projection", "braille", "embossed",
    "handheld", "aural", "3d-glasses",
})

#: ``crossorigin`` keywords the HTML parser/Blink understand.
CROSSORIGIN_KEYWORDS = frozenset({"", "anonymous", "use-credentials"})

#: which incumbent owns each rc-neutral census row (never a finding here).
CENSUS_OWNERS = {
    "missing_crossorigin": "check_preload_font_budget.py P3 / "
                           "font_preload_coverage_cli.py F3 / "
                           "check_font_preload_attrs.py A1",
    "missing_type": "optional per MDN; IsSupportedType returns true on an "
                    "empty type, so absence is not a defect",
    "type_ext_mismatch": "check_font_preload_attrs.py F1",
    "crossorigin_invalid_keyword": "check_font_preload_attrs.py F3",
    "duplicate_attrs": "check_font_preload_attrs.py F6",
}

#: href extensions the census maps to their canonical font MIME.
EXT_MIME = {"woff": "font/woff", "woff2": "font/woff2", "ttf": "font/ttf",
            "otf": "font/otf", "ttc": "font/collection"}

_VOID_TAGS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
})

_IDENT = re.compile(r"[A-Za-z0-9_-]+")
_WS = re.compile(r"\s")


def _lower(value: str) -> str:
    """ASCII-only lowercase (Blink's ToAsciiLower / StartsWithIgnoringAsciiCase)."""
    return "".join(c.lower() if "A" <= c <= "Z" else c for c in value)


# -- type ---------------------------------------------------------------------


def type_verdict(value: Optional[str]) -> Dict[str, Any]:
    """Classify a ``type`` attribute value for ``as=font``.

    ``verdict`` is one of ``absent`` / ``empty`` / ``parameters`` /
    ``legacy_alias`` / ``unsupported`` / ``supported``.
    """
    if value is None:
        return {"present": False, "raw": "", "norm": "", "verdict": "absent",
                "has_params": False, "legacy": False, "supported": False}
    raw = value
    stripped = raw.strip()
    if not stripped:
        return {"present": True, "raw": raw, "norm": "", "verdict": "empty",
                "has_params": False, "legacy": False, "supported": False}
    # Anything beyond the bare "type/subtype" token defeats the exact-match
    # gate: parameters, internal whitespace, or padded edges.
    has_params = (";" in stripped) or bool(_WS.search(stripped)) \
        or stripped != raw
    norm = _lower(stripped)
    if has_params:
        return {"present": True, "raw": raw, "norm": norm,
                "verdict": "parameters", "has_params": True, "legacy": False,
                "supported": False}
    if norm in LEGACY_FONT_ALIASES:
        return {"present": True, "raw": raw, "norm": norm,
                "verdict": "legacy_alias", "has_params": False, "legacy": True,
                "supported": False}
    supported = norm.startswith("font/") and norm[5:] in ENGINE_FONT_SUBTYPES
    return {"present": True, "raw": raw, "norm": norm,
            "verdict": "supported" if supported else "unsupported",
            "has_params": False, "legacy": False, "supported": supported}


# -- media --------------------------------------------------------------------


def _split_queries(value: str) -> List[str]:
    """Comma-split a media attribute, ignoring commas inside parentheses."""
    out: List[str] = []
    depth = 0
    cur: List[str] = []
    for ch in value:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur))
    return [q for q in (s.strip() for s in out) if q]


def _query_matches_screen(query: str) -> bool:
    """Conservative: False only when the query provably excludes screen."""
    q = query.strip()
    neg = False
    low = _lower(q)
    if low.startswith("not "):
        neg = True
        q = q[4:].strip()
    elif low.startswith("only "):
        q = q[5:].strip()
    if not q or q.startswith("("):
        return True  # feature-only query applies to "all" media types
    m = _IDENT.match(q)
    if not m:
        return True  # unparseable -> do not guess
    mtype = _lower(m.group(0))
    if mtype in ("screen", "all"):
        return not neg
    if mtype in NON_SCREEN_MEDIA_TYPES:
        return neg
    return True  # unknown type -> do not guess


def media_verdict(value: Optional[str]) -> Dict[str, Any]:
    """Classify a ``media`` attribute: can it ever match a screen device?"""
    if value is None or not value.strip():
        return {"present": False, "raw": value or "", "queries": [],
                "can_match_screen": True}
    queries = _split_queries(value)
    if not queries:
        return {"present": True, "raw": value, "queries": [],
                "can_match_screen": True}
    can = any(_query_matches_screen(q) for q in queries)
    return {"present": True, "raw": value, "queries": queries,
            "can_match_screen": can}


# -- scanning -----------------------------------------------------------------


class _Collector(HTMLParser):
    """Collect ``<link>`` records with head/body ancestry."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.records: List[Dict[str, Any]] = []
        self._stack: List[str] = []
        self._head_seen = False
        self._body_seen = False

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]):
        name = _lower(tag)
        if name == "head":
            self._head_seen = True
        elif name == "body":
            self._body_seen = True
        if name == "link":
            self._record(attrs)
        if name not in _VOID_TAGS:
            self._stack.append(name)

    def handle_startendtag(self, tag: str,
                           attrs: List[Tuple[str, Optional[str]]]):
        name = _lower(tag)
        if name == "head":
            self._head_seen = True
        elif name == "body":
            self._body_seen = True
        if name == "link":
            self._record(attrs, self_closed=True)

    def handle_endtag(self, tag: str):
        name = _lower(tag)
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i] == name:
                del self._stack[i:]
                break

    def _record(self, attrs: List[Tuple[str, Optional[str]]],
                self_closed: bool = False) -> None:
        # First occurrence wins, per the HTML parser (W364 F6 owns drift).
        seen: Dict[str, Optional[str]] = {}
        dups = 0
        for key, val in attrs:
            k = _lower(key)
            if k in seen:
                dups += 1
                continue
            seen[k] = val
        line, col = self.getpos()
        rel_raw = seen.get("rel") or ""
        rel_tokens = [_lower(t) for t in rel_raw.split()]
        as_raw = seen.get("as")
        rec: Dict[str, Any] = {
            "index": len(self.records),
            "line": line,
            "col": col,
            "element": "link",
            "attrs": seen,
            "duplicate_attrs": dups,
            "rel_tokens": rel_tokens,
            "is_preload": "preload" in rel_tokens,
            "as_raw": as_raw if as_raw is not None else "",
            "as": _lower(as_raw.strip()) if as_raw is not None else "",
            "type_raw": seen.get("type"),
            "crossorigin_present": "crossorigin" in seen,
            "crossorigin_raw": seen.get("crossorigin"),
            "media_raw": seen.get("media"),
            "href": seen.get("href") or "",
            "in_head": "head" in self._stack,
            "in_body": "body" in self._stack,
            "head_seen": self._head_seen,
            "body_seen": self._body_seen,
            "self_closed": self_closed,
        }
        self.records.append(rec)


def scan_font_preloads(markup: str) -> List[Dict[str, Any]]:
    """Font preload records in document order (empty list for non-str input
    is impossible — a non-str raises ``TypeError``)."""
    if not isinstance(markup, str):
        raise TypeError("markup must be str")
    parser = _Collector()
    parser.feed(markup)
    parser.close()
    return [r for r in parser.records
            if r["is_preload"] and r["as"] == "font"]


# -- findings -----------------------------------------------------------------


def _finding(code: str, rec: Dict[str, Any], message: str) -> Dict[str, Any]:
    severity = "error" if code in ERROR_CODES else "warning"
    return {"code": code, "severity": severity, "line": rec["line"],
            "col": rec["col"], "element": rec["element"], "index": rec["index"],
            "href": rec["href"], "message": message,
            "_k": (rec["line"], rec["col"], code, rec["index"])}


def font_preload_findings(records: Sequence[Dict[str, Any]]
                          ) -> List[Dict[str, Any]]:
    """FP01-FP06 over font preload records; sorted, deterministic."""
    findings: List[Dict[str, Any]] = []
    for rec in records:
        tv = type_verdict(rec["type_raw"])
        if tv["verdict"] == "parameters":
            findings.append(_finding(FP_TYPE_PARAMETERS, rec, (
                'type="%s" carries parameters or padding; the engine gate is '
                "an exact subtype match, so the hint is skipped (use a bare "
                "font/<subtype>)" % tv["raw"])))
        elif tv["verdict"] == "legacy_alias":
            findings.append(_finding(FP_TYPE_LEGACY, rec, (
                'type="%s" is a pre-RFC-8081 alias with no font/ prefix; Blink '
                "and WebKit both skip the hint (use %s)"
                % (tv["raw"], _canonical_for(rec["href"])))))
        elif tv["verdict"] == "unsupported":
            findings.append(_finding(FP_TYPE_UNSUPPORTED, rec, (
                'type="%s" is not accepted for as=font; both engines accept '
                "only font/woff, font/woff2, font/otf, font/ttf, font/sfnt "
                "and skip the hint" % tv["raw"])))
        if rec["crossorigin_present"]:
            value = rec["crossorigin_raw"] or ""
            if _lower(value.strip()) == "use-credentials":
                findings.append(_finding(FP_CREDENTIALS, rec, (
                    'crossorigin="use-credentials" cannot match a font fetch '
                    "(CORS mode, same-origin credentials), so the preload is "
                    'never reused; use crossorigin="anonymous" or a bare '
                    "crossorigin")))
        if not rec["in_head"] and (rec["in_body"] or rec["head_seen"]):
            findings.append(_finding(FP_NOT_IN_HEAD, rec, (
                "font preload outside <head>; the parser sees it after the "
                "CSS that triggers the font request, so the hint arrives too "
                "late")))
        mv = media_verdict(rec["media_raw"])
        if mv["present"] and not mv["can_match_screen"]:
            findings.append(_finding(FP_MEDIA_EXCLUDES, rec, (
                'media="%s" cannot match a screen device; Blink evaluates '
                "MediaMatches before the type gate and returns without "
                "fetching" % mv["raw"])))
    findings.sort(key=lambda f: f["_k"])
    return findings


def _canonical_for(href: str) -> str:
    """Best canonical ``font/*`` MIME for an href extension (advice only)."""
    path = href.split("?", 1)[0].split("#", 1)[0]
    ext = path.rsplit(".", 1)[-1].lower() if "." in path else ""
    return EXT_MIME.get(ext, "font/woff2")


def _strip_keys(findings: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [{k: v for k, v in f.items() if k != "_k"} for f in findings]


def _census(records: Sequence[Dict[str, Any]]) -> Dict[str, int]:
    c = {
        "font_preloads": len(records),
        "in_head": 0, "type_supported": 0, "type_unsupported": 0,
        "type_legacy_alias": 0, "type_parameters": 0, "type_empty": 0,
        "missing_type": 0, "missing_crossorigin": 0, "anonymous": 0,
        "use_credentials": 0, "crossorigin_invalid_keyword": 0,
        "media_present": 0, "media_excludes_screen": 0,
        "type_ext_mismatch": 0, "duplicate_attrs": 0,
    }
    for rec in records:
        if rec["in_head"]:
            c["in_head"] += 1
        tv = type_verdict(rec["type_raw"])
        verdict = tv["verdict"]
        if verdict == "absent":
            c["missing_type"] += 1
        elif verdict == "empty":
            c["type_empty"] += 1
            c["missing_type"] += 1
        elif verdict == "supported":
            c["type_supported"] += 1
        elif verdict == "legacy_alias":
            c["type_legacy_alias"] += 1
        elif verdict == "parameters":
            c["type_parameters"] += 1
        else:
            c["type_unsupported"] += 1
        if tv["present"] and tv["norm"]:
            ext = rec["href"].split("?", 1)[0].split("#", 1)[0]
            ext = ext.rsplit(".", 1)[-1].lower() if "." in ext else ""
            expect = EXT_MIME.get(ext)
            if expect and tv["norm"] != expect and verdict != "parameters":
                c["type_ext_mismatch"] += 1
        if rec["crossorigin_present"]:
            # HTML: a bare/empty crossorigin attribute is the anonymous keyword.
            value = _lower((rec["crossorigin_raw"] or "").strip())
            if value in ("", "anonymous"):
                c["anonymous"] += 1
            elif value == "use-credentials":
                c["use_credentials"] += 1
            elif value not in CROSSORIGIN_KEYWORDS:
                c["crossorigin_invalid_keyword"] += 1
        else:
            c["missing_crossorigin"] += 1
        mv = media_verdict(rec["media_raw"])
        if mv["present"]:
            c["media_present"] += 1
            if not mv["can_match_screen"]:
                c["media_excludes_screen"] += 1
        c["duplicate_attrs"] += rec["duplicate_attrs"]
    return c


def inspect_markup(markup: str, *, source: str = "") -> Dict[str, Any]:
    """Full FP01-FP06 report plus rc-neutral census for one HTML page."""
    records = scan_font_preloads(markup)
    findings = font_preload_findings(records)
    by_code: Dict[str, int] = {}
    for f in findings:
        by_code[f["code"]] = by_code.get(f["code"], 0) + 1
    errors = sum(1 for f in findings if f["severity"] == "error")
    return {
        "schema": SCHEMA,
        "source": source,
        "font_preloads": len(records),
        "records": [{
            "index": r["index"], "line": r["line"], "col": r["col"],
            "href": r["href"], "as": r["as"], "type": r["type_raw"],
            "crossorigin": r["crossorigin_raw"],
            "media": r["media_raw"], "in_head": r["in_head"],
        } for r in records],
        "census": _census(records),
        "findings": _strip_keys(findings),
        "counts": {"errors": errors, "warnings": len(findings) - errors,
                   "by_code": dict(sorted(by_code.items()))},
        "policy": {
            "engine_font_subtypes": sorted(ENGINE_FONT_SUBTYPES),
            "legacy_aliases": sorted(LEGACY_FONT_ALIASES),
            "non_screen_media_types": sorted(NON_SCREEN_MEDIA_TYPES),
            "owners": dict(CENSUS_OWNERS),
        },
        "ok": errors == 0,
    }


def _read_text(path: Path) -> Optional[str]:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def inspect_path(path: str) -> Dict[str, Any]:
    """``inspect_markup`` over a UTF-8 file; undecodable bytes replaced."""
    p = Path(path)
    text = _read_text(p)
    if text is None:
        raise OSError("unreadable file: %s" % path)
    return inspect_markup(text, source=str(p))


def format_report(report: Dict[str, Any]) -> List[str]:
    """CI log lines: one per finding plus a summary tail (no clock)."""
    lines: List[str] = []
    for f in report["findings"]:
        lines.append("%s %s line %d <%s> %s" % (
            f["code"], f["severity"], f["line"], f["element"], f["message"]))
    c = report["counts"]
    lines.append("%s: %d font preload(s), %d error(s), %d warning(s) — %s" % (
        report["source"] or "(markup)", report["font_preloads"],
        c["errors"], c["warnings"], "PASS" if report["ok"] else "FAIL"))
    return lines


def inspect_files(paths: Sequence[str]) -> Dict[str, Any]:
    """Per-file reports plus an aggregate; unreadable files list, never crash."""
    reports: List[Dict[str, Any]] = []
    unreadable: List[str] = []
    for path in paths:
        try:
            reports.append(inspect_path(path))
        except OSError:
            unreadable.append(str(path))
    totals = {"errors": 0, "warnings": 0, "files": len(reports),
              "font_preloads": 0, "by_code": {}}
    for rep in reports:
        totals["errors"] += rep["counts"]["errors"]
        totals["warnings"] += rep["counts"]["warnings"]
        totals["font_preloads"] += rep["font_preloads"]
        for code, n in rep["counts"]["by_code"].items():
            totals["by_code"][code] = totals["by_code"].get(code, 0) + n
    totals["by_code"] = dict(sorted(totals["by_code"].items()))
    return {
        "schema": SCHEMA,
        "files": reports,
        "unreadable": unreadable,
        "totals": totals,
        "ok": totals["errors"] == 0 and not unreadable,
    }


# -- CLI ----------------------------------------------------------------------


def _build_argp() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="mm2_font_preload_ok.py",
        description="Verify <link rel=preload as=font> hints carry a type "
                    "the engines accept and a crossorigin value that matches "
                    "a font fetch (pure stdlib, offline).")
    ap.add_argument("--file", action="append", default=[], metavar="PATH",
                    help="HTML page to inspect (repeatable)")
    ap.add_argument("--json", action="store_true", dest="as_json",
                    help="emit the full aggregate as JSON")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress per-finding lines, summary only")
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _build_argp().parse_args(argv)
    if not args.file:
        print("error: at least one --file is required", file=sys.stderr)
        return 2
    aggregate = inspect_files(args.file)
    if aggregate["unreadable"]:
        for path in aggregate["unreadable"]:
            print("error: unreadable file: %s" % path, file=sys.stderr)
        if args.as_json:
            print(json.dumps(aggregate, indent=2, sort_keys=True))
        return 2
    if args.as_json:
        print(json.dumps(aggregate, indent=2, sort_keys=True))
    elif args.quiet:
        t = aggregate["totals"]
        print("%d file(s), %d font preload(s), %d error(s), %d warning(s) — %s"
              % (t["files"], t["font_preloads"], t["errors"], t["warnings"],
                 "PASS" if aggregate["ok"] else "FAIL"))
    else:
        for rep in aggregate["files"]:
            for line in format_report(rep):
                print(line)
            if rep["findings"] or rep["font_preloads"]:
                print()
        t = aggregate["totals"]
        print("TOTAL: %d file(s), %d font preload(s), %d error(s), "
              "%d warning(s) — %s" % (
                  t["files"], t["font_preloads"], t["errors"], t["warnings"],
                  "PASS" if aggregate["ok"] else "FAIL"))
    return 0 if aggregate["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
