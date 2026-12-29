#!/usr/bin/env python3
"""storyboard_shot_budget_cli.py — 30s shot-duration sum + ON-SCREEN COPY
readability gate (W521).

Wave 521 (mm4_ci_portfolio, PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md:
"30s visual explainers for ALL 6 case studies + flagship projects"; every
explainer is authored first as a storyboard shot list whose shots must add up
to the declared runtime and whose burned-in `on_screen` copy must be readable
while the shot is up). Schema ``l3-portfolio/storyboard-shot-budget/v1``.

Pure stdlib, read-only, offline: no clock, no network, no third-party parser,
byte-deterministic (entries sorted by file+board, JSON ``sort_keys=True``).

THE AXIS, and the incumbency census (docstrings + sources read 2026-12-29)
-------------------------------------------------------------------------
Two storyboard dialects ship in this repo and NOBODY reconciles them:
  * ``l3-portfolio/video-storyboards-30s/v1`` — ``storyboards[]`` each with
    ``duration_s`` + ``shot_list[]`` carrying ``window_s: "0.0-6.0"`` and an
    ``on_screen`` string (4 live files, 13 boards).
  * ``l3-portfolio/storyboard-html/v1`` — a single board with ``scenes[]``
    carrying ``t_start``/``t_end`` + optional ``on_screen``
    (``tools/storyboard_example.json``).

The nearest incumbents stay in force; neither is re-judged here:
  * ``scripts/narration_pacing_cli.py`` owns narration word math (N1-N4) and
    the WINDOW GEOMETRY of ``shot_list`` — W1 "window_s is not
    <float>-<float>", W2 the tiling of [0, duration_s] (first start, last
    end, pairwise gap, pairwise overlap, non-positive span). It reads ONLY
    ``window_s`` strings: grep ``on_screen`` in that file returns **zero**
    hits, it reads no per-shot ``dur_s``/``duration_s``/``seconds`` field, it
    sums nothing, and it is hard-gated on a top-level ``storyboards`` list —
    run against ``tools/storyboard_example.json`` it exits rc 2 ("no
    non-empty 'storyboards' list"), so the entire ``scenes`` dialect is
    outside its reach (measured 2026-12-29).
  * ``tools/storyboard_html.py`` (W279) validates the ``scenes`` dialect's
    monotonic boundaries and prints a caption-reading badge, but refuse to
    open the shipped boards ("title must be a non-empty string" against
    ``notes/video-storyboards-30s.json``) — measured 2026-12-29 — and its
    badge is ``len(caption.split())/2.5`` on ``caption``, advisory only,
    never on ``on_screen`` and never a CPS figure.
  * ``chapter_budget_contiguity_cli.py`` / ``chapter_manifest_sweep_cli.py``
    (W513) / ``intro_timing_cli.py`` (W519) own CHAPTER timeline JSON, not
    shot lists; ``explainer_vtt_bounds_cli.py`` / ``transcript_sync_cli.py``
    (W517) own spoken-subtitle and word-track CPS, not authored copy.
A shot list that adds up to 27.0s of a declared 30.0s clip, or that shows 60
characters of burned-in text for 4 seconds, ships past every incumbent gate:
the missing 3 s is invisible to the sum-free tools and burned-in copy is
invisible to all of them. This CLI owns the DURATIONS' ARITHMETIC (not the
windows' geometry — a board can tile perfectly while its shot durations sum
wrong, and vice versa) and the READABILITY of ``on_screen`` text.

THE NUMBERS (live-verified 2026-12-29, cited per the fleet search mandate)
--------------------------------------------------------------------------
Reading speed: the Netflix English (USA) Timed Text Style Guide II.17 caps
adult content at **20 characters per second** and children's at **17 CPS**
(https://partnerhelp.netflixstudios.com/hc/en-us/articles/217350977 ,
corroborated https://cuecheck.app/netflix-subtitle-cps-limit ,
https://ekitaisolutions.com/ott-subtitling-standards-netflix-amazon-prime-disney-plus-requirements/ ),
with a **42 characters-per-line** cap on the same guide; social-first
guidance puts the practical ceiling lower, around **17 CPS**
(https://quickreel.io/blog/caption-reading-speed-line-length ). A burned-in
title has no pause, no rewind and no re-read, so ``--cps-max`` defaults to
the 20.0 adult ceiling and ``--cps-warn`` to 17.0, and ``--cpl-max`` to 42.
Cut rhythm: explainer practice holds a shot for **3-6 s**
(https://cutscore.io/blog/how-long-should-a-shot-be ) and changes the visual
every **3-5 s**, which over 90 s means 18-30 shots
(https://poko.video/blog/how-to-make-an-explainer-video ) — i.e. **6-10
shots per 30 s** — with generated motion clips typically 4-8 s
(https://orelon.ai/blog/ai-animated-explainer-video-production-guide ).
``--max-shot-s`` therefore defaults to 6.0 and ``--min-shots`` to 6 for a
30.0 s board, both ADVISORY: 13 live boards hold 4 shots at 6/8/9/7 s, which
is the house's deliberate "one beat per narration sentence" structure, not a
defect — flagging it as an error would be wrong, and that is measured, not
assumed (see A2/A3 below).

TOLERANCE: ``--tol-s`` defaults to 0.05 s. A 30.0 s board whose shots sum to
29.95 s is a float artifact; 27.0 s is three seconds of unowned runtime.

INPUT SHAPES (unified gating — sweep and --files agree; W519 defect-2)
----------------------------------------------------------------------
A document is storyboard-SHAPED when it carries a ``storyboards`` list of
objects, OR a ``shot_list``/``scenes``/``shots`` list, at top level or inside
any dict value, whose entries are objects. A list whose entries are bare
strings is a shot DESCRIPTION list, not a shot list, and does not make a file
shaped. Everything else is skipped in sweep mode; an explicitly-passed
unshaped file is an X1 (fail closed).

A shot's duration resolves in this order (first hit wins): a positive finite
number under ``dur_s``/``duration_s``/``seconds``/``length_s`` → a parseable
``window_s`` "a-b" span → ``t_end - t_start``. A bool is never a number.

LAWS
  X1 malformed_board    ERROR  a shot-list entry is not an object, a
                               ``storyboards`` entry is not an object, or an
                               explicitly-passed file is not storyboard-shaped
  S1 shot_sum_mismatch  ERROR  sum(resolved shot durations) disagrees with
                               the board's declared total by > --tol-s; the
                               detail signs the deficit ("27.0 s of 30.0 s",
                               3.0 s of runtime unowned) or the overflow
  S2 shot_duration_unusable ERROR  on a board where at least one other shot
                               resolves, a shot whose duration will not
                               resolve: non-numeric/bool/non-finite dur_s, a
                               malformed or non-positive window_s, t_start/
                               t_end present but non-numeric or inverted, or
                               no duration field at all. A hole in the shot
                               list is a hole whether it is broken or blank —
                               a board can sum perfectly while hiding an
                               unowned gap. When NOTHING resolves the sum is
                               merely undecidable and the board is A1.
  C1 text_cps_over_ceiling ERROR  ``on_screen`` characters / shot duration
                               above --cps-max (20.0, Netflix adult II.17)
  C2 text_line_over_cpl   ERROR  the longest ``on_screen`` line exceeding
                               --cpl-max (42, Netflix II.15)
  A1 total_undecidable    ADVISORY  board level: no declared total resolves,
                               or no shot duration resolves — the sum law is
                               undecidable, which is a house-convention gap
  A2 shot_overlong        ADVISORY  a resolved shot above --max-shot-s (6.0)
  A3 shot_count_low       ADVISORY  fewer than --min-shots (6) shots on a
                               board whose total is at least --band-s (25.0)
  A4 text_cps_high        ADVISORY  CPS above --cps-warn (17.0) but at or
                               below --cps-max: legal on paper, hard to read
                               on a re-cropped social cut

rc  0 clean (advisories allowed) / 1 any ERROR (or any advisory under
--strict-advisories) / 2 input law (no inputs, unreadable explicit file,
bad JSON, inverted flags) / 3 protected tree refused.

Stdlib only, offline, clockless.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

SCHEMA = "l3-portfolio/storyboard-shot-budget/v1"
DEFAULT_TOL_S = 0.05
DEFAULT_CPS_MAX = 20.0
DEFAULT_CPS_WARN = 17.0
DEFAULT_CPL_MAX = 42
DEFAULT_MAX_SHOT_S = 6.0
DEFAULT_MIN_SHOTS = 6
DEFAULT_BAND_S = 25.0
PROTECTED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate",
                      "koopa:/mnt/backup")

SHOT_KEYS = ("shot_list", "scenes", "shots")
DUR_KEYS = ("dur_s", "duration_s", "seconds", "length_s")
TEXT_KEYS = ("on_screen", "onscreen", "burn_in", "burnin")
LABEL_KEYS = ("id", "label", "name", "role", "shot", "title")
TOTAL_KEYS = ("duration_s", "total_s", "runtime_s", "clip_duration_s")
WINDOW_RE = re.compile(r"^\s*(-?[0-9]*\.?[0-9]+)\s*-\s*"
                       r"(-?[0-9]*\.?[0-9]+)\s*$")

NAMES = {
    "X1": "malformed_board",
    "S1": "shot_sum_mismatch",
    "S2": "shot_duration_unusable",
    "C1": "text_cps_over_ceiling",
    "C2": "text_line_over_cpl",
    "A1": "total_undecidable",
    "A2": "shot_overlong",
    "A3": "shot_count_low",
    "A4": "text_cps_high",
}
LAW_ORDER = ("X1", "S1", "S2", "C1", "C2", "A1", "A2", "A3", "A4")


# ---------------------------------------------------------------- primitives

def _num(value: Any) -> Optional[float]:
    """Finite float or None; bools and numeric strings are rejected."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _text(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _label_of(item: Dict[str, Any], index: int) -> str:
    for key in LABEL_KEYS:
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()[:60]
        if isinstance(value, int) and not isinstance(value, bool):
            return "%s=%d" % (key, value)
    return "shot[%d]" % index


def _finding(level: str, law: str, index: int, detail: str,
             **extra: Any) -> Dict[str, Any]:
    row: Dict[str, Any] = {"level": level, "law": law, "name": NAMES[law],
                           "index": index, "detail": detail}
    row.update(extra)
    return row


# ------------------------------------------------------------------ shaping

def _shot_lists(doc: Any) -> List[Tuple[Any, List[Any]]]:
    """Every (board, shot list) pair a document offers, deterministic order."""
    out: List[Tuple[Any, List[Any]]] = []
    if not isinstance(doc, dict):
        return out
    boards: List[Any] = []
    raw = doc.get("storyboards")
    if isinstance(raw, list) and raw:
        boards.extend(raw)
    if not boards:
        boards.append(doc)
    for board in boards:
        if isinstance(board, dict):
            for key in SHOT_KEYS:
                value = board.get(key)
                if isinstance(value, list) and value:
                    out.append((board, value))
                    break
    return out


def file_is_shaped(doc: Any) -> bool:
    """A shaped file offers a board with a non-empty object-entry shot list."""
    if isinstance(doc, dict) and isinstance(doc.get("storyboards"), list):
        if not doc["storyboards"]:
            return False
        if not all(isinstance(b, dict) for b in doc["storyboards"]):
            return True          # malformed, but unmistakably a storyboard
    for board, shots in _shot_lists(doc):
        if any(isinstance(s, dict) for s in shots):
            return True
    return False


# -------------------------------------------------------------- arithmetic

def shot_duration(shot: Dict[str, Any]) -> Tuple[Optional[float], str]:
    """Return (duration, how) — how in {"dur","window","pair","none"}."""
    for key in DUR_KEYS:
        if key in shot:
            number = _num(shot[key])
            if number is None:
                return None, "bad:" + key
            if number <= 0:
                return None, "nonpositive:" + key
            return number, "dur"
    raw = shot.get("window_s")
    if isinstance(raw, str):
        match = WINDOW_RE.match(raw)
        if not match:
            return None, "bad:window_s"
        start, end = float(match.group(1)), float(match.group(2))
        if end - start <= 0:
            return None, "nonpositive:window_s"
        return end - start, "window"
    if "t_start" in shot or "t_end" in shot:
        start, end = _num(shot.get("t_start")), _num(shot.get("t_end"))
        if start is None or end is None:
            return None, "bad:t_start/t_end"
        if end - start <= 0:
            return None, "nonpositive:t_start/t_end"
        return end - start, "pair"
    return None, "none"


def shot_text(shot: Dict[str, Any]) -> str:
    for key in TEXT_KEYS:
        value = shot.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def declared_total(board: Dict[str, Any], doc: Dict[str, Any]) -> Tuple[
        Optional[float], str]:
    """Board total, then file total, then narration_convention total."""
    for key in TOTAL_KEYS:
        if key in board:
            number = _num(board[key])
            if number is not None and number > 0:
                return number, "board." + key
            return None, "board." + key
    conv = doc.get("narration_convention")
    if isinstance(conv, dict) and "duration_s" in conv:
        number = _num(conv["duration_s"])
        if number is not None and number > 0:
            return number, "narration_convention.duration_s"
        return None, "narration_convention.duration_s"
    for key in TOTAL_KEYS:
        if key in doc:
            number = _num(doc[key])
            if number is not None and number > 0:
                return number, "file." + key
    return None, ""


# -------------------------------------------------------------------- audit

def audit_board(board: Any, doc: Any, cfg: Dict[str, Any],
                board_index: int) -> Tuple[Dict[str, Any],
                                           List[Dict[str, Any]]]:
    findings: List[Dict[str, Any]] = []
    add = lambda *a, **k: findings.append(_finding(*a, **k))  # noqa: E731

    if not isinstance(board, dict):
        add("error", "X1", board_index,
            "storyboards[%d] is %s, not an object"
            % (board_index, type(board).__name__))
        return {"board": board_index, "id": "?", "shots": 0, "sum_s": None,
                "resolved": 0, "total_s": None, "total_src": "", "chars": 0,
                "max_cps": 0.0, "rows": []}, findings

    shots: Optional[List[Any]] = None
    shots_key = ""
    for key in SHOT_KEYS:
        value = board.get(key)
        if isinstance(value, list) and value:
            shots, shots_key = value, key
            break
    if shots is None:
        board_id = (_text(board.get("id")) or _text(board.get("slug"))
                    or _text(board.get("title")) or "?")
        add("advisory", "A1", board_index,
            "board %s: no non-empty shot list under %s — the runtime sum is "
            "undecidable" % (board_id, "/".join(SHOT_KEYS)),
            board=board_index)
        idle, idsrc = declared_total(board, doc if isinstance(doc, dict)
                                     else {})
        return {"board": board_index, "id": board_id, "shots": 0,
                "sum_s": None, "resolved": 0,
                "total_s": round(idle, 6) if idle is not None else None,
                "total_src": idsrc, "chars": 0, "max_cps": 0.0,
                "rows": []}, findings

    durations: List[float] = []
    unusable: List[Tuple[int, str]] = []
    untimed: List[Tuple[int, str]] = []
    rows: List[Dict[str, Any]] = []
    for si, shot in enumerate(shots):
        if not isinstance(shot, dict):
            add("error", "X1", si,
                "%s[%d] is %s, not an object"
                % (shots_key, si, type(shot).__name__),
                board=board_index)
            continue
        duration, how = shot_duration(shot)
        text = shot_text(shot)
        label = _label_of(shot, si)
        rows.append({"shot": si, "label": label,
                     "dur": round(duration, 6) if duration else None,
                     "dur_src": how if duration else None,
                     "chars": len(text)})
        if duration is None:
            if how != "none":
                unusable.append((si, how))
            else:
                untimed.append((si, "no duration field"))
        else:
            durations.append(duration)
            if duration > cfg["max_shot_s"] + 1e-9:
                add("advisory", "A2", si,
                    "%s: shot runs %.2fs, over the %.1fs explainer rhythm cap"
                    % (label, duration, cfg["max_shot_s"]), board=board_index)
            if text:
                cps = len(text) / duration
                if cps > cfg["cps_max"] + 1e-9:
                    add("error", "C1", si,
                        "%s: %d chars over %.2fs = %.1f CPS, over the %.1f "
                        "reading ceiling (needs %.1fs to read)"
                        % (label, len(text), duration, cps, cfg["cps_max"],
                           len(text) / cfg["cps_max"]),
                        board=board_index)
                elif cps > cfg["cps_warn"] + 1e-9:
                    add("advisory", "A4", si,
                        "%s: %.1f CPS is above the %.1f social-comfort rate "
                        "but under the %.1f hard ceiling"
                        % (label, cps, cfg["cps_warn"], cfg["cps_max"]),
                        board=board_index)
                longest = max((len(line) for line in text.splitlines()),
                              default=0)
                if longest > cfg["cpl_max"]:
                    add("error", "C2", si,
                        "%s: longest on_screen line is %d chars, over the %d "
                        "characters-per-line cap"
                        % (label, longest, cfg["cpl_max"]),
                        board=board_index)

    # A blank duration is as much a hole as a broken one, but only once some
    # neighbour resolves: when nothing resolves the sum is merely undecidable
    # (A1), not a reconciliation failure.
    if durations:
        for si, how in unusable + untimed:
            add("error", "S2", si,
                "%s has an unusable duration (%s); the shot list hides an "
                "unowned gap against the declared runtime"
                % (_label_of(shots[si], si) if isinstance(shots[si], dict)
                   else "shot[%d]" % si,
                   how.removeprefix("bad:").replace("nonpositive:",
                                                    "non-positive ")),
                board=board_index)

    total, total_src = declared_total(board, doc)
    entry: Dict[str, Any] = {
        "board": board_index,
        "id": _text(board.get("id")) or _text(board.get("slug"))
              or _text(board.get("title")) or "?",
        "shots": len(shots),
        "sum_s": round(sum(durations), 6) if durations else None,
        "resolved": len(durations),
        "total_s": round(total, 6) if total is not None else None,
        "total_src": total_src,
        "chars": sum(int(r["chars"] or 0) for r in rows),
        "max_cps": round(max(
            (r["chars"] / r["dur"] for r in rows if r["dur"] and r["chars"]),
            default=0.0), 2),
    }

    if not durations:
        add("advisory", "A1", board_index,
            "board %s: no shot duration resolves (%s) — the runtime sum is "
            "undecidable" % (entry["id"] or "?",
                            "no dur_s/window_s/t_start pair"
                            if not unusable else "all declared unusable"),
            board=board_index)
    elif total is None:
        add("advisory", "A1", board_index,
            "board %s: shots sum to %.2fs but no declared runtime resolves — "
            "parity undecidable" % (entry["id"] or "?", sum(durations)),
            board=board_index)
    else:
        delta = sum(durations) - total
        if abs(delta) > cfg["tol_s"]:
            if delta < 0:
                add("error", "S1", board_index,
                    "board %s: %d shots sum to %.2fs of a declared %.2fs "
                    "runtime — %.2fs unowned (shots from %s)"
                    % (entry["id"] or "?", len(durations), sum(durations),
                       total, -delta, total_src),
                    board=board_index)
            else:
                add("error", "S1", board_index,
                    "board %s: %d shots sum to %.2fs, %.2fs OVER the declared "
                    "%.2fs runtime (shots from %s)"
                    % (entry["id"] or "?", len(durations), sum(durations),
                       delta, total, total_src),
                    board=board_index)
        if total >= cfg["band_s"] and len(shots) < cfg["min_shots"]:
            add("advisory", "A3", board_index,
                "board %s: %d shots over %.2fs = %.2fs average cut, under the "
                "%d-shot 30s convention (3-5s per visual)"
                % (entry["id"] or "?", len(shots), total, total / len(shots),
                   cfg["min_shots"]),
                board=board_index)

    entry["rows"] = rows
    return entry, findings


def audit_doc(doc: Any, cfg: Dict[str, Any]) -> Tuple[List[Dict[str, Any]],
                                                       List[Dict[str, Any]]]:
    entries: List[Dict[str, Any]] = []
    findings: List[Dict[str, Any]] = []
    boards: List[Any] = []
    raw = doc.get("storyboards") if isinstance(doc, dict) else None
    if isinstance(raw, list) and raw:
        boards = list(raw)
    elif isinstance(doc, dict):
        boards = [doc]
    for bi, board in enumerate(boards):
        entry, found = audit_board(board, doc if isinstance(doc, dict)
                                   else {}, cfg, bi)
        entries.append(entry)
        findings.extend(found)
    return entries, findings


# ---------------------------------------------------------------- collection

def collect_files(roots: Iterable[Path], explicit: Iterable[Path]) -> Tuple[
        List[Tuple[Path, bool]], List[str]]:
    pairs: List[Tuple[Path, bool]] = []
    seen = set()
    notes: List[str] = []
    for root in roots:
        if not root.is_dir():
            notes.append("missing root: %s" % root)
            continue
        for path in sorted(root.rglob("*.json")):
            if not path.is_file():
                continue
            key = str(path)
            if key in seen:
                continue
            seen.add(key)
            pairs.append((path, False))
    for path in explicit:
        key = str(path)
        if key not in seen:
            seen.add(key)
            pairs.append((path, True))
        elif not any(p == path and e for p, e in pairs):
            pairs = [(p, True if p == path else e) for p, e in pairs]
    pairs.sort(key=lambda pe: (str(pe[0]), not pe[1]))
    return pairs, notes


def _rel(path: Path, roots: List[Path]) -> str:
    for root in roots:
        try:
            return str(path.relative_to(root))
        except ValueError:
            continue
    return str(path)


# ------------------------------------------------------------------- render

def render_md(payload: Dict[str, Any]) -> str:
    cfg = payload["config"]
    lines = [
        "# Storyboard shot-budget + on-screen copy audit "
        "(`storyboard_shot_budget_cli.py`)",
        "",
        "Schema `%s` · offline, stdlib, read-only, byte-deterministic."
        % payload["schema"],
        "",
        "**Thresholds in force:** shot-sum tolerance `%.2f` s · CPS hard "
        "`%.1f` (Netflix English (USA) Timed Text Style Guide II.17 adult) · "
        "CPS advisory `%.1f` (social-comfort rate) · CPL cap `%d` · max shot "
        "`%.1f` s · min shots `%d` over `%.1f` s."
        % (cfg["tol_s"], cfg["cps_max"], cfg["cps_warn"], cfg["cpl_max"],
           cfg["max_shot_s"], cfg["min_shots"], cfg["band_s"]),
        "",
        "**Corpus:** %d JSON sources · **%d audited** · %d skipped · "
        "**%d errors + %d advisories** → rc `%s`."
        % (payload["sources"], payload["audited"], payload["skipped"],
           payload["errors"], payload["advisories"],
           "clean" if payload["clean"] else "findings"),
        "",
        "|file|board|shots|sum s|total s|source|max CPS|chars|",
        "|---|---|---|---|---|---|---|---|",
    ]
    for entry in payload["entries"]:
        lines.append("|`%s`|`%s`|%s|%s|%s|`%s`|%s|%s|" % (
            entry["file"], entry.get("id") or "?", entry.get("shots"),
            "-" if entry.get("sum_s") is None else "%.2f" % entry["sum_s"],
            "-" if entry.get("total_s") is None else "%.2f" % entry["total_s"],
            entry.get("total_src") or "-",
            "%.1f" % entry.get("max_cps", 0.0), entry.get("chars", 0)))
    lines.append("")
    if payload["findings"]:
        lines.append("## Findings")
        lines.append("")
        for row in payload["findings"]:
            lines.append("- **%s** `%s` %s · `%s` board %s shot %s — %s" % (
                row["law"], row["name"], row["level"].upper(), row["file"],
                row.get("board", "-"), row.get("index"), row["detail"]))
        lines.append("")
    else:
        lines.append("No findings.")
        lines.append("")
    if payload["notes"]:
        lines.append("## Sweep notes")
        lines.append("")
        for note in payload["notes"]:
            lines.append("- %s" % note)
        lines.append("")
    lines.append("*%d sources → %d audited / %d skipped; %d errors, %d "
                 "advisories.*" % (payload["sources"], payload["audited"],
                                   payload["skipped"], payload["errors"],
                                   payload["advisories"]))
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------- main

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="storyboard_shot_budget_cli",
        description="Audit synthetic 30s explainer storyboard shot lists for "
                    "duration-sum accuracy and readable on-screen copy.")
    ap.add_argument("--root", action="append", default=[],
                    help="directory to sweep for *.json (repeatable)")
    ap.add_argument("--files", action="append", nargs="*", default=[],
                    help="explicit storyboard JSON files (repeatable)")
    ap.add_argument("--tol-s", type=float, default=DEFAULT_TOL_S,
                    help="shot-sum tolerance in seconds (default %.2f)"
                         % DEFAULT_TOL_S)
    ap.add_argument("--cps-max", type=float, default=DEFAULT_CPS_MAX,
                    help="hard characters-per-second ceiling (default %.1f)"
                         % DEFAULT_CPS_MAX)
    ap.add_argument("--cps-warn", type=float, default=DEFAULT_CPS_WARN,
                    help="advisory characters-per-second rate (default %.1f)"
                         % DEFAULT_CPS_WARN)
    ap.add_argument("--cpl-max", type=int, default=DEFAULT_CPL_MAX,
                    help="characters-per-line cap (default %d)"
                         % DEFAULT_CPL_MAX)
    ap.add_argument("--max-shot-s", type=float, default=DEFAULT_MAX_SHOT_S,
                    help="advisory longest comfortable shot (default %.1f)"
                         % DEFAULT_MAX_SHOT_S)
    ap.add_argument("--min-shots", type=int, default=DEFAULT_MIN_SHOTS,
                    help="advisory shot count for a full-class board "
                         "(default %d)" % DEFAULT_MIN_SHOTS)
    ap.add_argument("--band-s", type=float, default=DEFAULT_BAND_S,
                    help="a board this long triggers the shot-count advisory "
                         "(default %.1f)" % DEFAULT_BAND_S)
    ap.add_argument("--out", help="write the Markdown report here")
    ap.add_argument("--json-out", help="write the JSON payload here")
    ap.add_argument("--json", action="store_true", help="print JSON payload")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the per-board listing on stdout")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories count as failures (rc 1)")
    return ap


def run(argv: Optional[List[str]] = None) -> Tuple[int, Dict[str, Any]]:
    args = build_parser().parse_args(argv)

    if args.tol_s < 0 or args.cps_max <= 0 or args.cpl_max <= 0:
        sys.stderr.write("storyboard_shot_budget: tol-s must be >= 0 and "
                         "cps-max/cpl-max must be positive\n")
        return 2, {}
    if args.cps_warn > args.cps_max + 1e-9:
        sys.stderr.write("storyboard_shot_budget: cps-warn %.1f exceeds "
                         "cps-max %.1f: bands inverted\n"
                         % (args.cps_warn, args.cps_max))
        return 2, {}
    if args.min_shots < 1 or args.max_shot_s <= 0:
        sys.stderr.write("storyboard_shot_budget: min-shots must be >= 1 and "
                         "max-shot-s positive\n")
        return 2, {}

    roots = [Path(r).resolve() for r in args.root]
    explicit: List[Path] = []
    for group in args.files:
        for name in group:
            explicit.append(Path(name).resolve())
    if not roots and not explicit:
        sys.stderr.write("storyboard_shot_budget: pass --root and/or "
                         "--files\n")
        return 2, {}

    outputs = [p for p in (args.out, args.json_out) if p]
    for probe in roots + explicit + [Path(p).resolve() for p in outputs]:
        text = str(probe)
        for prefix in PROTECTED_PREFIXES:
            if text == prefix or text.startswith(prefix.rstrip("/") + "/"):
                sys.stderr.write("storyboard_shot_budget: protected tree "
                                 "refused: %s\n" % text)
                return 3, {}
    for out in outputs:
        target = Path(out).resolve()
        for root in roots:
            if target == root or root in target.parents:
                sys.stderr.write(
                    "storyboard_shot_budget: refusing output inside scanned "
                    "root: %s\n" % out)
                return 2, {}

    pairs, notes = collect_files(roots, explicit)
    if not pairs:
        sys.stderr.write("storyboard_shot_budget: no JSON sources found\n")
        return 2, {}

    cfg = {"tol_s": args.tol_s, "cps_max": args.cps_max,
           "cps_warn": args.cps_warn, "cpl_max": args.cpl_max,
           "max_shot_s": args.max_shot_s, "min_shots": args.min_shots,
           "band_s": args.band_s}
    entries: List[Dict[str, Any]] = []
    findings: List[Dict[str, Any]] = []
    audited = skipped = 0
    for path, is_explicit in pairs:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            if is_explicit:
                sys.stderr.write("storyboard_shot_budget: unreadable %s: "
                                 "%s\n" % (path, exc))
                return 2, {}
            skipped += 1
            continue
        rel = _rel(path, roots)
        if not isinstance(doc, dict) or not file_is_shaped(doc):
            if is_explicit:
                audited += 1
                findings.append(_finding(
                    "error", "X1", -1,
                    "explicit file %s is not a storyboard-shaped manifest "
                    "(no board with an object-entry shot list)" % rel,
                    file=rel))
            else:
                skipped += 1
            continue
        audited += 1
        doc_entries, doc_findings = audit_doc(doc, cfg)
        for fact in doc_entries:
            row = dict(fact)
            row["file"] = rel
            entries.append(row)
        for f in doc_findings:
            findings.append(dict(f, file=rel))

    findings.sort(key=lambda f: (f["file"], f.get("board", -1),
                                 LAW_ORDER.index(f["law"]), f["index"]))
    errors = sum(1 for f in findings if f["level"] == "error")
    advisories = len(findings) - errors
    payload: Dict[str, Any] = {
        "schema": SCHEMA,
        "config": {"tol_s": args.tol_s, "cps_max": args.cps_max,
                   "cps_warn": args.cps_warn, "cpl_max": args.cpl_max,
                   "max_shot_s": args.max_shot_s,
                   "min_shots": args.min_shots, "band_s": args.band_s,
                   "strict_advisories": args.strict_advisories,
                   "roots": [str(r) for r in roots]},
        "sources": len(pairs), "audited": audited, "skipped": skipped,
        "boards": len(entries), "shots": sum(e.get("shots", 0)
                                             for e in entries),
        "entries": sorted(entries, key=lambda e: (e["file"], e["board"])),
        "findings": findings,
        "errors": errors, "advisories": advisories,
        "notes": sorted(set(notes))[:20],
    }
    payload["clean"] = not (errors or (advisories and args.strict_advisories))

    if args.out:
        Path(args.out).write_text(render_md(payload), encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, sort_keys=True, indent=1) + "\n",
            encoding="utf-8")
    if args.json or not (args.out or args.json_out):
        sys.stdout.write(json.dumps(payload, sort_keys=True, indent=1) + "\n")
    elif not args.quiet:
        for entry in payload["entries"]:
            sys.stdout.write("%s board=%s shots=%s sum=%s total=%s maxCPS=%s\n"
                             % (entry["file"], entry.get("id") or "?",
                                entry.get("shots"),
                                "-" if entry.get("sum_s") is None
                                else "%.2f" % entry["sum_s"],
                                "-" if entry.get("total_s") is None
                                else "%.2f" % entry["total_s"],
                                "%.1f" % entry.get("max_cps", 0.0)))
    return (0 if payload["clean"] else 1), payload


def main(argv: Optional[List[str]] = None) -> int:
    return run(argv)[0]


if __name__ == "__main__":
    sys.exit(main())
