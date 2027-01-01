"""Chart caption grounding check (pure Python, stdlib only).

Verifies rendered chart metadata carries the three facts a reader
needs to trust a chart: a ``unit`` (what the axis measures), a
``sample_n`` (how many observations), and a ``source`` filename
(where the numbers came from). Follows the site convention
``Source: results.json:1-4`` and ``n=8`` from the case studies.
When a free-text ``caption`` is present it is cross-checked against
the structured fields: a caption ``n=`` that disagrees with
``sample_n`` is an error, a missing source filename or unit token
in the caption is a warning. No I/O, no network, no
``tools/*_cli.py`` wrapper.

Chart dicts accept aliases: unit / axis_unit / y_unit;
sample_n / n / sample_size; source / source_file / source_path.
"""
import re
from pathlib import PurePosixPath

SCHEMA = "l3-portfolio/chart-caption/v1"
_UNIT_KEYS = ("unit", "axis_unit", "y_unit")
_N_KEYS = ("sample_n", "n", "sample_size")
_SOURCE_KEYS = ("source", "source_file", "source_path")
_N_RE = re.compile(r"\bn\s*=\s*(\d+)", re.I)
_SOURCE_RE = re.compile(r"source\s*:\s*([^\s,;]+)", re.I)
_UNIT_RE = re.compile(r"unit\s*:\s*([^\s,;.]+)", re.I)
_GENERIC_UNITS = {"unknown", "tbd", "n/a", "na", "none"}


def _first_present(mapping, keys):
    for key in keys:
        if mapping.get(key) is not None:
            return mapping[key]
    return None


def _issue(code, message, severity="error"):
    return {"code": code, "message": message, "severity": severity}


def _parse_n(value):
    """Return a positive int for int / digit-string values, else None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, str) and value.strip().isdigit():
        parsed = int(value.strip())
        return parsed if parsed > 0 else None
    return None


def _source_basename(value):
    if not isinstance(value, str) or not value.strip():
        return None
    basename = PurePosixPath(value.strip().replace("\\", "/")).name
    if not basename or "." not in basename:
        return None
    return basename


def extract_grounding(caption):
    """Best-effort ``{unit, sample_n, source}`` extraction from caption text."""
    if not isinstance(caption, str) or not caption.strip():
        return {"unit": None, "sample_n": None, "source": None}
    n_match, source_match, unit_match = (
        _N_RE.search(caption), _SOURCE_RE.search(caption),
        _UNIT_RE.search(caption))
    return {"unit": unit_match.group(1).strip() if unit_match else None,
            "sample_n": int(n_match.group(1)) if n_match else None,
            "source": (_source_basename(source_match.group(1))
                       if source_match else None)}


def check_caption(chart, *, require_unit=True, require_n=True,
                  require_source=True):
    """Check one chart dict; return ``{schema, ok, issues, normalized}``."""
    if not isinstance(chart, dict):
        raise ValueError(f"chart must be a dict: {chart!r}")
    unit = _first_present(chart, _UNIT_KEYS)
    raw_n = _first_present(chart, _N_KEYS)
    raw_source = _first_present(chart, _SOURCE_KEYS)
    caption = chart.get("caption")
    title = chart.get("title")
    issues = []

    if isinstance(title, str) and re.search(r"\bL2\b|GlassThorn", title, re.I):
        issues.append(_issue("air_gap", "title breaks the strict L3 air-gap"))
    if isinstance(caption, str) and re.search(r"\bL2\b|GlassThorn", caption, re.I):
        issues.append(_issue("air_gap", "caption breaks the strict L3 air-gap"))

    unit_norm = unit.strip() if isinstance(unit, str) else None
    if not unit_norm:
        if require_unit:
            issues.append(_issue("missing_unit", "chart has no unit"))
    elif unit_norm.lower() in _GENERIC_UNITS:
        issues.append(_issue("generic_unit", f"unit is not specific: {unit_norm}",
                             severity="warning"))

    sample_n = _parse_n(raw_n)
    if raw_n is not None and sample_n is None:
        issues.append(_issue("bad_n", f"sample_n must be a positive int: {raw_n!r}"))
    elif sample_n is None and require_n:
        issues.append(_issue("missing_n", "chart has no sample_n"))

    source = _source_basename(raw_source)
    if raw_source is not None and source is None:
        issues.append(_issue("bad_source", f"source must be a filename: {raw_source!r}"))
    elif source is None and require_source:
        issues.append(_issue("missing_source", "chart has no source filename"))

    if caption is not None and (not isinstance(caption, str) or not caption.strip()):
        issues.append(_issue("empty_caption", "caption is present but empty"))
    if isinstance(caption, str) and caption.strip():
        extracted = extract_grounding(caption)
        if extracted["sample_n"] is not None and sample_n is not None \
                and extracted["sample_n"] != sample_n:
            issues.append(_issue("n_mismatch",
                                 f"caption n={extracted['sample_n']} != sample_n={sample_n}"))
        if source and source not in caption:
            issues.append(_issue("source_not_in_caption",
                                 f"source {source} not named in caption",
                                 severity="warning"))
        if unit_norm and unit_norm.lower() not in caption.lower():
            issues.append(_issue("unit_not_in_caption",
                                 f"unit {unit_norm} not named in caption",
                                 severity="warning"))

    return {"schema": SCHEMA,
            "ok": not any(i["severity"] == "error" for i in issues),
            "issues": issues,
            "normalized": {"unit": unit_norm, "sample_n": sample_n,
                           "source": source,
                           "caption": caption.strip() if isinstance(caption, str)
                                      else None}}


def check_captions(charts, **kwargs):
    """Check a list (or ``{charts|items}`` wrapper); return a report."""
    if isinstance(charts, dict):
        charts = next((charts[k] for k in ("charts", "items")
                       if isinstance(charts.get(k), list)), None)
    if not isinstance(charts, (list, tuple)):
        raise ValueError("charts must be a list or a {charts|items} wrapper")
    results = [check_caption(chart, **kwargs) for chart in charts]
    return {"schema": SCHEMA, "checked": len(results),
            "ok": all(r["ok"] for r in results), "charts": results,
            "issues": [{"index": i, **issue} for i, r in enumerate(results)
                       for issue in r["issues"]]}


def build_caption(chart, *, include_title=True):
    """Render a canonical grounded caption from structured chart fields.

    Format: ``<title>. Unit: <unit>. (n=<sample_n>). Source: <source>.``
    Raises ValueError when none of unit / sample_n / source is present.
    """
    result = check_caption(chart, require_unit=False, require_n=False,
                           require_source=False)
    normalized = result["normalized"]
    parts = []
    if include_title and isinstance(chart.get("title"), str) and chart["title"].strip():
        parts.append(chart["title"].strip())
    if normalized["unit"]:
        parts.append(f"Unit: {normalized['unit']}")
    if normalized["sample_n"] is not None:
        parts.append(f"(n={normalized['sample_n']})")
    if normalized["source"]:
        parts.append(f"Source: {normalized['source']}")
    if not parts:
        raise ValueError("chart needs at least one of unit, sample_n, source")
    return ". ".join(parts) + "."
