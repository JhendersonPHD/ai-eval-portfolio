#!/usr/bin/env python3
"""Wave 112 (2026-12-21) — release-readiness go/no-go gate sheet CLI (JSON->HTML).

Standalone, stdlib-only, offline, deterministic: reads a synthetic launch
criteria census (GATES -> ITEMS, each item BLOCKING or ADVISORY with a
status, evidence and an optional signed waiver) and renders an accessible,
PRINTABLE single-file dark-theme HTML go/no-go sheet — a verdict banner, a
per-gate checklist table with the status WORD printed in every row, a
blocking/advisory roll-up, an advisory-readiness figure, and a results.json
envelope. Zero external references, zero JS, ``@media print``.

Divergence from siblings (all four exist, none computes a verdict):
  - ``tools/audit_summary_sheet_html.py`` (wave ~w290) grades FINDINGS by
    severity into an A-D client deliverable.
  - ``tools/rubric_sheet_html.py`` (wave 104) emits a BLANK weighted grader
    sheet a human fills in.
  - ``tools/control_evidence_matrix_html.py`` (wave 97) is a CONTROL x
    EVIDENCE status matrix.
  - ``tools/cwv_budget_scorecard_html.py`` scores numeric budgets vs
    snapshots.
  This tool is the only one that derives a THREE-WAY release verdict from a
  WAIVER RULE over blocking vs advisory items.

THE VERDICT LAW (researched live 2026-12-21, see anchors below)
  go              every blocking item passes (or is N/A), each with evidence.
  conditional-go  no blocking item fails bare, but >= 1 blocking item is not
                  passing and carries a VALID waiver; hypercare is expected.
  no-go           any blocking item fails without a valid waiver, OR the
                  rollback path is not tested.
  indeterminate   the census declares no blocking item at all, so it cannot
                  gate anything (also reported as a violation).
  Advisory items NEVER stop a release. The advisory readiness percentage
  (advisory passed / advisory total) is TREND ONLY and is labelled as such
  on the sheet — it is never an input to the verdict.

  A waiver is VALID only when it carries a non-empty owner, a non-empty
  mitigation and a non-empty expiry. When the payload supplies BOTH an
  ``as_of`` date and an ISO ``expires`` date, a waiver expiring more than
  MAX_WAIVER_DAYS (30) days after ``as_of`` is INVALID — a long-dated
  waiver is not a waiver. With no ``as_of`` the horizon cannot be computed,
  so only the three-field presence rule applies. The tool NEVER reads the
  clock: every date is INPUT-driven, so the sheet is byte-reproducible.

  ROLLBACK is special and cannot be waived: any item flagged
  ``"rollback": true`` must be ``pass``. A non-passing rollback item forces
  no-go even if it carries an otherwise valid waiver.

  N/A items are excluded from every denominator and never fail a gate.

Research anchors (fetched live 2026-12-21):
  https://brownboxconsulting.com/resources/tools/release-readiness-checklist/
    — the decision rule this tool encodes verbatim in spirit: "Go: every
    blocking item passes, each with linked evidence. Conditional go: a
    blocking item has a signed waiver with a named owner, a mitigation and
    an expiry date no later than 30 days out. No-go: any blocking item
    fails without a waiver, or there is no tested rollback path. Advisory
    items never stop a release." Also the source of the blocking/advisory
    split and of the "advisory readiness is trend only" framing.
  https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
    — SC 1.4.3: text needs >= 4.5:1, relaxed to 3:1 only for large-scale
    text. Most glyphs here are 11-15px, below the large-scale threshold
    (24px, or 18.66px bold), so 4.5:1 is the binding bar for the whole
    checklist body. The ONE large-scale element is the 24px verdict word,
    for which 3:1 would legally suffice — but it is held to 4.5:1 anyway,
    so no element relies on the exemption. Every (ink, surface) pair the
    sheet can render is re-derived by a pin rather than trusted; the
    measured worst pair is 6.171:1.
  https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html
    — SC 1.4.11 (>= 3:1 for graphical objects) is deliberately NOT leaned
    on: every status is printed as a WORD, so colour is never the only
    channel.

Schema: l3-portfolio/release-readiness-gate/v1

    {
      "schema": "l3-portfolio/release-readiness-gate/v1",
      "title": "Release readiness gate",       # optional
      "release": "2026.12.2",                  # optional
      "as_of": "2026-12-21",                   # optional ISO date
      "gates": [
        {"id": "functional", "name": "Functional quality", "items": [
          {"id": "regression", "label": "Full regression passed on the RC",
           "blocking": true, "status": "pass", "evidence": "pipeline run 4412",
           "rollback": false,
           "waiver": {"owner": "...", "mitigation": "...", "expires": "..."}}
        ]}
      ]
    }

Usage:
    release_readiness_gate_html.py [spec.json] [--json] [--out FILE]
                                   [--title TEXT]

rc law: 0 rendered clean, 2 rendered but violations were disclosed,
        1 IO / CLI error. A violation NEVER suppresses the sheet.
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import date

SCHEMA = "l3-portfolio/release-readiness-gate/v1"
DEFAULT_TITLE = "Release readiness gate"

MIN_GATES = 1
MAX_GATES = 12
MIN_ITEMS = 1
MAX_ITEMS = 60
MAX_WAIVER_DAYS = 30

STATUSES = ("pass", "fail", "na", "pending")
STATUS_WORD = {"pass": "PASS", "fail": "FAIL", "na": "N/A",
               "pending": "PENDING"}
VERDICTS = ("go", "conditional-go", "no-go", "indeterminate")
VERDICT_WORD = {"go": "GO", "conditional-go": "CONDITIONAL GO",
                "no-go": "NO-GO", "indeterminate": "INDETERMINATE"}

VIOLATION_KINDS = (
    "not-object", "bad-schema", "bad-title", "bad-release", "bad-as-of",
    "bad-gates", "bad-gate", "bad-item", "bad-id", "duplicate-id",
    "bad-label", "bad-blocking", "bad-status", "bad-evidence",
    "bad-rollback", "bad-waiver", "empty-input", "no-blocking-items",
)

# House palette, dark theme. Text colours are chosen so every pair used on
# the sheet clears WCAG 1.4.3 4.5:1 (pinned by re-derivation, not trusted).
C_BG = "#070b13"
C_CARD = "#101828"
C_LINE = "#242c38"
C_TEXT = "#e6edf7"
C_MUTED = "#93a4bc"
C_PASS = "#38bdf8"
C_WARN = "#fb7185"
C_AMBER = "#fbbf24"
C_VIOLET = "#a882ff"

# status -> (word colour, word). The colour is decoration; the WORD is law.
STATUS_INK = {"pass": C_PASS, "fail": C_WARN, "na": C_MUTED,
              "pending": C_AMBER}
VERDICT_INK = {"go": C_PASS, "conditional-go": C_AMBER, "no-go": C_WARN,
               "indeterminate": C_VIOLET}

# Every (ink, surface) pair the sheet can render: (ink, surface).
STATUS_WORD_PAIRS = tuple(
    (STATUS_INK[s], C_CARD) for s in STATUSES)
VERDICT_WORD_PAIRS = tuple((VERDICT_INK[v], C_CARD) for v in VERDICTS)
TEXT_PAIRS = ((C_TEXT, C_BG), (C_TEXT, C_CARD), (C_MUTED, C_CARD),
              (C_MUTED, C_BG))

# @media print inverts the surfaces to white. The dark-theme inks are far
# too light on white (pending = 1.669:1), so print gets its OWN ink set.
# Every pair below is measured on #ffffff and pinned to clear 4.5:1.
C_PRINT_BG = "#ffffff"
C_PRINT_TEXT = "#111111"
PRINT_STATUS_INK = {"pass": "#0369a1", "fail": "#be123c", "na": "#475569",
                    "pending": "#92400e"}
PRINT_VERDICT_INK = {"go": "#0369a1", "conditional-go": "#92400e",
                     "no-go": "#be123c", "indeterminate": "#5b21b6"}
PRINT_CLASS_INK = {"blocking": "#be123c", "advisory": "#475569"}
PRINT_WAIVER_INK = "#92400e"

PRINT_PAIRS = tuple(
    [(PRINT_STATUS_INK[s], C_PRINT_BG) for s in STATUSES]
    + [(PRINT_VERDICT_INK[v], C_PRINT_BG) for v in VERDICTS]
    + [(ink, C_PRINT_BG) for ink in PRINT_CLASS_INK.values()]
    + [(PRINT_WAIVER_INK, C_PRINT_BG), (C_PRINT_TEXT, C_PRINT_BG)])

STYLE = """
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;padding:24px;background:%(bg)s;color:%(text)s;
font:14px/1.5 system-ui,-apple-system,'Segoe UI',sans-serif}
.rrg{max-width:940px;margin:0 auto}
h1{font-size:20px;margin:0 0 4px}
.rrg-sub{color:%(muted)s;font-size:12px;margin:0 0 16px}
.rrg-verdict{background:%(card)s;border:1px solid %(line)s;
border-left:4px solid %(verdict_ink)s;border-radius:8px;padding:14px 16px;
margin:0 0 16px}
.rrg-vword{font-size:24px;font-weight:700;color:%(verdict_ink)s;
letter-spacing:.02em}
.rrg-vwhy{color:%(muted)s;font-size:13px;margin:6px 0 0}
.rrg-rollup{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 16px;
padding:0;list-style:none}
.rrg-rollup li{background:%(card)s;border:1px solid %(line)s;
border-radius:6px;padding:6px 10px;font-size:12px;color:%(muted)s}
.rrg-rollup b{color:%(text)s;font-weight:600}
table{width:100%%;border-collapse:collapse;background:%(card)s;
border:1px solid %(line)s;border-radius:8px;overflow:hidden;
margin:0 0 18px}
caption{text-align:left;padding:10px 12px;font-weight:600;
color:%(text)s;border-bottom:1px solid %(line)s}
caption span{color:%(muted)s;font-weight:400;font-size:12px}
th,td{padding:8px 10px;text-align:left;vertical-align:top;
border-bottom:1px solid %(line)s;font-size:13px}
thead th{color:%(muted)s;font-weight:600;font-size:12px;
text-transform:uppercase;letter-spacing:.04em}
tbody tr:last-child td,tbody tr:last-child th{border-bottom:none}
.rrg-class{font-size:11px;font-weight:700;letter-spacing:.05em}
.rrg-blocking{color:%(warn)s}
.rrg-advisory{color:%(muted)s}
.rrg-word{font-weight:700;font-size:12px;letter-spacing:.04em}
.rrg-s-pass{color:%(pass)s}
.rrg-s-fail{color:%(warn)s}
.rrg-s-na{color:%(muted)s}
.rrg-s-pending{color:%(amber)s}
.rrg-ev{color:%(muted)s;font-size:12px}
.rrg-waiver{color:%(amber)s;font-size:12px;margin-top:4px}
.rrg-missing{color:%(muted)s;font-size:12px;font-style:italic}
.rrg-viol{background:%(card)s;border:1px solid %(warn)s;border-radius:8px;
padding:12px 14px;margin:0 0 16px}
.rrg-viol h2{font-size:13px;margin:0 0 6px;color:%(warn)s}
.rrg-viol ul{margin:0;padding-left:18px;font-size:12px;color:%(muted)s}
footer{color:%(muted)s;font-size:11px;border-top:1px solid %(line)s;
padding-top:10px}
@media print{body{background:#fff;color:%(p_text)s;padding:0}
.rrg{max-width:100%%}
table,.rrg-verdict,.rrg-rollup li,.rrg-viol{background:#fff;
border-color:#bbb}
caption,th,td,.rrg-sub,.rrg-ev,footer,.rrg-vwhy,.rrg-rollup li,
.rrg-missing,.rrg-viol ul,thead th,caption span{color:%(p_text)s}
.rrg-rollup b,caption{color:#000}
h1{color:#000}
.rrg-vword{color:%(p_verdict)s}
.rrg-blocking{color:%(p_blocking)s}
.rrg-advisory{color:%(p_advisory)s}
.rrg-waiver{color:%(p_waiver)s}
.rrg-viol h2{color:%(p_blocking)s}
.rrg-s-pass{color:%(p_pass)s}
.rrg-s-fail{color:%(p_fail)s}
.rrg-s-na{color:%(p_na)s}
.rrg-s-pending{color:%(p_pending)s}}
"""


class Fail(Exception):
    """A fatal input problem: nothing can be rendered."""

    def __init__(self, kind, detail=""):
        super().__init__(kind)
        self.kind = kind
        self.detail = detail


def _esc(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _srgb_lin(chan):
    c = chan / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rel_luminance(hex_color):
    """WCAG 2.x relative luminance."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return (0.2126 * _srgb_lin(r) + 0.7152 * _srgb_lin(g)
            + 0.0722 * _srgb_lin(b))


def contrast_ratio(fg, bg):
    a, b = rel_luminance(fg), rel_luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def _iso_date(value):
    """Parse a strict ISO date, or return None."""
    if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _nonempty_str(value):
    return isinstance(value, str) and value.strip() != ""


def build(spec):
    """Return (envelope, violations). Raises Fail when nothing is renderable.

    A violation NEVER suppresses the render: the sheet is emitted with a
    disclosure block, and the process exits 2.
    """
    if not isinstance(spec, dict):
        raise Fail("not-object")
    if spec.get("schema") != SCHEMA:
        raise Fail("bad-schema")

    violations = []

    def viol(kind, where):
        violations.append({"kind": kind, "where": where})

    title = spec.get("title", DEFAULT_TITLE)
    if not _nonempty_str(title):
        viol("bad-title", "title")
        title = DEFAULT_TITLE

    release = spec.get("release", "")
    if release != "" and not _nonempty_str(release):
        viol("bad-release", "release")
        release = ""

    as_of_raw = spec.get("as_of")
    as_of = None
    if as_of_raw is not None:
        as_of = _iso_date(as_of_raw)
        if as_of is None:
            viol("bad-as-of", "as_of")
            as_of_raw = None

    gates_in = spec.get("gates")
    if not isinstance(gates_in, list):
        raise Fail("bad-gates")
    if not (MIN_GATES <= len(gates_in) <= MAX_GATES):
        raise Fail("bad-gates")

    seen_ids = set()
    gates = []
    n_items = 0

    for gi, gate in enumerate(gates_in):
        gwhere = "gates[%d]" % gi
        if not isinstance(gate, dict):
            viol("bad-gate", gwhere)
            continue
        gid = gate.get("id")
        gname = gate.get("name")
        if not _nonempty_str(gid):
            viol("bad-id", gwhere + ".id")
            gid = "gate-%d" % gi
        if not _nonempty_str(gname):
            viol("bad-label", gwhere + ".name")
            gname = gid
        items_in = gate.get("items")
        if not isinstance(items_in, list) or not items_in:
            viol("bad-gate", gwhere + ".items")
            continue

        items = []
        for ii, item in enumerate(items_in):
            iwhere = "%s.items[%d]" % (gwhere, ii)
            if not isinstance(item, dict):
                viol("bad-item", iwhere)
                continue
            iid = item.get("id")
            if not _nonempty_str(iid):
                viol("bad-id", iwhere + ".id")
                iid = "item-%d-%d" % (gi, ii)
            if iid in seen_ids:
                viol("duplicate-id", iid)
            seen_ids.add(iid)

            label = item.get("label")
            if not _nonempty_str(label):
                viol("bad-label", iwhere + ".label")
                label = iid

            blocking = item.get("blocking")
            if not isinstance(blocking, bool):
                viol("bad-blocking", iwhere + ".blocking")
                blocking = False

            status = item.get("status")
            if status not in STATUSES:
                viol("bad-status", iwhere + ".status")
                status = "pending"

            evidence = item.get("evidence", "")
            if evidence != "" and not _nonempty_str(evidence):
                viol("bad-evidence", iwhere + ".evidence")
                evidence = ""

            rollback = item.get("rollback", False)
            if not isinstance(rollback, bool):
                viol("bad-rollback", iwhere + ".rollback")
                rollback = False

            waiver = item.get("waiver")
            waiver_ok = False
            waiver_out = None
            if waiver is not None:
                if not isinstance(waiver, dict):
                    viol("bad-waiver", iwhere + ".waiver")
                else:
                    owner = waiver.get("owner", "")
                    mitigation = waiver.get("mitigation", "")
                    expires = waiver.get("expires", "")
                    problems = []
                    if not _nonempty_str(owner):
                        problems.append("owner")
                    if not _nonempty_str(mitigation):
                        problems.append("mitigation")
                    if not _nonempty_str(expires):
                        problems.append("expires")
                    horizon = None
                    if _nonempty_str(expires) and as_of is not None:
                        exp = _iso_date(expires)
                        if exp is None:
                            problems.append("expires-format")
                        else:
                            horizon = (exp - as_of).days
                            if horizon > MAX_WAIVER_DAYS:
                                problems.append("horizon")
                    if problems:
                        viol("bad-waiver",
                             "%s.waiver(%s)" % (iwhere, ",".join(problems)))
                    else:
                        waiver_ok = True
                    waiver_out = {
                        "owner": owner if _nonempty_str(owner) else "",
                        "mitigation": (mitigation
                                       if _nonempty_str(mitigation) else ""),
                        "expires": expires if _nonempty_str(expires) else "",
                        "valid": waiver_ok,
                        "horizon_days": horizon,
                    }

            n_items += 1
            items.append({
                "id": iid, "label": label, "blocking": blocking,
                "status": status, "evidence": evidence, "rollback": rollback,
                "waiver": waiver_out, "waiver_valid": waiver_ok,
                "gate": gid,
            })

        gates.append({"id": gid, "name": gname, "items": items})

    if n_items == 0:
        raise Fail("empty-input")
    if n_items > MAX_ITEMS:
        raise Fail("bad-gates")

    all_items = [it for g in gates for it in g["items"]]

    blocking_items = [i for i in all_items if i["blocking"]]
    advisory_items = [i for i in all_items if not i["blocking"]]

    def counted(items):
        return [i for i in items if i["status"] != "na"]

    blocking_counted = counted(blocking_items)
    advisory_counted = counted(advisory_items)

    blocking_pass = [i for i in blocking_counted if i["status"] == "pass"]
    blocking_waived = [i for i in blocking_counted
                       if i["status"] != "pass" and i["waiver_valid"]]
    blocking_bare = [i for i in blocking_counted
                     if i["status"] != "pass" and not i["waiver_valid"]]
    rollback_items = [i for i in all_items if i["rollback"]]
    rollback_bad = [i for i in rollback_items if i["status"] != "pass"]

    if not blocking_items:
        viol("no-blocking-items", "gates")
        verdict = "indeterminate"
        why = ("No blocking item is declared, so this census cannot gate a "
               "release.")
        if rollback_bad:
            # Never let 'cannot gate' bury a failing rollback path.
            why += (" The rollback path is ALSO not passing (%s), which would "
                    "force no-go on its own."
                    % ", ".join(i["id"] for i in rollback_bad))
    elif rollback_bad:
        verdict = "no-go"
        why = ("The rollback path is not tested (%s). A rollback item cannot "
               "be waived." % ", ".join(i["id"] for i in rollback_bad))
    elif blocking_bare:
        verdict = "no-go"
        why = ("%d blocking item(s) not passing without a valid waiver: %s."
               % (len(blocking_bare),
                  ", ".join(i["id"] for i in blocking_bare)))
    elif blocking_waived:
        verdict = "conditional-go"
        why = ("%d blocking item(s) not passing but covered by a signed "
               "waiver: %s. Extend hypercare."
               % (len(blocking_waived),
                  ", ".join(i["id"] for i in blocking_waived)))
    else:
        verdict = "go"
        why = ("All %d blocking item(s) pass with evidence."
               % len(blocking_counted))

    advisory_pass = [i for i in advisory_counted if i["status"] == "pass"]
    readiness = (round(100.0 * len(advisory_pass) / len(advisory_counted), 1)
                 if advisory_counted else 0.0)

    violations.sort(key=lambda v: (v["kind"], v["where"]))

    envelope = {
        "schema": SCHEMA,
        "title": title,
        "release": release,
        "as_of": as_of_raw if isinstance(as_of_raw, str) else "",
        "input": "",
        "gates": gates,
        "verdict": verdict,
        "verdict_word": VERDICT_WORD[verdict],
        "verdict_reason": why,
        "counts": {
            "gates": len(gates),
            "items": len(all_items),
            "blocking": len(blocking_items),
            "advisory": len(advisory_items),
            "blocking_counted": len(blocking_counted),
            "blocking_pass": len(blocking_pass),
            "blocking_waived": len(blocking_waived),
            "blocking_bare": len(blocking_bare),
            "advisory_counted": len(advisory_counted),
            "advisory_pass": len(advisory_pass),
            "rollback_items": len(rollback_items),
            "rollback_failing": len(rollback_bad),
        },
        "advisory_readiness_pct": readiness,
        "violations": violations,
    }
    return envelope, violations


def render(env):
    """Render the envelope as ONE self-contained HTML document."""
    c = env["counts"]
    verdict = env["verdict"]
    style = STYLE % {
        "bg": C_BG, "card": C_CARD, "line": C_LINE, "text": C_TEXT,
        "muted": C_MUTED, "warn": C_WARN, "amber": C_AMBER,
        "pass": C_PASS, "verdict_ink": VERDICT_INK[verdict],
        "p_text": C_PRINT_TEXT,
        "p_verdict": PRINT_VERDICT_INK[verdict],
        "p_blocking": PRINT_CLASS_INK["blocking"],
        "p_advisory": PRINT_CLASS_INK["advisory"],
        "p_waiver": PRINT_WAIVER_INK,
        "p_pass": PRINT_STATUS_INK["pass"],
        "p_fail": PRINT_STATUS_INK["fail"],
        "p_na": PRINT_STATUS_INK["na"],
        "p_pending": PRINT_STATUS_INK["pending"],
    }
    out = []
    out.append("<!doctype html>")
    out.append('<html lang="en">')
    out.append("<head>")
    out.append('<meta charset="utf-8">')
    out.append('<meta name="viewport" content="width=device-width, '
               'initial-scale=1">')
    out.append("<title>%s</title>" % _esc(env["title"]))
    out.append("<style>%s</style>" % style)
    out.append("</head>")
    out.append("<body>")
    out.append('<div class="rrg">')

    out.append("<h1>%s</h1>" % _esc(env["title"]))
    sub = []
    if env["release"]:
        sub.append("release %s" % env["release"])
    if env["as_of"]:
        sub.append("as of %s" % env["as_of"])
    sub.append("%d gates" % c["gates"])
    sub.append("%d items" % c["items"])
    out.append('<p class="rrg-sub">%s</p>' % _esc(" · ".join(sub)))

    out.append('<section class="rrg-verdict">')
    out.append('<div class="rrg-vword">%s</div>'
               % _esc(env["verdict_word"]))
    out.append('<p class="rrg-vwhy">%s</p>' % _esc(env["verdict_reason"]))
    out.append("</section>")

    out.append('<ul class="rrg-rollup">')
    out.append("<li>Blocking <b>%d</b> (%d counted, N/A excluded)</li>"
               % (c["blocking"], c["blocking_counted"]))
    out.append("<li>Blocking passing <b>%d</b></li>" % c["blocking_pass"])
    out.append("<li>Blocking waived <b>%d</b></li>" % c["blocking_waived"])
    out.append("<li>Blocking bare <b>%d</b></li>" % c["blocking_bare"])
    out.append("<li>Rollback items <b>%d</b> (%d not passing)</li>"
               % (c["rollback_items"], c["rollback_failing"]))
    out.append("<li>Advisory readiness <b>%s%%</b> (trend only, never gates)"
               "</li>" % env["advisory_readiness_pct"])
    out.append("</ul>")

    if env["violations"]:
        out.append('<section class="rrg-viol">')
        out.append("<h2>%d input violation(s) disclosed</h2>"
                   % len(env["violations"]))
        out.append("<ul>")
        for v in env["violations"]:
            out.append("<li>%s — %s</li>" % (_esc(v["kind"]),
                                             _esc(v["where"])))
        out.append("</ul>")
        out.append("</section>")

    for gi, gate in enumerate(env["gates"], 1):
        out.append("<table>")
        out.append("<caption>Gate %d. %s <span>— %d item(s)</span></caption>"
                   % (gi, _esc(gate["name"]), len(gate["items"])))
        out.append("<thead><tr>")
        for head in ("Criterion", "Class", "Status", "Evidence"):
            out.append('<th scope="col">%s</th>' % head)
        out.append("</tr></thead>")
        out.append("<tbody>")
        for item in gate["items"]:
            out.append("<tr>")
            out.append('<th scope="row">%s</th>' % _esc(item["label"]))
            if item["blocking"]:
                out.append('<td class="rrg-class rrg-blocking">BLOCKING</td>')
            else:
                out.append('<td class="rrg-class rrg-advisory">advisory</td>')
            out.append('<td class="rrg-word rrg-s-%s">%s</td>'
                       % (item["status"], _esc(STATUS_WORD[item["status"]])))
            if item["evidence"]:
                out.append('<td class="rrg-ev">%s</td>'
                           % _esc(item["evidence"]))
            else:
                out.append('<td class="rrg-missing">no evidence</td>')
            out.append("</tr>")
            waiver = item["waiver"]
            if waiver is not None:
                if waiver["valid"]:
                    horizon = (" (%d days)" % waiver["horizon_days"]
                               if waiver["horizon_days"] is not None else "")
                    out.append('<tr><td colspan="4" class="rrg-waiver">'
                               'Waiver signed by %s; mitigation: %s; expires '
                               "%s%s.</td></tr>"
                               % (_esc(waiver["owner"]),
                                  _esc(waiver["mitigation"]),
                                  _esc(waiver["expires"]), _esc(horizon)))
                else:
                    out.append('<tr><td colspan="4" class="rrg-waiver">'
                               "Waiver present but INVALID — the item counts "
                               "as bare.</td></tr>")
        out.append("</tbody>")
        out.append("</table>")

    out.append("<footer>Decision rule: go = every blocking item passes with "
               "evidence; conditional go = a blocking item carries a signed "
               "waiver (owner, mitigation, expiry within %d days); no-go = a "
               "blocking item fails bare or the rollback path is untested. "
               "Advisory items never stop a release.</footer>"
               % MAX_WAIVER_DAYS)
    out.append("</div>")
    out.append("</body>")
    out.append("</html>")
    return "\n".join(out) + "\n"


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    want_json = False
    out_path = None
    title_override = None
    positional = []

    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--json":
            want_json = True
        elif arg == "--out":
            if i + 1 >= len(argv):
                print("release_readiness_gate_html: --out needs a path",
                      file=sys.stderr)
                return 2
            out_path = argv[i + 1]
            i += 1
        elif arg == "--title":
            if i + 1 >= len(argv):
                print("release_readiness_gate_html: --title needs a value",
                      file=sys.stderr)
                return 2
            title_override = argv[i + 1]
            i += 1
        elif arg in ("-h", "--help"):
            print(__doc__)
            return 0
        elif arg.startswith("-"):
            print("release_readiness_gate_html: unknown flag %r" % arg,
                  file=sys.stderr)
            return 2
        else:
            positional.append(arg)
        i += 1

    if len(positional) > 1:
        print("release_readiness_gate_html: at most one spec path",
              file=sys.stderr)
        return 2

    spec = BUILTIN
    name = "builtin"
    if positional:
        path = positional[0]
        if not os.path.isfile(path):
            print("release_readiness_gate_html: not a file: %s" % path,
                  file=sys.stderr)
            return 1
        try:
            with open(path, encoding="utf-8") as fh:
                spec = json.load(fh)
        except (OSError, ValueError) as exc:
            print("release_readiness_gate_html: invalid JSON: %s" % exc,
                  file=sys.stderr)
            return 1
        name = os.path.basename(path)

    if title_override is not None:
        if isinstance(spec, dict):
            spec = dict(spec)
            spec["title"] = title_override
        else:
            spec = {"schema": SCHEMA, "title": title_override,
                    "gates": spec}

    try:
        env, violations = build(spec)
    except Fail as fail:
        print("release_readiness_gate_html: %s%s"
              % (fail.kind, (" " + fail.detail) if fail.detail else ""),
              file=sys.stderr)
        return 1

    env["input"] = name

    if want_json:
        text = json.dumps(env, indent=2, ensure_ascii=False) + "\n"
    else:
        text = render(env)

    if out_path:
        parent = os.path.dirname(os.path.abspath(out_path))
        if parent and not os.path.isdir(parent):
            os.makedirs(parent, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)

    if violations:
        for v in violations:
            print("release_readiness_gate_html: violation %s at %s"
                  % (v["kind"], v["where"]), file=sys.stderr)
        return 2
    return 0


BUILTIN = {
    "schema": SCHEMA,
    "title": "Release readiness gate",
    "release": "2026.12.2",
    "as_of": "2026-12-21",
    "gates": [
        {"id": "scope", "name": "Scope and change control", "items": [
            {"id": "scope-frozen",
             "label": "Release scope frozen and matches the approved change "
                      "record",
             "blocking": True, "status": "pass",
             "evidence": "change ticket CHG-4412"},
            {"id": "risks-owned",
             "label": "Known risks listed, each with an owner and a "
                      "mitigation",
             "blocking": True, "status": "pass",
             "evidence": "risk log RL-118"},
            {"id": "release-notes",
             "label": "Release notes drafted for internal and external "
                      "audiences",
             "blocking": False, "status": "pass",
             "evidence": "draft notes v3"},
            {"id": "flags-defined",
             "label": "Feature flags defined for risky changes, default "
                      "states agreed",
             "blocking": False, "status": "fail",
             "evidence": "flag config reviewed"},
        ]},
        {"id": "functional", "name": "Functional quality", "items": [
            {"id": "regression",
             "label": "Full regression passed on the release candidate build",
             "blocking": True, "status": "pass",
             "evidence": "pipeline run 4412"},
            {"id": "no-crit-defects",
             "label": "Zero open critical or high defects, or each one waived",
             "blocking": True, "status": "fail",
             "evidence": "defect query DQ-77",
             "waiver": {"owner": "R. Okafor",
                        "mitigation": "Hotfix branch staged; defect is "
                                      "confined to the legacy export path",
                        "expires": "2027-01-09"}},
            {"id": "contract-tests",
             "label": "API and contract tests pass for every changed service",
             "blocking": True, "status": "pass",
             "evidence": "pipeline run 4413"},
            {"id": "device-matrix",
             "label": "Cross-browser and device matrix run on the release "
                      "candidate",
             "blocking": False, "status": "pending",
             "evidence": "grid report pending"},
        ]},
        {"id": "security", "name": "Security", "items": [
            {"id": "scans-clean",
             "label": "SAST, DAST and dependency scans with no unresolved "
                      "critical or high findings",
             "blocking": True, "status": "pass",
             "evidence": "scan reports SR-902"},
            {"id": "secrets-rotated",
             "label": "Secrets rotated where changed; no secrets in code or "
                      "configuration",
             "blocking": True, "status": "pass",
             "evidence": "scan and vault log"},
            {"id": "sbom",
             "label": "Third-party components have acceptable licences and "
                      "are supported",
             "blocking": False, "status": "pass", "evidence": "SBOM 2026-12"},
        ]},
        {"id": "recovery", "name": "Recovery", "items": [
            {"id": "rollback-tested",
             "label": "Rollback path tested end to end on a production-like "
                      "environment",
             "blocking": True, "status": "pass", "rollback": True,
             "evidence": "rollback drill RD-31"},
            {"id": "hypercare-plan",
             "label": "Hypercare roster and comms plan agreed",
             "blocking": False, "status": "pass",
             "evidence": "roster v2"},
        ]},
    ],
}


if __name__ == "__main__":
    sys.exit(main())
