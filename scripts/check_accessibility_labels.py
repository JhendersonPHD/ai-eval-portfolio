#!/usr/bin/env python3
"""W326 — accessibility alt-text & aria-label auditor (HTML -> JSON/MD).

SCHEMA l3-portfolio/accessibility-label-audit/v1. Pure stdlib, no deps.

Audits every site/*.html page (recursive, sorted, deterministic) for the
accessible-name laws a static audit can decide without a browser.
Complements scripts/check_a11y_headings.py (W177: h1-single / heading-skip /
landmarks) — this CLI owns names, not outlines. Follows WCAG 2.1 SC 1.1.1
(Non-text Content), 2.4.6 (Headings and Labels), 4.1.2 (Name, Role, Value):

  A1 alt       — every <img> carries an alt attribute (img_alt_missing);
                alt present, non-empty, whitespace-only is ambiguous
                (img_alt_blank). alt="" is legal decorative and passes.
  A2 video     — every <video> shell carries aria-label or
  label          aria-labelledby (video_label_missing).
  A3 headings  — every <h1>-<h6> accumulates non-whitespace text from its
                whole subtree, spans included (heading_empty).
  A4 names     — every <a>/<button> accumulates a non-empty accessible
                name from text, a non-empty alt on a descendant <img>, or
                aria-label/aria-labelledby (control_label_missing); every
                aria-labelledby token on video/a/button resolves to an id
                on the same page (label_ref_unresolved).

Fail-closed (rc 2, no silent pass): site_root_missing / no_pages /
page_unreadable. Exit 0 clean / 2 findings.
Markdown report is deterministic (no timestamps -> byte-identical re-runs);
findings sorted by (file, law, kind, line, detail).
"""

from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/accessibility-label-audit/v1"
HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
CONTROLS = {"a", "button"}
KIND_LAW = {
    "img_alt_missing": "A1",
    "img_alt_blank": "A1",
    "video_label_missing": "A2",
    "heading_empty": "A3",
    "control_label_missing": "A4",
    "label_ref_unresolved": "A4",
    "site_root_missing": "F",
    "no_pages": "F",
    "page_unreadable": "F",
}
KNOWN_KINDS = frozenset(KIND_LAW)

REPO_ROOT = Path(__file__).resolve().parents[1]

def _display_site_root(site_root: Path) -> str:
    """Repo-relative display path, so reports never leak the absolute home path."""
    for base in (REPO_ROOT, Path.cwd()):
        try:
            return site_root.resolve().relative_to(base.resolve()).as_posix()
        except ValueError:
            continue
    return str(site_root)


class PageAuditor(HTMLParser):
    """One page: collect ids + labelledby refs, audit A1-A4 frames."""

    def __init__(self, rel: str):
        super().__init__(convert_charrefs=True)
        self.rel = rel
        self.findings: list[dict] = []
        self.frames: list[dict] = []
        self.ids: set[str] = set()
        self.refs: list[tuple[str, int]] = []

    def _add(self, kind: str, line: int, detail: str) -> None:
        self.findings.append(
            {"file": self.rel, "law": KIND_LAW[kind], "kind": kind,
             "line": line, "detail": detail}
        )

    def handle_starttag(self, tag: str, attrs) -> None:
        a = dict(attrs)
        line = self.getpos()[0]
        if a.get("id"):
            self.ids.add(a["id"])
        labelledby = a.get("aria-labelledby")
        if tag in ("video", "a", "button") and labelledby is not None:
            self.refs.append((labelledby, line))
        if tag == "img":
            alt = a.get("alt")
            src = a.get("src", "?")
            if alt is None:
                self._add("img_alt_missing", line, f"img src={src} has no alt attribute")
            elif alt != "" and not alt.strip():
                self._add("img_alt_blank", line, f'img src={src} alt is whitespace-only')
            else:
                alt = alt or ""
            for f in reversed(self.frames):
                if f["kind"] == "control":
                    if alt.strip():
                        f["named"] = True
                    break
        elif tag == "video":
            if not (a.get("aria-label") or "").strip() and labelledby is None:
                self._add("video_label_missing", line,
                          f"video poster={a.get('poster', '?')} has no aria-label/aria-labelledby")
        elif tag in HEADINGS:
            self.frames.append({"tag": tag, "kind": "heading", "buf": [], "line": line})
        elif tag in CONTROLS:
            named = bool((a.get("aria-label") or "").strip()) or labelledby is not None
            self.frames.append({"tag": tag, "kind": "control", "buf": [], "line": line,
                                "named": named, "href": a.get("href", "?")})

    def handle_data(self, data: str) -> None:
        for f in self.frames:
            f["buf"].append(data)

    def handle_endtag(self, tag: str) -> None:
        for i in range(len(self.frames) - 1, -1, -1):
            if self.frames[i]["tag"] == tag:
                f = self.frames.pop(i)
                line = f["line"]
                text = "".join(f["buf"]).strip()
                if f["kind"] == "heading":
                    if not text:
                        self._add("heading_empty", line,
                                  f"{tag} subtree has no text content")
                elif not f["named"] and not text:
                    self._add("control_label_missing", line,
                              f"{f['tag']} href={f['href']} has no accessible name")
                break

    def resolve_refs(self) -> None:
        for value, line in self.refs:
            for token in (value or "").split():
                if token not in self.ids:
                    self._add("label_ref_unresolved", line,
                              f'aria-labelledby="{value}" has no id="{token}" on the page')


def audit_page(path: Path, rel: str) -> list[dict]:
    auditor = PageAuditor(rel)
    try:
        auditor.feed(path.read_text(encoding="utf-8"))
        auditor.close()
    except (OSError, UnicodeDecodeError) as exc:
        return [{"file": rel, "law": "F", "kind": "page_unreadable",
                 "line": 0, "detail": f"unreadable page: {exc}"}]
    auditor.resolve_refs()
    return auditor.findings


def render_md(result: dict) -> str:
    lines = [
        "# Accessibility Label Audit (HTML -> MD)",
        "",
        f"schema: {result['schema']}",
        f"site_root: {result['site_root']}",
        f"pages_audited: {result['pages_audited']}",
        f"findings: {result['total_findings']} (clean: {str(result['clean']).lower()})",
        "",
        "## Findings by kind",
        "",
        "| kind | law | count |",
        "|---|---|---|",
    ]
    for kind in sorted(result["counts_by_kind"]):
        law = KIND_LAW.get(kind, "?")
        lines.append(f"| {kind} | {law} | {result['counts_by_kind'][kind]} |")
    lines += ["", "## Findings", ""]
    if result["findings"]:
        lines += ["| file | law | kind | line | detail |", "|---|---|---|---|---|"]
        for f in result["findings"]:
            detail = f["detail"].replace("|", "\\|")
            lines.append(f"| {f['file']} | {f['law']} | {f['kind']} | {f['line']} | {detail} |")
    else:
        lines.append("(no findings)")
    lines += [
        "",
        "## Laws",
        "",
        "- A1 alt — every <img> carries a non-missing alt; alt=\"\" is legal "
        "decorative; whitespace-only alt is ambiguous (img_alt_blank).",
        "- A2 video-label — every <video> shell carries aria-label or "
        "aria-labelledby (video_label_missing).",
        "- A3 headings — every <h1>-<h6> subtree accumulates non-whitespace "
        "text (heading_empty).",
        "- A4 names — every <a>/<button> accumulates a non-empty accessible "
        "name (text, descendant img alt, aria-label/aria-labelledby); every "
        "aria-labelledby token resolves to a same-page id.",
        "",
        "WCAG 2.1 SC 1.1.1 / 2.4.6 / 4.1.2. Complements check_a11y_headings.py "
        "(W177 outline laws: h1-single, heading-skip, landmarks).",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site-root", type=Path, default=REPO_ROOT / "site",
                    help="site directory to audit recursively (default: <repo>/site)")
    ap.add_argument("--out", type=Path,
                    default=REPO_ROOT / "reports" / "accessibility-label-audit.md",
                    help="Markdown report path")
    ap.add_argument("--json", type=Path, dest="json_out",
                    default=REPO_ROOT / "reports" / "accessibility-label-audit.json",
                    help="JSON artifact path")
    args = ap.parse_args(argv)

    site_root: Path = args.site_root
    if not site_root.is_dir():
        finding = {"file": str(site_root), "law": "F", "kind": "site_root_missing",
                   "line": 0, "detail": f"site root {site_root} does not exist"}
        result = {"schema": SCHEMA, "site_root": _display_site_root(site_root), "pages_audited": 0,
                  "pages": [], "findings": [finding],
                  "counts_by_kind": {"site_root_missing": 1}, "total_findings": 1,
                  "clean": False}
    else:
        pages = sorted(site_root.rglob("*.html"))
        rels = [p.relative_to(site_root).as_posix() for p in pages]
        if not pages:
            findings = [{"file": str(site_root), "law": "F", "kind": "no_pages",
                         "line": 0, "detail": "no *.html pages under site root"}]
            result = {"schema": SCHEMA, "site_root": _display_site_root(site_root),
                      "pages_audited": 0, "pages": [], "findings": findings,
                      "counts_by_kind": {"no_pages": 1}, "total_findings": 1,
                      "clean": False}
        else:
            findings = []
            for p, rel in zip(pages, rels):
                findings.extend(audit_page(p, rel))
            findings.sort(key=lambda f: (f["file"], f["law"], f["kind"], f["line"],
                                         f["detail"]))
            counts: dict[str, int] = {}
            for f in findings:
                counts[f["kind"]] = counts.get(f["kind"], 0) + 1
            result = {"schema": SCHEMA, "site_root": _display_site_root(site_root),
                      "pages_audited": len(pages), "pages": rels,
                      "findings": findings, "counts_by_kind": counts,
                      "total_findings": len(findings), "clean": not findings}

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render_md(result), encoding="utf-8")
    args.json_out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"{SCHEMA}: pages={result['pages_audited']} "
          f"findings={result['total_findings']} clean={str(result['clean']).lower()}")
    return 0 if result["clean"] else 2


if __name__ == "__main__":
    sys.exit(main())
