#!/usr/bin/env python3
"""gen_live_tokens.py — derive runs/css-contrast/tokens/site_tokens.json from site/*.css.

For every committed site CSS file (sorted walk): collect every
`--name: #hex` custom property (3/6-digit hex only) and pair each with
the FIRST `--bg: #hex` declared in the same file (that file's own
page-background token). Files without a --bg declaration are skipped
(reported). The --bg token itself is paired with itself (ratio 1.00) -
kept deliberately so the table shows the whole palette debt.
Deterministic: sorted walk, in-file declaration order. NO CLOCK.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

RUNS = Path(__file__).resolve().parent
SITE = RUNS.parents[1] / "site"
VAR_RE = re.compile(r"(--[A-Za-z0-9_-]+)\s*:\s*(#[0-9A-Fa-f]{3}\b|#[0-9A-Fa-f]{6}\b)")
BG_RE = re.compile(r"--bg\s*:\s*(#[0-9A-Fa-f]{3}\b|#[0-9A-Fa-f]{6}\b)")


def main() -> int:
    tokens: list[dict] = []
    skipped: list[str] = []
    files = sorted(SITE.glob("*.css"))
    for css in files:
        text = css.read_text(encoding="utf-8-sig")
        bg = BG_RE.search(text)
        if not bg:
            skipped.append(css.name)
            continue
        for m in VAR_RE.finditer(text):
            tokens.append({"name": f"{css.name}::{m.group(1)}",
                           "fg": m.group(2), "bg": bg.group(1)})
    out = RUNS / "tokens" / "site_tokens.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"tokens": tokens}, indent=1) + "\n",
                   encoding="utf-8")
    print(f"files={len(files)} used={len(files) - len(skipped)} "
          f"tokens={len(tokens)} skipped={skipped}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())