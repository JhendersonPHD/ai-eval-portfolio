"""Showcase pill/badge contrast checker (pure Python, stdlib only).

WCAG relative-luminance calculator for badge foreground/background
pairs: accepts ``#rgb`` / ``#rrggbb`` hex strings (or RGB tuples)
and verifies the pair meets the AA (or AAA) contrast ratio for
normal or large text. Distinct from the many RGB-tuple helpers in
this repo: this one is badge/pill-oriented, hex-first, and takes
badge dicts (``fg``/``bg``, ``text_color``/``background_color``,
``color``/``background``) directly.

Public API:
    parse_color(value) -> (r, g, b)
    relative_luminance(color) -> float
    contrast_ratio(fg, bg) -> float
    required_ratio(level="AA", *, large=False) -> float
    check_badge(fg, bg, *, level="AA", large=False, label=None) -> dict
    check_badges(badges, **kwargs) -> dict
    check_json_text(text, **kwargs) / check_file(path, **kwargs) -> dict
    render_markdown(report) -> str

Issue codes: ``low_contrast`` (ratio below the required threshold).
"""
import json
import re
from pathlib import PurePosixPath

SCHEMA = "l3-portfolio/ft7-badge-contrast-ok/v1"
_HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_THRESHOLDS = {("AA", False): 4.5, ("AA", True): 3.0,
               ("AAA", False): 7.0, ("AAA", True): 4.5}
_FG_KEYS = ("fg", "foreground", "text_color", "text", "color")
_BG_KEYS = ("bg", "background", "background_color", "bg_color")
_WRAPPERS = ("badges", "pills", "items")


class ContrastError(ValueError):
    """Raised for malformed colors, levels, or badge records."""


def parse_color(value):
    """Parse ``#rgb``/``#rrggbb`` hex or an RGB tuple into (r, g, b) ints."""
    if isinstance(value, str):
        if not _HEX_RE.match(value.strip()):
            raise ContrastError(f"color must be #rgb or #rrggbb hex, got {value!r}")
        digits = value.strip()[1:]
        if len(digits) == 3:
            digits = "".join(ch * 2 for ch in digits)
        return tuple(int(digits[i:i + 2], 16) for i in (0, 2, 4))
    if isinstance(value, (list, tuple)) and len(value) == 3:
        if not all(isinstance(c, int) and not isinstance(c, bool) and 0 <= c <= 255
                   for c in value):
            raise ContrastError(f"RGB tuple channels must be ints 0-255, got {value!r}")
        return tuple(value)
    raise ContrastError(f"color must be #rgb/#rrggbb or an RGB tuple, got {value!r}")


def _linearize(channel):
    c = channel / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(color):
    """WCAG relative luminance of a hex string or RGB tuple (0.0-1.0)."""
    r, g, b = parse_color(color)
    return 0.2126 * _linearize(r) + 0.7152 * _linearize(g) + 0.0722 * _linearize(b)


def contrast_ratio(fg, bg):
    """WCAG contrast ratio of two colors, always >= 1.0 (21.0 for black/white)."""
    l1, l2 = relative_luminance(fg), relative_luminance(bg)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def required_ratio(level="AA", *, large=False):
    """Minimum contrast ratio for a WCAG level and text size."""
    key = (str(level).upper(), bool(large))
    if key not in _THRESHOLDS:
        raise ContrastError(f"level must be AA or AAA, got {level!r}")
    return _THRESHOLDS[key]


def check_badge(fg, bg, *, level="AA", large=False, label=None):
    """Check one foreground/background badge pair against a WCAG level."""
    threshold = required_ratio(level, large=large)
    ratio = contrast_ratio(fg, bg)
    issues = []
    if ratio < threshold:
        issues.append({"code": "low_contrast",
                       "message": f"contrast {ratio:.2f}:1 below {level}"
                                  f"{' large' if large else ''} minimum {threshold}:1",
                       "severity": "error"})
    result = {"schema": SCHEMA, "ok": not issues, "ratio": round(ratio, 4),
              "required": threshold, "level": str(level).upper(),
              "large": bool(large), "fg": fg, "bg": bg, "issues": issues}
    if label is not None:
        result["label"] = label
    return result


def _badge_pair(badge):
    """Resolve (fg, bg, label) from a dict or a (fg, bg) pair."""
    if isinstance(badge, dict):
        fg = next((badge[k] for k in _FG_KEYS if badge.get(k) is not None), None)
        bg = next((badge[k] for k in _BG_KEYS if badge.get(k) is not None), None)
        if fg is None or bg is None:
            raise ContrastError(f"badge dict needs fg and bg fields: {badge!r}")
        return fg, bg, badge.get("label") or badge.get("name")
    if isinstance(badge, (list, tuple)) and len(badge) == 2:
        return badge[0], badge[1], None
    raise ContrastError(f"badge must be a dict or (fg, bg) pair, got {badge!r}")


def check_badges(badges, **kwargs):
    """Check a list of badge dicts/pairs; return a batch report."""
    if isinstance(badges, dict):
        badges = next((badges[k] for k in _WRAPPERS if isinstance(badges.get(k), list)), None)
    if not isinstance(badges, (list, tuple)):
        raise ContrastError("badges must be a list or a {badges|pills|items} wrapper")
    results = []
    for badge in badges:
        fg, bg, label = _badge_pair(badge)
        results.append(check_badge(fg, bg, label=label, **kwargs))
    return {"schema": SCHEMA, "checked": len(results),
            "ok": all(r["ok"] for r in results), "badges": results,
            "issues": [{"index": i, **issue} for i, r in enumerate(results)
                       for issue in r["issues"]]}


def check_json_text(text, **kwargs):
    """Check badge records in a JSON document (list or wrapper dict)."""
    if not isinstance(text, str):
        raise ContrastError(f"text must be a string, got {text!r}")
    try:
        parsed = json.loads(text)
    except ValueError as exc:
        raise ContrastError(f"invalid JSON: {exc}") from exc
    return check_badges(parsed, **kwargs)


def check_file(path, **kwargs):
    """Read a .json file and check its badge pairs."""
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except OSError as exc:
        raise ContrastError(f"cannot read {path!r}: {exc}") from exc
    if PurePosixPath(str(path)).suffix.lower() != ".json":
        raise ContrastError(f"unsupported badge file extension: {PurePosixPath(str(path)).suffix!r}")
    report = check_json_text(text, **kwargs)
    report["path"] = str(path)
    return report


def render_markdown(report):
    """Render a check_badges/check_file report as Markdown."""
    lines = [f"# Badge Contrast Audit ({report['schema']})", "",
             f"- badges checked: {report['checked']}  ok: "
             f"{sum(1 for b in report['badges'] if b['ok'])}  "
             f"bad: {sum(1 for b in report['badges'] if not b['ok'])}", ""]
    for badge in report["badges"]:
        label = badge.get("label") or f"{badge['fg']} on {badge['bg']}"
        status = "OK" if badge["ok"] else "BAD"
        lines.append(f"- [{status}] `{label}` — {badge['ratio']:.2f}:1 "
                     f"(need {badge['required']}:1 {badge['level']})")
    return "\n".join(lines) + "\n"
