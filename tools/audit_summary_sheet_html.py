#!/usr/bin/env python3
"""audit_summary_sheet_html.py — executive one-page audit summary sheet (JSON -> HTML).

Compiles a synthetic evaluation-findings document (verdict + 1..24 findings)
into a PRINTABLE single-file obsidian-editorial HTML client deliverable sheet:
grade banner, severity-ranked findings bands, per-finding recommendation
lines, zero external CDN, zero JS, ``@media print``.

Schema: l3-portfolio/audit-summary-sheet/v1

    {
      "schema": "l3-portfolio/audit-summary-sheet/v1",
      "title": "...",          # optional; default "Audit summary sheet"
      "client": "...",         # optional non-empty string
      "audit_date": "...",     # optional non-empty string (INPUT-driven only:
                               #   the sheet embeds no clock — determinism)
      "verdict": {
        "grade": "A"|"B"|"C"|"D",   # required
        "headline": "..."           # required non-empty string
      },
      "findings": [                  # required, 1..24, input order
        {
          "area": "...",             # optional non-empty string
          "severity": "critical"|"high"|"medium"|"low",  # required
          "finding": "...",          # required non-empty string
          "recommendation": "...",   # required non-empty string
          "effort": "s"|"m"|"l",     # optional
          "href": "runs/..."         # optional evidence link
        }
      ]
    }

Laws (pinned by test_audit_summary_sheet_html.py):
 1. SCHEMA law — ``schema`` must equal the pinned string exactly.
 2. VERDICT law — ``verdict`` object required; ``grade`` in {A,B,C,D};
    ``headline`` non-empty string.
 3. FINDINGS law — ``findings`` list of 1..24 dicts; each needs
    ``severity`` in the four-value ramp, non-empty ``finding`` and
    ``recommendation``; ``area``/``effort``/``href`` optional
    (``effort`` in {s,m,l}).
 4. SEVERITY-BAND law — bands render in FIXED rank order
    critical -> high -> medium -> low; within a band, FIRST-APPEARANCE
    input order, NEVER sorted; zero-count bands are omitted as sections
    but always appear in the stats line.
 5. STATS law — the header stats line always reports
    "%d findings · %d critical · %d high · %d medium · %d low"
    (all four counts, including zeros).
 6. GRADE-BAND law — A/B grade badge uses the pass hex, C the amber hex,
    D the warn hex (print-color-adjust:exact keeps them on paper).
 7. DETERMINISM law — no clock, no timezone, no run metadata; ``audit_date``
    is echoed only when present in the input; two renders of one input are
    byte-identical.
 8. ONE-PAGE law — single file, inline ``<style>`` only, zero external CDN,
    zero ``<script>``, ``@media print`` + ``print-color-adjust: exact``,
    max-width 52rem compact sheet.
 9. HOUSE PALETTE law — pinned hexes (bg ``#070b13``, card ``#101828``,
    text ``#e6edf7``, muted ``#93a4bc``, dim ``#64748b``, obsidian
    ``#a882ff``, pass ``#38bdf8``, warn ``#fb7185``) plus the severity
    amber ``#fbbf24`` shared with the w290 reading-index family.
10. FAIL-CLOSED law — every violation raises a pinned kind name; the CLI
    prints ``audit_summary_sheet_html: <kind>`` to stderr and returns 2.
    Kinds: not-object, bad-schema, bad-title, bad-client, bad-audit-date,
    verdict-not-object, bad-grade, bad-headline, findings-not-list,
    bad-finding-count, bad-finding-entry, bad-severity, bad-finding-text,
    bad-recommendation, bad-area, bad-effort, bad-href (17).
11. CLI law — ``--json`` prints the payload
    {schema,title,client?,findings,severity_counts,total,grade,bytes};
    ``--title`` overrides the document title; ``--out`` writes atomically
    (tmp + ``os.replace``, parents made) with stdout byte-parity; rc 0/2.

Complements sibling sheets (one-pager-card = case-study marketing card,
rubric/explainer sheets = role/beat surfaces, reading-index-grid = study
grid) as the AUDIT-deliverable surface: same domain, findings-in-verdict-out.
"""

from __future__ import annotations

import json
import os
import sys

SCHEMA = "l3-portfolio/audit-summary-sheet/v1"

DEFAULT_TITLE = "Audit summary sheet"
MIN_ITEMS = 1
MAX_ITEMS = 24

# SEVERITY-BAND law: fixed rank order, critical first.
SEVERITIES = ("critical", "high", "medium", "low")
EFFORTS = ("s", "m", "l")
GRADES = ("A", "B", "C", "D")

# --- house palette (pinned, obsidian-editorial family) -----------------------
C_BG = "#070b13"
C_CARD = "#101828"
C_LINE = "rgba(148, 163, 184, 0.16)"
C_TEXT = "#e6edf7"
C_MUTED = "#93a4bc"
C_DIM = "#64748b"
C_OBSIDIAN = "#a882ff"
C_PASS = "#38bdf8"
C_WARN = "#fb7185"
C_AMBER = "#fbbf24"

STYLE = (
    ":root{--bg:%(bg)s;--card:%(card)s;--line:%(line)s;--text:%(text)s;"
    "--muted:%(muted)s;--dim:%(dim)s;--obsidian:%(obsidian)s;"
    "--pass:%(pass)s;--warn:%(warn)s;--amber:%(amber)s}"
    "*{box-sizing:border-box}"
    "body{margin:0;background:var(--bg);color:var(--text);"
    "font-family:Georgia,'Times New Roman',serif;line-height:1.5}"
    ".as{max-width:52rem;margin:2rem auto;background:var(--card);"
    "border:1px solid var(--line);border-radius:12px;padding:2rem 1.5rem}"
    ".as h1{font-size:1.35rem;letter-spacing:0.02em;color:var(--obsidian);"
    "margin:0 0 0.3rem}"
    ".as-meta{color:var(--muted);font-size:0.85rem;margin:0 0 0.6rem}"
    ".as-verdict{border:1px solid var(--line);border-radius:10px;"
    "padding:0.8rem 1rem;margin:0 0 0.8rem;display:flex;gap:0.8rem;"
    "align-items:flex-start;background:var(--bg)}"
    ".as-grade{flex:0 0 auto;min-width:2.4rem;text-align:center;"
    "border-radius:10px;padding:0.35rem 0.6rem;font-size:1.5rem;"
    "font-family:ui-monospace,monospace;border:2px solid currentColor}"
    ".as-grade-pass{color:var(--pass)}"
    ".as-grade-amber{color:var(--amber)}"
    ".as-grade-warn{color:var(--warn)}"
    ".as-head{margin:0;font-size:0.95rem;flex:1}"
    ".as-stats{color:var(--pass);font-size:0.8rem;margin:0 0 1.2rem;"
    "font-family:ui-monospace,monospace}"
    ".as-band{margin-bottom:1.3rem}"
    ".as-band>h2{font-size:1rem;color:var(--obsidian);margin:0 0 0.6rem;"
    "border-bottom:1px solid var(--line);padding-bottom:0.3rem}"
    ".as-sev{border-radius:999px;padding:0.05rem 0.55rem;font-size:0.68rem;"
    "font-family:ui-monospace,monospace;border:1px solid currentColor;"
    "text-transform:uppercase;letter-spacing:0.06em;margin-right:0.4rem;"
    "vertical-align:0.1em}"
    ".as-sev-critical{color:var(--warn)}"
    ".as-sev-high{color:var(--amber)}"
    ".as-sev-medium{color:var(--obsidian)}"
    ".as-sev-low{color:var(--pass)}"
    ".as-finding{background:var(--bg);border:1px solid var(--line);"
    "border-radius:10px;padding:0.8rem 1rem;margin:0 0 0.7rem}"
    ".as-finding p{margin:0 0 0.45rem;font-size:0.88rem}"
    ".as-chip{color:var(--dim);border:1px solid var(--line);"
    "border-radius:999px;padding:0.05rem 0.5rem;font-size:0.68rem;"
    "font-family:ui-monospace,monospace;margin-right:0.35rem;"
    "vertical-align:0.1em}"
    ".as-effort{color:var(--muted)}"
    ".as-rec{color:var(--muted)}"
    ".as-rec strong{color:var(--text);font-weight:normal;"
    "text-transform:uppercase;letter-spacing:0.06em;font-size:0.7rem}"
    ".as-ev{color:var(--pass);font-size:0.72rem;"
    "font-family:ui-monospace,monospace;overflow-wrap:anywhere}"
    ".as-cap{color:var(--dim);font-size:0.72rem;margin-top:1rem;"
    "text-transform:uppercase;letter-spacing:0.08em}"
    "@media print{body{background:#fff;color:#111}.as{max-width:100%%;"
    "margin:0;border:none;background:#fff;-webkit-print-color-adjust:exact;"
    "print-color-adjust:exact}.as h1{color:#4c1d95}}"
) % {
    "bg": C_BG, "card": C_CARD, "line": C_LINE, "text": C_TEXT,
    "muted": C_MUTED, "dim": C_DIM, "obsidian": C_OBSIDIAN,
    "pass": C_PASS, "warn": C_WARN, "amber": C_AMBER,
}


class Fail(Exception):
    """Fail-closed validation error carrying a pinned kind name."""

    def __init__(self, kind: str):
        super().__init__(kind)
        self.kind = kind


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _text(raw: object, kind: str) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise Fail(kind)
    return raw.strip()


def _optional(raw: object, kind: str) -> str | None:
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise Fail(kind)
    return raw.strip() or None


def validate(spec: object, title_override: str | None) -> dict:
    """Return the validated document dict. Raises Fail(kind)."""
    if not isinstance(spec, dict):
        raise Fail("not-object")
    if spec.get("schema") != SCHEMA:
        raise Fail("bad-schema")
    raw_title = title_override if title_override is not None else spec.get("title")
    if title_override is not None or raw_title is not None:
        title = _text(raw_title, "bad-title")
    else:
        title = DEFAULT_TITLE
    client = _optional(spec.get("client"), "bad-client")
    audit_date = _optional(spec.get("audit_date"), "bad-audit-date")

    verdict = spec.get("verdict")
    if not isinstance(verdict, dict):
        raise Fail("verdict-not-object")
    grade = verdict.get("grade")
    if grade not in GRADES:
        raise Fail("bad-grade")
    headline = _text(verdict.get("headline"), "bad-headline")

    items = spec.get("findings")
    if not isinstance(items, list):
        raise Fail("findings-not-list")
    if not (MIN_ITEMS <= len(items) <= MAX_ITEMS):
        raise Fail("bad-finding-count")

    rows: list[dict] = []
    for it in items:
        if not isinstance(it, dict):
            raise Fail("bad-finding-entry")
        row = {
            "area": _optional(it.get("area"), "bad-area"),
            "severity": None,
            "finding": _text(it.get("finding"), "bad-finding-text"),
            "recommendation": _text(it.get("recommendation"), "bad-recommendation"),
            "effort": None,
            "href": _optional(it.get("href"), "bad-href"),
        }
        sev = it.get("severity")
        if sev not in SEVERITIES:
            raise Fail("bad-severity")
        row["severity"] = sev
        effort = it.get("effort")
        if effort is not None and effort not in EFFORTS:
            raise Fail("bad-effort")
        row["effort"] = effort
        rows.append(row)

    # SEVERITY-BAND law: fixed rank order; FIRST-APPEARANCE order inside a
    # band; zero-count bands omitted from sections but kept in counts.
    bands: dict[str, list[dict]] = {s: [] for s in SEVERITIES}
    for r in rows:
        bands[r["severity"]].append(r)

    return {
        "title": title,
        "client": client,
        "audit_date": audit_date,
        "grade": grade,
        "headline": headline,
        "findings": len(rows),
        "counts": {s: len(bands[s]) for s in SEVERITIES},
        "bands": [(s, bands[s]) for s in SEVERITIES if bands[s]],
    }


def grade_band(grade: str) -> str:
    """GRADE-BAND law: A/B pass, C amber, D warn."""
    if grade in ("A", "B"):
        return "as-grade-pass"
    if grade == "C":
        return "as-grade-amber"
    return "as-grade-warn"


def render(spec: object, title_override: str | None = None) -> tuple[str, dict]:
    """Return (html_text, payload). Raises Fail(kind) on first violation."""
    doc = validate(spec, title_override)
    lines: list[str] = []
    lines.append("<!doctype html>")
    lines.append('<html lang="en">')
    lines.append("<head>")
    lines.append('<meta charset="utf-8">')
    lines.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    lines.append("<title>%s</title>" % esc(doc["title"]))
    lines.append("<style>%s</style>" % STYLE)
    lines.append("</head>")
    lines.append("<body>")
    lines.append('<main class="as">')
    lines.append("<h1>%s</h1>" % esc(doc["title"]))
    meta_bits = [b for b in (doc["client"], doc["audit_date"]) if b]
    if meta_bits:
        meta_html = " &middot; ".join(esc(b) for b in meta_bits)
        lines.append('<p class="as-meta">%s</p>' % meta_html)
    # VERDICT banner (grade badge + headline)
    lines.append('<section class="as-verdict">')
    lines.append('<span class="as-grade %s">%s</span>'
                 % (grade_band(doc["grade"]), esc(doc["grade"])))
    lines.append('<p class="as-head">%s</p>' % esc(doc["headline"]))
    lines.append("</section>")
    # STATS law: all four counts, including zeros.
    c = doc["counts"]
    lines.append(
        '<p class="as-stats">%d findings &middot; %d critical &middot; '
        "%d high &middot; %d medium &middot; %d low</p>"
        % (doc["findings"], c["critical"], c["high"], c["medium"], c["low"]))
    # SEVERITY-BAND sections.
    for sev, rows in doc["bands"]:
        lines.append('<section class="as-band" id="as-sev-%s">' % sev)
        lines.append("<h2>%s findings (%d)</h2>" % (sev.capitalize(), len(rows)))
        for r in rows:
            lines.append('<article class="as-finding">')
            lines.append('<p><span class="as-sev as-sev-%s">%s</span>' % (sev, sev))
            if r["area"]:
                lines.append('<span class="as-chip">%s</span>' % esc(r["area"]))
            if r["effort"]:
                lines.append('<span class="as-chip as-effort">effort %s</span>'
                             % esc(r["effort"]))
            lines.append("</p>")
            lines.append('<p>%s</p>' % esc(r["finding"]))
            lines.append('<p class="as-rec"><strong>Next step</strong> %s</p>'
                         % esc(r["recommendation"]))
            if r["href"]:
                lines.append('<p><a class="as-ev" href="%s">%s</a></p>'
                             % (esc(r["href"]), esc(r["href"])))
            lines.append("</article>")
        lines.append("</section>")
    lines.append('<p class="as-cap">severity bands fixed critical &rarr; low '
                 "&middot; order within a band never sorted &middot; "
                 "printable one-page client deliverable</p>")
    lines.append("</main>")
    lines.append("</body>")
    lines.append("</html>")
    out = "\n".join(lines) + "\n"

    payload = {
        "schema": SCHEMA,
        "title": doc["title"],
        "client": doc["client"],
        "findings": doc["findings"],
        "severity_counts": doc["counts"],
        "total": doc["findings"],
        "grade": doc["grade"],
        "bytes": len(out.encode("utf-8")),
    }
    return out, payload


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    title_override: str | None = None
    out_path: str | None = None
    as_json = False
    pos: list[str] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--json":
            as_json = True
            i += 1
        elif a == "--title" and i + 1 < len(argv):
            title_override = argv[i + 1]
            i += 2
        elif a == "--out" and i + 1 < len(argv):
            out_path = argv[i + 1]
            i += 2
        else:
            pos.append(a)
            i += 1
    if len(pos) != 1:
        print("usage: audit_summary_sheet_html.py <spec.json> [--json] "
              "[--title T] [--out FILE]", file=sys.stderr)
        return 2
    try:
        with open(pos[0], encoding="utf-8") as fh:
            spec = json.load(fh)
    except (OSError, json.JSONDecodeError):
        print("audit_summary_sheet_html: bad-spec-json", file=sys.stderr)
        return 2
    try:
        out, payload = render(spec, title_override)
    except Fail as f:
        print("audit_summary_sheet_html: %s" % f.kind, file=sys.stderr)
        return 2
    if out_path:
        d = os.path.dirname(out_path)
        if d:
            os.makedirs(d, exist_ok=True)
        tmp = out_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(out)
        os.replace(tmp, out_path)
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
