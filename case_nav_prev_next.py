"""Case study previous/next navigation builder.

Pure Python, stdlib only. Cases are ordered by an explicit ``order``
field when every case carries one, otherwise by input order. For each
case the navigator prefers the previous/next case in the same
``category``; when the category has no neighbor on a side it falls
back to the global neighbor (``scope: "global"``), and to ``None`` at
the ends of the ordering.
"""

import html

SCHEMA = "l3-portfolio/case-nav-prev-next/v1"


class NavError(ValueError):
    pass


def validate_cases(cases):
    """Return issue strings for a case list (empty = valid)."""
    if not isinstance(cases, (list, tuple)) or not cases:
        return ["cases: expected a non-empty list"]
    issues = []
    seen_ids, seen_orders = set(), set()
    for position, case in enumerate(cases, start=1):
        if not isinstance(case, dict):
            issues.append(f"case {position}: expected a dict")
            continue
        case_id = case.get("id")
        if not isinstance(case_id, str) or not case_id.strip():
            issues.append(f"case {position}: missing id")
        elif case_id in seen_ids:
            issues.append(f"id: duplicate {case_id!r}")
        seen_ids.add(case_id)
        if not isinstance(case.get("title"), str) or not case["title"].strip():
            issues.append(f"case {case_id or position}: missing title")
        href = case.get("href")
        if not isinstance(href, str) or not href.startswith(("/", "http://", "https://")):
            issues.append(f"case {case_id or position}: href must start with /, http://, or https://")
        if "order" in case:
            if not isinstance(case["order"], int) or isinstance(case["order"], bool):
                issues.append(f"case {case_id or position}: order must be an int")
            elif case["order"] in seen_orders:
                issues.append(f"order: duplicate {case['order']}")
            seen_orders.add(case["order"])
    return issues


def sort_cases(cases):
    """Order cases by ``order`` when all carry it, else preserve input order."""
    issues = validate_cases(cases)
    if issues:
        raise NavError("; ".join(issues))
    if any("order" in case for case in cases):
        if not all("order" in case for case in cases):
            raise NavError("order must be present on every case or none")
        return sorted(cases, key=lambda case: case["order"])
    return list(cases)


def _link(case, scope):
    return {
        "id": case["id"],
        "title": case["title"],
        "href": case["href"],
        "category": case.get("category"),
        "scope": scope,
    }


def build_prev_next(cases):
    """Return ``{case_id: {"prev": link|None, "next": link|None}}``.

    Same-category neighbors win; otherwise the global neighbor is used
    with ``scope: "global"``; ends of the ordering get ``None``.
    """
    ordered = sort_cases(cases)
    navigation = {}
    for index, case in enumerate(ordered):
        category = case.get("category")
        prev = nxt = None
        for candidate in reversed(ordered[:index]):
            if candidate.get("category") == category:
                prev = _link(candidate, "category")
                break
        if prev is None and index > 0:
            prev = _link(ordered[index - 1], "global")
        for candidate in ordered[index + 1:]:
            if candidate.get("category") == category:
                nxt = _link(candidate, "category")
                break
        if nxt is None and index + 1 < len(ordered):
            nxt = _link(ordered[index + 1], "global")
        navigation[case["id"]] = {"prev": prev, "next": nxt}
    return navigation


def prev_next_for(cases, case_id):
    """Navigation entry for one case id; raises ``NavError`` if unknown."""
    navigation = build_prev_next(cases)
    if case_id not in navigation:
        raise NavError(f"unknown case id: {case_id!r}")
    return navigation[case_id]


def render_prev_next_html(entry):
    """Render a prev/next ``<nav>`` block; empty string when no links."""
    parts = []
    if entry.get("prev"):
        link = entry["prev"]
        parts.append(
            f'<a rel="prev" href="{html.escape(link["href"], quote=True)}">'
            f'&larr; Previous: {html.escape(link["title"])}</a>'
        )
    if entry.get("next"):
        link = entry["next"]
        parts.append(
            f'<a rel="next" href="{html.escape(link["href"], quote=True)}">'
            f'Next: {html.escape(link["title"])} &rarr;</a>'
        )
    if not parts:
        return ""
    return (
        '<nav class="case-prev-next" aria-label="Case study navigation">'
        + "".join(parts)
        + "</nav>"
    )


def render_prev_next_markdown(entry):
    """Render prev/next links as Markdown lines (empty when no links)."""
    lines = []
    if entry.get("prev"):
        link = entry["prev"]
        lines.append(f"← Previous: [{link['title']}]({link['href']})")
    if entry.get("next"):
        link = entry["next"]
        lines.append(f"Next: [{link['title']}]({link['href']}) →")
    return "\n".join(lines)
