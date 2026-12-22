#!/usr/bin/env python3
"""tool_error_recovery_flowchart.py — Wave 205 (wt4_cua_grounding_v2).

Tool-calling error-recovery flowchart CLI: a pure-Python stdlib tool that
renders synthetic retry / fallback / escalation paths (or an explicit
node+edge graph) into ONE accessible dark-theme inline-SVG diagram inside a
self-contained HTML snippet. ZERO external CDN: no <link>, no src=, no
@import, no http anywhere (the svg xmlns is removed; markers are inline
<defs>). Deterministic: no clock, no paths, no randomness outside the seeded
synthetic mode.

LAWS (pinned by test_tool_error_recovery_flowchart_pins.py):
  SCHEMA      l3-portfolio/tool-error-recovery-flowchart/v1
  MODES       explicit {nodes, edges} XOR synthetic {seed, n_paths};
              `mode_exclusive` when both; `empty_nodes` when explicit nodes
              missing/empty; `bad_nodes` when nodes is not a list;
              `synthetic_incomplete` when the synthetic block lacks seed or
              n_paths.
  NODE_KINDS  start | tool_call | error | retry | fallback | resolve |
              escalate (every node carries its kind as TEXT inside the box;
              color alone never carries meaning).
  EDGE_KINDS  success (solid #58a6ff) | retry (dashed 6 4 #d29922) |
              fallback (dotted 2 3 #d2a8ff) | fail (dash-dot 8 3 2 3
              #f85149) — dash patterns carry edge-kind identity.
  LAYOUT      BFS depth columns from start nodes (input order, stable);
              x = margin + depth*COL_W, y = margin + row*ROW_H within a
              depth column; unreached ORPHAN nodes land in the rightmost
              column and are listed in the envelope; forward edges anchor
              right-center -> left-center, BACK edges (depth[to] <
              depth[from]) anchor bottom-center -> bottom-center;
              n_back_edges > 0 sets has_cycle.
  TERMINALS   >= 1 resolve|escalate node required (`no_terminal`);
              >= 1 start node required (`no_start`).
  SYNTHETIC   random.Random(seed), n_paths in 1..8; shared start; per path
              tool_call -> error(class) -> [retry x k, k in 0..2, with a
              loop-back retry edge when k >= 1] -> [fallback when coin < .5]
              -> resolve (when k >= 1 or no fallback) else escalate.
              Deterministic ids: syn-start, p<i>-call, p<i>-err,
              p<i>-retry<j>, p<i>-fb, p<i>-end.
  A11Y        svg role=img + aria-labelledby -> unique tfc-t-0 title and
              tfc-d-0 desc (W198 triad law); the desc lists every node
              (id, kind, label), every edge (from -kind-> to, label), the
              terminal count, back-edge count and orphans, escaped
              EXACTLY ONCE.
  CENSUS      node_census covers ALL 7 kinds (0 when absent) and sums to
              n_nodes; edge_census covers ALL 4 kinds and sums to n_edges;
              n_terminals = resolve+escalate; n_paths = synthetic path
              count (0 in explicit mode); max_depth + orphan_nodes in env.
  THEME       dark #0d1117 + prefers-color-scheme light inversion +
              @media print (W201/W204 law family). Edge labels get a
              background halo (paint-order:stroke) for contrast. Node
              strokes are per-kind CSS classes so light inversion applies.
  CLI         prefix `tfc:` on every error line; --out writes preview.html
              atomically; --json prints the envelope on stdout; --snippet
              emits style+legend+figure only; --quiet suppresses the
              receipt ("wrote ..." on stderr). Receipts go to stderr.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import deque
from pathlib import Path

SCHEMA = "l3-portfolio/tool-error-recovery-flowchart/v1"

NODE_KINDS = ("start", "tool_call", "error", "retry", "fallback",
              "resolve", "escalate")
EDGE_KINDS = ("success", "retry", "fallback", "fail")

NODE_COLOR = {"start": "#3fb950", "tool_call": "#58a6ff", "error": "#f85149",
              "retry": "#d29922", "fallback": "#d2a8ff", "resolve": "#3fb950",
              "escalate": "#f78166"}
EDGE_STYLE = {"success": ("#58a6ff", ""), "retry": ("#d29922", "6 4"),
              "fallback": ("#d2a8ff", "2 3"), "fail": ("#f85149", "8 3 2 3")}

MARGIN = 24
COL_W = 210
ROW_H = 86
NODE_W = 150
NODE_H = 44

SYN_ERROR_CLASSES = ("rate_limit", "schema_violation", "timeout",
                     "permission_denied")


class Fail(Exception):
    def __init__(self, kind: str, detail: str = "") -> None:
        super().__init__(f"{kind}: {detail}" if detail else kind)
        self.kind = kind


# --------------------------------------------------------------------------
# load + validate
# --------------------------------------------------------------------------

def _synth(seed: int, n_paths: int) -> tuple[list[dict], list[dict]]:
    import random
    rng = random.Random(seed)
    nodes: list[dict] = [{"id": "syn-start", "kind": "start",
                          "label": "tool call"}]
    edges: list[dict] = []  # start fans out per path below
    for i in range(n_paths):
        p = f"p{i}"
        cls = rng.choice(SYN_ERROR_CLASSES)
        retries = rng.randint(0, 2)
        fb = rng.random() < 0.5
        call = f"{p}-call"
        err = f"{p}-err"
        nodes.append({"id": call, "kind": "tool_call", "label": f"call #{i}"})
        nodes.append({"id": err, "kind": "error", "label": cls})
        edges.append({"from": "syn-start", "to": call, "kind": "success",
                      "label": ""})
        edges.append({"from": call, "to": err, "kind": "fail", "label": ""})
        prev = err
        for j in range(retries):
            rid = f"{p}-retry{j}"
            nodes.append({"id": rid, "kind": "retry",
                          "label": f"retry {j + 1}"})
            edges.append({"from": prev, "to": rid, "kind": "retry",
                          "label": "wait"})
            prev = rid
        if retries >= 1:
            # loop-back edge so synthetic graphs exercise the back-edge law
            edges.append({"from": f"{p}-retry0", "to": err, "kind": "retry",
                          "label": "again"})
        if fb:
            fid = f"{p}-fb"
            nodes.append({"id": fid, "kind": "fallback",
                          "label": "alt tool"})
            edges.append({"from": prev, "to": fid, "kind": "fallback",
                          "label": ""})
            prev = fid
        term = "resolve" if (retries >= 1 or not fb) else "escalate"
        tid = f"{p}-end"
        nodes.append({"id": tid, "kind": term,
                      "label": "resolved" if term == "resolve"
                      else "escalated"})
        edges.append({"from": prev, "to": tid,
                      "kind": "success" if term == "resolve" else "fail",
                      "label": ""})
    return nodes, edges


def _int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _nodes_and_edges(doc: dict) -> tuple[str, list[dict], list[dict], int]:
    """Validate; return (mode, nodes, edges, n_paths)."""
    if not isinstance(doc, dict):
        raise Fail("not_object")
    if doc.get("schema") != SCHEMA:
        raise Fail("bad_schema", str(doc.get("schema")))
    syn = doc.get("synthetic")
    has_exp = "nodes" in doc or "edges" in doc
    if syn is not None and has_exp:
        raise Fail("mode_exclusive")
    n_paths = 0
    if syn is not None:
        if not isinstance(syn, dict):
            raise Fail("synthetic_incomplete", "not_object")
        seed = syn.get("seed")
        np_ = syn.get("n_paths")
        if seed is None or np_ is None:
            raise Fail("synthetic_incomplete")
        if not _int(seed):
            raise Fail("bad_seed", repr(seed))
        if not _int(np_) or not (1 <= np_ <= 8):
            raise Fail("bad_n_paths", repr(np_))
        nodes, edges = _synth(seed, np_)
        n_paths = np_
        mode = "synthetic"
    else:
        raw = doc.get("nodes")
        if raw is None:
            raise Fail("empty_nodes")
        if not isinstance(raw, list):
            raise Fail("bad_nodes")
        if not raw:
            raise Fail("empty_nodes")
        nodes = []
        seen_ids: set[str] = set()
        for i, nd in enumerate(raw):
            if not isinstance(nd, dict):
                raise Fail("bad_node", f"index {i}")
            nid = nd.get("id")
            if not isinstance(nid, str) or not nid.strip():
                raise Fail("bad_node_id", f"index {i}")
            nid = nid.strip()
            if nid in seen_ids:
                raise Fail("dup_node_id", nid)
            seen_ids.add(nid)
            kind = nd.get("kind")
            if kind not in NODE_KINDS:
                raise Fail("bad_node_kind", f"{nid}: {kind!r}")
            label = nd.get("label")
            if not isinstance(label, str) or not label.strip():
                raise Fail("bad_node_label", nid)
            nodes.append({"id": nid, "kind": kind, "label": label.strip()})
        raw_e = doc.get("edges")
        if raw_e is None:
            raw_e = []
        if not isinstance(raw_e, list):
            raise Fail("bad_edges")
        edges = []
        seen_edges: set[tuple] = set()
        for i, ed in enumerate(raw_e):
            if not isinstance(ed, dict):
                raise Fail("bad_edge", f"index {i}")
            f = ed.get("from")
            t = ed.get("to")
            if not isinstance(f, str) or not f.strip():
                raise Fail("bad_edge_from", f"index {i}")
            if not isinstance(t, str) or not t.strip():
                raise Fail("bad_edge_to", f"index {i}")
            kind = ed.get("kind")
            if kind not in EDGE_KINDS:
                raise Fail("bad_edge_kind", f"{f}->{t}: {kind!r}")
            lbl = ed.get("label")
            if lbl is not None and not isinstance(lbl, str):
                raise Fail("bad_edge_label", f"{f}->{t}")
            key = (f.strip(), t.strip(), kind)
            if key in seen_edges:
                raise Fail("dup_edge", "->".join(key[:2]) + f" ({kind})")
            seen_edges.add(key)
            edges.append({"from": f.strip(), "to": t.strip(), "kind": kind,
                          "label": lbl.strip() if isinstance(lbl, str) else ""})
        for e in edges:
            if e["from"] not in seen_ids or e["to"] not in seen_ids:
                raise Fail("dangling_edge", f"{e['from']}->{e['to']}")
        mode = "explicit"
    starts = sum(1 for n in nodes if n["kind"] == "start")
    if starts < 1:
        raise Fail("no_start")
    terms = sum(1 for n in nodes if n["kind"] in ("resolve", "escalate"))
    if terms < 1:
        raise Fail("no_terminal")
    return mode, nodes, edges, n_paths


def _title(doc: dict) -> str:
    t = doc.get("title")
    if t is not None and not (isinstance(t, str) and t.strip()):
        raise Fail("bad_title", repr(t))
    return t.strip() if isinstance(t, str) and t.strip() \
        else "Tool Error Recovery Flowchart"


def _version(doc: dict) -> str:
    v = doc.get("version")
    if v is not None and not (isinstance(v, str) and v.strip()):
        raise Fail("bad_version", repr(v))
    return v.strip() if isinstance(v, str) and v.strip() else ""


# --------------------------------------------------------------------------
# layout + stats
# --------------------------------------------------------------------------

def layout(nodes: list[dict], edges: list[dict]):
    """Return (pos, depth, max_depth, orphans). pos[id] = (x, y, depth)."""
    idx = {n["id"]: i for i, n in enumerate(nodes)}
    adj: dict[str, list[str]] = {n["id"]: [] for n in nodes}
    for e in edges:
        adj[e["from"]].append(e["to"])
    depth: dict[str, int] = {}
    q = deque()
    for n in nodes:
        if n["kind"] == "start":
            depth[n["id"]] = 0
            q.append(n["id"])
    while q:
        u = q.popleft()
        for v in adj[u]:
            if v not in depth:
                depth[v] = depth[u] + 1
                q.append(v)
    maxd = max(depth.values()) if depth else 0
    orphans = [n["id"] for n in nodes if n["id"] not in depth]
    for o in orphans:
        depth[o] = maxd + 1
    per_depth: dict[int, list[dict]] = {}
    for n in nodes:
        per_depth.setdefault(depth[n["id"]], []).append(n)
    pos: dict[str, tuple[int, int, int]] = {}
    for d, group in per_depth.items():
        group.sort(key=lambda n: idx[n["id"]])
        for k, n in enumerate(group):
            pos[n["id"]] = (MARGIN + d * COL_W, MARGIN + k * ROW_H, d)
    return pos, depth, maxd, orphans


def stats(nodes: list[dict], edges: list[dict], n_paths: int) -> dict:
    pos, depth, maxd, orphans = layout(nodes, edges)
    node_census = {k: 0 for k in NODE_KINDS}
    for n in nodes:
        node_census[n["kind"]] += 1
    edge_census = {k: 0 for k in EDGE_KINDS}
    for e in edges:
        edge_census[e["kind"]] += 1
    n_back = sum(1 for e in edges if depth[e["to"]] < depth[e["from"]])
    n_term = node_census["resolve"] + node_census["escalate"]
    return {"pos": pos, "depth": depth, "max_depth": maxd,
            "orphans": orphans, "node_census": node_census,
            "edge_census": edge_census, "n_back_edges": n_back,
            "has_cycle": n_back > 0, "n_terminals": n_term, "n_paths": n_paths}


# --------------------------------------------------------------------------
# HTML
# --------------------------------------------------------------------------

_CSS = """
:root{color-scheme:dark}
body{font:15px/1.5 system-ui,sans-serif;margin:0 auto;max-width:1100px;
padding:1.5rem;color:#e6e8ea;background:#0d1117}
h1{font-size:1.4rem;margin:0 0 .25rem}
.sub{color:#9198a1;margin:0 0 1rem}
.tfc-legend{display:flex;gap:1rem;align-items:center;font-size:.82rem;
color:#9198a1;margin:.4rem 0 1.2rem;flex-wrap:wrap}
.tfc-legend svg{width:34px;height:14px;flex:none}
.tfc-svg{max-width:100%;height:auto;display:block;margin:0 0 1rem}
.tfc-node rect{fill:#161b22;stroke-width:2}
.tfc-node text{text-anchor:middle}
.tfc-n-start{stroke:#3fb950}
.tfc-n-tool_call{stroke:#58a6ff}
.tfc-n-error{stroke:#f85149}
.tfc-n-retry{stroke:#d29922}
.tfc-n-fallback{stroke:#d2a8ff}
.tfc-n-resolve{stroke:#3fb950}
.tfc-n-escalate{stroke:#f78166}
.tfc-kind{font:700 9px system-ui,sans-serif;letter-spacing:.08em}
.tfc-lbl{fill:#e6e8ea;font:12px system-ui,sans-serif}
.tfc-e{fill:none;stroke-width:2}
.tfc-e-success{stroke:#58a6ff}
.tfc-e-retry{stroke:#d29922;stroke-dasharray:6 4}
.tfc-e-fallback{stroke:#d2a8ff;stroke-dasharray:2 3}
.tfc-e-fail{stroke:#f85149;stroke-dasharray:8 3 2 3}
.tfc-elbl{fill:#e6e8ea;font:10px system-ui,sans-serif;text-anchor:middle;
paint-order:stroke;stroke:#0d1117;stroke-width:3px}
footer{margin-top:1.6rem;color:#9198a1;font-size:.8rem;
border-top:1px solid #30363d;padding-top:.6rem}
@media (prefers-color-scheme:light){body{color:#1b1f24;background:#fbfbfd}
.sub{color:#57606a}
.tfc-lbl,.tfc-elbl{fill:#1b1f24}
.tfc-elbl{stroke:#fbfbfd}
.tfc-node rect{fill:#ffffff}
.tfc-n-tool_call{stroke:#0969da}
.tfc-n-error{stroke:#cf222e}
.tfc-n-retry{stroke:#9a6700}
.tfc-n-fallback{stroke:#8250df}
.tfc-n-escalate{stroke:#bc4c00}
.tfc-e-success{stroke:#0969da}
.tfc-e-retry{stroke:#9a6700}
.tfc-e-fallback{stroke:#8250df}
.tfc-e-fail{stroke:#cf222e}
footer{color:#57606a;border-top-color:#d0d7de}}
@media print{body{background:#fff;color:#000}}
"""


def _esc(s: object) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _legend() -> str:
    out = ['<div class="tfc-legend">']
    for k in NODE_KINDS:
        out.append(
            f'<span><svg viewBox="0 0 34 14" role="img" '
            f'aria-label="{k} node swatch"><rect x="1" y="1" width="32" '
            f'height="12" rx="4" fill="#161b22" stroke="{NODE_COLOR[k]}" '
            f'stroke-width="2"/></svg> {k}</span>')
    for k in EDGE_KINDS:
        dash = (f' stroke-dasharray="{EDGE_STYLE[k][1]}"'
                if EDGE_STYLE[k][1] else "")
        out.append(
            f'<span><svg viewBox="0 0 34 14" role="img" '
            f'aria-label="{k} edge swatch"><line x1="1" y1="7" x2="33" '
            f'y2="7" stroke="{EDGE_STYLE[k][0]}" stroke-width="2"{dash}/>'
            f'</svg> {k}</span>')
    out.append("</div>")
    return "".join(out)


def _defs() -> str:
    out = ["<defs>"]
    for k in EDGE_KINDS:
        out.append(
            f'<marker id="tfc-arrow-{k}" viewBox="0 0 10 10" refX="9" '
            f'refY="5" markerWidth="6" markerHeight="6" '
            f'orient="auto-start-reverse">'
            f'<path d="M0 0 L10 5 L0 10 z" fill="{EDGE_STYLE[k][0]}"/>'
            f"</marker>")
    out.append("</defs>")
    return "".join(out)


def _desc(nodes: list[dict], edges: list[dict], st: dict) -> str:
    parts = [f"{len(nodes)} nodes, {len(edges)} edges."]
    parts.append("Nodes: " + "; ".join(
        f'{n["id"]} ({n["kind"]}) {n["label"]}' for n in nodes) + ".")
    parts.append("Edges: " + "; ".join(
        f'{e["from"]} -{e["kind"]}-> {e["to"]}'
        + (f' ({e["label"]})' if e["label"] else "") for e in edges) + ".")
    parts.append(f"Terminals: {st['n_terminals']}. Back edges: "
                 f"{st['n_back_edges']}. Orphans: "
                 + (", ".join(st["orphans"]) if st["orphans"] else "none")
                 + ".")
    return " ".join(parts)


def _figure(nodes: list[dict], edges: list[dict], st: dict, title: str) -> str:
    pos = st["pos"]
    max_x = max(x for x, _, _ in pos.values()) + NODE_W
    max_y = max(y for _, y, _ in pos.values()) + NODE_H
    W = max_x + MARGIN
    H = max_y + MARGIN
    out = [
        f'<svg class="tfc-svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" '
        f'aria-labelledby="tfc-t-0 tfc-d-0">',
        f'<title id="tfc-t-0">{_esc(title)}</title>',
        f'<desc id="tfc-d-0">{_esc(_desc(nodes, edges, st))}</desc>',
        _defs(),
    ]
    for e in edges:
        x1, y1, _ = pos[e["from"]]
        x2, y2, _ = pos[e["to"]]
        if st["depth"][e["to"]] < st["depth"][e["from"]]:
            # back edge: bottom-center -> bottom-center
            ax, ay = x1 + NODE_W / 2, y1 + NODE_H
            bx, by = x2 + NODE_W / 2, y2 + NODE_H
        else:
            ax, ay = x1 + NODE_W, y1 + NODE_H / 2
            bx, by = x2, y2 + NODE_H / 2
        lx, ly = (ax + bx) / 2, (ay + by) / 2 - 4
        out.append(
            f'<g class="tfc-edge"><line class="tfc-e tfc-e-{e["kind"]}" '
            f'x1="{ax:.1f}" y1="{ay:.1f}" x2="{bx:.1f}" y2="{by:.1f}" '
            f'marker-end="url(#tfc-arrow-{e["kind"]})"/>')
        if e["label"]:
            out.append(f'<text class="tfc-elbl" x="{lx:.1f}" y="{ly:.1f}">'
                       f'{_esc(e["label"])}</text>')
        out.append("</g>")
    for n in nodes:
        x, y, _ = pos[n["id"]]
        cx = x + NODE_W / 2
        out.append(
            f'<g class="tfc-node"><rect class="tfc-n tfc-n-{n["kind"]}" '
            f'x="{x}" y="{y}" width="{NODE_W}" height="{NODE_H}" rx="10"/>'
            f'<text class="tfc-kind" x="{cx:.1f}" y="{y + 17}" '
            f'fill="{NODE_COLOR[n["kind"]]}">{_esc(n["kind"].upper())}'
            f'</text>'
            f'<text class="tfc-lbl" x="{cx:.1f}" y="{y + 34}">'
            f'{_esc(n["label"])}</text></g>')
    out.append("</svg>")
    return "".join(out)


def render_html(doc: dict, mode: str, nodes: list[dict], edges: list[dict],
                st: dict, snippet: bool = False) -> str:
    title = _esc(_title(doc))
    version = _version(doc)
    style = f"<style>{_CSS}</style>"
    fig = _figure(nodes, edges, st, _title(doc))
    if snippet:
        return style + _legend() + fig
    sub = (f'{len(nodes)} nodes &middot; {len(edges)} edges &middot; '
           f'mode {_esc(mode)} &middot; terminals {st["n_terminals"]} '
           f'&middot; back edges {st["n_back_edges"]}'
           f'{" &middot; CYCLE" if st["has_cycle"] else ""}'
           f'{f" &middot; v{_esc(version)}" if version else ""}')
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
{style}
</head>
<body>
<h1>{title}</h1>
<p class="sub">{sub}</p>
{_legend()}
<figure>
{fig}
</figure>
<footer>schema {_esc(SCHEMA)} &middot; deterministic output (no clock, no
paths) &middot; zero-CDN single file</footer>
</body>
</html>
"""


def render(doc: dict, snippet: bool = False) -> tuple[str, str, dict]:
    mode, nodes, edges, n_paths = _nodes_and_edges(doc)
    st = stats(nodes, edges, n_paths)
    html = render_html(doc, mode, nodes, edges, st, snippet)
    env = {
        "schema": SCHEMA,
        "title": _title(doc),
        "version": _version(doc),
        "mode": mode,
        "n_nodes": len(nodes),
        "n_edges": len(edges),
        "node_census": st["node_census"],
        "edge_census": st["edge_census"],
        "n_terminals": st["n_terminals"],
        "n_back_edges": st["n_back_edges"],
        "has_cycle": st["has_cycle"],
        "orphan_nodes": st["orphans"],
        "n_paths": n_paths,
        "max_depth": st["max_depth"],
        "html_bytes": len(html.encode("utf-8")),
        "html_sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
    }
    return mode, html, env


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp-tfc")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="tool-error-recovery flowchart JSON")
    ap.add_argument("--snippet", action="store_true",
                    help="emit only <style> + legend + figure (no chrome)")
    ap.add_argument("--out", metavar="DIR", help="write preview.html here")
    ap.add_argument("--json", action="store_true",
                    help="print the stats envelope as JSON")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    try:
        src = Path(args.input)
        doc = json.loads(src.read_text(encoding="utf-8"))
        mode, html, env = render(doc, args.snippet)
    except FileNotFoundError:
        print(f"tfc: no such file: {args.input}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as e:
        print(f"tfc: bad_json: {e}", file=sys.stderr)
        return 2
    except Fail as e:
        print(f"tfc: {e}", file=sys.stderr)
        return 2

    if args.out:
        out = Path(args.out)
        try:
            out.mkdir(parents=True, exist_ok=True)
            _atomic_write(out / "preview.html", html)
        except OSError as e:
            print(f"tfc: io: {e}", file=sys.stderr)
            return 2
        if not args.quiet:
            print(f"wrote {out / 'preview.html'}", file=sys.stderr)
    elif not args.json:
        print(html, end="")

    if args.json:
        print(json.dumps(env, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())