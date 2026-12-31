#!/usr/bin/env python3
"""check_vtt_syntax.py — WebVTT caption-file syntax auditor (stdlib only).

Audits ``.vtt`` documents for the conformance laws the WebVTT spec states
normatively, plus the subtitle-readability limits a caption pipeline drifts on.

Header / structure
  H1 header_missing          — file does not start with ``WEBVTT`` (after an
                               optional U+FEFF BOM).
  H2 header_text_arrow       — the header's optional text contains ``-->``
                               (spec: header text may not contain it).
  H3 header_not_separated    — header text glued to ``WEBVTT`` with no space or
                               tab (e.g. ``WEBVTTX`` is not a header).
  B1 block_after_cue         — a ``STYLE`` or ``REGION`` block appears after the
                               first cue; both must precede every cue.
  B2 style_unbalanced       — a ``STYLE`` block whose braces do not balance.
                               The spec forbids blank lines in a style sheet,
                               and a blank line is exactly what splits the
                               block during parsing, so an unbalanced brace
                               count is the observable signature.
  B3 arrow_in_style          — ``-->`` inside a ``STYLE`` block.
  B4 style_not_first_line    — a ``STYLE`` block whose first line is not exactly
                               ``STYLE``.
  (identifier reuse is NOT a law: the spec states identifiers do not have to
  be unique, so it is advisory A6.)

Cue timing
  T1 timing_malformed        — a cue timing line that is not
                               ``<timestamp> --> <timestamp> [settings]``,
                               a block with no timing line at all, or a block
                               with more than one identifier line.
                               An identifier line containing ``-->`` is
                               parsed as the timing line and lands in T1 too
                               (MDN: an identifier "cannot contain the string
                               ``-->``").
  T2 timestamp_invalid       — a timestamp whose components are out of range
                               (mm/ss 00-59, ttt 000-999) or malformed.
  T3 end_not_after_start     — end time <= start time.
  T4 start_not_monotonic     — a start time earlier than a previous cue's start
                               (spec: start must be >= all previous starts).
  T5 cue_empty_payload       — a cue with timings but no payload text.

Overlap / gaps
  O1 cue_overlap             — a cue starts before the previous cue ended.
  G1 gap_too_small           — the gap between consecutive cues is positive but
                               below ``--min-gap-ms`` (default 40 ms ≈ 2 frames
                               at 50 fps); a sub-gap causes visible flicker.

Line lengths (readability, not syntax)
  R1 line_too_long           — a payload line longer than ``--max-chars``
                               (default 42).
  R2 too_many_lines          — a cue with more than ``--max-lines`` payload
                               lines (default 2).

Advisories (never change the exit code):
  A1 cue_too_short           — duration below ``--min-duration-ms`` (default
                               1000 ms).
  A2 cue_too_long            — duration above ``--max-duration-ms`` (default
                               7000 ms).
  A3 reading_speed_high      — characters per second above ``--max-cps``
                               (default 17).
  A4 setting_unknown         — a cue setting outside vertical/line/position/
                               size/align/region.
  A5 setting_repeated        — a cue setting used more than once.
  A6 duplicate_identifier    — a cue identifier reused. Legal per spec
                               ("Identifiers do not have to be unique"), but
                               ``::cue(#id)`` CSS and ``cue.id`` lookups
                               resolve to the first match, so reuse silently
                               mis-targets.

Exit codes: 0 = clean, 2 = findings, 1 = usage/IO error.

CLI:
    --root PATH           directory scanned recursively for ``*.vtt``
    --file PATH           audit a single document (repeatable)
    --max-chars N         R1 line length limit (default 42)
    --max-lines N         R2 lines-per-cue limit (default 2)
    --min-gap-ms N        G1 minimum inter-cue gap (default 40)
    --min-duration-ms N   A1 threshold (default 1000)
    --max-duration-ms N   A2 threshold (default 7000)
    --max-cps N           A3 threshold (default 17)
    --json                print JSON payload
    --md                  print Markdown report
    --quiet               suppress stdout payload (exit code only)

Importable API: ``parse_vtt(text, fname)`` -> blocks; ``audit(paths, **kw)`` ->
payload. Stdlib only, read-only, no network, no writes, no git.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

SCHEMA = "l3-portfolio/vtt-syntax/v1"

SETTINGS = {"vertical", "line", "position", "size", "align", "region"}
_TS = re.compile(r"^(?:(?P<h>\d{2,}):)?(?P<m>\d{2}):(?P<s>\d{2})\."
                 r"(?P<ms>\d{3})$")
_TIMING = re.compile(
    r"^(?P<a>\S+)[ \t]+-->[ \t]+(?P<b>\S+)(?P<rest>[ \t].*)?$")


def _ts_ms(value: str) -> int | None:
    """Timestamp -> milliseconds, or None when malformed/out of range."""
    m = _TS.match(value)
    if not m:
        return None
    hours = int(m["h"]) if m["h"] else 0
    minutes, seconds, ms = int(m["m"]), int(m["s"]), int(m["ms"])
    if minutes > 59 or seconds > 59:
        return None
    return ((hours * 3600 + minutes * 60 + seconds) * 1000) + ms


def parse_vtt(text: str, fname: str) -> dict:
    """Split a VTT document into header and blocks.

    Returns ``{file, header, header_line, blocks}`` where each block is
    ``{kind, line, lines}`` with ``kind`` in cue / style / region / note /
    malformed. A block is delimited by blank lines, matching the spec's rule
    that a blank line terminates the current block.
    """
    if text.startswith("\ufeff"):
        text = text[1:]
    raw = text.split("\n")
    lines = [ln.rstrip("\r") for ln in raw]
    blocks: list[dict] = []
    cur: list[str] = []
    cur_line = 1
    for idx, line in enumerate(lines, start=1):
        if line.strip() == "":
            if cur:
                blocks.append({"lines": cur, "line": cur_line})
                cur = []
            continue
        if not cur:
            cur_line = idx
        cur.append(line)
    if cur:
        blocks.append({"lines": cur, "line": cur_line})

    header = None
    header_lines: list[str] = []
    header_line = 0
    out: list[dict] = []
    for block in blocks:
        first = block["lines"][0]
        if header is None and block["line"] == 1:
            header = first
            header_lines = list(block["lines"])
            header_line = 1
            continue
        if first == "STYLE" or first.startswith("STYLE "):
            kind = "style"
        elif first == "REGION" or first.startswith("REGION "):
            kind = "region"
        elif first == "NOTE" or first.startswith("NOTE ") \
                or first.startswith("NOTE\t"):
            kind = "note"
        else:
            timing_idx = None
            for i, ln in enumerate(block["lines"]):
                if "-->" in ln:
                    timing_idx = i
                    break
            kind = "cue" if timing_idx is not None else "malformed"
        out.append({"kind": kind, "line": block["line"],
                    "lines": block["lines"]})
    return {"file": fname, "header": header, "header_lines": header_lines,
            "header_line": header_line, "blocks": out}


def _audit_block_header(block: dict, findings: list, fname: str,
                        after_cue: bool) -> None:
    """STYLE / REGION placement and style-sheet body laws."""
    def add(line, kind, detail):
        findings.append({"file": fname, "line": line, "kind": kind,
                         "detail": detail})

    first = block["lines"][0]
    line = block["line"]
    if block["kind"] not in ("style", "region"):
        return
    if after_cue:
        add(line, "block_after_cue",
            f"{block['kind'].upper()} block appears after the first cue")
    if block["kind"] != "style":
        return
    if first != "STYLE":
        add(line, "style_not_first_line",
            f"style block first line is {first!r}, not 'STYLE'")
    body = block["lines"][1:]
    opened = sum(ln.count("{") for ln in body)
    closed = sum(ln.count("}") for ln in body)
    if opened != closed:
        add(line, "style_unbalanced",
            f"{opened} '{{' vs {closed} '}}' — a blank line inside the style "
            "sheet would split the block here")
    for i, ln in enumerate(body):
        if "-->" in ln:
            add(line + 1 + i, "arrow_in_style", "'-->' inside a STYLE block")


def _audit_cue(block: dict, fname: str, cfg: dict, findings: list,
               advisories: list, state: dict, seen_ids: dict) -> None:
    def add(bucket, line, kind, detail):
        bucket.append({"file": fname, "line": line, "kind": kind,
                       "detail": detail})

    lines = block["lines"]
    timing_idx = next(i for i, ln in enumerate(lines) if "-->" in ln)
    timing_line = block["line"] + timing_idx
    if timing_idx > 1:
        add(findings, block["line"], "timing_malformed",
            f"{timing_idx} lines precede the timing line; a cue carries at "
            "most one identifier line")
    if timing_idx == 1:
        ident = lines[0]
        if ident in seen_ids:
            add(advisories, block["line"], "duplicate_identifier",
                f"identifier {ident!r} already used at line "
                f"{seen_ids[ident]} (legal per spec; ::cue(#id) targets the "
                "first match)")
        else:
            seen_ids[ident] = block["line"]
    m = _TIMING.match(lines[timing_idx])
    if not m:
        add(findings, timing_line, "timing_malformed",
            f"{lines[timing_idx]!r} is not "
            "'<timestamp> --> <timestamp> [settings]'")
        return
    start = _ts_ms(m["a"])
    end = _ts_ms(m["b"])
    for raw, value in ((m["a"], start), (m["b"], end)):
        if value is None:
            add(findings, timing_line, "timestamp_invalid",
                f"{raw!r} is not a valid mm:ss.ttt / hh:mm:ss.ttt timestamp")
    if start is not None and end is not None:
        if end <= start:
            add(findings, timing_line, "end_not_after_start",
                f"end {m['b']} is not after start {m['a']}")
        if state["last_start"] is not None:
            prev_start, prev_end, prev_line = state["last_start"]
            if start < prev_start:
                add(findings, timing_line, "start_not_monotonic",
                    f"start {m['a']} precedes previous start "
                    f"{prev_start} ms (line {prev_line})")
            if start < prev_end:
                add(findings, timing_line, "cue_overlap",
                    f"starts at {m['a']} before previous cue ended "
                    f"({prev_end} ms, line {prev_line})")
            elif start - prev_end < cfg["min_gap_ms"]:
                add(findings, timing_line, "gap_too_small",
                    f"gap of {start - prev_end} ms is under "
                    f"{cfg['min_gap_ms']} ms")
        if end > start:
            duration = end - start
            if duration < cfg["min_duration_ms"]:
                add(advisories, timing_line, "cue_too_short",
                    f"duration {duration} ms under "
                    f"{cfg['min_duration_ms']} ms")
            elif duration > cfg["max_duration_ms"]:
                add(advisories, timing_line, "cue_too_long",
                    f"duration {duration} ms over "
                    f"{cfg['max_duration_ms']} ms")
        state["last_start"] = (start, end, timing_line)

    rest = (m["rest"] or "").strip()
    if rest:
        seen_settings: set[str] = set()
        for token in rest.split():
            name = token.split(":", 1)[0]
            if name not in SETTINGS:
                add(advisories, timing_line, "setting_unknown",
                    f"cue setting {name!r} is not one of {sorted(SETTINGS)}")
            elif name in seen_settings:
                add(advisories, timing_line, "setting_repeated",
                    f"cue setting {name!r} used more than once")
            seen_settings.add(name)

    payload = lines[timing_idx + 1:]
    if not payload:
        add(findings, timing_line, "cue_empty_payload",
            "cue has timings but no payload text")
        return
    if len(payload) > cfg["max_lines"]:
        add(findings, block["line"], "too_many_lines",
            f"{len(payload)} payload lines exceed the "
            f"{cfg['max_lines']}-line limit")
    for i, ln in enumerate(payload):
        if len(ln) > cfg["max_chars"]:
            add(findings, block["line"] + timing_idx + 1 + i, "line_too_long",
                f"{len(ln)} characters exceed the {cfg['max_chars']}-char "
                "limit")
    if start is not None and end is not None and end > start:
        chars = sum(len(ln) for ln in payload)
        cps = chars / ((end - start) / 1000.0)
        if cps > cfg["max_cps"]:
            add(advisories, timing_line, "reading_speed_high",
                f"{cps:.1f} chars/s over the {cfg['max_cps']} cps limit")


def audit(paths: list[str], max_chars: int = 42, max_lines: int = 2,
          min_gap_ms: int = 40, min_duration_ms: int = 1000,
          max_duration_ms: int = 7000, max_cps: float = 17.0) -> dict:
    cfg = {"max_chars": max_chars, "max_lines": max_lines,
           "min_gap_ms": min_gap_ms, "min_duration_ms": min_duration_ms,
           "max_duration_ms": max_duration_ms, "max_cps": max_cps}
    findings: list[dict] = []
    advisories: list[dict] = []
    docs: list[dict] = []

    for path in paths:
        fname = path
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as exc:
            findings.append({"file": fname, "line": 0, "kind": "read_error",
                             "detail": str(exc)})
            continue
        doc = parse_vtt(text, fname)
        docs.append(doc)

        header = doc["header"]
        if header is None or not header.startswith("WEBVTT"):
            findings.append({"file": fname, "line": 1, "kind": "header_missing",
                             "detail": "file does not begin with 'WEBVTT'"})
        else:
            for i, hl in enumerate(doc["header_lines"]):
                if "-->" in hl:
                    findings.append({"file": fname, "line": 1 + i,
                                     "kind": "header_text_arrow",
                                     "detail": f"header text {hl[:40]!r} "
                                               "contains '-->'"})
            tail = header[len("WEBVTT"):]
            if tail and tail[0] not in " \t":
                findings.append({"file": fname, "line": 1,
                                 "kind": "header_not_separated",
                                 "detail": f"header text {tail!r} is not "
                                           "separated by a space or tab"})

        seen_ids: dict[str, int] = {}
        after_cue = False
        state = {"last_start": None}
        cue_count = 0
        for block in doc["blocks"]:
            _audit_block_header(block, findings, fname, after_cue)
            if block["kind"] == "cue":
                after_cue = True
                cue_count += 1
                _audit_cue(block, fname, cfg, findings, advisories, state,
                           seen_ids)
            elif block["kind"] == "malformed":
                findings.append({
                    "file": fname, "line": block["line"],
                    "kind": "timing_malformed",
                    "detail": f"block {block['lines'][0][:40]!r} has no cue "
                              "timing line and is not a STYLE/REGION/NOTE "
                              "block"})
        doc["cue_count"] = cue_count

    key = lambda v: (v["file"], v["line"], v["kind"], v["detail"])
    findings.sort(key=key)
    advisories.sort(key=key)
    by_kind: dict[str, int] = {}
    for item in findings + advisories:
        by_kind[item["kind"]] = by_kind.get(item["kind"], 0) + 1
    return {
        "schema": SCHEMA,
        "config": cfg,
        "files": [{"file": d["file"],
                   "header": d["header"],
                   "blocks": len(d["blocks"]),
                   "cues": d.get("cue_count", 0)} for d in docs],
        "findings": findings,
        "advisories": advisories,
        "by_kind": dict(sorted(by_kind.items())),
        "counts": {
            "files": len(docs),
            "cues": sum(d.get("cue_count", 0) for d in docs),
            "findings": len(findings),
            "advisories": len(advisories),
        },
    }


def render_md(payload: dict) -> str:
    c = payload["counts"]
    cfg = payload["config"]
    out = [
        "# WebVTT syntax audit",
        "",
        f"- files: {c['files']} · cues: {c['cues']}",
        f"- limits: {cfg['max_chars']} chars/line · {cfg['max_lines']} lines · "
        f"gap >= {cfg['min_gap_ms']} ms · "
        f"duration {cfg['min_duration_ms']}-{cfg['max_duration_ms']} ms · "
        f"<= {cfg['max_cps']} cps",
        f"- findings: {c['findings']} · advisories: {c['advisories']}",
        "",
        "## Findings",
        "",
    ]
    for title, rows in (("Findings", payload["findings"]),
                        ("Advisories", payload["advisories"])):
        if title == "Advisories":
            out += ["", "## Advisories", ""]
        if rows:
            out += ["| file | line | kind | detail |", "|---|---|---|---|"]
            out += [f"| `{r['file']}` | {r['line']} | {r['kind']} | "
                    f"{r['detail']} |" for r in rows]
        else:
            out.append("_none_")
    out += ["", "## Files", "", "| file | cues | blocks | header |",
            "|---|---|---|---|"]
    out += [f"| `{f['file']}` | {f['cues']} | {f['blocks']} | "
            f"`{f['header']}` |" for f in payload["files"]]
    return "\n".join(out) + "\n"


def _collect(root: str) -> list[str]:
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            if name.lower().endswith(".vtt"):
                found.append(os.path.join(dirpath, name))
    return found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root")
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--max-chars", type=int, default=42)
    ap.add_argument("--max-lines", type=int, default=2)
    ap.add_argument("--min-gap-ms", type=int, default=40)
    ap.add_argument("--min-duration-ms", type=int, default=1000)
    ap.add_argument("--max-duration-ms", type=int, default=7000)
    ap.add_argument("--max-cps", type=float, default=17.0)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    paths = list(args.file)
    if args.root:
        if not os.path.isdir(args.root):
            print(f"error: root not a directory: {args.root}", file=sys.stderr)
            return 1
        paths += _collect(args.root)
    if not paths:
        print("error: pass --root and/or --file", file=sys.stderr)
        return 1
    for path in paths:
        if not os.path.isfile(path):
            print(f"error: not a file: {path}", file=sys.stderr)
            return 1
    payload = audit(paths, args.max_chars, args.max_lines, args.min_gap_ms,
                    args.min_duration_ms, args.max_duration_ms, args.max_cps)
    if not args.quiet:
        if args.json:
            print(json.dumps(payload, indent=2, sort_keys=True))
        if args.md or not args.json:
            print(render_md(payload), end="")
    return 2 if payload["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
