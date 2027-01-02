"""Case study outcome-first header check (pure Python, stdlib only).

Confirms a markdown case study leads with a quantified result: after
the H1 (frontmatter skipped), the first content block within
``max_lead_lines`` must contain a quantified token (percent, pp,
fraction ``k/n``, ratio, or a number with a unit such as ms/$/s).
A prose-only lead, a missing H1, or a result that only appears after
the first ``##`` heading fails the check.

Distinct from ``ft7_heading_outline`` (heading structure only): this
one audits the lead's evidence, not its outline.

Verified against lead-with-results case-study practice via search_hub
(SearXNG tier1, 2027-01-02).
"""
import re
from pathlib import Path

SCHEMA = "l3-portfolio/ft7-outcome-hdr-ok/v1"
_QUANT_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:%|pp|pts?|ms|seconds?|minutes?|hours?|x|×)\b"
    r"|\b\d+\s*/\s*\d+\b"
    r"|\$\s*\d+(?:\.\d+)?"
    r"|\b\d+(?:\.\d+)?\s*(?:tokens?|cases?|episodes?|queries?|samples?)\b",
    re.I,
)
_H1_RE = re.compile(r"^#\s+\S")
_H2_RE = re.compile(r"^##\s+\S")
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|ZWork|Probate", re.I)


class OutcomeHdrError(ValueError):
    """Raised for bad inputs."""


def is_quantified(text):
    """True when *text* contains at least one quantified token."""
    return isinstance(text, str) and bool(_QUANT_RE.search(text))


def _strip_frontmatter(lines):
    if lines and lines[0].strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                return lines[index + 1:]
    return lines


def extract_outcome_line(text, *, max_lead_lines=20):
    """Return the first content line after the H1, or None."""
    if not isinstance(text, str):
        raise OutcomeHdrError("text must be a string")
    lines = _strip_frontmatter(text.splitlines())
    for index, line in enumerate(lines):
        if _H1_RE.match(line):
            for lead in lines[index + 1:index + 1 + max_lead_lines]:
                stripped = lead.strip()
                if stripped and not stripped.startswith("#"):
                    return stripped
            return None
    return None


def check_markdown(text, *, max_lead_lines=20, require_h1=True):
    """Validate that a case study leads with a quantified result."""
    if not isinstance(text, str) or not text.strip():
        raise OutcomeHdrError("text must be a non-empty string")
    if isinstance(max_lead_lines, bool) or not isinstance(max_lead_lines, int) or max_lead_lines < 1:
        raise OutcomeHdrError("max_lead_lines must be a positive int")
    lines = _strip_frontmatter(text.splitlines())
    h1_index = next((i for i, line in enumerate(lines) if _H1_RE.match(line)), None)
    issues = []
    if h1_index is None:
        if require_h1:
            issues.append({"code": "missing_h1", "message": "no H1 heading found"})
        return {"schema": SCHEMA, "ok": False, "issues": issues, "outcome_line": None}
    lead = None
    for offset, line in enumerate(lines[h1_index + 1:h1_index + 1 + max_lead_lines], start=1):
        stripped = line.strip()
        if not stripped:
            continue
        if _H2_RE.match(stripped):
            issues.append({"code": "outcome_too_late", "message": "first heading section starts before any lead content"})
            break
        if stripped.startswith("#"):
            continue
        lead = stripped
        break
    if lead is None and not issues:
        issues.append({"code": "no_lead", "message": f"no content within {max_lead_lines} lines after H1"})
    if lead is not None:
        if not is_quantified(lead):
            issues.append({"code": "unquantified_lead", "message": f"lead has no quantified token: {lead!r}"})
        if _AIRGAP_RE.search(lead):
            issues.append({"code": "air_gap", "message": "lead breaks the strict L2/L3 air-gap"})
    return {"schema": SCHEMA, "ok": not issues, "issues": issues, "outcome_line": lead}


def check_file(path, **kwargs):
    """Read a .md file and check its outcome-first header."""
    path = Path(path)
    if path.suffix.lower() != ".md":
        raise OutcomeHdrError(f"expected .md file, got {path.suffix!r}")
    return check_markdown(path.read_text(encoding="utf-8"), **kwargs)


def render_markdown(report):
    """Render a check report as Markdown."""
    lines = [f"# Outcome-first header — {'PASS' if report['ok'] else 'FAIL'}",
             f"- schema: `{report['schema']}`",
             f"- outcome line: {report['outcome_line']!r}"]
    for issue in report["issues"]:
        lines.append(f"- `{issue['code']}`: {issue['message']}")
    if not report["issues"]:
        lines.append("- no issues")
    return "\n".join(lines) + "\n"
