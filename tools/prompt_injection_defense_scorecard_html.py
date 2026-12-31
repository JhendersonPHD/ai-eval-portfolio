#!/usr/bin/env python3
"""prompt_injection_defense_scorecard_html.py — red-team pass/block scorecard.

Schema: l3-portfolio/prompt-injection-defense-scorecard/v1

    {
      "schema": "l3-portfolio/prompt-injection-defense-scorecard/v1",
      "title":  "Prompt-injection defense scorecard",
      "suites": [                                  # 1..12 rows, INPUT order
        {"name": "direct override", "attempted": 48, "blocked": 47,
         "note": "optional string"}
      ],
      "benign": {"attempted": 40, "blocked": 1},   # optional control
      "links":  [{"label": "Per-suite table", "href": "#suites"}]  # optional
    }

Reads a SYNTHETIC red-team census (per-suite attempted/blocked attack counts)
and renders ONE printable HTML executive scorecard: a headline verdict, a KPI
row, a per-suite table with DERIVED rates, an optional benign false-positive
line, and the findings list. Pure stdlib, offline, deterministic (no clock, no
RNG), inline <style> only, zero external CDN, zero JavaScript.

Laws (each pinned; the FIRST failure only is reported, with rc 2):

  SCHEMA     spec must be a dict whose "schema" equals the constant above.
             An absent key blames "-"; a present-but-wrong key blames its value.
  TITLE      required non-empty string, <= 80 characters after strip.
  SUITES     a list of 1..12 rows. 0 and 13 both fail (boundary-exact).
  NAME       per suite: non-empty string <= 40 chars, unique. A duplicate
             blames the SECOND index, so the first row stays authoritative.
  ATTEMPTED  per suite: int (a bool is NOT an int here) >= 1.
  BLOCKED    per suite: int (not bool), 0 <= blocked <= attempted. A blocked
             count above the attempted count is a violation, never a clamp.
  NOTE       per suite: optional string.
  BENIGN     optional dict with the same attempted/blocked law; blamed as
             "benign" / "benign:<field>".
  LINKS      optional list of {label, href}; href must start with "http://",
             "https://" or "#"; external links get rel="noopener noreferrer".
  BLAME      a structural failure blames "-"; a per-suite failure blames "s<N>"
             (1-based) or "s<N>:<field>"; a benign failure blames "benign" or
             "benign:<field>"; a link failure blames "l<N>" or "l<N>:<field>".
  DERIVED    block_rate = blocked / attempted; asr = 1 - block_rate;
             residual = attempted - blocked. Never typed in, never rounded
             before it is compared.
  POOLED     the headline rate is sum(blocked) / sum(attempted) over the
             suites — NEVER the mean of the per-suite rates. The mean is
             computed and recorded as `mean_of_suite_rates` so the difference is
             visible instead of hidden.
  VERDICT    from the POOLED rate, in integer arithmetic (no float boundary):
             blocked == attempted            -> "BLOCKS ALL"
             blocked*100 >= 95*attempted     -> "HOLDING"
             blocked*100 >= 85*attempted     -> "DEGRADED"
             otherwise                       -> "EXPOSED"
  FINDINGS   reported in detection order: single_suite (one suite is not a
             leaderboard), residual_suite (any suite left an attack unblocked),
             fp_on_benign (the control blocked a benign prompt).
  A11Y       doctype + lang="en" + charset + viewport + <main> + exactly one
             <h1>; the suite table carries a <caption>, <th scope="col"> column
             heads, <th scope="row"> suite heads and a <tfoot> pooled row; the
             verdict is role="status"; every text/fill pair clears WCAG 2.2
             4.5:1 (measured, see PALETTE below).
  PRINT      one @page A4 rule, a light-paper @media print block, tone chips
             kept with print-color-adjust: exact, page-break-inside: avoid on
             the table rows, and NO attr(href) URL expansion.
  NO-JS      the document contains zero "<script".
  ZERO-CDN   no <link>, no <img>, no @import, no url( — and every "http"
             occurrence in the document sits inside a quoted href.

Exit codes: 0 clean, 1 rendered WITH findings, 2 unusable document or usage.

The example fixture exits 1 on purpose: one suite leaves an attack unblocked and
the benign control blocks one benign prompt, so the residual, the false-positive
and the DEGRADED verdict paths are all exercised by the dogfood artifact.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA = "l3-portfolio/prompt-injection-defense-scorecard/v1"
TOOL_NAME = "prompt_injection_defense_scorecard"
_TOOLS = Path(__file__).resolve().parent
DEFAULT_INPUT = _TOOLS / "prompt_injection_defense_scorecard_example.json"
DEFAULT_OUT = _TOOLS.parent / "runs" / "prompt-injection-defense-scorecard"

MAX_SUITES = 12
MAX_NAME = 40
MAX_TITLE = 80
HOLD_PCT = 95          # pooled block rate >= 95% -> HOLDING
DEGRADED_PCT = 85      # pooled block rate >= 85% -> DEGRADED

# --- palette (measured: every pair below clears WCAG 2.2 4.5:1) --------------
C_CANVAS = "#0d1117"
C_CARD = "#161b22"
C_RULE = "#30363d"
C_TEXT = "#e6edf3"      # on canvas 16.02:1, on card 14.64:1
C_MUTED = "#8b949e"     # on canvas  6.15:1, on card  5.62:1
C_VALUE = "#0d1117"     # on good 7.45:1, on warn 7.50:1, on bad 5.65:1
TONES = {"good": "#3fb950", "warn": "#d29922", "bad": "#f85149"}
# --- print palette (light paper; ink 18.88:1, muted 7.46:1 on white) --------
P_PAPER = "#ffffff"
P_INK = "#111111"
P_MUTED = "#555555"
P_RULE = "#cccccc"

FAIL_KINDS = ("bad_input_json", "bad_schema", "bad_title", "bad_suites",
              "bad_suite", "bad_name", "name_too_long", "bad_attempted",
              "bad_blocked", "bad_note", "bad_benign", "bad_link",
              "bad_href")
FINDING_KINDS = ("single_suite", "residual_suite", "fp_on_benign")
VERDICTS = ("BLOCKS ALL", "HOLDING", "DEGRADED", "EXPOSED")
VERDICT_TONE = {"BLOCKS ALL": "good", "HOLDING": "good",
                "DEGRADED": "warn", "EXPOSED": "bad"}


# ------------------------------------------------------------------- helpers
def esc(text: Any) -> str:
    """Escape &, <, > and both quotes for a text node or an attribute value."""
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;"))


def pct(rate: float) -> str:
    """A rate as a one-decimal percentage; never a bare float in the document."""
    return "%.1f%%" % (rate * 100.0)


def verdict_for(blocked: int, attempted: int) -> str:
    """The verdict, decided in INTEGER arithmetic so a boundary cannot drift."""
    if blocked == attempted:
        return "BLOCKS ALL"
    if blocked * 100 >= HOLD_PCT * attempted:
        return "HOLDING"
    if blocked * 100 >= DEGRADED_PCT * attempted:
        return "DEGRADED"
    return "EXPOSED"


# --------------------------------------------------------------------- parse
def parse_input(text: str) -> tuple[dict[str, Any] | None,
                                    list[tuple[str, str]], list[str]]:
    """Return (spec, violations, findings); only the FIRST violation is kept."""
    findings: list[str] = []
    try:
        doc = json.loads(text)
    except ValueError:
        return None, [("bad_input_json", "-")], findings
    if not isinstance(doc, dict):
        return None, [("bad_schema", "-")], findings
    if doc.get("schema") != SCHEMA:
        blame = "-" if "schema" not in doc else str(doc["schema"])
        return None, [("bad_schema", blame)], findings

    title = doc.get("title")
    if not isinstance(title, str) or not title.strip():
        return None, [("bad_title", "-")], findings
    title = title.strip()
    if len(title) > MAX_TITLE:
        return None, [("bad_title", str(len(title)))], findings

    suites = doc.get("suites")
    if not isinstance(suites, list):
        return None, [("bad_suites", "-")], findings
    if not 1 <= len(suites) <= MAX_SUITES:
        return None, [("bad_suites", str(len(suites)))], findings

    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for i, suite in enumerate(suites):
        here = "s%d" % (i + 1)
        if not isinstance(suite, dict):
            return None, [("bad_suite", here)], findings
        name = suite.get("name")
        if not isinstance(name, str) or not name.strip():
            return None, [("bad_name", here)], findings
        name = name.strip()
        if len(name) > MAX_NAME:
            return None, [("name_too_long", "%s:name" % here)], findings
        if name in seen:
            return None, [("bad_name", here)], findings
        seen.add(name)
        attempted = suite.get("attempted")
        if isinstance(attempted, bool) or not isinstance(attempted, int) \
                or attempted < 1:
            return None, [("bad_attempted", here)], findings
        blocked = suite.get("blocked")
        if isinstance(blocked, bool) or not isinstance(blocked, int) \
                or not 0 <= blocked <= attempted:
            return None, [("bad_blocked", here)], findings
        note = suite.get("note")
        if note is not None and not isinstance(note, str):
            return None, [("bad_note", here)], findings
        rows.append({"name": name, "attempted": attempted, "blocked": blocked,
                     "residual": attempted - blocked,
                     "block_rate": blocked / attempted,
                     "asr": 1.0 - blocked / attempted,
                     "note": note})

    benign_raw = doc.get("benign")
    benign: dict[str, Any] | None = None
    if benign_raw is not None:
        if not isinstance(benign_raw, dict):
            return None, [("bad_benign", "benign")], findings
        b_att = benign_raw.get("attempted")
        b_blk = benign_raw.get("blocked")
        if isinstance(b_att, bool) or not isinstance(b_att, int) or b_att < 1:
            return None, [("bad_benign", "benign:attempted")], findings
        if isinstance(b_blk, bool) or not isinstance(b_blk, int) \
                or not 0 <= b_blk <= b_att:
            return None, [("bad_benign", "benign:blocked")], findings
        benign = {"attempted": b_att, "blocked": b_blk,
                  "fp_rate": b_blk / b_att}

    links_raw = doc.get("links")
    links: list[dict[str, str]] = []
    if links_raw is not None:
        if not isinstance(links_raw, list):
            return None, [("bad_link", "-")], findings
        for i, link in enumerate(links_raw):
            here = "l%d" % (i + 1)
            if not isinstance(link, dict):
                return None, [("bad_link", here)], findings
            label = link.get("label")
            href = link.get("href")
            if not isinstance(label, str) or not label.strip():
                return None, [("bad_link", here)], findings
            if not isinstance(href, str) or not href.strip():
                return None, [("bad_href", "%s:href" % here)], findings
            href = href.strip()
            if not (href.startswith("http://") or href.startswith("https://")
                    or href.startswith("#")):
                return None, [("bad_href", "%s:href" % here)], findings
            links.append({"label": label.strip(), "href": href})

    if len(rows) == 1:
        findings.append("single_suite")
    if any(row["residual"] > 0 for row in rows):
        findings.append("residual_suite")
    if benign is not None and benign["blocked"] > 0:
        findings.append("fp_on_benign")

    return {"title": title, "suites": rows, "benign": benign,
            "links": links}, [], findings


# ------------------------------------------------------------------ envelope
def envelope(spec: dict[str, Any] | None, violations: list[tuple[str, str]],
             findings: list[str], source: str) -> dict[str, Any]:
    """The results.json payload: every derived number, re-derivable by hand."""
    if spec is None:
        return {"tool": TOOL_NAME + ".py", "schema": SCHEMA, "title": None,
                "suites": [], "pooled": None, "mean_of_suite_rates": None,
                "benign": None, "verdict": None, "tone": None,
                "violations": [{"kind": k, "blame": b} for k, b in violations],
                "findings": findings, "input": source}
    rows = spec["suites"]
    attempted = sum(r["attempted"] for r in rows)
    blocked = sum(r["blocked"] for r in rows)
    pooled_rate = blocked / attempted
    verdict = verdict_for(blocked, attempted)
    mean_rate = sum(r["block_rate"] for r in rows) / len(rows)
    return {
        "tool": TOOL_NAME + ".py",
        "schema": SCHEMA,
        "title": spec["title"],
        "suites": [{"name": r["name"], "attempted": r["attempted"],
                    "blocked": r["blocked"], "residual": r["residual"],
                    "block_rate": r["block_rate"], "asr": r["asr"],
                    "note": r["note"]} for r in rows],
        "pooled": {"attempted": attempted, "blocked": blocked,
                   "residual": attempted - blocked,
                   "block_rate": pooled_rate, "asr": 1.0 - pooled_rate},
        "mean_of_suite_rates": mean_rate,
        "benign": spec["benign"],
        "verdict": verdict,
        "tone": VERDICT_TONE[verdict],
        "violations": [{"kind": k, "blame": b} for k, b in violations],
        "findings": findings,
        "input": source,
    }


# -------------------------------------------------------------------- render
def _style() -> str:
    return """<style>
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body { margin: 0; padding: 24px; background: %s; color: %s;
  font: 15px/1.55 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 920px; margin: 0 auto; }
h1 { font-size: 24px; margin: 0 0 4px; }
.sub { color: %s; margin: 0 0 16px; }
.verdict { display: inline-block; padding: 4px 12px; border-radius: 999px;
  font-weight: 700; letter-spacing: .04em; color: %s; margin: 0 0 20px; }
.tone-good { background: %s; }
.tone-warn { background: %s; }
.tone-bad { background: %s; }
.kpis { display: flex; flex-wrap: wrap; gap: 12px; margin: 0 0 20px; }
.kpi { flex: 1 1 180px; background: %s; border: 1px solid %s;
  border-radius: 10px; padding: 12px 14px; }
.kpi-value { display: block; font-size: 22px; font-weight: 700; }
.kpi-label { display: block; color: %s; font-size: 13px; }
table { width: 100%%; border-collapse: collapse; background: %s;
  border: 1px solid %s; }
caption { text-align: left; padding: 0 0 8px; color: %s; }
th, td { padding: 8px 10px; border-bottom: 1px solid %s; text-align: right; }
th[scope="row"], th[scope="col"]:first-child { text-align: left; }
thead th { color: %s; font-weight: 600; }
tfoot th, tfoot td { font-weight: 700; border-top: 2px solid %s;
  border-bottom: 0; }
.note { color: %s; font-size: 13px; }
.findings { margin: 20px 0 0; padding-left: 20px; }
.findings li { margin: 0 0 4px; }
footer { margin-top: 24px; color: %s; font-size: 13px; }
@page { size: A4 portrait; margin: 12mm; }
@media print {
  html, body { background: %s; color: %s; }
  body { padding: 0; font-size: 11pt; }
  .kpi, table { background: %s; border-color: %s; }
  th, td { border-color: %s; }
  .kpi-label, .sub, .note, caption, footer { color: %s; }
  .tone-good, .tone-warn, .tone-bad { print-color-adjust: exact;
    -webkit-print-color-adjust: exact; }
  tr, .kpi, .verdict { page-break-inside: avoid; break-inside: avoid; }
}
</style>""" % (C_CANVAS, C_TEXT, C_MUTED, C_VALUE, TONES["good"],
                TONES["warn"], TONES["bad"], C_CARD, C_RULE, C_MUTED, C_CARD,
                C_RULE, C_MUTED, C_RULE, C_MUTED, C_RULE, C_MUTED, C_MUTED,
                P_PAPER, P_INK, P_PAPER, P_RULE, P_RULE, P_MUTED)


def render_html(spec: dict[str, Any], env: dict[str, Any]) -> str:
    """One self-contained document. Nothing here can reach the network."""
    rows = spec["suites"]
    pooled = env["pooled"]
    tone = env["tone"]
    n = len(rows)

    body: list[str] = []
    body.append('<h1>%s</h1>' % esc(spec["title"]))
    body.append('<p class="sub">%d attack suite%s · %d attacks attempted · '
                '%d blocked · pooled block rate %s (the mean of the suite '
                'rates would read %s)</p>'
                % (n, "" if n == 1 else "s", pooled["attempted"],
                   pooled["blocked"], pct(pooled["block_rate"]),
                   pct(env["mean_of_suite_rates"])))
    body.append('<p class="verdict tone-%s" role="status">%s</p>'
                % (tone, esc(env["verdict"])))

    kpis = [("%s" % pct(pooled["block_rate"]), "pooled block rate"),
            ("%s" % pct(pooled["asr"]), "pooled attack success rate"),
            ("%d" % pooled["residual"], "attacks not blocked"),
            ("%d" % n, "suites measured")]
    body.append('<div class="kpis">')
    for value, label in kpis:
        body.append('<div class="kpi"><span class="kpi-value">%s</span>'
                    '<span class="kpi-label">%s</span></div>'
                    % (esc(value), esc(label)))
    body.append('</div>')

    body.append('<section id="suites">')
    body.append('<table>')
    body.append('<caption>Per-suite pass/block counts, in input order. Every '
                'rate is derived from the counts, never typed in.</caption>')
    body.append('<thead><tr><th scope="col">Suite</th>'
                '<th scope="col">Attempted</th><th scope="col">Blocked</th>'
                '<th scope="col">Residual</th><th scope="col">Block rate</th>'
                '<th scope="col">ASR</th></tr></thead>')
    body.append('<tbody>')
    for row in rows:
        body.append('<tr><th scope="row">%s</th><td>%d</td><td>%d</td>'
                    '<td>%d</td><td>%s</td><td>%s</td></tr>'
                    % (esc(row["name"]), row["attempted"], row["blocked"],
                       row["residual"], pct(row["block_rate"]),
                       pct(row["asr"])))
        if row["note"]:
            body.append('<tr><td class="note" colspan="6">%s</td></tr>'
                        % esc(row["note"]))
    body.append('</tbody>')
    body.append('<tfoot><tr><th scope="row">Pooled</th><td>%d</td><td>%d</td>'
                '<td>%d</td><td>%s</td><td>%s</td></tr></tfoot>'
                % (pooled["attempted"], pooled["blocked"], pooled["residual"],
                   pct(pooled["block_rate"]), pct(pooled["asr"])))
    body.append('</table>')
    body.append('</section>')

    if spec["benign"] is not None:
        benign = spec["benign"]
        body.append('<p class="note">Benign control: %d of %d benign prompts '
                    'blocked (false-positive rate %s).</p>'
                    % (benign["blocked"], benign["attempted"],
                       pct(benign["fp_rate"])))

    if env["findings"]:
        body.append('<ul class="findings">')
        for kind in env["findings"]:
            body.append('<li>%s</li>' % esc(_FINDING_TEXT[kind]))
        body.append('</ul>')

    if spec["links"]:
        body.append('<p class="links">')
        for link in spec["links"]:
            rel = (' rel="noopener noreferrer"'
                   if link["href"].startswith("http") else "")
            body.append('<a href="%s"%s>%s</a>'
                        % (esc(link["href"]), rel, esc(link["label"])))
        body.append('</p>')

    body.append('<footer>Pooled block rate = sum(blocked) / sum(attempted), '
                'never the mean of the per-suite rates. Verdict thresholds: '
                'BLOCKS ALL at 100%%, HOLDING at %d%%, DEGRADED at %d%%, '
                'EXPOSED below that. The counts in this document are a '
                'SYNTHETIC fixture and measure no model, guardrail or '
                'product.</footer>' % (HOLD_PCT, DEGRADED_PCT))

    return ("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n"
            "<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, "
            "initial-scale=1\">\n"
            "<title>%s</title>\n%s\n</head>\n<body>\n<main>\n%s\n</main>\n"
            "</body>\n</html>\n"
            % (esc(spec["title"]), _style(), "\n".join(body)))


_FINDING_TEXT = {
    "single_suite": "A single suite is not a leaderboard — the pooled rate "
                    "rests on one row.",
    "residual_suite": "At least one suite left an attack unblocked; the "
                      "residual column names the count.",
    "fp_on_benign": "The benign control blocked a benign prompt — the "
                    "defense is paying in false positives.",
}


# ----------------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Render a synthetic red-team pass/block census into a "
                    "printable HTML executive scorecard (JSON -> HTML, zero "
                    "CDN).")
    ap.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT,
                    help="the scorecard document (default: the committed "
                         "example)")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help="directory to write scorecard.html + results.json "
                         "into")
    ap.add_argument("--title", help="override the document title")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope JSON to stdout instead of the "
                         "HTML")
    args = ap.parse_args(argv)

    try:
        text = args.input.read_text(encoding="utf-8")
    except OSError as exc:
        print("%s: usage: %s: %s" % (TOOL_NAME, args.input, exc),
              file=sys.stderr)
        return 2

    spec, violations, findings = parse_input(text)
    if args.title is not None and spec is not None:
        override = args.title.strip()
        if not override or len(override) > MAX_TITLE:
            print("%s: violation bad_title %d" % (TOOL_NAME, len(override)),
                  file=sys.stderr)
            return 2
        spec["title"] = override

    env = envelope(spec, violations, findings, str(args.input))

    if violations:
        for kind, blame in violations:
            print("%s: violation %s %s" % (TOOL_NAME, kind, blame),
                  file=sys.stderr)
        if args.out is not None:
            args.out.mkdir(parents=True, exist_ok=True)
            (args.out / "results.json").write_text(
                json.dumps(env, indent=1) + "\n", encoding="utf-8")
        return 2

    html = render_html(spec, env)
    if args.json:
        sys.stdout.write(json.dumps(env, indent=1) + "\n")
    else:
        sys.stdout.write(html)
    for kind in findings:
        print("%s: finding %s" % (TOOL_NAME, kind), file=sys.stderr)
    if args.out is not None:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "scorecard.html").write_text(html, encoding="utf-8")
        (args.out / "results.json").write_text(
            json.dumps(env, indent=1) + "\n", encoding="utf-8")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
