#!/usr/bin/env python3
"""Wave 274 — pipeline-architecture SVG generator (dark theme).

Pure-stdlib CLI (json/argparse/hashlib/sys/pathlib only): pipeline stages
JSON -> a clean dark-theme architecture SVG of the eval pipeline
(Ingest -> Eval -> Judge -> Gate -> Report by default), built for the
portfolio site's plain-English explainers and infographics.
Schema: ``l3-portfolio/pipeline-architecture/v1``.

Input document::

    {"title": "...", "subtitle": "...",
     "stages": [{"id": "ingest", "label": "Ingest", "note": "..."}, ...]}

Laws (each pinned in test_pipeline_architecture_svg.py):

  L1 default law    — a missing or empty ``stages`` list renders the mission
                      pipeline Ingest -> Eval -> Judge -> Gate -> Report;
                      rc 0 (never an error, never a placeholder).
  L2 layout law     — integer coordinates only; width = 2*MARGIN +
                      n*BOX_W + (n-1)*GAP; height = HEADER_H + BOX_H +
                      MARGIN; ``viewBox`` == ``width``/``height`` attrs.
  L3 arrow law      — exactly n-1 connectors between adjacent stages: one
                      crisp ``<line>`` + one right-pointing arrowhead
                      ``<polygon>`` each (tip 6px inside the next box edge).
  L4 a11y law       — root ``role="img"`` + ``aria-labelledby`` ->
                      ``<title id>`` + ``<desc id>`` as the first two
                      children; every stage ``<g>`` carries its own
                      ``<title>`` "LABEL" or "LABEL — NOTE".
  L5 palette law    — house dark palette (reliability-diagram precedent):
                      bg #0f1319, panel #141922, border #263042,
                      text #e9edf4, muted #98a6bc, accent #5b9dff,
                      good #34d399 (final stage = output).
  L6 escape law     — every painted string XML-escaped (& < >).
  L7 rc law         — 0 rendered / 1 usage-IO-validation (bad JSON,
                      missing file, non-object root, non-list stages,
                      non-object stage, blank/missing label, bad id or
                      note type, duplicate stage id).
  L8 determinism    — byte-identical output, zero timestamps/clock;
                      ``--out`` file == stdout bytes.
  L9 --json law     — payload: schema, title, stage_count, stage
                      id/label list, width, height, svg_sha256.
  L10 title law     — precedence ``--title`` override > doc ``title`` >
                      "Eval pipeline architecture".

Usage::

    python3 tools/pipeline_architecture_svg.py tools/pipeline_architecture_example.json
    python3 tools/pipeline_architecture_svg.py - --out /tmp/pa.svg --json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/pipeline-architecture/v1"

# House dark-mode palette (reliability_diagram_svg / metrics_badge precedent).
BG = "#0f1319"
PANEL = "#141922"
BORDER = "#263042"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
GOOD = "#34d399"

# Fixed-geometry layout constants (all integer math; L2 law).
MARGIN = 24
HEADER_H = 72
BOX_W = 160
BOX_H = 88
GAP = 56

FONT = "ui-sans-serif, system-ui, 'Segoe UI', Helvetica, Arial, sans-serif"

DEFAULT_TITLE = "Eval pipeline architecture"

# The mission pipeline — also the L1 default law.
DEFAULT_STAGES = [
    {"id": "ingest", "label": "Ingest", "note": "load datasets + goldens"},
    {"id": "eval", "label": "Eval", "note": "run offline harnesses"},
    {"id": "judge", "label": "Judge", "note": "LLM judges + calibration"},
    {"id": "gate", "label": "Gate", "note": "quality gates + CI"},
    {"id": "report", "label": "Report", "note": "site + case studies"},
]


# ----------------------------------------------------------------- validate


def _esc(s: str) -> str:
    """XML text-node and attribute escape (& first, then < > "). L6 law."""
    return (s.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def validate(doc: object) -> tuple[str, str, list[dict]]:
    """Return (title, subtitle, stages) or raise ValueError naming the defect.

    A missing or empty ``stages`` list falls back to DEFAULT_STAGES (L1).
    """
    if not isinstance(doc, dict):
        raise ValueError("top level must be a JSON object")
    title = doc.get("title")
    if title is None:
        title = DEFAULT_TITLE
    elif not isinstance(title, str):
        raise ValueError("title must be a string")
    elif not title.strip():
        title = DEFAULT_TITLE
    subtitle = doc.get("subtitle")
    if subtitle is None:
        subtitle = ""
    elif not isinstance(subtitle, str):
        raise ValueError("subtitle must be a string")
    stages = doc.get("stages")
    if stages is None or stages == []:
        stages = [dict(s) for s in DEFAULT_STAGES]
    elif not isinstance(stages, list):
        raise ValueError("stages must be a list")
    out: list[dict] = []
    seen: set[str] = set()
    for i, st in enumerate(stages):
        if not isinstance(st, dict):
            raise ValueError(f"stage {i} must be an object")
        label = st.get("label")
        if not isinstance(label, str) or not label.strip():
            raise ValueError(f"stage {i} label must be a non-blank string")
        sid = st.get("id")
        if sid is None:
            sid = label.strip().lower()
        elif not isinstance(sid, str) or not sid.strip():
            raise ValueError(f"stage {i} id must be a non-blank string")
        if sid in seen:
            raise ValueError(f"duplicate stage id {sid!r}")
        seen.add(sid)
        note = st.get("note")
        if note is None:
            note = ""
        elif not isinstance(note, str):
            raise ValueError(f"stage {i} note must be a string")
        out.append({"id": sid, "label": label, "note": note})
    return title, subtitle, out


# -------------------------------------------------------------------- SVG


def canvas_size(n_stages: int) -> tuple[int, int]:
    """Integer canvas law (L2): width/height from the stage count."""
    w = 2 * MARGIN + n_stages * BOX_W + (n_stages - 1) * GAP
    h = HEADER_H + BOX_H + MARGIN
    return w, h


def stage_x(i: int) -> int:
    return MARGIN + i * (BOX_W + GAP)


def render(title: str, subtitle: str, stages: list[dict]) -> tuple[str, int, int]:
    """Deterministic dark-theme SVG string + (width, height). L2-L6 laws."""
    n = len(stages)
    w, h = canvas_size(n)
    cy = HEADER_H + BOX_H // 2
    o: list[str] = []
    o.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-labelledby="pa-title pa-desc">'
    )
    # L4 law: <title> + <desc> are the FIRST two children.
    o.append(f'<title id="pa-title">{_esc(title)}</title>')
    flow = " -> ".join(s["label"] for s in stages)
    desc = f"{n}-stage pipeline: {flow}"
    if subtitle:
        desc += f" — {subtitle}"
    o.append(f'<desc id="pa-desc">{_esc(desc)}</desc>')
    o.append(f'<rect x="0" y="0" width="{w}" height="{h}" fill="{BG}"/>')
    # Header band (painted on the bg rect).
    o.append(
        f'<text x="{MARGIN}" y="34" font-family="{FONT}" font-size="20" '
        f'font-weight="700" fill="{TEXT}">{_esc(title)}</text>'
    )
    if subtitle:
        o.append(
            f'<text x="{MARGIN}" y="56" font-family="{FONT}" font-size="12" '
            f'fill="{MUTED}">{_esc(subtitle)}</text>'
        )
    # L3 law: n-1 crisp connectors under the boxes' centre line.
    for i in range(n - 1):
        x0 = stage_x(i) + BOX_W + 6
        base = stage_x(i + 1) - 16
        tip = stage_x(i + 1) - 6
        o.append(
            f'<line class="connector-line" x1="{x0}" y1="{cy}" x2="{base}" '
            f'y2="{cy}" stroke="{ACCENT}" stroke-width="2" '
            f'shape-rendering="crispEdges"/>'
        )
        o.append(
            f'<polygon class="connector-head" points="{tip},{cy} {base},{cy - 6} '
            f'{base},{cy + 6}" fill="{ACCENT}" shape-rendering="crispEdges"/>'
        )
    # Stage cards.
    for i, (st, x) in enumerate(zip(stages, (stage_x(j) for j in range(n)))):
        y = HEADER_H
        gtitle = f'{st["label"]} — {st["note"]}' if st["note"] else st["label"]
        top = GOOD if i == n - 1 else ACCENT  # final stage = the output
        o.append(f'<g class="stage" data-stage-id="{_esc(st["id"])}">')
        o.append(f'<title>{_esc(gtitle)}</title>')
        o.append(
            f'<rect x="{x}" y="{y}" width="{BOX_W}" height="{BOX_H}" rx="10" '
            f'fill="{PANEL}" stroke="{BORDER}" stroke-width="1"/>'
        )
        o.append(
            f'<rect x="{x}" y="{y}" width="{BOX_W}" height="4" fill="{top}"/>'
        )
        o.append(
            f'<text x="{x + 12}" y="{y + 28}" font-family="{FONT}" '
            f'font-size="11" font-weight="700" fill="{ACCENT}">{i + 1:02d}</text>'
        )
        o.append(
            f'<text x="{x + 12}" y="{y + 50}" font-family="{FONT}" '
            f'font-size="16" font-weight="700" fill="{TEXT}">{_esc(st["label"])}</text>'
        )
        if st["note"]:
            o.append(
                f'<text x="{x + 12}" y="{y + 70}" font-family="{FONT}" '
                f'font-size="10" fill="{MUTED}">{_esc(st["note"])}</text>'
            )
        o.append("</g>")
    o.append("</svg>")
    return "\n".join(o) + "\n", w, h


# --------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Pipeline stages JSON -> dark-theme architecture SVG."
    )
    ap.add_argument("input", help="pipeline JSON path, or '-' for stdin")
    ap.add_argument("--out", help="write the SVG to this path (default: stdout)")
    ap.add_argument("--title", help="override the diagram title (L10 law)")
    ap.add_argument(
        "--json", action="store_true", dest="as_json",
        help="print a JSON summary payload instead of the SVG (L9 law)",
    )
    args = ap.parse_args(argv)
    try:
        raw = sys.stdin.read() if args.input == "-" else \
            Path(args.input).read_text(encoding="utf-8")
        doc = json.loads(raw)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"pipeline_architecture_svg: {exc}", file=sys.stderr)
        return 1
    try:
        title, subtitle, stages = validate(doc)
    except ValueError as exc:
        print(f"pipeline_architecture_svg: {exc}", file=sys.stderr)
        return 1
    if args.title:
        title = args.title
    svg, w, h = render(title, subtitle, stages)
    if args.as_json:
        payload = {
            "schema": SCHEMA,
            "title": title,
            "stage_count": len(stages),
            "stages": [{"id": s["id"], "label": s["label"]} for s in stages],
            "width": w,
            "height": h,
            "svg_sha256": hashlib.sha256(svg.encode("utf-8")).hexdigest(),
        }
        print(json.dumps(payload, indent=1))
        return 0
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(svg, encoding="utf-8")
    else:
        sys.stdout.write(svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())