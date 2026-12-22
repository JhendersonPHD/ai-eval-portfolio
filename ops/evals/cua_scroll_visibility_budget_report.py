#!/usr/bin/env python3
"""W283 — CUA scroll-to-target visibility budget report (JSONL -> MD).

Measures synthetic viewport SCROLL OVERSHOOT (pixels past the target on
each scroll gesture) and OFF-SCREEN CLICK ATTEMPTS (clicks landing
outside the viewport) across viewport sizes, then renders a Markdown
census plus a JSON envelope.

Laws (one per bullet, each pinned by a test):
  * ORDER — sizes alphabetical; records sorted by record_id; input line
    order never matters.
  * OVERSHOOT — an overshoot event is a scroll with ``overshoot_px > 0``;
    overshoot_rate = overshoot events / scroll events (3dp);
    mean_overshoot_px = sum(px) / scroll events, rounded 3dp (zero-gestures
    count in the denominator).
  * OFFSCREEN — offscreen_rate = off-screen clicks / clicks, rounded 3dp.
  * BUDGET — a size is within budget iff mean_overshoot_px <=
    OVERSHOOT_BUDGET_PX (120.0) AND offscreen_rate <= OFFSCREEN_MAX
    (0.25); boundaries land in the PASSING side.
  * VERDICT — PASS iff EVERY size is within budget; else FAIL with one
    reason per failed size-law (sizes alphabetical).
  * VALIDATION — bad JSON, missing/duplicate record_id, missing/non-str
    size, empty scrolls or clicks list, non-int (or bool) overshoot_px
    < 0, non-bool offscreen -> rc 3.
  * GATE — --fail-on-offscreen-rate N -> rc 4 when ANY size's
    offscreen_rate is ABOVE N; N < 0 -> rc 3; rc 4 precedes the verdict
    rc.
  * DETERMINISM — same input bytes -> byte-identical MD; --json exports
    the envelope with md_sha256 bound to the rendered MD.
  * ZERO-HTTP — citations are scheme-less text; the MD carries no URL
    scheme.

Usage:
  python3 ops/evals/cua_scroll_visibility_budget_report.py \
      [--in fixture.jsonl] [--out runs/.../report.md] \
      [--json runs/.../envelope.json] [--title T] \
      [--fail-on-offscreen-rate N]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_IN = ROOT / "ops" / "evals" / \
    "cua_scroll_visibility_budget_example.jsonl"
DEFAULT_OUT = ROOT / "runs" / "scroll-visibility-budget" / "report.md"
DEFAULT_TITLE = "CUA scroll-to-target visibility budget"
SCHEMA = "l3-portfolio/scroll-visibility-budget/v1"

OVERSHOOT_BUDGET_PX = 120.0
OFFSCREEN_MAX = 0.25

CITATIONS = [
    "www.smashingmagazine.com/2022/03/designing-better-infinite-scroll",
    "blog.openreplay.com/virtual-scrolling-high-performance-interfaces",
    "www.nngroup.com/articles/infinite-scrolling-tips",
    "kreya.app/blog/using-virtual-scrolling",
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
        rid = rec.get("record_id")
        size = rec.get("size")
        if not rid:
            raise SystemExit(f"rc 3: {path}:{ln} missing record_id")
        rid = str(rid)
        if rid in seen_ids:
            raise SystemExit(f"rc 3: {rid} duplicate record_id")
        seen_ids.add(rid)
        if not size or not isinstance(size, str):
            raise SystemExit(f"rc 3: {rid} size must be a non-empty str")
        scrolls = rec.get("scrolls")
        if not isinstance(scrolls, list) or not scrolls:
            raise SystemExit(f"rc 3: {rid} scrolls must be a non-empty "
                             "list")
        for i, s in enumerate(scrolls):
            px = s.get("overshoot_px") if isinstance(s, dict) else None
            if type(px) is not int or px < 0:
                raise SystemExit(f"rc 3: {rid} scrolls[{i}] overshoot_px "
                                 f"must be int >= 0, got {px!r}")
        clicks = rec.get("clicks")
        if not isinstance(clicks, list) or not clicks:
            raise SystemExit(f"rc 3: {rid} clicks must be a non-empty "
                             "list")
        for i, c in enumerate(clicks):
            off = c.get("offscreen") if isinstance(c, dict) else None
            if type(off) is not bool:
                raise SystemExit(f"rc 3: {rid} clicks[{i}] offscreen must "
                                 f"be bool, got {off!r}")
        recs.append({"record_id": rid, "size": size,
                     "scrolls": scrolls, "clicks": clicks})
    return recs


def score_record(rec: dict) -> dict:
    px = [s["overshoot_px"] for s in rec["scrolls"]]
    off = sum(1 for c in rec["clicks"] if c["offscreen"])
    return {"record_id": rec["record_id"], "size": rec["size"],
            "scroll_events": len(px),
            "overshoot_events": sum(1 for p in px if p > 0),
            "mean_overshoot_px": round(sum(px) / len(px), 3),
            "clicks": len(rec["clicks"]), "offscreen_clicks": off}


def build_cen(recs: list) -> dict:
    rs = [score_record(r) for r in recs]
    rs.sort(key=lambda r: r["record_id"])
    sizes = sorted({r["size"] for r in rs})
    per_size = {}
    for sz in sizes:
        group = [r for r in rs if r["size"] == sz]
        att = sum(r["scroll_events"] for r in group)
        ovh = sum(r["overshoot_events"] for r in group)
        clk = sum(r["clicks"] for r in group)
        off = sum(r["offscreen_clicks"] for r in group)
        px_sum = round(sum(r["mean_overshoot_px"] * r["scroll_events"]
                           for r in group), 3)
        mean_px = round(px_sum / att, 3) if att else None
        off_rate = _rate(off, clk)
        per_size[sz] = {
            "records": len(group), "scroll_events": att,
            "overshoot_events": ovh, "overshoot_rate": _rate(ovh, att),
            "mean_overshoot_px": mean_px,
            "clicks": clk, "offscreen_clicks": off,
            "offscreen_rate": off_rate,
            "within_budget": (mean_px is not None
                              and mean_px <= OVERSHOOT_BUDGET_PX
                              and off_rate is not None
                              and off_rate <= OFFSCREEN_MAX),
        }
    tot_att = sum(r["scroll_events"] for r in rs)
    tot_ovh = sum(r["overshoot_events"] for r in rs)
    tot_clk = sum(r["clicks"] for r in rs)
    tot_off = sum(r["offscreen_clicks"] for r in rs)
    tot_px = round(sum(r["mean_overshoot_px"] * r["scroll_events"]
                       for r in rs), 3)
    reasons = []
    for sz in sizes:  # alphabetical
        ps = per_size[sz]
        if not (ps["mean_overshoot_px"] is not None
                and ps["mean_overshoot_px"] <= OVERSHOOT_BUDGET_PX):
            reasons.append(f"{sz} mean overshoot "
                           f"{ps['mean_overshoot_px']} > "
                           f"{OVERSHOOT_BUDGET_PX}")
        if not (ps["offscreen_rate"] is not None
                and ps["offscreen_rate"] <= OFFSCREEN_MAX):
            reasons.append(f"{sz} offscreen {ps['offscreen_rate']} > "
                           f"{OFFSCREEN_MAX}")
    verdict = "PASS" if not reasons else "FAIL"
    return {"sizes": sizes, "records": rs, "per_size": per_size,
            "n_records": len(rs),
            "overall": {"scroll_events": tot_att,
                        "overshoot_events": tot_ovh,
                        "overshoot_rate": _rate(tot_ovh, tot_att),
                        "mean_overshoot_px": (round(tot_px / tot_att, 3)
                                              if tot_att else None),
                        "clicks": tot_clk, "offscreen_clicks": tot_off,
                        "offscreen_rate": _rate(tot_off, tot_clk)},
            "verdict": verdict, "reasons": reasons}


def _fmt(r):
    return "n/a" if r is None else f"{r * 100:.1f}%"


def _px(m):
    return "n/a" if m is None else f"{m:.3f}"


def render_md(title: str, src: Path, cen: dict) -> str:
    lines = []
    lines.append(f"# {_esc(title)}")
    lines.append("")
    ov = cen["overall"]
    lines.append(
        f"{cen['n_records']} records across {len(cen['sizes'])} sizes "
        f"({ov['scroll_events']} scroll events, {ov['clicks']} clicks); "
        f"overall overshoot rate {_fmt(ov['overshoot_rate'])}, mean "
        f"overshoot {_px(ov['mean_overshoot_px'])}px, off-screen click "
        f"rate {_fmt(ov['offscreen_rate'])}; budget "
        f"{OVERSHOOT_BUDGET_PX:.0f}px mean overshoot / "
        f"{OFFSCREEN_MAX * 100:.0f}% off-screen.")
    lines.append("")
    if cen["verdict"] == "PASS":
        lines.append(
            f"**VERDICT: PASS** — every size within the visibility "
            f"budget.")
    else:
        lines.append("**VERDICT: FAIL** — " + "; ".join(cen["reasons"])
                     + ".")
    lines.append("")
    lines.append("## Per-size census")
    lines.append("")
    lines.append("| size | records | scroll events | overshoot rate | "
                 "mean overshoot px | off-screen rate | within budget |")
    lines.append("|---|---|---|---|---|---|---|")
    for sz in cen["sizes"]:
        ps = cen["per_size"][sz]
        lines.append(
            f"| {_esc(sz)} | {ps['records']} | {ps['scroll_events']} "
            f"| {_fmt(ps['overshoot_rate'])} | {_px(ps['mean_overshoot_px'])} "
            f"| {_fmt(ps['offscreen_rate'])} "
            f"| {'yes' if ps['within_budget'] else 'NO'} |")
    lines.append("")
    lines.append("## Record table")
    lines.append("")
    lines.append("| record | size | scroll events | overshoot events | "
                 "mean overshoot px | clicks | off-screen clicks |")
    lines.append("|---|---|---|---|---|---|---|")
    for r in cen["records"]:
        lines.append(
            f"| {_esc(r['record_id'])} | {_esc(r['size'])} "
            f"| {r['scroll_events']} | {r['overshoot_events']} "
            f"| {_px(r['mean_overshoot_px'])} | {r['clicks']} "
            f"| {r['offscreen_clicks']} |")
    lines.append("")
    bad = [sz for sz in cen["sizes"]
           if not cen["per_size"][sz]["within_budget"]]
    lines.append("## Over-budget detail")
    lines.append("")
    if not bad:
        lines.append("Every size within budget — nothing to detail.")
    else:
        for sz in bad:
            ps = cen["per_size"][sz]
            lines.append(
                f"- **{_esc(sz)}**: mean overshoot "
                f"{_px(ps['mean_overshoot_px'])}px vs budget "
                f"{OVERSHOOT_BUDGET_PX:.0f}px; off-screen rate "
                f"{_fmt(ps['offscreen_rate'])} vs max "
                f"{OFFSCREEN_MAX * 100:.0f}% "
                f"({ps['offscreen_clicks']}/{ps['clicks']} clicks).")
    lines.append("")
    lines.append("## Laws")
    lines.append("")
    lines.append("* **ORDER** — sizes alphabetical; records sorted by "
                 "record_id; input line order never matters.")
    lines.append("* **OVERSHOOT** — overshoot event = scroll with "
                 "overshoot_px > 0; rate = events / scroll events (3dp); "
                 "mean = sum(px) / scroll events (zero gestures count in "
                 "the denominator), 3dp.")
    lines.append("* **OFFSCREEN** — offscreen_rate = off-screen clicks / "
                 "clicks, 3dp.")
    lines.append(f"* **BUDGET** — a size is within budget iff mean "
                 f"overshoot <= {OVERSHOOT_BUDGET_PX}px AND offscreen "
                 f"rate <= {OFFSCREEN_MAX}; boundaries land in the "
                 f"PASSING side.")
    lines.append("* **VERDICT** — PASS iff EVERY size is within budget; "
                 "else FAIL with one reason per failed size-law.")
    lines.append("* **VALIDATION** — bad JSON, missing/duplicate "
                 "record_id, missing/non-str size, empty scrolls or "
                 "clicks, non-int overshoot_px < 0, non-bool offscreen "
                 "-> rc 3.")
    lines.append("* **GATE** — --fail-on-offscreen-rate N -> rc 4 when "
                 "ANY size's offscreen rate is ABOVE N; N < 0 -> rc 3; "
                 "rc 4 precedes the verdict rc.")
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
    lines.append(f"* fixture: `{src_disp}` ({cen['n_records']} records)")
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
    ap.add_argument("--fail-on-offscreen-rate", type=float, default=None)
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
          f"records={cen['n_records']} "
          f"sizes={len(cen['sizes'])})", file=sys.stderr)

    if args.json:
        env = {"schema": SCHEMA, "title": args.title,
               "md_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
               "n_records": cen["n_records"], "sizes": cen["sizes"],
               "per_size": cen["per_size"], "records": cen["records"],
               "overall": cen["overall"], "verdict": cen["verdict"],
               "reasons": cen["reasons"]}
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(env, indent=2, sort_keys=True)
                             + "\n", encoding="utf-8")

    if args.fail_on_offscreen_rate is not None:
        n = args.fail_on_offscreen_rate
        if n < 0:
            print("rc 3: gate N < 0", file=sys.stderr)
            return 3
        worst_sz, worst_r = None, None
        for sz in cen["sizes"]:
            r = cen["per_size"][sz]["offscreen_rate"]
            if r is not None and (worst_r is None or r > worst_r):
                worst_sz, worst_r = sz, r
        if worst_r is not None and worst_r > n:
            print(f"rc 4: {worst_sz} offscreen {worst_r} > {n}",
                  file=sys.stderr)
            return 4
    return 0 if cen["verdict"] == "PASS" else 3


if __name__ == "__main__":
    raise SystemExit(main())