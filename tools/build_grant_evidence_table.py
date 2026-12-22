#!/usr/bin/python3
"""build_grant_evidence_table.py — federal/state grant compliance evidence
checklist table generator (JSON -> HTML).

Synthetic evaluation & compliance checklist manifest:

    {"title": str?, "items": [
        {"requirement": str, "level": "federal"|"state"?, "agency": str?,
         "evidence": str, "status": "satisfied"|"at_risk"|"not_started"?,
         "due": str?}]}

-> one deterministic dark-theme accessible HTML card table (section landmark,
   caption + scoped headers, status/level badges), zero external CDN
   (inline <style> only, w310 palette family).

Laws:
- Schema law: top level must be an object with an ``items`` list; absent or
  wrong type -> ``items_missing`` violation + rc 1. Empty list -> rc 2 with
  a "No checklist items" notice on stderr (w310 empty-input law).
- Item laws: each item must be an object (``item_not_object``, skipped);
  ``requirement`` + ``evidence`` required non-empty strings
  (``requirement_missing``/``evidence_missing``, item skipped).
- Status law: ``status`` must be one of satisfied/at_risk/not_started;
  absent -> rendered ``not_started`` (no violation); invalid ->
  ``status_invalid`` + rendered ``not_started``. Badge text is the status
  label, so colour is never the only channel (WCAG 1.4.1).
- Level law: ``level`` optional; ``federal``/``state`` render a modifier
  class ``grant-level--federal`` (#93c5fd) / ``grant-level--state``
  (#c4b5fd); absent or invalid (``level_invalid``) -> em-dash cell, no badge.
- Optional-field law: ``agency``/``due`` rendered verbatim (escaped) when a
  non-empty string; absent/empty/non-string -> em-dash placeholder cell.
  Fixed six-column table: Requirement | Level | Agency | Evidence | Status |
  Due (column set never varies).
- Summary law: over ACCEPTED items only — n_total, n_satisfied, n_at_risk,
  n_not_started, compliance_pct = round(100 * n_satisfied / n_total);
  rendered as ``"<sat> of <n> satisfied (<pct>%) — <risk> at risk,
  <not> not started"``.
- Escape law: ``html.escape(value, quote=True)`` on title + every field.
- Landmark law: line 1 ``<section class="grant-evidence"
  aria-labelledby="grant-evidence-heading">`` naming
  ``<h2 class="grant-evidence-heading" id="grant-evidence-heading">``
  (escaped title); element order section > style > summary p > scroll div >
  table > caption > thead > tbody; ``<th scope="col">`` x6 in thead,
  ``<th scope="row">`` per body row; trailing newline.
- Zero-CDN law: inline ``<style>`` only — no ``<script>``, ``<link>``,
  ``url(``, ``@import``, ``xlink``.
- Dark-theme law: page bg ``#101418``, table bg ``#161b22``, text
  ``#e5e7eb`` (w310 palette family).
- Responsive law: ``.grant-scroll { overflow-x: auto; }`` wrapper plus
  ``min-width: 48rem`` on the table so narrow viewports scroll, never squash.
- rc laws: 0 clean; 1 unreadable/bad-JSON/not-object/items_missing;
  2 missing arg or no items.
- ``--out`` writes the snippet to a file else stdout; ``--title`` overrides
  the heading (default "Grant Compliance Evidence Checklist"); ``--report``
  prints a stderr JSON payload {schema, n_items, violations, summary,
  html_sha256} (schema ``l3-portfolio/grant-evidence-table/v1``, sort_keys).
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import sys

STATUSES = ("satisfied", "at_risk", "not_started")
STATUS_LABELS = {"satisfied": "Satisfied", "at_risk": "At risk",
                 "not_started": "Not started"}
LEVELS = ("federal", "state")
LEVEL_LABELS = {"federal": "Federal", "state": "State"}
COLUMN_LABELS = ("Requirement", "Level", "Agency", "Evidence", "Status",
                 "Due")
EM_DASH = "\u2014"

STYLE_BLOCK = (
    "  <style>\n"
    "    .grant-evidence { background: #101418; color: #e5e7eb; padding: 1rem; }\n"
    "    .grant-evidence-heading { margin: 0 0 0.75rem; font-size: 1.25rem; }\n"
    "    .grant-summary { color: #94a3b8; font-size: 0.85rem; margin: 0 0 0.75rem; }\n"
    "    .grant-scroll { overflow-x: auto; }\n"
    "    .grant-table { border-collapse: collapse; width: 100%;\n"
    "      min-width: 48rem; background: #161b22; }\n"
    "    .grant-table caption { caption-side: top; text-align: left;\n"
    "      color: #94a3b8; font-size: 0.8rem; padding: 0.25rem 0; }\n"
    "    .grant-table th, .grant-table td { border: 1px solid #2a3038;\n"
    "      padding: 0.5rem 0.6rem; text-align: left; vertical-align: top;\n"
    "      font-size: 0.85rem; }\n"
    "    .grant-table thead th { background: #1c2330; }\n"
    "    .grant-table tbody th { font-weight: 600; }\n"
    "    .grant-level, .grant-status { display: inline-block; border-radius: 0.5rem;\n"
    "      padding: 0.1rem 0.5rem; font-size: 0.75rem; font-weight: 600; }\n"
    "    .grant-level--federal { background: #1d2a3a; color: #93c5fd; }\n"
    "    .grant-level--state { background: #2a2338; color: #c4b5fd; }\n"
    "    .grant-status--satisfied { background: #14291d; color: #4ade80; }\n"
    "    .grant-status--at_risk { background: #2b2410; color: #fbbf24; }\n"
    "    .grant-status--not_started { background: #2c1618; color: #f87171; }\n"
    "  </style>"
)


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _optional_str(value):
    """Return value when a non-empty string, else None."""
    if isinstance(value, str) and value.strip():
        return value
    return None


def compute(payload) -> tuple[list[dict], list[dict]]:
    """Return (items in document order, violations sorted by (kind, detail))."""
    violations: list[dict] = []
    items: list[dict] = []
    if not isinstance(payload, dict):
        return items, [{"kind": "items_missing",
                        "detail": "top level not an object"}]
    raw_items = payload.get("items")
    if not isinstance(raw_items, list):
        return items, [{"kind": "items_missing",
                        "detail": "items absent or not a list"}]
    for index, raw in enumerate(raw_items):
        if not isinstance(raw, dict):
            violations.append({"kind": "item_not_object",
                               "detail": f"index {index}"})
            continue
        requirement = raw.get("requirement")
        evidence = raw.get("evidence")
        if not isinstance(requirement, str) or not requirement.strip():
            violations.append({"kind": "requirement_missing",
                               "detail": f"index {index}"})
            continue
        if not isinstance(evidence, str) or not evidence.strip():
            violations.append({"kind": "evidence_missing",
                               "detail": f"index {index}"})
            continue
        level = raw.get("level")
        if level is not None and level not in LEVELS:
            violations.append({"kind": "level_invalid",
                               "detail": f"index {index}"})
            level = None
        status = raw.get("status")
        if status is None:
            status = "not_started"
        elif status not in STATUSES:
            violations.append({"kind": "status_invalid",
                               "detail": f"index {index}"})
            status = "not_started"
        items.append({
            "requirement": requirement,
            "level": level,
            "agency": _optional_str(raw.get("agency")),
            "evidence": evidence,
            "status": status,
            "due": _optional_str(raw.get("due")),
        })
    violations.sort(key=lambda violation: (violation["kind"],
                                           violation["detail"]))
    return items, violations


def summarize(items: list[dict]) -> dict:
    """Compliance summary over accepted items (caller guarantees n > 0)."""
    total = len(items)
    satisfied = sum(1 for item in items if item["status"] == "satisfied")
    at_risk = sum(1 for item in items if item["status"] == "at_risk")
    not_started = sum(1 for item in items
                      if item["status"] == "not_started")
    return {
        "n_total": total,
        "n_satisfied": satisfied,
        "n_at_risk": at_risk,
        "n_not_started": not_started,
        "compliance_pct": round(100 * satisfied / total),
    }


def _summary_line(summary: dict) -> str:
    return (f'{summary["n_satisfied"]} of {summary["n_total"]} satisfied '
            f'({summary["compliance_pct"]}%) \u2014 '
            f'{summary["n_at_risk"]} at risk, '
            f'{summary["n_not_started"]} not started')


def render(items: list[dict], title: str) -> str:
    summary = summarize(items)
    lines = [
        '<section class="grant-evidence" '
        'aria-labelledby="grant-evidence-heading">',
        f'  <h2 class="grant-evidence-heading" '
        f'id="grant-evidence-heading">{_esc(title)}</h2>',
        STYLE_BLOCK,
        f'  <p class="grant-summary">{_summary_line(summary)}</p>',
        '  <div class="grant-scroll">',
        '  <table class="grant-table">',
        f'    <caption class="grant-caption">Compliance evidence checklist '
        f'({summary["n_total"]} items)</caption>',
        '    <thead>',
        '      <tr>'
        + "".join(f'<th scope="col">{label}</th>'
                  for label in COLUMN_LABELS)
        + '</tr>',
        '    </thead>',
        '    <tbody>',
    ]
    for item in items:
        lines.append('      <tr>')
        lines.append(f'        <th scope="row">{_esc(item["requirement"])}</th>')
        if item["level"] is not None:
            lines.append('        <td><span class="grant-level grant-level--'
                         + item["level"] + '">'
                         + LEVEL_LABELS[item["level"]] + '</span></td>')
        else:
            lines.append(f'        <td>{EM_DASH}</td>')
        agency = item["agency"]
        lines.append(f'        <td>{_esc(agency) if agency is not None else EM_DASH}</td>')
        lines.append(f'        <td>{_esc(item["evidence"])}</td>')
        lines.append('        <td><span class="grant-status grant-status--'
                     + item["status"] + '">'
                     + STATUS_LABELS[item["status"]] + '</span></td>')
        due = item["due"]
        lines.append(f'        <td>{_esc(due) if due is not None else EM_DASH}</td>')
        lines.append('      </tr>')
    lines.append('    </tbody>')
    lines.append('  </table>')
    lines.append('  </div>')
    lines.append('</section>')
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="grant compliance evidence checklist table generator "
                    "(JSON -> HTML)")
    parser.add_argument("manifest", help="checklist items JSON manifest path")
    parser.add_argument("--out", default=None,
                        help="write the snippet to FILE")
    parser.add_argument("--title", default="Grant Compliance Evidence Checklist",
                        help="section heading text (default: Grant Compliance "
                             "Evidence Checklist)")
    parser.add_argument("--report", action="store_true",
                        help="print a stderr JSON payload")
    args = parser.parse_args(argv)

    try:
        with open(args.manifest, encoding="utf-8") as handle:
            payload = json.load(handle)
    except OSError as exc:
        print(f"error: cannot read {args.manifest}: {exc}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"error: bad JSON: {exc}", file=sys.stderr)
        return 1

    items, violations = compute(payload)
    if not items:
        kinds = {violation["kind"] for violation in violations}
        if "items_missing" in kinds:
            return 1
        print("No checklist items", file=sys.stderr)
        return 2

    snippet = render(items, args.title)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(snippet)
    else:
        sys.stdout.write(snippet)

    if args.report:
        report = {
            "schema": "l3-portfolio/grant-evidence-table/v1",
            "n_items": len(items),
            "violations": violations,
            "summary": summarize(items),
            "html_sha256": hashlib.sha256(snippet.encode("utf-8")).hexdigest(),
        }
        print(json.dumps(report, sort_keys=True), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())