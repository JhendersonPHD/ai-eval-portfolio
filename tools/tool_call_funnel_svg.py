#!/usr/bin/env python3
"""tool_call_funnel_svg.py — agent tool-call failure funnel SVG CLI (JSON->HTML).

Schema l3-portfolio/tool-call-funnel/v1. Input JSON document:

    {
      "title": "...",                  # optional, default below
      "stages": [                      # EXPLICIT mode (seed/n_sessions ignored)
        {"name": "sessions_start", "count": 1000},
        {"name": "tool_selected",  "count": 820}
      ],
      "seed": 20261221,                # SYNTHETIC mode needs BOTH of these
      "n_sessions": 1000
    }

SYNTHETIC law: deterministic 6-stage agent tool-use funnel
(sessions_start -> tool_selected -> args_built -> tool_invoked ->
tool_succeeded -> task_completed). Head = n_sessions; every transition
survives with p = random.Random(seed).uniform(0.55, 0.92), count =
int(prev * p) — non-increasing BY CONSTRUCTION (int floor, p < 1).
EXPLICIT mode: >= 2 stages, names non-empty strings, counts int >= 0.

LAWS (pinned by test_tool_call_funnel_svg_pins.py at the repo root):
  FUNNEL LAW     counts non-increasing; an increase is violation
                 funnel_increase (fail-closed, rc 2).
  HEAD LAW       counts[0] > 0 (share-of-head is undefined otherwise);
                 violation zero_head.
  SHARE LAW      share_pct = count / head * 100, 1dp.
  DROP LAW       drop_from_prev = count[i-1] - count[i] (>= 0);
                 drop_pct = drop / count[i-1] * 100, 1dp; when the
                 previous stage is already 0 the drop is 0 and
                 drop_pct = 0.0 (never 0/0).
  COMPLETION LAW completion_pct = counts[-1] / head * 100, 1dp.
  ZERO-COUNT LAW a zero-count stage renders a centred 3px dashed stub
                 plus its "0" label — never an invisible band (w194
                 zero-bin precedent).
  COUNT-ON-EVERY-BAND law every band carries a numeric count label;
                 the right rail repeats name + count + share, and every
                 transition shows "-<drop> (<drop_pct>%)" — words and
                 numbers, never colour-only (WCAG).
  RAMP LAW       band fill = mix(#161b22, #3fb950, share_of_head) so
                 depth of colour encodes retention (w281 mix() precedent).
  TRAPEZOID LAW  stage i is a centred trapezoid from width(head-scaled
                 count[i]) to width(head-scaled count[i+1]); the LAST
                 band is a rectangle (its own width) — no fake taper.
  ZERO-CDN LAW   one .tcf-scoped inline <style>, no <script>/<link>/
                 @import/src=; xmlns on the <svg> is the only URI.
  A11Y LAW       svg role="img" + numeric-only aria-label + <title>
                 + <desc>; visually-hidden mirror table (caption,
                 scope="col" headers, scope="row" per stage, tfoot with
                 head / completion / completion rate / stage count).
  DETERMINISM    no clock, no hostname; byte-identical output for
                 identical input (same-seed synthetic included).
  RC LAW         0 clean; 2 for any named violation: bad_json,
                 not_object, bad_title, bad_stages, empty_stages,
                 too_few_stages, bad_stage, bad_stage_name, bad_count,
                 funnel_increase, zero_head, synthetic_incomplete,
                 bad_seed, bad_n_sessions, io.
  ATOMIC LAW     --out writes via tmp + os.replace and prints a receipt
                 line; --json emits the payload; bare invocation prints
                 the snippet.

Home-agnostic: laws referenced by wave number only, no absolute paths
(str(Path.home()) wording per the w100 leak scanner).
"""
from __future__ import annotations

import argparse
import html
import json
import os
import random
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/tool-call-funnel/v1"
DEFAULT_TITLE = "Agent tool-call failure funnel"

STAGE_NAMES = (
    "sessions_start",
    "tool_selected",
    "args_built",
    "tool_invoked",
    "tool_succeeded",
    "task_completed",
)

W = 720
ML, MR, MT, MB = 40, 16, 56, 24
PLOT_W = 380
STAGE_H = 52
BAND_GAP = 6

BASE_RGB = (0x16, 0x1B, 0x22)  # #161b22 — zero share
PEAK_RGB = (0x3F, 0xB9, 0x50)  # #3fb950 — full retention
PANEL = "#0d1117"
AXIS = "#30363d"
STUB_STROKE = "#30363d"
TEXT = "#e6edf3"
LABEL = "#c9d1d9"
MUTED = "#8b949e"
RAIL_X = ML + PLOT_W + 16  # right label rail


def fail(kind: str, detail: str) -> None:
    print(f"tcf: {kind}: {detail}", file=sys.stderr)
    raise SystemExit(2)


def mix(t: float) -> str:
    """Linear #161b22 -> #3fb950 blend at intensity t in [0,1], exact hex."""
    r, g, b = (round(a + (z - a) * t) for a, z in zip(BASE_RGB, PEAK_RGB))
    return f"#{r:02x}{g:02x}{b:02x}"


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _finite(v) -> bool:
    return _is_num(v) and v == v and v not in (float("inf"), float("-inf"))


def _check_count(v, where: str) -> int:
    if not _finite(v) or v < 0 or int(v) != v:
        fail("bad_count", f"{where} must be an int >= 0, got {v!r}")
    return int(v)


def synth_funnel(seed: int, n_sessions: int) -> list:
    """Deterministic seeded survival curve (law: SYNTHETIC)."""
    rng = random.Random(seed)
    counts = [n_sessions]
    for _ in range(len(STAGE_NAMES) - 1):
        p = rng.uniform(0.55, 0.92)
        counts.append(int(counts[-1] * p))
    return [{"name": name, "count": c} for name, c in zip(STAGE_NAMES, counts)]


def validate(payload, title_override=None):
    """Return (title, stages, mode). Fail-closed with named kinds."""
    if not isinstance(payload, dict):
        fail("not_object", f"top-level JSON must be an object, got {type(payload).__name__}")
    title = payload.get("title", DEFAULT_TITLE)
    if not isinstance(title, str) or not title.strip():
        fail("bad_title", f"title must be a non-empty string, got {title!r}")
    if title_override is not None:
        if not isinstance(title_override, str) or not title_override.strip():
            fail("bad_title", f"--title must be a non-empty string, got {title_override!r}")
        title = title_override

    if "stages" in payload:
        stages = payload["stages"]
        if not isinstance(stages, list):
            fail("bad_stages", f"stages must be a list, got {type(stages).__name__}")
        if not stages:
            fail("empty_stages", "stages is empty and no seed/n_sessions given")
        out = []
        for i, s in enumerate(stages):
            if not isinstance(s, dict) or "name" not in s or "count" not in s:
                fail("bad_stage", f"stages[{i}] must be an object with name and count")
            name = s["name"]
            if not isinstance(name, str) or not name.strip():
                fail("bad_stage_name", f"stages[{i}].name must be a non-empty string, got {name!r}")
            count = _check_count(s["count"], f"stages[{i}].count")
            if out and count > out[-1]["count"]:
                fail("funnel_increase",
                     f"stages[{i}].count {count} exceeds previous {out[-1]['count']} "
                     f"(funnel law: counts non-increasing)")
            out.append({"name": name, "count": count})
        if len(out) < 2:
            fail("too_few_stages", f"a funnel needs >= 2 stages, got {len(out)}")
        if out[0]["count"] == 0:
            fail("zero_head", "counts[0] is 0; share-of-head is undefined")
        return title, out, "explicit"

    has_seed = "seed" in payload
    has_n = "n_sessions" in payload
    if not (has_seed or has_n):
        fail("empty_stages", "no stages and no seed/n_sessions")
    if not (has_seed and has_n):
        fail("synthetic_incomplete",
             f"synthetic mode needs BOTH seed and n_sessions (have "
             f"{'seed' if has_seed else 'n_sessions'})")
    seed = payload["seed"]
    if not _is_num(seed) or int(seed) != seed or seed < 0:
        fail("bad_seed", f"seed must be int >= 0, got {seed!r}")
    n = payload["n_sessions"]
    if not _is_num(n) or int(n) != n or n < 1:
        fail("bad_n_sessions", f"n_sessions must be int >= 1, got {n!r}")
    return title, synth_funnel(int(seed), int(n)), "synthetic"


def summarize(stages: list) -> dict:
    """SHARE/DROP/COMPLETION laws; rows carry every rendered number."""
    head = stages[0]["count"]
    rows = []
    for i, s in enumerate(stages):
        c = s["count"]
        prev = stages[i - 1]["count"] if i else c
        drop = prev - c
        drop_pct = (drop / prev * 100.0) if prev else 0.0
        rows.append({
            "name": s["name"],
            "count": c,
            "share_pct": round(c / head * 100.0, 1),
            "drop_from_prev": drop,
            "drop_pct": round(drop_pct, 1),
        })
    return {
        "stages": rows,
        "head": head,
        "tail": rows[-1]["count"],
        "completion_pct": round(rows[-1]["count"] / head * 100.0, 1),
        "n_stages": len(rows),
    }


def render(title: str, st: dict) -> str:
    rows = st["stages"]
    n = st["n_stages"]
    head = st["head"]
    esc = html.escape
    cx = ML + PLOT_W / 2.0
    height = MT + n * STAGE_H + MB

    parts = []
    parts.append('<div class="tcf">')
    parts.append("<style>.tcf{background:%s;color:%s;font:14px system-ui,sans-serif;"
                 "padding:12px;border:1px solid %s;border-radius:8px}"
                 ".tcf svg{width:100%%;height:auto;display:block}"
                 ".tcf-stats{color:%s;margin:2px 0 8px;font-size:13px}"
                 ".tcf-sr{position:absolute;width:1px;height:1px;overflow:hidden;"
                 "clip:rect(0 0 0 0);white-space:nowrap;border:0}"
                 "@media print{.tcf{background:#fff;color:#111;"
                 "print-color-adjust:exact;-webkit-print-color-adjust:exact}}</style>"
                 % (PANEL, TEXT, AXIS, LABEL))
    parts.append(
        '<p class="tcf-stats">stages %d &middot; head %d &middot; completion %d '
        "(%.1f%%)</p>" % (n, head, st["tail"], st["completion_pct"]))

    aria = ("%d stages; head %d; completion %d; completion pct %.1f"
            % (n, head, st["tail"], st["completion_pct"]))
    parts.append(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" role="img" '
        'aria-label="%s">' % (W, height, esc(aria)))
    parts.append("<title>%s</title>" % esc(title))
    parts.append(
        "<desc>Funnel of %d stages tracking %d agent sessions through tool-call "
        "drop-off. Completion: %d sessions (%.1f%% of head).</desc>"
        % (n, head, st["tail"], st["completion_pct"]))
    parts.append('<rect x="0" y="0" width="%d" height="%d" fill="%s"/>' % (W, height, PANEL))
    parts.append('<text x="%d" y="26" fill="%s" font-size="15" font-weight="bold">%s</text>'
                 % (ML, TEXT, esc(f"{title} — tool-call failure funnel")))

    for i, row in enumerate(rows):
        c = row["count"]
        y = MT + i * STAGE_H
        yb = y + STAGE_H - BAND_GAP
        ymid = (y + yb) / 2.0
        next_c = rows[i + 1]["count"] if i + 1 < n else c
        top_w = PLOT_W * c / head
        bot_w = PLOT_W * next_c / head
        if c == 0:
            # ZERO-COUNT LAW: centred dashed stub + "0" label, never invisible
            parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" '
                         'stroke-width="3" stroke-dasharray="4 3"/>'
                         % (cx - 30, ymid, cx + 30, ymid, STUB_STROKE))
            parts.append('<text x="%.1f" y="%.1f" fill="%s" font-size="12" '
                         'font-weight="bold" text-anchor="middle">0</text>'
                         % (cx, ymid - 6, MUTED))
        else:
            # TRAPEZOID LAW + RAMP LAW (fill intensity = share of head)
            parts.append('<polygon points="%.1f,%.1f %.1f,%.1f %.1f,%.1f %.1f,%.1f" '
                         'fill="%s"/>'
                         % (cx - top_w / 2, y, cx + top_w / 2, y,
                            cx + bot_w / 2, yb, cx - bot_w / 2, yb,
                            mix(c / head)))
            parts.append('<text x="%.1f" y="%.1f" fill="%s" font-size="12" '
                         'font-weight="bold" text-anchor="middle">%d</text>'
                         % (cx, ymid + 4, TEXT, c))
        # right rail: name + count + share (COUNT-ON-EVERY-BAND law)
        parts.append('<text x="%d" y="%.1f" fill="%s" font-size="12">%s</text>'
                     % (RAIL_X, ymid - 6, LABEL, esc(row["name"])))
        parts.append('<text x="%d" y="%.1f" fill="%s" font-size="11">%d &middot; %.1f%% '
                     "of head</text>"
                     % (RAIL_X, ymid + 10, TEXT, c, row["share_pct"]))
        if i:
            parts.append('<text x="%d" y="%.1f" fill="%s" font-size="11">&minus;%d '
                         "(%.1f%%)</text>"
                         % (RAIL_X, ymid + 24, MUTED,
                            row["drop_from_prev"], row["drop_pct"]))
    parts.append("</svg>")

    # visually-hidden a11y mirror table
    parts.append('<table class="tcf-sr"><caption>Tool-call funnel data for %s</caption>'
                 % esc(title))
    parts.append('<thead><tr><th scope="col">Stage</th><th scope="col">Count</th>'
                 '<th scope="col">Share of head</th><th scope="col">Drop from '
                 'previous</th><th scope="col">Drop %</th></tr></thead>')
    parts.append("<tbody>")
    for row in rows:
        parts.append('<tr><th scope="row">%s</th><td>%d</td><td>%.1f%%</td>'
                     "<td>%d</td><td>%.1f%%</td></tr>"
                     % (esc(row["name"]), row["count"], row["share_pct"],
                        row["drop_from_prev"], row["drop_pct"]))
    parts.append("</tbody>")
    parts.append("<tfoot>")
    parts.append('<tr><th scope="row">Head count</th><td>%d</td></tr>' % head)
    parts.append('<tr><th scope="row">Completion count</th><td>%d</td></tr>' % st["tail"])
    parts.append('<tr><th scope="row">Completion rate</th><td>%.1f%%</td></tr>'
                 % st["completion_pct"])
    parts.append('<tr><th scope="row">Stages</th><td>%d</td></tr>' % n)
    parts.append("</tfoot></table></div>")
    return "\n".join(parts) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="agent tool-call drop-off counts -> dark-theme inline-SVG "
                    "funnel HTML snippet")
    ap.add_argument("input", help="JSON document (schema %s)" % SCHEMA)
    ap.add_argument("--out", help="write snippet here (atomic) + receipt on stdout")
    ap.add_argument("--json", action="store_true", help="payload-only JSON on stdout")
    ap.add_argument("--title", help="override document title")
    args = ap.parse_args(argv)

    p = Path(args.input)
    try:
        raw = p.read_text(encoding="utf-8")
    except OSError as e:
        fail("io", f"cannot read {p}: {e}")
    try:
        payload = json.loads(raw)
    except ValueError as e:
        fail("bad_json", f"{p.name}: {e}")

    title, stages, mode = validate(payload, title_override=args.title)
    st = summarize(stages)
    frag = render(title, st)

    if args.json:
        payload_out = {
            "schema": SCHEMA,
            "title": title,
            "mode": mode,
            "head": st["head"],
            "tail": st["tail"],
            "completion_pct": st["completion_pct"],
            "n_stages": st["n_stages"],
            "stages": st["stages"],
            "bytes": len(frag.encode("utf-8")),
        }
        print(json.dumps(payload_out, indent=2))
        return 0

    if args.out:
        out = Path(args.out)
        tmp = out.with_suffix(out.suffix + ".tmp")
        tmp.write_text(frag, encoding="utf-8")
        os.replace(tmp, out)
        print(f"wrote {out} ({len(frag.encode('utf-8'))} bytes)")
        return 0

    sys.stdout.write(frag)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
