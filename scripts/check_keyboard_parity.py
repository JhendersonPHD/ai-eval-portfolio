#!/usr/bin/env python3
"""W182 — interactive-media keyboard-shortcut parity audit (HTML -> MD/JSON).

Audits a page's modal / video controls for the three things a keyboard user
needs and a reviewer can check statically:

  * every control has an accessible name,
  * no element carries a tabindex that breaks the tab order,
  * a surface that closes on Escape SAYS so in visible text.

Parsing is one pass of `html.parser` (no DOM, no JS execution). Inline
`<script>` bodies are scanned as text for an Escape handler; external scripts
are invisible, which is why the handler law is an advisory.

Control set: `button`, `a[href]`, `input`, `select`, `textarea`, `video`,
`audio`, `summary`, and any element with `role="button"`. An accessible name
is, in precedence: `aria-label` (non-empty), `aria-labelledby` (any id), the
element's own text content, or `title`. A `<video>`/`<audio>` with no name is
still L1 — a media element is a control.

Dismissible surface: `role="dialog"`, `role="alertdialog"`, `aria-modal="true"`,
or a native `<dialog>` element. Escape documentation is visible text (head,
script, style, template and svg contents excluded) containing the word
"escape" or "esc" as a whole word, case-insensitive — the prose a sighted
keyboard user reads, not an attribute.

Laws — findings (rc=2):
  L1 control_missing_label — a control with no accessible name.
  T1 tabindex_invalid — a `tabindex` that is not an integer, or is greater
     than 0 (APG: "values greater than 0 are strongly discouraged"; a
     positive tabindex reorders the whole document tab sequence).
  E1 escape_close_undocumented — the page has a dismissible surface AND
     visible text never mentions Escape/Esc. The keyboard contract exists in
     the handler but not in the prose, so a user cannot discover it.

Advisories (rc-independent):
  A1 escape_handler_absent — a dismissible surface exists but no inline script
     mentions an Escape key handler. HEURISTIC: the handler may live in an
     external bundle this static pass cannot see; advisory, never rc.
  A2 tabindex_negative_on_control — a control with `tabindex="-1"`: removed
     from the tab order while still being an interactive element. Legitimate
     for programmatic focus (APG initial-focus notes), so advisory.

Rows are sorted by (law, tag, line). Deterministic: no wall-clock field.

Exit codes: 0 clean / 2 findings / 1 bad args or unreadable input.
Schema: l3-portfolio/keyboard-parity-audit/v1
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/keyboard-parity-audit/v1"

CONTROL_TAGS = {"button", "a", "input", "select", "textarea", "video", "audio", "summary"}
MEDIA_TAGS = {"video", "audio"}
SKIP_TEXT_TAGS = {"head", "script", "style", "template", "svg", "noscript"}
VOID_TAGS = {"input", "img", "br", "hr", "meta", "link", "source", "track"}

DIALOG_ROLES = {"dialog", "alertdialog"}
ESC_WORD_RE = re.compile(r"\besc(?:ape)?\b", re.I)
ESC_HANDLER_RE = re.compile(
    r"""(?:['"]Escape['"]|['"]Esc['"]|\.keyCode\s*===?\s*27|\.which\s*===?\s*27|keyCode\s*==\s*27)""",
    re.I,
)
INT_RE = re.compile(r"^[+-]?\d+$")


class _Collector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.elements: list[dict] = []
        self.scripts: list[str] = []
        self.visible_text: list[str] = []
        self._stack: list[dict] = []
        self._skip_depth = 0
        self._in_script = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k.lower(): (v if v is not None else "") for k, v in attrs}
        if tag in SKIP_TEXT_TAGS:
            self._skip_depth += 1
        if tag == "script":
            self._in_script = True
        el = {
            "tag": tag,
            "line": self.getpos()[0],
            "attrs": a,
            "text": "",
            "has_href": "href" in a,
        }
        self.elements.append(el)
        if tag not in VOID_TAGS:
            self._stack.append(el)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._in_script = False
        if tag in SKIP_TEXT_TAGS and self._skip_depth:
            self._skip_depth -= 1
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i]["tag"] == tag:
                del self._stack[i:]
                break

    def handle_data(self, data: str) -> None:
        if self._in_script:
            self.scripts.append(data)
            return
        if self._skip_depth:
            return
        self.visible_text.append(data)
        for el in self._stack:
            el["text"] += data


def is_control(el: dict) -> bool:
    tag = el["tag"]
    role = el["attrs"].get("role", "").strip().lower()
    if tag == "a":
        return el["has_href"]
    return tag in CONTROL_TAGS or role == "button"


def accessible_name(el: dict) -> str | None:
    a = el["attrs"]
    label = a.get("aria-label", "").strip()
    if label:
        return label
    if a.get("aria-labelledby", "").strip():
        return "aria-labelledby"
    text = el["text"].strip()
    if text:
        return text
    title = a.get("title", "").strip()
    if title:
        return title
    if el["tag"] in MEDIA_TAGS and a.get("aria-hidden", "").strip().lower() == "true":
        return "aria-hidden"
    return None


def is_dismissible(el: dict) -> bool:
    a = el["attrs"]
    if el["tag"] == "dialog":
        return True
    if a.get("role", "").strip().lower() in DIALOG_ROLES:
        return True
    return a.get("aria-modal", "").strip().lower() == "true"


def audit_page(name: str, html: str) -> dict:
    c = _Collector()
    c.feed(html)
    c.close()

    visible = " ".join(c.visible_text)
    scripts = "\n".join(c.scripts)
    findings: list[dict] = []
    advisories: list[dict] = []

    controls = [e for e in c.elements if is_control(e)]
    for el in controls:
        if accessible_name(el) is None:
            findings.append(
                {
                    "law": "L1",
                    "name": "control_missing_label",
                    "tag": el["tag"],
                    "line": el["line"],
                    "detail": "<%s> has no aria-label, aria-labelledby, text or title"
                    % el["tag"],
                }
            )

    for el in c.elements:
        if "tabindex" not in el["attrs"]:
            continue
        raw = el["attrs"]["tabindex"].strip()
        if not INT_RE.match(raw):
            findings.append(
                {
                    "law": "T1",
                    "name": "tabindex_invalid",
                    "tag": el["tag"],
                    "line": el["line"],
                    "detail": "tabindex=%r is not an integer" % raw,
                }
            )
            continue
        value = int(raw)
        if value > 0:
            findings.append(
                {
                    "law": "T1",
                    "name": "tabindex_invalid",
                    "tag": el["tag"],
                    "line": el["line"],
                    "detail": "tabindex=%d reorders the document tab sequence" % value,
                }
            )
        elif value < 0 and is_control(el):
            advisories.append(
                {
                    "law": "A2",
                    "name": "tabindex_negative_on_control",
                    "tag": el["tag"],
                    "line": el["line"],
                    "detail": "tabindex=%d removes a control from the tab order" % value,
                }
            )

    surfaces = [e for e in c.elements if is_dismissible(e)]
    escape_documented = bool(ESC_WORD_RE.search(visible))
    escape_handled = bool(ESC_HANDLER_RE.search(scripts))
    if surfaces and not escape_documented:
        findings.append(
            {
                "law": "E1",
                "name": "escape_close_undocumented",
                "tag": surfaces[0]["tag"],
                "line": surfaces[0]["line"],
                "detail": "%d dismissible surface(s); visible text never mentions Escape"
                % len(surfaces),
            }
        )
    if surfaces and not escape_handled:
        advisories.append(
            {
                "law": "A1",
                "name": "escape_handler_absent",
                "tag": surfaces[0]["tag"],
                "line": surfaces[0]["line"],
                "detail": "no inline-script Escape handler found (external JS is invisible)",
            }
        )

    findings.sort(key=lambda f: (f["law"], f["tag"], f["line"]))
    advisories.sort(key=lambda a: (a["law"], a["tag"], a["line"]))
    return {
        "file": name,
        "controls": len(controls),
        "controls_unnamed": sum(1 for f in findings if f["law"] == "L1"),
        "tabindex_attrs": sum(1 for e in c.elements if "tabindex" in e["attrs"]),
        "dismissible_surfaces": len(surfaces),
        "escape_documented": escape_documented,
        "escape_handler_inline": escape_handled,
        "findings": findings,
        "advisories": advisories,
    }


def build_report(pages: list[dict]) -> dict:
    findings = [dict(f, file=p["file"]) for p in pages for f in p["findings"]]
    advisories = [dict(a, file=p["file"]) for p in pages for a in p["advisories"]]
    by_law = Counter(f["law"] for f in findings)
    return {
        "schema": SCHEMA,
        "pages": len(pages),
        "findings_total": len(findings),
        "advisories_total": len(advisories),
        "by_law": dict(sorted(by_law.items())),
        "page_cards": pages,
        "findings": findings,
        "advisories": advisories,
    }


def render_md(report: dict) -> str:
    out = ["# Interactive-media keyboard parity audit (W182)", ""]
    out.append(
        "Schema `%s` — pages=%d findings=%d advisories=%d by_law=%s"
        % (report["schema"], report["pages"], report["findings_total"],
           report["advisories_total"], json.dumps(report["by_law"]))
    )
    out.append("")
    out.append("| page | controls | unnamed | tabindex | surfaces | Esc documented | Esc handler |")
    out.append("|---|---|---|---|---|---|---|")
    for p in report["page_cards"]:
        out.append(
            "| %s | %d | %d | %d | %d | %s | %s |"
            % (p["file"], p["controls"], p["controls_unnamed"], p["tabindex_attrs"],
               p["dismissible_surfaces"],
               "yes" if p["escape_documented"] else "NO",
               "yes" if p["escape_handler_inline"] else "no")
        )
    out.append("")
    if report["findings"]:
        out.append("## Findings")
        out.append("")
        for f in report["findings"]:
            out.append("- `%s` %s:%d `<%s>` — %s"
                       % (f["law"], f["file"], f["line"], f["tag"], f["detail"]))
        out.append("")
    if report["advisories"]:
        out.append("## Advisories")
        out.append("")
        for a in report["advisories"]:
            out.append("- `%s` %s:%d `<%s>` — %s"
                       % (a["law"], a["file"], a["line"], a["tag"], a["detail"]))
        out.append("")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("inputs", nargs="+", help="HTML files to audit")
    ap.add_argument("--json", dest="json_out", default=None)
    ap.add_argument("--md", dest="md_out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    pages = []
    for raw in args.inputs:
        path = Path(raw)
        if not path.is_file():
            print("error: input %s is not a file" % path, file=sys.stderr)
            return 1
        pages.append(audit_page(path.name, path.read_text(encoding="utf-8", errors="replace")))

    report = build_report(pages)
    md = render_md(report)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                                       encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if not args.quiet:
        sys.stdout.write(md)
    return 2 if report["findings_total"] else 0


if __name__ == "__main__":
    sys.exit(main())
