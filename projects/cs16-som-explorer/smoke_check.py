#!/usr/bin/env python3
"""Smoke check for projects/cs16-som-explorer/index.html (stdlib only).

Verifies, in order:
  1. The page exists and is zero-CDN (no external script/link/resource refs).
  2. The embedded ``cs16-data`` JSON parses and has the exact corpus shape:
     360 trials; 120 per regime; 90 per element class; 120 per region;
     180 compact; hits per regime 53/95/118; compact hits 10/36/58 of 60.
  3. The embedded rows equal a fresh encoding of
     runs/coordinate-ruler-perceptual-gate/raw/grounding_trials.jsonl
     (list equality under the same sort key — proves no transcription drift).
  4. Required DOM hooks exist (filter groups, chart container, stat ids,
     SoM svg, DPR section, error table) and the lineage sha is present.

Exit 0 with a PASS summary line, or 1 with the first failure.
"""

from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = HERE / "index.html"
REPO = HERE.parent.parent
TRIALS = REPO / "runs/coordinate-ruler-perceptual-gate/raw/grounding_trials.jsonl"

REGIME = {"raw_pixel_vlm": 0, "ruler_norm1000": 1, "ruler_plus_som": 2}
CLASS = {"primary_button": 0, "nav_link": 1, "compact_icon_24px": 2, "dense_checkbox_18px": 3}
REGION = {"center": 0, "edge": 1, "dense_toolbar": 2}

FAILURES: list[str] = []


def check(cond: bool, msg: str) -> bool:
    if not cond:
        FAILURES.append(msg)
    return cond


class PageParser(HTMLParser):
    """Collect external refs and script-tag payloads."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.external: list[str] = []
        self.scripts: dict[str, str] = {}
        self.ids: set[str] = set()
        self._cur_id: str | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if tag == "script" and a.get("src"):
            self.external.append(a["src"])
        if tag == "link" and (a.get("href") or "").startswith("http"):
            self.external.append(a["href"])
        if "id" in a:
            self.ids.add(a["id"])
            if tag == "script" and a["id"] in ("cs16-data", "cs16-meta"):
                self._cur_id = a["id"]
                self._buf = []
        if tag == "style" or (tag == "div" and "url(http" in (a.get("style") or "")):
            pass

    def handle_data(self, data: str) -> None:
        if self._cur_id is not None:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._cur_id is not None and tag == "script":
            self.scripts[self._cur_id] = "".join(self._buf)
            self._cur_id = None


def encode_rows(rows: list[dict]) -> list[list]:
    rows = sorted(
        rows,
        key=lambda r: (REGIME[r["regime"]], CLASS[r["element_class"]], REGION[r["region"]], r["target_id"]),
    )
    return [
        [
            REGIME[r["regime"]],
            CLASS[r["element_class"]],
            REGION[r["region"]],
            1 if r["is_compact"] else 0,
            1 if r["hit"] else 0,
            round(r["error_px"], 2),
        ]
        for r in rows
    ]


def main() -> int:
    if not check(PAGE.is_file(), f"missing page: {PAGE}"):
        return report()
    html = PAGE.read_text(encoding="utf-8")

    # 1. zero-CDN: no external script/link refs; no url(http in CSS.
    pp = PageParser()
    pp.feed(html)
    check(not pp.external, f"external refs found: {pp.external}")
    check(not re.search(r"url\(\s*['\"]?http", html), "external url() in CSS")
    check("<script src" not in html, "script src tag present")

    # 2. embedded data shape.
    data_raw = pp.scripts.get("cs16-data")
    if not check(data_raw is not None, "cs16-data script missing or placeholder"):
        return report()
    data = json.loads(data_raw)
    check(isinstance(data, list) and len(data) == 360, f"expected 360 trials, got {len(data) if isinstance(data, list) else type(data)}")
    for ri, expect_hits in ((0, 53), (1, 95), (2, 118)):
        sub = [r for r in data if r[0] == ri]
        check(len(sub) == 120, f"regime {ri}: expected 120 trials, got {len(sub)}")
        check(sum(r[4] for r in sub) == expect_hits, f"regime {ri}: expected {expect_hits} hits, got {sum(r[4] for r in sub)}")
    for ci in range(4):
        check(sum(1 for r in data if r[1] == ci) == 90, f"class {ci}: expected 90 trials")
    for gi in range(3):
        check(sum(1 for r in data if r[2] == gi) == 120, f"region {gi}: expected 120 trials")
    check(sum(r[3] for r in data) == 180, "expected 180 compact trials")
    for ri, expect_ch in ((0, 10), (1, 36), (2, 58)):
        sub = [r for r in data if r[0] == ri and r[3] == 1]
        check(len(sub) == 60, f"regime {ri} compact: expected 60, got {len(sub)}")
        check(sum(r[4] for r in sub) == expect_ch, f"regime {ri} compact: expected {expect_ch} hits, got {sum(r[4] for r in sub)}")

    # 3. embedded == fresh encoding of the raw jsonl.
    if check(TRIALS.is_file(), f"missing trials: {TRIALS}"):
        raw_rows = [json.loads(line) for line in TRIALS.read_text(encoding="utf-8").splitlines() if line.strip()]
        check(len(raw_rows) == 360, f"jsonl has {len(raw_rows)} rows")
        check(data == encode_rows(raw_rows), "embedded rows differ from fresh encoding of grounding_trials.jsonl")

    # 4. DOM hooks + lineage.
    for need in ("filter-size", "filter-class", "filter-region", "chart", "errtable",
                 "stat-raw", "stat-rul", "stat-som", "stat-gain", "som-svg", "dpr-section",
                 "shown", "cs16-meta"):
        check(need in pp.ids, f"missing id #{need}")
    check("7df7f5b3f382" in html, "lineage raw_sha256 7df7f5b3f382 not found")
    for frag in ("44.2", "98.3", "raw_pixel_vlm", "ruler_plus_som", "dense_checkbox_18px"):
        check(frag in html, f"fragment missing: {frag}")

    return report()


def report() -> int:
    if FAILURES:
        print(f"SMOKE FAIL ({len(FAILURES)}):")
        for f in FAILURES:
            print(f"  - {f}")
        return 1
    print("SMOKE PASS: cs16-som-explorer/index.html — zero-CDN; 360 embedded trials "
          "(regimes 120x3, hits 53/95/118, compact 10/36/58 of 60); embedded == jsonl "
          "re-encoding; 13 DOM hooks; lineage sha present.")
    return 0


if __name__ == "__main__":
    sys.exit(main())