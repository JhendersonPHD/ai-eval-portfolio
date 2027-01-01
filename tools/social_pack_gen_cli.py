#!/usr/bin/env python3
"""Channel-A SFW social launch pack generator (stdlib only).

Verified-fact JSON (``{packs: [...]}``; each pack needs ``id``,
``day_offset`` (even, unique, >= 0), ``benchmark_id``, ``measured``
(the exact measured claim), ``tool``, ``license`` (must be ``MIT``),
and ``hook``) -> deterministic draft packs for LinkedIn, X, and
YouTube Shorts, scheduled every other day. Zero-hype: banned words
(revolutionary, game-changing, best, #1, amazing, ...) are rejected,
X drafts are capped at 280 chars, LinkedIn at 3000, Shorts scripts at
110 words (~45 s spoken). Strict L2/L3 air-gap, no external posting.
Exit 0/1/2, --json/--out.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/social-pack-gen/v1"
_HYPE = ("revolutionary", "game-changing", "game changing", "world-class",
         "world class", "cutting-edge", "cutting edge", "amazing",
         "incredible", "unlock", "supercharge", "blazing", "best-in-class",
         "number one", "#1", "groundbreaking", "disruptive")
_X_LIMIT, _LI_LIMIT, _SHORTS_WORDS = 280, 3000, 110


class InputError(ValueError):
    pass


def _validate(pack, index, seen_days, seen_ids):
    if not isinstance(pack, dict):
        raise InputError(f"pack {index}: object required")
    for field in ("id", "benchmark_id", "measured", "tool", "license", "hook"):
        if not isinstance(pack.get(field), str) or not pack[field].strip():
            raise InputError(f"pack {index}: non-empty {field} required")
    if pack["id"].strip() in seen_ids:
        raise InputError(f"pack {index}: duplicate id {pack['id'].strip()!r}")
    seen_ids.add(pack["id"].strip())
    day = pack.get("day_offset")
    if not isinstance(day, int) or isinstance(day, bool) or day < 0 or day % 2:
        raise InputError(f"pack {pack['id']}: day_offset must be an even integer >= 0")
    if day in seen_days:
        raise InputError(f"pack {pack['id']}: day_offset {day} already used")
    seen_days.add(day)
    if pack["license"].strip().upper() != "MIT":
        raise InputError(f"pack {pack['id']}: license must be MIT")
    for field in ("measured", "tool", "hook"):
        if re.search(r"\bL2\b|GlassThorn", pack[field], re.I):
            raise InputError(f"pack {pack['id']}: {field} breaks the strict L3 air-gap")
        if any(h in pack[field].lower() for h in _HYPE):
            raise InputError(f"pack {pack['id']}: {field} contains a hype word")
    return pack


def _drafts(pack):
    measured, tool, hook = pack["measured"].strip(), pack["tool"].strip(), \
        pack["hook"].strip()
    x = (f"{hook} Measured: {measured} Tool: {tool} (MIT). "
         f"Draft only - not posted yet. #{pack['benchmark_id'].replace(' ', '')}")
    if len(x) > _X_LIMIT:
        raise InputError(f"pack {pack['id']}: X draft is {len(x)} chars (> {_X_LIMIT})")
    linkedin = (f"{hook}\n\nMeasured result: {measured}\n\n"
                f"Tool: {tool} (MIT license). Reproducible offline - no API key, "
                f"no network, no GPU. Draft only - not posted yet.\n\n"
                f"Reference: {pack['benchmark_id'].strip()}")
    if len(linkedin) > _LI_LIMIT:
        raise InputError(f"pack {pack['id']}: LinkedIn draft exceeds {_LI_LIMIT} chars")
    shorts = (f"[0-5s] {hook} [5-30s] Measured: {measured}. "
              f"[30-45s] The tool is {tool}, MIT licensed, and runs offline. "
              f"Draft only - not posted yet.")
    if len(shorts.split()) > _SHORTS_WORDS:
        raise InputError(f"pack {pack['id']}: Shorts script exceeds {_SHORTS_WORDS} words")
    return {"linkedin": linkedin, "x": x, "youtube_shorts": shorts}


def generate(data):
    if isinstance(data, dict):
        packs = data.get("packs")
    elif isinstance(data, list):
        packs = data
    else:
        packs = None
    if not packs:
        raise InputError("input must be {packs: [...]} or a bare pack list")
    seen_days, seen_ids, out = set(), set(), []
    for index, pack in enumerate(packs, 1):
        pack = _validate(pack, index, seen_days, seen_ids)
        out.append({"id": pack["id"].strip(), "day_offset": pack["day_offset"],
                    "benchmark_id": pack["benchmark_id"].strip(),
                    "measured": pack["measured"].strip(), "tool": pack["tool"].strip(),
                    "license": "MIT", **_drafts(pack)})
    out.sort(key=lambda p: p["day_offset"])
    return out


def render_markdown(packs):
    lines = ["# Channel-A SFW Social Launch - Draft Packs", "",
             "Drafts only. 0 external posting. Every-other-day schedule.",
             "All claims are measured results from the ai-eval-portfolio repo (MIT).", "",
             "| Day offset | Pack | Benchmark | Tool |",
             "|---|---|---|---|"]
    for pack in packs:
        lines.append(f"| {pack['day_offset']} | {pack['id']} | "
                     f"{pack['benchmark_id']} | {pack['tool']} |")
    for pack in packs:
        lines += ["", f"## {pack['id']} (day offset {pack['day_offset']})", "",
                  f"- Benchmark: {pack['benchmark_id']}",
                  f"- Measured: {pack['measured']}",
                  f"- Tool: {pack['tool']} (MIT)", "",
                  "### LinkedIn", "", pack["linkedin"], "",
                  "### X", "", pack["x"], "",
                  "### YouTube Shorts script", "", pack["youtube_shorts"]]
    return "\n".join(lines) + "\n"


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="verified-fact JSON file, or - for stdin")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write Markdown pack to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        packs = generate(json.loads(text))
    except (InputError, OSError, json.JSONDecodeError) as exc:
        print(f"social_pack_gen: {exc}", file=sys.stderr)
        return 2
    if args.json:
        payload = json.dumps({"packs": packs, "schema": SCHEMA,
                              "packs_count": len(packs)}, indent=2) + "\n"
    else:
        payload = render_markdown(packs)
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
