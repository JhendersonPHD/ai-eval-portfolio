#!/usr/bin/env python3
"""UI element click-target overlap detector CLI (JSON -> MD).

Prefix ctod:. Schema l3-portfolio/cua-click-target-overlap-detector/v1.

Reads a synthetic accessibility-tree JSON (viewport + flat node list with
bboxes) and reports, in Markdown:

  * OVERLAPPING interactive bounding boxes (pairwise intersection law), and
  * UNDERSIZED hit targets (WCAG 2.5.8 minimum-size law with an inline
    exemption).

Laws (grounded 2026-12-22 via search_hub: WCAG 2.5.8 Target Size (Minimum)
24x24 CSS px with Spacing/Equivalent/Inline/User-agent/Essential exceptions
- callingallminds.com/resources/wcag/2.5.8-target-size-minimum,
accessibility.build/wcag/2-5-8; WCAG 2.5.5 Enhanced 44x44; lane
target_size_rules.py AA_MIN/AAA_MIN; openai-cua-sample-app#69 pixels-vs-a11y
tree for CUA grounding):
  * INTERACTIVE roles are a fixed frozenset (see INTERACTIVE_ROLES); every
    other role is excluded from both detectors.
  * OVERLAP law: intersection area > 0 only. Edge-touching boxes (zero-area
    intersection) are NOT an overlap pair.
  * Pair canonicalisation: (id_a, id_b) = lexicographic sort; overlap_px,
    iou and coverage are symmetric, so node order is irrelevant.
    iou = inter / (areaA + areaB - inter); coverage = inter / min(areaA,
    areaB); both round 3. contained = one bbox fully contains the other.
  * Overlap table order: overlap_px desc, then iou desc, then (id_a, id_b)
    asc. Undersized table order: id asc.
  * UNDERSIZE law: interactive, non-inline node with min(w, h) < min_size
    (default 24 = WCAG 2.5.8 AA; --min-size 44 = 2.5.5 AAA). == min_size
    passes. Nodes with "inline": true are exempt and counted in the census
    as inline_exempt (WCAG inline exception).
  * VERDICT law: PASS iff overlapping_pairs == 0 AND undersized == 0.
  * Determinism: no timestamps; input node order is irrelevant.
rc: 0 PASS / 3 FAIL / 4 --fail-on-verdict on FAIL / 2 parse-or-io error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys

PREFIX = "ctod:"
SCHEMA = "l3-portfolio/cua-click-target-overlap-detector/v1"
DEFAULT_TITLE = "CUA click-target overlap detector"
DEFAULT_MIN_SIZE = 24

INTERACTIVE_ROLES = frozenset({
    "button", "link", "checkbox", "radio", "tab", "menuitem",
    "menuitemcheckbox", "menuitemradio", "switch", "textbox", "searchbox",
    "combobox", "slider", "spinbutton",
})


class CtodError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _parse(payload):
    """Strict parse -> (viewport, nodes). Raises CtodError on first fault."""
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except ValueError:
            raise CtodError("bad_json")
    if not isinstance(payload, dict):
        raise CtodError("bad_record")
    vp = payload.get("viewport")
    if (not isinstance(vp, dict) or not _is_int(vp.get("width"))
            or not _is_int(vp.get("height"))
            or vp["width"] < 1 or vp["height"] < 1):
        raise CtodError("bad_viewport")
    nodes_raw = payload.get("nodes")
    if not isinstance(nodes_raw, list):
        raise CtodError("bad_nodes")
    nodes = []
    seen = set()
    for rec in nodes_raw:
        if not isinstance(rec, dict):
            raise CtodError("bad_record")
        nid = rec.get("id")
        if not isinstance(nid, str) or not nid:
            raise CtodError("missing_id")
        if nid in seen:
            raise CtodError("duplicate_id")
        seen.add(nid)
        role = rec.get("role", "")
        if not isinstance(role, str):
            raise CtodError("bad_role")
        name = rec.get("name", "")
        if not isinstance(name, str):
            raise CtodError("bad_name")
        bbox = rec.get("bbox")
        if not isinstance(bbox, list) or len(bbox) != 4:
            raise CtodError("missing_bbox")
        if not all(_is_int(c) for c in bbox):
            raise CtodError("bad_bbox")
        x0, y0, x1, y1 = bbox
        if x0 >= x1 or y0 >= y1:
            raise CtodError("bad_bbox")
        inline = rec.get("inline", False)
        if not isinstance(inline, bool):
            raise CtodError("bad_inline")
        nodes.append({"id": nid, "role": role, "name": name,
                      "bbox": (x0, y0, x1, y1), "inline": inline,
                      "interactive": role in INTERACTIVE_ROLES})
    if not nodes:
        raise CtodError("empty_nodes")
    return vp, nodes


def _area(bbox):
    x0, y0, x1, y1 = bbox
    return (x1 - x0) * (y1 - y0)


def _inter(a, b):
    x0 = max(a[0], b[0])
    y0 = max(a[1], b[1])
    x1 = min(a[2], b[2])
    y1 = min(a[3], b[3])
    w = x1 - x0
    h = y1 - y0
    if w <= 0 or h <= 0:
        return 0
    return w * h


def _contains(a, b):
    return (a[0] <= b[0] and a[1] <= b[1]
            and a[2] >= b[2] and a[3] >= b[3])


def _overlaps(nodes):
    """Pairwise overlap rows for interactive nodes. Order law applies."""
    interactive = [n for n in nodes if n["interactive"]]
    rows = []
    for i in range(len(interactive)):
        for j in range(i + 1, len(interactive)):
            a, b = interactive[i], interactive[j]
            inter = _inter(a["bbox"], b["bbox"])
            if inter <= 0:
                continue
            area_a = _area(a["bbox"])
            area_b = _area(b["bbox"])
            union = area_a + area_b - inter
            id_a, id_b = sorted((a["id"], b["id"]))
            rec_a = a if a["id"] == id_a else b
            rec_b = b if b["id"] == id_a else a
            rows.append({
                "id_a": id_a, "role_a": rec_a["role"],
                "id_b": id_b, "role_b": rec_b["role"],
                "overlap_px": inter,
                "iou": round(inter / union, 3),
                "coverage": round(inter / min(area_a, area_b), 3),
                "contained": _contains(a["bbox"], b["bbox"])
                or _contains(b["bbox"], a["bbox"]),
            })
    rows.sort(key=lambda r: (-r["overlap_px"], -r["iou"],
                             r["id_a"], r["id_b"]))
    return rows


def _undersized(nodes, min_size):
    """Undersized hit-target rows for interactive non-inline nodes."""
    rows = []
    exempt = 0
    for n in nodes:
        if not n["interactive"]:
            continue
        if n["inline"]:
            exempt += 1
            continue
        x0, y0, x1, y1 = n["bbox"]
        w = x1 - x0
        h = y1 - y0
        small = min(w, h)
        if small < min_size:
            rows.append({"id": n["id"], "role": n["role"],
                         "name": n["name"], "w": w, "h": h,
                         "shortfall": min_size - small})
    rows.sort(key=lambda r: r["id"])
    return rows, exempt


def _md_esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;").replace("|", "&#124;"))


def _md(title, overlaps, unders, census, min_size, verdict):
    L = ["# %s" % _md_esc(title), ""]
    L.append("census: nodes %d \u00b7 interactive %d \u00b7 overlapping pairs"
             " %d \u00b7 undersized %d \u00b7 inline exempt %d \u00b7 verdict"
             " **%s** (min target %dpx)"
             % (census["nodes"], census["interactive"],
                census["overlapping_pairs"], census["undersized"],
                census["inline_exempt"], verdict, min_size))
    L += ["", "## Overlapping click targets", ""]
    if overlaps:
        L.append("| rank | id_a | role_a | id_b | role_b | overlap_px"
                 " | iou | coverage | contained |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for i, r in enumerate(overlaps, 1):
            L.append("| %d | %s | %s | %s | %s | %d | %.3f | %.3f | %s |"
                     % (i, _md_esc(r["id_a"]), _md_esc(r["role_a"]),
                        _md_esc(r["id_b"]), _md_esc(r["role_b"]),
                        r["overlap_px"], r["iou"], r["coverage"],
                        "yes" if r["contained"] else "no"))
    else:
        L.append("_none_")
    L += ["", "## Undersized hit targets", ""]
    if unders:
        L.append("| id | role | name | w\u00d7h | shortfall |")
        L.append("|---|---|---|---|---|")
        for r in unders:
            L.append("| %s | %s | %s | %d\u00d7%d | %d |"
                     % (_md_esc(r["id"]), _md_esc(r["role"]),
                        _md_esc(r["name"]), r["w"], r["h"],
                        r["shortfall"]))
    else:
        L.append("_none_")
    L += ["", "schema %s \u00b7 %d node rows" % (SCHEMA, census["nodes"])]
    return "\n".join(L) + "\n"


def run(payload, title=None, min_size=DEFAULT_MIN_SIZE):
    """Parse + detect; returns (envelope, markdown)."""
    title = title or DEFAULT_TITLE
    if not _is_int(min_size) or min_size < 1:
        raise CtodError("bad_min_size")
    _vp, nodes = _parse(payload)
    interactive = sum(1 for n in nodes if n["interactive"])
    overlaps = _overlaps(nodes)
    unders, exempt = _undersized(nodes, min_size)
    verdict = "PASS" if not overlaps and not unders else "FAIL"
    census = {
        "nodes": len(nodes),
        "interactive": interactive,
        "overlapping_pairs": len(overlaps),
        "undersized": len(unders),
        "inline_exempt": exempt,
    }
    md = _md(title, overlaps, unders, census, min_size, verdict)
    env = {
        "schema": SCHEMA,
        "title": title,
        "min_size": min_size,
        "census": census,
        "overlaps": overlaps,
        "undersized": unders,
        "verdict": verdict,
        "markdown_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
    }
    return env, md


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="cua_click_target_overlap_detector.py",
        description="Click-target overlap + undersize detector (JSON->MD).")
    ap.add_argument("input", help="accessibility-tree JSON")
    ap.add_argument("--out", help="also write the MD report to this path")
    ap.add_argument("--json", action="store_true",
                    help="emit the JSON envelope instead of MD")
    ap.add_argument("--title", help="override the report title")
    ap.add_argument("--min-size", type=int, default=DEFAULT_MIN_SIZE,
                    help="minimum hit-target side in px (24 AA, 44 AAA)")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 on FAIL instead of 3")
    a = ap.parse_args(argv)
    try:
        with open(a.input, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        print("%s: bad_input" % PREFIX, file=sys.stderr)
        return 2
    try:
        env, md = run(text, title=a.title, min_size=a.min_size)
    except CtodError as e:
        print("%s: %s" % (PREFIX, e.code), file=sys.stderr)
        return 2
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(md)
        print("%s: wrote %s (sha256 %s) verdict %s"
              % (PREFIX, a.out, env["markdown_sha256"][:12],
                 env["verdict"]), file=sys.stderr)
    if a.json:
        print(json.dumps(env, indent=2, sort_keys=True))
    else:
        sys.stdout.write(md)
    if a.fail_on_verdict and env["verdict"] == "FAIL":
        return 4
    return 0 if env["verdict"] == "PASS" else 3


if __name__ == "__main__":
    sys.exit(main())