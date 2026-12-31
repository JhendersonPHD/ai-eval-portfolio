#!/usr/bin/env python3
"""pass@k MEAN CURVE + 95% CONFIDENCE BAND + elbow k* report (JSON -> SVG).

Deepened successor of ``pass_at_k_curve_svg.py`` (wave 188): same unbiased
Chen et al. estimator law and the same contributing-problem mean law, plus
three new pins-able features:

1. CONFIDENCE BAND — per k, ``se = sample_stdev(contributor pass@k percents)
   / sqrt(N)`` and the band is ``clip(mean +/- 1.96*se, 0, 100)``. With N < 2
   contributors the sample stdev is undefined, so SE = 0.0 and the band
   degenerates to the mean line (law, not crash). The band polygon is drawn
   only when ``max_k >= 2``.
2. ELBOW k* — the LARGEST k >= 2 whose marginal gain
   ``mean(k) - mean(k-1)`` is >= the threshold (percentage points, CLI
   ``--elbow``, default 1.0). Non-monotonic gains are honoured: the LAST
   qualifying k wins, not the first. No qualifying k -> ``elbow_k`` null and
   no marker.
3. ``--check DIR`` drift mode — regenerate into a temp dir and compare
   sha256 of all three artefacts AND every ``ARTIFACT_METADATA_FIELDS``
   field (present + non-null + live-vs-fresh equality).

Input law (identical to wave 188): ``{"problems": [{"name": str,
"outcomes": [0|1, ...]}, ...]}`` or a bare list. Per-problem the unbiased
estimator ``pass@k = 1 - C(n-c, k) / C(n, k)`` (exact integer math); the
aggregate mean at k averages every problem with ``n_trials >= k``
(contributing-problem law), in percent, rounded to 4 places.

Committed artefacts never leak the private absolute root: the envelope's
``input`` field is spelled repo-root-relative (wave-100 leak law).

Outputs (``--out`` dir, default ``runs/pass-at-k-confidence``):
``pass_at_k_confidence.svg`` + ``index.html`` (offline zero-CDN wrapper) +
``results.json`` (envelope). ``--json`` also prints the envelope to stdout.

RC LAW: 0 clean / 1 unreadable input or ``--check`` drift / 2 violations
(parse violations, or ``--elbow`` outside [0, 100] / NaN — which writes no
artefacts).

Usage:
    python3 tools/pass_at_k_confidence_svg.py                       # dogfood
    python3 tools/pass_at_k_confidence_svg.py --check runs/pass-at-k-confidence
    python3 tools/pass_at_k_confidence_svg.py --json --elbow 2.0
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/pass-at-k-confidence/v1"

# geometry (parity with wave 188)
W, ML, MR, MT, PH = 900, 56, 24, 56, 280
PW = W - ML - MR

BG, PANEL, GRID, TEXT, MUTED, ACCENT = (
    "#0d1117", "#161b22", "#30363d", "#e6edf3", "#8b949e", "#58a6ff")
PALETTE = ["#f78166", "#d29922", "#3fb950", "#bc8cff", "#39c5cf",
           "#db61a2", "#79c0ff", "#ffa198"]
ELBOW_COLOR = "#d29922"
Y_TICKS = [0, 25, 50, 75, 100]

CI_Z = 1.96
ELBOW_DEFAULT = 1.0

SVG_NAME = "pass_at_k_confidence.svg"
HTML_NAME = "index.html"
JSON_NAME = "results.json"

DEFAULT_TITLE = "Eval pass@k confidence bands"
DEFAULT_INPUT = Path(__file__).resolve().parent / "pass_at_k_confidence_example.json"
DEFAULT_OUT = Path("runs/pass-at-k-confidence")

REPO_ROOT = Path(__file__).resolve().parent.parent

ARTIFACT_METADATA_FIELDS = (
    "schema", "title", "input", "n_problems", "total_trials",
    "mean_pass_at_1", "max_k", "elbow_k", "ci_z",
)


def relocatable(path: Path) -> str:
    """Repo-root-relative spelling when the path is inside the repo.

    Committed artefacts must not leak the private absolute root (wave-100
    leak pin), and ``--check`` sha256 comparison stays exact because both
    sides spell the same input identically. Inputs outside the repo fall
    back to ``str(path)``.
    """
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


# ------------------------------------------------------------------ math


def pass_at_k(n: int, c: int, k: int) -> float:
    """Unbiased pass@k estimator (Chen et al. 2021), exact integer math."""
    if k > n:
        raise ValueError("k > n")
    if k > n - c:
        return 1.0
    return 1.0 - math.comb(n - c, k) / math.comb(n, k)


def sample_stdev(values: Sequence[float]) -> float:
    """Sample standard deviation (ddof=1). N < 2 -> 0.0 (degenerate law)."""
    n = len(values)
    if n < 2:
        return 0.0
    mean = sum(values) / n
    return math.sqrt(sum((v - mean) ** 2 for v in values) / (n - 1))


def _violation(kind: str, name: str, detail: str) -> dict:
    return {"kind": kind, "name": name, "detail": detail}


# ---------------------------------------------------------------- parse


def parse_problems(doc: object) -> Tuple[List[dict], List[dict]]:
    """(problems, violations). problems: {name, outcomes} kept in order."""
    if isinstance(doc, dict):
        if not isinstance(doc.get("problems"), list):
            return [], [_violation("bad_json", "root",
                                   "problems missing or not a list")]
        raw = doc["problems"]
    elif isinstance(doc, list):
        raw = doc
    else:
        return [], [_violation("bad_json", "root",
                               "top level is not an object or list")]
    problems: List[dict] = []
    viol: List[dict] = []
    if not raw:
        viol.append(_violation("empty_input", "", "no problems in input"))
    for i, entry in enumerate(raw):
        if not isinstance(entry, dict):
            viol.append(_violation("bad_problem", str(i),
                                   "entry is not an object"))
            continue
        name = entry.get("name")
        name_ok = isinstance(name, str) and name != ""
        vname = name if name_ok else str(i)
        outcomes = entry.get("outcomes")
        if not isinstance(outcomes, list):
            viol.append(_violation("bad_problem", vname,
                                   "outcomes missing or not a list"))
            continue
        if len(outcomes) == 0:
            viol.append(_violation("bad_problem", vname,
                                   "empty outcomes"))
            continue
        bad = None
        for j, o in enumerate(outcomes):
            if not isinstance(o, (int, bool)) or o not in (0, 1):
                bad = j
                break
        if bad is not None:
            viol.append(_violation("bad_problem", vname,
                                   f"outcome at index {bad} not 0/1"))
            continue
        if not name_ok:
            viol.append(_violation("bad_problem", vname,
                                   "missing or empty name"))
            continue
        problems.append({"name": name,
                         "outcomes": [int(o) for o in outcomes]})
    viol.sort(key=lambda v: (v["kind"], v["name"]))
    return problems, viol


# ---------------------------------------------------------------- report


def elbow_k_of(curve_rows: List[dict], threshold: float) -> Optional[int]:
    """ELBOW LAW: the LARGEST k >= 2 with marginal gain >= threshold.

    Marginal gain = mean(k) - mean(k-1) on the aggregate percent curve.
    Non-monotonic gains are honoured: the last qualifying k wins. Returns
    None when no k qualifies.
    """
    found: Optional[int] = None
    for prev, cur in zip(curve_rows, curve_rows[1:]):
        if cur["mean"] - prev["mean"] >= threshold:
            found = cur["k"]
    return found


def build_report(doc: object, title: str,
                 elbow_threshold: float = ELBOW_DEFAULT,
                 source_path: Optional[Path] = None,
                 ) -> Tuple[str, str, dict, int]:
    """(svg, html, envelope, rc). rc 0 clean, 2 violations."""
    problems, viol = parse_problems(doc)
    details: List[dict] = []
    for p in problems:
        n = len(p["outcomes"])
        c = sum(p["outcomes"])
        curve = {str(k): round(pass_at_k(n, c, k) * 100.0, 4)
                 for k in range(1, n + 1)}
        details.append({"name": p["name"], "n_trials": n,
                        "n_correct": c,
                        "pass_at_1": round(c / n * 100.0, 4),
                        "curve": curve})
    max_k = max((d["n_trials"] for d in details), default=0)

    # CONTRIBUTING-PROBLEM MEAN LAW + CONFIDENCE BAND LAW
    curve_rows: List[dict] = []
    for k in range(1, max_k + 1):
        contributors = [d["curve"][str(k)] for d in details
                        if d["n_trials"] >= k]
        n_c = len(contributors)
        mean = (sum(contributors) / n_c) if n_c else 0.0
        se = sample_stdev(contributors) / math.sqrt(n_c) if n_c else 0.0
        curve_rows.append({
            "k": k,
            "mean": round(mean, 4),
            "se": round(se, 4),
            "lo": round(max(0.0, mean - CI_Z * se), 4),
            "hi": round(min(100.0, mean + CI_Z * se), 4),
            "contributors": n_c,
        })

    elbow_k = elbow_k_of(curve_rows, elbow_threshold)

    total_trials = sum(d["n_trials"] for d in details)
    mean_p1 = (sum(d["pass_at_1"] for d in details) / len(details)
               ) if details else 0.0
    env: Dict[str, Any] = {
        "schema": SCHEMA,
        "title": title,
        "input": relocatable(source_path) if source_path is not None
                 else "inline",
        "n_problems": len(details),
        "total_trials": total_trials,
        "mean_pass_at_1": round(mean_p1, 4),
        "max_k": max_k,
        "elbow_k": elbow_k,
        "ci_z": CI_Z,
        "curve": curve_rows,
        "problems_detail": details,
        "violations": viol,
    }
    rc = 2 if viol else 0
    svg = render_svg(env, curve_rows, details, elbow_k, elbow_threshold)
    return svg, render_html(title, svg), env, rc


# ------------------------------------------------------------------ SVG


def _esc(text: object) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _pct(v: float) -> str:
    return f"{v:.1f}"


def render_svg(env: dict, curve_rows: List[dict], details: List[dict],
               elbow_k: Optional[int], elbow_threshold: float) -> str:
    title = _esc(env["title"])
    s = env
    n = len(details)
    max_k = s["max_k"]
    band_drawn = max_k >= 2 and len(curve_rows) >= 2
    legend_entries = n + 1 + (1 if band_drawn else 0) + (1 if elbow_k else 0)
    legend_y0 = MT + PH + 40
    h = legend_y0 + 18 * legend_entries + 22

    def x_of(k: int) -> int:
        return ML if max_k == 1 else round(
            ML + (k - 1) / (max_k - 1) * PW)

    def y_of(pct: float) -> int:
        return round(MT + (1.0 - pct / 100.0) * PH)

    out: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" '
        f'height="{h}" viewBox="0 0 {W} {h}" '
        f'role="img" aria-labelledby="pkc-title pkc-desc">',
        f'<title id="pkc-title">{title}</title>',
        '<desc id="pkc-desc">Pass-at-k confidence report. '
        f'{s["n_problems"]} problems, {s["total_trials"]} trials total. '
        f'Aggregate pass@1 is {_pct(s["mean_pass_at_1"])} percent. '
        + (f'The mean curve runs k=1..{max_k} with a 95 percent '
           'confidence band (mean plus or minus 1.96 standard errors over '
           'contributing problems).'
           if max_k >= 2 else 'A single k is reported; no band is drawn.')
        + (f' Elbow k* = {elbow_k}: the last k whose marginal gain is at '
           f'least {_pct(elbow_threshold)} point.'
           if elbow_k else ' No elbow k* meets the marginal-gain '
           'threshold.')
        + '</desc>',
        f'<rect width="{W}" height="{h}" fill="{BG}"/>',
    ]
    out.append(f'<text x="{ML}" y="30" fill="{TEXT}" font-size="16" '
               f'font-weight="bold">{title}</text>')
    out.append(f'<text x="{ML}" y="50" fill="{MUTED}" font-size="12">'
               f'{s["n_problems"]} problems · {s["total_trials"]} '
               f'trials · aggregate pass@1 '
               f'{_pct(s["mean_pass_at_1"])}%'
               + (f' · elbow k* = {elbow_k}' if elbow_k else '')
               + '</text>')
    # panel
    out.append(f'<rect x="{ML}" y="{MT}" width="{PW}" height="{PH}" '
               f'fill="{PANEL}" stroke="{GRID}"/>')
    # gridlines + y labels
    for t in Y_TICKS:
        y = y_of(t)
        out.append(f'<line x1="{ML}" y1="{y}" x2="{ML + PW}" y2="{y}" '
                   f'stroke="{GRID}" stroke-dasharray="2,3"/>')
        out.append(f'<text x="{ML - 8}" y="{y + 4}" fill="{MUTED}" '
                   f'font-size="11" text-anchor="end">{t}</text>')
    if max_k:
        # x tick labels (every k)
        for r in curve_rows:
            out.append(
                f'<text x="{x_of(r["k"])}" y="{MT + PH + 16}" '
                f'fill="{MUTED}" font-size="10" text-anchor="middle">'
                f'{r["k"]}</text>')
        # CONFIDENCE BAND (behind every curve)
        if band_drawn:
            up = " ".join(f"{x_of(r['k'])},{y_of(r['hi'])}"
                          for r in curve_rows)
            dn = " ".join(f"{x_of(r['k'])},{y_of(r['lo'])}"
                          for r in reversed(curve_rows))
            out.append(
                f'<path d="M{up} L{dn} Z" fill="{ACCENT}" '
                f'fill-opacity="0.16" stroke="{ACCENT}" '
                f'stroke-opacity="0.35" stroke-width="1" role="img" '
                f'aria-label="95 percent confidence band across '
                f'k=1..{max_k}"><title>95% CI band: mean ± '
                f'1.96·SE over contributing problems (N&lt;2 degenerates '
                'to the mean line)</title></path>')
        # per-problem thin curves (parity with wave 188)
        for idx, d in enumerate(details):
            color = PALETTE[idx % len(PALETTE)]
            pts = " ".join(f"{x_of(int(k))},{y_of(p)}"
                           for k, p in d["curve"].items())
            out.append(f'<polyline points="{pts}" fill="none" '
                       f'stroke="{color}" stroke-width="1.5" '
                       f'stroke-opacity="0.75"/>')
            for k, p in d["curve"].items():
                out.append(
                    f'<circle cx="{x_of(int(k))}" cy="{y_of(p)}" r="3" '
                    f'fill="{color}"><title>{_esc(d["name"])}: '
                    f'pass@{k} = {_pct(p)}%</title></circle>')
        # aggregate mean curve (thick accent)
        pts = " ".join(f"{x_of(r['k'])},{y_of(r['mean'])}"
                       for r in curve_rows)
        out.append(f'<polyline points="{pts}" fill="none" '
                   f'stroke="{ACCENT}" stroke-width="2.5" '
                   f'aria-label="aggregate mean pass@k curve"/>')
        for r in curve_rows:
            out.append(
                f'<circle cx="{x_of(r["k"])}" cy="{y_of(r["mean"])}" '
                f'r="4" fill="{ACCENT}" stroke="{BG}" stroke-width="1" '
                f'role="img" aria-label="Mean pass@{r["k"]} = '
                f'{_pct(r["mean"])} percent over '
                f'{r["contributors"]} contributing problems, band '
                f'{_pct(r["lo"])} to {_pct(r["hi"])}">'
                f'<title>mean pass@{r["k"]} = {_pct(r["mean"])}% '
                f'(N={r["contributors"]}, SE={_pct(r["se"])}, band '
                f'{_pct(r["lo"])}–{_pct(r["hi"])}%)</title></circle>')
        # ELBOW MARKER
        if elbow_k:
            x = x_of(elbow_k)
            out.append(
                f'<line x1="{x}" y1="{MT}" x2="{x}" y2="{MT + PH}" '
                f'stroke="{ELBOW_COLOR}" stroke-width="2" '
                f'stroke-dasharray="6,4" role="img" '
                f'aria-label="Elbow k-star = {elbow_k}"><title>Elbow '
                f'k* = {elbow_k}: the last k whose marginal gain is at '
                f'least {_pct(elbow_threshold)} point</title></line>')
            out.append(
                f'<text x="{x}" y="{MT - 6}" fill="{ELBOW_COLOR}" '
                f'font-size="12" font-weight="bold" '
                f'text-anchor="middle">k* = {elbow_k}</text>')
    # legend
    ly = legend_y0
    for idx, d in enumerate(details):
        color = PALETTE[idx % len(PALETTE)]
        out.append(
            f'<line x1="{ML}" y1="{ly - 4}" x2="{ML + 22}" y2="{ly - 4}" '
            f'stroke="{color}" stroke-width="1.5" stroke-opacity="0.75"/>')
        out.append(f'<text x="{ML + 30}" y="{ly}" fill="{TEXT}" '
                   f'font-size="12">{_esc(d["name"])} '
                   f'(n={d["n_trials"]}, pass@1 {_pct(d["pass_at_1"])}'
                   f'%)</text>')
        ly += 18
    out.append(f'<line x1="{ML}" y1="{ly - 4}" x2="{ML + 22}" '
               f'y2="{ly - 4}" stroke="{ACCENT}" stroke-width="2.5"/>')
    out.append(f'<text x="{ML + 30}" y="{ly}" fill="{TEXT}" '
               f'font-size="12">aggregate mean pass@k '
               f'(contributing-problem mean)</text>')
    ly += 18
    if band_drawn:
        out.append(f'<rect x="{ML}" y="{ly - 11}" width="22" height="10" '
                   f'fill="{ACCENT}" fill-opacity="0.16" stroke="{ACCENT}" '
                   f'stroke-opacity="0.35"/>')
        out.append(f'<text x="{ML + 30}" y="{ly}" fill="{TEXT}" '
                   f'font-size="12">95% CI band (mean ± '
                   f'1.96·SE; N&lt;2 degenerates to the mean line)'
                   f'</text>')
        ly += 18
    if elbow_k:
        out.append(f'<line x1="{ML}" y1="{ly - 4}" x2="{ML + 22}" '
                   f'y2="{ly - 4}" stroke="{ELBOW_COLOR}" '
                   f'stroke-width="2" stroke-dasharray="6,4"/>')
        out.append(f'<text x="{ML + 30}" y="{ly}" fill="{TEXT}" '
                   f'font-size="12">elbow k* = {elbow_k} (last k with '
                   f'≥ {_pct(elbow_threshold)}-point marginal gain)'
                   f'</text>')
    out.append('</svg>')
    return "\n".join(out) + "\n"


def render_html(title: str, svg: str) -> str:
    """Offline zero-CDN dark-theme wrapper (wave-188 law)."""
    return (
        '<!doctype html>\n<html lang="en">\n<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, '
        'initial-scale=1">\n'
        f'<title>{_esc(title)}</title>\n'
        '<style>body{margin:0;background:#0d1117;color:#e6edf3;'
        'font-family:system-ui,sans-serif}'
        'main{max-width:960px;margin:0 auto;padding:24px}'
        'svg{width:100%;height:auto}</style>\n'
        '</head>\n<body>\n'
        '<main aria-label="pass@k confidence report">\n'
        f'{svg}'
        '</main>\n</body>\n</html>\n'
    )


# ------------------------------------------------------------------ main


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="pass_at_k_confidence_svg",
        description="Pass@k mean curve + 95% confidence band + elbow k* "
        "(offline, stdlib only). rc 0 clean / 1 unreadable input or "
        "--check drift / 2 violations.")
    ap.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT,
                    help=f"problems JSON (default {DEFAULT_INPUT.name})")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help="output directory "
                         f"(default {DEFAULT_OUT})")
    ap.add_argument("--check", type=Path, default=None, metavar="DIR",
                    help="regenerate into a temp dir and compare sha256 "
                         "of all three artefacts AND every metadata field")
    ap.add_argument("--elbow", type=float, default=ELBOW_DEFAULT,
                    help=f"elbow threshold in percentage points "
                         f"(default {ELBOW_DEFAULT})")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--json", action="store_true",
                    help="print the results envelope to stdout")
    args = ap.parse_args(argv)

    if math.isnan(args.elbow) or args.elbow < 0.0 or args.elbow > 100.0:
        print(f"error: --elbow must be within [0, 100], got {args.elbow}",
              file=sys.stderr)
        return 2

    try:
        doc = json.loads(args.input.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    svg, html, env, rc = build_report(doc, args.title, args.elbow,
                                      source_path=args.input)
    rendered = {
        SVG_NAME: svg,
        HTML_NAME: html,
        JSON_NAME: json.dumps(env, indent=1, sort_keys=True) + "\n",
    }
    if args.json:
        print(rendered[JSON_NAME], end="")

    if args.check is not None:
        target = args.check
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / "out"
            tmp.mkdir(parents=True)
            for name, text in rendered.items():
                (tmp / name).write_text(text, encoding="utf-8")
            mismatches: List[str] = []
            for name in rendered:
                live, fresh = target / name, tmp / name
                if not live.exists():
                    mismatches.append(f"{name}: missing")
                elif sha256_file(live) != sha256_file(fresh):
                    mismatches.append(f"{name}: sha256 differs")
            # METADATA-FIELDS LAW: --check must compare ALL of them.
            fresh_json = tmp / JSON_NAME
            try:
                payload = json.loads(fresh_json.read_text(
                    encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                mismatches.append(f"{JSON_NAME}: unreadable ({exc})")
                payload = {}
            for field in ARTIFACT_METADATA_FIELDS:
                if field not in payload:
                    mismatches.append(f"{JSON_NAME}: field {field!r} absent")
                elif payload[field] is None:
                    mismatches.append(f"{JSON_NAME}: field {field!r} is null")
            live_json = target / JSON_NAME
            if live_json.exists() and payload:
                try:
                    live_payload = json.loads(
                        live_json.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    live_payload = {}
                for field in ARTIFACT_METADATA_FIELDS:
                    if field in live_payload and field in payload:
                        if live_payload[field] != payload[field]:
                            mismatches.append(
                                f"{JSON_NAME}: field {field!r} drifted")
        if mismatches:
            for m in mismatches:
                print(f"drift: {m}", file=sys.stderr)
            return rc if rc else 1
        print(f"check: {target} stable ({len(rendered)} artefacts, "
              f"{len(ARTIFACT_METADATA_FIELDS)} metadata fields)")
        return rc

    args.out.mkdir(parents=True, exist_ok=True)
    for name, text in rendered.items():
        (args.out / name).write_text(text, encoding="utf-8")
    print(f"wrote {len(rendered)} artefacts to {args.out}: "
          + ", ".join(sorted(rendered)))
    return rc


if __name__ == "__main__":
    sys.exit(main())
