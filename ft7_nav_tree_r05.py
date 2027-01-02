"""Demo breadcrumb builder + orphan route detection (pure stdlib).

Generates normalized breadcrumb trails for showcase demo routes from
an index of ``{"route", "name", "parent"}`` entries (parent optional;
path-prefix parents are derived when absent) and flags orphan routes
whose parent is missing from the index. Distinct from
``ft7_breadcrumb_ld`` (validates existing BreadcrumbList JSON-LD) and
``breadcrumb_builder`` (path strings -> JSON-LD only): this resolves
names/parents from an index and audits the whole tree.

Routes are normalized: leading ``/``, duplicate slashes collapsed,
trailing slash stripped (except root), query/fragment dropped.
Strict L2/L3 air-gap on names.
"""
import html
import json
import re
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/ft7-nav-tree-r05/v1"
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|Probate|ZWork", re.I)


class NavTreeError(ValueError):
    """Raised for bad routes, index shapes, or parent cycles."""


def normalize_route(route):
    """Normalize a route to a clean path, or raise ``NavTreeError``."""
    if not isinstance(route, str) or not route.strip():
        raise NavTreeError(f"route must be a non-empty str, got {route!r}")
    path = re.split(r"[?#]", route.strip(), maxsplit=1)[0] or "/"
    if not path.startswith("/"):
        path = "/" + path
    path = re.sub(r"/+", "/", path)
    if len(path) > 1:
        path = path.rstrip("/")
    return path or "/"


def humanize_segment(segment):
    """Turn a route segment into a display name (``eval-latency`` -> ``Eval Latency``)."""
    words = re.split(r"[-_]+", segment)
    return " ".join(word.capitalize() for word in words if word)


def _normalize_index(index):
    """Return ``{route: entry}`` with normalized routes; raise on duplicates."""
    if not isinstance(index, (list, tuple)) or not index:
        raise NavTreeError("index must be a non-empty list")
    entries = {}
    for item in index:
        if isinstance(item, str):
            entry = {"route": normalize_route(item)}
        elif isinstance(item, dict):
            if "route" not in item:
                raise NavTreeError(f"index entry missing 'route': {item!r}")
            entry = dict(item)
            entry["route"] = normalize_route(item["route"])
            if entry.get("parent") is not None:
                entry["parent"] = normalize_route(entry["parent"])
        else:
            raise NavTreeError(f"index entry must be a str or dict, got {item!r}")
        if entry["route"] in entries:
            raise NavTreeError(f"duplicate route in index: {entry['route']}")
        entries[entry["route"]] = entry
    return entries


def _parent_route(entry, entries):
    """Explicit parent, else the path-prefix parent, else ``None`` (root-level)."""
    if entry.get("parent") is not None:
        return entry["parent"]
    route = entry["route"]
    if route == "/":
        return None
    parent = route.rsplit("/", 1)[0] or "/"
    return parent if parent in entries or parent == "/" else parent


def _display_name(entry):
    name = entry.get("name")
    if isinstance(name, str) and name.strip():
        return name.strip()
    segment = entry["route"].rsplit("/", 1)[-1]
    return humanize_segment(segment) if segment else "Home"


def build_trail(route, index=None, *, root_name="Home", root_route="/"):
    """Build a normalized breadcrumb trail for *route*.

    Returns ``[{name, route, position, is_current}]`` starting at the
    root. With an index, names/parents come from entries (explicit
    ``parent`` wins, else path-prefix parent); a target missing from
    the index raises. Without an index, parents are path prefixes
    humanized. Cycles raise ``NavTreeError``.
    """
    target = normalize_route(route)
    if target == normalize_route(root_route):
        return [{"name": root_name, "route": normalize_route(root_route),
                 "position": 1, "is_current": True}]
    entries = _normalize_index(index) if index is not None else None
    if entries is not None and target not in entries:
        raise NavTreeError(f"route not in index: {target}")
    chain = []
    seen = set()
    current = target
    while current != normalize_route(root_route) and current is not None:
        if current in seen:
            raise NavTreeError(f"parent cycle at {current}")
        seen.add(current)
        if entries is not None and current in entries:
            entry = entries[current]
            chain.append({"name": _display_name(entry), "route": current})
            current = _parent_route(entry, entries)
        else:
            chain.append({"name": humanize_segment(
                current.rsplit("/", 1)[-1]), "route": current})
            current = current.rsplit("/", 1)[0] or "/"
    chain.reverse()
    trail = [{"name": root_name, "route": normalize_route(root_route),
              "position": 1, "is_current": False}]
    for position, item in enumerate(chain, start=2):
        trail.append({**item, "position": position,
                      "is_current": position == len(chain) + 1})
    return trail


def find_orphans(index, *, root_route="/"):
    """Return entries whose parent route is absent from the index.

    Each orphan: ``{route, name, missing_parent}``. Root-level
    entries (parent ``/``) are never orphans. Entries with a parent
    cycle are reported by ``check_index``, not here.
    """
    entries = _normalize_index(index)
    root = normalize_route(root_route)
    orphans = []
    for route, entry in entries.items():
        if route == root:
            continue
        parent = _parent_route(entry, entries)
        if parent is not None and parent != root and parent not in entries:
            orphans.append({"route": route, "name": _display_name(entry),
                            "missing_parent": parent})
    return orphans


def check_index(index, *, root_route="/"):
    """Audit an index: duplicates, orphans, cycles, air-gap names.

    Returns ``{schema, ok, total, duplicates, orphans, issues}``.
    Duplicate routes are counted (``_normalize_index`` raises on the
    first repeat, so duplicates are pre-counted here).
    """
    if not isinstance(index, (list, tuple)) or not index:
        raise NavTreeError("index must be a non-empty list")
    routes = []
    for item in index:
        raw = item.get("route") if isinstance(item, dict) else item
        try:
            routes.append(normalize_route(raw))
        except NavTreeError:
            routes.append(None)
    duplicates = sorted({r for r in routes if r and routes.count(r) > 1})
    entries = _normalize_index(index) if not duplicates else None
    issues = [{"code": "duplicate_route", "route": route,
               "message": f"route appears {routes.count(route)} times"}
              for route in duplicates]
    orphans = []
    if entries is not None:
        orphans = find_orphans(index, root_route=root_route)
        issues.extend({"code": "missing_parent", "route": o["route"],
                       "message": f"parent {o['missing_parent']} not in index"}
                      for o in orphans)
        for route in entries:
            try:
                build_trail(route, index, root_route=root_route)
            except NavTreeError as exc:
                if "cycle" in str(exc):
                    issues.append({"code": "cycle", "route": route,
                                   "message": str(exc)})
        for route, entry in entries.items():
            name = _display_name(entry)
            if _AIRGAP_RE.search(name):
                issues.append({"code": "air_gap", "route": route,
                               "message": f"name {name!r} breaks the L2/L3 air-gap"})
    return {"schema": SCHEMA, "ok": not issues, "total": len(index),
            "duplicates": duplicates, "orphans": orphans, "issues": issues}


def build_trails(index, *, root_route="/"):
    """Build trails for every index entry; skip orphans/cycles (see ``check_index``)."""
    entries = _normalize_index(index)
    trails = {}
    for route in entries:
        try:
            trails[route] = build_trail(route, index, root_route=root_route)
        except NavTreeError:
            continue
    return trails


def render_nav_html(trail):
    """Render a trail as an accessible ``<nav>`` breadcrumb (escaped)."""
    if not isinstance(trail, list) or not trail:
        raise NavTreeError("trail must be a non-empty list")
    items = []
    for item in trail:
        name = html.escape(str(item["name"]))
        if item.get("is_current"):
            items.append(f'<li aria-current="page"><span>{name}</span></li>')
        else:
            items.append(f'<li><a href="{html.escape(str(item["route"]), quote=True)}">{name}</a></li>')
    return ('<nav aria-label="Breadcrumb"><ol class="breadcrumb">'
            + "".join(items) + "</ol></nav>")


def to_json_ld(trail):
    """Convert a trail to a schema.org BreadcrumbList dict."""
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": item["position"],
             "name": item["name"], **({"item": item["route"]}
                                      if not item.get("is_current") else {})}
            for item in trail
        ],
    }


def render_markdown(report):
    """Render a check_index report as Markdown."""
    lines = [f"# Demo nav tree — {report.get('total', 0)} routes, "
             f"{'PASS' if report.get('ok') else 'FAIL'}", ""]
    for issue in report.get("issues", []):
        lines.append(f"- {issue['code']}: {issue['message']}")
    if not report.get("issues"):
        lines.append("- No issues.")
    return "\n".join(lines) + "\n"
