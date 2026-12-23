#!/usr/bin/env python3
"""W354 (ft5, 2026-12-23) — interactive-card keyboard focus-order checker (HTML->MD).

Flags positive-tabindex anti-patterns, click handlers without button
semantics, href-less anchors, and missing skip-nav anchors on synthetic
project-card pages.

Laws (schema ``l3-portfolio/focus-order/v1``; verified against live
sources 2026-12-23 via ops/research/search_hub.py --mode web):

  K1 positive_tabindex               tabindex > 0 — introduces a second
                                     focus order that fights DOM/source
                                     order (laioutr.com/en/glossary/
                                     focus-order: positive tabindex
                                     values count as an anti-pattern;
                                     greadme.com/blog/accessibility/
                                     how-to-use-tabindex-for-better-
                                     keyboard-navigation-complete-guide:
                                     conflicts with visual+source order,
                                     violates WCAG 2.4.3 Focus Order)
  K2 card_click_no_button_semantics  onclick on a tag that is not
                                     natively focusable (button/input/
                                     select/textarea/summary, or
                                     <a href>) and lacks the
                                     role="button" + tabindex="0" pair —
                                     the card is mouse-clickable but not
                                     keyboard-reachable (WCAG 2.1.1)
  K3 anchor_missing_href             <a> without href — not focusable
                                     and not a link (no keyboard
                                     semantics at all)
  K4 skip_nav_missing                document has no skip-nav anchor: an
                                     <a href="#id"> whose target id
                                     exists AND whose text contains
                                     "skip" (case-insensitive) — WCAG
                                     2.4.1 Bypass Blocks (blog.equally.ai/
                                     developer-guide/bypass-blocks/:
                                     "Skip to main content" link at the
                                     very top of the page; dockaccess.org/
                                     documentation/wcag-success-criteria/
                                     wcag241/)

Advisories (rc-neutral):

  A1 redundant_tabindex_zero         tabindex="0" on a natively focusable
                                     element (<button>, <input>,
                                     <select>, <textarea>, <summary>,
                                     <a href>) — already in the natural
                                     tab order

K4 is a document-level law: it fires at most once per file, at the first
anchor's line (or line 1 when the document has no anchors).

Exit codes: 0 = clean, 1 = findings, 2 = read error (read errors win).

Verification (W354):
  python3 tools/check_focus_order.py tools/check_focus_order_example.html \\
      --json --quiet; echo $?        # 1 — fixture has 4 findings
  python3 -m pytest test_check_focus_order.py -q   # 16 passed
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCHEMA = "l3-portfolio/focus-order/v1"

LAW_KINDS = {
    "K1": "positive_tabindex",
    "K2": "card_click_no_button_semantics",
    "K3": "anchor_missing_href",
    "K4": "skip_nav_missing",
}
ADVISORY_KINDS = {"A1": "redundant_tabindex_zero"}

NATIVE_FOCUSABLE = {"button", "input", "select", "textarea", "summary"}


class _FocusParser(HTMLParser):
    """Collect document ids, anchors (href + text), clickables, tabindexes."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.elements_total = 0
        self.doc_ids: set[str] = set()
        self.anchors: list[dict] = []
        self.clickables: list[dict] = []
        self.tabindexes: list[dict] = []
        self._a_open: dict | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple]) -> None:
        m = dict(attrs)
        self.elements_total += 1
        ident = m.get("id")
        if ident:
            self.doc_ids.add(ident)
        line = self.getpos()[0]
        ti = m.get("tabindex")
        if ti is not None:
            self.tabindexes.append({"tag": tag, "line": line,
                                    "tabindex": ti, "href": m.get("href")})
        if tag == "a":
            rec = {"line": line, "href": m.get("href"), "parts": []}
            self.anchors.append(rec)
            if self._a_open is None:
                self._a_open = rec
        if m.get("onclick") is not None:
            self.clickables.append({
                "tag": tag, "line": line, "role": m.get("role"),
                "tabindex": ti, "href": m.get("href")})

    def handle_startendtag(self, tag: str, attrs: list[tuple]) -> None:
        self.handle_starttag(tag, attrs)
        if tag == "a":
            self.handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        if self._a_open is not None:
            self._a_open["parts"].append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._a_open is not None:
            self._a_open["text"] = "".join(self._a_open.pop("parts")).strip()
            self._a_open = None

    def close(self) -> None:
        super().close()
        if self._a_open is not None:
            self._a_open["text"] = "".join(self._a_open.pop("parts")).strip()
            self._a_open = None


def audit_text(name: str, text: str) -> dict:
    p = _FocusParser()
    p.feed(text)
    p.close()
    findings: list[dict] = []
    advisories: list[dict] = []
    by_law = {law: 0 for law in LAW_KINDS}
    adv_by_law = {law: 0 for law in ADVISORY_KINDS}

    def fire(law: str, line: int, detail: str) -> None:
        findings.append({"file": name, "line": line, "law": law,
                         "kind": LAW_KINDS[law], "detail": detail})
        by_law[law] += 1

    for t in p.tabindexes:
        try:
            val = int(t["tabindex"])
        except ValueError:
            continue
        if val > 0:
            fire("K1", t["line"],
                 'tabindex="%s" > 0 reorders focus against DOM/source order'
                 % t["tabindex"])
        elif val == 0 and (t["tag"] in NATIVE_FOCUSABLE
                           or (t["tag"] == "a" and t["href"] is not None)):
            advisories.append({
                "file": name, "line": t["line"], "law": "A1",
                "kind": ADVISORY_KINDS["A1"],
                "detail": 'tabindex="0" on natively focusable <%s> — '
                          "already in the natural tab order" % t["tag"]})
            adv_by_law["A1"] += 1

    for c in p.clickables:
        native = c["tag"] in NATIVE_FOCUSABLE or (
            c["tag"] == "a" and c["href"] is not None)
        roled = c["role"] == "button" and c["tabindex"] == "0"
        if not native and not roled:
            fire("K2", c["line"],
                 '<%s> with onclick but no role="button" + tabindex="0" — '
                 "mouse-clickable, not keyboard-reachable" % c["tag"])

    for a in p.anchors:
        if a["href"] is None:
            fire("K3", a["line"],
                 "<a> without href — not focusable, not a link")

    skip_present = any(
        a.get("href") and a["href"].startswith("#")
        and a["href"][1:] in p.doc_ids
        and "skip" in (a.get("text") or "").lower()
        for a in p.anchors)
    if not skip_present:
        fire("K4", p.anchors[0]["line"] if p.anchors else 1,
             'no skip-nav anchor (<a href="#id"> with "skip" text resolving '
             "to an existing id) — WCAG 2.4.1 bypass blocks")

    findings.sort(key=lambda f: (f["file"], f["line"], f["law"]))
    advisories.sort(key=lambda a: (a["file"], a["line"], a["law"]))
    return {
        "schema": SCHEMA,
        "file": name,
        "elements_seen": p.elements_total,
        "anchors_seen": len(p.anchors),
        "by_law": by_law,
        "advisory_by_law": adv_by_law,
        "findings": findings,
        "advisories": advisories,
        "error": None,
    }


def _render_md(report: dict) -> str:
    fired = {k: v for k, v in report["by_law"].items() if v}
    lines = [
        "# Interactive-card keyboard focus-order audit (W354)",
        "",
        f"- schema: `{report['schema']}`",
        f"- file: `{report['file']}`",
        f"- elements seen: {report['elements_seen']} · anchors: "
        f"{report['anchors_seen']}",
        f"- **findings: {len(report['findings'])}**"
        + (f" ({', '.join(f'{k} x{v}' for k, v in fired.items())})"
           if fired else ""),
        f"- A1 redundant-tabindex advisories (rc-neutral): "
        f"{sum(report['advisory_by_law'].values())}",
        "",
        "Laws: positive tabindex anti-pattern (K1; laioutr.com/en/glossary/"
        "focus-order) · WCAG 2.4.3 focus order (greadme.com/blog/"
        "accessibility/how-to-use-tabindex-for-better-keyboard-navigation-"
        "complete-guide) · WCAG 2.1.1 keyboard reachability (K2/K3) · WCAG "
        "2.4.1 bypass blocks via skip-nav anchor (blog.equally.ai/developer-"
        "guide/bypass-blocks/; dockaccess.org/documentation/wcag-success-"
        "criteria/wcag241/).",
        "",
        "## Findings",
        "",
    ]
    if report["findings"]:
        lines += ["| line | law | kind | detail |", "|---|---|---|---|"]
        for f in report["findings"]:
            lines.append(f"| {f['line']} | {f['law']} | `{f['kind']}` "
                         f"| {f['detail']} |")
    else:
        lines.append("_No findings._")
    if report["advisories"]:
        lines += ["", "## Advisories (rc-neutral)", ""]
        for a in report["advisories"]:
            lines.append(f"- [{a['law']}] line {a['line']}: {a['detail']}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("html",
                    help="path to the synthetic project-card HTML file")
    ap.add_argument("--json", action="store_true",
                    help="print the machine report on stdout")
    ap.add_argument("--md", action="store_true",
                    help="emit reports/focus-order-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary")
    args = ap.parse_args(argv)

    hpath = Path(args.html)
    if not hpath.is_file():
        print(f"focus-order: file not found: {hpath}", file=sys.stderr)
        return 2
    try:
        text = hpath.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"focus-order: bad read: {exc}", file=sys.stderr)
        return 2

    report = audit_text(str(hpath), text)

    if args.md:
        out = REPO / "reports"
        out.mkdir(parents=True, exist_ok=True)
        (out / "focus-order-audit.md").write_text(
            _render_md(report), encoding="utf-8")
        (out / "focus-order-audit.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print(f"elements={report['elements_seen']} "
              f"anchors={report['anchors_seen']} "
              f"findings={len(report['findings'])} "
              f"advisories={len(report['advisories'])}")
        for f in report["findings"][:40]:
            print(f"  [{f['law']}] line {f['line']} {f['kind']}: {f['detail']}")

    return 1 if report["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
