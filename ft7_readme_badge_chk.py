"""Showcase card summary linter (pure Python, stdlib only).

Checks Markdown project cards (``##`` sections) in a showcase README:
every card must have a non-empty title (the heading itself) plus
non-empty ``Outcome:`` and ``Method:`` lines. Optionally requires a
badge image (``![...](...)``) per card.

Public API:
    parse_cards(markdown) -> list of {"title", "heading_line", "body"}
    check_card(card, *, require_badge=False) -> dict
    check_markdown(markdown, *, require_badge=False) -> dict
    check_file(path, *, require_badge=False) -> dict
    render_markdown(report) -> str

A card result is ``{"title", "ok", "issues"}`` with issue codes:
``empty_title``, ``missing_outcome``, ``empty_outcome``,
``missing_method``, ``empty_method``, ``missing_badge``.
Outcome/method lines may be plain (``Outcome: ...``) or bulleted
(``- **Outcome:** ...``); the value after the colon must be non-empty.
"""
import re

SCHEMA = "l3-portfolio/ft7-readme-badge-chk/v1"
_HEADING_RE = re.compile(r"^##\s*(.*)$")
_FIELD_RE = re.compile(
    r"^\s*(?:[-*]\s*)?(?:\*\*)?(Outcome|Method)(?:\*\*)?\s*:\s*(.*)$", re.I)
_BADGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")


class BadgeChkError(ValueError):
    """Raised for malformed markdown input or unreadable files."""


def _issue(code, message):
    return {"code": code, "message": message}


def parse_cards(markdown):
    """Split markdown into ``##`` card sections (intro before first heading ignored)."""
    if not isinstance(markdown, str):
        raise BadgeChkError(f"markdown must be a string, got {markdown!r}")
    cards, current = [], None
    for lineno, line in enumerate(markdown.splitlines(), start=1):
        match = _HEADING_RE.match(line)
        if match:
            if current is not None:
                cards.append(current)
            current = {"title": match.group(1).strip(), "heading_line": lineno, "body": []}
        elif current is not None:
            current["body"].append(line)
    if current is not None:
        cards.append(current)
    return cards


def _field(body_lines, field):
    """Return (present, has_value) for an Outcome/Method line."""
    present = False
    for line in body_lines:
        match = _FIELD_RE.match(line)
        if match and match.group(1).lower() == field:
            present = True
            if match.group(2).strip():
                return True, True
    return present, False


def check_card(card, *, require_badge=False):
    """Check one parsed card for title, outcome, method (and badge)."""
    issues = []
    if not card["title"]:
        issues.append(_issue("empty_title", "card heading title must not be empty"))
    for field in ("outcome", "method"):
        present, has_value = _field(card["body"], field)
        if not present:
            issues.append(_issue(f"missing_{field}", f"card must include a {field.capitalize()}: line"))
        elif not has_value:
            issues.append(_issue(f"empty_{field}", f"{field.capitalize()}: line must have a non-empty value"))
    if require_badge and not _BADGE_RE.search("\n".join(card["body"])):
        issues.append(_issue("missing_badge", "card must include a badge image ![...](...)"))
    return {"title": card["title"], "ok": not issues, "issues": issues}


def check_markdown(markdown, *, require_badge=False):
    """Check every ``##`` card in a markdown document."""
    results = [check_card(card, require_badge=require_badge) for card in parse_cards(markdown)]
    return {
        "schema": SCHEMA,
        "cards_checked": len(results),
        "ok_count": sum(1 for r in results if r["ok"]),
        "bad_count": sum(1 for r in results if not r["ok"]),
        "results": results,
    }


def check_file(path, *, require_badge=False):
    """Read a markdown file and check its cards."""
    try:
        with open(path, encoding="utf-8") as handle:
            markdown = handle.read()
    except OSError as exc:
        raise BadgeChkError(f"cannot read {path!r}: {exc}") from exc
    report = check_markdown(markdown, require_badge=require_badge)
    report["path"] = str(path)
    return report


def render_markdown(report):
    """Render a check_markdown/check_file report as Markdown."""
    lines = [f"# README Badge Check ({report['schema']})", "",
             f"- cards checked: {report['cards_checked']}  ok: {report['ok_count']}  bad: {report['bad_count']}", ""]
    for result in report["results"]:
        if result["ok"]:
            lines.append(f"- OK `{result['title']}`")
        else:
            codes = ", ".join(i["code"] for i in result["issues"])
            lines.append(f"- BAD `{result['title']}` ({codes})")
    return "\n".join(lines) + "\n"
