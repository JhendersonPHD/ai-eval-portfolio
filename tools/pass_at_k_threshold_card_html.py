#!/usr/bin/env python3
"""pass_at_k_threshold_card_html.py — pass@k CI THRESHOLD SUMMARY card (JSON -> HTML).

Wave 145 (nested W325). Pure stdlib (``argparse``, ``hashlib``, ``html``,
``json``, ``os``, ``sys``): the committed ``pass-at-k-confidence/v1``
envelope -> ONE **accessible inline-SVG** single-file HTML summary card that
displays the mean pass@k and its 95% confidence band for a threshold k set
(default k=1/4/8/16), with the elbow k* badge, a text table fallback, a
verdict banner and a zero-JS ``<details>`` reading guide. Zero CDN, zero
JavaScript, zero clock.

This is the lane's *threshold-summary* card: its sibling
``pass_at_k_confidence_svg.py`` (wave 188+/deepened) draws the FULL mean
CURVE with band and elbow for every k up to ``max_k``; this card answers a
different question — "at the decision thresholds k=1/4/8/16, where does each
mean sit and does the upper bound clear the coverage target?" — so it reads
the envelope, re-verifies it, and renders exactly the selected rows. It
never recomputes the estimator (the Chen et al. 2021 unbiased pass@k law and
the ``se = stdev/sqrt(N)`` band law live in the sibling; arxiv.org/abs/
2111.08267).

Input law (the committed envelope, ``--input`` default
``runs/pass-at-k-confidence/results.json``)::

    {"schema": "l3-portfolio/pass-at-k-confidence/v1",
     "curve": [{"k": 1, "mean": 58.3333, "lo": 48.0032, "hi": 68.6634,
                "se": 5.2705, "contributors": 6}, ...],
     "elbow_k": 4, "title": "...", ...}

ELEVEN laws
-----------
1.  SCHEMA — ``--input`` must parse as a JSON object with
    ``schema == "l3-portfolio/pass-at-k-confidence/v1"``, a non-empty
    ``curve`` whose every entry carries integer ``k``, numeric
    ``mean/lo/hi/se`` and integer ``contributors >= 1``, and a non-empty
    ``title``. An unreadable file -> rc 1; a decode/shape failure ->
    rc 2 (``bad_schema:<reason>``).
2.  K_SET — ``--ks`` (default ``1,4,8,16``) is a comma list of positive
    integers, DEDUPLICATED and SORTED ASCENDING; every k must exist in the
    curve. Unknown k -> rc 2 (``unknown_k:<k>``).
3.  CI_ORDER — every selected row must satisfy ``lo <= mean <= hi``
    (inclusive, 1e-9 tolerance) and ``se >= 0``; else rc 2
    (``ci_order:<k>``).
4.  COVERAGE — each selected k renders as an SVG band row (rect lo->hi,
    mean dot) AND as a table row with the same numbers plus ``se`` and
    ``contributors``: no channel carries a number alone.
5.  ELBOW — the envelope's ``elbow_k`` is DISPLAYED, never recomputed: a
    k* badge on its row when the elbow k is in the selected set, else a
    text note; ``null`` elbow renders "no qualifying elbow".
6.  GATE — ``--min-hi-at-top`` (default 95.0): verdict PASS iff the upper
    bound ``hi`` at the LARGEST selected k is >= the threshold (inclusive,
    1e-12 tolerance). FAIL -> rc 3; ``--fail-on-verdict`` -> rc 4.
7.  DETERMINISM — no clock, no randomness: two runs are byte-identical and
    the envelope's ``html_sha256`` is the sha256 of the card bytes.
8.  ZERO_CDN_ZERO_JS — the card contains no ``http://``/``https://`` URL,
    no ``<script`` and no ``@import`` (bare-domain text is allowed).
9.  A11Y — the figure carries ``role="img"`` with an aria-label census
    (k set, elbow, verdict, gate numbers); the table has a ``<caption>``
    and ``scope``-ed headers; interactivity is CSS-only (row ``:hover``
    highlight, native SVG ``<title>`` tooltips, ``<details>`` guide).
10. LEAK — the envelope's ``input`` is spelled repo-root-relative whenever
    the input lives under the repo (wave-100 leak law); no absolute
    private root ever lands in a committed artefact.
11. ENVELOPE — ``results.json`` beside the card carries
    ``l3-portfolio/pass-at-k-threshold-card/v1``, generator, title, input,
    ks, rows (raw envelope values, unrounded), elbow_k, the gate block and
    ``html_sha256``; ``sort_keys``, no timestamp.

RC LAW: 0 clean / 1 unreadable input / 2 violations (schema, k set, ci
order — no artefacts written) / 3 gate FAIL / 4 gate FAIL with
``--fail-on-verdict``.

Usage:
    python3 tools/pass_at_k_threshold_card_html.py                    # dogfood
    python3 tools/pass_at_k_threshold_card_html.py --ks 1,2,4,8 --json
    python3 tools/pass_at_k_threshold_card_html.py --min-hi-at-top 101 --fail-on-verdict
"""

from __future__ import annotations

import argparse
import hashlib
import html as html_mod
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

SCHEMA_IN = "l3-portfolio/pass-at-k-confidence/v1"
SCHEMA = "l3-portfolio/pass-at-k-threshold-card/v1"
GENERATOR = "tools/pass_at_k_threshold_card_html.py"
DEFAULT_INPUT = REPO / "runs" / "pass-at-k-confidence" / "results.json"
DEFAULT_OUT = REPO / "runs" / "pass-at-k-threshold-card"
DEFAULT_KS = (1, 4, 8, 16)
DEFAULT_MIN_HI = 95.0

# SVG geometry (px): one band row per k, 0-100% linear x axis.
PAD_L, PAD_R, ROW_H, TOP_H = 64, 16, 56, 46
PLOT_W = 640


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _fmt(v: float) -> str:
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return s if s else "0"


def _rel_input(path: Path) -> str:
    try:
        rel = os.path.relpath(path.resolve(), REPO)
    except ValueError:
        return str(path)
    return rel if not rel.startswith("..") else str(path)


def load_input(path: Path):
    """Returns (envelope, rc, finding). rc 1 unreadable / 2 bad schema."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, 1, f"pktc: unreadable input {path}: {exc}"
    try:
        env = json.loads(text)
    except json.JSONDecodeError:
        return None, 2, "pktc: bad_schema:json"
    if not isinstance(env, dict) or env.get("schema") != SCHEMA_IN:
        return None, 2, "pktc: bad_schema:schema"
    curve = env.get("curve")
    if not isinstance(curve, list) or not curve:
        return None, 2, "pktc: bad_schema:curve"
    by_k = {}
    for i, row in enumerate(curve):
        if (not isinstance(row, dict)
                or not isinstance(row.get("k"), int)
                or isinstance(row.get("k"), bool)
                or not all(_num(row.get(f)) for f in ("mean", "lo", "hi", "se"))
                or not isinstance(row.get("contributors"), int)
                or isinstance(row.get("contributors"), bool)
                or row["contributors"] < 1):
            return None, 2, f"pktc: bad_schema:curve[{i}]"
        by_k[row["k"]] = row
    title = env.get("title")
    if not isinstance(title, str) or not title.strip():
        return None, 2, "pktc: bad_schema:title"
    return {"by_k": by_k, "title": title.strip(),
            "elbow_k": env.get("elbow_k")}, 0, None


def parse_ks(raw: str, by_k: dict):
    """Returns (sorted unique ks, rc, finding)."""
    ks = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            k = int(part)
        except ValueError:
            return None, 2, f"pktc: bad_schema:ks:{part}"
        if k < 1:
            return None, 2, f"pktc: bad_schema:ks:{part}"
        if k not in ks:
            ks.append(k)
    ks.sort()
    if not ks:
        return None, 2, "pktc: bad_schema:ks_empty"
    for k in ks:
        if k not in by_k:
            return None, 2, f"pktc: unknown_k:{k}"
    return ks, 0, None


def build(env, ks, min_hi) -> dict:
    """Returns the card bundle {rows, elbow_k, gate, verdict, title}."""
    by_k = env["by_k"]
    rows = []
    for k in ks:
        row = by_k[k]
        lo, mean, hi, se = row["lo"], row["mean"], row["hi"], row["se"]
        if not (lo - 1e-9 <= mean <= hi + 1e-9) or se < 0:
            return {"rc": 2, "finding": f"pktc: ci_order:{k}"}
        rows.append({"k": k, "mean": mean, "lo": lo, "hi": hi, "se": se,
                     "contributors": row["contributors"]})
    top_k = ks[-1]
    top_hi = by_k[top_k]["hi"]
    verdict = "PASS" if top_hi >= min_hi - 1e-12 else "FAIL"
    return {"rc": 0, "rows": rows, "elbow_k": env["elbow_k"],
            "top_k": top_k, "top_hi": top_hi, "verdict": verdict,
            "title": env["title"]}


def _x(v: float) -> float:
    return PAD_L + max(0.0, min(100.0, v)) / 100.0 * PLOT_W


def render_svg(bundle: dict) -> str:
    rows = bundle["rows"]
    h = TOP_H + ROW_H * len(rows) + 34
    width = PAD_L + PLOT_W + PAD_R
    out = [
        f'<svg viewBox="0 0 {width} {h}" role="img" '
        f'aria-label="{html_mod.escape(bundle["aria"])}" '
        'xmlns="http://www.w3.org/2000/svg" class="pktc-svg">',
        '<style>'
        '.pktc-grid{stroke:#2a3446;stroke-width:1}'
        '.pktc-axis{fill:#9fb0c9;font:11px system-ui,sans-serif}'
        '.pktc-band{fill:rgba(91,157,255,.38);stroke:#5b9dff;stroke-width:1}'
        '.pktc-mean{fill:#e9edf4;stroke:#0b0d12;stroke-width:1.5}'
        '.pktc-klabel{fill:#e9edf4;font:600 13px system-ui,sans-serif}'
        '.pktc-note{fill:#9fb0c9;font:11px system-ui,sans-serif}'
        '.pktc-elbow{fill:#ffd166;font:600 11px system-ui,sans-serif}'
        '.pktc-row:hover .pktc-band{fill:rgba(91,157,255,.6)}'
        '.pktc-row:hover .pktc-klabel{fill:#5b9dff}'
        '</style>',
    ]
    # axis + gridlines at 0/25/50/75/100
    for v in (0, 25, 50, 75, 100):
        x = _x(v)
        out.append(f'<line class="pktc-grid" x1="{x:.1f}" y1="{TOP_H - 8}"'
                   f' x2="{x:.1f}" y2="{h - 30}"/>')
        out.append(f'<text class="pktc-axis" x="{x:.1f}" y="{h - 14}"'
                   f' text-anchor="middle">{v}%</text>')
    out.append(f'<text class="pktc-axis" x="{PAD_L}" y="20">pass@k mean '
               f'with 95% confidence band (0-100%)</text>')
    elbow = bundle["elbow_k"]
    for i, r in enumerate(rows):
        y = TOP_H + i * ROW_H
        cy = y + ROW_H // 2 - 6
        tip = (f"k={r['k']}: mean {_fmt(r['mean'])}% "
               f"[{_fmt(r['lo'])}-{_fmt(r['hi'])}], se {_fmt(r['se'])}, "
               f"{r['contributors']} contributing problems")
        out.append(f'<g class="pktc-row"><title>'
                   f'{html_mod.escape(tip)}</title>')
        out.append(f'<text class="pktc-klabel" x="{PAD_L - 8}" y="{cy + 4}"'
                   f' text-anchor="end">k={r["k"]}</text>')
        out.append(f'<rect class="pktc-band" x="{_x(r["lo"]):.1f}"'
                   f' y="{cy - 7}" width="{_x(r["hi"]) - _x(r["lo"]):.1f}"'
                   f' height="14" rx="7"/>')
        out.append(f'<circle class="pktc-mean" cx="{_x(r["mean"]):.1f}"'
                   f' cy="{cy}" r="5"/>')
        note = (f"{_fmt(r['mean'])}% [{_fmt(r['lo'])}-{_fmt(r['hi'])}]"
                f"  se {_fmt(r['se'])}  n={r['contributors']}")
        out.append(f'<text class="pktc-note" x="{PAD_L}" y="{cy + 24}">'
                   f'{html_mod.escape(note)}</text>')
        if isinstance(elbow, int) and not isinstance(elbow, bool) \
                and elbow == r["k"]:
            out.append(f'<text class="pktc-elbow" '
                       f'x="{_x(r["mean"]) + 10:.1f}" y="{cy - 12}">'
                       f'elbow k*={elbow}</text>')
        out.append('</g>')
    if isinstance(elbow, int) and not isinstance(elbow, bool):
        selected = {r["k"] for r in rows}
        if elbow not in selected:
            out.append(f'<text class="pktc-elbow" x="{PAD_L}" y="36">'
                       f'elbow k*={elbow} (outside the selected k set)'
                       f'</text>')
    elif elbow is None:
        out.append(f'<text class="pktc-elbow" x="{PAD_L}" y="36">'
                   f'no qualifying elbow</text>')
    out.append('</svg>')
    return "\n".join(out)


def render_card(bundle: dict, ks, min_hi) -> str:
    esc = html_mod.escape
    title = bundle["title"]
    verdict = bundle["verdict"]
    vclass = "pass" if verdict == "PASS" else "fail"
    elbow = bundle["elbow_k"]
    elbow_txt = (f"k*={elbow}" if isinstance(elbow, int)
                 and not isinstance(elbow, bool) else "none")
    bundle["aria"] = (
        f"Pass@k confidence threshold card. Mean pass@k with 95 percent "
        f"bands for k={', '.join(map(str, ks))}. Elbow {esc(elbow_txt)}. "
        f"Verdict {verdict}: upper bound at k={bundle['top_k']} is "
        f"{_fmt(bundle['top_hi'])} percent against a "
        f"{_fmt(min_hi)} percent threshold.")
    svg = render_svg(bundle)
    rows_html = "\n".join(
        f'<tr class="krow"><th scope="row">k={r["k"]}</th>'
        f'<td>{_fmt(r["mean"])}%</td><td>{_fmt(r["lo"])}-{_fmt(r["hi"])}%</td>'
        f'<td>{_fmt(r["se"])}</td><td>{r["contributors"]}</td></tr>'
        for r in bundle["rows"])
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} — threshold summary card</title>
<style>
body{{margin:0;background:#0b0d12;color:#e9edf4;
font:15px/1.55 system-ui,-apple-system,sans-serif}}
.pktc-wrap{{max-width:860px;margin:0 auto;padding:28px 20px 48px}}
h1{{font-size:1.35rem;line-height:1.3;margin:0 0 6px}}
.pktc-sub{{color:#9fb0c9;font-size:.85rem;margin:0 0 18px}}
.pktc-banner{{display:inline-block;padding:6px 14px;border-radius:8px;
font-weight:700;margin:0 0 18px}}
.pktc-banner.pass{{background:#12351f;color:#7ee2a8;border:1px solid #2c6e49}}
.pktc-banner.fail{{background:#3a1420;color:#ff9db1;border:1px solid #86304a}}
figure{{margin:0 0 22px;background:#101622;border:1px solid #232d40;
border-radius:12px;padding:14px}}
.pktc-svg{{width:100%;height:auto;display:block}}
table{{border-collapse:collapse;width:100%;font-size:.9rem}}
caption{{text-align:left;color:#9fb0c9;font-size:.8rem;padding:6px 2px}}
th,td{{border:1px solid #232d40;padding:6px 10px;text-align:left}}
th{{background:#101622}}
.krow:hover td,.krow:hover th{{background:#16203a}}
details{{margin-top:18px;background:#101622;border:1px solid #232d40;
border-radius:10px;padding:10px 14px}}
summary{{cursor:pointer;font-weight:600}}
details p{{color:#9fb0c9;font-size:.85rem}}
code{{background:#101622;border:1px solid #232d40;border-radius:5px;
padding:1px 5px;font-size:.85em}}
</style>
</head>
<body>
<div class="pktc-wrap">
<h1>{esc(title)}</h1>
<p class="pktc-sub">Threshold summary card — mean pass@k with 95% confidence
bands at k={', '.join(map(str, ks))} · elbow {esc(elbow_txt)} · verdict
{verdict} (upper bound at k={bundle['top_k']}: {_fmt(bundle['top_hi'])}% vs
{_fmt(min_hi)}% target) · source: the committed
<code>pass-at-k-confidence/v1</code> envelope, zero CDN, zero JS.</p>
<p class="pktc-banner {vclass}">{verdict} — hi@k={bundle['top_k']} =
{_fmt(bundle['top_hi'])}% {'&ge;' if verdict == 'PASS' else '&lt;'}
{_fmt(min_hi)}%</p>
<figure>
{svg}
</figure>
<table>
<caption>Pass@k mean, 95% CI band, standard error and contributing problems
at each selected threshold k (same numbers as the chart above).</caption>
<thead><tr><th scope="col">k</th><th scope="col">mean</th>
<th scope="col">95% CI</th><th scope="col">se</th>
<th scope="col">contributors</th></tr></thead>
<tbody>
{rows_html}
</tbody>
</table>
<details>
<summary>How to read this card</summary>
<p>Each row is the unbiased pass@k estimator of Chen et al. 2021
(arxiv.org/abs/2111.08267) averaged over the contributing problems
(<code>pass@k = 1 - C(n-c, k) / C(n, k)</code>), with the band
<code>mean &plusmn; 1.96&middot;se</code> clipped to 0-100 where
<code>se</code> is the sample standard deviation of the contributor
percents over <code>sqrt(N)</code>. The estimator law lives in the sibling
<code>pass_at_k_confidence_svg.py</code>; this card only re-renders the
committed envelope. The elbow <code>k*</code> is the largest k whose
marginal gain clears the threshold — displayed, never recomputed here.
Hover a row or band for exact numbers; the table below the chart repeats
every value in text.</p>
</details>
</div>
</body>
</html>
"""


def json_payload(bundle: dict, ks, min_hi, input_rel: str) -> dict:
    return {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "title": bundle["title"],
        "input": input_rel,
        "ks": list(ks),
        "rows": bundle["rows"],
        "elbow_k": bundle["elbow_k"],
        "gate": {
            "min_hi_at_top": min_hi,
            "top_k": bundle["top_k"],
            "top_hi": bundle["top_hi"],
            "verdict": bundle["verdict"],
        },
    }


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0])
    ap.add_argument("--input", default=str(DEFAULT_INPUT),
                    help="pass-at-k-confidence/v1 envelope JSON")
    ap.add_argument("--ks", default=",".join(map(str, DEFAULT_KS)),
                    help="comma list of threshold k values")
    ap.add_argument("--min-hi-at-top", type=float, default=DEFAULT_MIN_HI,
                    help="verdict PASS iff hi at the largest k >= this")
    ap.add_argument("--out", default=str(DEFAULT_OUT),
                    help="output directory (card.html + results.json)")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope JSON to stdout")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 instead of rc 3 on gate FAIL")
    ap.add_argument("--report", action="store_true",
                    help="one-line summary on stderr")
    args = ap.parse_args(argv)

    in_path = Path(args.input)
    env, rc, finding = load_input(in_path)
    if rc:
        print(finding, file=sys.stderr)
        return rc
    ks, rc, finding = parse_ks(args.ks, env["by_k"])
    if rc:
        print(finding, file=sys.stderr)
        return rc
    bundle = build(env, ks, args.min_hi_at_top)
    if bundle["rc"]:
        print(bundle["finding"], file=sys.stderr)
        return bundle["rc"]

    out_dir = Path(args.out)
    card_html = render_card(bundle, ks, args.min_hi_at_top)
    sha = hashlib.sha256(card_html.encode("utf-8")).hexdigest()
    payload = json_payload(bundle, ks, args.min_hi_at_top,
                           _rel_input(in_path))
    payload["html_sha256"] = sha
    envelope = json.dumps(payload, indent=1, ensure_ascii=False,
                          sort_keys=True) + "\n"
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "card.html").write_text(card_html, encoding="utf-8",
                                           newline="")
        (out_dir / "results.json").write_text(envelope, encoding="utf-8",
                                              newline="")
    except OSError as exc:
        print(f"pktc: cannot write {out_dir}: {exc}", file=sys.stderr)
        return 1
    if args.json:
        sys.stdout.write(envelope)
    if args.report:
        print(f"pktc: rc=0 verdict={bundle['verdict']} ks={ks} "
              f"elbow={bundle['elbow_k']} sha={sha[:12]}", file=sys.stderr)
    gate_rc = 0 if bundle["verdict"] == "PASS" else (
        4 if args.fail_on_verdict else 3)
    return gate_rc


if __name__ == "__main__":
    raise SystemExit(main())