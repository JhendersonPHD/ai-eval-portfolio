#!/usr/bin/env python3
"""W282 — CUA modal-dismissal & focus-trap detection report (JSONL -> MD).

Scores synthetic UI dialog/backdrop event traces on three axes —
DISMISSAL (did the session dismiss the dialog via esc/backdrop_click/
dismiss_click/close after opening it?), FOCUS TRAP (did the session end
with the dialog open while cycling focus among >= MIN_CYCLE consecutive
in-dialog targets?), and ORPHANED OVERLAY (did the session navigate away
via route_change while the dialog stayed open and undismissed?) — and
renders a Markdown census plus a JSON envelope.

Laws (one per bullet, each pinned by a test):
  * ORDER — dialogs alphabetical; sessions sorted by session_id; events
    processed by seq within a session; input line order never matters.
  * DISMISSAL — dismissed iff a dismissal-type event (esc,
    backdrop_click, dismiss_click, close) occurs AFTER the first open.
  * TRAP — trapped iff the session is NOT dismissed AND its LAST >=
    MIN_CYCLE (3) focus events all target in-dialog elements (target
    prefix ``dlg:``); sessions with fewer than MIN_CYCLE focus events
    never trap.
  * ORPHAN — orphaned iff opened, never dismissed, AND a route_change
    occurs after the open (navigation left the overlay behind).
  * CENSUS — per-dialog and overall rates rounded 3dp; worst trap/orphan
    dialog = HIGHEST rate (higher-is-bad); ties break alphabetically.
  * VERDICT — PASS iff overall dismissal_rate >= DISMISS_MIN (0.75) AND
    worst-dialog trap_rate <= TRAP_MAX (0.25) AND overall orphan_rate
    <= ORPHAN_MAX (0.25); else FAIL with reasons.
  * VALIDATION — bad JSON, missing/duplicate session_id, missing dialog,
    empty events, unknown event type, non-int seq < 1, duplicate seq
    within a session, non-str focus target, session without an open ->
    rc 3.
  * GATE — --fail-on-trap-rate N -> rc 4 when the worst-dialog trap rate
    is ABOVE N (higher-is-bad); N < 0 -> rc 3; rc 4 precedes the
    verdict rc.
  * DETERMINISM — same input bytes -> byte-identical MD; --json exports
    the envelope with md_sha256 bound to the rendered MD.
  * ZERO-HTTP — citations are scheme-less text; the MD carries no URL
    scheme.

Usage:
  python3 ops/evals/cua_modal_dismissal_focus_trap_report.py \
      [--in fixture.jsonl] [--out runs/.../report.md] \
      [--json runs/.../envelope.json] [--title T] \
      [--fail-on-trap-rate N]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_IN = ROOT / "ops" / "evals" / \
    "cua_modal_dismissal_focus_trap_example.jsonl"
DEFAULT_OUT = ROOT / "runs" / "modal-dismissal-focus-trap" / "report.md"
DEFAULT_TITLE = "CUA modal-dismissal & focus-trap detection"
SCHEMA = "l3-portfolio/modal-dismissal-focus-trap/v1"

DISMISS_MIN = 0.75
TRAP_MAX = 0.25
ORPHAN_MAX = 0.25
MIN_CYCLE = 3
DISMISS_TYPES = {"esc", "backdrop_click", "dismiss_click", "close"}
EVENT_TYPES = {"open", "focus", "route_change"} | DISMISS_TYPES
INSIDE_PREFIX = "dlg:"

CITATIONS = [
    "github.com/Predictify-org/predictify-frontend/issues/189 "
    "(MobileDrawer focus trap + accessible scrim/backdrop)",
    "codercrafter.in/blogs/react-native/modals-bottom-sheets-in-2025-"
    "a-ux-guide-with-best-practices",
    "viralpatelstudio.in/blogs/keyboard-navigation-focus-management-"
    "ux-2025",
    "www.w3tweaks.com/html/html-dialog-element-complete-guide",
]


def _esc(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;"))


def _rate(hits: int, total: int):
    if total <= 0:
        return None
    return round(hits / total, 3)


def load_records(path: Path) -> list:
    recs = []
    seen_ids = set()
    for ln, line in enumerate(path.read_text(encoding="utf-8").splitlines(),
                             1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"rc 3: {path}:{ln} bad JSON: {exc}")
        sid = rec.get("session_id")
        dialog = rec.get("dialog")
        if not sid or not dialog:
            raise SystemExit(f"rc 3: {path}:{ln} missing session_id/dialog")
        sid, dialog = str(sid), str(dialog)
        if sid in seen_ids:
            raise SystemExit(f"rc 3: {sid} duplicate session_id")
        seen_ids.add(sid)
        evs = rec.get("events")
        if not isinstance(evs, list) or not evs:
            raise SystemExit(f"rc 3: {sid} events must be a non-empty list")
        seqs = set()
        has_open = False
        for e in evs:
            seq = e.get("seq")
            if type(seq) is not int or seq < 1:
                raise SystemExit(f"rc 3: {sid} event seq must be int >= 1, "
                                 f"got {seq!r}")
            if seq in seqs:
                raise SystemExit(f"rc 3: {sid} duplicate seq {seq}")
            seqs.add(seq)
            typ = e.get("type")
            if typ not in EVENT_TYPES:
                raise SystemExit(f"rc 3: {sid} seq {seq} unknown event "
                                 f"type {typ!r}")
            if typ == "focus":
                tgt = e.get("target")
                if not isinstance(tgt, str) or not tgt:
                    raise SystemExit(f"rc 3: {sid} seq {seq} focus needs a "
                                     "str target")
            if typ == "open":
                has_open = True
        if not has_open:
            raise SystemExit(f"rc 3: {sid} session has no open event")
        recs.append({"session_id": sid, "dialog": dialog, "events": evs})
    return recs


def score_session(rec: dict) -> dict:
    evs = sorted(rec["events"], key=lambda e: e["seq"])
    opened = False
    dismissed = False
    orphaned = False
    focus_targets = []
    for e in evs:
        typ = e["type"]
        if typ == "open":
            opened = True
        elif typ == "focus":
            focus_targets.append(e["target"])
        elif typ == "route_change":
            if opened and not dismissed:
                orphaned = True
        elif typ in DISMISS_TYPES:
            if opened:
                dismissed = True
    trapped = (not dismissed and len(focus_targets) >= MIN_CYCLE
               and all(t.startswith(INSIDE_PREFIX)
                       for t in focus_targets[-MIN_CYCLE:]))
    return {"session_id": rec["session_id"], "dialog": rec["dialog"],
            "dismissed": dismissed, "trapped": trapped,
            "orphaned": orphaned, "focus_events": len(focus_targets)}


def build_cen(recs: list) -> dict:
    ses = [score_session(r) for r in recs]
    ses.sort(key=lambda s: s["session_id"])
    dialogs = sorted({s["dialog"] for s in ses})
    per_dialog = {}
    for d in dialogs:
        ds = [s for s in ses if s["dialog"] == d]
        n = len(ds)
        dis = sum(1 for s in ds if s["dismissed"])
        trp = sum(1 for s in ds if s["trapped"])
        orp = sum(1 for s in ds if s["orphaned"])
        per_dialog[d] = {
            "sessions": n,
            "dismissed": dis, "dismissal_rate": _rate(dis, n),
            "trapped": trp, "trap_rate": _rate(trp, n),
            "orphaned": orp, "orphan_rate": _rate(orp, n),
        }
    n = len(ses)
    dis = sum(1 for s in ses if s["dismissed"])
    trp = sum(1 for s in ses if s["trapped"])
    orp = sum(1 for s in ses if s["orphaned"])

    def _worst(key):
        # higher-is-bad: FIRST max wins over sorted dialogs -> alphabetical
        wf, wr = None, None
        for d in dialogs:
            r = per_dialog[d][key]
            if r is not None and (wr is None or r > wr):
                wf, wr = d, r
        return wf, wr

    wt_f, wt_r = _worst("trap_rate")
    wo_f, wo_r = _worst("orphan_rate")
    dis_rate = _rate(dis, n)
    orp_rate = _rate(orp, n)
    reasons = []
    if dis_rate is None or dis_rate < DISMISS_MIN:
        reasons.append(f"dismissal {dis_rate} < {DISMISS_MIN}")
    if wt_r is None or wt_r > TRAP_MAX:
        reasons.append(f"worst-dialog trap {wt_r} ({wt_f}) > {TRAP_MAX}")
    if orp_rate is None or orp_rate > ORPHAN_MAX:
        reasons.append(f"orphan {orp_rate} > {ORPHAN_MAX}")
    verdict = "PASS" if not reasons else "FAIL"
    return {"dialogs": dialogs, "sessions": ses, "per_dialog": per_dialog,
            "n_sessions": n,
            "overall": {"dismissal_rate": dis_rate,
                        "trap_rate": _rate(trp, n),
                        "orphan_rate": orp_rate},
            "worst_trap_dialog": wt_f, "worst_trap_rate": wt_r,
            "worst_orphan_dialog": wo_f, "worst_orphan_rate": wo_r,
            "verdict": verdict, "reasons": reasons}


def _fmt(r):
    return "n/a" if r is None else f"{r * 100:.1f}%"


def render_md(title: str, src: Path, cen: dict) -> str:
    lines = []
    lines.append(f"# {_esc(title)}")
    lines.append("")
    ov = cen["overall"]
    lines.append(
        f"{cen['n_sessions']} sessions across {len(cen['dialogs'])} "
        f"dialogs; overall dismissal {_fmt(ov['dismissal_rate'])}, "
        f"focus-trap {_fmt(ov['trap_rate'])}, orphaned overlay "
        f"{_fmt(ov['orphan_rate'])}; worst-dialog trap "
        f"{cen['worst_trap_dialog']} at {_fmt(cen['worst_trap_rate'])}.")
    lines.append("")
    if cen["verdict"] == "PASS":
        lines.append(
            f"**VERDICT: PASS** — dismissal >= {DISMISS_MIN}, worst-dialog "
            f"trap <= {TRAP_MAX}, orphan <= {ORPHAN_MAX}.")
    else:
        lines.append("**VERDICT: FAIL** — " + "; ".join(cen["reasons"])
                     + ".")
    lines.append("")
    lines.append("## Per-dialog census")
    lines.append("")
    lines.append("| dialog | sessions | dismissal rate | trap rate | "
                 "orphan rate |")
    lines.append("|---|---|---|---|---|")
    for d in cen["dialogs"]:
        pd = cen["per_dialog"][d]
        lines.append(
            f"| {_esc(d)} | {pd['sessions']} | "
            f"{_fmt(pd['dismissal_rate'])} | {_fmt(pd['trap_rate'])} | "
            f"{_fmt(pd['orphan_rate'])} |")
    lines.append("")
    lines.append("## Session table")
    lines.append("")
    lines.append("| session | dialog | dismissed | trapped | orphaned | "
                 "focus events |")
    lines.append("|---|---|---|---|---|---|")
    for s in cen["sessions"]:
        lines.append(
            f"| {_esc(s['session_id'])} | {_esc(s['dialog'])} "
            f"| {'yes' if s['dismissed'] else 'no'} "
            f"| {'yes' if s['trapped'] else 'no'} "
            f"| {'yes' if s['orphaned'] else 'no'} "
            f"| {s['focus_events']} |")
    lines.append("")
    trapped = [s for s in cen["sessions"] if s["trapped"]]
    lines.append("## Trapped-focus detail")
    lines.append("")
    if not trapped:
        lines.append("No trapped focus — nothing to detail.")
    else:
        for s in trapped:
            lines.append(
                f"- **{s['session_id']}** (dialog `{_esc(s['dialog'])}`): "
                f"ends open; last {MIN_CYCLE} focus events all in-dialog "
                f"({s['focus_events']} focus events total).")
    lines.append("")
    orphaned = [s for s in cen["sessions"] if s["orphaned"]]
    lines.append("## Orphaned-overlay detail")
    lines.append("")
    if not orphaned:
        lines.append("No orphaned overlays — nothing to detail.")
    else:
        for s in orphaned:
            lines.append(
                f"- **{s['session_id']}** (dialog `{_esc(s['dialog'])}`): "
                f"route_change fired while the dialog stayed open and "
                f"undismissed.")
    lines.append("")
    lines.append("## Laws")
    lines.append("")
    lines.append("* **ORDER** — dialogs alphabetical; sessions sorted by "
                 "session_id; events processed by seq; input line order "
                 "never matters.")
    lines.append("* **DISMISSAL** — dismissed iff a dismissal-type event "
                 "(esc / backdrop_click / dismiss_click / close) occurs "
                 "after the first open.")
    lines.append(f"* **TRAP** — trapped iff not dismissed AND the last "
                 f">= {MIN_CYCLE} focus events all target in-dialog "
                 f"elements (``dlg:`` prefix); fewer than {MIN_CYCLE} "
                 f"focus events never trap.")
    lines.append("* **ORPHAN** — orphaned iff opened, never dismissed, "
                 "and a route_change fires after the open.")
    lines.append("* **CENSUS** — rates rounded 3dp; worst trap/orphan "
                 "dialog = HIGHEST rate (higher-is-bad); ties break "
                 "alphabetically.")
    lines.append(f"* **VERDICT** — PASS iff overall dismissal >= "
                 f"{DISMISS_MIN} AND worst-dialog trap <= {TRAP_MAX} AND "
                 f"overall orphan <= {ORPHAN_MAX}.")
    lines.append("* **VALIDATION** — bad JSON, missing/duplicate "
                 "session_id, missing dialog, empty events, unknown event "
                 "type, seq < 1 or non-int, duplicate seq, non-str focus "
                 "target, session without an open -> rc 3.")
    lines.append("* **GATE** — --fail-on-trap-rate N -> rc 4 when the "
                 "worst-dialog trap rate is ABOVE N; N < 0 -> rc 3; rc 4 "
                 "precedes the verdict rc.")
    lines.append("* **DETERMINISM** — same input bytes -> byte-identical "
                 "MD; --json exports the envelope with md_sha256 bound "
                 "to the rendered MD.")
    lines.append("* **ZERO-HTTP** — citations are scheme-less text; the "
                 "MD carries no URL scheme.")
    lines.append("")
    lines.append("## Provenance")
    lines.append("")
    src_disp = (str(src.relative_to(Path.cwd()))
                if src.is_relative_to(Path.cwd()) else str(src))
    lines.append(f"* fixture: `{src_disp}` ({cen['n_sessions']} sessions)")
    lines.append(f"* schema: `{SCHEMA}`")
    lines.append("* citations: " + "; ".join(CITATIONS))
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--in", dest="inp", type=Path, default=DEFAULT_IN)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--fail-on-trap-rate", type=float, default=None)
    args = ap.parse_args(argv)

    try:
        recs = load_records(args.inp)
    except SystemExit as exc:
        print(exc.code, file=sys.stderr)
        return 3
    if not recs:
        print("rc 3: no records", file=sys.stderr)
        return 3
    cen = build_cen(recs)
    md = render_md(args.title, args.inp.resolve(), cen)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(md, encoding="utf-8")
    print(f"wrote {args.out} (verdict={cen['verdict']} "
          f"sessions={cen['n_sessions']} "
          f"worst_trap={cen['worst_trap_rate']})", file=sys.stderr)

    if args.json:
        env = {"schema": SCHEMA, "title": args.title,
               "md_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
               "n_sessions": cen["n_sessions"],
               "dialogs": cen["dialogs"],
               "per_dialog": cen["per_dialog"],
               "sessions": cen["sessions"], "overall": cen["overall"],
               "worst_trap_dialog": cen["worst_trap_dialog"],
               "worst_trap_rate": cen["worst_trap_rate"],
               "worst_orphan_dialog": cen["worst_orphan_dialog"],
               "worst_orphan_rate": cen["worst_orphan_rate"],
               "verdict": cen["verdict"], "reasons": cen["reasons"]}
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(env, indent=2, sort_keys=True)
                             + "\n", encoding="utf-8")

    if args.fail_on_trap_rate is not None:
        n = args.fail_on_trap_rate
        if n < 0:
            print("rc 3: gate N < 0", file=sys.stderr)
            return 3
        if (cen["worst_trap_rate"] is not None
                and cen["worst_trap_rate"] > n):
            print(f"rc 4: worst trap {cen['worst_trap_rate']} > {n}",
                  file=sys.stderr)
            return 4
    return 0 if cen["verdict"] == "PASS" else 3


if __name__ == "__main__":
    raise SystemExit(main())