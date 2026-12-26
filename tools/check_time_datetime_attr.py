#!/usr/bin/env python3
"""W376 (mm4, 2026-12-26) — <time> datetime/text AGREEMENT linter.

`<time datetime="...">text</time>` publishes TWO dates: the machine-readable
attribute and the human-readable text. WHATWG (html.spec.whatwg.org/multipage/
text-level-semantics.html#the-time-element) says the attribute is "a
translation of the content of the element" — the two MUST denote the same
instant. Search Console rich-result extraction and every feed reader parse
ONLY the attribute (developer.mozilla.org/en-US/docs/Web/HTML/Reference/
Elements/time), so a value that is syntactically valid but CONTRADICTS the
visible text publishes a wrong date silently: no console error, no validator
error, a confident wrong timestamp in Google's index.

Sibling-delta (verified 2026-12-26): scripts/html_time_datetime_iso_cli.py
(W183) owns the SYNTAX axis — T1 invalid ABNF shape, T2 impossible instant
(2023-02-29), T3 missing datetime + non-datetime text, T4 empty, T5 inert
foreign attribute, T6 non-canonical punctuation, T7 naive local time,
T8 ins/del date prose. A value like 2026-12-25 inside
<time datetime="2024-07-01">2026-12-25</time> passes ALL of T1-T8: the
attribute is a perfect datetime string. Nothing in the 375-wave corpus
compares attribute to text. THIS tool owns exactly that axis and nothing
else; it SKIPS any datetime value W183 would report (unparseable/empty) so
the two linters never double-FAIL the same attribute.

Laws — FAIL (rc 1):
  V1 datetime_text_mismatch   text carries a date token comparable to the
                              datetime (full date, month-year, day-month or
                              bare year) and NO comparable token agrees at
                              their COMMON granularity — the machine date
                              contradicts the human date (Search Console
                              publishes the wrong one silently).
  V2 weekday_contradiction    text names a weekday (e.g. "Thursday,") while
                              the datetime's computed weekday differs — the
                              classic hand-edited provenance bug; date math
                              is exact, prose rots.

ADVISORY (rc-neutral):
  V3 empty_time_text          datetime present, element text empty/hidden —
                              AT and sighted users see NOTHING while the
                              machine reads a date (JS-filled slots are the
                              benign case, hence advisory not FAIL).
  A1 relative_time_words      text is relative ("yesterday", "3 days ago",
                              "last week") against a FIXED datetime — the
                              prose ages while the machine date freezes;
                              the pair disagrees on every future read.
  A2 epoch_placeholder        datetime's year is 1970 — the Unix-epoch
                              default leaking into a published date; passes
                              T1/T2, misleads every extractor.
  A3 timezone_claim_mismatch  text asserts UTC/GMT/Zulu while the datetime
                              carries a non-UTC offset, or the text claims
                              UTC and the datetime is offset-less (naive) —
                              the machine value lacks exactly the precision
                              the prose promises (W183 T7 flags naive in
                              general; this flags the CONTRADICTION pair).

Scope: comparison applies to <time> ONLY — HTML defines datetime on
time/del/ins, but del/ins carry the edit date while their text is the edited
CONTENT, so attribute/text agreement is meaningless there (W183 T8 owns
them). Hidden subtrees (hidden attr, aria-hidden=true, role=presentation/
none on self or ancestor) are exempt. Text inside script/style/template/
noscript never counts. Unparseable or missing datetimes are left to W183.

rc law: 0 clean (advisories allowed), 1 any FAIL, 2 bad invocation /
unreadable input. Deterministic: findings sorted (file, line, severity,
law).

Usage:
    check_time_datetime_attr.py PATH [PATH ...]
        [--format md|json] [--out FILE] [--quiet]
PATHs are files or directories (directories expand to *.html + *.htm).
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/check-time-datetime-attr/v1"

_TEXTLESS = {"script", "style", "noscript", "template", "title"}
_VOID = {"img", "br", "hr", "meta", "link", "input", "source", "wbr",
         "col", "base", "area", "track", "param", "embed", "keygen"}

_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5,
    "june": 6, "july": 7, "august": 8, "september": 9, "october": 10,
    "november": 11, "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8,
    "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}
_WEEKDAYS = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4,
    "saturday": 5, "sunday": 6,
    "mon": 0, "tue": 1, "tues": 1, "wed": 2, "thu": 3, "thur": 3,
    "thurs": 3, "fri": 4, "sat": 5, "sun": 6,
}
_MON = "|".join(sorted((re.escape(m) for m in _MONTHS), key=len,
                       reverse=True))
_WD = "|".join(sorted((re.escape(w) for w in _WEEKDAYS), key=len,
                      reverse=True))
_ORD = r"(?:st|nd|rd|th)?"

# datetime attribute shapes W376 can compare against visible text
_ATTR_DATE = re.compile(
    r"\A(?P<y>\d{4})-(?P<mo>\d{2})(?:-(?P<d>\d{2}))?"
    r"(?:[Tt ](?P<h>\d{2}):(?P<mi>\d{2})(?::(?P<s>\d{2}))?"
    r"(?P<off>[Zz]|[+-]\d{2}:\d{2})?)?\Z")
_ATTR_MONTH = re.compile(r"\A(?P<y>\d{4})-(?P<mo>\d{2})\Z")
_ATTR_YEAR = re.compile(r"\A(?P<y>\d{4})\Z")

# visible-text date tokens, tried most->least specific
_T_MDY = re.compile(rf"\b({_MON})\.? (\d{{1,2}}){_ORD},? (\d{{4}})\b",
                    re.I)
_T_DMY = re.compile(rf"\b(\d{{1,2}}){_ORD}(?: of)? ({_MON})\.?,? (\d{{4}})\b",
                    re.I)
_T_ISO = re.compile(r"\b(\d{4})[-/](\d{1,2})[-/](\d{1,2})\b")
_T_NUM = re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})\b")
_T_MY = re.compile(rf"\b({_MON})\.? (\d{{4}})\b|(\d{{4}}) ({_MON})\.?\b",
                   re.I)
_T_MD = re.compile(rf"\b({_MON})\.? (\d{{1,2}}){_ORD}(?![,\s]?\d)\b", re.I)
_T_YEAR = re.compile(r"\b(19|20)\d{2}\b")
_T_WEEKDAY = re.compile(rf"\b({_WD})\.?\b", re.I)
_T_ZONE = re.compile(r"\b(UTC|GMT|Zulu|UT)\b", re.I)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


_NUMW = (r"(?:one|two|three|four|five|six|seven|eight|nine|ten|twelve|"
         r"\d+)")
_T_RELATIVE = re.compile(
    rf"\b(today|yesterday|tomorrow|tonight|now|recently|"
    rf"(?:last|this|next|coming)\s+(?:week|month|year|monday|tuesday|"
    rf"wednesday|thursday|friday|saturday|sunday)|"
    rf"{_NUMW}\s+(?:days?|weeks?|months?|years?)\s+ago)\b", re.I)


def _hidden_attrs(attrs: dict) -> bool:
    if (attrs.get("aria-hidden") or "").strip().lower() == "true":
        return True
    if "hidden" in attrs:
        return True
    return (attrs.get("role") or "").strip().lower() in {"presentation",
                                                          "none"}


class _Tok:
    """One candidate date read from the visible text.

    kind: 'ymd' v=(y,mo,d) | 'ym' v=(y,mo) | 'md' v=(mo,d) | 'y' v=(y,)
    """

    __slots__ = ("kind", "v", "span", "raw")

    def __init__(self, kind, v, span, raw):
        self.kind = kind
        self.v = v
        self.span = span
        self.raw = raw


def _parse_attr(value: str | None) -> dict | None:
    """Machine datetime -> dict(y,mo,d,h,mi,off); absent fields are None.

    Returns None for anything W183 owns instead (empty, unparseable, bare
    time, week, duration): those values cannot be compared at a meaningful
    shared granularity, so W376 stays silent and W183 keeps sole ownership.
    """
    v = (value or "").strip()
    if not v:
        return None
    m = _ATTR_DATE.match(v)
    if m:
        y, mo = int(m["y"]), int(m["mo"])
        d = int(m["d"]) if m["d"] is not None else None
        if mo < 1 or mo > 12:
            return None
        if d is not None:
            try:
                _dt.date(y, mo, d)     # 2026-02-30 is W183 T2's report
            except ValueError:
                return None
        return {"y": y, "mo": mo, "d": d,
                "h": int(m["h"]) if m["h"] is not None else None,
                "mi": int(m["mi"]) if m["mi"] is not None else None,
                "off": (m["off"] or "").upper() or None}
    m = _ATTR_MONTH.match(v)             # valid month string YYYY-MM
    if m and 1 <= int(m["mo"]) <= 12:
        return {"y": int(m["y"]), "mo": int(m["mo"]), "d": None,
                "h": None, "mi": None, "off": None}
    m = _ATTR_YEAR.match(v)              # valid year string YYYY
    if m:
        return {"y": int(m["y"]), "mo": None, "d": None, "h": None,
                "mi": None, "off": None}
    return None


def _valid(y: int, mo: int | None, d: int | None) -> bool:
    """Calendar-plausibility of a text reading; nonsense is prose noise."""
    if mo is not None and not 1 <= mo <= 12:
        return False
    if d is None:
        return True
    try:
        _dt.date(y, mo or 1, d)
    except ValueError:
        return False
    return True


def _text_tokens(text: str) -> list[_Tok]:
    """All date-ish readings of the visible text, most specific first.

    Numeric a/b/YYYY is genuinely ambiguous (US month-day vs European
    day-month), so BOTH readings are emitted; V1 then only fires when
    neither reading can agree with the attribute.
    """
    toks: list[_Tok] = []
    consumed = text

    def take(rx, builder):
        nonlocal consumed
        for m in rx.finditer(consumed):
            for t in builder(m):
                if t:
                    toks.append(t)
        # blank out matched spans so a bare-year law never re-reads 2026
        # out of 'December 25, 2026'
        consumed = rx.sub(lambda m: " " * len(m.group(0)), consumed)

    def mdy(m):
        v = (int(m.group(3)), _MONTHS[m.group(1).lower()], int(m.group(2)))
        if not _valid(*v):
            return []
        return [_Tok("ymd", v, m.span(), m.group(0))]

    def dmy(m):
        v = (int(m.group(3)), _MONTHS[m.group(2).lower()], int(m.group(1)))
        if not _valid(*v):
            return []
        return [_Tok("ymd", v, m.span(), m.group(0))]

    def iso(m):
        v = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if not _valid(*v):
            return []
        return [_Tok("ymd", v, m.span(), m.group(0))]

    def num(m):
        a, b = int(m.group(1)), int(m.group(2))
        y = int(m.group(3))
        if y < 100:
            y += 2000 if y < 70 else 1900
        out = []
        for v in ((y, a, b), (y, b, a)):     # m.d.y and d.m.y
            if _valid(*v):
                out.append(_Tok("ymd", v, m.span(), m.group(0)))
        return out

    def my(m):
        if m.group(1):                        # "December 2026"
            return [_Tok("ym", (int(m.group(2)), _MONTHS[m.group(1).lower()]),
                         m.span(), m.group(0))]
        return [_Tok("ym", (int(m.group(3)), _MONTHS[m.group(4).lower()]),
                    m.span(), m.group(0))]    # "2026 December"

    def md(m):
        return [_Tok("md", (_MONTHS[m.group(1).lower()], int(m.group(2))),
                   m.span(), m.group(0))]

    def yr(m):
        return [_Tok("y", (int(m.group(0)),), m.span(), m.group(0))]

    take(_T_MDY, mdy)
    take(_T_DMY, dmy)
    take(_T_ISO, iso)
    take(_T_NUM, num)
    take(_T_MY, my)
    take(_T_MD, md)
    take(_T_YEAR, yr)
    return toks


def _agree(tok: _Tok, at: dict) -> bool:
    """True when token and attribute cannot be shown to disagree at their
    COMMON granularity (absent attribute fields widen, never narrow)."""
    if tok.kind == "ymd":
        if at["y"] != tok.v[0]:
            return False
        if at["mo"] is not None and at["mo"] != tok.v[1]:
            return False
        return not (at["d"] is not None and at["d"] != tok.v[2])
    if tok.kind == "ym":
        if at["y"] != tok.v[0]:
            return False
        return not (at["mo"] is not None and at["mo"] != tok.v[1])
    if tok.kind == "md":
        if at["mo"] is None or at["d"] is None:
            return True
        return at["mo"] == tok.v[0] and at["d"] == tok.v[1]
    if tok.kind == "y":
        return at["y"] == tok.v[0]
    return True


_GRAN_LABEL = {"ymd": "date", "ym": "month", "md": "day+month", "y": "year"}


def _attr_stamp(at: dict) -> str:
    s = f"{at['y']:04d}"
    if at["mo"] is not None:
        s += f"-{at['mo']:02d}"
    if at["d"] is not None:
        s += f"-{at['d']:02d}"
    if at["h"] is not None:
        s += f"T{at['h']:02d}:{at['mi'] or 0:02d}"
        if at["off"]:
            s += at["off"]
    return s


class _Frame(dict):
    """Open element: tag/line/attrs + children + document-order seq."""

    def __init__(self, tag, line, attrs):
        super().__init__(tag=tag, line=line, attrs=attrs, kids=[], seq=[])

    @property
    def tag(self):
        return self["tag"]

    @property
    def attrs(self):
        return self["attrs"]

    @property
    def line(self):
        return self["line"]

    @property
    def kids(self):
        return self["kids"]


class _Collector(HTMLParser):
    """Light element tree in DOCUMENT ORDER; time frames collected.

    ``seq`` interleaves text runs and child elements so ``_visible_text``
    preserves reading order for mixed content.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Frame("#doc", 1, {})
        self.stack: list[_Frame] = [self.root]
        self.times: list[_Frame] = []

    def _mk(self, tag, line, a) -> _Frame:
        f = _Frame(tag, line, a)
        self.stack[-1]["kids"].append(f)
        self.stack[-1]["seq"].append(("e", f))
        return f

    def handle_starttag(self, tag, attrs):
        a = {k: (v if v is not None else "") for k, v in attrs}
        f = self._mk(tag, self.getpos()[0], a)
        if tag in _VOID:
            return
        self.stack.append(f)
        if tag == "time":
            self.times.append(f)

    def handle_startendtag(self, tag, attrs):
        a = {k: (v if v is not None else "") for k, v in attrs}
        f = self._mk(tag, self.getpos()[0], a)
        if tag == "time":
            self.times.append(f)

    def handle_data(self, data):
        self.stack[-1]["seq"].append(("t", data))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return


class _Parents:
    def __init__(self, root: _Frame) -> None:
        self.p: dict[int, _Frame] = {}
        stack = [root]
        while stack:
            f = stack.pop()
            for k in f.kids:
                self.p[id(k)] = f
                stack.append(k)

    def of(self, fr: _Frame) -> _Frame | None:
        return self.p.get(id(fr))

    def ancestors(self, fr: _Frame):
        f = self.of(fr)
        while f is not None:
            yield f
            f = self.of(f)


def _hidden(fr: _Frame, par: _Parents) -> bool:
    if _hidden_attrs(fr.attrs):
        return True
    return any(_hidden_attrs(a.attrs) or a.tag in _TEXTLESS
               for a in par.ancestors(fr))


def _visible_text(fr: _Frame) -> str:
    parts: list[str] = []
    for kind, item in fr["seq"]:
        if kind == "t":
            parts.append(item)
        elif item.tag not in _TEXTLESS and not _hidden_attrs(item.attrs):
            parts.append(_visible_text(item))
    return "".join(parts)


def audit_html(rel: str, html: str) -> list[dict]:
    c = _Collector()
    try:
        c.feed(html)
        c.close()
    except Exception:                      # malformed markup: best-effort
        pass
    par = _Parents(c.root)
    rows: list[dict] = []

    def add(law, kind, line, detail, sev):
        rows.append({"law": law, "kind": kind, "severity": sev,
                     "file": rel, "line": line, "detail": detail})

    for t in c.times:
        if _hidden(t, par):
            continue
        line = t.line
        raw_attr = t.attrs.get("datetime")
        text = _norm(_visible_text(t))
        at = _parse_attr(raw_attr) if raw_attr is not None else None

        if not text and at is not None:
            add("V3", "empty_time_text", line,
                f'<time datetime="{_attr_stamp(at)}"> carries no visible '
                "text — the machine date publishes while readers (and AT "
                "with no CSS content) see nothing",
                "advisory")
            continue
        if at is None:
            continue                       # missing/unparseable -> W183's
        stamp = _attr_stamp(at)

        if at["y"] == 1970:
            add("A2", "epoch_placeholder", line,
                f"datetime resolves to {stamp} — the Unix-epoch default, "
                "valid ABNF so W183 T1/T2 pass, almost certainly a "
                "placeholder leaking a 1970 machine date into feeds",
                "advisory")

        rel_m = _T_RELATIVE.search(text)
        if rel_m and not _text_tokens(text):
            add("A1", "relative_time_words", line,
                f'text says "{_norm(rel_m.group(0))}" against fixed '
                f"datetime {stamp} — relative prose ages while the "
                "machine date freezes; the pair disagrees on every later "
                "read",
                "advisory")

        zone_m = _T_ZONE.search(text)
        if zone_m and at["h"] is not None:
            off = at["off"]
            if off not in (None, "Z", "+00:00"):
                add("A3", "timezone_claim_mismatch", line,
                    f'text asserts "{zone_m.group(1).upper()}" but '
                    f"datetime carries offset {off} — visible and machine "
                    "instants differ by the offset",
                    "advisory")
            elif off is None:
                add("A3", "timezone_claim_mismatch", line,
                    f'text asserts "{zone_m.group(1).upper()}" but '
                    f"datetime {stamp} is offset-less (local) — the "
                    "machine value lacks the precision the prose promises",
                    "advisory")

        toks = _text_tokens(text)
        comparable = [k for k in toks if k.kind in ("ymd", "ym", "md", "y")]
        if comparable and not any(_agree(k, at) for k in comparable):
            worst = comparable[0]
            add("V1", "datetime_text_mismatch", line,
                f'text "{worst.raw}" names a different '
                f"{_GRAN_LABEL[worst.kind]} than datetime {stamp} — "
                "search/feeds parse ONLY the attribute (MDN: "
                "machine-readable translation of the content), so a "
                "valid-but-contradicting value publishes the wrong date "
                "silently, invisible to W183's syntax-only laws",
                "fail")

        wd_m = _T_WEEKDAY.search(text)
        if wd_m and at["d"] is not None and at["mo"] is not None:
            want = _WEEKDAYS[wd_m.group(1).lower()]
            try:
                got = _dt.date(at["y"], at["mo"], at["d"]).weekday()
            except ValueError:
                got = None                 # impossible instant -> W183 T2
            if got is not None and got != want:
                wd = _dt.date(at["y"], at["mo"], at["d"]).strftime("%A")
                add("V2", "weekday_contradiction", line,
                    f"text names {wd_m.group(1).title()} but {stamp} is a "
                    f"{wd} — hand-edited provenance drift; the machine "
                    "date publishes while the named weekday reads wrong",
                    "fail")

    return rows


def _iter_files(paths: list[str]) -> list[Path]:
    out: list[Path] = []
    for p in paths:
        q = Path(p)
        if q.is_dir():
            out.extend(sorted(q.rglob("*.html")))
            out.extend(sorted(q.rglob("*.htm")))
        else:
            out.append(q)
    return sorted(set(out), key=str)


def run(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="check_time_datetime_attr.py",
        description="<time> datetime/text agreement linter (W376 mm4)")
    ap.add_argument("paths", nargs="+", metavar="PATH")
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--out", metavar="FILE")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    files = _iter_files(args.paths)
    if not files:
        sys.stderr.write("error: no .html/.htm inputs under the given "
                         "path(s)\n")
        return 2
    rows: list[dict] = []
    for f in files:
        try:
            html = f.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            sys.stderr.write(f"error: cannot read {f}: {e}\n")
            return 2
        rows.extend(audit_html(str(f), html))

    rows.sort(key=lambda r: (r["file"], r["line"],
                             0 if r["severity"] == "fail" else 1,
                             r["law"]))
    fails = [r for r in rows if r["severity"] == "fail"]
    advs = [r for r in rows if r["severity"] == "advisory"]

    if args.format == "json":
        body = json.dumps({"schema": SCHEMA, "files": len(files),
                           "fail_count": len(fails),
                           "advisory_count": len(advs),
                           "findings": rows}, indent=2) + "\n"
    else:
        lines = [f"# check_time_datetime_attr — {len(files)} file(s), "
                 f"{len(fails)} FAIL, {len(advs)} advisory", ""]
        for r in rows:
            mark = "FAIL" if r["severity"] == "fail" else "ADVISORY"
            lines.append(f"- **{r['law']}** `{r['kind']}` {mark} "
                         f"`{r['file']}:{r['line']}` — {r['detail']}")
        if not rows:
            lines.append("No findings: every <time> datetime parses and "
                         "agrees with its visible text at the common "
                         "granularity, with no weekday, epoch, "
                         "relative-prose or timezone contradictions.")
        body = "\n".join(lines) + "\n"

    if args.out:
        Path(args.out).write_text(body, encoding="utf-8")
    if not args.quiet or args.format == "json":
        sys.stdout.write(body)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(run())
