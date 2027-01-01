"""Case-study summary length bounds (pure Python, stdlib only).

Keeps meta summaries and hero taglines inside clean display character
bounds so search results and hero cards do not truncate mid-word or
render empty. Lengths are measured on the stripped text; control
characters and newlines are rejected (single-line display fields).

Bounds (inclusive, stripped length):
    meta_summary: 50-160   (search-result meta description display)
    hero_tagline: 10-120   (hero card tagline display)

Public API:
    BOUNDS, check_text(text, kind), check_study(study),
    lint_studies(data), lint_json_text(text), lint_file(path), main(argv)
"""
import json
import re
from pathlib import Path

SCHEMA = "l3-portfolio/study-summary-bounds/v1"
BOUNDS = {"meta_summary": (50, 160), "hero_tagline": (10, 120)}

# Study field -> bound kind. First present field per kind is checked.
_FIELD_KINDS = (
    ("meta_summary", ("meta_description", "meta_summary", "description")),
    ("hero_tagline", ("hero_tagline", "tagline", "hero_text")),
)
_WRAPPER_KEYS = ("studies", "case_studies", "entries", "cards")
_AIR_GAP_RE = re.compile(r"\bL2\b|GlassThorn", re.I)
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")


def _issue(code, field, message, length=None):
    issue = {"code": code, "field": field, "message": message}
    if length is not None:
        issue["length"] = length
    return issue


def check_text(text, kind="meta_summary"):
    """Check one display text against a bound kind; return issue dicts."""
    if kind not in BOUNDS:
        raise ValueError(f"unknown bound kind: {kind!r}")
    minimum, maximum = BOUNDS[kind]
    if not isinstance(text, str):
        return [_issue("not_string", kind, f"{kind} must be a string")]
    stripped = text.strip()
    if not stripped:
        return [_issue("empty", kind, f"{kind} must not be empty")]
    issues = []
    if _CONTROL_RE.search(stripped):
        issues.append(_issue("control_chars", kind,
                             f"{kind} must be single-line (no control chars)"))
    if _AIR_GAP_RE.search(stripped):
        issues.append(_issue("air_gap", kind,
                             f"{kind} breaks the strict L3 air-gap (L2/GlassThorn)"))
    if len(stripped) < minimum:
        issues.append(_issue("too_short", kind,
                             f"{kind} is {len(stripped)} chars, minimum {minimum}",
                             length=len(stripped)))
    elif len(stripped) > maximum:
        issues.append(_issue("too_long", kind,
                             f"{kind} is {len(stripped)} chars, maximum {maximum}",
                             length=len(stripped)))
    return issues


def check_study(study):
    """Check the meta-summary and hero-tagline fields of one study dict."""
    if not isinstance(study, dict):
        return [_issue("not_object", "", "study must be an object")]
    issues = []
    for kind, fields in _FIELD_KINDS:
        for field in fields:
            if field in study:
                for issue in check_text(study[field], kind):
                    issues.append({**issue, "field": field})
                break
        else:
            issues.append(_issue(f"missing_{kind}", kind,
                                 f"study needs one of: {', '.join(fields)}"))
    return issues


def lint_studies(data):
    """Lint a study, a list of studies, or a {studies|...: [...]} wrapper."""
    if isinstance(data, dict) and not any(
            f in data for _, fields in _FIELD_KINDS for f in fields):
        for key in _WRAPPER_KEYS:
            if isinstance(data.get(key), list):
                data = data[key]
                break
    if isinstance(data, dict):
        studies = [data]
    elif isinstance(data, list):
        studies = data
    else:
        return {"schema": SCHEMA, "ok": False, "checked": 0,
                "issues": [_issue("invalid_shape", "", "expected an object or list")]}
    issues = []
    for index, study in enumerate(studies):
        for issue in check_study(study):
            issues.append({**issue, "index": index})
    return {"schema": SCHEMA, "ok": not issues, "checked": len(studies),
            "issues": issues}


def lint_json_text(text):
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return {"schema": SCHEMA, "ok": False, "checked": 0,
                "issues": [_issue("invalid_json", "", f"invalid JSON: {exc}")]}
    return lint_studies(data)


def lint_file(path):
    return lint_json_text(Path(path).read_text(encoding="utf-8"))


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description="Check case-study summary lengths.")
    parser.add_argument("paths", nargs="+", help="JSON study file(s)")
    args = parser.parse_args(argv)
    reports = [lint_file(p) for p in args.paths]
    for path, report in zip(args.paths, reports):
        print(f"{path}: {'OK' if report['ok'] else 'FAIL'} "
              f"({report['checked']} checked, {len(report['issues'])} issues)")
        for issue in report["issues"]:
            print(f"  [{issue['code']}] {issue.get('field')}: {issue['message']}")
    return 0 if all(r["ok"] for r in reports) else 1


if __name__ == "__main__":
    raise SystemExit(main())
