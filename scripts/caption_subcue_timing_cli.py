#!/usr/bin/env python3
"""caption_subcue_timing_cli.py — caption SUB-CUE timing auditor (VTT + JSON -> MD/JSON).

Schema: ``l3-portfolio/caption-subcue-timing/v1``

Read-only, stdlib only, OFFLINE (no network, no clock, no mtime, no RNG),
byte-deterministic (findings sorted by (file, cue, line, law); JSON via
``json.dumps(sort_keys=True)``). Refuses the protected trees
(``/home/jonathon/ZWork``, ``/home/jonathon/Probate``) at rc 3 BEFORE any read.

QUESTION IT ANSWERS
  Underneath a caption cue there is a SECOND timeline: the WebVTT timestamp
  tags inside a cue payload, or the ``words[]`` array of a JSON caption
  export. Every cue-level linter in this repo passes
  ``runs/caption-sync/caption-sync-v1/word-timeline.json`` — its own note says
  so — because none of them opens the sub-cue layer. This CLI measures it:
  negative gaps between highlights, highlights outside their cue, zero-length
  highlights, dead air while text is on screen, and the reading speed the
  viewer actually faces (characters per second over the UNION of the
  highlighted windows, not averaged over the whole cue window).

WHY THIS AXIS — incumbency census (docstrings read 2026-12-29; no sibling
axis is re-judged here):
  ``scripts/caption_cue_overlap_cli.py`` (W322) owns CUE-level OVL/INV on
    .vtt. It never reads payload tags, so a cue whose internal highlights
    overlap, or run past its own end, is CLEAN to it.
  ``scripts/explainer_vtt_bounds_cli.py`` (W508) owns cue bounds B1-B3, cue
    reading speed R1, line overflow R2, flash R4, stacked-payload X1, gap
    dropout G1, head gap H1. R1 is the AVERAGE rate over the whole cue: a cue
    displayed 3.0 s whose words are crammed into 0.9 s reads 10 CPS to W508
    and passes, while the viewer faces 33 CPS. S5 is that burst rate.
  ``scripts/check_chapter_cue_sheet.py`` (W183) owns the JSON interval algebra
    (G1/O1/M1/N1/D1/X1) over CHAPTER ``start_s``/``end_s`` and fail-closes as
    X1 without ``clip_duration_s``. It reads no ``words`` array.
  ``scripts/video_caption_sync_cli.py`` joins cue bounds to a manifest
    duration; ``scripts/port_caption_wrap_cli.py`` (W469) owns .srt wrap.
  No sibling parses a WebVTT timestamp tag into an interval, and none reads a
  JSON ``words[]`` timeline at all.

DELIBERATE NON-COLLISION
  Cue-window negative gaps and overlaps are NOT graded here (W322 on .vtt,
  W183 on JSON chapters own them). The average-rate cap is NOT graded here
  (W508 R1 owns it). Cue-vs-manifest bounds are NOT graded here.

GROUNDING (live 2026-12-29)
  WebVTT timestamp tag rule, quoted: "The timestamp must be greater that the
  cue's start timestamp, greater than any previous timestamp in the cue
  payload, and less than the cue's end timestamp."
    https://developer.mozilla.org/en-US/docs/Web/API/WebVTT_API/Web_Video_Text_Tracks_Format
  Same page: a cue payload may not contain a raw ``&`` or ``<`` (character
  references ``&amp;``/``&lt;``/``&nbsp;`` are the legal form), so S6
  normalizes references before comparing word text with payload text.
  Reading speed cap: Netflix English (USA) Timed Text Style Guide I.14 —
  "Adult programs: Up to 20 characters per second; Children's programs: Up to
  17 characters per second"; I.3 treats a pause of 2 seconds or more as
  significant enough to mark with an ellipsis.
    https://partnerhelp.netflixstudios.com/hc/en-us/articles/217350977-English-USA-Timed-Text-Style-Guide
  20 CPS is therefore a published delivery convention, NOT a WCAG requirement
  (WCAG 1.2.2 demands captions exist, never how fast they run).

LAWS (ERRORs move rc; ADVISORYs move rc only with --strict)
  S1 word_negative_gap   (ERROR)    in one cue, a highlight starts before the
       previous highlight ends: gap_s = start - prev_end < 0, overlap_s
       carried. subtype=nested when it also starts before the previous start.
  S2 word_outside_cue    (ERROR)    a highlight lies outside its cue window:
       over_start_s / over_end_s carry the positive excursion on each side.
  S3 word_nonpositive    (ERROR)    word_end - word_start <= 0 (zero-length or
       inverted); on VTT also a tag that repeats or precedes its predecessor,
       which the spec forbids (strictly increasing).
  S4 cue_dead_air        (ADVISORY) the cue is on screen with no highlight
       active: the longest silent run inside the sub-cue span, silent_s,
       fired above --max-silent-s (1.0 s, half the Netflix I.3 pause line).
  S5 burst_cps_over      (ERROR)    chars over the UNION of highlight windows
       > --max-burst-cps (20.0 adult; pass 17.0 for children). avg_cps over
       the cue window is carried beside it so the gap between the two rates is
       visible; the average is W508's axis, never re-graded here.
  S6 payload_mismatch    (ERROR)    the highlights do not reconstruct the cue
       payload: normalized join(word texts) != normalized cue text, or the
       word count differs from the payload word count by more than
       --max-word-skew. The text was edited and the timing was not.
  S7 malformed_sub_timing(ERROR)    fail-closed: a word that is not an object,
       a word with no usable timing, or a cue carrying words with no
       resolvable cue window. Never a silent skip.
  S8 unit_suspect_ms     (ADVISORY) every cue time is integral and the last
       end exceeds --ms-suspect-s (10800 s): milliseconds exported as seconds.

TRACK SHAPE
  .vtt   cue windows + inline ``<hh:mm:ss.mmm -->`` / ``<mm:ss.mmm>`` tags.
         Each tag's window runs to the next tag, the last to the cue end.
  .json  ``{"cues"|"captions"|"segments"|"subtitles"|"transcript": [...]}`` or a
         top-level list of cue objects. Cue window: start_s|start|begin|
         start_seconds|from plus end_s|end|to|end_seconds|until, or start plus
         dur_s|duration_s|duration|len_s|length. Text key: text|content|
         caption|payload|line|t. Word list key: words|word_timings|tokens|
         ktimes. A JSON file with no cue object carrying BOTH a resolvable
         window and a word list is OUT OF SCOPE: counted in files_skipped,
         never a finding.

MEASURED LIMITS (stated, not hidden)
  * S5/S6 apply to cues that carry a sub-cue timeline. A track with no tags and
    no ``words`` array produces nothing: a clean run does not certify it.
  * On VTT, S6 is skipped (a legal payload may carry text before the first
    tag, so tag text is not the payload); burst chars are counted from the
    active segments only, never from text preceding the first tag.
  * ``region``/``ruby`` tags are stripped for counting, not timed.
  * Cue ``line`` is the timing-line number for VTT and 0 for JSON (a JSON
    document has no per-cue line without a parser change).

rc 0 clean / 1 findings (errors; with --strict, advisories too) / 2 input
error / 3 protected path refused.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/caption-subcue-timing/v1"
VERSION = "1.0.0"
PROTECTED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")

SEVERITY = {
    "S1": "error", "S2": "error", "S3": "error", "S5": "error",
    "S6": "error", "S7": "error", "S4": "advisory", "S8": "advisory",
}
NAMES = {
    "S1": "word_negative_gap", "S2": "word_outside_cue",
    "S3": "word_nonpositive", "S4": "cue_dead_air",
    "S5": "burst_cps_over", "S6": "payload_mismatch",
    "S7": "malformed_sub_timing", "S8": "unit_suspect_ms",
}
LAW_ORDER = ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"]

_TS_RE = re.compile(r"^(?:(\d{1,3}):)?(\d{1,2}):(\d{1,2})(?:[.,](\d{1,3}))?$")
_TAG_RE = re.compile(
    r"<\s*((?:\d{1,3}:)?\d{1,2}:\d{1,2}(?:[.,]\d{1,3})?)(?:\s*-{1,2}\s*)?>")
_ANY_TAG_RE = re.compile(r"<[^>]*>")
_TIMING_SPLIT_RE = re.compile(r"^(.*?)\s*-->\s*(.*)$")
_BLOCK_START_RE = re.compile(r"^(?:NOTE|STYLE|REGION)(?:\s|$)")


def _is_timing_line(s):
    """(start_s, end_s) only for a real cue timing line. A WebVTT PAYLOAD line
    may legally hold ``-->`` inside a timestamp tag (``<00:01.200 -->word``), so
    the split alone is not enough: the left side must be a bare timestamp and
    the right side must begin with one. None when it is not a timing line."""
    m = _TIMING_SPLIT_RE.match(s.strip())
    if m is None:
        return None
    left = m.group(1).strip()
    right = (m.group(2).split() or [""])[0]
    if "<" in left or ">" in left:
        return None
    a, b = parse_ts(left), parse_ts(right)
    return (a, b) if a is not None and b is not None else None

_ENTITIES = {
    "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"',
    "&apos;": "'", "&#39;": "'", "&nbsp;": " ",
}

CUE_START_KEYS = ("start_s", "start", "begin", "start_seconds", "from")
CUE_END_KEYS = ("end_s", "end", "to", "end_seconds", "until")
CUE_DUR_KEYS = ("dur_s", "duration_s", "duration", "len_s", "length")
CUE_TEXT_KEYS = ("text", "content", "caption", "payload", "line", "t")
WORD_LIST_KEYS = ("words", "word_timings", "tokens", "ktimes")
TRACK_LIST_KEYS = ("cues", "captions", "segments", "subtitles", "transcript")

_RAW_TAG_RE = re.compile(r"<\s*([^>]*?)\s*>")
_TIMING_BODY_RE = re.compile(
    r"^(?:\d{1,3}:)?\d{1,2}:\d{1,2}(?:[.,]\d{1,3})?\s*-{0,2}$")
_STYLE_TAGS = {"v", "c", "lang", "ruby", "rt", "rtc", "rc", "vc", "cu", "k"}


def stray_tags(payload_lines):
    """Markup inside a cue payload that is neither a legal style tag nor a
    parseable timestamp tag. A payload tag full of digits and colons that will
    not parse as a time is a broken timestamp, not styling: reporting it is the
    fail-closed choice, silently dropping it would certify nothing."""
    out = []
    for raw in payload_lines:
        for m in _RAW_TAG_RE.finditer(raw):
            body = m.group(1)
            if _TIMING_BODY_RE.match(body):
                continue
            first = re.split(r"[\s/]", body.strip(), maxsplit=1)[0].strip()
            if first in _STYLE_TAGS:
                continue
            if ":" in body and any(ch.isdigit() for ch in body):
                out.append(m.group(0))
    return out


# ---------------------------------------------------------------- numbers
def parse_ts(raw):
    """Seconds from ``hh:mm:ss.mmm`` / ``mm:ss.mmm`` / ``mm:ss`` or a plain
    number; None when unparseable. Booleans are never times."""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        v = float(raw)
        return v if v == v and v not in (float("inf"), float("-inf")) else None
    if not isinstance(raw, str):
        return None
    m = _TS_RE.match(raw.strip())
    if m is None:
        try:
            v = float(raw.strip())
        except ValueError:
            return None
        return v if v == v else None
    return (int(m.group(1) or 0) * 3600.0 + int(m.group(2)) * 60.0
            + int(m.group(3)) + float("0." + (m.group(4) or "0")))


def _protected(path):
    p = str(Path(path).resolve()) if Path(path).is_absolute() else str(path)
    return any(p == pre or p.startswith(pre + "/") for pre in PROTECTED_PREFIXES)


def norm_text(s):
    """Comparable form: tags stripped, character references decoded, NBSP and
    whitespace runs collapsed, ends trimmed."""
    if s is None:
        return ""
    out = _ANY_TAG_RE.sub(" ", str(s)) if "<" in str(s) else str(s)
    for k, v in _ENTITIES.items():
        out = out.replace(k, v)
    out = out.replace("\u00a0", " ").replace("\u2026", "...")
    return re.sub(r"\s+", " ", out).strip()


def payload_chars(lines):
    return len(norm_text(" ".join(str(x) for x in lines)))


def fmt(v):
    if not isinstance(v, float):
        return str(v)
    return f"{v:.3f}".rstrip("0").rstrip(".")


def _q(s, n=48):
    s = str("" if s is None else s)
    return s if len(s) <= n else s[:n - 1] + "\u2026"


def _f(file, cue, law, line, detail, **metrics):
    return {"file": file, "cue": cue, "law": law, "name": NAMES[law],
            "severity": SEVERITY[law], "line": line, "detail": detail,
            "metrics": {k: v for k, v in metrics.items() if v is not None}}


# ---------------------------------------------------------------- vtt read
def read_vtt(text):
    """(header_ok, cues) in file order. cue keys: index, start_s, end_s,
    line, bad_window, tags, payload_lines. tag keys: start_s, raw, line."""
    lines = (text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
             .split("\n"))
    n = len(lines)
    i = 0
    while i < n and not lines[i].strip():
        i += 1
    header_ok = i < n and lines[i].strip().upper().startswith("WEBVTT")
    i += 1 if i < n else 0
    cues = []
    while i < n:
        stripped = lines[i].strip()
        if not stripped:
            i += 1
            continue
        if _BLOCK_START_RE.match(stripped):
            i += 1
            while i < n and lines[i].strip():
                i += 1
            continue
        wb = _is_timing_line(stripped)
        if wb is None and i + 1 < n and _is_timing_line(lines[i + 1]):
            i += 1
            stripped = lines[i].strip()
            wb = _is_timing_line(stripped)
        if wb is None:
            i += 1
            continue
        line_no = i + 1
        start_s, end_s = wb
        i += 1
        payload = []
        while i < n and lines[i].strip():
            if _is_timing_line(lines[i]):
                break
            payload.append(lines[i].rstrip())
            i += 1
        tags = []
        for off, raw in enumerate(payload):
            for tm in _TAG_RE.finditer(raw):
                tags.append({"start_s": parse_ts(tm.group(1)),
                             "raw": tm.group(0), "line": line_no + 1 + off})
        cues.append({"index": len(cues), "start_s": start_s, "end_s": end_s,
                     "line": line_no, "bad_window": False, "tags": tags,
                     "payload_lines": payload})
    return header_ok, cues


def tag_windows(cue):
    """Highlight items derived from a cue's timestamp tags. Each tag owns the
    text up to the next tag (last one to the end of the payload); a tag at or
    before the cue start, or at/after the cue end, is left for S2/S3 to
    report, so its window is clamped only for the CHARS it contributes."""
    joined = " ".join(cue["payload_lines"])
    cuts = [m.start() for m in _TAG_RE.finditer(joined)]
    items = []
    for k, tag in enumerate(cue["tags"]):
        lo = cuts[k] if k < len(cuts) else -1
        nxt = cuts[k + 1] if k + 1 < len(cuts) else len(joined)
        active = ""
        if lo >= 0:
            gt = joined.find(">", lo)
            if gt >= 0:
                active = norm_text(joined[gt + 1:nxt])
        items.append({"start_s": tag["start_s"], "end_s": None,
                      "label": tag["raw"], "line": tag["line"],
                      "active": active})
    for k, w in enumerate(items):
        nxt = items[k + 1]["start_s"] if k + 1 < len(items) else cue["end_s"]
        w["end_s"] = nxt
    return items


# --------------------------------------------------------------- json read
def _num(node, keys):
    for k in keys:
        if k in node:
            v = parse_ts(node[k])
            if v is not None:
                return v
    return None


def window_of(node):
    start = _num(node, CUE_START_KEYS)
    end = _num(node, CUE_END_KEYS)
    if end is None:
        dur = _num(node, CUE_DUR_KEYS)
        if dur is not None and start is not None:
            end = start + dur
    return start, end


def node_text(node):
    for k in CUE_TEXT_KEYS:
        if k in node and isinstance(node[k], (str, list)):
            v = node[k]
            return " ".join(str(x) for x in v) if isinstance(v, list) else v
    return None


def words_of(node):
    for k in WORD_LIST_KEYS:
        v = node.get(k)
        if isinstance(v, list):
            return k, v
    return None, None


def extract_tracks(doc):
    """Cue object list, or None when the document is not a caption track."""
    if isinstance(doc, list):
        return [x for x in doc if isinstance(x, dict)]
    if not isinstance(doc, dict):
        return None
    for k in TRACK_LIST_KEYS:
        v = doc.get(k)
        if isinstance(v, list) and v:
            objs = [x for x in v if isinstance(x, dict)]
            if objs:
                return objs
    return None


# ------------------------------------------------------------------ grading
def grade_windows(items, cue, cfg, findings, file, kind):
    """S1/S2/S3/S4/S5/S6 over one cue's ordered highlight windows. Findings are
    bucketed and appended in law order so a report reads S1, S2, S3 per cue
    regardless of which window tripped first. For ``tag`` windows the ordering
    law is W3C's: each timestamp must exceed every previous timestamp in the
    cue, so S1 compares STARTS (tiled segments touch by construction, so a
    gap against the previous END could never fire). For ``word`` windows the
    timing units are real intervals and the gap is measured to the end."""
    idx = cue["index"]
    usable = [w for w in items
              if w.get("start_s") is not None and w.get("end_s") is not None]
    if not usable:
        return
    cs, ce, tol = cue["start_s"], cue["end_s"], cfg.tolerance_s
    hits = {"S1": [], "S2": [], "S3": []}
    prev = None
    for w in usable:
        over_start = over_end = 0.0
        if cs is not None:
            over_start = max(0.0, min(w["end_s"], cs) - w["start_s"])
        if ce is not None:
            over_end = max(0.0, w["end_s"] - max(w["start_s"], ce))
        if over_start > tol or over_end > tol:
            sides = []
            if over_start > tol:
                sides.append(f"{fmt(over_start)}s of its window lies before "
                             f"the cue starts ({fmt(cs)}s)")
            if over_end > tol:
                sides.append(f"{fmt(over_end)}s past the cue end "
                             f"({fmt(ce)}s)")
            hits["S2"].append(_f(file, idx, "S2", w["line"],
                f"{kind} '{_q(w['label'], 24)}' runs outside its cue: "
                + " and ".join(sides),
                over_start_s=round(over_start, 6) if over_start > tol
                else None,
                over_end_s=round(over_end, 6) if over_end > tol else None,
                label=_q(w["label"], 24)))
        dur = w["end_s"] - w["start_s"]
        if dur <= tol:
            hits["S3"].append(_f(file, idx, "S3", w["line"],
                f"{kind} '{_q(w['label'], 24)}' window is "
                f"{'zero-length' if abs(dur) <= 1e-9 else 'inverted'}: "
                f"{fmt(w['start_s'])} -> {fmt(w['end_s'])} = {fmt(dur)}s",
                duration_s=round(dur, 6), label=_q(w["label"], 24)))
        if prev is not None:
            ref = prev["start_s"] if kind == "tag" else prev["end_s"]
            gap = w["start_s"] - ref
            if gap < -tol:
                if kind == "tag":
                    nested, sub = False, "out_of_order"
                    why = ("timestamp is earlier than the previous one "
                           "(W3C requires ascending timestamps in a cue)")
                else:
                    nested = w["start_s"] < prev["start_s"] - tol
                    sub = "nested" if nested else "adjacent"
                    why = "starts before the previous word ends"
                hits["S1"].append(_f(file, idx, "S1", w["line"],
                    f"{kind} '{_q(w['label'], 24)}' {why}: {fmt(-gap)}s "
                    f"earlier than '{_q(prev['label'], 24)}'",
                    gap_s=round(gap, 6), overlap_s=round(-gap, 6),
                    subtype=sub, label=_q(w["label"], 24)))
        prev = w
    for law in ("S1", "S2", "S3"):
        findings.extend(hits[law])
    rate_and_air(file, idx, cue, usable, cfg, findings, kind)


def rate_and_air(file, idx, cue, usable, cfg, findings, kind):
    """S4 dead air, S5 burst CPS, S6 payload reconstruction. The union covers
    only windows that actually show text: an empty segment (two adjacent tags,
    or a trailing tag with nothing after it) is silence, not reading demand."""
    usable = [w for w in usable if (w.get("active") or "").strip()]
    merged = []
    for w in sorted(usable, key=lambda x: (x["start_s"], x["end_s"])):
        if w["end_s"] <= w["start_s"]:
            continue
        if merged and w["start_s"] <= merged[-1][1] + cfg.tolerance_s:
            merged[-1][1] = max(merged[-1][1], w["end_s"])
        else:
            merged.append([w["start_s"], w["end_s"]])
    if not merged:
        return
    lo, hi = merged[0][0], max(b for _, b in merged)
    active = sum(b - a for a, b in merged)
    runs = [(b1, a2, a2 - b1) for (b1, a2) in
            zip([b for _, b in merged], [a for a, _ in merged][1:])]
    if runs:
        worst = max(runs, key=lambda r: r[2])
        if worst[2] > cfg.max_silent_s:
            silent_total = max(0.0, (hi - lo) - active)
            findings.append(_f(file, idx, "S4", cue["line"],
                f"cue is on screen with no {kind} active for {fmt(worst[2])}s "
                f"(idle {fmt(worst[0])}s -> {fmt(worst[1])}s; "
                f"{len(runs)} silent run(s), {fmt(silent_total)}s silent of "
                f"{fmt(hi - lo)}s spanned)",
                silent_s=round(worst[2], 6),
                silent_total_s=round(silent_total, 6), runs=len(runs)))
    chars = cue.get("chars") or sum(len(w.get("active", "")) for w in usable)
    window = (cue["end_s"] - cue["start_s"]
              if cue.get("end_s") is not None
              and cue.get("start_s") is not None else None)
    if chars and active > cfg.tolerance_s:
        burst = chars / active
        avg = (chars / window) if window and window > cfg.tolerance_s else None
        if burst > cfg.max_burst_cps:
            note = ("") if avg is None else (
                f"; averaged over the {fmt(window)}s cue it is only "
                f"{fmt(avg)} cps, which is what the cue-level rate gate sees"
                if avg < cfg.max_burst_cps else f"; cue-average {fmt(avg)} cps")
            findings.append(_f(file, idx, "S5", cue["line"],
                f"{chars} chars highlighted inside {fmt(active)}s of active "
                f"sub-cue time = {fmt(burst)} cps (cap "
                f"{fmt(cfg.max_burst_cps)}){note}",
                burst_cps=round(burst, 4),
                avg_cps=round(avg, 4) if avg is not None else None,
                active_s=round(active, 6), chars=chars))
    text = cue.get("text")
    if text:
        joined = norm_text(" ".join(w.get("active", "") for w in usable))
        want = norm_text(text)
        if joined and joined != want:
            findings.append(_f(file, idx, "S6", cue["line"],
                f"the {kind} timeline does not reconstruct the cue payload: "
                f"'{_q(joined)}' vs '{_q(want)}'",
                joined=joined, payload=want, words=len(usable),
                payload_words=len(want.split())))
        elif joined:
            skew = abs(len(usable) - len(want.split()))
            if skew > cfg.max_word_skew:
                findings.append(_f(file, idx, "S6", cue["line"],
                    f"{len(usable)} {kind}(s) against a payload of "
                    f"{len(want.split())} word(s) (skew {skew} > "
                    f"{cfg.max_word_skew})",
                    words=len(usable), payload_words=len(want.split())))


def _skip_stat(rel, fmt_, skipped=True, note=None):
    stat = {"file": rel, "format": fmt_, "cues": 0,
            "cues_with_sub_timing": 0, "sub_windows": 0, "malformed": 0,
            "skipped": skipped, "note": note}
    return [], stat, ([note] if note else [])


# ----------------------------------------------------------------- auditing
def audit_vtt(rel, text, cfg):
    findings, notes = [], []
    header_ok, cues = read_vtt(text)
    if not header_ok:
        notes.append("no WEBVTT header (cue-level law: W322 F1 owns it, "
                     "sub-cue grading is unaffected)")
    candidates = [c for c in cues if c["tags"] or stray_tags(c["payload_lines"])]
    graded = [c for c in candidates if c["tags"]]
    stats = {"file": rel, "format": "vtt", "cues": len(cues),
             "cues_with_sub_timing": len(graded),
             "sub_windows": sum(len(c["tags"]) for c in graded),
             "malformed": 0, "skipped": False, "note": None}
    for c in candidates:
        items = tag_windows(c)
        for raw in stray_tags(c["payload_lines"]):
            findings.append(_f(rel, c["index"], "S7", c["line"],
                f"payload tag '{_q(raw, 24)}' looks like a timestamp but does "
                "not parse; this cue's internal timeline cannot be graded"))
            stats["malformed"] += 1
        timed = [t for t in items if t["start_s"] is not None]
        if not timed:
            continue
        cue = {"index": c["index"], "start_s": c["start_s"],
               "end_s": c["end_s"], "line": c["line"], "text": None,
               "chars": sum(len(t["active"]) for t in timed)}
        grade_windows(timed, cue, cfg, findings, rel, "tag")
    return findings, stats, notes


def audit_json(rel, text, cfg):
    try:
        doc = json.loads(text)
    except ValueError as exc:
        return _skip_stat(rel, "json", note=f"not JSON: {exc}")
    nodes = extract_tracks(doc)
    if nodes is None:
        return _skip_stat(rel, "json")
    cues = []
    for i, node in enumerate(nodes):
        start, end = window_of(node)
        wkey, wlist = words_of(node)
        if not wlist:
            continue
        cues.append({"index": i, "start_s": start, "end_s": end,
                     "wkey": wkey, "wlist": wlist, "text": node_text(node)})
    if not cues:
        return _skip_stat(rel, "json", note=(
            "caption-shaped document with no cue carrying a word timeline"))
    findings, stats = [], {"file": rel, "format": "json",
                           "cues": len(nodes),
                           "cues_with_sub_timing": len(cues),
                           "sub_windows": sum(len(c["wlist"]) for c in cues),
                           "malformed": 0, "skipped": False, "note": None}
    times = [v for c in cues for v in (c["start_s"], c["end_s"])
             if v is not None]
    if times and max(times) > cfg.ms_suspect_s and all(
            float(v).is_integer() for v in times):
        findings.append(_f(rel, -1, "S8", 0,
            f"every cue timestamp is integral and the track runs to "
            f"{fmt(max(times))}s: milliseconds exported as seconds?",
            max_s=round(max(times), 6)))
    for c in cues:
        if c["start_s"] is None or c["end_s"] is None:
            findings.append(_f(rel, c["index"], "S7", 0,
                "cue carries a word timeline but has no resolvable window "
                f"(start={c['start_s']} end={c['end_s']})"))
            stats["malformed"] += 1
            continue
        items = []
        for widx, w in enumerate(c["wlist"]):
            if not isinstance(w, dict):
                findings.append(_f(rel, c["index"], "S7", 0,
                    f"word {widx} is a {_q(type(w).__name__, 16)}, not an "
                    "object"))
                stats["malformed"] += 1
                continue
            ws = _num(w, CUE_START_KEYS)
            we = _num(w, CUE_END_KEYS)
            if we is None:
                dur = _num(w, CUE_DUR_KEYS)
                if dur is not None and ws is not None:
                    we = ws + dur
            if ws is None or we is None:
                findings.append(_f(rel, c["index"], "S7", 0,
                    f"word {widx} '{_q(node_text(w) or '?', 24)}' has no "
                    f"usable timing (start={w.get('start_s', w.get('start'))!r}"
                    f" end={w.get('end_s', w.get('end'))!r})"))
                stats["malformed"] += 1
                continue
            items.append({"start_s": ws, "end_s": we, "line": 0,
                          "label": node_text(w) or f"#{widx}",
                          "active": node_text(w) or ""})
        cue = {"index": c["index"], "start_s": c["start_s"],
               "end_s": c["end_s"], "line": 0, "text": c["text"],
               "chars": payload_chars([c["text"]] if c["text"] else [])}
        grade_windows(items, cue, cfg, findings, rel, "word")
    return findings, stats, []


# ------------------------------------------------------------- discovery
def discover(roots, exts, skip_names):
    out, seen = [], set()
    for root in roots:
        rp = Path(root)
        if not rp.exists():
            continue
        cands = [rp] if rp.is_file() else list(rp.rglob("*"))
        for p in cands:
            if not p.is_file() or p.suffix.lower() not in exts:
                continue
            if any(part in {"node_modules", "__pycache__", ".git", "venv",
                            ".venv"} for part in p.parts):
                continue
            if p.name in skip_names or str(p) in skip_names:
                continue
            key = str(p)
            if key in seen:
                continue
            seen.add(key)
            out.append(p)
    return sorted(out, key=str)


def render_md(doc):
    t = doc["totals"]
    L = ["# W366 — MM2 caption sub-cue timing (WebVTT tags + JSON words[])", ""]
    L += [f"Schema `{doc['schema']}`. Files audited {doc['files_audited']} "
          f"(other data files skipped: {doc['files_skipped']}), cues "
          f"{t['cues']}, cues carrying a sub-cue timeline "
          f"{t['cues_with_sub_timing']}, highlight windows {t['sub_windows']}.", ""]
    L += [f"**Errors {doc['error_count']} | advisories {doc['advisory_count']}**"
          f". Caps: burst {fmt(doc['cfg']['max_burst_cps'])} cps (Netflix TTSG "
          f"I.14 adult), dead air {fmt(doc['cfg']['max_silent_s'])} s, "
          f"tolerance {fmt(doc['cfg']['tolerance_s'])} s, word skew "
          f"{doc['cfg']['max_word_skew']}.", ""]
    if not doc["findings"]:
        L += ["No sub-cue defects were raised. "
              f"Only {t['cues_with_sub_timing']} of {t['cues']} cue(s) describe "
              "an internal timeline, so this run certifies very little — a "
              "clean rc here is NOT evidence that the word layer is sound.", ""]
    else:
        L += ["| law | name | sev | file | cue | line | detail |",
              "|---|---|---|---|---|---|---|"]
        for f in doc["findings"]:
            detail = f["detail"].replace("|", "\\|")
            L.append(f"| {f['law']} | {f['name']} | {f['severity']} | "
                     f"{f['file']} | {f['cue']} | {f['line']} | {detail} |")
        L.append("")
    if doc["notes"]:
        L += ["## Notes", ""] + [f"- {n}" for n in doc["notes"]] + [""]
    rows = [r for r in doc["per_file"] if not r["skipped"]]
    if rows:
        L += ["## Files carrying sub-cue timing", "",
              "| file | format | cues | sub-cued cues | windows | malformed |",
              "|---|---|---|---|---|---|"]
        for r in rows:
            L.append(f"| {r['file']} | {r['format']} | {r['cues']} | "
                     f"{r['cues_with_sub_timing']} | {r['sub_windows']} | "
                     f"{r['malformed']} |")
        L.append("")
    L += ["## Law index", ""]
    for law in LAW_ORDER:
        L.append(f"- **{law}** `{NAMES[law]}` — {SEVERITY[law]}")
    L += ["", "## Grounding", "",
          f"- WebVTT timestamp-tag ordering/bounds: "
          f"{doc['grounding']['webvtt_spec']}",
          f"- Reading-speed cap 20 CPS adult / 17 CPS children: "
          f"{doc['grounding']['netflix_ttsg']}",
          f"- {doc['grounding']['note']}", ""]
    return "\n".join(L)


def build(argv=None):
    ap = argparse.ArgumentParser(
        prog="caption_subcue_timing_cli.py",
        description="Offline WebVTT/JSON caption sub-cue timing auditor.")
    ap.add_argument("--root", action="append", default=[],
                    help="file or directory to scan (repeatable)")
    ap.add_argument("--files", nargs="*", action="append", default=[])
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--max-burst-cps", type=float, default=20.0,
                    help="characters per active second (17.0 for children)")
    ap.add_argument("--max-silent-s", type=float, default=1.0)
    ap.add_argument("--tolerance-s", type=float, default=0.02)
    ap.add_argument("--max-word-skew", type=int, default=1)
    ap.add_argument("--ms-suspect-s", type=float, default=10800.0)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    roots = list(args.root)
    for group in args.files:
        roots.extend(group)
    for p in roots:
        if _protected(p):
            print(f"refused: protected path {p}", file=sys.stderr)
            return 3, None
    if not roots:
        print("refused: pass at least one --root or --files", file=sys.stderr)
        return 2, None
    bad = [v for v in (args.max_burst_cps, args.max_silent_s,
                       args.tolerance_s, args.ms_suspect_s) if v <= 0]
    if bad or args.max_word_skew < 0:
        print("refused: thresholds must be positive (word skew >= 0)",
              file=sys.stderr)
        return 2, None
    skip = {s for g in args.exclude for s in g}
    paths = discover(roots, {".vtt", ".json"}, skip)
    if not paths:
        print("refused: no .vtt/.json files under the given roots",
              file=sys.stderr)
        return 2, None

    findings, per_file, notes, unreadable = [], [], [], []
    for p in paths:
        rel = str(p)
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            unreadable.append(f"{rel}: {exc.strerror or exc}")
            continue
        if p.suffix.lower() == ".vtt":
            f, st, n = audit_vtt(rel, text, args)
        elif p.suffix.lower() == ".json":
            f, st, n = audit_json(rel, text, args)
        else:
            continue
        if st.get("skipped"):
            notes.extend(f"{rel}: {x}" for x in n)
            continue
        findings.extend(f)
        per_file.append(st)
        notes.extend(f"{rel}: {x}" for x in n)

    findings.sort(key=lambda x: (x["file"], x["cue"], x["law"], x["line"]))
    errors = [f for f in findings if f["severity"] == "error"]
    advisories = [f for f in findings if f["severity"] == "advisory"]
    doc = {
        "schema": SCHEMA, "version": VERSION,
        "tool": "caption_subcue_timing_cli",
        "roots": sorted(set(roots)), "strict": bool(args.strict),
        "cfg": {"max_burst_cps": args.max_burst_cps,
                "max_silent_s": args.max_silent_s,
                "tolerance_s": args.tolerance_s,
                "max_word_skew": args.max_word_skew,
                "ms_suspect_s": args.ms_suspect_s},
        "files_found": len(paths),
        "files_audited": len(per_file),
        "files_skipped": len(paths) - len(per_file) - len(unreadable),
        "unreadable": sorted(unreadable),
        "totals": {
            "cues": sum(s["cues"] for s in per_file),
            "cues_with_sub_timing": sum(s["cues_with_sub_timing"]
                                        for s in per_file),
            "sub_windows": sum(s["sub_windows"] for s in per_file),
            "malformed": sum(s["malformed"] for s in per_file),
        },
        "by_law": {law: sum(1 for f in findings if f["law"] == law)
                   for law in LAW_ORDER
                   if any(f["law"] == law for f in findings)},
        "error_count": len(errors), "advisory_count": len(advisories),
        "findings": findings, "per_file": per_file, "notes": sorted(notes),
        "grounding": {
            "webvtt_spec": ("https://www.w3.org/TR/webvtt1/"),
            "mdn_cue_timings": ("https://developer.mozilla.org/en-US/docs/Web/"
                                "API/WebVTT_API/Web_Video_Text_Tracks_Format"),
            "netflix_ttsg": ("https://partnerhelp.netflixstudios.com/hc/en-us/"
                             "articles/217350977-English-USA-Timed-Text-Style-"
                             "Guide"),
            "note": ("The 20 CPS default is a Netflix TTSG I.14 delivery "
                     "convention, not a WCAG requirement; WCAG 1.2.2 asks only "
                     "that captions exist."),
        },
    }
    rc = 1 if (errors or (args.strict and advisories)) else 0
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(doc, sort_keys=True, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(doc), encoding="utf-8")
    if args.json:
        print(json.dumps(doc, sort_keys=True, indent=1, ensure_ascii=False))
    elif not args.quiet:
        print(render_md(doc))
    return rc, doc


def main(argv=None):
    rc, _ = build(argv)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
