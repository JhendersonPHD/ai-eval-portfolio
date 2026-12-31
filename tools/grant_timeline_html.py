#!/usr/bin/env python3
"""Render a federal/state grant audit-trail timeline as accessible dark-theme HTML.

Input is a JSON award record (milestones + artifact verification events); output
is ``timeline.html`` plus a ``results.json`` envelope. Stdlib only, offline,
deterministic: no clock, no RNG, no hostname, no external asset.

WHY THIS EXISTS
---------------
A grant audit trail is read by people who can disallow costs: a program
officer, a state auditor, a CPA firm. A timeline that renders a date the
record does not support is not a convenience, it is a false statement in an
audit file. So this tool computes what the regulation computes, labels what it
computed, and refuses to place what it cannot parse.

LAWS (each one is pinned by a test)
-----------------------------------
1. NO-CLOCK. ``as_of`` MUST come from the input record. The tool never reads
   the system clock, because an audit artefact whose meaning changes when you
   re-run it cannot be filed as evidence. Two runs on one input are
   byte-identical.
2. STRICT-ISO. Every date must match ``^\\d{4}-\\d{2}-\\d{2}$`` and be a real
   calendar day. ``date.fromisoformat`` is deliberately NOT used: on Python
   3.11+ it also accepts ``20240101`` and week strings, which would let a
   malformed record through on one interpreter and reject it on another.
3. NO-PRE-GREGORIAN. A date before 1582-10-15 is rejected. HTML specifies
   that ``<time>`` must not be used for dates prior to the introduction of the
   Gregorian calendar.
4. UNPLACEABLE-IS-NOT-DROPPED. An event with an unparseable date cannot be
   placed on a chronological axis, so it is withheld from the timeline AND
   listed in the visible defects section. Silently dropping it would make a
   short timeline look complete.
5. STATUTORY-CAP (2 CFR 200.344). Reports and liquidation are due no later
   than 120 calendar days after the end of the period of performance for a
   recipient, 90 for a subrecipient; the agency must complete closeout actions
   within one year. The tool DERIVES the latest lawful date and compares the
   declared one. A declared date later than the cap is a violation, not a
   rounding difference.
6. DERIVED-IS-LABELLED. A computed date never wears the clothes of a source
   date: it carries ``data-derived="true"`` and a visible "derived" tag, and
   the envelope lists it under ``derived_deadlines``.
7. CLAIM-NEEDS-EVIDENCE. A milestone whose status is ``verified`` with no
   verification event referencing it is an ``unverified_claim``. The status
   word is the assertion; the verification event is the evidence.
8. VERIFICATION-NOT-BEFORE-PERIOD. An artifact verification dated before the
   period of performance started cannot be verifying work performed under the
   award.
9. RETENTION-3YR (2 CFR 200.334). Records are retained three years from the
   date of submission of the final financial report. A declared destruction
   date earlier than the derived one is a ``retention_shortfall``. Under a
   litigation/audit hold (200.334(a)) no destruction date is derived at all,
   and declaring one is itself a violation.
10. NO-ARIA-LABEL-ON-TIME. ``<time>`` has an implicit ARIA role and its text
    content is its accessible name. Overriding it with ``aria-label`` risks a
    spoken name that disagrees with the visible text (WCAG 2.5.3 Label in
    Name).
11. STATUS-NOT-COLOUR-ONLY (WCAG 1.4.1). Every status and every overdue marker
    is spelled in words; colour is redundant reinforcement.
12. DEFECTS-ARE-VISIBLE. Violations render in the page, not only in the JSON
    envelope. An audit artefact that hides its own data defects is worse than
    one that has them.
13. UNAMBIGUOUS-DATE-TEXT. Visible dates are ``12 March 2026``; the machine
    value stays ISO in ``datetime``. Numeric slash dates are ambiguous between
    US and EU readers, and this file has both.
14. MACHINE-READABLE (2 CFR 200.336). Federal award information is to be
    collected, transmitted and stored in open, machine-readable formats; the
    ``datetime`` attribute is that format inside HTML, and ``results.json`` is
    it beside the page.
15. House laws: violations sorted by ``(kind, id)``; rc 0 clean / 1 IO /
    2 violations; relocatable envelope ``input`` (never an absolute path);
    zero external references in the output.

SOURCES (fetched 2026-12-21)
----------------------------
* 2 CFR 200.344 Closeout -- eCFR API, 2025-01-01 edition:
  https://www.ecfr.gov/api/versioner/v1/full/2025-01-01/title-2.xml?part=200&section=200.344
* 2 CFR 200.334 Record retention requirements -- same API:
  https://www.ecfr.gov/api/versioner/v1/full/2025-01-01/title-2.xml?part=200&section=200.334
* 2 CFR 200.336 Methods for collection, transmission, and storage of
  information -- same API:
  https://www.ecfr.gov/api/versioner/v1/full/2025-01-01/title-2.xml?part=200&section=200.336
* MDN <time>: valid ``datetime`` microsyntaxes, the pre-Gregorian
  restriction, and the implicit ARIA role:
  https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/time

NOTE ON SCOPE. This tool computes dates from the cited sections and reports
data defects. It is not legal advice and does not adjudicate an award.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

# --- vocabularies -------------------------------------------------------

ISO_RE = re.compile(r"\A\d{4}-\d{2}-\d{2}\Z")

GREGORIAN_FLOOR = date(1582, 10, 15)

EVENT_KINDS = ("milestone", "verification")
STATUSES = ("pending", "verified", "missing")

# 2 CFR 200.344 caps, in calendar days after the end of the period of
# performance, keyed by (milestone_type, role).
STATUTORY_CAPS = {
    ("report", "recipient"): (120, "2 CFR 200.344(b)"),
    ("report", "subrecipient"): (90, "2 CFR 200.344(b)"),
    ("liquidation", "recipient"): (120, "2 CFR 200.344(c)"),
    ("liquidation", "subrecipient"): (90, "2 CFR 200.344(c)"),
    ("agency_closeout", "recipient"): (365, "2 CFR 200.344(h)"),
    ("agency_closeout", "subrecipient"): (365, "2 CFR 200.344(h)"),
}
MILESTONE_TYPES = tuple({t for t, _ in STATUTORY_CAPS}) + ("other",)
ROLES = ("recipient", "subrecipient")

RETENTION_YEARS = 3
RETENTION_REF = "2 CFR 200.334"
HOLD_REF = "2 CFR 200.334(a)"

MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)


class GrantInputError(Exception):
    """The input record is not usable at all (rc 1)."""


# --- dates --------------------------------------------------------------

def parse_iso(value):
    """Return a ``date`` for a strict ISO day string, else ``None``.

    Deliberately hand-rolled rather than ``date.fromisoformat`` so the
    accepted set does not widen with the interpreter version (LAW 2).
    """
    if not isinstance(value, str) or not ISO_RE.match(value):
        return None
    year, month, day = int(value[0:4]), int(value[5:7]), int(value[8:10])
    try:
        parsed = date(year, month, day)
    except ValueError:
        return None
    if parsed < GREGORIAN_FLOOR:
        return None
    return parsed


def spoken(value):
    """``2026-03-12`` -> ``12 March 2026`` (LAW 13)."""
    return f"{value.day} {MONTHS[value.month - 1]} {value.year}"


def plus_years(value, years):
    """Add whole years, clamping 29 February onto 28 February."""
    try:
        return value.replace(year=value.year + years)
    except ValueError:
        return value.replace(year=value.year + years, day=28)


# --- analysis -----------------------------------------------------------

def analyse(record):
    """Return the envelope dict for one award record."""
    violations = []

    def flag(kind, ident, detail):
        violations.append({"kind": kind, "id": ident, "detail": detail})

    if not isinstance(record, dict):
        raise GrantInputError("top-level JSON value must be an object")

    award = record.get("award")
    if not isinstance(award, dict):
        raise GrantInputError("record.award must be an object")

    for field in ("id", "title", "agency"):
        if not isinstance(award.get(field), str) or not award[field].strip():
            flag("missing_award_field", field, f"award.{field} is required")

    role = award.get("role")
    if role not in ROLES:
        flag("bad_role", "award", f"role must be one of {', '.join(ROLES)}")

    start = parse_iso(award.get("period_start"))
    end = parse_iso(award.get("period_end"))
    for name, parsed in (("period_start", start), ("period_end", end)):
        if parsed is None:
            flag("bad_date", f"award.{name}", f"{name} is not a strict ISO calendar day")
    if start and end and end < start:
        flag("period_end_before_start", "award", "period_end precedes period_start")

    as_of = parse_iso(record.get("as_of"))
    if as_of is None:
        flag("missing_as_of", "as_of", "as_of must be a strict ISO calendar day (LAW 1)")

    events = record.get("events")
    if not isinstance(events, list):
        raise GrantInputError("record.events must be a list")
    if not events:
        flag("empty_input", "events", "no events supplied")

    milestones, verifications, unplaceable = {}, [], []
    seen_ids = set()

    for index, event in enumerate(events):
        if not isinstance(event, dict):
            flag("bad_event", f"#{index}", "event must be an object")
            continue
        ident = event.get("id")
        if not isinstance(ident, str) or not ident.strip():
            flag("bad_event", f"#{index}", "event.id is required")
            continue
        if ident in seen_ids:
            flag("duplicate_id", ident, "two events share this id")
            continue
        seen_ids.add(ident)

        kind = event.get("kind")
        if kind not in EVENT_KINDS:
            flag("bad_kind", ident, f"kind must be one of {', '.join(EVENT_KINDS)}")
            continue

        status = event.get("status")
        if status not in STATUSES:
            flag("bad_status", ident, f"status must be one of {', '.join(STATUSES)}")

        label = event.get("label")
        if not isinstance(label, str) or not label.strip():
            flag("bad_event", ident, "label is required")

        raw_date = event.get("date")
        when = parse_iso(raw_date)
        if when is None:
            flag("bad_date", ident, f"date {raw_date!r} is not a strict ISO calendar day")
            unplaceable.append({"id": ident, "label": str(label), "raw_date": str(raw_date)})
            continue

        entry = {
            "id": ident,
            "kind": kind,
            "label": str(label),
            "date": when,
            "status": status if status in STATUSES else "pending",
            "index": index,
        }

        if kind == "milestone":
            mtype = event.get("milestone_type")
            if mtype not in MILESTONE_TYPES:
                flag("bad_milestone_type", ident,
                     f"milestone_type must be one of {', '.join(MILESTONE_TYPES)}")
                mtype = "other"
            entry["milestone_type"] = mtype
            entry["artifact"] = str(event.get("artifact") or "")
            milestones[ident] = entry
        else:
            target = event.get("milestone_id")
            if not isinstance(target, str) or target not in milestones:
                flag("unknown_milestone", ident,
                     f"milestone_id {target!r} does not name an earlier milestone")
                entry["milestone_id"] = str(target)
            else:
                entry["milestone_id"] = target
            entry["artifact"] = str(event.get("artifact") or "")
            entry["method"] = str(event.get("method") or "")
            if start and when < start:
                flag("verification_before_period", ident,
                     "verification precedes the start of the period of performance")
            verifications.append(entry)

    # LAW 7: a verified claim needs a verification event.
    evidenced = {v["milestone_id"] for v in verifications}
    for ident, entry in milestones.items():
        if entry["status"] == "verified" and ident not in evidenced:
            flag("unverified_claim", ident,
                 "status is verified but no verification event references this milestone")

    # LAW 5: statutory caps.
    derived = []
    for ident, entry in milestones.items():
        cap = STATUTORY_CAPS.get((entry["milestone_type"], role))
        if cap is None or end is None:
            continue
        days, ref = cap
        latest = end + timedelta(days=days)
        slack = (latest - entry["date"]).days
        derived.append({
            "id": ident,
            "milestone_type": entry["milestone_type"],
            "statutory_ref": ref,
            "cap_days": days,
            "latest_allowed": latest.isoformat(),
            "declared_due": entry["date"].isoformat(),
            "slack_days": slack,
        })
        if entry["date"] > latest:
            flag("deadline_exceeds_statutory", ident,
                 f"declared due {entry['date'].isoformat()} is later than the "
                 f"{days}-day cap in {ref} ({latest.isoformat()})")
    derived.sort(key=lambda row: (row["latest_allowed"], row["id"]))

    # Overdue is a derived STATE, not a data defect: it is counted and marked
    # but never filed as a violation.
    overdue = []
    for ident, entry in milestones.items():
        if as_of and entry["status"] != "verified" and as_of > entry["date"]:
            overdue.append(ident)
    overdue.sort()

    # LAW 9: retention.
    retention = {"derived_until": None, "declared_until": None, "hold": False,
                 "reference": RETENTION_REF}
    hold = bool(record.get("retention", {}).get("hold")) if isinstance(
        record.get("retention"), dict) else False
    retention["hold"] = hold
    declared_raw = record.get("retention", {}).get("declared_until") if isinstance(
        record.get("retention"), dict) else None
    declared = parse_iso(declared_raw) if declared_raw is not None else None
    if declared_raw is not None and declared is None:
        flag("bad_date", "retention.declared_until",
             f"declared_until {declared_raw!r} is not a strict ISO calendar day")

    final_report = parse_iso(record.get("final_financial_report_submitted"))
    if final_report is None:
        flag("missing_final_report_date", "final_financial_report_submitted",
             "final financial report submission date is required to derive retention")
    elif hold:
        retention["reference"] = HOLD_REF
        if declared is not None:
            flag("retention_declared_during_hold", "retention.declared_until",
                 f"a destruction date is declared while a litigation/audit hold "
                 f"applies ({HOLD_REF})")
    else:
        retention["derived_until"] = plus_years(final_report, RETENTION_YEARS).isoformat()
        retention["declared_until"] = declared.isoformat() if declared else None
        if declared and declared < parse_iso(retention["derived_until"]):
            flag("retention_shortfall", "retention.declared_until",
                 f"declared destruction {declared.isoformat()} precedes the "
                 f"{RETENTION_YEARS}-year retention end "
                 f"{retention['derived_until']} ({RETENTION_REF})")

    timeline = sorted(milestones.values(), key=lambda e: (e["date"], e["index"], e["id"]))
    timeline += sorted(verifications, key=lambda e: (e["date"], e["index"], e["id"]))
    timeline.sort(key=lambda e: (e["date"], e["index"], e["id"]))

    violations.sort(key=lambda v: (v["kind"], v["id"]))

    status_counts = {s: 0 for s in STATUSES}
    for entry in milestones.values():
        status_counts[entry["status"]] += 1

    return {
        "award": {
            "id": str(award.get("id") or ""),
            "title": str(award.get("title") or ""),
            "agency": str(award.get("agency") or ""),
            "role": role if role in ROLES else None,
            "period_start": start.isoformat() if start else None,
            "period_end": end.isoformat() if end else None,
        },
        "as_of": as_of.isoformat() if as_of else None,
        "n_events": len(timeline) + len(unplaceable),
        "n_milestones": len(milestones),
        "n_verifications": len(verifications),
        "n_placed": len(timeline),
        "n_unplaceable": len(unplaceable),
        "n_overdue": len(overdue),
        "overdue_ids": overdue,
        "status_counts": status_counts,
        "derived_deadlines": derived,
        "retention": retention,
        "unplaceable": sorted(unplaceable, key=lambda u: u["id"]),
        "_timeline": timeline,
        "violations": violations,
        "n_violations": len(violations),
    }


# --- rendering ----------------------------------------------------------

CSS = """
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;padding:2rem 1.25rem 4rem;background:#0e1116;color:#e8ecf2;
font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
main{max-width:62rem;margin:0 auto}
h1{font-size:1.6rem;margin:0 0 .25rem}
h2{font-size:1.15rem;margin:2.25rem 0 .5rem;border-bottom:1px solid #2b3340;padding-bottom:.3rem}
h3{font-size:1rem;margin:0 0 .35rem}
.sub{color:#a9b4c6;margin:0 0 1.5rem}
table{border-collapse:collapse;width:100%;margin:.5rem 0 1rem;background:#161b22}
caption{text-align:left;color:#a9b4c6;padding:.35rem 0;font-size:.9rem}
th,td{border:1px solid #2b3340;padding:.45rem .6rem;text-align:left;vertical-align:top}
th{background:#1c2330;font-weight:600}
.num{text-align:right;font-variant-numeric:tabular-nums}
ol.timeline{list-style:none;margin:1rem 0;padding:0 0 0 1.5rem;border-left:2px solid #2b3340}
ol.timeline>li{position:relative;margin:0 0 1.1rem;padding:.7rem .9rem;background:#161b22;
border:1px solid #2b3340;border-radius:.4rem}
ol.timeline>li::before{content:"";position:absolute;left:-1.95rem;top:1.05rem;width:.7rem;
height:.7rem;border-radius:50%;background:#7fb2ff}
/* Status/overdue dots must OUT-SPECIFY the base rule above: the base
   selector is (0,1,3), so a bare `li[data-status=...]::before` at (0,1,2)
   loses to it and the colour silently never applies. Keep these qualified
   with `ol.timeline>` and declare overdue last so it wins over status. */
ol.timeline>li[data-status=verified]::before{background:#7ee0a4}
ol.timeline>li[data-status=missing]::before{background:#ff8a8a}
ol.timeline>li[data-overdue=true]::before{background:#ffb86b}
.when{margin:0 0 .4rem;color:#a9b4c6;font-size:.9rem}
.tag{display:inline-block;border:1px solid #2b3340;border-radius:.25rem;padding:.05rem .4rem;
margin-right:.3rem;font-size:.78rem;color:#a9b4c6;background:#0e1116}
.tag.ok{color:#7ee0a4}.tag.warn{color:#ffb86b}.tag.bad{color:#ff8a8a}
.note{margin:.3rem 0 0;color:#a9b4c6;font-size:.9rem}
ul.defects{list-style:disc;padding-left:1.2rem}
ul.defects li{margin:.3rem 0}
code{background:#0e1116;border:1px solid #2b3340;border-radius:.2rem;padding:.05rem .25rem;
font-size:.85em}
footer{margin-top:2.5rem;color:#a9b4c6;font-size:.85rem;border-top:1px solid #2b3340;padding-top:.8rem}
@media print{
:root{color-scheme:light}
body{background:#fff;color:#000;padding:0}
table,ol.timeline>li{background:#fff;border-color:#444}
th{background:#eee}
h2,footer{border-color:#444}
.sub,.when,.note,caption{color:#222}
.tag{background:#fff;border-color:#444;color:#000}
.tag.ok,.tag.warn,.tag.bad{color:#000}
ol.timeline{border-left-color:#444}
ol.timeline>li::before{background:#000}
ol.timeline>li[data-status=verified]::before,ol.timeline>li[data-status=missing]::before,
ol.timeline>li[data-overdue=true]::before{background:#000}
ol.timeline>li{break-inside:avoid}
}
"""


def esc(value):
    return html.escape(str(value), quote=True)


def tag(text, cls=""):
    attr = f' class="tag {cls}"' if cls else ' class="tag"'
    return f"<span{attr}>{esc(text)}</span>"


def render_time(when):
    """A ``<time>`` with a machine value and unambiguous visible text (LAWS 10, 13, 14)."""
    return f'<time datetime="{esc(when.isoformat())}">{esc(spoken(when))}</time>'


def status_tag(status):
    return tag(status, {"verified": "ok", "missing": "bad"}.get(status, ""))


def render_html(envelope, input_name):
    award = envelope["award"]
    out = []
    add = out.append

    add("<!DOCTYPE html>")
    add('<html lang="en">')
    add("<head>")
    add('<meta charset="utf-8">')
    add('<meta name="viewport" content="width=device-width, initial-scale=1">')
    add(f"<title>{esc(award['title'] or 'Grant audit trail')}</title>")
    add(f"<style>{CSS}</style>")
    add("</head>")
    add("<body>")
    add("<main>")

    add(f"<h1>{esc(award['title'] or 'Grant audit trail')}</h1>")
    add('<p class="sub">'
        f"Award {esc(award['id'] or '—')} · {esc(award['agency'] or '—')} · "
        f"role {esc(award['role'] or 'unknown')}</p>")

    add('<table><caption>Award record</caption><tbody>')
    for name, value in (
        ("Period start", award["period_start"]),
        ("Period end", award["period_end"]),
        ("As of", envelope["as_of"]),
    ):
        parsed = parse_iso(value) if value else None
        cell = render_time(parsed) if parsed else "—"
        add(f'<tr><th scope="row">{esc(name)}</th><td>{cell}</td></tr>')
    add("</tbody></table>")

    add('<table><caption>Counts</caption><thead><tr>'
        '<th scope="col">Measure</th><th scope="col" class="num">Count</th>'
        "</tr></thead><tbody>")
    for name, value in (
        ("Milestones", envelope["n_milestones"]),
        ("Verification events", envelope["n_verifications"]),
        ("Placed on the timeline", envelope["n_placed"]),
        ("Withheld (unparseable date)", envelope["n_unplaceable"]),
        ("Overdue at the as-of date", envelope["n_overdue"]),
        ("Data defects", envelope["n_violations"]),
    ):
        add(f'<tr><th scope="row">{esc(name)}</th>'
            f'<td class="num">{value}</td></tr>')
    add("</tbody></table>")

    # LAW 12: defects render in the page.
    add('<section aria-labelledby="defects-h">')
    add('<h2 id="defects-h">Data defects</h2>')
    if envelope["violations"]:
        add(f'<p class="note">{envelope["n_violations"]} defect(s) found in the '
            "input record. They are listed here rather than hidden, because an "
            "audit artefact that conceals its own defects is worse than one "
            "that has them.</p>")
        add('<ul class="defects">')
        for row in envelope["violations"]:
            add(f"<li>{tag(row['kind'], 'bad')} <code>{esc(row['id'])}</code> — "
                f"{esc(row['detail'])}</li>")
        add("</ul>")
    else:
        add('<p class="note">No data defects found.</p>')
    add("</section>")

    add('<section aria-labelledby="timeline-h">')
    add('<h2 id="timeline-h">Audit timeline</h2>')
    if envelope["n_placed"]:
        add('<p class="note">Chronological. Overdue is derived from the as-of '
            "date and is a state, not a data defect.</p>")
        add('<ol class="timeline">')
        overdue = set(envelope["overdue_ids"])
        for entry in envelope["_timeline"]:
            is_overdue = entry["id"] in overdue
            add(f'<li data-kind="{esc(entry["kind"])}" '
                f'data-status="{esc(entry["status"])}" '
                f'data-overdue="{"true" if is_overdue else "false"}">')
            add(f"<h3>{esc(entry['label'])}</h3>")
            add(f'<p class="when">{render_time(entry["date"])} '
                f'{tag(entry["kind"])}{status_tag(entry["status"])}'
                f'{tag("overdue", "warn") if is_overdue else ""}</p>')
            if entry["kind"] == "milestone":
                add(f'<p class="note">Type {esc(entry["milestone_type"])}'
                    + (f' · artifact {esc(entry["artifact"])}' if entry["artifact"] else "")
                    + "</p>")
            else:
                add(f'<p class="note">Verifies milestone '
                    f'<code>{esc(entry["milestone_id"])}</code>'
                    + (f' · artifact {esc(entry["artifact"])}' if entry["artifact"] else "")
                    + (f' · method {esc(entry["method"])}' if entry["method"] else "")
                    + "</p>")
            add("</li>")
        add("</ol>")
    else:
        add('<p class="note">No event could be placed on the timeline.</p>')

    if envelope["unplaceable"]:
        add('<h3>Withheld from the timeline</h3>')
        add('<p class="note">These events carry a date the tool will not guess at, '
            "so they are named here instead of being placed.</p>")
        add('<ul class="defects">')
        for row in envelope["unplaceable"]:
            add(f"<li><code>{esc(row['id'])}</code> — {esc(row['label'])} "
                f"(date {esc(row['raw_date'])!r})</li>")
        add("</ul>")
    add("</section>")

    add('<section aria-labelledby="caps-h">')
    add('<h2 id="caps-h">Statutory deadlines</h2>')
    if envelope["derived_deadlines"]:
        add('<table><caption>Latest lawful date derived from the period of '
            "performance, against the declared due date</caption><thead><tr>"
            '<th scope="col">Milestone</th><th scope="col">Type</th>'
            '<th scope="col">Authority</th>'
            '<th scope="col" class="num">Cap (days)</th>'
            '<th scope="col">Latest lawful</th><th scope="col">Declared</th>'
            '<th scope="col" class="num">Slack</th></tr></thead><tbody>')
        for row in envelope["derived_deadlines"]:
            latest = parse_iso(row["latest_allowed"])
            declared = parse_iso(row["declared_due"])
            add("<tr>"
                f'<th scope="row"><code>{esc(row["id"])}</code></th>'
                f'<td>{esc(row["milestone_type"])}</td>'
                f'<td>{esc(row["statutory_ref"])}</td>'
                f'<td class="num">{row["cap_days"]}</td>'
                f'<td><span data-derived="true">{render_time(latest)}</span> '
                f'{tag("derived")}</td>'
                f"<td>{render_time(declared)}</td>"
                f'<td class="num">{row["slack_days"]}</td></tr>')
        add("</tbody></table>")
    else:
        add('<p class="note">No milestone carries a statutory cap for this role.</p>')
    add("</section>")

    add('<section aria-labelledby="retention-h">')
    add('<h2 id="retention-h">Record retention</h2>')
    retention = envelope["retention"]
    add('<table><caption>Retention under '
        f'{esc(retention["reference"])}</caption><tbody>')
    add(f'<tr><th scope="row">Authority</th><td>{esc(retention["reference"])}</td></tr>')
    if retention["hold"]:
        add('<tr><th scope="row">Derived destruction date</th><td>'
            "None — a litigation, claim or audit hold applies, so the "
            "retention period has not expired.</td></tr>")
    elif retention["derived_until"]:
        derived_until = parse_iso(retention["derived_until"])
        add('<tr><th scope="row">Derived destruction date</th><td>'
            f'<span data-derived="true">{render_time(derived_until)}</span> '
            f'{tag("derived")}</td></tr>')
    else:
        add('<tr><th scope="row">Derived destruction date</th><td>'
            "Not derivable — the final financial report submission date is "
            "missing or unparseable.</td></tr>")
    declared_until = retention["declared_until"]
    if declared_until:
        add('<tr><th scope="row">Declared destruction date</th><td>'
            f"{render_time(parse_iso(declared_until))}</td></tr>")
    else:
        add('<tr><th scope="row">Declared destruction date</th><td>'
            "Not declared.</td></tr>")
    add("</tbody></table>")
    add("</section>")

    add("<footer>")
    add(f"Rendered from {esc(input_name)} by grant_timeline_html.py. "
        "Dates are computed from the cited sections of 2 CFR part 200 and are "
        "not legal advice. Deterministic: no clock, no external asset.")
    add("</footer>")
    add("</main>")
    add("</body>")
    add("</html>")
    return "\n".join(out) + "\n"


# --- cli ----------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Render a grant audit-trail timeline as accessible dark-theme HTML.")
    parser.add_argument("--input", default="tools/grant_timeline_example.json")
    parser.add_argument("--out-dir", default="runs/grant-timeline")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    in_path = Path(args.input)
    try:
        record = json.loads(in_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"error: cannot read {args.input}: {exc}", file=sys.stderr)
        return 1

    try:
        envelope = analyse(record)
    except GrantInputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    timeline = envelope.pop("_timeline", [])
    envelope = {k: v for k, v in envelope.items() if k != "_timeline"}
    envelope["input"] = in_path.name  # relocatable: never an absolute path (LAW 15)

    out_dir = Path(args.out_dir)
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "timeline.html").write_text(
            render_html({**envelope, "_timeline": timeline}, in_path.name),
            encoding="utf-8")
        (out_dir / "results.json").write_text(
            json.dumps(envelope, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    except OSError as exc:
        print(f"error: cannot write to {args.out_dir}: {exc}", file=sys.stderr)
        return 1

    if not args.quiet:
        print(f"{envelope['n_milestones']} milestone(s), "
              f"{envelope['n_verifications']} verification(s), "
              f"{envelope['n_overdue']} overdue, "
              f"{envelope['n_violations']} defect(s) -> {out_dir}")
    return 2 if envelope["n_violations"] else 0


if __name__ == "__main__":
    sys.exit(main())
