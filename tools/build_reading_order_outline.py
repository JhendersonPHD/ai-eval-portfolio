#!/usr/bin/env python3
"""build_reading_order_outline.py — static HTML -> Markdown reading-order outline.

The lane's static-page OUTLiner (w? check_a11y_headings pins checked heading
rules on pages; this tool makes the heading hierarchy and landmark structure
of any committed HTML page inspectable as a Markdown outline). A static HTML
file -> a Markdown outline of every heading (h1..h6) and every ARIA landmark
in DOCUMENT order (reading order), with indentation by nesting depth, plus a
findings section that catches SKIPPED HEADING LEVELS and other structure
defects. Pure stdlib (html.parser), ZERO external deps.

FOURTEEN laws (pinned by tools/test_build_reading_order_outline.py):
1.  HEADINGS law — every ``<h1>``..``<h6>`` is captured in document order
    with its whitespace-collapsed text; text inside ``<script>``/``<style>``
    and comments never becomes a heading.
2.  LANDMARKS law — an element is a landmark iff it maps to an ARIA role:
    ``main``, ``nav``, ``aside``->complementary, ``article``, ``header``/
    ``footer`` -> banner/contentinfo ONLY when NOT nested inside an
    ``article``/``section`` (plain header/footer inside a card is not a
    banner), ``section``/``form`` only when NAMED (aria-label or role), and
    ANY element carrying ``role`` in {banner, navigation, main,
    complementary, contentinfo, region, search, form}.
3.  LANDMARK_NAMES law — the name is the trimmed ``aria-label``; missing
    aria-label -> unnamed (no violation); aria-label > 120 chars ->
    ``landmarks[i].name_too_long``.
4.  EMPTY_TEXT law — a heading whose collapsed text is blank ->
    ``heading[i].empty_text``.
5.  FIRST_HEADING law — the FIRST heading in document order must be ``h1``;
    otherwise ``first_heading.not_h1``.
6.  HEADING_SKIP law — a heading whose level jumps MORE THAN ONE below the
    previous heading level (h2 -> h4) -> ``heading[i].skipped_level``;
    going UP levels or staying flat never violates.
7.  MULTIPLE_MAIN law — more than one ``<main>``/``role=main`` ->
    ``landmarks.multiple_main``.
8.  MD_ESCAPE law — heading text and landmark names are whitespace-
    collapsed, then ``\\``, backtick, ``*``, ``_``, ``[`` and ``]`` are
    backslash-escaped, so the outline renders as plain Markdown.
9.  ORDER law — outline items appear in DOCUMENT order; a landmark line is
    indented by its ancestor depth (two spaces per level) and every heading
    inside it nests beneath.
10. RC law — 0 clean; 1 findings recorded (outline still renders, a
    ``## Findings`` section lists them); 2 structural (unreadable file ->
    finding ``file_unreadable``, empty outline).
11. DETERMINISM law — identical HTML bytes -> identical Markdown and JSON;
    the tool NEVER reads the clock.
12. JSON law — ``--format json`` emits ``{schema, source, rc, headings[],
    landmarks[], findings[]}`` with schema ``l3-portfolio/reading-order-
    outline/v1``; heading rows carry index/level/text/depth; landmark rows
    carry index/tag/role/name/depth.
13. CLI law — positional html path; ``--out`` writes the document with
    stdout byte-parity (parents created); ``--format md|json|both``;
    ``--report`` prints stderr JSON {schema, rc, headings, landmarks,
    findings, out}.
14. SEMANTIC law — ``role`` values are normalised to the ARIA landmark role
    name (``role=banner`` renders as banner, not the raw attribute).

Importable: ``compute(text, source)``, ``render(state)``, ``json_payload(state)``,
``main(argv)``.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/reading-order-outline/v1"

HEADING_TAGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}

ROLES = {
    "banner", "navigation", "main", "complementary", "contentinfo",
    "region", "search", "form",
}

_NAME_MAX = 120
_ESCAPED = ("\\", "`", "*", "_", "[", "]")


def md_escape(text: str) -> str:
    """Law 8: collapse whitespace, then backslash-escape Markdown metachars."""
    collapsed = " ".join(text.split())
    out = []
    for ch in collapsed:
        if ch in _ESCAPED:
            out.append("\\")
        out.append(ch)
    return "".join(out)


def _landmark_role(tag: str, attrs: dict, ancestors: list) -> str | None:
    """Law 2: map an element to its ARIA landmark role, or None."""
    role = (attrs.get("role") or "").strip().lower()
    if role in ROLES:
        return role
    if tag == "main":
        return "main"
    if tag == "nav":
        return "navigation"
    if tag == "aside":
        return "complementary"
    if tag == "article":
        return "article"
    named = bool((attrs.get("aria-label") or "").strip())
    if tag == "header":
        if any(a in ("article", "section") for a in ancestors):
            return None
        return "banner"
    if tag == "footer":
        if any(a in ("article", "section") for a in ancestors):
            return None
        return "contentinfo"
    if tag == "section":
        return "region" if named else None
    if tag == "form":
        return "form" if named else None
    return None


class _OutlineParser(HTMLParser):
    """Collects heading and landmark items in document order (law 9)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.headings: list[dict] = []
        self.landmarks: list[dict] = []
        self._heading_tag: str | None = None
        self._heading_depth = 0
        self._buf: list[str] = []
        self._order = 0
        self._heading_order = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        depth = len(self.stack)
        self.stack.append(tag)
        if tag in HEADING_TAGS:
            self._heading_tag = tag
            self._heading_depth = depth
            self._buf = []
            self._heading_order = self._order
            self._order += 1
            return
        role = _landmark_role(tag, attr_map, self.stack[:-1])
        if role is not None:
            name = (attr_map.get("aria-label") or "").strip() or None
            self.landmarks.append({
                "index": len(self.landmarks),
                "tag": tag,
                "role": role,
                "name": name,
                "depth": depth,
                "order": self._order,
            })
            self._order += 1

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self._heading_tag is not None and tag == self._heading_tag:
            self.headings.append({
                "index": len(self.headings),
                "level": HEADING_TAGS[self._heading_tag],
                "text": " ".join("".join(self._buf).split()),
                "depth": self._heading_depth,
                "order": self._heading_order,
            })
            self._heading_tag = None
            self._buf = []
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data: str) -> None:
        if self._heading_tag is not None:
            self._buf.append(data)


def compute(text: str, source: str) -> dict:
    """Parse + derive findings. Returns the state dict (laws 1-8)."""
    parser = _OutlineParser()
    parser.feed(text)
    parser.close()
    headings = parser.headings
    landmarks = parser.landmarks
    findings: list[str] = []

    # Law 5: first heading must be h1.
    if headings and headings[0]["level"] != 1:
        findings.append("first_heading.not_h1")

    # Laws 4 + 6: empty text and skipped levels, in document order.
    prev_level = 0
    for h in headings:
        if not h["text"]:
            findings.append(f"heading[{h['index']}].empty_text")
        if prev_level and h["level"] > prev_level + 1:
            findings.append(f"heading[{h['index']}].skipped_level")
        prev_level = h["level"]

    # Law 3: landmark name length.
    for lm in landmarks:
        if lm["name"] and len(lm["name"]) > _NAME_MAX:
            findings.append(f"landmarks[{lm['index']}].name_too_long")

    # Law 7: at most one main.
    if sum(1 for lm in landmarks if lm["role"] == "main") > 1:
        findings.append("landmarks.multiple_main")

    return {
        "schema": SCHEMA,
        "source": source,
        "rc": 1 if findings else 0,
        "headings": headings,
        "landmarks": landmarks,
        "findings": findings,
    }


def render(state: dict) -> str:
    """Markdown outline (laws 8, 9, 10)."""
    lines = [
        "# Reading-order outline",
        "",
        f"- source: {state['source']}",
        f"- headings: {len(state['headings'])}",
        f"- landmarks: {len(state['landmarks'])}",
        "",
        "## Outline",
        "",
    ]
    order = _document_order(state)
    if not order:
        lines.append("- (no headings or landmarks found)")
    for kind, item in order:
        indent = "  " * item["depth"]
        if kind == "h":
            lines.append(f"{indent}- h{item['level']}: {md_escape(item['text'])}")
        else:
            label = item["role"]
            if item["name"]:
                label += f": {md_escape(item['name'])}"
            lines.append(f"{indent}- {label}")
    if state["findings"]:
        lines.append("")
        lines.append("## Findings")
        lines.append("")
        for f in state["findings"]:
            lines.append(f"- {f}")
    lines.append("")
    return "\n".join(lines)


def _document_order(state: dict) -> list:
    """Interleave headings and landmarks in DOCUMENT order (law 9).

    Every item carries a global ``order`` counter assigned by the parser as
    elements are opened, so a stable sort by ``order`` reproduces reading
    order exactly.
    """
    items = [("h", h) for h in state["headings"]] + \
            [("l", lm) for lm in state["landmarks"]]
    items.sort(key=lambda kv: kv[1]["order"])
    return items


def json_payload(state: dict) -> dict:
    """Law 12: JSON emission shape."""
    return {
        "schema": state["schema"],
        "source": state["source"],
        "rc": state["rc"],
        "headings": [
            {"index": h["index"], "level": h["level"], "text": h["text"],
             "depth": h["depth"]}
            for h in state["headings"]
        ],
        "landmarks": [
            {"index": lm["index"], "tag": lm["tag"], "role": lm["role"],
             "name": lm["name"], "depth": lm["depth"]}
            for lm in state["landmarks"]
        ],
        "findings": list(state["findings"]),
    }


def _error_state(source: str, reason: str) -> dict:
    return {
        "schema": SCHEMA,
        "source": source,
        "rc": 2,
        "headings": [],
        "landmarks": [],
        "findings": [f"file_unreadable: {reason}"],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("html_path", help="static HTML file to outline")
    ap.add_argument("--out", help="write the document here (byte parity)")
    ap.add_argument("--format", choices=("md", "json", "both"), default="md")
    ap.add_argument("--report", action="store_true",
                    help="print stderr JSON summary")
    args = ap.parse_args(argv)

    try:
        with open(args.html_path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError as exc:
        state = _error_state(args.html_path, exc.strerror or str(exc))
    else:
        state = compute(text, os.path.basename(args.html_path))

    payload = json_payload(state)
    if args.format == "json":
        doc = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    elif args.format == "both":
        doc = render(state) + "\n" + json.dumps(payload, indent=2,
                                                ensure_ascii=False) + "\n"
    else:
        doc = render(state)

    if args.out:
        parent = os.path.dirname(os.path.abspath(args.out))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(doc)

    sys.stdout.write(doc)

    if args.report:
        sys.stderr.write(json.dumps({
            "schema": SCHEMA,
            "rc": state["rc"],
            "headings": len(state["headings"]),
            "landmarks": len(state["landmarks"]),
            "findings": state["findings"],
            "out": args.out,
        }, ensure_ascii=False) + "\n")

    return state["rc"]


if __name__ == "__main__":
    raise SystemExit(main())
