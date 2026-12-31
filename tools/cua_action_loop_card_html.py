#!/usr/bin/env python3
"""Wave 268 — CUA agent-browser action-loop detector card (JSONL -> HTML, pure stdlib).

Reads JSONL rows {"traj": str, "step": int, "action": str, "target": str}
(one DOM action per step of a synthetic computer-use trajectory), detects
repeated action cycles per trajectory, and renders a zero-CDN inline-SVG
card: verdict banner + summary stats + horizontal cycle-ratio bars +
per-trajectory table (steps, best period, cycle ratio, repeated positions,
cyclic) + pinned html_sha256.

Cycle law (all exact Fractions, deterministic, no timestamps):
- Records group by traj; a trajectory's steps must be exactly 1..n after
  sorting (contiguity law; duplicates/gaps/non-ints are bad_step).
- tuple_i = (action_i, target_i) at sorted step i.
- For each period p in 1..min(--max-period 6, n // 2):
      cycle_ratio(p) = #{ i in 0..n-p-1 : tuple_i == tuple_{i+p} } / (n - p)
- best_p = argmax cycle_ratio, ties -> SMALLEST p; best_p stays None when
  n < 2 (short-trajectory law: one step cannot loop; ratio 0.0).
- A trajectory is CYCLIC when best_ratio >= --min-cycle-ratio (default
  "0.75") INCLUSIVE — the DOM action sequence repeats itself at that
  period at least that often (the "agent stuck in a loop" detector).
- Gate: cyclic trajectory rate <= --max-cycle-rate (default "0.5")
  INCLUSIVE, else rc 3 (breach); rc 4 with --fail-on-verdict.

Structural failures (rc 2, one code): bad_name, bad_json, bad_record,
bad_traj, bad_step, bad_action, bad_target, bad_rows, bad_max_records,
bad_title, bad_max_period, bad_min_cycle_ratio, bad_max_cycle_rate.

Exit codes: 0 clean (no cycles) / 1 PASS with findings / 2 structural /
3 gate breach (cyclic rate above max) / 4 breach with --fail-on-verdict.

BOM prefix (utf-8-sig read), html.escape text, record-order invariant
(grouped + sorted by step), zero-CDN inline SVG, no external assets.

Sources (search_hub web 2026-12-22): docs.promptise.com "Catch an AI Agent
Stuck Repeating the Same Tool Call"; blog.gerardbeckerleg.com "AutoGPT
stuck repeating the same task loop"; arxiv.org/html/2605.18747 "Code as
Agent Harness"; arxiv.org/html/2609.32600v1 (1CUA-SWE browser benchmark);
github.com/zed-industries/zed/issues/58884 (agent infinite-loop report).

Usage:
  python3 cua_action_loop_card_html.py --jsonl cua_action_loop_card_example.jsonl \
      --out runs/cua-action-loop/card.html
"""

import argparse
import hashlib
import html
import json
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from pathlib import Path

PREFIX = "aal"
BOM = "\ufeff"
BAR_COLOR = "#2563eb"
HOTSPOT_COLOR = "#dc2626"
GRID_COLOR = "#e2e8f0"
TEXT_COLOR = "#0f172a"
MUTED_COLOR = "#64748b"
INK_BG = "#ffffff"
PAGE_BG = "#f1f5f9"
BANNER_PASS = "#16a34a"
BANNER_FAIL = "#dc2626"
BANNER_WARN = "#d97706"
MAX_RECORDS = 400
DEFAULT_MAX_PERIOD = 6
DEFAULT_MIN_CYCLE_RATIO = "0.75"
DEFAULT_MAX_CYCLE_RATE = "0.5"


class Structural(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code = code
        self.detail = detail


def _dec(fr):
    d = Decimal(fr.numerator) / Decimal(fr.denominator)
    return str(d.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_records(path):
    """Read JSONL rows; every law violation raises Structural."""
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except OSError:
        raise Structural("bad_name", str(path))
    recs = []
    for lineno, line in enumerate(raw.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            raise Structural("bad_json", "line %d" % lineno)
        if not isinstance(rec, dict):
            raise Structural("bad_record", "line %d" % lineno)
        traj = rec.get("traj")
        if not isinstance(traj, str) or not traj.strip():
            raise Structural("bad_traj", "line %d" % lineno)
        step = rec.get("step")
        if isinstance(step, bool) or not isinstance(step, int):
            raise Structural("bad_step", "line %d" % lineno)
        if step < 1:
            raise Structural("bad_step", "line %d %s" % (lineno, step))
        action = rec.get("action")
        if not isinstance(action, str) or not action.strip():
            raise Structural("bad_action", "line %d" % lineno)
        target = rec.get("target")
        if not isinstance(target, str) or not target.strip():
            raise Structural("bad_target", "line %d" % lineno)
        recs.append({"traj": traj.strip(), "step": step,
                     "action": action.strip(), "target": target.strip()})
    if not recs:
        raise Structural("bad_rows")
    if len(recs) > MAX_RECORDS:
        raise Structural("bad_max_records", str(len(recs)))
    return recs


def group_trajs(recs):
    """Group records by traj, sort by step, enforce contiguity 1..n."""
    trajs = {}
    for r in recs:
        trajs.setdefault(r["traj"], []).append(r)
    out = {}
    for t, rows in trajs.items():
        rows.sort(key=lambda r: r["step"])
        for expect, r in enumerate(rows, start=1):
            if r["step"] != expect:
                raise Structural("bad_step", "%s expected %d got %d" % (t, expect, r["step"]))
        out[t] = rows
    return out


def analyze(trajs, max_period, min_ratio, max_rate):
    """Period scan per trajectory; exact Fraction ratios; deterministic."""
    rows = []
    for t in sorted(trajs):
        seq = trajs[t]
        n = len(seq)
        tup = [(r["action"], r["target"]) for r in seq]
        p_hi = min(max_period, n // 2)
        best_p = None
        best_rep = 0
        best_ratio = Fraction(0)
        for p in range(1, p_hi + 1):
            rep = sum(1 for i in range(n - p) if tup[i] == tup[i + p])
            ratio = Fraction(rep, n - p)
            if best_p is None or ratio > best_ratio:
                best_p, best_rep, best_ratio = p, rep, ratio
        cyclic = best_p is not None and best_ratio >= min_ratio
        rows.append({"traj": t, "steps": n, "best_p": best_p,
                     "ratio": best_ratio, "repeats": best_rep, "cyclic": cyclic})
    rows.sort(key=lambda r: (-r["ratio"], r["traj"]))
    n_traj = len(rows)
    cyclic_n = sum(1 for r in rows if r["cyclic"])
    rate = Fraction(cyclic_n, n_traj)
    gate_passed = rate <= max_rate
    findings = ["cycles"] if cyclic_n else []
    return {"rows": rows, "rate": rate, "gate_passed": gate_passed,
            "findings": findings, "cyclic_n": cyclic_n, "worst": rows[0],
            "min_ratio": min_ratio, "max_rate": max_rate}


def render_html(env, a):
    rows = env["rows"]
    n_traj = len(rows)
    cyclic_n = env["cyclic_n"]
    rate = env["rate"]
    gate = env["gate_passed"]
    findings = env["findings"]
    verdict = "PASS" if gate else "FAIL"
    min_ratio_disp = html.escape(a.min_cycle_ratio)
    rate_disp = html.escape(a.max_cycle_rate)
    banner_color = BANNER_PASS if gate else BANNER_FAIL

    # --- SVG: horizontal cycle-ratio bars, one per trajectory -------------
    LW = 170.0
    PW = 480.0
    CW = 14.0
    GAP = 16.0
    CH = (CW + GAP) * max(1, len(rows)) + 26.0
    H = CH + 40.0
    parts = []
    parts.append('<svg xmlns="http://www.w3.org/2000/svg" width="%.1f" height="%.1f" '
                 'viewBox="0 0 %.1f %.1f" role="img">' % (LW + PW + 20.0, H, LW + PW + 20.0, H))
    parts.append('<rect width="100%%" height="100%%" fill="%s"/>' % PAGE_BG)
    parts.append('<text x="10.0" y="18" font-family="monospace" font-size="12" fill="%s">'
                 'cycle ratio per trajectory (bar = ratio on 0..1; dashed = min-cycle-ratio '
                 '%s; red = cyclic)</text>' % (MUTED_COLOR, min_ratio_disp))
    for i, r in enumerate(rows):
        y = 30.0 + i * (CW + GAP)
        parts.append('<text x="10.0" y="%.1f" font-family="monospace" font-size="11" '
                     'fill="%s">%s</text>' % (y + CW - 3.0, TEXT_COLOR, html.escape(r["traj"])))
        for g in range(1, 10):
            gx = LW + PW * g // 10
            parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" '
                         'stroke-width="1"/>' % (gx, y - 3.0, gx, y + CW + 3.0, GRID_COLOR))
        color = HOTSPOT_COLOR if r["cyclic"] else BAR_COLOR
        bw = Fraction(r["ratio"]) * PW
        parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"/>'
                     % (LW, y, float(bw), CW, color))
        p_disp = "&mdash;" if r["best_p"] is None else str(r["best_p"])
        label = "%s (p%s, rep %d)" % (_dec(r["ratio"]), p_disp, r["repeats"])
        if float(bw) > PW - 150.0:
            parts.append('<text x="%.1f" y="%.1f" font-family="monospace" font-size="11" '
                         'fill="#ffffff" text-anchor="end">%s</text>'
                         % (LW + float(bw) - 6.0, y + CW - 3.0, label))
        else:
            parts.append('<text x="%.1f" y="%.1f" font-family="monospace" font-size="11" '
                         'fill="%s">%s</text>'
                         % (LW + float(bw) + 6.0, y + CW - 3.0, TEXT_COLOR, label))
    gx = LW + float(min(Fraction(env["min_ratio"]), Fraction(1)) * PW)
    parts.append('<line x1="%.1f" y1="24.0" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1.5" '
                 'stroke-dasharray="4 3"/>' % (gx, gx, CH + 16.0, BANNER_WARN))
    parts.append('<text x="%.1f" y="27" font-family="monospace" font-size="10" fill="%s">'
                 'min %s</text>' % (min(gx + 4.0, LW + PW - 55.0), BANNER_WARN, min_ratio_disp))
    parts.append('</svg>')

    # --- table -------------------------------------------------------------
    table = ['<table><thead><tr><th scope="col">Trajectory</th><th scope="col">Steps</th>'
             '<th scope="col">Best period</th><th scope="col">Cycle ratio</th>'
             '<th scope="col">Repeated positions</th><th scope="col">Cyclic</th>'
             '</tr></thead><tbody>']
    for r in rows:
        p_disp = "&mdash;" if r["best_p"] is None else str(r["best_p"])
        table.append('<tr><th scope="row">%s</th><td>%d</td><td>%s</td><td>%s</td>'
                     '<td>%d</td><td>%s</td></tr>'
                     % (html.escape(r["traj"]), r["steps"], p_disp, _dec(r["ratio"]),
                        r["repeats"], "yes" if r["cyclic"] else "no"))
    table.append('</tbody></table>')

    # --- stats + banner + shell --------------------------------------------
    sha = None  # filled after {SHA} placeholder strip
    stats = [("n_trajectories", str(n_traj)),
             ("n_cyclic", str(cyclic_n)),
             ("max_cycle_rate", _dec(rate)),
             ("min_cycle_ratio", min_ratio_disp),
             ("gate_max_cycle_rate", rate_disp),
             ("findings", ", ".join(findings) if findings else "none"),
             ("html_sha256", "{SHA}")]
    stats_p = "<p>" + " | ".join("<strong>%s</strong> %s" % (k, html.escape(v))
                                 for k, v in stats) + "</p>"
    banner = ('<div class="banner" style="background:%s">%s &mdash; %d of %d trajectories '
              'cyclic (per-trajectory min cycle ratio %s inclusive; gate --max-cycle-rate '
              '%s, inclusive)</div>' % (banner_color, verdict, cyclic_n, n_traj,
                                        min_ratio_disp, rate_disp))

    card = []
    card.append("<!DOCTYPE html>")
    card.append('<html lang="en"><head><meta charset="utf-8"><title>%s</title><style>'
                % html.escape(a.title.strip()))
    card.append("body{background:%s;color:%s;font-family:monospace;margin:16px}"
                % (PAGE_BG, TEXT_COLOR))
    card.append(".banner{color:#ffffff;padding:10px 14px;font-size:14px;margin-bottom:12px}")
    card.append(".legend{font-size:11px;color:%s;margin:6px 0 12px}" % MUTED_COLOR)
    card.append("table{border-collapse:collapse;font-size:12px}"
                "th,td{border:1px solid %s;padding:4px 8px;text-align:left}"
                "th{background:%s}" % (GRID_COLOR, INK_BG))
    card.append("</style></head><body>")
    card.append("<h1>%s</h1>" % html.escape(a.title.strip()))
    card.append(banner)
    card.append('<div class="legend"><span style="color:%s">&#9632;</span> cycle &lt; min '
                '&nbsp; <span style="color:%s">&#9632;</span> cyclic (ratio &ge; min) '
                '&nbsp; <span style="color:%s">- -</span> min-cycle-ratio line</div>'
                % (BAR_COLOR, HOTSPOT_COLOR, BANNER_WARN))
    card.append(stats_p)
    card.append("".join(parts))
    card.append("".join(table))
    card.append("</body></html>")
    text = BOM + "\n".join(card) + "\n"
    sha = _sha(text.replace("{SHA}", ""))
    return text.replace("{SHA}", sha)


def _frac_or_none(raw):
    try:
        v = Fraction(raw)
    except (ValueError, ZeroDivisionError):
        return None
    return v if v >= 0 else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jsonl", required=True,
                    help="JSONL rows {traj, step, action, target}")
    ap.add_argument("--out", required=True, help="output HTML path")
    ap.add_argument("--max-period", default=str(DEFAULT_MAX_PERIOD),
                    help="max cycle period to test (default %d)" % DEFAULT_MAX_PERIOD)
    ap.add_argument("--min-cycle-ratio", default=DEFAULT_MIN_CYCLE_RATIO,
                    help="per-trajectory cyclic threshold, exact Fraction, INCLUSIVE "
                         "(default %s)" % DEFAULT_MIN_CYCLE_RATIO)
    ap.add_argument("--max-cycle-rate", default=DEFAULT_MAX_CYCLE_RATE,
                    help="gate on cyclic trajectory rate, INCLUSIVE (default %s)"
                         % DEFAULT_MAX_CYCLE_RATE)
    ap.add_argument("--title", default="CUA action-loop detector", help="card title")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="exit 4 instead of 3 on gate breach")
    args = ap.parse_args(argv)

    try:
        recs = load_records(Path(args.jsonl))
        trajs = group_trajs(recs)
    except Structural as exc:
        print("%s: rc=2 %s %s" % (PREFIX, exc.code, exc.detail))
        return 2

    try:
        max_period = int(args.max_period)
        if max_period < 1:
            raise ValueError(args.max_period)
    except ValueError:
        print("%s: rc=2 bad_max_period %s" % (PREFIX, args.max_period))
        return 2
    min_ratio = _frac_or_none(args.min_cycle_ratio)
    if min_ratio is None:
        print("%s: rc=2 bad_min_cycle_ratio %s" % (PREFIX, args.min_cycle_ratio))
        return 2
    max_rate = _frac_or_none(args.max_cycle_rate)
    if max_rate is None:
        print("%s: rc=2 bad_max_cycle_rate %s" % (PREFIX, args.max_cycle_rate))
        return 2
    if not args.title.strip():
        print("%s: rc=2 bad_title" % PREFIX)
        return 2

    env = analyze(trajs, max_period, min_ratio, max_rate)
    text = render_html(env, args)
    out = Path(args.out)
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    except OSError as exc:
        print("%s: rc=2 bad_name %s" % (PREFIX, exc))
        return 2

    rate = env["rate"]
    gate = env["gate_passed"]
    worst = env["worst"]
    rc = 0
    if env["findings"]:
        rc = 1
    if not gate:
        rc = 3
    if not gate and args.fail_on_verdict:
        rc = 4
    line = ("%s: rc=%d verdict=%s trajectories=%d cyclic=%d max_ratio=%s worst=%s"
            % (PREFIX, rc, "PASS" if gate else "FAIL", len(env["rows"]), env["cyclic_n"],
               _dec(worst["ratio"]), worst["traj"]))
    if env["findings"]:
        line += " findings=" + ",".join(env["findings"])
    print(line)
    return rc


if __name__ == "__main__":
    import sys
    sys.exit(main())
