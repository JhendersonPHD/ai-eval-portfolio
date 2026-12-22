#!/usr/bin/env python3
"""inter_rater_agreement_matrix_html.py — inter-rater agreement matrix CLI.

Long-format rating CSV (item, evaluator, label) -> every evaluator pair's
percent agreement and Cohen's kappa, drawn as a dark-theme inline-SVG
heatmap inside a printable HTML page with a screen-reader data-table twin
and a machine envelope. Zero external CDN, pure stdlib, no clock, no RNG.

LAWS (all pinned by tools/test_inter_rater_agreement_matrix_html.py):
 1. CSV LAW: the header must be exactly item,evaluator,label (any order of
    the three, no extras, no missing); fields are whitespace-stripped; a
    blank item/evaluator/label is `ia:empty_field`; a repeated
    (item, evaluator) pair is `ia:dup_rating`; labels are case-SENSITIVE
    (no normalisation is applied anywhere).
 2. ORDER LAW: items and evaluators render in CSV first-appearance order;
    pairs are the i<j combinations of that order. Nothing sorts.
 3. COUNT LAW: >= 2 evaluators (`ia:evaluator_count`, rc 1); every
    evaluator appears in >= 1 rating row, so >= 1 item is structural.
 4. COMMON-ITEMS LAW: a pair's statistics use ONLY the items BOTH raters
    rated; n_common is reported per pair and drives the small-n flag.
 5. AGREEMENT LAW: po = agreements / n_common, displayed as a percentage
    and as the heatmap colour coordinate (0 -> RAMP_LOW, 100 -> RAMP_HIGH).
 6. KAPPA LAW: pe = sum_l p_a(l) * p_b(l) over the commonly-rated items
    (Cohen 1960 marginals, NOT Fleiss); kappa = (po - pe) / (1 - pe).
    pe == 1 exactly -> kappa UNDEFINED with reason `pe_eq_1` (an em dash,
    never a fake 0 or 1); n_common == 0 -> reason `no_common_items`.
 7. BAND LAW: Landis & Koch interpretation of kappa: < 0 poor; 0-0.20
    slight; 0.21-0.40 fair; 0.41-0.60 moderate; 0.61-0.80 substantial;
    0.81-1.00 almost perfect. The band travels in the envelope, the table
    and the tooltip — colour is never the only channel.
 8. SYMMETRY LAW: po and kappa are symmetric in the two raters; the
    diagonal is the self pair (po 100%, kappa 1 unless pe == 1) and is
    drawn as a bordered "self" cell, never as data.
 9. PER-EVALUATOR LAW: mean_kappa is the mean of an evaluator's DEFINED
    off-diagonal kappas only; undefined pairs are excluded, and an
    evaluator with no defined pair gets null, never 0.
10. GATE LAW: rc 0 on success; rc 1 on any `ia:` violation, io error or
    check drift; rc 3 when zero rows or EVERY pair is undefined
    (`ia:all_undefined`) — a matrix with no defined kappa proves nothing.
11. ZERO-CDN LAW: no external reference of any kind (no xmlns, no URL, no
    <script>, no <link>, no @import) in the rendered artefact.
12. CONTRAST LAW: per-cell text colour is the higher-contrast of
    TEXT_LIGHT / TEXT_DARK against that cell's ramp fill; the worst pair
    is pinned >= 4.5:1 (WCAG 2.2 SC 1.4.3). Every cell prints its po
    percentage AND its kappa as text, so colour is never the only channel.
13. DETERMINISM LAW: no clock, no RNG, no hostname; the same input bytes
    render byte-identically from any working directory.
14. CHECK LAW: `--check FILE` reads the committed file BEFORE any write,
    so a drift leaves the committed bytes untouched.
15. STDOUT LAW: stdout carries exactly one artefact (the HTML or the JSON
    envelope); every diagnostic goes to stderr.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from typing import Any, Dict, List, Optional

SCHEMA = "l3-portfolio/inter-rater-agreement-matrix/v1"
SMALL_N = 5  # n_common below this raises a small_common_n finding

# --- Obsidian graphite palette (site/style.css :root + sibling tools) ------
BG = "#0b0f15"          # page backdrop
CARD = "#11151d"        # card / table head / self cell
UNDEF_FILL = "#151b26"  # undefined off-diagonal cell
RAMP_LOW = "#162030"    # percent agreement 0
RAMP_HIGH = "#1a6f90"   # percent agreement 100; luminance 0.1360 keeps
                        # TEXT_LIGHT above the 4.5:1 floor at the top
BORDER = "#5c6e88"      # cell stroke, >= 3:1 vs BG (SC 1.4.11)
TEXT_LIGHT = "#eef2f8"
TEXT_DARK = "#0b0f15"
FG = "#e6edf3"          # page text
MUTED = "#b9c5d8"       # secondary text
DIAG = "#f7b955"        # self-cell inset stroke
EM_DASH = "\u2014"

FONT_STACK = ("system-ui,-apple-system,'Segoe UI',Inter,Roboto,"
              "'Helvetica Neue',Arial,sans-serif")

# --- crisp integer geometry ------------------------------------------------
CELL = 96
GAP = 2
PITCH = CELL + GAP
TOP = 76                # column-label gutter
LEFT = 116              # row-label gutter
LABEL_MAX = 14

LAWS = [
    "CSV LAW: header exactly item,evaluator,label (any order, no extras); "
    "fields whitespace-stripped; blank field = ia:empty_field; repeated "
    "(item, evaluator) = ia:dup_rating; labels case-sensitive.",
    "ORDER LAW: items and evaluators in CSV first-appearance order; pairs "
    "are the i<j combinations of that order; nothing sorts.",
    "COUNT LAW: >= 2 evaluators (ia:evaluator_count, rc 1); every "
    "evaluator appears in >= 1 rating row, so >= 1 item is structural.",
    "COMMON-ITEMS LAW: pair statistics use ONLY items both raters rated; "
    "n_common is reported per pair.",
    "AGREEMENT LAW: po = agreements / n_common as a percentage; it is "
    "also the heatmap colour coordinate (0 -> RAMP_LOW, 100 -> RAMP_HIGH).",
    "KAPPA LAW: pe = sum_l p_a(l) p_b(l) over common items (Cohen 1960 "
    "marginals, not Fleiss); kappa = (po - pe) / (1 - pe); pe == 1 -> "
    "undefined (pe_eq_1, em dash, never a fake 0 or 1); n_common == 0 -> "
    "no_common_items.",
    "BAND LAW (Landis & Koch): < 0 poor; 0-0.20 slight; 0.21-0.40 fair; "
    "0.41-0.60 moderate; 0.61-0.80 substantial; 0.81-1.00 almost perfect. "
    "Band rides in envelope, table and tooltip.",
    "SYMMETRY LAW: po and kappa symmetric in the raters; the diagonal is "
    "the self pair drawn as a bordered 'self' cell, never data.",
    "PER-EVALUATOR LAW: mean_kappa averages an evaluator's DEFINED "
    "off-diagonal kappas only; no defined pair -> null, never 0.",
    "GATE LAW: rc 0 success; rc 1 violation / io / check drift; rc 3 when "
    "zero rows or every pair undefined (ia:all_undefined).",
    "ZERO-CDN LAW: no xmlns, URL, script, link or @import in the artefact.",
    "CONTRAST LAW: cell text = higher-contrast of light/dark against the "
    "ramp fill, worst pair >= 4.5:1 (SC 1.4.3); every cell prints po AND "
    "kappa as text so colour is never the only channel.",
    "DETERMINISM LAW: no clock, no RNG, no hostname; byte-identical "
    "renders from any working directory.",
    "CHECK LAW: --check reads the committed file BEFORE any write, so a "
    "drift leaves the committed bytes untouched.",
    "STDOUT LAW: stdout carries exactly one artefact; diagnostics go to "
    "stderr.",
]

SOURCES = [
    "https://softwarepatternslexicon.com/machine-learning/model-validation-and-evaluation-patterns/advanced-evaluation-metrics/cohens-kappa/",
    "https://statfas.com/blogs/cohens-kappa-explained-inter-rater-agreement",
    "https://www.themera.io/en/blog/intercoder-reliability-cohens-kappa",
    "https://rsleep.org/reference/ckappa.html",
]


class Violation(Exception):
    """An `ia:`-prefixed validation break (rc 1)."""


class Gate(Exception):
    """Nothing to prove: every pair undefined (rc 3)."""


# --- colour maths ----------------------------------------------------------

def _lin(c: int) -> float:
    v = c / 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def luminance(hex_colour: str) -> float:
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def ramp(t: float) -> str:
    """2-stop sRGB lerp RAMP_LOW -> RAMP_HIGH, monotone in luminance."""
    t = min(1.0, max(0.0, t))
    a = RAMP_LOW.lstrip("#")
    b = RAMP_HIGH.lstrip("#")
    out = []
    for i in (0, 2, 4):
        ca = int(a[i:i + 2], 16)
        cb = int(b[i:i + 2], 16)
        out.append(round(ca + (cb - ca) * t))
    return "#%02x%02x%02x" % tuple(out)


def pick_text(fill: str) -> str:
    """The higher-contrast of TEXT_LIGHT / TEXT_DARK against `fill`."""
    return (TEXT_LIGHT if contrast(TEXT_LIGHT, fill)
            >= contrast(TEXT_DARK, fill) else TEXT_DARK)


def esc(s: Any) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def trunc(s: str) -> str:
    return s if len(s) <= LABEL_MAX else s[:LABEL_MAX - 1] + "\u2026"


# --- parsing ---------------------------------------------------------------

COLUMNS = ("item", "evaluator", "label")


def parse_ratings(path: Any) -> Dict[str, Any]:
    """Long CSV -> {items, evaluators, labels, ratings}. Raises Violation."""
    items: List[str] = []
    evaluators: List[str] = []
    labels: List[str] = []
    ratings: Dict[str, Dict[str, str]] = {}
    seen_pairs: set = set()
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        fields = reader.fieldnames or []
        if set(fields) != set(COLUMNS):
            raise Violation("ia:columns found=%s expected=item,evaluator,label"
                            % ",".join(fields))
        rowno = 1
        for row in reader:
            rowno += 1
            item = (row["item"] or "").strip()
            ev = (row["evaluator"] or "").strip()
            lab = (row["label"] or "").strip()
            if not item or not ev or not lab:
                raise Violation("ia:empty_field row=%d" % rowno)
            if (item, ev) in seen_pairs:
                raise Violation("ia:dup_rating item=%s evaluator=%s" % (item, ev))
            seen_pairs.add((item, ev))
            if item not in items:
                items.append(item)
            if ev not in evaluators:
                evaluators.append(ev)
                ratings[ev] = {}
            if lab not in labels:
                labels.append(lab)
            ratings[ev][item] = lab
    if len(evaluators) < 2:
        raise Violation("ia:evaluator_count %d (need >= 2)" % len(evaluators))
    return {"items": items, "evaluators": evaluators, "labels": labels,
            "ratings": ratings}


# --- maths -----------------------------------------------------------------

def band_of(kappa: float) -> str:
    """Landis & Koch interpretation bands, half-open at the top of each."""
    if kappa < 0:
        return "poor"
    if kappa <= 0.20:
        return "slight"
    if kappa <= 0.40:
        return "fair"
    if kappa <= 0.60:
        return "moderate"
    if kappa <= 0.80:
        return "substantial"
    return "almost perfect"


def pair_stats_for(ev_a: str, ratings_a: Dict[str, str], ev_b: str,
                   ratings_b: Dict[str, str],
                   items: List[str]) -> Dict[str, Any]:
    """Cohen's kappa + percent agreement for ONE ordered pair of raters."""
    common = [it for it in items if it in ratings_a and it in ratings_b]
    n = len(common)
    if n == 0:
        return {"a": ev_a, "b": ev_b, "n_common": 0, "agreements": 0,
                "po_pct": None, "pe": None, "kappa": None, "band": None,
                "undefined_reason": "no_common_items"}
    agr = sum(1 for it in common if ratings_a[it] == ratings_b[it])
    po = 100.0 * agr / n
    cnt_a: Dict[str, int] = {}
    cnt_b: Dict[str, int] = {}
    for it in common:
        cnt_a[ratings_a[it]] = cnt_a.get(ratings_a[it], 0) + 1
        cnt_b[ratings_b[it]] = cnt_b.get(ratings_b[it], 0) + 1
    pe = sum((cnt_a.get(lab, 0) / n) * (cnt_b.get(lab, 0) / n)
             for lab in set(cnt_a) | set(cnt_b))
    out: Dict[str, Any] = {"a": ev_a, "b": ev_b, "n_common": n,
                           "agreements": agr, "po_pct": round(po, 1),
                           "pe": round(pe, 4), "undefined_reason": None}
    if pe == 1.0:
        out["kappa"] = None
        out["band"] = None
        out["undefined_reason"] = "pe_eq_1"
    else:
        kappa = (po / 100.0 - pe) / (1.0 - pe)
        out["kappa"] = round(kappa, 4)
        out["band"] = band_of(kappa)
    return out


def compute_pairs(evaluators: List[str], ratings: Dict[str, Dict[str, str]],
                  items: List[str]) -> List[Dict[str, Any]]:
    """All i<j pairs in evaluator order (ORDER LAW)."""
    pairs = []
    for i in range(len(evaluators)):
        for j in range(i + 1, len(evaluators)):
            ea, eb = evaluators[i], evaluators[j]
            pairs.append(pair_stats_for(ea, ratings[ea], eb, ratings[eb],
                                        items))
    return pairs


def per_evaluator(evaluators: List[str], ratings: Dict[str, Dict[str, str]],
                  pairs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    for ev in evaluators:
        ks = [p["kappa"] for p in pairs
              if p["kappa"] is not None and ev in (p["a"], p["b"])]
        out.append({
            "evaluator": ev,
            "items_rated": len(ratings[ev]),
            "pairs_defined": len(ks),
            "mean_kappa": (round(sum(ks) / len(ks), 4) if ks else None),
            "min_kappa": (round(min(ks), 4) if ks else None),
            "max_kappa": (round(max(ks), 4) if ks else None),
        })
    return out


def collect_findings(pairs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for p in pairs:
        who = "%s x %s" % (p["a"], p["b"])
        if p["kappa"] is not None and p["kappa"] < 0:
            out.append({"kind": "negative_kappa", "pair": who,
                        "kappa": p["kappa"],
                        "detail": "agreement below chance expectation"})
        if p["n_common"] and p["n_common"] < SMALL_N:
            out.append({"kind": "small_common_n", "pair": who,
                        "n_common": p["n_common"],
                        "detail": "n_common < %d: kappa is noisy" % SMALL_N})
        if p["undefined_reason"]:
            out.append({"kind": "undefined_pair", "pair": who,
                        "reason": p["undefined_reason"],
                        "detail": "kappa undefined (%s)"
                                  % p["undefined_reason"]})
    return out


def cell_fill(p: Dict[str, Any]) -> str:
    if p["po_pct"] is None:
        return UNDEF_FILL
    return ramp(p["po_pct"] / 100.0)


def min_text_contrast(pairs: List[Dict[str, Any]]) -> float:
    ratios = [contrast(pick_text(cell_fill(p)), cell_fill(p))
              for p in pairs if p["po_pct"] is not None]
    return min(ratios) if ratios else float("inf")


# --- envelope --------------------------------------------------------------

def build_env(parsed: Dict[str, Any], title: Optional[str],
              source: str) -> Dict[str, Any]:
    items = parsed["items"]
    evaluators = parsed["evaluators"]
    ratings = parsed["ratings"]
    pairs = compute_pairs(evaluators, ratings, items)
    defined = [p for p in pairs if p["kappa"] is not None]
    if not defined:
        raise Gate("ia:all_undefined %d pairs, none defined" % len(pairs))
    env: Dict[str, Any] = {
        "schema": SCHEMA,
        "tool": "inter_rater_agreement_matrix_html.py",
        "caption": (title or "Inter-rater agreement matrix "
                    "(percent agreement + Cohen's kappa)"),
        "source_note": source,
        "n_items": len(items),
        "n_evaluators": len(evaluators),
        "items": items,
        "evaluators": evaluators,
        "labels": parsed["labels"],
        "pairs": pairs,
        "per_evaluator": per_evaluator(evaluators, ratings, pairs),
        "findings": collect_findings(pairs),
        "contrast_min_text": round(min_text_contrast(pairs), 3),
        "sources": SOURCES,
    }
    return env


# --- SVG -------------------------------------------------------------------

def _text(x: float, y: float, s: str, size: int, fill: str,
          weight: str = "normal", anchor: str = "start") -> str:
    return ('<text x="%d" y="%d" font-size="%d" fill="%s" font-weight="%s" '
            'text-anchor="%s" font-family="%s">%s</text>'
            % (x, y, size, fill, weight, anchor, FONT_STACK, esc(s)))


def _fmt_kappa(p: Dict[str, Any]) -> str:
    if p["kappa"] is None:
        return EM_DASH
    return "%.2f" % p["kappa"]


def _fmt_po(p: Dict[str, Any]) -> str:
    if p["po_pct"] is None:
        return EM_DASH
    return "%.1f%%" % p["po_pct"]


def _tip(p: Dict[str, Any], self_pair: bool = False) -> str:
    who = "%s x %s" % (p["a"], p["b"])
    if self_pair:
        return "%s: self pair, po 100%%" % p["a"]
    if p["po_pct"] is None:
        return "%s: no commonly rated items" % who
    if p["kappa"] is None:
        return ("%s: %.1f%% agreement (%d/%d common items), "
                "kappa undefined (%s)"
                % (who, p["po_pct"], p["agreements"], p["n_common"],
                   p["undefined_reason"]))
    return ("%s: %.1f%% agreement (%d/%d common items), Cohen kappa %.2f "
            "(%s)" % (who, p["po_pct"], p["agreements"], p["n_common"],
                      p["kappa"], p["band"]))


def build_svg(env: Dict[str, Any]) -> str:
    evaluators = env["evaluators"]
    n = len(evaluators)
    w = LEFT + n * PITCH + 16
    h = TOP + n * PITCH + 16
    out: List[str] = []
    out.append('<svg width="%d" height="%d" viewBox="0 0 %d %d" '
               'role="img" aria-label="%s">'
               % (w, h, w, h, esc(env["caption"])))
    out.append("<title>%s</title>" % esc(env["caption"]))
    out.append("<desc>Rows and columns are evaluators in CSV "
               "first-appearance order. Cell colour encodes percent "
               "agreement (0 = darkest, 100 = brightest). The large number "
               "in each cell is percent agreement, the small number is "
               "Cohen's kappa computed over commonly-rated items only; "
               "undefined kappas show an em dash. The bordered diagonal "
               "cells are self pairs, not data. Landis &amp; Koch bands "
               "are named in the tooltips and the data table.</desc>")
    # column labels
    for j, ev in enumerate(evaluators):
        x = LEFT + j * PITCH + CELL // 2
        out.append(_text(x, TOP - 12, trunc(ev), 12, FG, "600", "middle"))
        if len(ev) > LABEL_MAX:
            out.append('<title>%s</title>' % esc(ev))
    # row labels
    for i, ev in enumerate(evaluators):
        y = TOP + i * PITCH + CELL // 2 + 4
        out.append(_text(LEFT - 10, y, trunc(ev), 12, FG, "600", "end"))
    # cells
    pair_ix = {(p["a"], p["b"]): p for p in env["pairs"]}
    for i in range(n):
        for j in range(n):
            x = LEFT + j * PITCH
            y = TOP + i * PITCH
            if i == j:
                out.append('<rect x="%d" y="%d" width="%d" height="%d" '
                           'fill="%s" stroke="%s" stroke-width="2" '
                           'rx="4"><title>%s</title></rect>'
                           % (x, y, CELL, CELL, CARD, DIAG,
                              esc("%s: self pair" % evaluators[i])))
                out.append(_text(x + CELL // 2, y + CELL // 2 + 4, "self",
                                 12, MUTED, "normal", "middle"))
                continue
            ei, ej = evaluators[i], evaluators[j]
            p = pair_ix.get((ei, ej)) or pair_ix.get((ej, ei))
            fill = cell_fill(p)
            tcol = pick_text(fill)
            tip = _tip(p)
            out.append('<rect x="%d" y="%d" width="%d" height="%d" '
                       'fill="%s" stroke="%s" stroke-width="1" '
                       'rx="4"><title>%s</title></rect>'
                       % (x, y, CELL, CELL, fill, BORDER, esc(tip)))
            cy = y + CELL // 2
            out.append(_text(x + CELL // 2, cy - 4, _fmt_po(p), 15, tcol,
                             "600", "middle"))
            out.append(_text(x + CELL // 2, cy + 16,
                             "k %s" % _fmt_kappa(p), 11, tcol,
                             "normal", "middle"))
    out.append("</svg>")
    return "".join(out)


# --- HTML ------------------------------------------------------------------

CSS = """
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:#0b0e14;color:#c9d1d9;
font-family:system-ui,-apple-system,'Segoe UI',Inter,Roboto,'Helvetica Neue',
Arial,sans-serif;font-size:15px;line-height:1.5}
.wrap{max-width:1180px;margin:0 auto;padding:28px 20px 48px}
h1{font-size:24px;color:#e6edf3;margin:0 0 6px}
.sub{color:#9aa7b4;font-size:13px;margin:0 0 22px}
.card{background:#11151d;border:1px solid #232b38;border-radius:10px;
padding:18px;margin:0 0 22px;overflow-x:auto}
.card h2{font-size:16px;color:#e6edf3;margin:0 0 10px}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{border:1px solid #2a3342;padding:6px 9px;text-align:right}
th{background:#161c26;color:#e6edf3;text-align:right}
td:first-child,th:first-child,td:nth-child(2),th:nth-child(2)
{text-align:left}
caption{caption-side:top;text-align:left;color:#9aa7b4;font-size:12px;
padding:0 0 8px}
.flag{border-left:4px solid #f7b955;background:#1a1710;color:#e8d9b5;
padding:10px 14px;border-radius:6px;margin:0 0 22px;font-size:13px}
.legend{display:flex;gap:0;align-items:center;margin:10px 0 4px;
flex-wrap:wrap}
.legend .sw{width:34px;height:16px;border:1px solid #5c6e88}
.legend .lb{color:#9aa7b4;font-size:12px;margin:0 8px 0 4px}
.bands{color:#9aa7b4;font-size:12px;margin:6px 0 0}
.laws{background:#0d1117;border:1px solid #232b38;border-radius:10px;
padding:16px 20px}
.laws h2{font-size:15px;color:#e6edf3;margin:0 0 10px}
.laws ol{margin:0;padding-left:20px}
.laws li{margin:0 0 7px;color:#9aa7b4;font-size:13px}
svg{max-width:100%;height:auto}
@media print{
body{background:#fff;color:#111}
.sub,caption,.laws li,.flag,.legend .lb,.bands{color:#333}
.card,.laws{background:#fff;border-color:#555}
.card h2,.laws h2,h1{color:#111}
th{background:#eee;color:#111}
th,td{border-color:#555}
.flag{background:#fff;border-left-color:#555;color:#111}
}
"""

BAND_TEXT = ("kappa bands (Landis &amp; Koch): &lt;0 poor &middot; "
             "0.00&ndash;0.20 slight &middot; 0.21&ndash;0.40 fair "
             "&middot; 0.41&ndash;0.60 moderate &middot; 0.61&ndash;0.80 "
             "substantial &middot; 0.81&ndash;1.00 almost perfect")


def _legend_html() -> str:
    out = ['<div class="legend" aria-hidden="true">']
    out.append('<span class="lb">percent agreement:</span>')
    for k in range(6):
        v = k * 20
        out.append('<span class="sw" style="background:%s"></span>'
                   % ramp(v / 100.0))
        out.append('<span class="lb">%d%%</span>' % v)
    out.append("</div>")
    out.append('<p class="bands">%s</p>' % BAND_TEXT)
    return "".join(out)


def build_html(env: Dict[str, Any], svg: str) -> str:
    out: List[str] = []
    out.append("<!DOCTYPE html>")
    out.append('<html lang="en"><head><meta charset="utf-8">')
    out.append('<meta name="viewport" content="width=device-width,'
               'initial-scale=1">')
    out.append("<title>%s</title>" % esc(env["caption"]))
    out.append('<style>%s</style></head><body><div class="wrap">' % CSS)
    out.append("<h1>%s</h1>" % esc(env["caption"]))
    n_pairs = len(env["pairs"])
    n_defined = sum(1 for p in env["pairs"] if p["kappa"] is not None)
    out.append('<p class="sub">synthetic rating fixture &middot; rows and '
               "columns = <b>evaluators</b> in CSV order &middot; colour = "
               "<b>percent agreement</b> &middot; small number = <b>Cohen's "
               "kappa</b> over commonly-rated items &middot; n_items = %d "
               "&middot; n_evaluators = %d &middot; %d pairs, %d defined "
               "kappas</p>" % (env["n_items"], env["n_evaluators"], n_pairs,
                               n_defined))
    if env["findings"]:
        out.append('<div class="flag"><b>findings</b><br>%s</div>'
                   % "<br>".join(esc("[%s] %s: %s" % (f["kind"], f["pair"],
                                       f["detail"]))
                                 for f in env["findings"]))
    out.append('<div class="card"><h2>Agreement heatmap</h2>%s%s</div>'
               % (svg, _legend_html()))
    # data-table twin
    out.append('<div class="card"><h2>Pair values (screen-reader twin)</h2>')
    out.append("<table><caption>Percent agreement, expected agreement pe "
               "and Cohen's kappa for every evaluator pair, in CSV order. "
               "n_common = items both raters rated; an em dash means the "
               "kappa is undefined for the named reason.</caption><thead><tr>"
               "<th>rater A</th><th>rater B</th><th>n_common</th>"
               "<th>agreements</th><th>po %%</th><th>pe</th><th>kappa</th>"
               "<th>band</th><th>undefined reason</th></tr></thead><tbody>")
    for p in env["pairs"]:
        kappa = EM_DASH if p["kappa"] is None else "%.4f" % p["kappa"]
        pe = EM_DASH if p["pe"] is None else "%.4f" % p["pe"]
        band = EM_DASH if p["band"] is None else p["band"]
        reason = EM_DASH if p["undefined_reason"] is None else p["undefined_reason"]
        po = EM_DASH if p["po_pct"] is None else "%.1f" % p["po_pct"]
        out.append("<tr><td>%s</td><td>%s</td><td>%d</td><td>%d</td>"
                   "<td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td>"
                   "</tr>" % (esc(p["a"]), esc(p["b"]), p["n_common"],
                              p["agreements"], po, pe, kappa, esc(band),
                              esc(reason)))
    out.append("</tbody></table></div>")
    # per-evaluator table
    out.append('<div class="card"><h2>Per-evaluator statistics</h2>')
    out.append("<table><caption>Mean / min / max Cohen's kappa over each "
               "evaluator's DEFINED off-diagonal pairs. Undefined pairs are "
               "excluded from the mean; an evaluator with no defined pair "
               "gets an em dash, never 0.</caption><thead><tr>"
               "<th>evaluator</th><th>items rated</th>"
               "<th>pairs defined</th><th>mean kappa</th><th>min kappa</th>"
               "<th>max kappa</th></tr></thead><tbody>")
    for e in env["per_evaluator"]:
        def fmt(v: Any) -> str:
            return EM_DASH if v is None else "%.4f" % v
        out.append("<tr><td>%s</td><td>%d</td><td>%d</td><td>%s</td>"
                   "<td>%s</td><td>%s</td></tr>"
                   % (esc(e["evaluator"]), e["items_rated"],
                      e["pairs_defined"], fmt(e["mean_kappa"]),
                      fmt(e["min_kappa"]), fmt(e["max_kappa"])))
    out.append("</tbody></table></div>")
    # laws disclosure
    out.append('<div class="laws"><h2>Laws &amp; disclosure</h2><ol>')
    for law in LAWS:
        out.append("<li>%s</li>" % esc(law))
    out.append("</ol></div>")
    out.append("</div></body></html>")
    return "".join(out)


# --- orchestration ---------------------------------------------------------

def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="inter_rater_agreement_matrix_html.py",
        description="Long-format rating CSV -> pairwise percent agreement "
                    "and Cohen's kappa as an accessible dark-theme "
                    "inline-SVG heatmap in a printable HTML page (zero "
                    "external CDN, pure stdlib).")
    ap.add_argument("csv_file", type=str)
    ap.add_argument("--out", type=str, default=None,
                    help="write the HTML here instead of stdout")
    ap.add_argument("--results", type=str, default=None,
                    help="write the results.json envelope here")
    ap.add_argument("--title", type=str, default=None)
    ap.add_argument("--check", type=str, default=None,
                    help="compare a committed HTML byte-for-byte")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope instead of the HTML")
    args = ap.parse_args(argv)
    try:
        parsed = parse_ratings(args.csv_file)
        env = build_env(parsed, args.title, args.csv_file)
    except Violation as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Gate as exc:
        print(str(exc), file=sys.stderr)
        return 3
    except OSError as exc:
        print("ia:io %s" % exc, file=sys.stderr)
        return 1
    svg = build_svg(env)
    page = build_html(env, svg)
    env_json = {k: v for k, v in env.items() if not k.startswith("_")}
    if args.check is not None:
        try:
            with open(args.check, encoding="utf-8") as fh:
                committed = fh.read()
        except OSError as exc:
            print("ia:io %s" % exc, file=sys.stderr)
            return 1
        if committed != page:
            print("ia:check_drift", file=sys.stderr)
            return 1
        print("ia:check_ok %d bytes" % len(page.encode("utf-8")),
              file=sys.stderr)
        return 0
    if args.out:
        try:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(page)
            if args.results:
                with open(args.results, "w", encoding="utf-8") as fh:
                    json.dump(env_json, fh, indent=1, ensure_ascii=False)
                    fh.write("\n")
        except OSError as exc:
            print("ia:io %s" % exc, file=sys.stderr)
            return 1
        print("wrote %s (%d bytes), evaluators=%d, items=%d, pairs=%d, "
              "defined=%d, min text contrast %.3f:1"
              % (args.out, len(page.encode("utf-8")), env["n_evaluators"],
                 env["n_items"], len(env["pairs"]),
                 sum(1 for p in env["pairs"] if p["kappa"] is not None),
                 env["contrast_min_text"]), file=sys.stderr)
        return 0
    if args.json:
        print(json.dumps(env_json, indent=1, ensure_ascii=False))
        return 0
    sys.stdout.write(page)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())