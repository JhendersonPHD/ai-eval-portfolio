#!/usr/bin/env python3
"""Prompt-leakage n-gram report HTML CLI (stdlib-only). JSON -> HTML.

Wave 280 (ft5_l3_jobhunt_outreach_packs). Turns SYNTHETIC train-vs-eval
n-gram overlap COUNTS (precomputed; cf. contamination_ngram_overlap.py which
derives counts from raw text) into an accessible dark-theme HTML audit sheet.
Zero external CDN: one inline <style>, no <script>/<link>/src=/href="http.

Schema l3-portfolio/prompt-leakage-report/v1::

    {"title": "Prompt-leakage audit — H3 eval suite",
     "n_gram_size": 4,                       # optional, default 4, int 1..8
     "rows": [{"ngram": "the quick brown fox jumps",
               "train_count": 12, "eval_count": 9,
               "note": "optional free text"}]}   # note optional str

Laws (pinned in tools/test_prompt_leakage_report_html.py):
  ROW-ORDER     rows render in INPUT ORDER (never re-sorted)
  NGRAM-SHAPE   every ngram has exactly n_gram_size whitespace tokens
                ("a  b  c d" tokenizes on .split() -> 4 tokens OK)
  LEAK-PCT      per-row leakage = 100 * min(train, eval) / eval
                (eval_count == 0 -> 0.0, never a division by zero)
  SCORE         overall score = 100 * sum(min(t,e)) / sum(e);
                sum(e) == 0 -> fail-closed kind "eval-zero-total"
  VERDICT       score >= 35.0 -> "HIGH LEAKAGE" (#f85149);
                score >= 15.0 -> "MODERATE" (#d29922); else "LOW" (#3fb950)
                (boundary INCLUSIVE; the words MODERATE/HIGH appear ONLY in
                the badge so a LOW verdict page contains neither word)
  PROGRESS      per-row bar width = "%.1f%%" of the leak pct
  ESCAPE        html.escape() every text node and attribute value
  ACCESSIBILITY <caption> on the table, th scope="col" x5, aria-hidden bars,
                semantic dark-theme contrast palette
  ZERO-CDN      no <script>/<link>/src=/href="http anywhere
  PRINT         @media print + print-color-adjust: exact + paper inversion
                (screen-dark, paper-light; cf. MDN print-color-adjust)
  rc            0 ok / 1 fail-closed (kind on stderr) / 2 argparse
  --out         atomic write (tmp + os.replace) + "wrote PATH (N bytes)"
                receipt on stdout; file bytes == no---out stdout bytes
  --json        payload-only stdout {schema,title,rows,total_eval,
                score_pct,verdict,bytes}; no HTML
  --title       H1 override (input title untouched)
  DETERMINISM   no clock/hostname in output; byte-identical reruns

Fail-closed kinds (rc 1): bad-json, missing-title, empty-title, missing-rows,
empty-rows, row-not-dict, missing-ngram, empty-ngram, dup-ngram, bool-count,
negative-count, ngram-shape, eval-zero-total, bad-note, bad-ngram-size.
"""
from __future__ import annotations

import argparse
import html as html_mod
import json
import os
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/prompt-leakage-report/v1"
DEFAULT_N = 4
MODERATE_THRESHOLD = 15.0
HIGH_THRESHOLD = 35.0

COLS = ("N-GRAM", "TRAIN", "EVAL", "LEAK %", "BAR")


class Fail(Exception):
    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


def load_payload(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise Fail("bad-json") from exc
    if not isinstance(data, dict):
        raise Fail("bad-json")
    return data


def check_rows(data: dict) -> list[dict]:
    n = data.get("n_gram_size", DEFAULT_N)
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 8:
        raise Fail("bad-ngram-size")
    if "title" not in data:
        raise Fail("missing-title")
    title = data["title"]
    if not isinstance(title, str) or not title.strip():
        raise Fail("empty-title")
    if "rows" not in data:
        raise Fail("missing-rows")
    rows = data["rows"]
    if not isinstance(rows, list):
        raise Fail("missing-rows")
    if not rows:
        raise Fail("empty-rows")
    seen: set[str] = set()
    out: list[dict] = []
    for row in rows:
        if not isinstance(row, dict):
            raise Fail("row-not-dict")
        if "ngram" not in row:
            raise Fail("missing-ngram")
        ngram = row["ngram"]
        if not isinstance(ngram, str) or not ngram.strip():
            raise Fail("empty-ngram")
        if ngram in seen:
            raise Fail("dup-ngram")
        seen.add(ngram)
        if len(ngram.split()) != n:
            raise Fail("ngram-shape")
        counts = []
        for key in ("train_count", "eval_count"):
            if key not in row:
                raise Fail("missing-ngram")
            val = row[key]
            if isinstance(val, bool) or not isinstance(val, int):
                raise Fail("bool-count")
            if val < 0:
                raise Fail("negative-count")
            counts.append(val)
        note = row.get("note")
        if note is not None and not isinstance(note, str):
            raise Fail("bad-note")
        out.append({"ngram": ngram, "train": counts[0], "eval": counts[1],
                    "note": note})
    if sum(r["eval"] for r in out) == 0:
        raise Fail("eval-zero-total")
    return out


def leak_pct(row: dict) -> float:
    if row["eval"] == 0:
        return 0.0
    return 100.0 * min(row["train"], row["eval"]) / row["eval"]


def score_pct(rows: list[dict]) -> float:
    return 100.0 * sum(min(r["train"], r["eval"]) for r in rows) / sum(
        r["eval"] for r in rows)


def verdict(score: float) -> tuple[str, str]:
    if score >= HIGH_THRESHOLD:
        return "HIGH LEAKAGE", "#f85149"
    if score >= MODERATE_THRESHOLD:
        return "MODERATE", "#d29922"
    return "LOW", "#3fb950"


def bar_color(pct: float) -> str:
    if pct >= HIGH_THRESHOLD:
        return "#f85149"
    if pct >= MODERATE_THRESHOLD:
        return "#d29922"
    return "#3fb950"


def render(title: str, rows: list[dict], score: float, verd: str,
           color: str, n: int) -> str:
    e = html_mod.escape
    total_eval = sum(r["eval"] for r in rows)
    body_rows = []
    for row in rows:
        pct = leak_pct(row)
        note = (f' <small title="{e(row["note"])}">({e(row["note"])})</small>'
                if row["note"] else "")
        body_rows.append(
            f'      <tr><td><code>{e(row["ngram"])}</code>{note}</td>'
            f'<td>{row["train"]}</td><td>{row["eval"]}</td>'
            f'<td>{pct:.1f}%</td>'
            f'<td><div class="track" aria-hidden="true">'
            f'<div class="fill" style="width:{pct:.1f}%;'
            f'background:{bar_color(pct)}"></div></div></td></tr>')
    rows_html = "\n".join(body_rows)
    thead = "\n".join(
        f'        <th scope="col">{c}</th>' for c in COLS)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="schema" content="{SCHEMA}">
<title>{e(title)} — prompt-leakage n-gram audit</title>
<style>
  :root {{ color-scheme: dark; }}
  body {{ background:#0d1117; color:#e6edf3; margin:0; padding:2rem;
         font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif; }}
  h1 {{ font-size:1.5rem; margin:0 0 .25rem; }}
  .badge {{ display:inline-block; padding:.2rem .7rem; border-radius:999px;
            font-weight:700; color:#0d1117; background:{color}; }}
  .score {{ font-size:2rem; font-weight:800; color:{color}; }}
  .meta {{ color:#8b949e; margin:.5rem 0 1.5rem; }}
  table {{ border-collapse:collapse; width:100%; max-width:64rem; }}
  caption {{ text-align:left; color:#8b949e; padding-bottom:.5rem; }}
  th, td {{ border-bottom:1px solid #21262d; padding:.45rem .6rem;
            text-align:left; vertical-align:middle; }}
  th {{ color:#8b949e; font-size:.8rem; letter-spacing:.05em; }}
  td code {{ font-family:ui-monospace,monospace; color:#e6edf3; }}
  .track {{ background:#161b22; border-radius:4px; height:.7rem;
            width:12rem; overflow:hidden; }}
  .fill {{ height:100%; }}
  footer {{ color:#8b949e; margin-top:1.5rem; font-size:.8rem; }}
  @media print {{
    body {{ background:#ffffff; color:#111111; }}
    * {{ print-color-adjust: exact; -webkit-print-color-adjust: exact; }}
    .track {{ background:#eeeeee; }}
    footer, .meta, caption, th {{ color:#444444; }}
  }}
</style>
</head>
<body>
<h1>{e(title)}</h1>
<p><span class="badge">{e(verd)}</span>
<span class="score">{score:.1f}%</span> leakage score</p>
<p class="meta">{len(rows)} n-gram rows · {total_eval} eval tokens ·
score thresholds: &ge; {MODERATE_THRESHOLD:.1f}% and &ge; {HIGH_THRESHOLD:.1f}% ·
n_gram_size {n}</p>
<table>
  <caption>{e(title)} — train-vs-eval n-gram overlap counts</caption>
  <thead>
    <tr>
{thead}
    </tr>
  </thead>
  <tbody>
{rows_html}
  </tbody>
</table>
<footer>Generated offline by tools/prompt_leakage_report_html.py — no
external CDN. Schema {SCHEMA}.</footer>
</body>
</html>
"""


def build(args: argparse.Namespace) -> tuple[str, dict]:
    data = load_payload(Path(args.input))
    rows = check_rows(data)
    title = args.title if args.title is not None else data["title"].strip()
    score = score_pct(rows)
    verd, color = verdict(score)
    n = data.get("n_gram_size", DEFAULT_N)
    html = render(title, rows, score, verd, color, n)
    payload = {
        "schema": SCHEMA,
        "title": title,
        "rows": len(rows),
        "total_eval": sum(r["eval"] for r in rows),
        "score_pct": float(f"{score:.1f}"),
        "verdict": verd,
        "bytes": len(html.encode("utf-8")),
    }
    return html, payload


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Prompt-leakage n-gram report HTML CLI (JSON -> HTML).")
    ap.add_argument("input", help="schema l3-portfolio/prompt-leakage-report/v1 JSON")
    ap.add_argument("--out", help="atomic write target; receipt on stdout")
    ap.add_argument("--json", action="store_true", help="payload-only stdout")
    ap.add_argument("--title", help="H1 override")
    args = ap.parse_args(argv)
    try:
        html, payload = build(args)
    except Fail as fail:
        print(f"prompt-leakage: {fail.kind}", file=sys.stderr)
        return 1
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name(out.name + ".tmp")
        tmp.write_text(html, encoding="utf-8")
        os.replace(tmp, out)
        print(f"wrote {out} ({len(html.encode('utf-8'))} bytes)")
        return 0
    if args.json:
        print(json.dumps(payload))
        return 0
    sys.stdout.write(html)
    return 0


if __name__ == "__main__":
    sys.exit(main())
