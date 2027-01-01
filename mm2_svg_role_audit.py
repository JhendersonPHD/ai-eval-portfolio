"""mm2_svg_role_audit.py — inline-SVG role/title accessibility audit (W557).

Pure stdlib (``html.parser``), offline, no clock, byte-deterministic.
Confirms the two facts a screen reader needs from every *informative*
inline ``<svg>``: it advertises ``role="img"``, and it names itself with a
real ``<title>`` NODE that is a direct child of that svg root.

Why this is not ``svg_a11y_attrs.py`` (W538) re-run: that tool answers
"does this svg HAVE an accessible name" and accepts ``aria-label`` as
sufficient, and it never sees the enclosing document. This module owns the
two laws the per-element view cannot express:

  * the TITLE-NODE law — an ``aria-label`` string is one line of markup
    that drifts from the chart silently; a ``<title>`` child is the
    SVG-AAM-canonical name source, so an informative svg with no direct
    ``<title>`` child is a finding even when it carries a label;
  * the DOCUMENT-SCOPE law — ``aria-labelledby`` ids are resolved against
    every ``id`` in the whole page (HTML hosts, sibling svgs, a def block
    declared later in the document), which a per-svg scanner cannot do.

Collision map (read before writing): ``svg_a11y_attrs.py`` A1-A8
(attribute-level name/role/viewBox, svg-internal only);
``tools/check_image_hints.py`` I1-I3 (img hints, not svg);
the untracked ``mm2_svg_aria_check.py`` draft (subtree/chart facts —
different output contract). None of them enforces role=img + root-scoped
title node + whole-document labelledby resolution together.

Laws (above = first element child of that svg ROOT; a title inside a
nested ``<g>`` or a nested svg belongs to that subtree, not the root):

  1. SR01_missing_role (ERROR)    — informative svg declares no role at
     all; AT falls back to "graphic"/generic and the name may be dropped.
  2. SR02_role_not_img (WARNING)  — role present but not ``img``
     (``graphics-document``/``graphics-symbol`` are SVG-AAM-valid but do
     not announce as an image; charts in eval pages want img).
  3. SR03_missing_title_node (ERROR) — informative svg has no DIRECT
     ``<title>`` child; ``aria-label`` alone does NOT satisfy this law.
  4. SR04_empty_title (ERROR)     — root ``<title>`` node exists but its
     text (after entity decode + strip) is empty/whitespace.
  5. SR05_title_not_first (WARN)  — titled but the ``<title>`` is not the
     first element child; AT is inconsistent about announcing late titles.
  6. SR06_dangling_labelledby (ERROR) — ``aria-labelledby`` token not
     found anywhere in the document's id map (checked for decorative
     svgs too: a dead reference is a dead reference).
  7. SR07_vacuous_title (WARNING) — title text is a bare placeholder
     (``chart``, ``image``, ``icon``, ``svg``, ``figure``...): the node
     exists but names nothing (ACT 7d6734 wants a NON-EMPTY name — this
     is the empty-in-spirit case).

Decorative svgs (``aria-hidden="true"``, ``role="presentation"``,
``role="none"``) are exempt from SR01-SR05 and SR07 by design; only an
accessible NAME (label/labelledby/title) on a hidden svg would be the
contradiction, and that axis belongs to ``svg_a11y_attrs`` A4.

Public API:
  * ``scan_svgs(markup)``          -> svg records, document order
  * ``collect_ids(markup)``        -> every id token in the document
  * ``role_findings(records, ids)``-> findings, sorted (index, code)
  * ``audit_html(markup, *, source)`` -> full report dict
  * ``format_report(report)``      -> CI log lines (no clock)
  * ``audit_files(paths)`` / ``main(argv)`` -> CLI, exit 0 pass / 1 errors
    / 2 usage (no --file, bad flag, unreadable file)

Schema: ``l3-portfolio/mm2-svg-role-audit/v1``.
Citations: w3.org/TR/svg-aam-1.0 (title = first-child name source),
w3.org/WAI/standards-guidelines/act/rules/7d6734 (explicit role needs
non-empty name), developer.mozilla.org <title> SVG reference,
marcom.wwu.edu naming guide (role="img" convention).
"""
from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/mm2-svg-role-audit/v1"

#: codes whose severity is "error"; anything absent is a warning.
ERROR_CODES = frozenset({
    "SR01_missing_role",
    "SR03_missing_title_node",
    "SR04_empty_title",
    "SR06_dangling_labelledby",
})

#: roles that mark an svg as decorative (exempt from the naming laws).
DECORATIVE_ROLES = frozenset({"presentation", "none"})

#: SVG-AAM roles that are valid-but-not-img (SR02 names them as legal).
VALID_ALT_ROLES = frozenset(
    {"graphics-document", "graphics-symbol", "graphics-object", "group"})

#: bare placeholders: a title node that exists but names nothing.
VACUOUS_TITLES = frozenset({
    "chart", "charts", "graph", "graphs", "image", "images", "icon",
    "icons", "graphic", "graphics", "svg", "picture", "photo", "drawing",
    "diagram", "figure", "logo", "placeholder", "untitled", "unnamed",
    "n/a", "na", "test",
})

#: elements that never have element children in practice (svg + html void);
#: pushing them on the stack would mis-parent a following sibling title.
_VOID_TAGS = frozenset({
    "area", "base", "br", "circle", "col", "ellipse", "embed", "hr",
    "image", "img", "input", "line", "link", "meta", "path", "polygon",
    "polyline", "rect", "source", "stop", "track", "use", "wbr",
})

_WS = re.compile(r"\s+")


class SvgRoleError(ValueError):
    """Raised on contract violations of this module's inputs."""


__all__ = [
    "SCHEMA", "ERROR_CODES", "DECORATIVE_ROLES", "VALID_ALT_ROLES",
    "VACUOUS_TITLES", "SvgRoleError", "scan_svgs", "collect_ids",
    "role_findings", "audit_html", "format_report", "audit_files", "main",
]


def _norm(value: str | None) -> str:
    return (value or "").strip().lower()


def _tokens(value: str | None) -> list[str]:
    raw = (value or "").strip()
    return _WS.split(raw) if raw else []


def _excerpt(text: str, limit: int = 60) -> str:
    flat = _WS.sub(" ", text).strip()
    return flat if len(flat) <= limit else flat[: limit - 1] + "\u2026"


class _SvgAuditCollector:
    """One HTMLParser walk: svg roots + every id token in the document."""

    def __init__(self) -> None:
        self.records: list[dict] = []
        self.ids: set[str] = set()
        self._line = 1
        self._hidden_depth = 0
        # stack entries: (tag, owning_svg_root_or_None, captures_title_text,
        #                 opened_hidden_subtree)
        self._stack: list[tuple[str, dict | None, bool, bool]] = []

    def _note_id(self, attrs: dict) -> None:
        raw = attrs.get("id")
        if raw:
            for tok in _tokens(raw):
                self.ids.add(tok)

    def _push(self, tag: str, rec: dict | None, captures: bool,
              own_hidden: bool) -> None:
        if own_hidden:
            self._hidden_depth += 1
        self._stack.append((tag, rec, captures, own_hidden))

    def start(self, tag: str, attrs: dict, selfclosed: bool) -> None:
        self._note_id(attrs)
        own_hidden = _norm(attrs.get("aria-hidden")) == "true"
        # ARIA subtree inheritance: an aria-hidden ancestor hides the svg
        # too, and a child aria-hidden="false" cannot re-expose it.
        hidden_effective = own_hidden or self._hidden_depth > 0
        # The enclosing open svg root (stack top) adopts this element as a
        # direct child: first_child bookkeeping + title ownership.
        svg_rec: dict | None = None
        if self._stack and self._stack[-1][0] == "svg":
            svg_rec = self._stack[-1][1]
        if svg_rec is not None and svg_rec["first_child"] is None:
            svg_rec["first_child"] = tag

        if tag == "svg":
            rec = {
                "index": len(self.records),
                "line": self._line,
                "id": (attrs.get("id") or "").strip(),
                "role": _norm(attrs.get("role")),
                "aria_hidden": _norm(attrs.get("aria-hidden")),
                "hidden_effective": "true" if hidden_effective else "false",
                "label": (attrs.get("aria-label") or "").strip(),
                "labelledby_refs": _tokens(attrs.get("aria-labelledby")),
                "first_child": None,
                "title_present": False,
                "title_text": "",
                "title_seen": False,
                "title_parts": [],
            }
            self.records.append(rec)
            if not selfclosed:
                self._push(tag, rec, False, own_hidden)
            return

        if tag == "title":
            # Only the FIRST <title> direct child of a root owns the name;
            # duplicates are a different tool's axis (A7 in W538).
            owns = svg_rec is not None and not svg_rec["title_seen"]
            if svg_rec is not None:
                svg_rec["title_seen"] = True
                if owns:
                    svg_rec["title_present"] = True
            if not selfclosed:
                self._push(tag, svg_rec if owns else None, owns, own_hidden)
            return

        if tag in _VOID_TAGS or selfclosed:
            return
        self._push(tag, None, False, own_hidden)

    def end(self, tag: str) -> None:
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i][0] == tag:
                entry = self._stack[i]
                if entry[2] and entry[1] is not None:
                    entry[1]["title_text"] += "".join(entry[1]["title_parts"])
                    entry[1]["title_parts"] = []
                self._hidden_depth -= sum(1 for e in self._stack[i:]
                                          if e[3])
                del self._stack[i:]
                break

    def data(self, text: str) -> None:
        if self._stack:
            tag, rec, captures, _ = self._stack[-1]
            if captures and rec is not None and tag == "title":
                rec["title_parts"].append(text)


class _Parser(HTMLParser):
    """Thin bridge: forwards tag/text events + line numbers."""

    def __init__(self, collector: _SvgAuditCollector) -> None:
        super().__init__(convert_charrefs=True)
        self._c = collector

    def handle_starttag(self, tag, attrs):  # noqa: ANN001
        self._c._line = self.getpos()[0]
        self._c.start(tag, dict(attrs), False)

    def handle_startendtag(self, tag, attrs):  # noqa: ANN001
        self._c._line = self.getpos()[0]
        self._c.start(tag, dict(attrs), True)

    def handle_endtag(self, tag):  # noqa: ANN001
        self._c.end(tag)

    def handle_data(self, data):  # noqa: ANN001
        self._c.data(data)


def _walk(markup: str) -> tuple[list[dict], set[str]]:
    if not isinstance(markup, str):
        raise TypeError(f"markup must be str, got {type(markup).__name__}")
    collector = _SvgAuditCollector()
    parser = _Parser(collector)
    parser.feed(markup)
    parser.close()
    # Unterminated roots (degenerate markup): flush stray title buffers.
    for rec in collector.records:
        if rec["title_parts"]:
            rec["title_text"] += "".join(rec["title_parts"])
            rec["title_parts"] = []
        rec.pop("title_seen", None)
    return collector.records, collector.ids


def scan_svgs(markup: str) -> list[dict]:
    """Every ``<svg>`` root in document order (nested roots counted).

    Record: ``index`` (0-based), ``line`` (1-based), ``id``, ``role``
    (normalised, "" = absent), ``aria_hidden``, ``label``,
    ``labelledby_refs``, ``first_child`` (tag name of first element child
    or None), ``title_present`` (DIRECT-child <title> of this root),
    ``title_text`` (entity-decoded text of the first root title).
    """
    records, _ = _walk(markup)
    return records


def collect_ids(markup: str) -> set[str]:
    """Every id token (whitespace-split) declared anywhere in the document."""
    _, ids = _walk(markup)
    return ids


# -- law evaluation -----------------------------------------------------------


def _informative(rec: dict) -> bool:
    """Decorative = (inherited) aria-hidden true or presentation/none role."""
    return not (rec["hidden_effective"] == "true"
                or rec["role"] in DECORATIVE_ROLES)


def role_findings(records: list[dict],
                  ids: set[str] | frozenset[str]) -> list[dict]:
    """SR01-SR07 findings over pre-scanned records + document id map."""
    if not isinstance(ids, (set, frozenset)):
        raise SvgRoleError("ids must be a set of id tokens")
    findings: list[dict] = []

    def hit(code: str, rec: dict, message: str) -> None:
        findings.append({
            "code": code,
            "severity": "error" if code in ERROR_CODES else "warning",
            "line": rec["line"],
            "svg_index": rec["index"],
            "id": rec["id"] or f"svg#{rec['index']}",
            "message": message,
        })

    for rec in records:
        # SR06 is scope-neutral: dead references are dead, hidden or not.
        missing = [ref for ref in rec["labelledby_refs"] if ref not in ids]
        if missing:
            hit("SR06_dangling_labelledby", rec,
                'aria-labelledby references id(s) found nowhere in the '
                f'document: {", ".join(missing)}')
        if not _informative(rec):
            continue

        if not rec["role"]:
            hit("SR01_missing_role", rec,
                'informative <svg> declares no role; screen readers fall '
                'back to a generic graphic node — add role="img"')
        elif rec["role"] != "img":
            note = (" (SVG-AAM valid, but it does not announce as an "
                    "image)") if rec["role"] in VALID_ALT_ROLES else ""
            hit("SR02_role_not_img", rec,
                f'role="{rec["role"]}" instead of role="img"{note}')

        if not rec["title_present"]:
            hit("SR03_missing_title_node", rec,
                "no <title> element as a direct child of the svg root; "
                "an aria-label alone is not the SVG-AAM canonical name "
                "source and drifts from the drawing silently")
        else:
            text = _WS.sub(" ", rec["title_text"]).strip()
            if not text:
                hit("SR04_empty_title", rec,
                    "<title> node is empty/whitespace — an accessible "
                    "name that says nothing (ACT 7d6734)")
            else:
                if rec["first_child"] != "title":
                    hit("SR05_title_not_first", rec,
                        f'<title> present but first element child is '
                        f'<{rec["first_child"]}>; AT may miss a late title')
                if text.casefold() in VACUOUS_TITLES:
                    hit("SR07_vacuous_title", rec,
                        f'title "{_excerpt(text)}" is a bare placeholder — '
                        "name the metric/result the chart shows instead")

    findings.sort(key=lambda f: (f["svg_index"], f["code"]))
    return findings


# -- report -------------------------------------------------------------------


def audit_html(markup: str, *, source: str = "<inline>") -> dict:
    """Full report dict for one HTML/SVG document (pure function)."""
    records, ids = _walk(markup)
    findings = role_findings(records, ids)
    counts = {"errors": 0, "warnings": 0, "by_code": {}}
    for f in findings:
        counts["errors" if f["severity"] == "error" else "warnings"] += 1
        counts["by_code"][f["code"]] = counts["by_code"].get(f["code"], 0) + 1
    informative = [r for r in records if _informative(r)]
    codes_hit = {f["code"] for f in findings}
    policy = {
        "roles_img_ok": not (codes_hit & {"SR01_missing_role",
                                          "SR02_role_not_img"}),
        "titles_ok": not (codes_hit & {"SR03_missing_title_node",
                                       "SR04_empty_title",
                                       "SR07_vacuous_title"}),
    }
    return {
        "schema": SCHEMA,
        "source": source,
        "svgs": len(records),
        "informative": len(informative),
        "decorative": len(records) - len(informative),
        "titled": sum(1 for r in informative
                      if r["title_present"] and r["title_text"].strip()),
        "findings": findings,
        "counts": counts,
        "policy": policy,
        "ok": counts["errors"] == 0,
    }


def format_report(report: dict) -> str:
    """Human-readable CI log lines for one report (no clock)."""
    head = (f'mm2 svg-role audit: {report["source"] or "<inline>"} — '
            f'{report["svgs"]} svg (informative {report["informative"]}, '
            f'decorative {report["decorative"]}, '
            f'titled {report["titled"]})')
    lines = [head]
    if not report["findings"]:
        lines.append("  no findings")
    for f in report["findings"]:
        lines.append(f'  [{f["severity"].upper()}] {f["code"]} '
                     f'(line {f["line"]}, {f["id"]}): {f["message"]}')
    pol = report["policy"]
    verdict = "PASS" if report["ok"] else "FAIL"
    lines.append(f'  policy: roles_img_ok={pol["roles_img_ok"]} '
                 f'titles_ok={pol["titles_ok"]} -> {verdict} '
                 f'({report["counts"]["errors"]} errors, '
                 f'{report["counts"]["warnings"]} warnings)')
    return "\n".join(lines)


def audit_files(paths: list[str]) -> list[dict]:
    """audit_html over each file path; OSError propagates to the CLI."""
    reports = []
    for path in paths:
        with open(path, encoding="utf-8", errors="replace") as fh:
            reports.append(audit_html(fh.read(), source=path))
    return reports


# -- CLI ----------------------------------------------------------------------


def _cli(argv: list[str]) -> int:
    files: list[str] = []
    as_json = False
    quiet = False
    i = 0
    while i < len(argv):
        tok = argv[i]
        if tok == "--file":
            if i + 1 >= len(argv):
                print("error: --file needs a path", file=sys.stderr)
                return 2
            files.append(argv[i + 1])
            i += 2
        elif tok == "--json":
            as_json = True
            i += 1
        elif tok == "--quiet":
            quiet = True
            i += 1
        else:
            print(f"error: unknown argument {tok!r}", file=sys.stderr)
            return 2
    if not files:
        print("error: at least one --file is required", file=sys.stderr)
        return 2
    try:
        reports = audit_files(files)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if as_json:
        print(json.dumps(reports, sort_keys=True, indent=1))
    elif not quiet:
        for rep in reports:
            print(format_report(rep))
    return 0 if all(r["ok"] for r in reports) else 1


def main(argv: list[str] | None = None) -> int:
    return _cli(list(sys.argv[1:] if argv is None else argv))


if __name__ == "__main__":
    raise SystemExit(main())
