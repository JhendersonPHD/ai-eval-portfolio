#!/usr/bin/env python3
"""W371 (mm4, 2026-12-26) — iframe title + sandbox linter.

An ``<iframe>`` is two contracts at once: a screen reader announces it by its
``title`` attribute and nothing else (WCAG 2.4.1 frame titles must be
concise, unique, present; 4.1.2 name/role/value), and its ``sandbox``
attribute is the only thing standing between third-party content and the
parent document. Both are silent when wrong: a missing title still renders,
and a sandbox containing BOTH ``allow-scripts`` and ``allow-same-origin``
lets the framed document reach into the parent DOM and delete its own
sandbox (documented escape class; GHSA-vvm6-jwrf-hgmg).

FAIL (rc 1):
  I1 missing_title        no title attribute at all.
  I2 empty_title          title present but empty / whitespace / &nbsp; only.
  I3 duplicate_title      2+ iframes in one document share a title
                          (normalized: casefold + whitespace collapse).
  I4 sandbox_escape       sandbox grants allow-scripts AND allow-same-origin
                          together — the framed origin can script the parent
                          and remove the sandbox attribute.

ADVISORY (rc-neutral):
  A1 placeholder_title    title is a non-name: "iframe"/"frame"/"video"/
                          "untitled"/"embed"/"widget"/"document"/..., a bare
                          URL, or the src's own filename (index.html).
  A2 unsandboxed_external  cross-origin http(s) or protocol-relative src with
                          no sandbox attribute (embeds such as YouTube need
                          explicit allow-* tokens; decide per embed).
  A3 unknown_sandbox_token a sandbox token outside the HTML spec set (typo is
                          silently ignored, so the intended grant never
                          happens).

Exempt from the title laws (not the sandbox laws): iframes that are
``aria-hidden="true"``, carry ``hidden``, or use role="presentation"/"none" —
a frame no assistive tech visits needs no name, but it still executes.
iframes inside script/style/noscript/template/textarea are ignored entirely.

rc law: 0 clean (advisories allowed), 1 any FAIL, 2 bad invocation /
unreadable input. Deterministic: findings sorted by (file, line, law).

Usage:
    check_iframe_title_attr.py PATH [PATH ...]
        [--format md|json] [--out FILE] [--quiet]
        [--same-origin-host HOST]...
PATHs are files or directories (directories expand to *.html + *.htm).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/check-iframe-title-attr/v1"

# HTML spec iframe sandbox tokens
KNOWN_SANDBOX = frozenset({
    "allow-downloads", "allow-forms", "allow-modals",
    "allow-orientation-lock", "allow-pointer-lock", "allow-popups",
    "allow-popups-to-escape-sandbox", "allow-presentation",
    "allow-same-origin", "allow-scripts",
    "allow-storage-access-by-user-activation", "allow-top-navigation",
    "allow-top-navigation-by-user-activation",
    "allow-top-navigation-to-custom-protocols",
})

_PLACEHOLDERS = frozenset({
    "iframe", "frame", "inline frame", "untitled", "no title", "title",
    "video", "embed", "embedded", "widget", "document", "page", "content",
    "none", "null", "n/a", "na", "loading",
})

_IGNORE = {"script", "style", "noscript", "template", "textarea"}
_VOID = {"img", "br", "hr", "meta", "link", "input", "source", "wbr",
         "col", "base", "area", "track", "param"}

_EXTERNAL_RE = re.compile(r"^(?:https?:)?//", re.I)
_URLISH_RE = re.compile(r"^(?:https?://|www\.)", re.I)
_HOST_RE = re.compile(r"^(?:https?:)?//([^/?#]+)", re.I)


class _Collector(HTMLParser):
    """iframes outside ignored subtrees, with line + attrs."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, bool]] = []   # (tag, subtree-ignored)
        self.iframes: list[tuple[int, dict]] = []

    def _ignored(self, tag: str) -> bool:
        parent = self.stack[-1][1] if self.stack else False
        return parent or tag in _IGNORE

    def _record(self, tag: str, attrs) -> None:
        if tag == "iframe" and not self._ignored(tag):
            self.iframes.append((self.getpos()[0], dict(attrs)))

    def handle_starttag(self, tag, attrs):
        self._record(tag, attrs)
        if tag not in _VOID:
            self.stack.append((tag, self._ignored(tag)))

    def handle_startendtag(self, tag, attrs):
        self._record(tag, attrs)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break


def _is_hidden(attrs: dict) -> bool:
    if (attrs.get("aria-hidden") or "").strip().lower() == "true":
        return True
    if "hidden" in attrs:
        return True
    return (attrs.get("role") or "").strip().lower() in {"presentation", "none"}


def _norm_title(t: str) -> str:
    return " ".join(t.split()).casefold()


def _src_basename(src: str) -> str:
    m = _HOST_RE.match(src)
    path = src[len(m.group(0)):] if m else src
    path = path.split("?", 1)[0].split("#", 1)[0]
    return path.rsplit("/", 1)[-1].casefold()


def audit_text(text: str, same_origin_hosts: frozenset[str] = frozenset()) -> list[dict]:
    """Findings for one HTML document (no file label)."""
    c = _Collector()
    c.feed(text)
    c.close()
    findings: list[dict] = []
    titled: dict[str, list[int]] = {}

    for line, attrs in c.iframes:
        hidden = _is_hidden(attrs)

        # ---- sandbox laws apply to every frame, hidden or not
        sb = attrs.get("sandbox")
        if sb is not None:
            tokens = sb.split()
            unknown = [t for t in tokens if t.lower() not in KNOWN_SANDBOX]
            if unknown:
                findings.append({
                    "law": "A3", "kind": "unknown_sandbox_token", "line": line,
                    "detail": "sandbox token(s) not in the HTML spec set "
                              f"(silently ignored): {' '.join(sorted(unknown))}",
                })
            low = {t.lower() for t in tokens}
            if {"allow-scripts", "allow-same-origin"} <= low:
                findings.append({
                    "law": "I4", "kind": "sandbox_escape", "line": line,
                    "detail": "sandbox grants allow-scripts + allow-same-origin: "
                              "the framed document can script this origin and "
                              "remove its own sandbox attribute",
                })
        else:
            src = (attrs.get("src") or "").strip()
            if _EXTERNAL_RE.match(src):
                host = (_HOST_RE.match(src).group(1) if _HOST_RE.match(src) else "")
                if host.lower() not in same_origin_hosts:
                    findings.append({
                        "law": "A2", "kind": "unsandboxed_external", "line": line,
                        "detail": f"cross-origin src ({host or src[:40]}) with no "
                                  "sandbox attribute — third-party content runs "
                                  "with full privileges in this page",
                    })

        # ---- title laws, hidden frames exempt
        if hidden:
            continue
        raw = attrs.get("title")
        if raw is None:
            findings.append({
                "law": "I1", "kind": "no_title_attr", "line": line,
                "detail": "iframe has no title attribute — AT announces a "
                          "bare \"frame\" with no name",
            })
            continue
        if not raw.strip():
            findings.append({
                "law": "I2", "kind": "empty_title", "line": line,
                "detail": "title attribute is present but empty — AT still "
                          "announces a bare \"frame\"",
            })
            continue
        norm = _norm_title(raw)
        titled.setdefault(norm, []).append(line)
        src = (attrs.get("src") or "").strip()
        if (norm in _PLACEHOLDERS or _URLISH_RE.match(norm)
                or (src and norm == _src_basename(src))):
            findings.append({
                "law": "A1", "kind": "placeholder_title", "line": line,
                "detail": f"title {raw.strip()[:48]!r} is not a description "
                          "(placeholder / URL / src filename)",
            })

    for norm, lines in titled.items():
        if len(lines) > 1:
            for line in lines:
                findings.append({
                    "law": "I3", "kind": "duplicate_title", "line": line,
                    "detail": f"{len(lines)} iframes share the title "
                              f"{norm[:48]!r} (lines "
                              f"{', '.join(str(x) for x in sorted(lines))}) — "
                              "WCAG 2.4.1 requires unique frame titles",
                })

    findings.sort(key=lambda x: (x["line"], x["law"]))
    return findings


def collect_files(paths: list[str]) -> list[Path]:
    out: list[Path] = []
    for p in paths:
        path = Path(p)
        if path.is_dir():
            out += sorted(q for q in path.rglob("*")
                          if q.suffix.lower() in (".html", ".htm")
                          and q.is_file())
        elif path.exists():
            out.append(path)
        else:
            raise FileNotFoundError(f"no such file or directory: {p}")
    return out


def audit_file(path: Path, same_origin_hosts: frozenset[str]) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    c = _Collector()
    c.feed(text)
    c.close()
    hidden = sum(1 for _, a in c.iframes if _is_hidden(a))
    return {"file": str(path), "findings": audit_text(text, same_origin_hosts),
            "iframes": len(c.iframes), "hidden": hidden}


def render_md(census: dict, rows: list[dict]) -> str:
    fails = [r for r in rows if r["law"].startswith("I")]
    lines = ["# Iframe title + sandbox report",
             "",
             "| metric | value |", "|---|---|",
             f"| files | {census['files_total']} |",
             f"| iframes | {census['iframes_total']} |",
             f"| hidden iframes (title-exempt) | {census['iframes_hidden']} |",
             f"| I1 missing title | {census['i1']} |",
             f"| I2 empty title | {census['i2']} |",
             f"| I3 duplicate title | {census['i3']} |",
             f"| I4 sandbox escape | {census['i4']} |",
             f"| advisories | {census['advisories']} |",
             ""]
    if not rows:
        lines.append("No findings. Every named iframe has a unique non-empty "
                     "title and no sandbox grants the scripts+same-origin "
                     "escape.")
        return "\n".join(lines) + "\n"
    lines += ["| sev | file | line | law | kind | detail |", "|---|---|---|"
              "---|---|---|"]
    for r in rows:
        sev = "FAIL" if r["law"].startswith("I") else "adv"
        lines.append(f"| {sev} | {r['file']} | {r['line']} | {r['law']} | "
                     f"{r['kind']} | {r['detail']} |")
    lines.append("")
    lines.append(f"{len(fails)} FAIL finding(s), "
                 f"{len(rows) - len(fails)} advisory(ies).")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="iframe title + sandbox linter (W371 mm4)")
    ap.add_argument("paths", nargs="+", help="HTML files or directories")
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--out", help="write report to FILE instead of stdout")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress stdout (with --out)")
    ap.add_argument("--same-origin-host", action="append", default=[],
                    metavar="HOST",
                    help="treat this absolute-src host as same-origin for A2")
    args = ap.parse_args(argv)

    hosts = frozenset(h.strip().lower() for h in args.same_origin_host if h.strip())

    try:
        files = collect_files(args.paths)
    except (FileNotFoundError, NotADirectoryError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not files:
        print("error: no HTML files found in the given paths", file=sys.stderr)
        return 2

    rows: list[dict] = []
    iframes_total = hidden_total = 0
    for f in files:
        try:
            r = audit_file(f, hosts)
        except OSError as exc:
            print(f"unreadable: {f}: {exc}", file=sys.stderr)
            return 2
        iframes_total += r["iframes"]
        hidden_total += r["hidden"]
        for finding in r["findings"]:
            rows.append({"file": str(f), **finding})

    fails = [r for r in rows if r["law"].startswith("I")]
    census = {
        "files_total": len(files),
        "iframes_total": iframes_total,
        "iframes_hidden": hidden_total,
        "i1": sum(1 for r in rows if r["law"] == "I1"),
        "i2": sum(1 for r in rows if r["law"] == "I2"),
        "i3": sum(1 for r in rows if r["law"] == "I3"),
        "i4": sum(1 for r in rows if r["law"] == "I4"),
        "advisories": sum(1 for r in rows if r["law"].startswith("A")),
    }

    if args.format == "json":
        report = {"schema": SCHEMA, "census": census, "findings": rows}
        rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    else:
        rendered = render_md(census, rows)

    if args.out:
        Path(args.out).write_text(rendered, encoding="utf-8")
    elif not args.quiet:
        sys.stdout.write(rendered)

    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
