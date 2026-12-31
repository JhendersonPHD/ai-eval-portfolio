#!/usr/bin/env python3
"""CUA bounding-box IoU calibration card CLI (CSV -> HTML).

Prefix ioucal:. Schema l3-portfolio/cua-iou-calibration-card/v1.

Computes per-resolution IoU calibration histograms + miss rates over
synthetic grounding CSV logs (resolution,sample_id,iou) and renders a
standalone dark-theme HTML card (inline CSS + inline SVG, zero CDN:
no <script>, no <link>, no src=; xmlns is the only http URL).

Laws (grounded 2026-12-22 via search_hub: researchgate recall-vs-IoU-
threshold curves 0.5-0.9 PASCAL VOC, en.wikipedia.org/wiki/IOU,
arxiv 2511.14086 error-driven grounding):
  * BUCKETS: fixed 10 over [0,1]; bucket_index = min(int(iou*10+1e-9), 9)
    (0.3 -> 3, 0.7 -> 7, 1.0 -> 9); labels "[lo,hi)" / "[0.9,1.0]".
  * MISS law: iou < MISS_THRESHOLD (0.5) counts as a miss; == 0.5 hits.
  * RESOLUTION ORDER law: pixel count (W*H) asc, then resolution string asc.
  * mean_iou / miss_rate: round 3 in the envelope, %.3f in the card.
  * PEAK bucket law: index of the FIRST maximum count.
  * VERDICT law: PASS iff every resolution miss_rate <= MISS_CEILING (0.25).
  * Determinism: no timestamps; input row order is irrelevant.
rc: 0 PASS / 3 FAIL / 4 --fail-on-verdict on FAIL / 2 parse-or-io error.
"""
from __future__ import annotations

import argparse
import hashlib
import sys

PREFIX = "ioucal:"
SCHEMA = "l3-portfolio/cua-iou-calibration-card/v1"
DEFAULT_TITLE = "CUA IoU calibration card"
HEADER = "resolution,sample_id,iou"
MISS_THRESHOLD = 0.5
MISS_CEILING = 0.25
N_BUCKETS = 10
SVG_NS = 'xmlns="http://www.w3.org/2000/svg"'


class IoucalError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def bucket_index(iou):
    return min(int(iou * 10 + 1e-9), N_BUCKETS - 1)


def bucket_label(i):
    return "[%.1f,%.1f%s" % (i / 10.0, (i + 1) / 10.0,
                             "]" if i == N_BUCKETS - 1 else ")")


def parse_resolution(s):
    """-> (pixels, resolution) or None. Strict NxM, both >= 1."""
    a, _, b = s.partition("x")
    if not a.isdigit() or not b.isdigit():
        return None
    w, h = int(a), int(b)
    if w < 1 or h < 1:
        return None
    return w * h, s


def _parse(text):
    lines = [row for row in text.splitlines() if row.strip()]
    if not lines:
        raise IoucalError("empty_rows")
    if lines[0] != HEADER:
        raise IoucalError("bad_header")
    groups = {}
    seen = set()
    for line in lines[1:]:
        fields = line.split(",")
        if len(fields) != 3:
            raise IoucalError("bad_field_count")
        res, sid, iou_s = (f.strip() for f in fields)
        if not res or not sid:
            raise IoucalError("bad_resolution" if not res else
                              "bad_sample_id")
        pr = parse_resolution(res)
        if pr is None:
            raise IoucalError("bad_resolution")
        try:
            iou = float(iou_s)
        except ValueError:
            raise IoucalError("bad_iou")
        if not (0.0 <= iou <= 1.0):
            raise IoucalError("bad_iou")
        key = (res, sid)
        if key in seen:
            raise IoucalError("duplicate_row")
        seen.add(key)
        g = groups.setdefault(res, {"resolution": res, "pixels": pr[0],
                                    "ious": []})
        g["ious"].append(iou)
    if not groups:
        raise IoucalError("empty_rows")
    return groups


def summarize(groups):
    """Ordered per-resolution summaries. Resolution order law applies."""
    out = []
    for res in sorted(groups, key=lambda r: (groups[r]["pixels"], r)):
        g = groups[res]
        ious = g["ious"]
        n = len(ious)
        misses = sum(1 for v in ious if v < MISS_THRESHOLD)
        hist = [0] * N_BUCKETS
        for v in ious:
            hist[bucket_index(v)] += 1
        mean_iou = sum(ious) / n
        miss_rate = misses / n
        peak = hist.index(max(hist))
        out.append({
            "resolution": res,
            "samples": n,
            "mean_iou": round(mean_iou, 3),
            "miss_rate": round(miss_rate, 3),
            "misses": misses,
            "peak_bucket": bucket_label(peak),
            "within_ceiling": miss_rate <= MISS_CEILING,
            "histogram": hist,
        })
    return out


def _esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;"))


def _hist_svg(hist, n):
    parts = ['<svg %s viewBox="0 0 400 120" role="img" '
             'aria-label="IoU histogram">' % SVG_NS]
    for i, c in enumerate(hist):
        x = 8 + i * 38
        h = int(round(c / n * 100))
        y = 108 - h
        parts.append('<rect x="%d" y="%d" width="32" height="%d" '
                     'fill="#7aa2f7"/>' % (x, y, h))
    parts.append('<line x1="198" y1="4" x2="198" y2="108" stroke="#f7768e"'
                 ' stroke-dasharray="4 3"/>')
    parts.append("</svg>")
    return "".join(parts)


def _html(title, res_rows, total_samples, total_misses, verdict):
    L = ["<!doctype html>",
         '<html lang="en"><head><meta charset="utf-8">',
         "<title>%s</title>" % _esc(title),
         "<style>body{background:#11131a;color:#c0caf5;"
         "font-family:monospace;margin:2rem}"
         "h1{font-size:1.2rem}h3{font-size:1rem;margin-bottom:2px}"
         "table{border-collapse:collapse;margin:6px 0}"
         "td,th{border:1px solid #2a2e3f;padding:2px 8px}"
         ".bad{color:#f7768e}.ok{color:#9ece6a}</style></head><body>",
         "<h1>%s</h1>" % _esc(title),
         "<p>census: resolutions %d &middot; samples %d &middot; misses"
         " %d &middot; verdict <b>%s</b> (miss ceiling %.2f, miss"
         " threshold %.1f)</p>"
         % (len(res_rows), total_samples, total_misses, verdict,
            MISS_CEILING, MISS_THRESHOLD),
         "<h2>Calibration by resolution</h2>",
         "<table><tr><th>resolution</th><th>samples</th>"
         "<th>mean_iou</th><th>miss_rate</th><th>peak_bucket</th>"
         "<th>within_ceiling</th></tr>"]
    for r in res_rows:
        cls = "ok" if r["within_ceiling"] else "bad"
        L.append("<tr><td>%s</td><td>%d</td><td>%.3f</td><td>%.3f</td>"
                 "<td>%s</td><td class=\"%s\">%s</td></tr>"
                 % (r["resolution"], r["samples"],
                    r["mean_iou"], r["miss_rate"], r["peak_bucket"],
                    cls, "yes" if r["within_ceiling"] else "no"))
    L.append("</table>")
    for r in res_rows:
        L.append("<h3>%s (n=%d)</h3>" % (r["resolution"], r["samples"]))
        L.append(_hist_svg(r["histogram"], r["samples"]))
    L.append("<p>schema %s &middot; %d sample rows</p>" % (SCHEMA,
                                                           total_samples))
    L.append("</body></html>")
    return "\n".join(L) + "\n"


def run(text, title=None):
    """Parse + calibrate; returns (envelope, html)."""
    title = title or DEFAULT_TITLE
    groups = _parse(text)
    res_rows = summarize(groups)
    total_samples = sum(r["samples"] for r in res_rows)
    total_misses = sum(r["misses"] for r in res_rows)
    verdict = ("PASS" if all(r["within_ceiling"] for r in res_rows)
               else "FAIL")
    html = _html(title, res_rows, total_samples, total_misses, verdict)
    env = {
        "schema": SCHEMA,
        "title": title,
        "census": {
            "resolutions": len(res_rows),
            "samples": total_samples,
            "misses": total_misses,
        },
        "resolutions": res_rows,
        "verdict": verdict,
        "html_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
    }
    return env, html


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="cua_iou_calibration_card.py",
        description="CUA IoU calibration card (CSV->HTML, zero CDN).")
    ap.add_argument("input", help="CSV with header %s" % HEADER)
    ap.add_argument("--out", help="also write the HTML to this path")
    ap.add_argument("--json", action="store_true",
                    help="emit the JSON envelope instead of HTML")
    ap.add_argument("--title", help="override the card title")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 on FAIL instead of 3")
    a = ap.parse_args(argv)
    try:
        with open(a.input, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        print("%s: bad_input" % PREFIX, file=sys.stderr)
        return 2
    try:
        env, html = run(text, title=a.title)
    except IoucalError as e:
        print("%s: %s" % (PREFIX, e.code), file=sys.stderr)
        return 2
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(html)
        print("%s: wrote %s (sha256 %s) verdict %s"
              % (PREFIX, a.out, env["html_sha256"][:12], env["verdict"]),
              file=sys.stderr)
    if a.json:
        import json
        print(json.dumps(env, indent=2, sort_keys=True))
    else:
        sys.stdout.write(html)
    if a.fail_on_verdict and env["verdict"] == "FAIL":
        return 4
    return 0 if env["verdict"] == "PASS" else 3


if __name__ == "__main__":
    sys.exit(main())
