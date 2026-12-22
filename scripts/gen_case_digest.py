#!/usr/bin/env python3
"""gen_case_digest.py — plain-English executive summary card generator for case studies.

Schema: l3-portfolio/case-study-digests/v1

Offline (stdlib-only) extractor: for every site/case-studies/*.html page it pulls the
three recruiter-facing pb-cards (Problem / What I Built / Measured Impact) plus the
optional Before/After comparison strip, and emits a digest as JSON or Markdown.

Laws:
  - Card law: each page yields up to three bullet lists (problem / method / result).
    A card body is split into sentences (max MAX_BULLETS=4, each capped at
    MAX_BULLET_CHARS=400 with a word-boundary ellipsis truncation).
  - Violation law: missing_card:pb-<kind> (card absent), empty_bullets:pb-<kind>
    (card present but no text), missing_title (no <h1>) -> rc 1.
  - rc law: 0 clean / 1 violations / 2 usage-IO.
  - Determinism: digests sorted by slug; the JSON document carries NO timestamp, so
    two runs are byte-identical.
  - Label law: pb-k labels ("Problem", "What I Built", "Measured Impact") and
    pb-ico/pb-arrow decoration are excluded from bullet text; entities unescaped;
    whitespace collapsed; "( x )" tightened to "(x)".

Usage:
  gen_case_digest.py [--site DIR] [--files A.html B.html ...]
                     [--format json|markdown] [--out PATH]
"""
from __future__ import annotations

import argparse
import html
import html.parser
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/case-study-digests/v1"
CARD_KINDS = ("pb-problem", "pb-built", "pb-impact")
CARD_TITLES = {"pb-problem": "Problem", "pb-built": "What I Built", "pb-impact": "Measured Impact"}
MAX_BULLETS = 4
MAX_BULLET_CHARS = 400
_BLOCK_TAGS = ("div", "section", "article")

_REPO_ROOT = Path(__file__).resolve().parent.parent
_DEFAULT_SITE = _REPO_ROOT / "site" / "case-studies"


def normalize_text(raw: str) -> str:
    """Unescape entities, collapse whitespace, tighten '( x )' spacing."""
    t = re.sub(r"\s+", " ", raw.replace("\xa0", " ")).strip()
    t = re.sub(r"\(\s+", "(", t)
    t = re.sub(r"\s+\)", ")", t)
    return t


class CardParser(html.parser.HTMLParser):
    """Collects pb-card bullet text, pb-k labels, pb-ico/pb-arrow decoration, and the
    <h1> title from one case-study page. Block tags (div/section/article) track card
    depth; inline tags (span/strong/code/em) do not."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title: list[str] = []
        self.cards: dict[str, dict] = {}
        self._card: str | None = None
        self._card_depth = 0
        self._suppress: str | None = None  # 'label' | 'icon' | None
        self._suppress_depth = 0
        self._h1 = False

    def handle_starttag(self, tag: str, attrs) -> None:
        cls = (dict(attrs).get("class") or "")
        if tag == "h1" and not self._h1:
            self._h1 = True
            return
        if self._suppress is not None:
            self._suppress_depth += 1
        if "pb-card" in cls:
            for kind in CARD_KINDS:
                if kind in cls:
                    self._card = kind
                    self._card_depth = 1
                    self.cards[kind] = {"text": [], "label": []}
            return
        if self._card is not None:
            if tag in _BLOCK_TAGS:
                self._card_depth += 1
            if "pb-k" in cls:
                self._suppress, self._suppress_depth = "label", 1
            elif "pb-ico" in cls or "pb-arrow" in cls:
                self._suppress, self._suppress_depth = "icon", 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "h1" and self._h1:
            self._h1 = False
            return
        if self._suppress is not None:
            self._suppress_depth -= 1
            if self._suppress_depth <= 0:
                self._suppress = None
        if self._card is not None and tag in _BLOCK_TAGS:
            self._card_depth -= 1
            if self._card_depth <= 0:
                self._card = None

    def handle_data(self, data: str) -> None:
        if self._h1:
            self.title.append(data)
            return
        if self._card is None:
            return
        if self._suppress == "label":
            self.cards[self._card]["label"].append(data)
        elif self._suppress == "icon":
            pass
        else:
            self.cards[self._card]["text"].append(data)


def split_bullets(text: str) -> tuple[list[str], bool]:
    """Sentence-split a card body; cap at MAX_BULLETS; truncate overlong bullets.
    Returns (bullets, truncated)."""
    if not text:
        return [], False
    parts = [p for p in re.split(r"(?<=[.!?])\s+", text) if p.strip()]
    truncated = len(parts) > MAX_BULLETS
    parts = parts[:MAX_BULLETS]
    out = []
    for p in parts:
        p = p.strip()
        if len(p) > MAX_BULLET_CHARS:
            cut = p[: MAX_BULLET_CHARS - 1]
            sp = cut.rfind(" ")
            if sp > MAX_BULLET_CHARS // 2:
                cut = cut[:sp]
            p = cut.rstrip(" ,;:") + "\u2026"
            truncated = True
        if p:
            out.append(p)
    return out, truncated


def _extract_comparison(raw_html: str) -> dict | None:
     """Pull the Before/After comparison from the pb-cmp svg strip.

     Law: the svg carries an aria-label and exactly four <text> elements in
     document order [before_label, before_value, after_label, after_value] on
     every live page; four texts pair into {"before", "after"}, anything else
     degrades to the raw texts list. Missing svg -> None.
     """
     m = re.search(r'<svg class="pb-cmp"[^>]*>(.*?)</svg>', raw_html, re.S)
     if not m:
         return None
     seg = m.group(0)
     al = re.search(r'aria-label="([^"]*)"', seg)
     aria = normalize_text(html.unescape(al.group(1))) if al else None
     texts = [normalize_text(html.unescape(t)) for t in re.findall(r"<text[^>]*>(.*?)</text>", seg, re.S)]
     texts = [t for t in texts if t]
     if len(texts) == 4:
         return {"aria_label": aria, "before": texts[1], "after": texts[3]}
     return {"aria_label": aria, "texts": texts} if texts else None


def digest_page(path: Path) -> dict:
    parser = CardParser()
    try:
        raw = path.read_text(encoding="utf-8")
        parser.feed(raw)
    except (OSError, UnicodeDecodeError) as exc:
        return {"slug": path.stem, "error": str(exc), "violations": ["page_unreadable"]}
    title = normalize_text("".join(parser.title))
    violations: list[str] = []
    for kind in CARD_KINDS:
        card = parser.cards.get(kind)
        if card is None:
            violations.append(f"missing_card:{kind}")
            continue
        label = normalize_text("".join(card["label"]))
        body = normalize_text("".join(card["text"]))
        # safety net: strip the label prefix if it leaked into the body
        if label and body.startswith(label):
            body = body[len(label):].strip(" ,;:\u2014-")
        bullets, truncated = split_bullets(body)
        card["bullets"] = bullets
        card["truncated"] = truncated
        card["text"] = body
        if not bullets:
            violations.append(f"empty_bullets:{kind}")
    if not title:
        violations.append("missing_title")
    return {
        "slug": path.stem,
        "source": f"site/case-studies/{path.name}",
        "title": title,
        "problem": parser.cards.get("pb-problem"),
        "method": parser.cards.get("pb-built"),
        "result": parser.cards.get("pb-impact"),
        "comparison": _extract_comparison(raw),
        "violations": violations,
    }

_SECTION_KEYS = (("problem", "pb-problem"), ("method", "pb-built"), ("result", "pb-impact"))
_CMP_LABELS = {"before": "Before", "after": "After", "texts": "Texts"}

def render_markdown(digests: list[dict]) -> str:
    lines = [f"# Case-Study Digest — {len(digests)} studies",
             "",
             "Plain-English recruiter summary: Problem / What I Built / Measured Impact",
             "extracted from site/case-studies/*.html (offline, deterministic).",
             ""]
    for d in digests:
        lines.append(f"## {d['title'] or d['slug']}")
        lines.append("")
        lines.append(f"`{d['slug']}` — source: `{d['source']}`")
        lines.append("")
        for key, kind in _SECTION_KEYS:
            card = d.get(key) or {}
            bullets = card.get("bullets") or []
            lines.append(f"**{CARD_TITLES[kind]}**")
            lines.append("")
            if bullets:
                lines.extend(f"- {b}" for b in bullets)
            else:
                lines.append("- (none extracted)")
            lines.append("")
        cmp_ = d.get("comparison")
        if cmp_:
            for k, v in cmp_.items():
                if k == "aria_label":
                    continue
                lines.append(f"**{_CMP_LABELS.get(k, k)}:** {v}")
                lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", type=Path, default=_DEFAULT_SITE, help="case-studies directory")
    ap.add_argument("--files", nargs="*", default=None, help="digest only these pages")
    ap.add_argument("--format", choices=("json", "markdown"), default="json")
    ap.add_argument("--out", type=Path, default=None, help="write output here instead of stdout")
    args = ap.parse_args(argv)

    site: Path = args.site
    if not site.is_dir():
        print(f"usage: site dir not found: {site}", file=sys.stderr)
        return 2
    if args.files:
        pages = []
        for f in args.files:
            p = Path(f) if Path(f).is_file() else site / f
            if not p.is_file():
                print(f"usage: page not found: {f}", file=sys.stderr)
                return 2
            pages.append(p)
    else:
        pages = sorted(site.glob("*.html"))
    if not pages:
        print("usage: no case-study pages found", file=sys.stderr)
        return 2

    digests = [digest_page(p) for p in sorted(pages, key=lambda p: p.stem)]
    violation_count = sum(len(d["violations"]) for d in digests)
    doc = {
        "schema": SCHEMA,
        "case_count": len(digests),
        "violation_count": violation_count,
        "digests": digests,
    }
    if args.format == "json":
        rendered = json.dumps(doc, indent=1, ensure_ascii=False) + "\n"
    else:
        rendered = render_markdown(digests)

    if args.out:
        try:
            args.out.write_text(rendered, encoding="utf-8")
        except OSError as exc:
            print(f"usage: cannot write {args.out}: {exc}", file=sys.stderr)
            return 2
    else:
        sys.stdout.write(rendered)
    return 1 if violation_count else 0


if __name__ == "__main__":
    raise SystemExit(main())
