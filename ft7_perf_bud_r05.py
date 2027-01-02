"""Per-route asset bundle budget gate (pure stdlib).

Checks HTML/CSS/JS/image byte sizes against per-kind ceilings and a
total ceiling, with optional per-route budget overrides. Distinct
from the many single-asset budget checks (poster, og image, svg
viewbox): this audits a whole route bundle in one pass and reports
overages as percentages. Budgets are bytes; defaults are ceilings
for a fast, self-contained showcase page.
"""
SCHEMA = "l3-portfolio/ft7-perf-bud-r05/v1"
DEFAULT_BUDGETS = {"html": 102_400, "css": 51_200, "js": 102_400,
                   "image": 307_200, "other": 102_400, "total": 512_000}
_EXT_KINDS = {".html": "html", ".htm": "html", ".css": "css",
              ".js": "js", ".mjs": "js", ".png": "image", ".jpg": "image",
              ".jpeg": "image", ".webp": "image", ".gif": "image",
              ".svg": "image", ".avif": "image", ".ico": "image"}


class PerfBudError(ValueError):
    """Raised for bad assets or budgets."""


def classify_kind(path, *, kind=None):
    """Resolve an asset kind from an explicit *kind* or the file extension."""
    if kind is not None:
        if kind not in DEFAULT_BUDGETS:
            raise PerfBudError(f"unknown kind {kind!r}")
        return kind
    if not isinstance(path, str) or not path:
        raise PerfBudError(f"asset needs a path or kind, got {path!r}")
    ext = "." + path.rsplit(".", 1)[-1].lower() if "." in path.rsplit("/", 1)[-1] else ""
    return _EXT_KINDS.get(ext, "other")


def _resolve_budgets(budgets, route):
    """Merge defaults, global budgets, then per-route overrides."""
    resolved = dict(DEFAULT_BUDGETS)
    if budgets is None:
        return resolved
    if not isinstance(budgets, dict):
        raise PerfBudError(f"budgets must be a dict, got {budgets!r}")
    for key, value in budgets.items():
        if key == "routes":
            continue
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise PerfBudError(f"budget {key!r} must be a non-negative int, got {value!r}")
        resolved[key] = value
    overrides = budgets.get("routes", {}).get(route, {}) if isinstance(budgets.get("routes"), dict) else {}
    if not isinstance(overrides, dict):
        raise PerfBudError(f"route budgets for {route!r} must be a dict")
    for key, value in overrides.items():
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise PerfBudError(f"route budget {key!r} must be a non-negative int, got {value!r}")
        resolved[key] = value
    return resolved


def check_assets(route, assets, *, budgets=None):
    """Check one route's assets against ceilings.

    Returns ``{schema, route, ok, total_bytes, total_budget, assets,
    violations}``. Each asset entry: ``{path, bytes, kind?}``.
    """
    if not isinstance(route, str) or not route.strip():
        raise PerfBudError(f"route must be a non-empty str, got {route!r}")
    if not isinstance(assets, (list, tuple)) or not assets:
        raise PerfBudError("assets must be a non-empty list")
    resolved = _resolve_budgets(budgets, route.strip())
    checked, violations = [], []
    total = 0
    for asset in assets:
        if not isinstance(asset, dict):
            raise PerfBudError(f"asset must be a dict, got {asset!r}")
        size = asset.get("bytes")
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            raise PerfBudError(f"asset bytes must be a non-negative int, got {size!r}")
        kind = classify_kind(asset.get("path"), kind=asset.get("kind"))
        ceiling = resolved.get(kind, resolved["other"])
        total += size
        entry = {"path": asset.get("path"), "kind": kind, "bytes": size,
                 "budget": ceiling, "over": size > ceiling}
        checked.append(entry)
        if entry["over"]:
            violations.append({**entry, "over_by": size - ceiling,
                               "pct_over": round((size - ceiling) / ceiling * 100, 1)
                               if ceiling else None})
    if total > resolved["total"]:
        violations.append({"path": None, "kind": "total", "bytes": total,
                           "budget": resolved["total"], "over": True,
                           "over_by": total - resolved["total"],
                           "pct_over": round((total - resolved["total"])
                                             / resolved["total"] * 100, 1)
                           if resolved["total"] else None})
    return {"schema": SCHEMA, "route": route.strip(), "ok": not violations,
            "total_bytes": total, "total_budget": resolved["total"],
            "assets": checked, "violations": violations}


def check_bundle(routes, *, budgets=None):
    """Check ``{route: assets}``; returns ``{schema, ok, routes: {route: report}}``."""
    if not isinstance(routes, dict) or not routes:
        raise PerfBudError("routes must be a non-empty dict")
    reports = {route: check_assets(route, assets, budgets=budgets)
               for route, assets in routes.items()}
    return {"schema": SCHEMA, "ok": all(r["ok"] for r in reports.values()),
            "routes": reports}


def render_markdown(report):
    """Render a check_assets report as Markdown."""
    lines = [f"# Bundle budget — {report['route']}: "
             f"{'PASS' if report['ok'] else 'FAIL'} "
             f"({report['total_bytes']} / {report['total_budget']} bytes)", ""]
    for violation in report["violations"]:
        label = violation["path"] or "TOTAL"
        lines.append(f"- {label} ({violation['kind']}): {violation['bytes']} > "
                     f"{violation['budget']} (+{violation['over_by']})")
    if not report["violations"]:
        lines.append("- All assets within budget.")
    return "\n".join(lines) + "\n"
