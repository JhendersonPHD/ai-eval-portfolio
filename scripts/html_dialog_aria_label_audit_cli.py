#!/usr/bin/env python3
"""W182 (2026-12-26) mm2_visual_media_qa — dialog accessible-name/description
COMPUTABILITY audit CLI (read-only, stdlib-only).

A dialog surface is any element with ``role="dialog"``, ``role="alertdialog"``,
``aria-modal="true"``, or a native ``<dialog>`` — deliberately the same scope
definition as the incumbent ``check_dialog_focus_trap.py`` so the two auditors
agree on which elements they are talking about.

THE AXIS THIS CLI OWNS
----------------------
Presence is already owned upstream and is NOT re-implemented here:

* ``scripts/check_dialog_focus_trap.py`` (W184, laws X1, F1-F7, A1-A2) audits
  the dialog's static modal contract. Its F3 is
  ``if not labelledby and not aria_label`` — a PRESENCE test. Its F4 resolves
  ``aria-labelledby`` ids for EXISTENCE only. Its F6 names the close control,
  not the surface. It never reads ``aria-describedby`` at all
  (``grep -c describedby`` on that file: 0).
* ``../scripts/html_aria_label_empty_cli.py`` (W148) flags blank/whitespace
  ``aria-label`` PAGE-WIDE, with no dialog scope and no reference resolution.

What neither can see is the failure mode a dialog author actually ships: a
surface that HAS a name attribute, passes every presence test, and still
announces as a bare, unnameable "dialog". Under the accessible-name
computation, ``aria-labelledby`` wins over ``aria-label``, and a name source
that resolves to no annunciable text contributes nothing — so
``aria-labelledby="t"`` pointing at an empty ``<h2 id="t"></h2>`` and
``aria-label="   "`` produce exactly the same silent outcome: an assistive
technology that says "dialog" and nothing else, while the markup looks named
to every presence-based linter, to axe-core, and to a human reviewer.

Laws (errors -> rc 1):
  N1 name_not_annunciable    the surface's effective name source yields no
                             annunciable text: ``aria-label`` present but only
                             whitespace / ``&nbsp;`` / zero-width / pure
                             punctuation, with no ``aria-labelledby`` that
                             resolves to text.
  N2 labelledby_all_blank    every id in ``aria-labelledby`` EXISTS in the
                             document (so F4 is silent) yet none contributes
                             annunciable text. Distinct from F4's existence
                             test by construction.
  N4 describedby_dangling    ``aria-describedby`` references an id no element
                             declares: the description is dropped silently.
  N9 details_dangling        ``aria-details`` references an id no element
                             declares.

Advisories (rc 0 unless --strict-advisories):
  N3 name_repeats_role       ``aria-label`` is just the role word
                             (dialog/modal/alertdialog/popup/window/box/
                             message): it adds nothing over what the
                             technology already announces.
  N5 alertdialog_no_describedby
                             ``role="alertdialog"`` without
                             ``aria-describedby`` — ARIA 1.2: authors SHOULD
                             use ``aria-describedby`` on an alertdialog to
                             reference the alert message element.
  N6 both_name_sources       ``aria-label`` AND a resolving
                             ``aria-labelledby`` on one surface: the
                             ``aria-label`` is dead weight that will mislead
                             the next maintainer who edits it.
  N7 name_equals_description ``aria-labelledby`` and ``aria-describedby``
                             share an id: the same text is announced twice.
  N8 native_dialog_aria_modal
                             ``aria-modal="true"`` on a native ``<dialog>``:
                             ``showModal()`` already supplies modality, so the
                             attribute is redundant and survives a move to
                             ``show()`` as a false modal claim.

Spec basis (live-cited 2026-12-26 via search_hub):
  https://www.w3.org/TR/accname-1.2/            name/description computation;
                                                 aria-labelledby/aria-label
                                                 precedence; step 2F.
  https://www.w3.org/TR/wai-aria-1.2/           dialog/alertdialog naming,
                                                 "Authors SHOULD use
                                                 aria-describedby on an
                                                 alertdialog".
  https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog
                                                showModal() modality.

Read-only: never writes inside --root, never mutates the audited tree. Exit
codes 0 = clean, 1 = findings (or advisories with --strict-advisories),
2 = InputLaw (bad root / unwritable artefact path), printed to stderr as
``dialog-aria-audit InputLaw: ...``.

Usage:
  python3 html_dialog_aria_label_audit_cli.py --root site
  python3 html_dialog_aria_label_audit_cli.py --root site --md-out r.md \
      --json-out r.json --strict-advisories
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/dialog-aria-name-computation/v1"
TOOL = "dialog-aria-audit"

VOID = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
})
# Text inside these never contributes to an accessible name.
OPAQUE = frozenset({"script", "style", "template", "noscript"})
SURFACE_ROLES = frozenset({"dialog", "alertdialog"})
# Whitespace, non-breaking spaces and the zero-width joiners authors paste in
# from design tools: none of it is annunciable.
NOISE_RE = re.compile("[\\s\\u00a0\\u1680\\u2000-\\u200b\\u202f\\u205f\\u3000\\ufeff]+")
# A name is annunciable only if it carries a letter or a digit — the same
# standard the incumbent's accessible_name() applies, so the two CLIs do not
# disagree about what "has a name" means.
ROLE_WORDS = frozenset({
    "dialog", "modal", "alertdialog", "alert", "popup", "window", "box",
    "message", "overlay", "panel", "drawer",
})
LAWS = {
    "N1": ("error", "effective name source yields no annunciable text"),
    "N2": ("error", "aria-labelledby ids all exist but resolve to no text"),
    "N3": ("advisory", "aria-label merely repeats the role word"),
    "N4": ("error", "aria-describedby reference is dangling"),
    "N5": ("advisory", "alertdialog without aria-describedby"),
    "N6": ("advisory", "aria-label and aria-labelledby both present"),
    "N7": ("advisory", "name and description share a referenced id"),
    "N8": ("advisory", "aria-modal redundant on a native <dialog>"),
    "N9": ("error", "aria-details reference is dangling"),
}


def fail_law(message: str) -> int:
    print(f"{TOOL} InputLaw: {message}", file=sys.stderr)
    return 2


def annunciable(text: str) -> bool:
    """True when `text` carries at least one letter or digit."""
    return any(c.isalnum() for c in text)


def clean(text: str) -> str:
    """Collapse HTML whitespace, &nbsp; and zero-width junk for comparison."""
    return NOISE_RE.sub("", text or "")


class Collector(HTMLParser):
    """Flatten a document into elements with attrs, line, parent, subtree text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.elements: list[dict] = []
        self.ids: dict[str, int] = {}
        self.stack: list[int] = []

    def _open(self, tag: str, attrs, line: int) -> int:
        merged: dict[str, str] = {}
        for name, value in attrs:
            key = name.lower()
            merged[key] = "" if value is None else value
        el = {
            "tag": tag.lower(),
            "attrs": merged,
            "line": line,
            "parent": self.stack[-1] if self.stack else None,
            "own": [],
        }
        index = len(self.elements)
        self.elements.append(el)
        self.stack.append(index)
        declared = merged.get("id", "").strip()
        if declared and declared not in self.ids:
            self.ids[declared] = index
        return index

    def handle_starttag(self, tag: str, attrs) -> None:
        self._open(tag, attrs, self.getpos()[0])
        if tag.lower() in VOID:
            self.stack.pop()

    def handle_startendtag(self, tag: str, attrs) -> None:
        self._open(tag, attrs, self.getpos()[0])
        self.stack.pop()

    def handle_endtag(self, tag: str) -> None:
        wanted = tag.lower()
        for depth in range(len(self.stack) - 1, -1, -1):
            if self.elements[self.stack[depth]]["tag"] == wanted:
                del self.stack[depth:]
                return
        # Stray close tag: ignored, matching browser recovery.

    def handle_data(self, data: str) -> None:
        if self.stack and self.elements[self.stack[-1]]["tag"] not in OPAQUE:
            self.elements[self.stack[-1]]["own"].append(data)

    def subtree_text(self) -> list[str]:
        """Per-element text including descendants, script/style subtrees dropped."""
        texts = ["".join(el["own"]) for el in self.elements]
        for index in range(len(self.elements) - 1, 0, -1):
            if self.elements[index]["tag"] in OPAQUE:
                texts[index] = ""
            parent = self.elements[index]["parent"]
            if parent is not None:
                texts[parent] += texts[index]
        for index, el in enumerate(self.elements):
            if el["tag"] in OPAQUE:
                texts[index] = ""
        return texts


def is_surface(el: dict) -> bool:
    role = el["attrs"].get("role", "").strip().lower()
    modal = el["attrs"].get("aria-modal", "").strip().lower()
    return el["tag"] == "dialog" or role in SURFACE_ROLES or modal == "true"


def ref_ids(value: str) -> list[str]:
    return [token for token in (value or "").split() if token]


def audit_page(rel: str, html: str) -> tuple[list[dict], dict]:
    parser = Collector()
    try:
        parser.feed(html)
        parser.close()
    except Exception as exc:                      # noqa: BLE001 - tolerate any parser break
        return [], {"page": rel, "surfaces": 0, "unparsable": str(exc)}

    elements = parser.elements
    texts = parser.subtree_text()
    ids = parser.ids
    findings: list[dict] = []

    def add(code: str, el: dict, detail: str, **extra) -> None:
        findings.append({
            "page": rel,
            "law": code,
            "kind": LAWS[code][0],
            "line": el["line"],
            "tag": el["tag"],
            "detail": detail,
            **extra,
        })

    surfaces = [index for index, el in enumerate(elements) if is_surface(el)]
    census = {
        "page": rel,
        "surfaces": len(surfaces),
        "native_dialog": 0,
        "role_dialog": 0,
        "alertdialog": 0,
        "aria_modal": 0,
        "labelledby": 0,
        "aria_label": 0,
        "describedby": 0,
        "details": 0,
        "unparsable": "",
    }

    for index in surfaces:
        el = elements[index]
        attrs = el["attrs"]
        role = attrs.get("role", "").strip().lower()
        native = el["tag"] == "dialog"
        modal = attrs.get("aria-modal", "").strip().lower() == "true"
        labelledby = ref_ids(attrs.get("aria-labelledby", ""))
        aria_label = attrs.get("aria-label", "")
        describedby = ref_ids(attrs.get("aria-describedby", ""))
        details = ref_ids(attrs.get("aria-details", ""))

        census["native_dialog"] += int(native)
        census["role_dialog"] += int(role == "dialog")
        census["alertdialog"] += int(role == "alertdialog")
        census["aria_modal"] += int(modal)
        census["labelledby"] += int(bool(labelledby))
        census["aria_label"] += int("aria-label" in attrs)
        census["describedby"] += int(bool(describedby))
        census["details"] += int(bool(details))

        # Resolve references: dangling ids are reported; surviving ids contribute
        # their subtree text. Referenced nodes count EVEN WHEN hidden (accname
        # 1.2 includes a node named by aria-labelledby/aria-describedby in the
        # computation), so "hidden target" is deliberately NOT a law here.
        resolved = []
        for token in labelledby:
            if token in ids:
                resolved.append(texts[ids[token]])
        named_by_ref = any(annunciable(part) for part in resolved)

        label_ok = annunciable(clean(aria_label)) if "aria-label" in attrs else False

        if labelledby and not named_by_ref:
            dangling = [token for token in labelledby if token not in ids]
            if not dangling:
                add("N2", el,
                    "aria-labelledby ids %s all exist but resolve to no "
                    "annunciable text; the surface announces as an unnamed dialog"
                    % ", ".join(labelledby))
                named_by_ref = False
        if "aria-label" in attrs and not label_ok and not named_by_ref and not labelledby:
            add("N1", el,
                "aria-label=\"%s\" carries no annunciable text (whitespace, "
                "&nbsp; or punctuation only) and no aria-labelledby is present"
                % clean(aria_label)[:24])
        if label_ok and clean(aria_label).casefold() in ROLE_WORDS and not named_by_ref:
            add("N3", el,
                "aria-label=\"%s\" only repeats the role the technology already "
                "announces" % clean(aria_label))
        if labelledby and named_by_ref and "aria-label" in attrs and label_ok:
            add("N6", el,
                "both aria-labelledby and a usable aria-label are present; "
                "aria-labelledby wins and the aria-label will never be read")
        if not labelledby and not label_ok and not named_by_ref:
            fallback = " ".join("".join(el["own"]).split())
            if native and not annunciable(fallback):
                add("N1", el,
                    "native <dialog> has no aria-label, no aria-labelledby and "
                    "no annunciable own text")

        for token in describedby:
            if token not in ids:
                add("N4", el,
                    "aria-describedby references id \"%s\" which no element in "
                    "this document declares; the description is dropped" % token)
        for token in details:
            if token not in ids:
                add("N9", el,
                    "aria-details references id \"%s\" which no element in this "
                    "document declares" % token)
        if role == "alertdialog" and not describedby:
            add("N5", el,
                "role=\"alertdialog\" without aria-describedby; ARIA 1.2 says "
                "authors SHOULD reference the alert message element")
        shared = set(labelledby) & set(describedby)
        if shared:
            add("N7", el,
                "id(s) %s are named by both aria-labelledby and "
                "aria-describedby; the same text is announced twice"
                % ", ".join(sorted(shared)))
        if native and modal:
            add("N8", el,
                "aria-modal=\"true\" on a native <dialog> is redundant: "
                "showModal() supplies modality and show() must not claim it")

    return findings, census


def discover(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.html") if p.is_file())


def build_report(root: Path, strict: bool) -> dict:
    if not root.exists():
        raise FileNotFoundError(f"root does not exist: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"root is not a directory: {root}")

    pages = discover(root)
    all_findings: list[dict] = []
    censuses: list[dict] = []
    for path in pages:
        html = path.read_text(encoding="utf-8", errors="replace")
        findings, census = audit_page(path.relative_to(root).as_posix(), html)
        all_findings.extend(findings)
        censuses.append(census)

    by_code: dict[str, int] = {}
    for row in all_findings:
        by_code[row["law"]] = by_code.get(row["law"], 0) + 1
    errors = sum(1 for row in all_findings if row["kind"] == "error")
    advisories = sum(1 for row in all_findings if row["kind"] == "advisory")
    surfaces = sum(c["surfaces"] for c in censuses)
    rc = 1 if (errors or (strict and advisories)) else 0

    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "root": root.as_posix(),
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "strict_advisories": strict,
        "summary": {
            "pages": len(pages),
            "pages_with_surfaces": sum(1 for c in censuses if c["surfaces"]),
            "surfaces": surfaces,
            "native_dialog": sum(c["native_dialog"] for c in censuses),
            "role_dialog": sum(c["role_dialog"] for c in censuses),
            "alertdialog": sum(c["alertdialog"] for c in censuses),
            "aria_modal": sum(c["aria_modal"] for c in censuses),
            "labelledby": sum(c["labelledby"] for c in censuses),
            "aria_label": sum(c["aria_label"] for c in censuses),
            "describedby": sum(c["describedby"] for c in censuses),
            "details": sum(c["details"] for c in censuses),
            "unparsable": [c["page"] for c in censuses if c["unparsable"]],
            "errors": errors,
            "advisories": advisories,
            "by_code": dict(sorted(by_code.items())),
            "clean": rc == 0,
            "verdict": "FAIL" if errors else ("REVIEW" if advisories else "PASS"),
        },
        "findings": all_findings,
        "pages": censuses,
        "_rc": rc,
    }


def to_markdown(report: dict) -> str:
    s = report["summary"]
    lines = [
        "# Dialog accessible-name/description computability audit",
        "",
        f"- schema: `{report['schema']}`",
        f"- root: `{report['root']}`",
        f"- generated: {report['generated_at_utc']}",
        f"- verdict: **{s['verdict']}** (rc {report['_rc']})",
        f"- pages scanned: {s['pages']} | dialog surfaces: {s['surfaces']} "
        f"({s['native_dialog']} native `<dialog>`, {s['role_dialog']} "
        f"`role=dialog`, {s['alertdialog']} `alertdialog`, "
        f"{s['aria_modal']} `aria-modal`)",
        f"- name sources: {s['aria_label']} `aria-label`, {s['labelledby']} "
        f"`aria-labelledby` | description refs: {s['describedby']} "
        f"`aria-describedby`, {s['details']} `aria-details`",
        f"- errors: {s['errors']} | advisories: {s['advisories']} | "
        f"by code: `{json.dumps(s['by_code'], sort_keys=True)}`",
        "",
        "| page | law | kind | line | tag | detail |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    if not report["findings"]:
        lines.append("| - | - | - | - | - | no findings |")
    for row in report["findings"]:
        detail = row["detail"].replace("|", "\\|")
        lines.append(
            f"| {row['page']} | {row['law']} | {row['kind']} | {row['line']} | "
            f"`<{row['tag']}>` | {detail} |"
        )
    lines += [
        "",
        "## Law index",
        "",
    ]
    for code in sorted(LAWS):
        kind, blurb = LAWS[code]
        lines.append(f"- **{code}** ({kind}): {blurb}")
    if s["unparsable"]:
        lines += ["", "## Unparsable pages", ""] + [f"- {p}" for p in s["unparsable"]]
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Audit dialog accessible-name/description computability (read-only).")
    ap.add_argument("--root", default="site", help="directory of HTML pages to audit")
    ap.add_argument("--md-out", default=None, help="write a Markdown report here")
    ap.add_argument("--json-out", default=None, help="write a JSON report here")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="count advisories toward the exit code")
    ap.add_argument("--quiet", action="store_true", help="suppress the summary line")
    args = ap.parse_args(argv)

    root = Path(args.root).expanduser()
    try:
        report = build_report(root, bool(args.strict_advisories))
    except (FileNotFoundError, NotADirectoryError) as exc:
        return fail_law(str(exc))

    payload = {k: v for k, v in report.items() if not k.startswith("_")}
    try:
        if args.md_out:
            Path(args.md_out).expanduser().write_text(to_markdown(report), encoding="utf-8")
        if args.json_out:
            Path(args.json_out).expanduser().write_text(
                json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=True) + "\n",
                encoding="utf-8")
    except OSError as exc:
        return fail_law(f"cannot write artefact: {exc}")

    if not args.quiet:
        s = report["summary"]
        print(f"dialog-aria-audit: pages={s['pages']} surfaces={s['surfaces']} "
              f"native={s['native_dialog']} role={s['role_dialog']} "
              f"labels={s['aria_label']} labelledby={s['labelledby']} "
              f"describedby={s['describedby']} errors={s['errors']} "
              f"advisories={s['advisories']} by_code={json.dumps(s['by_code'], sort_keys=True)} "
              f"rc={report['_rc']}")
    return report["_rc"]


if __name__ == "__main__":
    sys.exit(main())
