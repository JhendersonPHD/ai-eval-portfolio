#!/usr/bin/env python3
"""check_videoobject_iso_duration.py — W358 VideoObject JSON-LD manifest audit.

Validates JSON-LD manifest FILES (pure JSON: an object, an ``@graph``
container, or an array of nodes — NOT HTML pages) for strict ISO-8601
durations and usable thumbnail URLs on every ``VideoObject`` node.
Complements check_video_object_parity.py (W351, HTML-page audit): this
tool checks generated manifests before they ship.

Duration law (strict ISO-8601 grammar, not just a shape regex):
  D1  VideoObject without duration                    -> finding
  D2  duration not a string, or not a strict ISO-8601
      duration (components out of order, repeated,
      fractional on a non-final component, bare "P"/"PT",
      empty, second "T")                              -> finding
  D3  duration parses to zero (PT0S, P0D)             -> finding
  D4  duration seconds > --max-duration-hours        -> finding
  A1  duration uses Y or a date-section M — seconds are
      calendar-indeterminate; Google examples use
      PT..H..M..S only                                -> advisory

Thumbnail law (schema.org thumbnailUrl: Text or URL[];
Google video rich results require a fully-qualified
crawlable URL — schema.org/VideoObject,
developers.google.com/search/docs/appearance/structured-data/video):
  T1  VideoObject without thumbnailUrl (missing, empty
      string, empty array)                            -> finding
  T2  thumbnailUrl (or an array entry) not a non-empty
      string                                          -> finding
  T3  thumbnailUrl not absolute http(s)               -> finding
  A2  thumbnailUrl path lacks a raster extension
      (jpg jpeg png webp gif avif)                    -> advisory

Structural law:
  J1  file is valid JSON but contains zero VideoObject
      nodes (wrong shape / stale generator)           -> finding
  J2  file fails to parse as JSON                     -> finding
      (an OS-level read error instead exits 2)

Exit-code law: 0 clean, 1 findings, 2 read errors (read errors win).
Stdlib only. No clock. Deterministic sort by (file, path, law).
"""
import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/videoobject-iso-duration/v1"

_LAWS = ("D1", "D2", "D3", "D4", "T1", "T2", "T3", "J1", "J2")
_ADVS = ("A1", "A2")
_KINDS = {
    "D1": "video_missing_duration",
    "D2": "video_duration_not_iso8601",
    "D3": "video_duration_zero",
    "D4": "video_duration_over_limit",
    "A1": "video_duration_calendar_indeterminate",
    "T1": "video_missing_thumbnailUrl",
    "T2": "video_thumbnail_not_string",
    "T3": "video_thumbnail_not_absolute_http",
    "A2": "video_thumbnail_no_raster_ext",
    "J1": "manifest_has_no_videoobject",
    "J2": "manifest_json_parse_error",
}

_SEC = {"W": 604800, "D": 86400, "H": 3600, "M": 60, "S": 1}
_DATE_UNITS = "YWMD"
_TIME_UNITS = "HMS"
_RASTER = ("jpg", "jpeg", "png", "webp", "gif", "avif")
_COMP_RE = re.compile(r"(\d+(?:\.\d+)?)([A-Z])")


class DurationError(Exception):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def parse_iso_duration(text):
    """Strict ISO-8601 duration parser.

    Grammar ``P [date] [ 'T' time ]``: date is ``Y?W?M?D?`` in strictly
    descending order, time is ``H?M?S?`` likewise; each component is
    ``\\d+(\\.\\d+)?`` with a fraction allowed only on the final
    component of the whole duration, and at least one component is
    required. A date-section ``M`` is months, a time-section ``M`` is
    minutes.

    Returns ``(seconds, calendar_indeterminate)``. ``seconds`` is None
    when the duration is calendar-indeterminate (has Y or a date M).
    Raises DurationError with the concrete reason otherwise.
    """
    if not isinstance(text, str):
        raise DurationError("not a string")
    if not text.startswith("P"):
        raise DurationError("must start with 'P'")
    if "T" in text[1:]:
        cut = text.index("T", 1)
        date_part, time_part = text[1:cut], text[cut + 1:]
        if "T" in time_part:
            raise DurationError("second 'T' separator")
        if not time_part:
            raise DurationError("'T' with no time components")
    else:
        date_part, time_part = text[1:], ""
    if not date_part and not time_part:
        raise DurationError("no components")

    comps = []  # (section, unit, amount) in document order
    for section, part, allowed in (("date", date_part, _DATE_UNITS),
                                   ("time", time_part, _TIME_UNITS)):
        pos = 0
        prev_order = -1
        while pos < len(part):
            m = _COMP_RE.match(part, pos)
            if not m:
                raise DurationError("invalid %s segment %r"
                                    % (section, part[pos:]))
            amount, unit = m.group(1), m.group(2)
            if unit not in allowed:
                raise DurationError("unit '%s' not allowed in %s section"
                                    % (unit, section))
            order = allowed.index(unit)
            if order <= prev_order:
                raise DurationError(
                    "%s component '%s' out of order or repeated"
                    % (section, unit))
            prev_order = order
            comps.append((section, unit, amount))
            pos = m.end()

    for idx, (_, unit, amount) in enumerate(comps):
        if "." in amount and idx != len(comps) - 1:
            raise DurationError(
                "fractional component '%s%s' must be last" % (amount, unit))

    indeterminate = any(u == "Y" or (u == "M" and s == "date")
                        for s, u, _ in comps)
    if indeterminate:
        return None, True
    seconds = 0.0
    for _, unit, amount in comps:
        seconds += float(amount) * _SEC[unit]
    if seconds == int(seconds):
        seconds = int(seconds)
    return seconds, False


def _types(node):
    t = node.get("@type")
    if isinstance(t, str):
        return [t]
    if isinstance(t, list):
        return [x for x in t if isinstance(x, str)]
    return []


def _is_video_object(node):
    return "VideoObject" in _types(node)


def _iter_nodes(data):
    """Yield (path_label, node) for every dict node of the document."""
    if isinstance(data, list):
        for i, x in enumerate(data):
            if isinstance(x, dict):
                yield "[%d]" % i, x
    elif isinstance(data, dict):
        g = data.get("@graph")
        if isinstance(g, list):
            for i, x in enumerate(g):
                if isinstance(x, dict):
                    yield "@graph[%d]" % i, x
        else:
            yield "(root)", data


def _node_name(node):
    n = node.get("name")
    return repr(n) if isinstance(n, str) else "<unnamed>"


def _blank(v):
    return v is None or (isinstance(v, str) and not v.strip())


def _audit_video(node, path, max_seconds, counts, findings, advisories):
    def fire(law, detail):
        counts[law] += 1
        findings.append({"path": path, "law": law, "kind": _KINDS[law],
                         "detail": detail})

    def adv(law, detail):
        counts[law] += 1
        advisories.append({"path": path, "law": law, "kind": _KINDS[law],
                           "detail": detail})

    name = _node_name(node)
    dur = node.get("duration")
    if _blank(dur):
        fire("D1", "VideoObject %s has no duration" % name)
    else:
        try:
            seconds, indet = parse_iso_duration(dur)
            if indet:
                adv("A1", "duration %r uses a calendar component (Y or "
                    "date M) — seconds indeterminate" % (dur,))
            elif seconds == 0:
                fire("D3", "duration %r is zero" % (dur,))
            elif max_seconds is not None and seconds > max_seconds:
                fire("D4", "duration %r = %gs exceeds limit %gs"
                     % (dur, seconds, max_seconds))
        except DurationError as exc:
            fire("D2", "duration %r is not a strict ISO-8601 duration: %s"
                 % (dur, exc.reason))

    tu = node.get("thumbnailUrl")
    if _blank(tu) or (isinstance(tu, list) and not tu):
        fire("T1", "VideoObject %s has no thumbnailUrl" % name)
    else:
        entries = tu if isinstance(tu, list) else [tu]
        for e in entries:
            if not isinstance(e, str) or not e.strip():
                fire("T2", "thumbnailUrl entry %r is not a non-empty string"
                     % (e,))
                continue
            u = urlparse(e)
            if u.scheme.lower() not in ("http", "https") or not u.netloc:
                fire("T3", "thumbnailUrl %r is not an absolute http(s) URL"
                     % (e,))
                continue
            last = u.path.rsplit("/", 1)[-1]
            ext = last.rsplit(".", 1)[-1].lower() if "." in last else ""
            if ext not in _RASTER:
                adv("A2", "thumbnailUrl %r has no raster extension (%s)"
                    % (e, ext or "none"))


def _zero_counts():
    counts = {"videoobjects_total": 0}
    counts.update({k: 0 for k in _LAWS + _ADVS})
    return counts


def audit_json(name, text, max_seconds=None):
    """Audit one JSON-LD manifest document; returns the per-file record."""
    findings = []
    advisories = []
    counts = _zero_counts()
    try:
        data = json.loads(text)
    except ValueError as exc:
        counts["J2"] += 1
        findings.append({"path": "(document)", "law": "J2",
                         "kind": _KINDS["J2"],
                         "detail": "manifest failed to parse as JSON: %s"
                                   % exc})
        return {"file": name, "videoobjects": 0, "counts": counts,
                "findings": findings, "advisories": advisories}

    nvo = 0
    for path, node in _iter_nodes(data):
        if not _is_video_object(node):
            continue
        nvo += 1
        counts["videoobjects_total"] += 1
        _audit_video(node, path, max_seconds, counts, findings, advisories)
    if nvo == 0:
        counts["J1"] += 1
        findings.append({"path": "(document)", "law": "J1",
                         "kind": _KINDS["J1"],
                         "detail": "manifest contains no VideoObject nodes"})

    findings.sort(key=lambda x: (x["path"], x["law"]))
    advisories.sort(key=lambda x: (x["path"], x["law"]))
    return {"file": name, "videoobjects": nvo, "counts": counts,
            "findings": findings, "advisories": advisories}


def audit_paths(paths, max_seconds=None):
    files = []
    for pth in paths:
        try:
            text = Path(pth).read_text(encoding="utf-8")
        except OSError as exc:
            files.append({"file": pth, "read_error": str(exc),
                          "videoobjects": 0, "counts": _zero_counts(),
                          "findings": [], "advisories": []})
            continue
        files.append(audit_json(pth, text, max_seconds))

    all_findings = []
    all_advisories = []
    for f in files:
        for x in f["findings"]:
            all_findings.append(dict(x, file=f["file"]))
        for x in f["advisories"]:
            all_advisories.append(dict(x, file=f["file"]))
    all_findings.sort(key=lambda x: (x["file"], x["path"], x["law"]))
    all_advisories.sort(key=lambda x: (x["file"], x["path"], x["law"]))

    return {"schema": SCHEMA, "files_scanned": len(files),
            "videoobjects_total":
                sum(f["counts"]["videoobjects_total"] for f in files),
            "by_law": {k: sum(f["counts"][k] for f in files) for k in _LAWS},
            "advisories": {k: sum(f["counts"][k] for f in files)
                           for k in _ADVS},
            "read_errors": sum(1 for f in files if "read_error" in f),
            "findings": all_findings, "advisories_list": all_advisories,
            "files": files}


def render_md(res):
    L = ["# videoobject-iso-duration audit", ""]
    L.append("schema: %s" % SCHEMA)
    L.append("")
    L.append("files_scanned: %d" % res["files_scanned"])
    L.append("videoobjects_total: %d" % res["videoobjects_total"])
    for k in _LAWS:
        L.append("%s %s: %d" % (k, _KINDS[k], res["by_law"][k]))
    for k in _ADVS:
        L.append("%s %s (advisory): %d" % (k, _KINDS[k],
                                           res["advisories"][k]))
    L.append("")
    for f in res["files"]:
        L.append("## %s" % f["file"])
        L.append("")
        if "read_error" in f:
            L.append("read error: %s" % f["read_error"])
            L.append("")
            continue
        L.append("videoobjects: %d | findings: %d | advisories: %d"
                 % (f["counts"]["videoobjects_total"], len(f["findings"]),
                    len(f["advisories"])))
        L.append("")
        if f["findings"]:
            L.append("### Findings")
            for x in f["findings"]:
                L.append("- %s: [%s] %s — %s"
                         % (x["path"], x["law"], x["kind"], x["detail"]))
            L.append("")
        if f["advisories"]:
            L.append("### Advisories")
            for x in f["advisories"]:
                L.append("- %s: [%s] %s — %s"
                         % (x["path"], x["law"], x["kind"], x["detail"]))
            L.append("")
    return "\n".join(L)


_SELFCHECK_ACCEPT = [
    # (text, seconds, calendar_indeterminate) — hand-computed
    ("PT30S", 30, False),
    ("PT1M30S", 90, False),
    ("PT2H", 7200, False),
    ("PT2H15M30S", 8130, False),
    ("P1D", 86400, False),
    ("P1DT2H", 93600, False),
    ("P2W", 1209600, False),
    ("PT1.5S", 1.5, False),
    ("PT0.75S", 0.75, False),
    ("P0D", 0, False),
    ("PT0S", 0, False),
    ("PT1M", 60, False),          # time-section M = minutes
    ("P1Y", None, True),          # calendar-indeterminate
    ("P1M", None, True),          # date-section M = months
    ("P1Y2M3D", None, True),
    ("P1MT5S", None, True),       # month + time still indeterminate
]
_SELFCHECK_REJECT = [
    "P", "PT", "120", "PT120", "P1DT", "PT1X", "PT1H30", "P1D2Y",
    "P2W1W", "PT1.5M30S", "PT2M2M", "P1YT2T", "-PT5S", "PT5S1M",
    "PT0D", "pT5S", "", " PT5S", "PT5S ", "P2M1D3H",
]


def _selfcheck():
    bad = 0
    for text, want, want_indet in _SELFCHECK_ACCEPT:
        try:
            got, indet = parse_iso_duration(text)
        except DurationError as exc:
            print("SELFCHECK FAIL %r: unexpected reject (%s)"
                  % (text, exc.reason))
            bad += 1
            continue
        if (got, indet) != (want, want_indet):
            print("SELFCHECK FAIL %r: got (%r,%r) want (%r,%r)"
                  % (text, got, indet, want, want_indet))
            bad += 1
    for text in _SELFCHECK_REJECT:
        try:
            parse_iso_duration(text)
        except DurationError:
            continue
        print("SELFCHECK FAIL %r: should reject" % text)
        bad += 1
    if bad:
        print("SELFCHECK: %d failures" % bad)
        return 1
    print("SELFCHECK: ok (%d accept, %d reject fixtures)"
          % (len(_SELFCHECK_ACCEPT), len(_SELFCHECK_REJECT)))
    return 0


def main(argv):
    ap = argparse.ArgumentParser(
        prog="check_videoobject_iso_duration.py",
        description="VideoObject JSON-LD manifest ISO-8601 duration and "
                    "thumbnail audit (W358).")
    ap.add_argument("paths", nargs="*", help="JSON-LD manifest files")
    ap.add_argument("--max-duration-hours", type=float, default=None,
                    help="finding D4 when a duration exceeds this many hours")
    ap.add_argument("--selfcheck", action="store_true",
                    help="run the duration parser against built-in "
                         "hand-computed fixtures and exit 0 on agreement")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if args.selfcheck:
        return _selfcheck()
    if not args.paths:
        ap.error("at least one manifest path is required (or --selfcheck)")

    max_seconds = args.max_duration_hours * 3600 \
        if args.max_duration_hours is not None else None
    res = audit_paths(args.paths, max_seconds)
    if args.json:
        print(json.dumps(res, indent=2, sort_keys=True))
    elif args.md:
        print(render_md(res))
    elif not args.quiet:
        for f in res["files"]:
            for x in f["findings"]:
                print("%s %s: [%s] %s"
                      % (f["file"], x["path"], x["law"], x["detail"]))
        if res["read_errors"]:
            for f in res["files"]:
                if "read_error" in f:
                    print("%s: read error: %s" % (f["file"],
                                                  f["read_error"]))
        if not res["findings"] and not res["read_errors"]:
            print("OK: %d videoobjects in %d manifest(s), 0 findings"
                  % (res["videoobjects_total"], res["files_scanned"]))
    if res["read_errors"]:
        return 2
    return 1 if res["findings"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
