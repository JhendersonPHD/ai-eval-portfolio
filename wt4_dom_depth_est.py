"""Widget-tree depth profiler (pure stdlib).

Computes accessibility/DOM subtree depths and correlates grounding
errors against depth: error rate per depth bucket plus a Pearson
correlation between depth and error value. Trees are nested dicts
``{"id": ..., "children": [...]}``; records are ``(node_id, error)``
pairs where error is bool or numeric. No CLI.

Public API: ``compute_depths``, ``subtree_sizes``, ``profile_depth``,
``depth_error_correlation``.
Report schema ``l3-portfolio/wt4-dom-depth-est/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-dom-depth-est/v1"


def _walk(root):
    """Yield (node_id, depth, node) iteratively; reject duplicate ids."""
    seen = set()
    stack = [(root, 0)]
    while stack:
        node, depth = stack.pop()
        if not isinstance(node, dict) or "id" not in node:
            raise ValueError("every tree node must be a dict with an 'id'")
        nid = str(node["id"])
        if nid in seen:
            raise ValueError(f"duplicate node id: {nid}")
        seen.add(nid)
        yield nid, depth, node
        children = node.get("children", [])
        if not isinstance(children, list):
            raise ValueError(f"children of {nid} must be a list")
        stack.extend((child, depth + 1) for child in reversed(children))


def compute_depths(root):
    """Return {node_id: depth} for the whole tree (root depth 0)."""
    return {nid: depth for nid, depth, _ in _walk(root)}


def subtree_sizes(root):
    """Return {node_id: subtree node count including itself}."""
    sizes = {}
    # Post-order via explicit stack of (node, visited) markers.
    stack = [(root, False)]
    while stack:
        node, visited = stack.pop()
        if not isinstance(node, dict) or "id" not in node:
            raise ValueError("every tree node must be a dict with an 'id'")
        nid = str(node["id"])
        if visited:
            sizes[nid] = 1 + sum(sizes[str(c["id"])] for c in node.get("children", []))
        else:
            stack.append((node, True))
            stack.extend((c, False) for c in node.get("children", []))
    return sizes


def _pearson(xs, ys):
    n = len(xs)
    if n < 2:
        return 0.0
    mx, my = sum(xs) / n, sum(ys) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    if vx == 0 or vy == 0:
        return 0.0
    return cov / math.sqrt(vx * vy)


def depth_error_correlation(records, depths):
    """Pearson r between node depth and error value (bool -> 0/1)."""
    xs, ys = [], []
    for node_id, error in records:
        nid = str(node_id)
        if nid not in depths:
            raise ValueError(f"unknown node id: {nid}")
        xs.append(depths[nid])
        ys.append(1.0 if error else float(error))
    return round(_pearson(xs, ys), 4)


def profile_depth(root, records=()):
    """Profile tree depth and (optionally) error rate per depth bucket."""
    depths = compute_depths(root)
    sizes = subtree_sizes(root)
    buckets = {}
    for nid, depth in depths.items():
        buckets.setdefault(depth, {"depth": depth, "nodes": 0,
                                   "records": 0, "errors": 0.0})["nodes"] += 1
    for node_id, error in records:
        nid = str(node_id)
        if nid not in depths:
            raise ValueError(f"unknown node id: {nid}")
        bucket = buckets[depths[nid]]
        bucket["records"] += 1
        bucket["errors"] += 1.0 if error else float(error)
    for bucket in buckets.values():
        bucket["error_rate"] = (round(bucket["errors"] / bucket["records"], 4)
                                if bucket["records"] else None)
    return {"schema": SCHEMA, "nodes": len(depths),
            "max_depth": max(depths.values(), default=0),
            "depth_buckets": [buckets[d] for d in sorted(buckets)],
            "correlation": depth_error_correlation(records, depths) if records else None,
            "largest_subtree": max(sizes.items(), key=lambda kv: kv[1], default=(None, 0))[0]}
