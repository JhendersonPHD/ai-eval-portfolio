#!/usr/bin/env python3
"""exec_abstract_md.py — plain-English executive abstract generator CLI.

Formats synthetic project metrics (problem, approach, measured delta,
risk mitigated) from a schema'd JSON document into a recruiter-friendly
Markdown summary card. Pure stdlib, zero CDN, zero script.

Schema: l3-portfolio/exec-abstract/v1
{
  "schema": "l3-portfolio/exec-abstract/v1",
  "title": "<optional document H1; default 'Executive abstract'>",
  "projects": [
    {
      "id": "slug",                 # required, unique
      "title": "Card headline",     # required
      "problem": "...",             # required, plain English
      "approach": "...",            # required
      "delta": {                    # required
        "metric": "...", "value": 98.3, "unit": "%",
        "baseline": 44.2,           # optional
        "direction": "higher"       # "higher"|"lower", optional, default higher
      },
      "risk_mitigated": "...",      # required
      "tags": ["a", "b"],           # optional, order preserved, deduped
      "href": "runs/..."            # optional evidence link
    }
  ]
}

Laws:
- LEAD-WORD law: every field line starts with a bold lead word
  (**Problem.** / **Approach.** / **Measured delta.** /
  **Risk mitigated.**) so a 2-3 second skim hits the scannable layer.
- CARD-ORDER law: problem -> approach -> measured delta -> risk
  mitigated, always; projects render in INPUT order, never re-sorted.
- DELTA law: baseline present and nonzero -> "metric BASE unit -> VALUE
  unit (+X.X%, rose|fell|held, improved|regressed|no change)";
  baseline == 0 -> absolute "+VALUE unit (from 0)"; no baseline ->
  "metric: VALUE unit". direction "lower" flips the improved/regressed
  verdict (a fall is then an improvement).
- ESCAPE law: field values are whitespace-normalized
  (" ".join(str(x).split())) so one card line never carries an embedded
  newline; backticks inside tags are stripped; ")" in href is escaped.
- TAG law: backtick-wrapped inline code, input order, deduped (first wins).
- HREF law: "[evidence](href)" appended after the tags joined by " · ";
  absent when empty.
- HEADING law: exactly one "# " document title; exactly one "## " per
  project card.
- Determinism: same input -> byte-identical Markdown; no timestamps.
- rc: 0 render, 2 violations (kinds on stderr), 1 usage/IO.
- --out writes atomically (mkstemp + rename) and prints a one-line
  confirmation; --json prints a payload-only sha256/bytes/cards object
  (never the Markdown alongside --json).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/exec-abstract/v1"

REQUIRED_FIELDS = ("id", "title", "problem", "approach", "risk_mitigated")
LEAD_WORDS = ("Problem", "Approach", "Measured delta", "Risk mitigated")
VALID_DIRECTIONS = ("higher", "lower")


def _violation(project: Any, kind: str, detail: str) -> Dict[str, Any]:
    return {"project": project, "kind": kind, "detail": detail}


def _norm(x: Any) -> str:
    """ESCAPE law: collapse all whitespace runs to single spaces."""
    return " ".join(str(x).split())


def _fmt_num(x: float) -> str:
    s = f"{x:g}"
    return s


def delta_line(d: Any) -> str:
    """DELTA law. d is a validated delta dict."""
    metric = _norm(d["metric"])
    value = float(d["value"])
    unit = str(d.get("unit") or "")  # raw: " rows" keeps its leading space
    baseline = d.get("baseline")
    direction = d.get("direction") or "higher"
    if baseline is None:
        return f"{metric}: {_fmt_num(value)}{unit}"
    baseline = float(baseline)
    if baseline == 0:
        sign = "+" if value >= 0 else ""
        return f"{metric}: {sign}{_fmt_num(value)}{unit} (from 0)"
    pct = (value - baseline) / abs(baseline) * 100.0
    verb = "rose" if pct > 0 else ("fell" if pct < 0 else "held")
    if pct == 0:
        verdict = "no change"
    else:
        better = (value < baseline) if direction == "lower" else (value > baseline)
        verdict = "improved" if better else "regressed"
    return (
        f"{metric} {_fmt_num(baseline)}{unit} -> {_fmt_num(value)}{unit} "
        f"({pct:+.1f}%, {verb}, {verdict})"
    )


def _tag_bits(p: Dict[str, Any]) -> List[str]:
    bits: List[str] = []
    seen = set()
    for t in p.get("tags") or []:
        t2 = str(t).replace("`", "").strip()
        if t2 and t2 not in seen:
            seen.add(t2)
            bits.append(f"`{t2}`")
    href = _norm(p.get("href") or "")
    if href:
        bits.append(f"[evidence]({href.replace(')', chr(92) + ')')})")
    return bits


def _validate(doc: Any) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Returns (projects, violations)."""
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        return [], [_violation(None, "schema", f"schema must be {SCHEMA}")]
    projects = doc.get("projects")
    if not isinstance(projects, list) or not projects:
        return [], [_violation(None, "empty_projects", "projects must be a non-empty list")]
    violations: List[Dict[str, Any]] = []
    out: List[Dict[str, Any]] = []
    seen_ids = set()
    for i, p in enumerate(projects):
        if not isinstance(p, dict):
            violations.append(_violation(i, "missing:id", f"project {i} is not an object"))
            continue
        pid = _norm(p.get("id")) or f"#{i}"
        for field in REQUIRED_FIELDS:
            if not _norm(p.get(field) or ""):
                violations.append(_violation(pid, f"missing:{field}", f"project {pid}: {field} required"))
        if pid in seen_ids:
            violations.append(_violation(pid, "dup-id", f"duplicate id {pid}"))
        seen_ids.add(pid)
        d = p.get("delta")
        if not isinstance(d, dict):
            violations.append(_violation(pid, "bad-delta", f"project {pid}: delta object required"))
        else:
            if not _norm(d.get("metric") or ""):
                violations.append(_violation(pid, "bad-delta", f"project {pid}: delta.metric required"))
            v = d.get("value")
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                violations.append(_violation(pid, "bad-delta", f"project {pid}: delta.value must be a number"))
            if v is not None and not isinstance(v, bool):
                b = d.get("baseline")
                if b is not None and (isinstance(b, bool) or not isinstance(b, (int, float))):
                    violations.append(_violation(pid, "bad-delta", f"project {pid}: delta.baseline must be a number"))
            direction = d.get("direction")
            if direction is not None and direction not in VALID_DIRECTIONS:
                violations.append(_violation(pid, "bad-direction", f"project {pid}: direction must be higher|lower"))
        out.append(p)
    return out, violations


def build_md(doc: Any, title: Optional[str] = None) -> Tuple[str, List[Dict[str, Any]]]:
    """Render the Markdown summary document. Returns (md, violations)."""
    projects, violations = _validate(doc)
    if violations:
        return "", violations
    head = _norm(title) if title else _norm(doc.get("title") or "")
    if not head:
        head = "Executive abstract"
    parts: List[str] = [f"# {head}", ""]
    for p in projects:
        parts.append(f"## {_norm(p['title'])}")
        parts.append("")
        parts.append(f"**Problem.** {_norm(p['problem'])}")
        parts.append(f"**Approach.** {_norm(p['approach'])}")
        parts.append(f"**Measured delta.** {delta_line(p['delta'])}")
        parts.append(f"**Risk mitigated.** {_norm(p['risk_mitigated'])}")
        bits = _tag_bits(p)
        if bits:
            parts.append("")
            parts.append(" · ".join(bits))
        parts.append("")
    md = "\n".join(parts)
    md = md.rstrip("\n") + "\n"
    return md, []


def _atomic_write(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".md.tmp")
    try:
        with open(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        Path(tmp).replace(path)
    except BaseException:
        try:
            Path(tmp).unlink()
        except OSError:
            pass
        raise


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", required=True, help="schema'd JSON document path")
    ap.add_argument("--title", default=None, help="override the document H1")
    ap.add_argument("--out", default=None, help="atomic write path (.md)")
    ap.add_argument("--json", action="store_true",
                    help="payload-only stdout: sha256/bytes/cards (no Markdown)")
    args = ap.parse_args(argv)

    src = Path(args.input)
    try:
        doc = json.loads(src.read_text(encoding="utf-8"))
    except OSError as e:
        print(f"io: {e}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as e:
        print(f"bad json: {e}", file=sys.stderr)
        return 1

    md, violations = build_md(doc, title=args.title)
    if violations:
        for v in violations:
            print(f"violation: {v['kind']} {v['detail']} (project {v['project']})",
                  file=sys.stderr)
        return 2

    sha = hashlib.sha256(md.encode("utf-8")).hexdigest()
    ncards = md.count("\n## ") + (1 if md.startswith("## ") else 0)

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        _atomic_write(out, md)
        receipt = f"wrote {out} ({len(md.encode('utf-8'))} bytes, sha256 {sha[:12]})"
        # payload-only law: with --json the receipt goes to stderr so stdout
        # carries only the sha256/bytes/cards payload.
        print(receipt, file=sys.stderr if args.json else sys.stdout)
    if args.json:
        print(json.dumps({"schema": SCHEMA, "sha256": sha,
                          "bytes": len(md.encode("utf-8")), "cards": ncards}))
    elif not args.out:
        sys.stdout.write(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())