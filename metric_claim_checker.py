"""Metric citation coverage checker (pure Python, stdlib only).

Scan project blurbs for quantitative claims — percentages and latency
values — and verify each carries an explicit source tag nearby, e.g.
``42% faster [source: eval-run-2026-12]`` or ``p95 240ms (src: bench)``.
A claim counts as cited when a source tag starts within
``source_window`` characters after the claim (default 80). Bare
``source: name`` tags are also recognised.

Public API:
    find_source_tags(text)
    scan_text(text, *, source_window=80)
    check_blurb(text, *, source_window=80)
    check_blurbs(blurbs, *, source_window=80)
    render_markdown(report)
"""
import re

SCHEMA = "l3-portfolio/metric-claim-checker/v1"

_AIR_GAP_RE = re.compile(r"\bL2\b|GlassThorn|Probate", re.I)
_NUM = r"[+-]?\d+(?:\.\d+)?"
_PERCENT_RE = re.compile(rf"(?P<raw>{_NUM}\s*(?:%|percent\b))", re.I)
_LATENCY_MS_RE = re.compile(
    rf"(?P<raw>{_NUM}\s*(?:ms|msec|milliseconds?)\b)", re.I)
_LATENCY_S_RE = re.compile(
    rf"(?P<raw>{_NUM}\s*(?:s|sec|seconds?)\b)", re.I)
_CONTEXT_RE = re.compile(r"latency|p50|p95|p99|response\s*time|throughput", re.I)
_SOURCE_RE = re.compile(
    r"\[\s*(?:source|src)\s*:\s*(?P<name>[^\]]+?)\s*\]"
    r"|\(\s*(?:source|src)\s*:\s*(?P<name2>[^)]+?)\s*\)"
    r"|\bsource\s*:\s*(?P<name3>[A-Za-z0-9][^\s,.;)]*)", re.I)


class MetricClaimError(ValueError):
    """Raised for non-string blurbs or air-gap terms in a blurb."""


def _validate_text(text):
    if not isinstance(text, str):
        raise MetricClaimError(f"blurb must be a string, got {text!r}")
    if _AIR_GAP_RE.search(text):
        raise MetricClaimError("blurb breaks the L3 air-gap (L2/GlassThorn/Probate)")
    return text


def find_source_tags(text):
    """Return ``[{name, start, end}]`` for every explicit source tag."""
    _validate_text(text)
    tags = []
    for match in _SOURCE_RE.finditer(text):
        name = next(g for g in match.groups() if g is not None).strip()
        if name:
            tags.append({"name": name, "start": match.start(), "end": match.end()})
    return tags


def _parse_number(raw):
    return float(re.match(r"[+-]?\d+(?:\.\d+)?", raw).group(0))


def _unit_ms(raw):
    """Normalise a latency raw match to (unit, value_ms)."""
    unit = re.search(r"(ms|msec|milliseconds?|s|sec|seconds?)\b", raw, re.I).group(1).lower()
    value = _parse_number(raw)
    if unit in ("s", "sec", "seconds", "second"):
        return "s", value * 1000.0
    return "ms", value


def scan_text(text, *, source_window=80):
    """Find percentage and latency claims with citation status."""
    _validate_text(text)
    if isinstance(source_window, bool) or not isinstance(source_window, int) or source_window < 0:
        raise MetricClaimError("source_window must be a non-negative int")
    sources = find_source_tags(text)
    found = []
    for match in _PERCENT_RE.finditer(text):
        found.append({"kind": "percent", "raw": match.group("raw").strip(),
                      "value": _parse_number(match.group("raw")),
                      "unit": "%", "value_ms": None,
                      "start": match.start(), "end": match.end()})
    for pattern, require_context in ((_LATENCY_MS_RE, False), (_LATENCY_S_RE, True)):
        for match in pattern.finditer(text):
            if require_context and not _CONTEXT_RE.search(text[max(0, match.start() - 40):match.start()]):
                continue
            unit, value_ms = _unit_ms(match.group("raw"))
            found.append({"kind": "latency", "raw": match.group("raw").strip(),
                          "value": _parse_number(match.group("raw")),
                          "unit": unit, "value_ms": value_ms,
                          "start": match.start(), "end": match.end()})
    found.sort(key=lambda c: c["start"])
    for claim in found:
        nearby = [s for s in sources if claim["end"] <= s["start"] <= claim["end"] + source_window]
        claim["cited"] = bool(nearby)
        claim["source"] = nearby[0]["name"] if nearby else None
    return found


def check_blurb(text, *, source_window=80):
    """Coverage report for one blurb; ``ok`` when every claim is cited."""
    claims = scan_text(text, source_window=source_window)
    cited = sum(1 for c in claims if c["cited"])
    return {
        "schema": SCHEMA, "total": len(claims), "cited": cited,
        "missing": [c for c in claims if not c["cited"]],
        "claims": claims,
        "coverage_pct": None if not claims else round(100.0 * cited / len(claims), 2),
        "ok": cited == len(claims),
    }


def check_blurbs(blurbs, *, source_window=80):
    """Check ``[{id, blurb}]`` (``text`` accepted as alias) records."""
    if not isinstance(blurbs, (list, tuple)):
        raise MetricClaimError("blurbs must be a list of dicts")
    items = []
    for idx, record in enumerate(blurbs):
        if not isinstance(record, dict):
            raise MetricClaimError(f"blurbs[{idx}] must be a dict")
        rid = record.get("id")
        if not isinstance(rid, str) or not rid.strip():
            raise MetricClaimError(f"blurbs[{idx}].id must be a non-empty string")
        text = record.get("blurb", record.get("text"))
        if not isinstance(text, str):
            raise MetricClaimError(f"blurbs[{idx}] needs a string 'blurb' (or 'text')")
        report = check_blurb(text, source_window=source_window)
        items.append({"id": rid, **report})
    total = sum(i["total"] for i in items)
    cited = sum(i["cited"] for i in items)
    return {"schema": SCHEMA, "items": items, "total": total, "cited": cited,
            "coverage_pct": None if not total else round(100.0 * cited / total, 2),
            "ok": all(i["ok"] for i in items)}


def render_markdown(report):
    """Markdown summary for a :func:`check_blurb` or :func:`check_blurbs` report."""
    if "items" in report:
        lines = ["| Blurb | Claims | Cited | Coverage % | OK |",
                 "|---|---:|---:|---:|---|"]
        for item in report["items"]:
            lines.append(f"| {item['id']} | {item['total']} | {item['cited']} "
                         f"| {item['coverage_pct']} | {'yes' if item['ok'] else 'no'} |")
        lines.append(f"| **Total** | {report['total']} | {report['cited']} "
                     f"| {report['coverage_pct']} | {'yes' if report['ok'] else 'no'} |")
        return "\n".join(lines) + "\n"
    lines = [f"Claims: {report['total']} | Cited: {report['cited']} "
             f"| Coverage: {report['coverage_pct']}% | OK: {report['ok']}"]
    for claim in report["missing"]:
        lines.append(f"- MISSING {claim['kind']}: `{claim['raw']}`")
    return "\n".join(lines) + "\n"
