#!/usr/bin/env python3
"""W184 — Deep-Dive dialog focus-trap parity checker (HTML -> MD/JSON).

Audits the STATIC markup contract a modal needs before any runtime behaviour
matters: a dialog surface that announces itself as modal, carries an accessible
name whose reference actually resolves, offers a named close control, and has
something focusable for the trap to land on. W182 `check_keyboard_parity.py`
owns the page-wide laws (unnamed controls, tabindex, Escape prose); this CLI
owns the dialog's own contract and the two focus hooks a static pass can only
ever report as advisories.

A dialog surface is any element with `role="dialog"`, `role="alertdialog"`,
`aria-modal="true"`, or a native `<dialog>`.

Laws — findings (rc=2):
  X1 no_dialog_found          fail-closed: the page declares no dialog surface,
                              so it cannot audit clean by having nothing to say.
  F1 aria_modal_missing       a non-native dialog surface without
                              `aria-modal="true"` (APG: the container needs
                              `aria-modal=true`). A native `<dialog>` is exempt:
                              `showModal()` supplies the modality.
  F2 dialog_role_missing      `aria-modal="true"` on an element that is neither
                              `role=dialog|alertdialog` nor a native `<dialog>`.
  F3 label_missing            neither `aria-labelledby` nor `aria-label`.
  F4 label_reference_dangling `aria-labelledby` references an id no element in
                              the same document declares (space-separated ids
                              are all resolved; every missing id is listed).
  F5 close_control_missing    no focusable descendant that reads as a close
                              control (`close|dismiss|cancel|exit` token in its
                              id, class, or accessible name, or `data-close` /
                              `data-dismiss`).
  F6 close_control_unnamed    a close-control candidate carries no accessible
                              name — the APG "visible close button" is useless
                              to a screen reader without one.
  F7 focusable_descendant_missing
                              no focusable descendant at all: the trap has
                              nowhere to put focus on open.

Advisories (rc-independent):
  A1 return_focus_hook_absent no return-focus evidence anywhere in the page's
                              own script text, inline `on*` handlers or
                              `data-*` values. ADVISORY because the drawer may
                              bind it in an external bundle this static pass
                              cannot read; W324/W335 own the runtime proof.
  A2 tab_trap_hook_absent     no `focusin` / `keydown` / Tab-trap evidence.
  A3 dialog_id_absent         the dialog has no `id`, so no trigger can point at
                              it with `aria-controls`.

Accessible name precedence: `aria-label` > `aria-labelledby` > own text >
`title` (same order as W182, so the two CLIs never disagree about a name). A
symbol-only name (`&times;`) counts as no name.

Exit codes: 0 clean / 2 findings / 1 bad args or unreadable input.
Schema: l3-portfolio/dialog-focus-trap/v1
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/dialog-focus-trap/v1"

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "source", "track", "wbr"}

CLOSE_TOKEN = re.compile(r"(?:^|[-_\s])(close|dismiss|cancel|exit)(?:$|[-_\s])", re.I)
CLOSE_ATTRS = ("data-close", "data-dismiss")

RETURN_FOCUS = re.compile(
    r"(activeElement|lastFocus|lastFocused|prevFocus|previousFocus|"
    r"returnFocus|restoreFocus|triggerFocus|focus\s*\()", re.I)
TRAP = re.compile(r"(focusin|keydown|\"Tab\"|'Tab'|keyCode\s*===?\s*9)", re.I)

FOCUSABLE_TAGS = {"button", "select", "textarea", "summary"}


class _Doc(HTMLParser):
    """Flat element list with parent links and accumulated text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.elements: list[dict] = []
        self.ids: set[str] = set()
        self.script_text: list[str] = []
        self.handler_text: list[str] = []
        self._stack: list[int] = []

    def _add(self, tag: str, attrs: list, self_closing: bool) -> None:
        a = {k.lower(): (v if v is not None else "") for k, v in attrs}
        parent = self._stack[-1] if self._stack else None
        el = {
            "index": len(self.elements),
            "tag": tag,
            "attrs": a,
            "line": self.getpos()[0],
            "parent": parent,
            "text": [],
        }
        self.elements.append(el)
        if a.get("id"):
            self.ids.add(a["id"])
        for k, v in a.items():
            if k.startswith("on"):
                # the attribute NAME is the evidence: an inline onkeydown is a
                # handler this pass can see even when its body is opaque
                self.handler_text.append(k + " " + v)
            elif k.startswith("data-"):
                self.handler_text.append(v)
        if not self_closing and tag not in VOID:
            self._stack.append(el["index"])

    def handle_starttag(self, tag: str, attrs: list) -> None:
        self._add(tag, attrs, False)

    def handle_startendtag(self, tag: str, attrs: list) -> None:
        self._add(tag, attrs, True)

    def handle_endtag(self, tag: str) -> None:
        for pos in range(len(self._stack) - 1, -1, -1):
            if self.elements[self._stack[pos]]["tag"] == tag:
                del self._stack[pos:]
                return

    def handle_data(self, data: str) -> None:
        if self._stack and self.elements[self._stack[-1]]["tag"] == "script":
            self.script_text.append(data)
        for idx in self._stack:
            self.elements[idx]["text"].append(data)


def parse(html: str) -> _Doc:
    doc = _Doc()
    doc.feed(html)
    doc.close()
    return doc


def accessible_name(el: dict) -> str | None:
    """Precedence aria-label > aria-labelledby > own text > title.

    A name made only of symbols/punctuation (`&times;`, `+`, `>>`) counts as NO
    name: "×" is not an announcement a screen-reader user can act on, and the
    APG close button must be nameable. Any alphanumeric character makes a name.
    """
    a = el["attrs"]
    for key in ("aria-label", "aria-labelledby", "title"):
        value = a.get(key, "").strip()
        if value and any(c.isalnum() for c in value):
            return value
    text = " ".join("".join(el["text"]).split())
    return text if any(c.isalnum() for c in text) else None


def _hidden_chain(doc: _Doc, el: dict) -> bool:
    idx = el["index"]
    while idx is not None:
        a = doc.elements[idx]["attrs"]
        if a.get("aria-hidden", "").strip().lower() == "true" or "inert" in a:
            return True
        idx = doc.elements[idx]["parent"]
    return False


def is_focusable(doc: _Doc, el: dict) -> bool:
    a = el["attrs"]
    tag = el["tag"]
    if "disabled" in a or _hidden_chain(doc, el):
        return False
    if tag == "a":
        return "href" in a
    if tag == "input":
        return a.get("type", "").lower() != "hidden"
    if tag in FOCUSABLE_TAGS:
        return True
    if tag in ("video", "audio"):
        return "controls" in a
    ti = a.get("tabindex", "").strip()
    if ti:
        try:
            return int(ti) >= 0
        except ValueError:
            return False
    if "contenteditable" in a:
        return a.get("contenteditable", "").strip().lower() in ("", "true")
    return False


def is_close_control(el: dict) -> bool:
    a = el["attrs"]
    if any(k in a for k in CLOSE_ATTRS):
        return True
    haystack = " ".join(
        [a.get("id", ""), a.get("class", ""), accessible_name(el) or ""]
    )
    return bool(CLOSE_TOKEN.search(haystack))


def is_dialog_surface(el: dict) -> bool:
    a = el["attrs"]
    role = a.get("role", "").strip().lower()
    return (
        role in ("dialog", "alertdialog")
        or a.get("aria-modal", "").strip().lower() == "true"
        or el["tag"] == "dialog"
    )


def descendants(doc: _Doc, root: dict) -> list[dict]:
    children: dict[int, list[dict]] = {}
    for el in doc.elements:
        if el["parent"] is not None:
            children.setdefault(el["parent"], []).append(el)
    out: list[dict] = []
    stack = [root["index"]]
    while stack:
        for el in children.get(stack.pop(), ()):
            out.append(el)
            stack.append(el["index"])
    return out


def audit_page(name: str, html: str) -> dict:
    doc = parse(html)
    surfaces = [el for el in doc.elements if is_dialog_surface(el)]
    findings: list[dict] = []
    advisories: list[dict] = []
    rows: list[dict] = []

    if not surfaces:
        findings.append({
            "law": "X1", "dialog": -1, "line": 0,
            "detail": "no dialog surface declared in the document",
        })

    hooks = " ".join(doc.script_text + doc.handler_text)
    if not RETURN_FOCUS.search(hooks):
        advisories.append({
            "law": "A1", "dialog": -1, "line": 0,
            "detail": "no return-focus evidence (activeElement / lastFocus / focus()) "
                      "in page script, inline handlers or data-* values",
        })
    if not TRAP.search(hooks):
        advisories.append({
            "law": "A2", "dialog": -1, "line": 0,
            "detail": "no tab-trap evidence (focusin / keydown / Tab) in page script, "
                      "inline handlers or data-* values",
        })

    for d_index, el in enumerate(surfaces):
        a = el["attrs"]
        role = a.get("role", "").strip().lower()
        modal = a.get("aria-modal", "").strip().lower()
        labelledby = a.get("aria-labelledby", "").strip()
        aria_label = a.get("aria-label", "").strip()
        kids = descendants(doc, el)
        focusables = [k for k in kids if is_focusable(doc, k)]
        closes = [k for k in focusables if is_close_control(k)]
        unnamed = [k for k in closes if not accessible_name(k)]

        rows.append({
            "index": d_index,
            "tag": el["tag"],
            "id": a.get("id", ""),
            "role": role,
            "aria_modal": modal,
            "labelled_by": labelledby,
            "aria_label": aria_label,
            "line": el["line"],
            "focusable_descendants": len(focusables),
            "close_controls": len(closes),
        })

        def add(law: str, detail: str) -> None:
            findings.append({"law": law, "dialog": d_index, "line": el["line"],
                             "detail": detail})

        if modal != "true" and el["tag"] != "dialog":
            # a native <dialog> opened with showModal() is modal without the
            # attribute; an attribute-only surface must declare it (APG).
            add("F1", "dialog surface lacks aria-modal=\"true\" (role=%s)" % (role or "-"))
        if role not in ("dialog", "alertdialog") and el["tag"] != "dialog":
            add("F2", "aria-modal on a <%s> that is neither role=dialog nor <dialog>"
                % el["tag"])
        if not labelledby and not aria_label:
            add("F3", "dialog has neither aria-labelledby nor aria-label")
        if labelledby:
            missing = [i for i in labelledby.split() if i not in doc.ids]
            if missing:
                add("F4", "aria-labelledby references id(s) not declared in this "
                          "document: %s" % ", ".join(missing))
        if not closes:
            add("F5", "no focusable close control inside the dialog")
        if unnamed:
            add("F6", "%d close control(s) without an accessible name: %s"
                % (len(unnamed), ", ".join("<%s line %d>" % (k["tag"], k["line"])
                                           for k in unnamed)))
        if not focusables:
            add("F7", "dialog has no focusable descendant")
        if not a.get("id"):
            advisories.append({
                "law": "A3", "dialog": d_index, "line": el["line"],
                "detail": "dialog has no id, so no trigger can reference it via aria-controls",
            })

    findings.sort(key=lambda f: (f["law"], f["dialog"], f["line"]))
    advisories.sort(key=lambda x: (x["law"], x["dialog"], x["line"]))
    return {
        "file": name,
        "dialogs": len(surfaces),
        "rows": rows,
        "findings": findings,
        "advisories": advisories,
    }


def build_report(pages: list[dict]) -> dict:
    findings = [dict(f, file=p["file"]) for p in pages for f in p["findings"]]
    advisories = [dict(x, file=p["file"]) for p in pages for x in p["advisories"]]
    by_law: dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    return {
        "schema": SCHEMA,
        "pages": len(pages),
        "dialogs": sum(p["dialogs"] for p in pages),
        "findings_total": len(findings),
        "advisories_total": len(advisories),
        "by_law": dict(sorted(by_law.items())),
        "page_reports": pages,
        "findings": findings,
        "advisories": advisories,
    }


def render_md(report: dict) -> str:
    out = ["# Dialog focus-trap parity audit (W184)", ""]
    out.append(
        "Schema `%s` — pages=%d dialogs=%d findings=%d advisories=%d by_law=%s"
        % (report["schema"], report["pages"], report["dialogs"],
           report["findings_total"], report["advisories_total"],
           json.dumps(report["by_law"]))
    )
    out.append("")
    for page in report["page_reports"]:
        out.append("## %s" % page["file"])
        out.append("")
        if page["rows"]:
            out.append("| # | tag | id | role | aria-modal | labelledby | focusables | close | line |")
            out.append("|---|---|---|---|---|---|---|---|---|")
            for r in page["rows"]:
                out.append(
                    "| %d | %s | %s | %s | %s | %s | %d | %d | %d |"
                    % (r["index"], r["tag"], r["id"] or "-", r["role"] or "-",
                       r["aria_modal"] or "-", r["labelled_by"] or r["aria_label"] or "-",
                       r["focusable_descendants"], r["close_controls"], r["line"])
                )
            out.append("")
        else:
            out.append("_no dialog surface_")
            out.append("")
    if report["findings"]:
        out.append("## Findings")
        out.append("")
        for f in report["findings"]:
            out.append("- `%s` %s dialog %d (line %d) — %s"
                       % (f["law"], f["file"], f["dialog"], f["line"], f["detail"]))
        out.append("")
    if report["advisories"]:
        out.append("## Advisories")
        out.append("")
        for x in report["advisories"]:
            out.append("- `%s` %s dialog %d (line %d) — %s"
                       % (x["law"], x["file"], x["dialog"], x["line"], x["detail"]))
        out.append("")
    return "\n".join(out) + "\n"


def _expand(paths: list[str]) -> list[Path]:
    out: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            out.extend(sorted(p.rglob("*.html")))
        else:
            out.append(p)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("inputs", nargs="+", help="HTML files or directories")
    ap.add_argument("--json", dest="json_out", default=None)
    ap.add_argument("--md", dest="md_out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    files = _expand(args.inputs)
    missing = [str(p) for p in files if not p.is_file()]
    if missing or not files:
        print("error: unreadable input: %s" % (", ".join(missing) or "no HTML files"),
              file=sys.stderr)
        return 1

    pages = []
    for p in files:
        try:
            html = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            print("error: %s: %s" % (p, exc), file=sys.stderr)
            return 1
        pages.append(audit_page(p.name, html))

    report = build_report(pages)
    md = render_md(report)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if not args.quiet:
        sys.stdout.write(md)
    return 2 if report["findings_total"] else 0


if __name__ == "__main__":
    sys.exit(main())
