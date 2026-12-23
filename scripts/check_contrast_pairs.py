#!/usr/bin/env python3
"""W181 — WCAG AA/AAA foreground/background pair checker (Markdown -> MD/JSON).

Reads a Markdown document that DECLARES colour pairs and judges each pair
against the WCAG 2.2 contrast thresholds, offline, with no browser and no
stylesheet parsing. Two declaration shapes are recognised:

  pipe row   `| label | #ffffff | #0b0f14 | large-text |`
             any line containing `|` whose cells include at least two hex
             colours; fg = first hex cell, bg = second; a cell naming a role
             sets the role; everything else is the label.
  bullet     `- label: #ffffff on #0b0f14 (large-text)`

Roles and thresholds (WCAG 2.2, REC 2024-12-12):
  text        SC 1.4.3 AA 4.5:1   SC 1.4.6 AAA 7:1
  large-text  SC 1.4.3 AA 3:1     SC 1.4.6 AAA 4.5:1
  ui          SC 1.4.11 AA 3:1    AAA not defined for non-text -> no AAA

Relative luminance: each sRGB channel is linearised with the 0.04045
breakpoint, then L = 0.2126 R + 0.7152 G + 0.0722 B; ratio is
(L_lighter + 0.05) / (L_darker + 0.05). The comparison against a threshold
uses the UNROUNDED ratio: SC 1.4.3 states "the computed values should not be
rounded (e.g., 4.499:1 would not meet the 4.5:1 threshold)". Only the
displayed value is rounded.

Laws — findings (rc=2):
  C1 pair_below_aa — ratio below the role's AA threshold.
  X1 unparsable_color — a declared pair names a colour this checker cannot
     read (bad hex length, non-hex text, alpha channel). Fail-closed: an
     unjudgeable pair is a defect, never a silent pass.

Advisory (rc-independent unless --aaa-mode finding):
  A1 pair_below_aaa — ratio below the role's AAA threshold. AAA is not the
     site's conformance target, so by default it never moves rc.

A pair that parses is always judged; a pair that does not parse is X1 and is
never also C1/A1 (there is no ratio to judge).

Exit codes: 0 clean / 2 findings / 1 bad args or missing input.
Schema: l3-portfolio/contrast-pair-audit/v1
Deterministic: no wall-clock field; rows keep document order.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/contrast-pair-audit/v1"

AA = {"text": 4.5, "large-text": 3.0, "ui": 3.0}
AAA = {"text": 7.0, "large-text": 4.5, "ui": None}

ROLE_ALIASES = {
    "text": "text",
    "body": "text",
    "normal": "text",
    "large": "large-text",
    "large-text": "large-text",
    "large_text": "large-text",
    "heading": "large-text",
    "ui": "ui",
    "non-text": "ui",
    "nontext": "ui",
    "control": "ui",
}

HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
COLORISH_RE = re.compile(r"^#\S+$")
BULLET_RE = re.compile(
    r"^\s*[-*+]\s*(?P<label>[^:]*):\s*(?P<fg>#\S+)\s+on\s+(?P<bg>#\S+)\s*(?:\((?P<role>[^)]*)\))?\s*$",
    re.I,
)


def parse_hex(value: str) -> tuple[int, int, int] | None:
    """`#rgb` / `#rrggbb` -> (r, g, b) 0-255 ints; anything else -> None."""
    v = value.strip()
    if not HEX_RE.match(v):
        return None
    h = v[1:]
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _linearise(channel: int) -> float:
    v = channel / 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    r, g, b = (_linearise(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg: tuple[int, int, int], bg: tuple[int, int, int]) -> float:
    l1, l2 = relative_luminance(fg), relative_luminance(bg)
    lighter, darker = (l1, l2) if l1 >= l2 else (l2, l1)
    return (lighter + 0.05) / (darker + 0.05)


def _role(raw: str | None) -> str:
    if not raw:
        return "text"
    return ROLE_ALIASES.get(raw.strip().lower(), "text")


def parse_pairs(text: str) -> list[dict]:
    """Ordered pair declarations: {label, fg, bg, role, line, shape}."""
    pairs: list[dict] = []
    for idx, raw in enumerate(text.splitlines(), start=1):
        m = BULLET_RE.match(raw)
        if m:
            pairs.append(
                {
                    "label": m.group("label").strip() or "pair-%d" % idx,
                    "fg": m.group("fg"),
                    "bg": m.group("bg"),
                    "role": _role(m.group("role")),
                    "line": idx,
                    "shape": "bullet",
                }
            )
            continue
        if "|" not in raw:
            continue
        cells = [c.strip() for c in raw.strip().strip("|").split("|")]
        colors = [c for c in cells if COLORISH_RE.match(c)]
        if len(colors) < 2:
            continue
        role = "text"
        label_parts = []
        for c in cells:
            if COLORISH_RE.match(c):
                continue
            if c.lower() in ROLE_ALIASES:
                role = ROLE_ALIASES[c.lower()]
            elif c and not set(c) <= set("-: "):
                label_parts.append(c)
        pairs.append(
            {
                "label": " ".join(label_parts) or "pair-%d" % idx,
                "fg": colors[0],
                "bg": colors[1],
                "role": role,
                "line": idx,
                "shape": "pipe",
            }
        )
    return pairs


def judge(pair: dict, aaa_mode: str = "advisory") -> dict:
    fg = parse_hex(pair["fg"])
    bg = parse_hex(pair["bg"])
    role = pair["role"]
    row = {
        "label": pair["label"],
        "line": pair["line"],
        "shape": pair["shape"],
        "role": role,
        "fg": pair["fg"],
        "bg": pair["bg"],
        "aa_threshold": AA[role],
        "aaa_threshold": AAA[role],
        "ratio": None,
        "ratio_display": None,
        "passes_aa": None,
        "passes_aaa": None,
        "findings": [],
        "advisories": [],
    }
    if fg is None or bg is None:
        bad = [v for v, p in ((pair["fg"], fg), (pair["bg"], bg)) if p is None]
        row["findings"].append(
            {
                "law": "X1",
                "name": "unparsable_color",
                "detail": "unreadable colour(s): %s" % ", ".join(bad),
            }
        )
        return row

    ratio = contrast_ratio(fg, bg)
    row["ratio"] = ratio
    row["ratio_display"] = round(ratio, 2)
    row["passes_aa"] = ratio >= AA[role]
    aaa = AAA[role]
    if aaa is None:
        row["passes_aaa"] = None
    else:
        row["passes_aaa"] = ratio >= aaa

    if not row["passes_aa"]:
        row["findings"].append(
            {
                "law": "C1",
                "name": "pair_below_aa",
                "detail": "%.4f:1 below AA %.1f:1 for %s" % (ratio, AA[role], role),
            }
        )
    if aaa is not None and not row["passes_aaa"]:
        adv = {
            "law": "A1",
            "name": "pair_below_aaa",
            "detail": "%.4f:1 below AAA %.1f:1 for %s" % (ratio, aaa, role),
        }
        if aaa_mode == "finding":
            row["findings"].append(adv)
        else:
            row["advisories"].append(adv)
    return row


def build_report(rows: list[dict], source: str, aaa_mode: str) -> dict:
    findings = [dict(f, label=r["label"], line=r["line"]) for r in rows for f in r["findings"]]
    advisories = [dict(a, label=r["label"], line=r["line"]) for r in rows for a in r["advisories"]]
    by_law: dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    return {
        "schema": SCHEMA,
        "source": source,
        "aaa_mode": aaa_mode,
        "thresholds": {"aa": AA, "aaa": AAA},
        "pairs": len(rows),
        "findings_total": len(findings),
        "advisories_total": len(advisories),
        "by_law": dict(sorted(by_law.items())),
        "rows": rows,
        "findings": findings,
        "advisories": advisories,
    }


def render_md(report: dict) -> str:
    out = ["# Colour-pair contrast audit (W181)", ""]
    out.append(
        "Schema `%s` — source=%s pairs=%d findings=%d advisories=%d by_law=%s aaa_mode=%s"
        % (report["schema"], report["source"], report["pairs"], report["findings_total"],
           report["advisories_total"], json.dumps(report["by_law"]), report["aaa_mode"])
    )
    out.append("")
    out.append("| label | line | role | fg | bg | ratio | AA | AAA |")
    out.append("|---|---|---|---|---|---|---|---|")
    for r in report["rows"]:
        def mark(v: bool | None) -> str:
            return "n/a" if v is None else ("pass" if v else "FAIL")

        out.append(
            "| %s | %d | %s | %s | %s | %s | %s | %s |"
            % (r["label"], r["line"], r["role"], r["fg"], r["bg"],
               "n/a" if r["ratio_display"] is None else "%.2f:1" % r["ratio_display"],
               mark(r["passes_aa"]), mark(r["passes_aaa"]))
        )
    out.append("")
    if report["findings"]:
        out.append("## Findings")
        out.append("")
        for f in report["findings"]:
            out.append("- `%s` %s (line %d) — %s" % (f["law"], f["label"], f["line"], f["detail"]))
        out.append("")
    if report["advisories"]:
        out.append("## Advisories")
        out.append("")
        for a in report["advisories"]:
            out.append("- `%s` %s (line %d) — %s" % (a["law"], a["label"], a["line"], a["detail"]))
        out.append("")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="Markdown file declaring colour pairs")
    ap.add_argument("--aaa-mode", choices=("advisory", "finding"), default="advisory")
    ap.add_argument("--json", dest="json_out", default=None)
    ap.add_argument("--md", dest="md_out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    path = Path(args.input)
    if not path.is_file():
        print("error: input %s is not a file" % path, file=sys.stderr)
        return 1
    text = path.read_text(encoding="utf-8", errors="replace")
    rows = [judge(p, args.aaa_mode) for p in parse_pairs(text)]
    report = build_report(rows, path.name, args.aaa_mode)

    md = render_md(report)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                                       encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if not args.quiet:
        sys.stdout.write(md)
    return 2 if report["findings_total"] else 0


if __name__ == "__main__":
    sys.exit(main())
