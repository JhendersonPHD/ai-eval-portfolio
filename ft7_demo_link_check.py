"""Portfolio demo route validator (pure Python, stdlib only).

Verifies showcase entries point to a valid internal route (``/path``) or an
absolute HTTPS URL. Rejects http, protocol-relative, relative, placeholder,
and malformed routes. No I/O, no network fetch: route existence is checked
only against an optional caller-supplied ``known_routes`` set.

Distinct from ``demo_embed_policy`` (embed policy) and ``external_rel_lint``
(HTML ``rel`` attributes): this checks the demo route string itself.
Strict L2/L3 air-gap: no L2 terms, no raw LAN IPs.
"""
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/ft7-demo-link-check/v1"

_DEMO_KEYS = ("demo_route", "demo_url", "demo", "route", "url")
_PLACEHOLDERS = {"", "...", "todo", "tbd", "placeholder", "none", "null", "#", "-"}


class DemoRouteError(ValueError):
    """Raised for bad route / known_routes arguments."""


def _result(route, kind, errors, warnings=()):
    return {
        "schema": SCHEMA,
        "route": route,
        "kind": kind,
        "ok": not errors,
        "errors": list(errors),
        "warnings": list(warnings),
    }


def _check_internal(route, known_routes):
    errors = []
    if route.startswith("//"):
        errors.append("protocol-relative route: use internal /path or https://")
        return _result(route, "internal", errors)
    if "\\" in route:
        errors.append("backslash in route")
    if any(ch.isspace() or ord(ch) < 0x20 for ch in route):
        errors.append("whitespace or control character in route")
    path, _, _frag = route.partition("#")
    path, _, _query = path.partition("?")
    if path in ("", "/"):
        errors.append("root-only route is not a demo route")
    segments = [seg for seg in path.split("/") if seg != ""]
    if any(seg in (".", "..") for seg in segments):
        errors.append("dot segment in route")
    if "//" in path:
        errors.append("empty segment (//) in route")
    if not segments:
        errors.append("no path segments in route")
    if known_routes is not None and not errors and route not in known_routes:
        errors.append(f"unknown internal route: {route}")
    return _result(route, "internal", errors)


def _check_https(route):
    errors = []
    try:
        parts = urlsplit(route)
    except ValueError:
        return _result(route, "https", ["unparseable URL"])
    if parts.scheme != "https":
        errors.append(f"scheme must be https, got {parts.scheme!r}")
    if not parts.hostname:
        errors.append("missing host")
    if parts.username or parts.password:
        errors.append("userinfo in URL")
    if any(ch.isspace() for ch in route):
        errors.append("whitespace in URL")
    try:
        port = parts.port
    except ValueError:
        errors.append("invalid port")
    else:
        if port is not None and not 1 <= port <= 65535:
            errors.append(f"port out of range: {port}")
    if parts.hostname and parts.hostname.lower() in ("localhost",):
        errors.append("localhost demo URL is not a public route")
    return _result(route, "https", errors)


def validate_demo_route(route, *, known_routes=None):
    """Validate one demo route string. Returns a result dict."""
    if known_routes is not None:
        if not isinstance(known_routes, (set, frozenset, list, tuple)):
            raise DemoRouteError("known_routes must be a set/list/tuple of strings")
        if any(not isinstance(r, str) for r in known_routes):
            raise DemoRouteError("known_routes entries must be strings")
    if not isinstance(route, str) or not route.strip():
        return _result(route, "invalid", ["route must be a non-empty string"])
    if route.strip() != route:
        return _result(route, "invalid", ["leading/trailing whitespace in route"])
    if route.lower() in _PLACEHOLDERS:
        return _result(route, "invalid", [f"placeholder route: {route!r}"])
    if route.startswith("/"):
        return _check_internal(route, known_routes)
    if "://" in route or route.startswith("www."):
        return _check_https(route)
    return _result(route, "invalid", ["relative route: use /path or https://"])


def is_valid_demo_route(route, *, known_routes=None):
    """True iff ``validate_demo_route`` reports ok."""
    return validate_demo_route(route, known_routes=known_routes)["ok"]


def _entry_route(entry):
    for key in _DEMO_KEYS:
        if key in entry and entry[key] is not None:
            return key, entry[key]
    return None, None


def validate_showcase_entries(entries, *, known_routes=None):
    """Validate a batch of showcase entry mappings, preserving order."""
    if not isinstance(entries, (list, tuple)):
        raise DemoRouteError("entries must be a list of mappings")
    out = []
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            out.append({"index": index, "id": None, "ok": False,
                        "errors": ["entry must be a mapping"], "warnings": []})
            continue
        key, route = _entry_route(entry)
        if key is None:
            result = _result(None, "invalid", ["missing demo route field"])
        else:
            result = validate_demo_route(route, known_routes=known_routes)
            result = {**result, "field": key}
        out.append({"index": index, "id": entry.get("id") or entry.get("slug"),
                    "ok": result["ok"], "kind": result["kind"],
                    "route": result.get("route"), "field": result.get("field"),
                    "errors": result["errors"], "warnings": result["warnings"]})
    return out


def render_markdown(results):
    """Render batch results as a Markdown report."""
    lines = [f"# Demo route check ({SCHEMA})", ""]
    for r in results:
        status = "OK" if r["ok"] else "FAIL"
        lines.append(f"- [{status}] {r.get('id') or r['index']}: "
                     f"{r.get('route')!r} ({r.get('kind', 'invalid')})")
        for err in r["errors"]:
            lines.append(f"  - {err}")
    lines.append("")
    return "\n".join(lines)
