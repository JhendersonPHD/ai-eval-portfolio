"""Poster aspect-ratio audit (pure Python, stdlib only).

Checks showcase thumbnail dimensions against a target card ratio and
reports how much area a center-crop to that ratio would discard, so a
poster that technically matches after cropping is not silently losing
half its frame. No CLI wrapper.

Targets (by name): ``og`` 1200x630, ``card`` 16:9, ``square`` 1:1,
``portrait``/``story`` 9:16. An explicit ``aspect`` (float or "16:9"
string) overrides the named target. Public API: ``audit_dimensions``,
``audit_entry``, ``audit_manifest``, ``read_image_dims``, ``audit_file``.
"""
import re
import struct
from pathlib import Path

SCHEMA = "l3-portfolio/poster-aspect-audit/v1"
TARGETS = {"og": 1200 / 630, "card": 16 / 9, "square": 1.0,
           "portrait": 9 / 16, "story": 9 / 16}
_WRAPPER_KEYS = ("posters", "entries", "assets", "images")
_DIMS_RE = re.compile(r"^\s*(\d+)\s*x\s*(\d+)\s*$", re.I)


def _issue(code, message, *, name=None, severity="error"):
    return {"code": code, "message": message, "name": name, "severity": severity}


def _parse_aspect(value):
    """Parse a float, '16:9' string, or (w, h) pair into a ratio."""
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
        return float(value)
    if isinstance(value, str) and ":" in value:
        w, h = value.split(":", 1)
        if w.strip().isdigit() and h.strip().isdigit() and int(h) > 0:
            return int(w) / int(h)
    if isinstance(value, (list, tuple)) and len(value) == 2:
        w, h = value
        if isinstance(w, (int, float)) and isinstance(h, (int, float)) and h > 0:
            return w / h
    raise ValueError(f"invalid aspect: {value!r}")


def _resolve_target(entry, *, target=None, aspect=None):
    """Return (target_name, target_ratio) or raise ValueError."""
    if aspect is not None:
        return "custom", _parse_aspect(aspect)
    name = target or (entry.get("target") or entry.get("target_ratio")
                      if isinstance(entry, dict) else None)
    if name:
        key = str(name).strip().lower()
        if key in TARGETS:
            return key, TARGETS[key]
        return "custom", _parse_aspect(name)  # e.g. "16:9" as target
    if isinstance(entry, dict):
        for key in ("aspect", "target_aspect"):
            if entry.get(key) is not None:
                return "custom", _parse_aspect(entry[key])
    raise ValueError("no target: pass target= or set entry target/aspect")


def _positive_int(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value > 0:
        return value
    if isinstance(value, str) and value.strip().isdigit() and int(value) > 0:
        return int(value)
    return None


def _dims_from_entry(entry):
    """Extract (width, height) from aliases or a 'WxH' string."""
    for key in ("dimensions", "size"):
        if isinstance(entry, dict) and isinstance(entry.get(key), str):
            m = _DIMS_RE.match(entry[key])
            if m:
                return int(m.group(1)), int(m.group(2))
    width = _positive_int(entry.get("width")) if isinstance(entry, dict) else None
    height = _positive_int(entry.get("height")) if isinstance(entry, dict) else None
    if width is None and isinstance(entry, dict):
        width = _positive_int(entry.get("w"))
    if height is None and isinstance(entry, dict):
        height = _positive_int(entry.get("h"))
    return width, height


def audit_dimensions(width, height, *, target=None, aspect=None,
                     tolerance=0.01, max_crop=0.10):
    """Audit one dimension pair against a target ratio.

    Returns a result dict with ratio, relative deviation, and the area
    fraction a center-crop to the target would discard. ``ok`` requires
    deviation <= tolerance and crop_fraction <= max_crop.
    """
    if not isinstance(width, int) or isinstance(width, bool) or width <= 0:
        raise ValueError(f"width must be a positive integer, got {width!r}")
    if not isinstance(height, int) or isinstance(height, bool) or height <= 0:
        raise ValueError(f"height must be a positive integer, got {height!r}")
    name, target_ratio = _resolve_target({}, target=target, aspect=aspect)
    ratio = width / height
    deviation = abs(ratio - target_ratio) / target_ratio
    if ratio > target_ratio:  # source too wide: crop width
        crop_fraction = 1 - target_ratio / ratio
    elif ratio < target_ratio:  # source too tall: crop height
        crop_fraction = 1 - ratio / target_ratio
    else:
        crop_fraction = 0.0
    return {"width": width, "height": height, "target": name,
            "target_ratio": target_ratio, "ratio": ratio,
            "deviation": deviation, "crop_fraction": crop_fraction,
            "ok": deviation <= tolerance and crop_fraction <= max_crop}


def audit_entry(entry, *, tolerance=0.01, max_crop=0.10):
    """Audit one manifest entry dict; returns (result, issues)."""
    if not isinstance(entry, dict):
        return None, [_issue("not_object", "poster entry must be an object")]
    name = entry.get("name") or entry.get("id") or entry.get("src") or entry.get("path")
    width, height = _dims_from_entry(entry)
    if width is None or height is None:
        return None, [_issue("missing_dims", "poster needs width and height "
                                             "(or dimensions 'WxH')", name=name)]
    try:
        target_name, _ = _resolve_target(entry)
    except ValueError as exc:
        return None, [_issue("unknown_target", str(exc), name=name)]
    result = audit_dimensions(width, height, target=target_name,
                              tolerance=tolerance, max_crop=max_crop)
    result["name"] = name
    issues = []
    if result["deviation"] > tolerance:
        issues.append(_issue("ratio_mismatch",
                             f"ratio {result['ratio']:.4f} deviates "
                             f"{result['deviation']:.1%} from target "
                             f"{target_name} ({result['target_ratio']:.4f})",
                             name=name))
    if result["crop_fraction"] > max_crop:
        issues.append(_issue("excessive_crop",
                             f"center-crop to {target_name} discards "
                             f"{result['crop_fraction']:.1%} of the frame",
                             name=name))
    return result, issues


def audit_manifest(data, *, tolerance=0.01, max_crop=0.10):
    """Audit a list or wrapper dict of poster entries."""
    if isinstance(data, dict):
        for key in _WRAPPER_KEYS:
            if key in data:
                if not isinstance(data[key], list):
                    raise ValueError(f"wrapper {key!r} must be a list")
                entries = data[key]
                break
        else:
            entries = [data]
    elif isinstance(data, list):
        entries = data
    else:
        raise ValueError("manifest must be a list or wrapper dict")
    results, issues = [], []
    for entry in entries:
        result, entry_issues = audit_entry(entry, tolerance=tolerance,
                                           max_crop=max_crop)
        if result is not None:
            results.append(result)
        issues.extend(entry_issues)
    return {"schema": SCHEMA, "ok": not issues, "checked": len(entries),
            "results": results, "issues": issues}


def read_image_dims(path):
    """Read (width, height) from a PNG, JPEG, or GIF file header."""
    data = Path(path).read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        return struct.unpack(">II", data[16:24])
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return struct.unpack("<HH", data[6:10])
    if data[:2] == b"\xff\xd8":  # JPEG: scan markers for a SOF segment
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                          0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                height, width = struct.unpack(">HH", data[i + 5:i + 9])
                return width, height
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
            else:
                i += 2 + struct.unpack(">H", data[i + 2:i + 4])[0]
        raise ValueError("no JPEG SOF marker found")
    raise ValueError("unsupported image format (PNG, JPEG, GIF only)")


def audit_file(path, *, target="og", tolerance=0.01, max_crop=0.10):
    """Audit a real image file's header dims against a target."""
    width, height = read_image_dims(path)
    result = audit_dimensions(width, height, target=target,
                              tolerance=tolerance, max_crop=max_crop)
    result["file"] = str(path)
    return result
