#!/usr/bin/env python3
"""W183 (2026-12-25) mm2_visual_media_qa — HTML datetime / ISO-8601 lint CLI
(read-only, stdlib-only).

THE AXIS THIS CLI OWNS
----------------------
`datetime` is the only machine-readable timestamp most pages ship, and it is
the field rich-result extraction and every feed reader actually parses. A
value that fails the HTML date-and-time ABNF is silently DROPPED (the element
degrades to its text, which no machine can read), and a value that parses but
names an impossible instant (`2023-02-29`) or smuggles an ISO-8601
*basic*-format offset (`+0530`, which the ABNF rejects because it requires a
colon) publishes a wrong or missing date with no console error at all.

No incumbent owns this axis: `grep -rl "datetime=" scripts ../scripts` finds
no auditor, and the live `site/` tree carries no `datetime` attribute today
(`grep -rc 'datetime=' site --include=*.html` -> no matches), so this CLI
ships the law before the first violation rather than describing one.

Spec basis (live-cited 2026-12-25 via search_hub):
  https://html.spec.whatwg.org/multipage/common-microformats.html
      valid date / month / year / week / time / local + global date and time
      / duration strings; the `[Tt ]` separator rule; the ABNF that REQUIRES a
      colon in the time-zone offset, so `+0530` is not a datetime string.
  https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-time-element
      `<time>` must carry a valid datetime attribute OR its contents must
      themselves be a valid datetime string.
  https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/time
      machine-readable translation intent; datetime on del/ins only.
  https://www.rfc-editor.org/rfc/rfc3339
      canonical `T` separator, upper-case `Z`, colon in offsets.
  https://shkspr.mobi/blog/2025/12/fixing-date-time-not-in-iso-8601-format-in-google-search-console/
      live consequence: Search Console's "Date/time not in ISO 8601 format"
      is exactly this class of markup bug.

Laws (errors -> rc 1):
  T1 invalid_datetime_syntax  the value matches no valid HTML datetime string
                              (bad shape, surrounding whitespace, colon-less
                              offset, designator-less duration, ...).
  T2 impossible_instant       the shape matches but the calendar/clock value
                              does not exist: month 13, 2023-02-29, day 31 of
                              a 30-day month, 24:00, minute 60, second 61, a
                              leap second outside 23:59:60, an offset beyond
                              +/-23:59, ISO week 54 of a 52-week year.
  T3 time_text_not_datetime   `<time>` with NO datetime attribute whose text
                              is not itself a valid datetime string: the
                              machine-readable moment is simply absent.
  T4 empty_datetime           a datetime attribute that is empty or
                              whitespace-only.

Advisories (rc 0 unless --strict-advisories):
  T5 inert_foreign_datetime   datetime on an element other than time/del/ins:
                              inert markup that reads as a date contract.
  T6 noncanonical_datetime    valid but not canonical RFC 3339 / ISO 8601
                              punctuation: space separator, lower-case z or w.
  T7 naive_local_datetime     a time-bearing value with NO UTC offset:
                              unambiguous to a browser, divergent across
                              syndication consumers.
  T8 ins_del_missing_datetime `<ins>`/`<del>` carrying date-like prose with no
                              datetime attribute: the edit date is text, not
                              data.

Read-only: never writes inside --root. Exit codes 0 = clean, 1 = findings (or
advisories with --strict-advisories), 2 = InputLaw (bad root / unwritable
artefact path), printed to stderr as `time-iso-lint InputLaw: ...`.

Usage:
  python3 html_time_datetime_iso_cli.py --root site
  python3 html_time_datetime_iso_cli.py --root site --md-out r.md \
      --json-out r.json --strict-advisories
"""

from __future__ import annotations

import argparse
import calendar
import json
import re
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/html-time-datetime-iso/v1"
TOOL = "time-iso-lint"

VOID = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
})
# Text inside these never counts as a <time> element's datetime text.
OPAQUE = frozenset({"script", "style", "template", "noscript"})
# HTML defines the datetime attribute on exactly these three elements.
DATETIME_TAGS = frozenset({"time", "del", "ins"})

Y4 = r"\d{4,}"
GLOBAL_DT_RE = re.compile(
    rf"\A(?P<y>{Y4})-(?P<mo>\d{{2}})-(?P<d>\d{{2}})(?P<sep>[Tt ])"
    r"(?P<h>\d{2}):(?P<mi>\d{2})"
    r"(?::(?P<s>\d{2})(?:\.(?P<frac>\d+))?)?"
    r"(?P<off>[Zz]|[+-]\d{2}:\d{2})?\Z")
DATE_RE = re.compile(rf"\A(?P<y>{Y4})-(?P<mo>\d{{2}})-(?P<d>\d{{2}})\Z")
MONTH_RE = re.compile(rf"\A(?P<y>{Y4})-(?P<mo>\d{{2}})\Z")
YEAR_RE = re.compile(rf"\A(?P<y>{Y4})\Z")
WEEK_RE = re.compile(rf"\A(?P<y>{Y4})-(?P<ww>[Ww])(?P<w>\d{{2}})\Z")
TIME_RE = re.compile(
    r"\A(?P<h>\d{2}):(?P<mi>\d{2})(?::(?P<s>\d{2})(?:\.(?P<frac>\d+))?)?\Z")
DUR_WEEK_RE = re.compile(r"\A(?P<w>\d+)W\Z")
DUR_DATE_RE = re.compile(r"\A(?:(?P<y>\d+)Y)?(?:(?P<mo>\d+)M)?(?:(?P<d>\d+)D)?\Z")
DUR_TIME_RE = re.compile(
    r"\A(?:(?P<h>\d+)H)?(?:(?P<m>\d+)M)?(?:(?P<s>\d+(?:\.\d+)?)S)?\Z")
# Only used to decide whether an ins/del is *talking about* a date.
DATEISH_RE = re.compile(
    r"\b\d{4}-\d{1,2}-\d{1,2}\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b|"
    r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2}"
    r"(?:st|nd|rd|th)?,?\s+\d{2,4}\b", re.IGNORECASE)
WS_RE = re.compile(r"\s+")

LAWS = {
    "T1": ("error", "datetime value matches no valid HTML datetime string"),
    "T2": ("error", "datetime shape parses but names an impossible instant"),
    "T3": ("error", "<time> has no datetime and no valid datetime text"),
    "T4": ("error", "datetime attribute is empty or whitespace-only"),
    "T5": ("advisory", "datetime on a non time/del/ins element is inert"),
    "T6": ("advisory", "valid but not canonical RFC 3339 / ISO 8601 form"),
    "T7": ("advisory", "time-bearing value with no UTC offset (naive local)"),
    "T8": ("advisory", "ins/del with date-like text but no datetime"),
}


def fail_law(message: str) -> int:
    print(f"{TOOL} InputLaw: {message}", file=sys.stderr)
    return 2


def days_in_month(year: int, month: int) -> int:
    """Real month length; years outside the proleptic range fall back to 31."""
    if 1 <= year <= 9999 and 1 <= month <= 12:
        return calendar.monthrange(year, month)[1]
    return 31


def iso_weeks_in_year(year: int) -> int | None:
    """52 or 53 when checkable, None when the year is out of date()'s range."""
    if 1 <= year <= 9999:
        # ISO 8601: an ISO year has 53 weeks iff 1 Jan or 31 Dec is a Thursday.
        return 53 if calendar.weekday(year, 1, 1) == 3 or \
            calendar.weekday(year, 12, 31) == 3 else 52
    return None


def bad_date(y: str, mo: str | None, d: str | None) -> str | None:
    """Calendar-validity reason for a year/month/(day) triple, or None."""
    yi = int(y)
    if yi == 0:
        return ("year 0000: the proleptic Gregorian calendar the spec uses has "
                "no year 0 (0001-01-01 is the earliest date)")
    if mo is not None and not 1 <= int(mo) <= 12:
        return f"month {mo} is outside 01..12"
    if d is not None:
        di = int(d)
        limit = days_in_month(yi, int(mo or 1))
        if not 1 <= di <= limit:
            return (f"day {d} does not exist in {y}-{mo or '01'} "
                    f"(that month has {limit} days)")
    return None


def bad_time(h: str, mi: str, s: str | None) -> str | None:
    """Clock-validity reason for hour/minute/optional second, or None."""
    hi, mii = int(h), int(mi)
    if hi > 23:
        return f"hour {h} is outside 00..23"
    if mii > 59:
        return f"minute {mi} is outside 00..59"
    if s is not None:
        si = int(s)
        if si > 60 or (si == 60 and not (hi == 23 and mii == 59)):
            return ("second %s is invalid: 00..59, with 60 reserved for the "
                    "23:59:60 leap second" % s)
    return None


def bad_offset(off: str | None) -> str | None:
    if off is None or off in ("Z", "z"):
        return None
    oh, om = int(off[1:3]), int(off[4:6])
    if oh > 23:
        return f"UTC offset {off}: the hours part exceeds 23"
    if om > 59:
        return f"UTC offset {off}: the minutes part exceeds 59"
    return None


def bad_duration(body: str) -> str | None:
    """Reason the part after the leading P of a duration is invalid, or None."""
    if DUR_WEEK_RE.match(body):
        return None                      # weeks-only form: \d+W, no T allowed
    if "T" in body:
        dp, _, tp = body.partition("T")
        if "T" in tp:
            return "two T designators: a duration splits at most once"
        has_time = True
    else:
        dp, tp, has_time = body, None, False
    if not dp and not has_time:
        return "P carries no component: PT5M, P3D, P2W are the smallest forms"
    if dp:
        m = DUR_DATE_RE.match(dp)
        if not m or not any(m.groups()):
            return (f"date part \"{dp}\" is not a non-empty ordered "
                    "Y/M/D designator sequence")
    if has_time:
        if not tp:
            return "T designator with no time component"
        m = DUR_TIME_RE.match(tp)
        if not m or not any(m.groups()):
            return (f"time part \"{tp}\" is not a non-empty ordered "
                    "H/M/S designator sequence")
        # Only the seconds designator may carry a fractional part.
        if "." in tp and not re.search(r"\d+\.\d+S\Z", tp):
            return (f"time part \"{tp}\": a fraction is allowed only on the "
                    "seconds designator (PT1.5H is not a duration string)")
    return None


def classify(value: str) -> dict:
    """Match one attribute value against the HTML datetime string grammar.

    Returns a dict: law (None | T1 | T2), reason, kind, naive, noncanonical.
    law T1 = the shape matches no valid datetime string; T2 = the shape
    matches but the instant cannot exist. naive/noncanonical drive the
    advisory laws T6/T7 and the census.
    """
    out = {"law": None, "reason": "", "kind": "", "naive": False,
           "noncanonical": []}
    if value != value.strip():
        out["law"] = "T1"
        out["reason"] = ("leading/trailing whitespace: the attribute value must "
                         "be exactly a valid datetime string")
        return out
    if value.startswith("P"):
        out["kind"] = "duration"
        reason = bad_duration(value[1:])
        if reason:
            out["law"] = "T1"
            out["reason"] = f"duration \"{value}\": {reason}"
        return out
    m = GLOBAL_DT_RE.match(value)
    if m:
        g = m.groupdict()
        out["kind"] = "date and time"
        reason = bad_date(g["y"], g["mo"], g["d"]) \
            or bad_time(g["h"], g["mi"], g["s"]) or bad_offset(g["off"])
        if reason:
            out["law"] = "T2"
            out["reason"] = reason
        if g["sep"] != "T":
            out["noncanonical"].append(
                "separator is %r: RFC 3339 writes the upper-case letter T"
                % g["sep"])
        if g["off"] == "z":
            out["noncanonical"].append(
                "lower-case z zone designator: RFC 3339 writes upper-case Z")
        if g["off"] is None:
            out["naive"] = True
        return out
    for rx, kind in ((WEEK_RE, "week"), (DATE_RE, "date"),
                     (MONTH_RE, "month"), (YEAR_RE, "year"),
                     (TIME_RE, "time")):
        m = rx.match(value)
        if not m:
            continue
        g = m.groupdict()
        out["kind"] = kind
        if kind == "week":
            weeks = iso_weeks_in_year(int(g["y"]))
            wi = int(g["w"])
            if wi < 1 or wi > 53 or (weeks is not None and wi > weeks):
                out["law"] = "T2"
                out["reason"] = (
                    f"week {g['w']} does not exist in {g['y']}"
                    + (f" (that ISO year has {weeks} weeks)"
                       if weeks is not None else ""))
        elif kind == "time":
            reason = bad_time(g["h"], g["mi"], g["s"])
            if reason:
                out["law"] = "T2"
                out["reason"] = reason
            out["naive"] = True           # a bare time has no offset by design
        else:
            reason = bad_date(g["y"], g.get("mo"), g.get("d"))
            if reason:
                out["law"] = "T2"
                out["reason"] = reason
        if kind == "week" and g["ww"] == "w":
            out["noncanonical"].append(
                "lower-case w week designator: ISO 8601 writes upper-case W")
        return out
    out["law"] = "T1"
    out["reason"] = ("matches no valid HTML datetime string (expected year, "
                     "month, date, week, time, local or global date and time, "
                     "or a P duration; note the offset needs a colon: "
                     "+05:30, not +0530)")
    return out


class Collector(HTMLParser):
    """Flatten a document into elements with attrs, line, parent, own text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.elements: list[dict] = []
        self.stack: list[int] = []

    def _open(self, tag: str, attrs, line: int) -> int:
        merged: dict[str, str] = {}
        for name, value in attrs:
            key = name.lower()
            merged[key] = "" if value is None else value
        el = {"tag": tag.lower(), "attrs": merged, "line": line,
              "parent": self.stack[-1] if self.stack else None, "own": []}
        index = len(self.elements)
        self.elements.append(el)
        self.stack.append(index)
        return index

    def handle_starttag(self, tag: str, attrs) -> None:
        self._open(tag, attrs, self.getpos()[0])
        if tag.lower() in VOID:
            self.stack.pop()

    def handle_startendtag(self, tag: str, attrs) -> None:
        self._open(tag, attrs, self.getpos()[0])
        self.stack.pop()

    def handle_endtag(self, tag: str) -> None:
        wanted = tag.lower()
        for depth in range(len(self.stack) - 1, -1, -1):
            if self.elements[self.stack[depth]]["tag"] == wanted:
                del self.stack[depth:]
                return
        # Stray close tag: ignored, matching browser recovery.

    def handle_data(self, data: str) -> None:
        if self.stack and self.elements[self.stack[-1]]["tag"] not in OPAQUE:
            self.elements[self.stack[-1]]["own"].append(data)

    def subtree_text(self) -> list[str]:
        """Per-element text including descendants; script/style subtrees drop."""
        texts = ["".join(el["own"]) for el in self.elements]
        for index in range(len(self.elements) - 1, 0, -1):
            if self.elements[index]["tag"] in OPAQUE:
                texts[index] = ""
            parent = self.elements[index]["parent"]
            if parent is not None:
                texts[parent] += texts[index]
        for index, el in enumerate(self.elements):
            if el["tag"] in OPAQUE:
                texts[index] = ""
        return texts


def text_is_datetime(text: str) -> bool:
    """True when the element's collapsed text is itself a valid datetime."""
    collapsed = WS_RE.sub(" ", text).strip()
    if not collapsed:
        return False
    return classify(collapsed)["law"] is None


def audit_page(rel: str, html: str) -> tuple[list[dict], dict]:
    parser = Collector()
    try:
        parser.feed(html)
        parser.close()
    except Exception as exc:                      # noqa: BLE001 - any parser break
        return [], {"page": rel, "time_elements": 0, "datetime_attrs": 0,
                    "unparsable": str(exc)}

    elements = parser.elements
    texts = parser.subtree_text()
    findings: list[dict] = []

    def add(code: str, el: dict, detail: str, **extra) -> None:
        findings.append({"page": rel, "law": code, "kind": LAWS[code][0],
                         "line": el["line"], "tag": el["tag"],
                         "detail": detail, **extra})

    census = {
        "page": rel, "time_elements": 0, "datetime_attrs": 0, "on_time": 0,
        "on_del": 0, "on_ins": 0, "on_foreign": 0, "valid": 0, "kinds": {},
        "naive": 0, "noncanonical": 0, "zulu": 0, "unparsable": "",
    }

    for index, el in enumerate(elements):
        attrs, tag = el["attrs"], el["tag"]
        if tag == "time":
            census["time_elements"] += 1
        if "datetime" in attrs:
            value = attrs["datetime"]
            census["datetime_attrs"] += 1
            if tag in DATETIME_TAGS:
                census["on_" + tag] += 1
            else:
                census["on_foreign"] += 1
                add("T5", el,
                    "datetime on <%s>: HTML defines the datetime attribute only "
                    "for <time>, <del> and <ins>, so this one is inert and "
                    "reads as a date contract to the next maintainer" % tag)
            if not value.strip():
                add("T4", el,
                    "datetime attribute is %s: the element falls back to its "
                    "text content, which consumers do not expect from an "
                    "attribute that looks filled in"
                    % ("empty" if value == "" else "whitespace-only"))
                continue
            verdict = classify(value)
            if verdict["law"]:
                add(verdict["law"], el,
                    "datetime=\"%s\" \u2014 %s" % (value[:48], verdict["reason"]),
                    value=value[:96])
                continue
            census["valid"] += 1
            kind = verdict["kind"]
            census["kinds"][kind] = census["kinds"].get(kind, 0) + 1
            if value.endswith("Z"):
                census["zulu"] += 1
            # T6 and T7 are independent axes: "2024-03-05 07:08" is both a
            # non-canonical separator AND a naive local instant, so both
            # advisories must fire on one value rather than one masking the
            # other behind an elif.
            if verdict["naive"]:
                census["naive"] += 1
                add("T7", el,
                    "datetime=\"%s\" carries no UTC offset: a browser reads it "
                    "in the visitor's own zone and syndicators guess, so the "
                    "published moment diverges per consumer" % value[:48],
                    value=value[:96])
            if verdict["noncanonical"]:
                census["noncanonical"] += 1
                add("T6", el,
                    "datetime=\"%s\" is valid HTML but not canonical: %s"
                    % (value[:48], "; ".join(verdict["noncanonical"])),
                    value=value[:96])
        elif tag == "time":
            if not text_is_datetime(texts[index]):
                shown = WS_RE.sub(" ", texts[index]).strip()[:48] or "(empty)"
                add("T3", el,
                    "<time> has no datetime attribute and its text \"%s\" is "
                    "not a valid datetime string, so no machine-readable "
                    "moment exists at all" % shown)
        elif tag in ("del", "ins"):
            body = WS_RE.sub(" ", texts[index]).strip()
            if DATEISH_RE.search(body):
                add("T8", el,
                    "<%s> announces an edit date in prose (\"%s\") but carries "
                    "no datetime attribute: the date is not machine-readable"
                    % (tag, body[:48]))

    return findings, census


def discover(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.html") if p.is_file())


def build_report(root: Path, strict: bool) -> dict:
    if not root.exists():
        raise FileNotFoundError(f"root does not exist: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"root is not a directory: {root}")

    pages = discover(root)
    all_findings: list[dict] = []
    censuses: list[dict] = []
    for path in pages:
        html = path.read_text(encoding="utf-8", errors="replace")
        findings, census = audit_page(path.relative_to(root).as_posix(), html)
        all_findings.extend(findings)
        censuses.append(census)

    by_code: dict[str, int] = {}
    kinds: dict[str, int] = {}
    for row in all_findings:
        by_code[row["law"]] = by_code.get(row["law"], 0) + 1
    for census in censuses:
        for kind, count in census["kinds"].items():
            kinds[kind] = kinds.get(kind, 0) + count
    errors = sum(1 for row in all_findings if row["kind"] == "error")
    advisories = sum(1 for row in all_findings if row["kind"] == "advisory")
    rc = 1 if (errors or (strict and advisories)) else 0

    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "root": root.as_posix(),
        "generated_at_utc": datetime.now(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"),
        "strict_advisories": strict,
        "summary": {
            "pages": len(pages),
            "pages_with_time": sum(1 for c in censuses if c["time_elements"]),
            "pages_with_datetime": sum(1 for c in censuses
                                       if c["datetime_attrs"]),
            "time_elements": sum(c["time_elements"] for c in censuses),
            "datetime_attrs": sum(c["datetime_attrs"] for c in censuses),
            "on_time": sum(c["on_time"] for c in censuses),
            "on_del": sum(c["on_del"] for c in censuses),
            "on_ins": sum(c["on_ins"] for c in censuses),
            "on_foreign": sum(c["on_foreign"] for c in censuses),
            "valid": sum(c["valid"] for c in censuses),
            "naive": sum(c["naive"] for c in censuses),
            "noncanonical": sum(c["noncanonical"] for c in censuses),
            "zulu": sum(c["zulu"] for c in censuses),
            "kinds": dict(sorted(kinds.items())),
            "unparsable": [c["page"] for c in censuses if c["unparsable"]],
            "errors": errors,
            "advisories": advisories,
            "by_code": dict(sorted(by_code.items())),
            "clean": rc == 0,
            "verdict": "FAIL" if errors else ("REVIEW" if advisories else "PASS"),
        },
        "findings": all_findings,
        "pages": censuses,
        "_rc": rc,
    }


def to_markdown(report: dict) -> str:
    s = report["summary"]
    lines = [
        "# HTML datetime / ISO-8601 lint",
        "",
        f"- schema: `{report['schema']}`",
        f"- root: `{report['root']}`",
        f"- generated: {report['generated_at_utc']}",
        f"- verdict: **{s['verdict']}** (rc {report['_rc']})",
        f"- pages scanned: {s['pages']} | `<time>` elements: "
        f"{s['time_elements']} (on {s['pages_with_time']} pages) | datetime "
        f"attributes: {s['datetime_attrs']} ({s['on_time']} `<time>`, "
        f"{s['on_del']} `<del>`, {s['on_ins']} `<ins>`, {s['on_foreign']} "
        f"foreign) | valid: {s['valid']} | naive local: {s['naive']} | "
        f"non-canonical: {s['noncanonical']} | Zulu: {s['zulu']}",
        f"- value kinds: `{json.dumps(s['kinds'], sort_keys=True)}`",
        f"- errors: {s['errors']} | advisories: {s['advisories']} | "
        f"by code: `{json.dumps(s['by_code'], sort_keys=True)}`",
        "",
        "| page | law | kind | line | tag | detail |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    if not report["findings"]:
        lines.append("| - | - | - | - | - | no findings |")
    for row in report["findings"]:
        detail = row["detail"].replace("|", "\\|")
        lines.append(
            f"| {row['page']} | {row['law']} | {row['kind']} | {row['line']} | "
            f"`<{row['tag']}>` | {detail} |"
        )
    lines += ["", "## Law index", ""]
    for code in sorted(LAWS):
        kind, blurb = LAWS[code]
        lines.append(f"- **{code}** ({kind}): {blurb}")
    if s["unparsable"]:
        lines += ["", "## Unparsable pages", ""] + [f"- {p}" for p in s["unparsable"]]
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Lint HTML datetime attributes against the ISO-8601 / "
                    "WHATWG datetime-string grammar (read-only).")
    ap.add_argument("--root", default="site", help="directory of HTML pages to audit")
    ap.add_argument("--md-out", default=None, help="write a Markdown report here")
    ap.add_argument("--json-out", default=None, help="write a JSON report here")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="count advisories toward the exit code")
    ap.add_argument("--quiet", action="store_true", help="suppress the summary line")
    args = ap.parse_args(argv)

    root = Path(args.root).expanduser()
    try:
        report = build_report(root, bool(args.strict_advisories))
    except (FileNotFoundError, NotADirectoryError) as exc:
        return fail_law(str(exc))

    payload = {k: v for k, v in report.items() if not k.startswith("_")}
    try:
        if args.md_out:
            Path(args.md_out).expanduser().write_text(to_markdown(report), encoding="utf-8")
        if args.json_out:
            Path(args.json_out).expanduser().write_text(
                json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=True) + "\n",
                encoding="utf-8")
    except OSError as exc:
        return fail_law(f"cannot write artefact: {exc}")

    if not args.quiet:
        s = report["summary"]
        print(f"time-iso-lint: pages={s['pages']} time_elements={s['time_elements']} "
              f"datetime_attrs={s['datetime_attrs']} valid={s['valid']} "
              f"naive={s['naive']} noncanonical={s['noncanonical']} "
              f"errors={s['errors']} advisories={s['advisories']} "
              f"by_code={json.dumps(s['by_code'], sort_keys=True)} rc={report['_rc']}")
    return report["_rc"]


if __name__ == "__main__":
    sys.exit(main())
