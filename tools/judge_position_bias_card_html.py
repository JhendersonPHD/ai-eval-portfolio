#!/usr/bin/env python3
"""Wave 269 — LLM-judge position-bias swap-delta card (CSV -> HTML, pure stdlib).

Reads CSV rows {pair_id, verdict_ab, verdict_ba} — an LLM judge scored the
same A/B answer pair in BOTH presentation orders (verdict names the winning
CANDIDATE: "a", "b", or "tie") — measures swap-flip rates and slot bias,
and renders a zero-CDN inline-SVG card: verdict banner + summary stats +
horizontal rate bars (flip rate with dashed gate line, first-slot win
share, tie rate) + per-pair table (flipped pairs first, pair_id asc) +
pinned html_sha256.

Swap laws (all exact Fractions, deterministic, no timestamps):
- Header must be exactly pair_id,verdict_ab,verdict_ba (bad_header).
- pair_id non-empty and unique (bad_pair / bad_dup); verdicts in
  {a, b, tie} (bad_verdict); MAX_RECORDS 400 (bad_max_records).
- A pair FLIPPED when verdict_ab != verdict_ba (any disagreement, tie
  included); flip_rate = flips / n_pairs exact.
- Gate: flip_rate <= --max-flip-rate (default "0.5") INCLUSIVE, else rc 3.
- Slot bias: in the _ab run candidate a is FIRST, in the _ba run
  candidate b is FIRST; first_wins = #(verdict_ab == "a") +
  #(verdict_ba == "b"); second_wins the complement over decisive votes;
  first_share = first_wins / (first_wins + second_wins) (ties excluded;
  0 when no decisive votes); tie_rate = ties / (2 * n_pairs).
- findings = ["flips"] when any pair flipped; first_flip = pair_id of
  the first flipped pair in table order (flipped-first, pair_id asc),
  "none" when clean.

Structural failures (rc 2, one code): bad_name, bad_header, bad_pair,
bad_dup, bad_verdict, bad_rows, bad_max_records, bad_title,
bad_max_flip_rate.

Exit codes: 0 clean (no flips) / 1 PASS with findings / 2 structural /
3 gate breach (flip rate above max) / 4 breach with --fail-on-verdict.

BOM prefix (utf-8-sig read), html.escape text, record-order invariant
(table sorted flipped-first + pair_id asc), zero-CDN inline SVG.

Sources (search_hub web 2026-12-22): dev.to "LLM-as-Judge Position Bias:
Swapping A/B Flipped 87 of 400 Verdicts"; arxiv.org/html/2611.37292v1
(disentangling/mitigating LLM-as-a-judge biases); aclanthology.org/
2026.groundlm-1.64 ("The Coin Flip Judge? Reliability and Bias");
arxiv.org/html/2606.01629v4 (benchmarking LLM-as-a-judge long-form);
nature.com/articles/s41746-026-03443-2 (cross-paradigm judge audit);
befailproof.ai/learn/llm-judge-bias (measuring judge bias).

Usage:
  python3 judge_position_bias_card_html.py --csv judge_position_bias_example.csv \
      --out runs/judge-position-bias/card.html
"""

import argparse
import csv
import hashlib
import html
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from pathlib import Path

PREFIX = "jpb"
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
VERDICTS = ("a", "b", "tie")
CSV_FIELDS = ["pair_id", "verdict_ab", "verdict_ba"]
DEFAULT_MAX_FLIP_RATE = "0.5"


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


def load_rows(path):
    """Read CSV rows; every law violation raises Structural."""
    try:
        with path.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames is None:
                raise Structural("bad_rows")
            if reader.fieldnames != CSV_FIELDS:
                raise Structural("bad_header", str(reader.fieldnames))
            rows = []
            seen = set()
            for rec in reader:
                pair = (rec.get("pair_id") or "").strip()
                if not pair:
                    raise Structural("bad_pair")
                if pair in seen:
                    raise Structural("bad_dup", pair)
                seen.add(pair)
                vab = (rec.get("verdict_ab") or "").strip()
                vba = (rec.get("verdict_ba") or "").strip()
                if vab not in VERDICTS or vba not in VERDICTS:
                    raise Structural("bad_verdict", "%s %s/%s" % (pair, vab, vba))
                rows.append({"pair_id": pair, "vab": vab, "vba": vba})
    except OSError:
        raise Structural("bad_name", str(path))
    if not rows:
        raise Structural("bad_rows")
    if len(rows) > MAX_RECORDS:
        raise Structural("bad_max_records", str(len(rows)))
    return rows


def analyze(rows, max_rate):
    """Flip + slot-bias census; exact Fractions; deterministic order."""
    pairs = []
    flips = 0
    first_wins = 0
    second_wins = 0
    ties = 0
    for r in rows:
        flipped = r["vab"] != r["vba"]
        if flipped:
            flips += 1
        for v, first_run in ((r["vab"], True), (r["vba"], False)):
            if v == "tie":
                ties += 1
            elif (first_run and v == "a") or (not first_run and v == "b"):
                first_wins += 1
            else:
                second_wins += 1
        pairs.append({"pair_id": r["pair_id"], "vab": r["vab"],
                      "vba": r["vba"], "flipped": flipped})
    pairs.sort(key=lambda p: (0 if p["flipped"] else 1, p["pair_id"]))
    n = len(pairs)
    decisive = first_wins + second_wins
    flip_rate = Fraction(flips, n)
    first_share = Fraction(first_wins, decisive) if decisive else Fraction(0)
    tie_rate = Fraction(ties, 2 * n)
    gate_passed = flip_rate <= max_rate
    findings = ["flips"] if flips else []
    first_flip = next((p["pair_id"] for p in pairs if p["flipped"]), "none")
    return {"pairs": pairs, "n_pairs": n, "flips": flips, "flip_rate": flip_rate,
            "first_wins": first_wins, "second_wins": second_wins,
            "decisive": decisive, "ties": ties, "tie_rate": tie_rate,
            "first_share": first_share, "gate_passed": gate_passed,
            "max_rate": max_rate, "findings": findings, "first_flip": first_flip}


def render_html(env, a):
    n_pairs = env["n_pairs"]
    flips = env["flips"]
    gate = env["gate_passed"]
    findings = env["findings"]
    verdict = "PASS" if gate else "FAIL"
    max_disp = html.escape(a.max_flip_rate)
    flip_disp = _dec(env["flip_rate"])
    first_disp = _dec(env["first_share"])
    banner_color = BANNER_PASS if gate else BANNER_FAIL

    # --- SVG: three rate bars; flip-rate bar carries the gate line --------
    LW = 170.0
    PW = 480.0
    CW = 14.0
    GAP = 16.0
    CH = (CW + GAP) * 3 + 26.0
    H = CH + 40.0
    bars = [
        ("flip rate", env["flip_rate"],
         "%s (%d/%d)" % (flip_disp, flips, n_pairs),
         BANNER_FAIL if not gate else BAR_COLOR),
        ("first-slot wins", env["first_share"],
         "%s (%d/%d)" % (first_disp, env["first_wins"], env["decisive"]),
         BAR_COLOR),
        ("tie rate", env["tie_rate"],
         "%s (%d/%d)" % (_dec(env["tie_rate"]), env["ties"], 2 * n_pairs),
         BAR_COLOR),
    ]
    parts = []
    parts.append('<svg xmlns="http://www.w3.org/2000/svg" width="%.1f" height="%.1f" '
                 'viewBox="0 0 %.1f %.1f" role="img">' % (LW + PW + 20.0, H, LW + PW + 20.0, H))
    parts.append('<rect width="100%%" height="100%%" fill="%s"/>' % PAGE_BG)
    parts.append('<text x="10.0" y="18" font-family="monospace" font-size="12" fill="%s">'
                 'swap-delta rates (bar = rate on 0..1; dashed = --max-flip-rate gate '
                 '%s on the flip-rate bar; red = gate breached)</text>'
                 % (MUTED_COLOR, max_disp))
    for i, (name, rate, label, color) in enumerate(bars):
        y = 30.0 + i * (CW + GAP)
        parts.append('<text x="10.0" y="%.1f" font-family="monospace" font-size="11" '
                     'fill="%s">%s</text>' % (y + CW - 3.0, TEXT_COLOR, html.escape(name)))
        for g in range(1, 10):
            gx = LW + PW * g // 10
            parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" '
                         'stroke-width="1"/>' % (gx, y - 3.0, gx, y + CW + 3.0, GRID_COLOR))
        bw = Fraction(rate) * PW
        parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"/>'
                     % (LW, y, float(bw), CW, color))
        if float(bw) > PW - 170.0:
            parts.append('<text x="%.1f" y="%.1f" font-family="monospace" font-size="11" '
                         'fill="#ffffff" text-anchor="end">%s</text>'
                         % (LW + float(bw) - 6.0, y + CW - 3.0, label))
        else:
            parts.append('<text x="%.1f" y="%.1f" font-family="monospace" font-size="11" '
                         'fill="%s">%s</text>'
                         % (LW + float(bw) + 6.0, y + CW - 3.0, TEXT_COLOR, label))
    gx = LW + float(min(Fraction(env["max_rate"]), Fraction(1)) * PW)
    parts.append('<line x1="%.1f" y1="24.0" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1.5" '
                 'stroke-dasharray="4 3"/>' % (gx, gx, CH + 16.0, BANNER_WARN))
    parts.append('<text x="%.1f" y="27" font-family="monospace" font-size="10" fill="%s">'
                 'max %s</text>' % (min(gx + 4.0, LW + PW - 55.0), BANNER_WARN, max_disp))
    parts.append('</svg>')

    # --- table: flipped pairs first, pair_id asc ---------------------------
    table = ['<table><thead><tr><th scope="col">Pair</th>'
             '<th scope="col">Verdict (A-first run)</th>'
             '<th scope="col">Verdict (B-first run)</th>'
             '<th scope="col">Flipped</th></tr></thead><tbody>']
    for p in env["pairs"]:
        table.append('<tr><th scope="row">%s</th><td>%s</td><td>%s</td><td>%s</td></tr>'
                     % (html.escape(p["pair_id"]), p["vab"], p["vba"],
                        "yes" if p["flipped"] else "no"))
    table.append('</tbody></table>')

    # --- stats + banner + shell --------------------------------------------
    stats = [("n_pairs", str(n_pairs)),
             ("n_flips", str(flips)),
             ("flip_rate", flip_disp),
             ("max_flip_rate", max_disp),
             ("first_slot_wins", str(env["first_wins"])),
             ("second_slot_wins", str(env["second_wins"])),
             ("decisive", str(env["decisive"])),
             ("tie_rate", _dec(env["tie_rate"])),
             ("findings", ", ".join(findings) if findings else "none"),
             ("html_sha256", "{SHA}")]
    stats_p = "<p>" + " | ".join("<strong>%s</strong> %s" % (k, html.escape(v))
                                 for k, v in stats) + "</p>"
    banner = ('<div class="banner" style="background:%s">%s &mdash; flip rate %s vs gate '
              '%s (inclusive); %d of %d pairs flipped; first-slot share %s of %d decisive '
              'votes</div>' % (banner_color, verdict, flip_disp, max_disp, flips, n_pairs,
                               first_disp, env["decisive"]))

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
    card.append('<div class="legend"><span style="color:%s">&#9632;</span> rate '
                '&nbsp; <span style="color:%s">&#9632;</span> flip-rate gate breach '
                '&nbsp; <span style="color:%s">- -</span> --max-flip-rate line</div>'
                % (BAR_COLOR, BANNER_FAIL, BANNER_WARN))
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
    ap.add_argument("--csv", required=True,
                    help="CSV rows pair_id,verdict_ab,verdict_ba")
    ap.add_argument("--out", required=True, help="output HTML path")
    ap.add_argument("--max-flip-rate", default=DEFAULT_MAX_FLIP_RATE,
                    help="gate on overall flip rate, exact Fraction, INCLUSIVE "
                         "(default %s)" % DEFAULT_MAX_FLIP_RATE)
    ap.add_argument("--title", default="Judge position-bias swap delta",
                    help="card title")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="exit 4 instead of 3 on gate breach")
    args = ap.parse_args(argv)

    try:
        rows = load_rows(Path(args.csv))
    except Structural as exc:
        print("%s: rc=2 %s %s" % (PREFIX, exc.code, exc.detail))
        return 2

    max_rate = _frac_or_none(args.max_flip_rate)
    if max_rate is None:
        print("%s: rc=2 bad_max_flip_rate %s" % (PREFIX, args.max_flip_rate))
        return 2
    if not args.title.strip():
        print("%s: rc=2 bad_title" % PREFIX)
        return 2

    env = analyze(rows, max_rate)
    text = render_html(env, args)
    out = Path(args.out)
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    except OSError as exc:
        print("%s: rc=2 bad_name %s" % (PREFIX, exc))
        return 2

    gate = env["gate_passed"]
    rc = 0
    if env["findings"]:
        rc = 1
    if not gate:
        rc = 3
    if not gate and args.fail_on_verdict:
        rc = 4
    line = ("%s: rc=%d verdict=%s pairs=%d flips=%d flip_rate=%s first_flip=%s first_share=%s"
            % (PREFIX, rc, "PASS" if gate else "FAIL", env["n_pairs"], env["flips"],
               _dec(env["flip_rate"]), env["first_flip"], _dec(env["first_share"])))
    if env["findings"]:
        line += " findings=" + ",".join(env["findings"])
    print(line)
    return rc


if __name__ == "__main__":
    import sys
    sys.exit(main())
