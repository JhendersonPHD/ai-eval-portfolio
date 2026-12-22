#!/usr/bin/env python3
"""form_field_label_auditor.py - form-field label association auditor CLI (HTML -> MD).

Part of the CUA grounding portfolio (l3-portfolio/ai-eval-portfolio).
Wave 237 (2026-12-22), pure Python stdlib (html.parser), deterministic.

Reads a synthetic HTML form snippet and renders a Markdown audit report
over two finding families:

    ffla example.html --out report.md --json > result.json

Laws (pinned in tools/test_form_field_label_auditor.py):
  1. CONTROLS = input/select/textarea elements.
  2. LABEL SOURCES (any one => labeled): wrapped inside a <label>
     (depth counter); explicit <label for=id> matching the control id;
     non-empty aria-label; aria-labelledby referencing an id that
     exists anywhere in the document; non-empty title.
  3. EXEMPT TYPES: input type hidden/submit/reset/button are labeled
     iff their value is non-empty; input type=image is labeled iff its
     alt is non-empty.
  4. DUPLICATE-ID LAW: any element id appearing more than once (not
     just controls) is a finding {id, count, lines}; the first
     occurrence is canonical; ids map keeps document order.
  5. VERDICT = PASS iff unlabeled == 0 AND duplicate_ids == 0.
  6. census = {controls, labeled, unlabeled, elements_with_ids,
     duplicate_ids, duplicate_occurrences}; rows keep document order
     with getpos() line numbers; no timestamps.
  7. rc: 0 PASS, 3 FAIL, 4 FAIL under --fail-on-verdict, 2 read error.

Grounded via search_hub 2026-12-22:
  - codeslog.com/en/posts/form-accessibility-mastery
  - auditbuffet.com/audits/gov-section-508/checks
  - beaconaccessibility.com/blog/common-accessibility-violations
  - qualibooth.com/resources/common-accessibility-issues-to-avoid
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from html.parser import HTMLParser

PREFIX = "ffla:"
SCHEMA = "l3-portfolio/form-field-label-auditor/v1"
DEFAULT_TITLE = "CUA form-field label auditor"
CONTROL_TAGS = ("input", "select", "textarea")
EXEMPT_TYPES = ("hidden", "submit", "reset", "button")


class FflaError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class _Scan(HTMLParser):
    """Collects controls, ids, and label associations with line numbers."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.controls: list[dict] = []
        self.ids: dict[str, list[int]] = {}
        self.label_for: set[str] = set()
        self._label_depth = 0

    def handle_starttag(self, tag, attrs):
        a: dict[str, str] = {}
        for k, v in attrs:
            if k not in a:
                a[k] = v or ""
        line = self.getpos()[0]
        if tag == "label":
            self._label_depth += 1
            if a.get("for"):
                self.label_for.add(a["for"])
        rid = a.get("id")
        if rid:
            self.ids.setdefault(rid, []).append(line)
        if tag in CONTROL_TAGS:
            self.controls.append(
                {
                    "tag": tag,
                    "type": (a.get("type") or "").strip(),
                    "id": rid or "",
                    "aria_label": a.get("aria-label") or "",
                    "aria_labelledby": a.get("aria-labelledby") or "",
                    "title": a.get("title") or "",
                    "alt": a.get("alt") or "",
                    "value": a.get("value") or "",
                    "line": line,
                    "wrapped": self._label_depth > 0,
                }
            )

    def handle_endtag(self, tag):
        if tag == "label" and self._label_depth > 0:
            self._label_depth -= 1


def _labeled(c: dict, id_set: set, label_for: set) -> bool:
    tag = c["tag"]
    t = c["type"].lower()
    if tag == "input" and t in EXEMPT_TYPES:
        return bool(c["value"].strip())
    if tag == "input" and t == "image":
        return bool(c["alt"].strip())
    return (
        c["wrapped"]
        or (bool(c["id"]) and c["id"] in label_for)
        or bool(c["aria_label"].strip())
        or (bool(c["aria_labelledby"]) and c["aria_labelledby"] in id_set)
        or bool(c["title"].strip())
    )


def audit(html_text: str) -> dict:
    """Parse + audit; pure. Returns census/unlabeled/duplicate_ids/verdict."""
    scan = _Scan()
    scan.feed(html_text)
    scan.close()
    id_set = set(scan.ids)
    unlabeled = [c for c in scan.controls if not _labeled(c, id_set, scan.label_for)]
    dup = {i: ls for i, ls in scan.ids.items() if len(ls) > 1}
    census = {
        "controls": len(scan.controls),
        "labeled": len(scan.controls) - len(unlabeled),
        "unlabeled": len(unlabeled),
        "elements_with_ids": len(scan.ids),
        "duplicate_ids": len(dup),
        "duplicate_occurrences": sum(len(ls) for ls in dup.values()),
    }
    verdict = "PASS" if census["unlabeled"] == 0 and census["duplicate_ids"] == 0 else "FAIL"
    return {
        "census": census,
        "unlabeled": unlabeled,
        "duplicate_ids": dup,
        "verdict": verdict,
    }


def _esc(s: str) -> str:
    return (
        s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        .replace("|", "&#124;")
    )


def render_md(title: str, result: dict) -> str:
    c = result["census"]
    L = [
        "# %s" % _esc(title),
        "",
        "verdict: **%s** - controls %d - labeled %d - unlabeled %d - "
        "duplicate ids %d (%d occurrences)"
        % (
            result["verdict"], c["controls"], c["labeled"], c["unlabeled"],
            c["duplicate_ids"], c["duplicate_occurrences"],
        ),
        "",
        "## Unlabeled inputs",
        "",
    ]
    if result["unlabeled"]:
        L.append("| line | tag | type | id |")
        L.append("| --- | --- | --- | --- |")
        for u in result["unlabeled"]:
            L.append(
                "| %d | %s | %s | %s |"
                % (u["line"], u["tag"], _esc(u["type"] or "text"), _esc(u["id"]) or "_none_")
            )
    else:
        L.append("_none_")
    L += ["", "## Duplicate IDs", ""]
    if result["duplicate_ids"]:
        L.append("| id | count | lines |")
        L.append("| --- | --- | --- |")
        for rid, lines in result["duplicate_ids"].items():
            L.append(
                "| %s | %d | %s |"
                % (_esc(rid), len(lines), ", ".join(str(x) for x in lines))
            )
    else:
        L.append("_none_")
    L += ["", "Schema: %s" % SCHEMA, ""]
    return "\n".join(L)


def run(text: str, title: str | None = None) -> tuple[dict, str]:
    """Audit; returns (envelope, markdown)."""
    title = (title or DEFAULT_TITLE).strip() or DEFAULT_TITLE
    result = audit(text)
    md = render_md(title, result)
    env = {
        "schema": SCHEMA,
        "title": title,
        "census": result["census"],
        "unlabeled": [
            {"line": u["line"], "tag": u["tag"], "type": u["type"] or "text", "id": u["id"]}
            for u in result["unlabeled"]
        ],
        "duplicate_ids": [
            {"id": i, "count": len(ls), "lines": ls} for i, ls in result["duplicate_ids"].items()
        ],
        "verdict": result["verdict"],
        "markdown_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
    }
    return env, md


def parse_args(argv=None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Form-field label association auditor CLI (HTML -> Markdown)."
    )
    ap.add_argument("html_path", help="path to the HTML form snippet")
    ap.add_argument("--out", help="write the Markdown report to this path")
    ap.add_argument("--json", action="store_true", help="print the JSON envelope")
    ap.add_argument("--title", help="report title (default: %s)" % DEFAULT_TITLE)
    ap.add_argument(
        "--fail-on-verdict",
        action="store_true",
        help="exit 4 instead of 3 when the verdict is FAIL",
    )
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    try:
        with open(args.html_path, encoding="utf-8") as fh:
            text = fh.read()
        env, md = run(text, title=args.title)
    except FileNotFoundError as exc:
        print("%s not found: %s" % (PREFIX, exc.filename), file=sys.stderr)
        return 2
    except OSError as exc:
        print("%s unreadable: %s" % (PREFIX, exc), file=sys.stderr)
        return 2
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
    if args.json:
        import json

        print(json.dumps(env, indent=2))
    else:
        print(
            "%s wrote %s (sha256 %s) verdict %s"
            % (PREFIX, args.out or "<stdout>", env["markdown_sha256"][:12], env["verdict"])
        )
    if env["verdict"] == "FAIL":
        return 4 if args.fail_on_verdict else 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
