#!/usr/bin/env python3
"""W184 (2026-12-25) mm2_visual_media_qa — HTML <output> for-binding lint CLI
(read-only, stdlib-only).

THE AXIS THIS CLI OWNS
----------------------
`<output>` is the only HTML element whose *content* the browser rewrites: it is
a live result field. Two contracts make that work, and both are invisible at
runtime — a violation degrades silently, no console error:

1. The `for` attribute is an IDREF list naming the elements whose current
   value drives the result. A token that dangles names nothing; a `for=""`
   binds zero elements; a token on a non-labelable element is ignored. The
   attribute uses element IDs, NOT name values (whatwg/html#3312), so the
   plausible-looking `for="qty"` copied from a labelled input is a silent
   no-op whenever the input carries no matching id.
2. The content model forbids any interactive-content descendant and any
   descendant with a `tabindex`. Browsers ignore both rules and render
   perfectly — the page ships a result field you can tab into and click,
   which every AT expects to be a read-only live region.

Related live consequences: an `<output>` outside any form is NOT
form-associated, so the omitted-`for` default resolves to nothing and
`form.reset()` never updates it — the number shown is frozen at whatever JS
last wrote; and `<output>` is labelable and resetable but NOT submittable,
so a `name=` on it never posts a value.

No incumbent owns this axis. The label CLIs
(`../scripts/html_form_label_for_lint_cli.py:187`,
`../scripts/html_form_label_for_audit_cli.py`, 812/700 lines) audit
`label[for] -> LABELABLE_TAGS`, where `output` appears only as a valid
TARGET; neither reads the output element's own `for`, its content model, or
its form association. `../scripts/html_dup_id_audit_cli.py` owns duplicate
ids page-wide (schema `l3-portfolio/dup-id/v1`) and never inspects output.
`grep -rl "output.*for\b" ../scripts` finds no auditor of this attribute.

Spec basis (live-cited 2026-12-25 via search_hub web search; the fetch-url
tier returned empty bodies that day, so wording is paraphrased from the
result snippets, quoted from the WHATWG output-element section and MDN):
  https://html.spec.whatwg.org/multipage/forms.html#the-output-element
      for = list of IDs of labelable elements (NOT names); when omitted the
      default is the labelable descendants of the form owner; content model:
      "no interactive content descendant and no descendant with the tabindex
      attribute specified"; listed, labelable, resetable, submittable=false.
  https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/output
      "a container for output from the user"; for accepts element ids only.
  https://matthiasott.com/notes/the-output-element
      `output` works without a form, but then it is NOT form-associated, so
      the default `for` list is empty and reset() never touches it.
  https://github.com/whatwg/html/issues/3312
      for references ids, not names — the recurring author confusion.
  https://www.w3.org/TR/html-aria/
      output's implicit ARIA role is `status`: a live announcement; overriding
      the role, aria-live="off" or aria-hidden="true" silences it.
  https://web-design-weekly.com/2014-10-02/hidden-form-fields-accessibility/
      label/for and id binding pitfalls in forms.

Laws (errors -> rc 1):
  O1 dangling_for_token       a `for` token matches no element id in the page:
                              the result never receives that input's value.
  O2 for_present_but_empty    `for` is present but empty/whitespace: zero
                              bindings — distinct from omitting `for`, which
                              selects the form owner's labelables by default.
  O3 interactive_or_tabindex  the output has an interactive-content descendant
                              (a[href], button, input, select, textarea,
                              iframe, video/audio[controls], ...) or a
                              descendant carrying tabindex: both are forbidden
                              by the content model.

Advisories (rc 0 unless --strict-advisories):
  O4 nonlabelable_for_target  a token resolves to an element that exists but
                              is not labelable (labelable = button, input,
                              meter, output, progress, select, textarea;
                              form-associated custom elements are excluded —
                              the spec list predates them, treat as target at
                              your own risk): browsers ignore the token.
  O5 no_form_owner            not form-associated (no valid `form=` attr, no
                              ancestor form): the omitted-for default is the
                              empty set and reset() never updates the field.
  O6 aria_muted               role override, aria-live="off" or
                              aria-hidden="true": the implicit role=status
                              live announcement is silenced.
  O7 named_but_not_submittable `name` on an output: labelable/resetable yes,
                              submittable NO — the value never reaches the
                              submission dataset; name is id-like only.
  O8 duplicate_for_token      the same id appears twice in one for list.

Read-only: never writes inside --root (artefact paths under --root are
rejected). Exit codes 0 = clean, 1 = findings (or advisories with
--strict-advisories), 2 = InputLaw (bad root / unwritable artefact path),
printed to stderr as `output-for-lint InputLaw: ...`.

Usage:
  python3 html_output_for_binding_lint_cli.py --root site
  python3 html_output_for_binding_lint_cli.py --root site --md-out r.md \
      --json-out r.json --strict-advisories
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/html-output-for-binding/v1"
TOOL = "output-for-lint"

VOID = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
})
# Rawtext/RCDATA: children come through as data, never as elements.
OPAQUE = frozenset({"script", "style", "template", "noscript"})
# Spec "labelable elements" (forms.html#labels). form-associated custom
# elements are deliberately NOT here — see the O4 blurb.
LABELABLE = frozenset({"button", "input", "meter", "output", "progress",
                       "select", "textarea"})
# Interactive content, minus the attribute conditions handled separately.
INTERACTIVE_TAGS = frozenset({"button", "input", "select", "textarea",
                              "iframe", "object", "embed", "details", "label",
                              "menu", "script"})


def interactive_descendant(el: dict) -> str | None:
    """Why this descendant violates the output content model, or None."""
    tag, attrs = el["tag"], el["attrs"]
    if "tabindex" in attrs:
        return f"descendant <{tag}> carries a tabindex attribute"
    if tag in INTERACTIVE_TAGS:
        if tag == "input" and attrs.get("type", "").lower() == "hidden":
            return None      # a hidden input is not interactive content
        if tag == "script" and attrs.get("type", "").lower() in \
                ("application/json", "text/plain"):
            return None      # non-executable script: a data island, inert
        return f"interactive content descendant <{tag}>"
    if tag == "a" and "href" in attrs:
        return "interactive content descendant <a href>"
    if tag in ("audio", "video") and "controls" in attrs:
        return f"interactive content descendant <{tag} controls>"
    if tag == "img" and "usemap" in attrs:
        return "interactive content descendant <img usemap>"
    if tag == "link" and "href" in attrs:
        return "interactive content descendant <link href>"
    return None


LAWS = {
    "O1": ("error", "output@for names an id that does not exist in the page"),
    "O2": ("error", "output@for is present but empty: zero bindings"),
    "O3": ("error", "output has an interactive/tabindex descendant"),
    "O4": ("advisory", "output@for token targets a non-labelable element"),
    "O5": ("advisory", "output is not form-associated: default for is empty"),
    "O6": ("advisory", "output's implicit role=status is muted by attrs"),
    "O7": ("advisory", "output has name but is not submittable"),
    "O8": ("advisory", "duplicate id in one output@for list"),
}


def fail_law(message: str) -> int:
    print(f"{TOOL} InputLaw: {message}", file=sys.stderr)
    return 2


class Collector(HTMLParser):
    """Flatten a document into elements with attrs, line, parent."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.elements: list[dict] = []
        self.stack: list[int] = []

    def _open(self, tag: str, attrs, line: int) -> int:
        merged: dict[str, str] = {}
        for name, value in attrs:
            key = name.lower()
            merged[key] = "" if value is None else value
        el = {"tag": tag.lower(), "attrs": merged, "line": line,
              "parent": self.stack[-1] if self.stack else None}
        index = len(self.elements)
        self.elements.append(el)
        self.stack.append(index)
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


def token_detail(tokens: list[str]) -> str:
    shown = ", ".join(f'"{t}"' for t in tokens[:4])
    if len(tokens) > 4:
        shown += f", ... (+{len(tokens) - 4} more)"
    return f"for={shown}"


def audit_page(rel: str, html: str) -> tuple[list[dict], dict]:
    parser = Collector()
    try:
        parser.feed(html)
        parser.close()
    except Exception as exc:                      # noqa: BLE001 - any parser break
        return [], {"page": rel, "outputs": 0, "with_for": 0, "tokens": 0,
                    "form_associated": 0, "named": 0, "aria_muted": 0,
                    "unparsable": str(exc)}

    elements = parser.elements
    ids: dict[str, int] = {}
    for index, el in enumerate(elements):
        value = el["attrs"].get("id", "").strip()
        if value and value not in ids:            # dup ids -> dup-id audit
            ids[value] = index
    children: dict[int, list[int]] = {}
    for index, el in enumerate(elements):
        parent = el["parent"]
        if parent is not None:
            children.setdefault(parent, []).append(index)

    findings: list[dict] = []

    def add(code: str, el: dict, detail: str, **extra) -> None:
        findings.append({"page": rel, "law": code, "kind": LAWS[code][0],
                         "line": el["line"], "tag": el["tag"],
                         "detail": detail, **extra})

    def ancestors(index: int):
        seen = set()
        walk = elements[index]["parent"]
        while walk is not None and walk not in seen:
            seen.add(walk)
            yield walk
            walk = elements[walk]["parent"]

    census = {"page": rel, "outputs": 0, "with_for": 0, "tokens": 0,
              "form_associated": 0, "named": 0, "aria_muted": 0,
              "unparsable": ""}

    for index, el in enumerate(elements):
        attrs, tag = el["attrs"], el["tag"]
        if tag != "output":
            continue
        census["outputs"] += 1

        # --- form association (O5) --------------------------------------
        form_attr = attrs.get("form")
        owner = None
        if form_attr is not None:
            target = ids.get(form_attr.strip())
            if target is not None and elements[target]["tag"] == "form":
                owner = "form attribute"
        if owner is None:
            for aindex in ancestors(index):
                if elements[aindex]["tag"] == "form":
                    owner = "ancestor form"
                    break
        if owner is not None:
            census["form_associated"] += 1
        else:
            add("O5", el,
                ("not form-associated (%s): the omitted-for default is the "
                 "empty set and form.reset() never updates this value — "
                 "wrap it in the form or point form= at a form id"
                 % ("form=\"%s\" matches no <form> id" % form_attr.strip()
                    if form_attr else "no form ancestor, no form attr")))

        # --- for list (O1, O2, O4, O8) ----------------------------------
        raw_for = attrs.get("for")
        if raw_for is not None:
            census["with_for"] += 1
            tokens = raw_for.split()
            census["tokens"] += len(tokens)
            if not tokens:
                add("O2", el,
                    ("for=\"%s\" is present but binds zero elements; omit for "
                     "to get the default (all labelables of the form owner), "
                     "or name the source ids"
                     % raw_for.replace("\n", "\\n")))
            seen_tok: set[str] = set()
            for token in tokens:
                if token in seen_tok:
                    add("O8", el,
                        "id \"%s\" appears more than once in one for list; "
                        "the binding is a set, the repeat is noise"
                        % token, token=token)
                seen_tok.add(token)
                target = ids.get(token)
                if target is None:
                    add("O1", el,
                        ("for token \"%s\" matches no element id — the result "
                         "never receives its value (for uses ids, not name "
                         "values: add the id to the source element or drop "
                         "the token)") % token, token=token)
                    continue
                ttag = elements[target]["tag"]
                if ttag not in LABELABLE:
                    add("O4", el,
                        ("for token \"%s\" targets <%s>, which is not "
                         "labelable (button/input/meter/output/progress/"
                         "select/textarea); browsers ignore the binding — "
                         "point it at the real control")
                        % (token, ttag), token=token)
        # --- content model (O3) -----------------------------------------
        stack = list(children.get(index, []))
        seen_idx = set()
        violation = None
        while stack and violation is None:
            child = stack.pop()
            if child in seen_idx:
                continue
            seen_idx.add(child)
            reason = interactive_descendant(elements[child])
            if reason:
                violation = (child, reason)
            stack.extend(children.get(child, []))
        if violation is not None:
            child, reason = violation
            add("O3", el,
                ("%s: <output> forbids interactive content and any descendant "
                 "with tabindex — move the control outside the result field "
                 "(line %d)") % (reason, elements[child]["line"]),
                descendant_line=elements[child]["line"])

        # --- announcement + submission (O6, O7) --------------------------
        muted = []
        role = attrs.get("role")
        if role is not None and role.strip().lower() != "status":
            muted.append("role=\"%s\" replaces the implicit status role"
                         % role.strip())
        live = attrs.get("aria-live")
        if live is not None and live.strip().lower() == "off":
            muted.append("aria-live=\"off\" cancels the status announcement")
        hidden = attrs.get("aria-hidden")
        if hidden is not None and hidden.strip().lower() == "true":
            muted.append("aria-hidden=\"true\" removes the region from AT")
        if muted:
            census["aria_muted"] += 1
            add("O6", el,
                "%s: <output> is a role=status live region; the updated "
                "result will not be announced" % "; ".join(muted))
        name = attrs.get("name")
        if name is not None:
            census["named"] += 1
            add("O7", el,
                ("name=\"%s\" set, but <output> is labelable/resetable and "
                 "NOT submittable: the value never enters the form data "
                 "set — carry it in a hidden input if it must post")
                % name.strip())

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
    rc = 1 if (errors or (strict and advisories)) else 0

    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "root": root.as_posix(),
        "generated_at_utc": datetime.now(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"),
        "strict_advisories": strict,
        "summary": {
            "pages": len(pages),
            "pages_with_output": sum(1 for c in censuses if c["outputs"]),
            "outputs": sum(c["outputs"] for c in censuses),
            "with_for": sum(c["with_for"] for c in censuses),
            "for_tokens": sum(c["tokens"] for c in censuses),
            "form_associated": sum(c["form_associated"] for c in censuses),
            "named": sum(c["named"] for c in censuses),
            "aria_muted": sum(c["aria_muted"] for c in censuses),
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
        "# HTML `<output>` for-binding lint",
        "",
        f"- schema: `{report['schema']}`",
        f"- root: `{report['root']}`",
        f"- generated: {report['generated_at_utc']}",
        f"- verdict: **{s['verdict']}** (rc {report['_rc']})",
        f"- pages scanned: {s['pages']} | `<output>` elements: "
        f"{s['outputs']} (on {s['pages_with_output']} pages) | with for: "
        f"{s['with_for']} | for tokens: {s['for_tokens']} | form-associated: "
        f"{s['form_associated']} | named: {s['named']} | aria-muted: "
        f"{s['aria_muted']}",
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
    lines += ["", "## Law index", ""]
    for code in sorted(LAWS):
        kind, blurb = LAWS[code]
        lines.append(f"- **{code}** ({kind}): {blurb}")
    if s["unparsable"]:
        lines += ["", "## Unparsable pages", ""] + [f"- {p}" for p in s["unparsable"]]
    lines.append("")
    return "\n".join(lines)


def _artefact(root: Path, raw: str | None) -> Path | None:
    """Resolve an artefact path, rejecting anything inside --root."""
    if not raw:
        return None
    path = Path(raw).expanduser()
    if path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"refusing to write inside read-only root: {path}")
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Lint HTML <output> elements: for-binding targets, "
                    "content model, form association (read-only).")
    ap.add_argument("--root", default="site", help="directory of HTML pages to audit")
    ap.add_argument("--md-out", default=None, help="write a Markdown report here")
    ap.add_argument("--json-out", default=None, help="write a JSON report here")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="count advisories toward the exit code")
    ap.add_argument("--quiet", action="store_true", help="suppress the summary line")
    args = ap.parse_args(argv)

    root = Path(args.root).expanduser()
    try:
        md_path = _artefact(root, args.md_out)
        json_path = _artefact(root, args.json_out)
        report = build_report(root, bool(args.strict_advisories))
    except (FileNotFoundError, NotADirectoryError, ValueError) as exc:
        return fail_law(str(exc))

    payload = {k: v for k, v in report.items() if not k.startswith("_")}
    try:
        if md_path is not None:
            md_path.write_text(to_markdown(report), encoding="utf-8")
        if json_path is not None:
            json_path.write_text(
                json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=True) + "\n",
                encoding="utf-8")
    except OSError as exc:
        return fail_law(f"cannot write artefact: {exc}")

    if not args.quiet:
        s = report["summary"]
        print(f"output-for-lint: pages={s['pages']} outputs={s['outputs']} "
              f"with_for={s['with_for']} tokens={s['for_tokens']} "
              f"form_associated={s['form_associated']} named={s['named']} "
              f"errors={s['errors']} advisories={s['advisories']} "
              f"by_code={json.dumps(s['by_code'], sort_keys=True)} rc={report['_rc']}")
    return report["_rc"]


if __name__ == "__main__":
    sys.exit(main())
