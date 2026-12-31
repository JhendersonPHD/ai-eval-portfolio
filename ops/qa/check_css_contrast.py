#!/usr/bin/env python3
"""check_css_contrast.py — CSS color contrast ratio auditor (JSON -> MD).

Computes WCAG 2.1 relative-luminance contrast ratios for foreground/
background hex token pairs across a corpus of JSON token files and emits
a prioritized Markdown fix table of failing tokens.

LAWS (pinned by test_check_css_contrast_w337.py):
- Corpus: *.json under --root (recursive, sorted, root-relative posix pages).
- Page shape: object with a "tokens" list. Each token object:
  {"name": str, "fg": hex, "bg": hex, "large": bool = False,
   "exempt": bool = False}.
- Hex law: "#rgb" or "#rrggbb", "#" optional, case-insensitive; any other
  length/charset (incl. 4/8-digit alpha) -> token_unreadable.
- Luminance (WCAG 2.1): per channel c in 0..255, v = c/255;
  v <= 0.04045 -> v/12.92 else ((v+0.055)/1.055)**2.4;
  L = 0.2126*R + 0.7152*G + 0.0722*B.
- Contrast: (Lmax + 0.05) / (Lmin + 0.05), range [1, 21].
- Thresholds: large=False -> AA 4.5 / AAA 7.0; large=True -> AA 3.0 /
  AAA 4.5. Compared at FULL precision (>= passes: 4.54 passes AA-normal);
  displayed rounded to 2 decimals.
- KINDS: P1 token_unreadable (line 0 for page-level: bad JSON, non-dict
  page, missing/non-list "tokens"; line idx+1 for token-level: non-dict
  token, missing/blank/non-str name, bad hex) / contrast_aa_fail /
  contrast_aaa_fail (normal tokens) / contrast_aa_large_fail /
  contrast_aaa_large_fail (large tokens) / P2 contrast_large_text_only
  (normal token with 3.0 <= r < 4.5: would pass as large text) /
  P3 exempt_still_passing (exempt token that passes NORMAL AA+AAA -
  reconsider the exemption). EXEMPT tokens skip every threshold law.
- found cell = fg=<raw> bg=<raw> ratio=<r>:1 large=<yes|no>
  exempt=<yes|no>, clipped to 100 chars, pipe-escaped in the row.
- ORDER: (priority, page, line, kind, token); line = the token's index+1
  within the tokens list (page-level unreadable = 0).
- MARKDOWN: header '| Pri | Page | Line | Kind | Token | Found | Fix |'
  + separator pinned; stats line; summary counts by kind; CLEAN notice;
  NO-PAGES notice; NO-TOKENS notice; unescaped detail rows = 8 pipes.
- RC: 0 clean / 2 findings-or-no-pages-or-no-tokens / 1 root
  missing-or-not-a-dir.
- FLAGS: --root (default <repo>/site), --json (payload schema
  l3-portfolio/check-css-contrast/v1), --out byte parity (file = stdout
  minus the print newline). NO CLOCK -> determinism exact.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCHEMA = "l3-portfolio/check-css-contrast/v1"
HEADER = "| Pri | Page | Line | Kind | Token | Found | Fix |"
SEPARATOR = "|-----|------|------|------|-------|-------|-----|"
PAGE_SUFFIXES = {".json"}

AA_NORMAL, AAA_NORMAL = 4.5, 7.0
AA_LARGE, AAA_LARGE = 3.0, 4.5

PRIORITY = {
    "token_unreadable": 1,
    "contrast_aa_fail": 1,
    "contrast_aaa_fail": 1,
    "contrast_aa_large_fail": 1,
    "contrast_aaa_large_fail": 1,
    "contrast_large_text_only": 2,
    "exempt_still_passing": 3,
}

FIX = {
    "token_unreadable": "fix the hex: #rgb or #rrggbb required",
    "contrast_aa_fail": "darken/lighten fg or bg until AA passes",
    "contrast_aaa_fail": "darken/lighten fg or bg until AAA passes",
    "contrast_aa_large_fail": "darken/lighten fg or bg until AA-large passes",
    "contrast_aaa_large_fail": "darken/lighten fg or bg until AAA-large passes",
    "contrast_large_text_only": "large-text escape: passes >= 3.00:1 as large text only",
    "exempt_still_passing": "exempt yet passes normal AA+AAA - reconsider exemption",
}


def _lin(v: float) -> float:
    """One sRGB channel 0..1 -> linear light (WCAG 2.1 law)."""
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def parse_hex(raw) -> str | None:
    """Canonical lowercase 6-digit hex, or None when unreadable."""
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if s.startswith("#"):
        s = s[1:]
    if len(s) not in (3, 6) or any(c not in "0123456789abcdef" for c in s.lower()):
        return None
    s = s.lower()
    if len(s) == 3:
        s = s[0] * 2 + s[1] * 2 + s[2] * 2
    return s


def luminance(hex6: str) -> float:
    r = int(hex6[0:2], 16)
    g = int(hex6[2:4], 16)
    b = int(hex6[4:6], 16)
    return (0.2126 * _lin(r / 255.0)
            + 0.7152 * _lin(g / 255.0)
            + 0.0722 * _lin(b / 255.0))


def contrast(fg6: str, bg6: str) -> float:
    a, b = luminance(fg6), luminance(bg6)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def _f(priority: int, page: str, line: int, kind: str, token: str,
      found: str, fix: str) -> dict:
    found = str(found)
    if len(found) > 100:
        found = found[:97] + "..."
    return {"priority": priority, "page": page, "line": line, "kind": kind,
            "token": token, "found": found, "fix": fix}


def _unreadable(page: str, line: int, token: str, found: str, reason: str) -> dict:
    return _f(1, page, line, "token_unreadable", token, found,
              FIX["token_unreadable"] + f" [{reason}]")


def token_findings(tok, page: str, idx: int) -> list[dict]:
    """Kinds for one token. line = idx+1 within the tokens list."""
    line = idx + 1
    if not isinstance(tok, dict):
        return [_unreadable(page, line, "-", "not a token object",
                            "token is not an object")]
    name = tok.get("name")
    if not isinstance(name, str) or not name.strip():
        return [_unreadable(page, line, name if isinstance(name, str) else "-",
                            f"name={name!r}", "name missing or blank")]
    fg_raw, bg_raw = tok.get("fg"), tok.get("bg")
    fg, bg = parse_hex(fg_raw), parse_hex(bg_raw)
    if fg is None or bg is None:
        return [_unreadable(page, line, name, f"fg={fg_raw!r} bg={bg_raw!r}",
                            "bad hex")]
    large = bool(tok.get("large", False))
    exempt = bool(tok.get("exempt", False))
    r = contrast(fg, bg)
    found = (f"fg={fg_raw} bg={bg_raw} ratio={r:.2f}:1 "
             f"large={'yes' if large else 'no'} exempt={'yes' if exempt else 'no'}")
    if exempt:
        if r >= AA_NORMAL and r >= AAA_NORMAL:
            return [_f(3, page, line, "exempt_still_passing", name, found,
                      FIX["exempt_still_passing"] + f" [passes {r:.2f}:1]")]
        return []
    aa, aaa = (AA_LARGE, AAA_LARGE) if large else (AA_NORMAL, AAA_NORMAL)
    out: list[dict] = []
    if r < aa:
        kind = "contrast_aa_large_fail" if large else "contrast_aa_fail"
        out.append(_f(1, page, line, kind, name, found,
                      FIX[kind] + f" [needs >= {aa:.2f}:1, delta {aa - r:.2f}]"))
    if r < aaa:
        kind = "contrast_aaa_large_fail" if large else "contrast_aaa_fail"
        out.append(_f(1, page, line, kind, name, found,
                      FIX[kind] + f" [needs >= {aaa:.2f}:1, delta {aaa - r:.2f}]"))
    if not large and AA_LARGE <= r < AA_NORMAL:
        out.append(_f(2, page, line, "contrast_large_text_only", name, found,
                      FIX["contrast_large_text_only"]))
    return out


def scan(root: Path):
    """Returns (pages, findings, token_count). pages = sorted root-relative
    posix paths; findings sorted by (priority, page, line, kind, token)."""
    pages = sorted(p for p in root.rglob("*")
                   if p.is_file() and p.suffix.lower() in PAGE_SUFFIXES)
    findings: list[dict] = []
    tokens = 0
    for p in pages:
        rel = p.relative_to(root).as_posix()
        try:
            data = json.loads(p.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError) as e:
            findings.append(_unreadable(rel, 0, "-", type(e).__name__,
                                        "page unreadable"))
            continue
        except json.JSONDecodeError as e:
            findings.append(_unreadable(rel, 0, "-", f"bad json: {e}"[:97],
                                        "page unreadable"))
            continue
        if not isinstance(data, dict):
            findings.append(_unreadable(rel, 0, "-", "page is not an object",
                                        "page is not an object"))
            continue
        toks = data.get("tokens")
        if not isinstance(toks, list):
            findings.append(_unreadable(rel, 0, "-",
                                        "missing or non-list 'tokens'",
                                        "page is not an object"))
            continue
        tokens += len(toks)
        for i, tok in enumerate(toks):
            findings.extend(token_findings(tok, rel, i))
    findings.sort(key=lambda f: (f["priority"], f["page"], f["line"],
                                 f["kind"], f["token"]))
    return pages, findings, tokens


def _cell(s) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def counts_of(findings: list[dict]) -> tuple[dict, dict]:
    by_kind: dict[str, int] = {}
    by_priority: dict[str, int] = {}
    for f in findings:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1
        p = str(f["priority"])
        by_priority[p] = by_priority.get(p, 0) + 1
    return by_kind, by_priority


def render_markdown(payload: dict) -> str:
    lines = [f"# CSS contrast audit — `{payload['root']}`", ""]
    lines.append(
        f"{payload['pages']} page(s), {payload['tokens']} token(s), "
        f"{len(payload['findings'])} finding(s) — WCAG 2.1 AA/AAA, "
        "full-precision thresholds, ratios shown rounded to 2 decimals.")
    by_kind, _ = counts_of(payload["findings"])
    if by_kind:
        lines.append("")
        lines.append("Summary by kind: "
                     + ", ".join(f"{k}={by_kind[k]}" for k in sorted(by_kind)))
    if not payload["pages"]:
        lines.append("")
        lines.append("NO PAGES — no *.json files under the root.")
    elif payload["tokens"] == 0:
        lines.append("")
        lines.append("NO TOKENS — every page carried an empty tokens list.")
    elif not payload["findings"]:
        lines.append("")
        lines.append("CLEAN — every token passes its applicable WCAG 2.1 law.")
    if payload["findings"]:
        lines.append("")
        lines.append(HEADER)
        lines.append(SEPARATOR)
        for f in payload["findings"]:
            lines.append(
                f"| {f['priority']} | {_cell(f['page'])} | {f['line']} "
                f"| {_cell(f['kind'])} | {_cell(f['token'])} "
                f"| {_cell(f['found'])} | {_cell(f['fix'])} |")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="WCAG 2.1 contrast ratio auditor (JSON corpus -> MD fix table)")
    ap.add_argument("--root", default=str(REPO / "site"),
                    help="corpus root to scan (default: <repo>/site)")
    ap.add_argument("--json", action="store_true",
                    help="emit the JSON payload instead of Markdown")
    ap.add_argument("--out", metavar="FILE", default=None,
                    help="write the chosen rendering to FILE (byte parity "
                         "with stdout)")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"root missing or not a directory: {root}", file=sys.stderr)
        return 1
    pages, findings, tokens = scan(root)
    by_kind, by_priority = counts_of(findings)
    payload = {
        "schema": SCHEMA,
        "root": str(root),
        "pages": len(pages),
        "tokens": tokens,
        "findings": findings,
        "counts_by_kind": by_kind,
        "counts_by_priority": by_priority,
    }
    rc = 0 if (pages and tokens and not findings) else 2
    if args.json:
        text = json.dumps(payload, indent=1)
    else:
        text = render_markdown(payload)
    print(text)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())