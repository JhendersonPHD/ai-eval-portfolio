#!/usr/bin/env python3
"""check_svg_title_a11y.py — W336 inline-SVG title a11y for RUNTIME roots.

Read-only, stdlib-only, offline, deterministic. Scans ``site/*.html`` for
inline ``<svg>`` roots that a static HTML parser can never see — markup
built inside ``<script>`` CDATA (JS template literals, string arrays,
``innerHTML`` fragments) and injected at runtime.

WHY THIS CLI EXISTS (divergence stated, not implied)
----------------------------------------------------
scripts/portfolio_inline_svg_title_cli.py (W282, 2026-12-25) already owns the
accessible-NAME law for inline SVG roots: V1 root_unnamed, V2 title_nested_only,
V4 name_yields_nothing, V3 late-title advisory, A1 hidden-by-ancestor. It is
clean on the current corpus. This CLI does NOT re-implement or second-guess
that law — it reuses W282's parser for the static population and adds the one
population W282 provably cannot reach: ``audit()`` returns ``None`` before
parsing anything inside ``<script>``, because html.parser treats script
content as CDATA. Measured 2026-12-26 on the live corpus: 212 raw ``<svg``
occurrences vs 200 parsed by W282 — 12 roots across 3 pages are invisible to
every static auditor in the lane, yet they render.

Laws for RUNTIME roots (schema l3-portfolio/svg-title-a11y/v1)
-------------------------------------------------------------
  R1 runtime_unnamed      not decorative and no name source on the root
                          (``<title>`` child, ``aria-label``, ``aria-labelledby``).
  R2 runtime_contradiction the root claims decorative (``aria-hidden="true"``
                          or ``role="presentation"|"none"``) AND carries
                          ``role="img"`` or a name attribute — a contradiction
                          no static tool judges, because W282 returns ``None``
                          for every hidden root without inspecting it.
  R3 runtime_unparsed     a ``<svg`` occurrence inside CDATA whose start tag
                          never closes within the scan window (tag split across
                          concatenated JS string fragments) — cannot be judged,
                          reported as a coverage gap, never as a pass.
Decorative roots (aria-hidden / presentational, no contradiction) are census
only. Static roots are counted via W282's own parser and never re-judged here.

Exit codes: 0 clean · 1 R1/R2 violations · 2 InputLaw (root missing, not a
directory, zero pages, unreadable page, --max-examples < 1).
No network, no browser, no writes except --out/--json-out.

Importable: runtime_roots, scan_page, audit, render_md, main.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/svg-title-a11y/v1"
VERSION = "1.0.0"

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
DEFAULT_ROOT = REPO / "site"
W282_SCRIPT = HERE / "portfolio_inline_svg_title_cli.py"

DEFAULT_MAX_EXAMPLES = 5
SCAN_WINDOW = 4000          # chars searched for the matching </svg>

_SVG_OPEN_RE = re.compile(r"<svg\b", re.I)
_TAG_END_RE = re.compile(r">")
_TITLE_RE = re.compile(r"<title\b[^>]*>(.*?)</title\s*>", re.I | re.S)
_NAME_ATTR_RE = re.compile(
    r"\b(aria-label|aria-labelledby)\s*=\s*([\"'])(.*?)\2", re.I | re.S)
_HIDDEN_RE = re.compile(r"\baria-hidden\s*=\s*[\"']?true", re.I)
_PRESENT_RE = re.compile(r"\brole\s*=\s*[\"']?(presentation|none)\b", re.I)
_ROLE_IMG_RE = re.compile(r"\brole\s*=\s*[\"']?img\b", re.I)
_WS_RE = re.compile(r"\s+")


class InputLaw(Exception):
    pass


class _ScriptCollector(HTMLParser):
    """Collect (line, text) for every <script> body (CDATA-safe by design)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.scripts: List[Tuple[int, str]] = []
        self._open_line: Optional[int] = None
        self._buf: List[str] = []

    def handle_starttag(self, tag, attrs) -> None:
        if tag == "script" and self._open_line is None:
            self._open_line = self.getpos()[0]
            self._buf = []

    def handle_data(self, data) -> None:
        if self._open_line is not None:
            self._buf.append(data)

    def handle_endtag(self, tag) -> None:
        if tag == "script" and self._open_line is not None:
            self.scripts.append((self._open_line, "".join(self._buf)))
            self._open_line = None
            self._buf = []

    def close(self) -> None:
        super().close()
        if self._open_line is not None:      # unterminated <script>
            self.scripts.append((self._open_line, "".join(self._buf)))
            self._open_line = None
            self._buf = []


def _load_w282():
    """Import W282's parser for the static census. Never re-judges its law."""
    spec = importlib.util.spec_from_file_location("w282_inline_svg_title",
                                                  W282_SCRIPT)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def runtime_roots(script_text: str, base_line: int) -> List[Dict[str, Any]]:
    """Every <svg> root occurrence inside one script body -> records."""
    out: List[Dict[str, Any]] = []
    for m in _SVG_OPEN_RE.finditer(script_text):
        line = base_line + script_text.count("\n", 0, m.start())
        end = _TAG_END_RE.search(script_text, m.end())
        if end is None or end.start() - m.end() > SCAN_WINDOW:
            out.append({"line": line, "kind": "unparsed", "tag": "",
                        "decorative": False, "role_img": False,
                        "named": False, "title": ""})
            continue
        tag = script_text[m.start():end.end()]
        body_end = script_text.lower().find("</svg>", end.end())
        body = script_text[end.end():body_end if 0 <= body_end <=
                           end.end() + SCAN_WINDOW else end.end() + SCAN_WINDOW]
        tm = _TITLE_RE.search(body)
        title = _WS_RE.sub(" ", tm.group(1)).strip() if tm else ""
        labels = [(a.lower(), _WS_RE.sub(" ", v).strip())
                  for a, _, v in _NAME_ATTR_RE.findall(tag)]
        named = bool(title) or any(v for _, v in labels)
        decorative = bool(_HIDDEN_RE.search(tag)) or bool(
            _PRESENT_RE.search(tag))
        out.append({
            "line": line,
            "kind": "root",
            "tag": _WS_RE.sub(" ", tag)[:200],
            "decorative": decorative,
            "role_img": bool(_ROLE_IMG_RE.search(tag)),
            "named": named,
            "title": title,
        })
    return out


def scan_page(text: str) -> Dict[str, Any]:
    """One HTML document -> {static_roots, runtime_roots, findings}."""
    p = _ScriptCollector()
    p.feed(text)
    p.close()

    records: List[Dict[str, Any]] = []
    for base_line, body in p.scripts:
        records.extend(runtime_roots(body, base_line))

    findings: List[Dict[str, Any]] = []
    for rec in records:
        if rec["kind"] == "unparsed":
            findings.append({"code": "R3", "line": rec["line"],
                             "detail": "<svg in script with no closing '>' "
                                       "within %d chars — tag split across JS "
                                       "string fragments; unjudgeable"
                                       % SCAN_WINDOW})
            continue
        if rec["decorative"]:
            if rec["role_img"] or rec["named"]:
                findings.append({
                    "code": "R2", "line": rec["line"],
                    "detail": "root claims decorative (%s) yet carries %s"
                              % ("aria-hidden" if _HIDDEN_RE.search(rec["tag"])
                                 else "role=presentation/none",
                                 "role=img" if rec["role_img"] else
                                 "a name attribute")})
            continue
        if not rec["named"]:
            findings.append({"code": "R1", "line": rec["line"],
                             "detail": "runtime <svg> root is not decorative "
                                       "and has no <title>, aria-label or "
                                       "aria-labelledby"})
    findings.sort(key=lambda v: (v["code"], v["line"]))

    w282 = _load_w282()
    static = 0
    if w282 is not None:
        recs, _ = w282.scan_page(text)
        static = len(recs)
    return {"static_roots": static, "runtime_roots": records,
            "findings": findings}


def collect_pages(root: Path, files: Optional[List[Path]] = None) -> List[Path]:
    if files:
        return sorted(p for p in files if p.is_file())
    if not root.is_dir():
        raise InputLaw(f"root dir not found: {root}")
    return sorted(
        p for p in root.rglob("*.html")
        if not any(part.startswith(".") for part in p.relative_to(root).parts)
    )


def audit(root: Path, files: Optional[List[Path]] = None) -> Dict[str, Any]:
    pages = collect_pages(root, files)
    if not pages:
        raise InputLaw(f"zero pages matched under {root}")
    explicit = bool(files)
    rows: List[Dict[str, Any]] = []
    by_code: Dict[str, int] = {}
    static_total = 0
    runtime_total = 0
    decorative = 0

    for path in pages:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw(f"unreadable page {path}: {exc}") from exc
        res = scan_page(text)
        label = path.name if explicit else str(path.relative_to(root))
        static_total += res["static_roots"]
        runtime_total += len(res["runtime_roots"])
        decorative += sum(1 for r in res["runtime_roots"]
                          if r["kind"] == "root" and r["decorative"])
        for f in res["findings"]:
            by_code[f["code"]] = by_code.get(f["code"], 0) + 1
        if res["runtime_roots"] or res["findings"]:
            rows.append({"file": label, **res})

    return {
        "schema": SCHEMA,
        "version": VERSION,
        "root": str(root),
        "meta": {
            "pages": len(pages),
            "static_roots": static_total,
            "runtime_roots": runtime_total,
            "runtime_decorative": decorative,
            "by_code": {k: by_code[k] for k in sorted(by_code)},
            "violations": by_code.get("R1", 0) + by_code.get("R2", 0),
        },
        "files": rows,
    }


def _md(text: str) -> str:
    return text.replace("\\", "\\\\").replace("|", "\\|").replace(
        "\n", " ").replace("\r", " ")


def render_md(rep: Dict[str, Any], max_examples: int = DEFAULT_MAX_EXAMPLES
              ) -> str:
    m = rep["meta"]
    out = [
        "# Inline-SVG runtime title a11y",
        "",
        f"- schema: `{rep['schema']}`",
        f"- root: `{rep['root']}`",
        f"- pages: {m['pages']} · static roots (audited by W282): "
        f"{m['static_roots']} · **runtime roots in `<script>` CDATA: "
        f"{m['runtime_roots']}** (decorative: {m['runtime_decorative']})",
        f"- findings: R1={m['by_code'].get('R1', 0)} "
        f"R2={m['by_code'].get('R2', 0)} "
        f"R3={m['by_code'].get('R3', 0)} (R3 = unjudgeable coverage gap)",
        "",
        "Static roots are counted with W282's own parser and never re-judged "
        "here; this report owns only roots no static auditor can reach.",
        "",
    ]
    findings = [(p["file"], f) for p in rep["files"] for f in p["findings"]]
    findings.sort(key=lambda v: (v[0], v[1]["code"], v[1]["line"]))
    if findings:
        out += [f"## Findings ({len(findings)})", "",
                "| File | Code | Line | Detail |", "| :--- | :--- | ---: | :--- |"]
        for file, f in findings[:max_examples]:
            out.append(f"| {_md(file)} | {f['code']} | {f['line']} | "
                       f"{_md(f['detail'])} |")
        if len(findings) > max_examples:
            out.append(f"| … | | | {len(findings) - max_examples} more "
                       f"(raise --max-examples) |")
    else:
        out += ["## Findings", "", "_No R1/R2/R3 findings._"]
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Inline-SVG title a11y for roots inside <script> CDATA "
                    "(offline, read-only, stdlib).")
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    ap.add_argument("--files", type=Path, nargs="*", default=None)
    ap.add_argument("--max-examples", type=int,
                    default=DEFAULT_MAX_EXAMPLES)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--json-out", type=Path, default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if args.max_examples < 1:
        print("error: --max-examples must be >= 1", file=sys.stderr)
        return 2
    try:
        rep = audit(args.root, args.files)
    except InputLaw as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    md = render_md(rep, args.max_examples)
    if args.out:
        args.out.write_text(md, encoding="utf-8")
    if args.json_out:
        args.json_out.write_text(
            json.dumps(rep, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
    print(json.dumps(rep, indent=2, ensure_ascii=False) if args.json else md,
          end="" if args.json else "\n")
    return 1 if rep["meta"]["violations"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
