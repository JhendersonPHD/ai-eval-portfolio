#!/usr/bin/env python3
"""og_card_bounds_cli.py — OpenGraph social-preview card BOUNDS validator.

Wave 472 (mm4_ci_portfolio, 2026-12-28). Read-only, pure-stdlib, offline,
no clock, no RNG, byte-deterministic. Schema ``l3-portfolio/og-card-bounds/v1``.

WHY THIS EXISTS — and the incumbency carve (grep- and read-proven 2026-12-28)
---------------------------------------------------------------------------
Nine social-card CLIs already live in this repo. This tool deliberately takes
the three axes NONE of them measures, and duplicates nothing:

  1. THE BYTE LENS. ``tools/check_og_card_lengths.py`` (W205) owns a
     per-platform CHARACTER matrix (70 twitter:title, 200 twitter:description,
     60/160 conventions) and counts ``len(html.unescape(value))`` — code
     points, never bytes (grep ``encode(`` in that file: zero hits). But
     Discord's published title limit is 70 BYTES and description 350 BYTES
     (https://docs.discord.com/developers/link-previews/overview, live
     2026-12-28): a 66-char title carrying ten accented letters is 76 bytes —
     every incumbent passes it, Discord trims it mid-word. Budget rows here
     carry an explicit ``unit`` of chars OR bytes and the byte path cuts at
     the last WHOLE character, never at a continuation byte.
  2. WHAT THE CUT LOOKS LIKE. No incumbent reconstructs the displayed string.
     "91 > 70" doesn't tell an author whether the card breaks on a space or
     mid-word, how many words die, or whether the sentence still lands inside
     the first 80 characters (the safe-for-all advice row: "main point in the
     first 80, 160 at most" — techcompare table checked 2026-12-01). This tool
     models the trim (declared, pinned by tests — see ``cut_display``) and
     grades the cut.
  3. THE ARTBOARD. ``og:title`` has nine checkers; the 1200x630 card image has
     dimension census (W283), dims regression (W364), effective-declaration
     parity (W434) and page-image crop fit (W173) — but NOTHING judges
     whether the TEXT ON THE ART survives the crop clients apply. The video
     overhaul is about to re-render every social card in the portfolio
     (PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md), so this gate ships first:
     ``--svg-manifest`` points at the SVG artboard sources and every ``<text>``
     box is judged against the declared client-crop safe margin.

Deliberately NOT here (owned elsewhere): presence/parity (W327/W341), alt
budgets and the ogp 420-char alt cap (W212/W326 — this tool only flags the
4096-byte Discord *preview-drop* threshold), image dimensions/ratio (W283/
W308/W364/W434), card-type requirements (W205).

Cited limits (verified live 2026-12-28 via ops/research/search_hub.py):
  https://docs.discord.com/developers/link-previews/overview
      title 70 bytes / 3 lines -> TRIMMED; description 350 bytes / 20 lines ->
      TRIMMED; og:site_name 256 chars -> NO PREVIEW AT ALL; image alt 4,096
      chars -> NO PREVIEW AT ALL; any URL 2,048 chars -> NO PREVIEW AT ALL;
      max 4 images per link.
  https://www.techcompare.app/open-graph-viewer/og-title-description-length
      (checked 2026-12-01) — WhatsApp bold title 2 lines / ~80 chars; Facebook,
      LinkedIn, Slack publish NO numeric cap; safe-for-all advice: title ~60
      chars, main point in first 80, 160 at most.
  https://twittercard.com/guides/card-titles-descriptions — "X documents a
      maximum of 70 characters for twitter:title and 200 for
      twitter:description. The same limits apply when X falls back to og:title
      and og:description." X's CURRENT developer pages no longer restate the
      numbers (tension recorded 2026-12-28; the row keeps 70/200 and says so).
  https://developers.facebook.com/docs/sharing/webmasters — no numeric cap;
      2-4 sentences; keep branding OUT of og:title.

Laws (F = finding, moves exit code; A = advisory, --strict promotes):
  T1  F title_utf8_over_limit          og:title over a byte budget (Discord 70B)
  T2  F title_over_limit               og:title over a char budget (X 70)
  T3  A title_over_convention          title over the 60-char safe-for-all row
  T4  A title_brand_suffix             title ends in "| <tail>" style branding
  T5  A title_breaks_mid_word          the reconstructed title cut is mid-word
  T6  F desc_utf8_over_limit           og:description over 350 bytes
  T7  F desc_over_limit                og:description over 200 chars
  T8  A desc_head_not_self_contained   no sentence end inside the first
                                       --head-chars of the visible text
  T9  A desc_over_convention           over the 160-char safe-for-all row
  A9  A desc_breaks_mid_word           the reconstructed description cut is
                                       mid-word
  H1  F sitename_over_hard_limit       og:site_name > 256 chars -> preview dropped
  H2  F alt_over_hard_limit            image alt > 4,096 chars -> preview dropped
  U1  F url_over_hard_limit            any url-bearing property > 2,048 chars
  I0  F image_count_over_limit         > 4 og:image declarations on one page
  S1  F svg_off_standard_canvas        artboard not 1200x630 (or size undeclared)
  S2  F svg_text_outside_safe_margin   a <text> box crosses the crop-safe margin
  S3  A svg_paint_touches_edge         a non-background paint bleeds to the edge
  M1  F source_missing                 a manifest source is absent/unreadable
  A0  A asset_unreadable               a declared rendered target is absent

Exit: 0 clean (no findings; with --strict, no advisories either) ·
1 findings recorded · 2 input/usage error. A malformed HTML page is a FINDING
about that page, never rc2; rc2 is reserved for bad invocations (missing
--root directory, unparseable/unknown-shaped --budgets or --svg-manifest,
safe-margin or head-chars out of range).

CLI:
  og_card_bounds_cli.py [--root DIR]... [--page SUBSTR]... [--out FILE]
      [--json] [--budgets FILE] [--head-chars N] [--safe-margin FRAC]
      [--svg-manifest FILE] [--generated-at ISO] [--strict]

Determinism: repo-relative sorted paths, no wall clock, no RNG; repeated runs
over the same tree are byte-identical.

LIMITS OF THE MODEL (declared, not guessed): line-based limits (Discord's
"3 lines"), font metrics (width = chars x 0.56em, ascent 0.80em, descent
0.25em), and per-client crop geometry beyond a centred margin are NOT
simulated; shapes whose size or transform cannot be parsed are counted in
``census.shapes_unresolved`` and left unjudged.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

TOOL = "og_card_bounds_cli.py"
SCHEMA = "l3-portfolio/og-card-bounds/v1"
WAVE = 472

SOURCE_DISCORD = "https://docs.discord.com/developers/link-previews/overview"
SOURCE_TECHCOMPARE = ("https://www.techcompare.app/open-graph-viewer/"
                      "og-title-description-length")
SOURCE_XDOC = "https://twittercard.com/guides/card-titles-descriptions"
SOURCE_FB = "https://developers.facebook.com/docs/sharing/webmasters"

# field -> the declared surfaces that feed it (X falls back to og:* per
# SOURCE_XDOC, so a budget on og:title judges twitter:title too).
FIELD_SURFACES = {
    "og:title": ("og:title", "twitter:title"),
    "og:description": ("og:description", "twitter:description"),
}

DEFAULT_BUDGETS = [
    {"platform": "discord", "field": "og:title", "limit": 70, "unit": "bytes",
     "consequence": "trimmed", "finding": True, "law": "T1", "source": SOURCE_DISCORD,
     "note": "70 bytes OR 3 lines, then trimmed"},
    {"platform": "discord", "field": "og:description", "limit": 350, "unit": "bytes",
     "consequence": "trimmed", "finding": True, "law": "T6", "source": SOURCE_DISCORD,
     "note": "350 bytes OR 20 lines, then trimmed"},
    {"platform": "x", "field": "og:title", "limit": 70, "unit": "chars",
     "consequence": "cut", "finding": True, "law": "T2", "source": SOURCE_XDOC,
     "note": "documented cap, applied to og:title on fallback; X's current "
             "developer pages no longer restate it (tension recorded "
             "2026-12-28)"},
    {"platform": "x", "field": "og:description", "limit": 200, "unit": "chars",
     "consequence": "cut", "finding": True, "law": "T7", "source": SOURCE_XDOC,
     "note": "200 characters"},
    {"platform": "safe-for-all", "field": "og:title", "limit": 60, "unit": "chars",
     "consequence": "advice", "finding": False, "law": "T3", "source": SOURCE_TECHCOMPARE,
     "note": "advice row: about 60 characters is safe on every platform"},
    {"platform": "safe-for-all", "field": "og:description", "limit": 160, "unit": "chars",
     "consequence": "advice", "finding": False, "law": "T9", "source": SOURCE_TECHCOMPARE,
     "note": "advice row: main point in the first 80, 160 at most"},
]

# Discord "over = NO PREVIEW AT ALL" limits. 420-char alt cap is owned by
# W212/W326; only the preview-drop threshold is judged here.
HARD_LIMITS = {
    "og:site_name": (256, "chars", "H1",
                     "Discord shows no preview at all over 256"),
    "og:image:alt": (4096, "chars", "H2",
                     "Discord shows no preview at all over 4,096 "
                     "(the 420-char ogp cap is owned by "
                     "check_og_alt_text_budget_cli.py)"),
    "twitter:image:alt": (4096, "chars", "H2",
                          "Discord shows no preview at all over 4,096"),
    "og:url": (2048, "chars", "U1", "Discord shows no preview at all"),
    "og:image": (2048, "chars", "U1", "Discord shows no preview at all"),
    "og:image:secure_url": (2048, "chars", "U1", "Discord shows no preview at all"),
    "twitter:image": (2048, "chars", "U1", "Discord shows no preview at all"),
}

# tail branding: a separator with whitespace on both sides, then the brand
SEPARATOR_RE = re.compile(r"\s[|\u2013\u2014\u00b7]\s+\S")
SENTENCE_END_RE = re.compile(r"[.!?:;\u2014\u2026]")

# Declared typography model for SVG text boxes (see LIMITS in the docstring).
FONT_EM_RATIO = 0.56
BASELINE_ABOVE = 0.80
BASELINE_BELOW = 0.25
BACKOFF_WINDOW = 12          # chars a client backs off to find a space
STANDARD_CANVAS = (1200.0, 630.0)


def die(msg: str) -> None:
    print(f"{TOOL}: {msg}", file=sys.stderr)
    raise SystemExit(2)


def norm(v: str) -> str:
    """Decode entities, collapse whitespace runs to a single space."""
    return re.sub(r"\s+", " ", html.unescape(v or "")).strip()


def unit_len(value: str, unit: str) -> int:
    return len(value.encode("utf-8")) if unit == "bytes" else len(value)


# --------------------------------------------------------------------------
# The declared cut model (pinned by tests; the repo cannot measure a client)
# --------------------------------------------------------------------------
def cut_display(value: str, limit: int, unit: str):
    """Reconstruct what a client SHOWS when it trims at ``limit`` units.

    Declared model:
      1. Trim to ``limit``. A BYTE budget cuts at the last whole character
         whose UTF-8 sequence still fits — never mid-codepoint (mojibake).
      2. Back off to the last space within ``BACKOFF_WINDOW`` characters of
         the cut so the tail is not a broken word; if the window has no
         space the hard cut stands (mid-word).
      3. The ellipsis signals the trim and consumes no budget.
    Returns (shown, was_cut, broke_mid_word).
    """
    if unit_len(value, unit) <= limit:
        return value, False, False
    if unit == "bytes":
        enc = value.encode("utf-8")[:limit]
        shown = enc.decode("utf-8", errors="ignore")
    else:
        shown = value[:limit]
    window = shown[-BACKOFF_WINDOW:]
    j = max(window.rfind(" "), window.rfind("\u00a0"))
    if j >= 0:
        return shown[:len(shown) - len(window) + j].rstrip(), True, False
    return shown.rstrip(), True, True


def tail_words(value: str, shown: str) -> int:
    rest = value[len(shown):] if value.startswith(shown) else value
    return len([w for w in rest.split() if w])


# --------------------------------------------------------------------------
# HTML extraction
# --------------------------------------------------------------------------
class MetaGrab(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.props: dict[str, list[tuple[int, str]]] = {}
        self.parse_error: str | None = None

    def handle_starttag(self, tag, attrs):
        if tag != "meta":
            return
        key = dict(attrs)
        name = (key.get("property") or key.get("name") or "").strip().lower()
        if name in FIELD_SURFACES["og:title"] + FIELD_SURFACES["og:description"] \
                + tuple(HARD_LIMITS) + ("twitter:card",):
            self.props.setdefault(name, []).append((self.getpos()[0], key.get("content") or ""))


def read_page(path: Path) -> MetaGrab:
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        g = MetaGrab()
        g.parse_error = f"unreadable: {exc}"
        return g
    g = MetaGrab()
    try:
        g.feed(raw)
        g.close()
    except Exception as exc:
        g.parse_error = f"{type(exc).__name__}: {exc}"
    return g


# --------------------------------------------------------------------------
# Judging: text surfaces
# --------------------------------------------------------------------------
def judge_page(rel: str, grab: MetaGrab, budgets, head_chars, rows, matrix, declared):
    if grab.parse_error:
        rows.append({"law": "M1", "code": "source_missing", "severity": "finding",
                     "page": rel,
                     "message": f"unparsable document: {grab.parse_error}",
                     "detail": {}})
    wanted = set(FIELD_SURFACES["og:title"]) | set(FIELD_SURFACES["og:description"]) \
        | set(HARD_LIMITS)
    surfaces = {name: norm(entries[-1][1]) for name, entries in grab.props.items()
                if name in wanted}
    for surf, entries in grab.props.items():
        if surf in declared:
            declared[surf] += len(entries)

    for b in budgets:
        field = b["field"]
        for surf in FIELD_SURFACES.get(field, (field,)):
            value = surfaces.get(surf)
            if value is None:
                continue
            measured = unit_len(value, b["unit"])
            shown, cut, mid = cut_display(value, b["limit"], b["unit"])
            over = measured > b["limit"]
            matrix.append({
                "page": rel, "platform": b["platform"], "surface": surf,
                "field": field, "unit": b["unit"], "limit": b["limit"],
                "measured": measured, "over": over, "cut": cut,
                "shown_chars": len(shown), "mid_word": mid,
                "tail_words": tail_words(value, shown) if cut else 0,
                "shown": shown,
            })
            if not over:
                continue
            over_by = measured - b["limit"]
            tail = f"; a reader sees \u201c{shown}\u2026\u201d" if cut else ""
            rows.append({
                "law": b["law"], "code": LAW_CODE[b["law"]],
                "severity": "finding" if b["finding"] else "advisory",
                "page": rel,
                "message": (f"{surf} is {measured} {b['unit']} for "
                            f"{b['platform']} (budget {b['limit']}, "
                            f"+{over_by}){tail}"),
                "detail": {"platform": b["platform"], "measured": measured,
                           "limit": b["limit"], "unit": b["unit"],
                           "mid_word": mid,
                           "tail_words": tail_words(value, shown) if cut else 0},
            })
            if cut and mid:
                rows.append({
                    "law": "T5" if "title" in field else "A9",
                    "code": LAW_CODE["T5" if "title" in field else "A9"],
                    "severity": "advisory", "page": rel,
                    "message": (f"{surf} cuts mid-word on {b['platform']} at "
                                f"{b['limit']} {b['unit']}: \u201c{shown[-24:]}\u2026\u201d"),
                    "detail": {"platform": b["platform"], "shown": shown},
                })
            if cut and field == "og:description" and not SENTENCE_END_RE.search(
                    shown[:head_chars]):
                rows.append({
                    "law": "T8", "code": LAW_CODE["T8"], "severity": "advisory",
                    "page": rel,
                    "message": (f"{surf} reaches no sentence end inside the "
                                f"first {head_chars} visible characters — the "
                                f"card shows a fragment with no point"),
                    "detail": {"head_chars": head_chars,
                               "window": shown[:head_chars]},
                })

    for surf, value in surfaces.items():
        if "title" == surf.split(":")[-1] and value and SEPARATOR_RE.search(value):
            rows.append({
                "law": "T4", "code": LAW_CODE["T4"], "severity": "advisory",
                "page": rel,
                "message": (f"{surf} ends in branding \u201c{value[-40:]}\u201d — "
                            f"Facebook asks that og:title carry no site name "
                            f"({SOURCE_FB})"),
                "detail": {},
            })
        if value == "":
            rows.append({
                "law": "T2" if surf.endswith("title") else
                       "T7" if surf.endswith("description") else "U1",
                "code": LAW_CODE["T2" if surf.endswith("title") else
                                  "T7" if surf.endswith("description") else "U1"],
                "severity": "finding", "page": rel,
                "message": f"{surf} is declared EMPTY — clients show nothing",
                "detail": {},
            })

    for surf, (limit, unit, law, why) in HARD_LIMITS.items():
        value = surfaces.get(surf)
        if value is None:
            continue
        measured = unit_len(value, unit)
        if measured > limit:
            rows.append({
                "law": law, "code": LAW_CODE[law], "severity": "finding",
                "page": rel,
                "message": (f"{surf} is {measured} {unit}, hard limit {limit} "
                            f"— {why}"),
                "detail": {"surface": surf, "measured": measured, "limit": limit},
            })

    n_img = len(grab.props.get("og:image", []))
    if n_img > 4:
        rows.append({
            "law": "I0", "code": LAW_CODE["I0"], "severity": "finding",
            "page": rel,
            "message": (f"og:image declared {n_img} times; Discord takes 4 per "
                        f"link and the source states the preview is dropped "
                        f"beyond that"),
            "detail": {"count": n_img},
        })


LAW_CODE = {
    "T1": "title_utf8_over_limit", "T2": "title_over_limit",
    "T3": "title_over_convention", "T4": "title_brand_suffix",
    "T5": "title_breaks_mid_word", "T6": "desc_utf8_over_limit",
    "T7": "desc_over_limit", "T8": "desc_head_not_self_contained",
    "T9": "desc_over_convention",
    "A9": "desc_breaks_mid_word", "H1": "sitename_over_hard_limit",
    "H2": "alt_over_hard_limit", "U1": "url_over_hard_limit",
    "I0": "image_count_over_limit", "S1": "svg_off_standard_canvas",
    "S2": "svg_text_outside_safe_margin", "S3": "svg_paint_touches_edge",
    "M1": "source_missing", "A0": "asset_unreadable",
}


# --------------------------------------------------------------------------
# SVG artboard model
# --------------------------------------------------------------------------
NUM_RE = re.compile(r"-?\d*\.?\d+(?:[eE][-+]?\d+)?")
ATTR_RE = re.compile(r'([\w:-]+)\s*=\s*"([^"]*)"')


def nums(attr: str | None) -> list[float]:
    return [float(n) for n in NUM_RE.findall(attr)] if attr else []


def parse_transform_chain(chain: list[str]):
    """Accumulate translate()/scale() into (tx, ty, s); None if unsupported."""
    tx = ty = 0.0
    s = 1.0
    for t in chain:
        for name, args in re.findall(
                r"(translate|scale|rotate|matrix|skewX|skewY)\s*\(([^)]*)\)", t):
            n = nums(args)
            if name == "translate":
                tx += n[0] if n else 0.0
                ty += n[1] if len(n) > 1 else 0.0
            elif name == "scale":
                s *= n[0] if n else 1.0
            else:
                return None      # rotate/matrix/skew: refuse to guess geometry
    return tx, ty, s


def _attrs(raw: str) -> dict:
    return dict(ATTR_RE.findall(raw or ""))


class Artboard:
    def __init__(self, text: str) -> None:
        m = re.search(r"<svg\b([^>]*)>", text, re.I)
        at = _attrs(m.group(1)) if m else {}
        vb = nums(at.get("viewBox"))
        self.width, self.height = nums(at.get("width")), nums(at.get("height"))
        if len(vb) == 4 and vb[2] > 0 and vb[3] > 0:
            self.artboard: tuple[float, float] | None = (vb[2], vb[3])
        elif self.width and self.height and self.width[0] > 0 and self.height[0] > 0:
            self.artboard = (self.width[0], self.height[0])
        else:
            self.artboard = None
        self.texts: list[dict] = []
        self.paints: list[dict] = []
        self.unresolved = 0
        self._walk(text)

    def _walk(self, text: str) -> None:
        tag_re = re.compile(
            r"<(?P<tag>svg|g|text|rect|image)\b(?P<attrs>[^>]*/?)>", re.I)
        stack: list[list[str]] = []
        for m in tag_re.finditer(text):
            tag = m.group("tag").lower()
            attrs = _attrs(m.group("attrs"))
            self_closing = m.group("attrs").rstrip().endswith("/")
            if tag == "svg":
                stack.append([attrs["transform"]] if attrs.get("transform") else [])
                continue
            if tag == "g":
                if self_closing:
                    continue
                stack.append(stack[-1][:] if stack else [])
                if attrs.get("transform"):
                    stack[-1].append(attrs["transform"])
                continue
            chain = [t for frame in stack for t in frame]
            if attrs.get("transform"):
                chain = chain + [attrs["transform"]]
            if tag == "text":
                if self_closing:
                    continue
                end = text.find("</text>", m.end())
                if end < 0:
                    self.unresolved += 1
                    continue
                body = re.sub(r"<[^>]+>", "\n", text[m.end():end])
                self.add_text(attrs, html.unescape(body), chain)
                continue
            if tag in ("rect", "image"):
                self._shape(tag, attrs, chain)

    def _shape(self, tag, attrs, chain):
        tr = parse_transform_chain(chain)
        x, y = nums(attrs.get("x")) or [0.0], nums(attrs.get("y")) or [0.0]
        w, h = nums(attrs.get("width")), nums(attrs.get("height"))
        if tag == "rect":
            if (attrs.get("fill") or "").strip().lower() in ("none", "transparent"):
                return
        if tr is None or not w or not h:
            self.unresolved += 1
            return
        tx, ty, s = tr
        box = {"tag": tag, "x": tx + x[0] * s, "y": ty + y[0] * s,
               "w": w[0] * s, "h": h[0] * s}
        if tag == "rect":
            box["fill"] = (attrs.get("fill") or "").strip().lower()
        self.paints.append(box)

    def add_text(self, attrs, content, chain) -> None:
        if not content.strip():
            return
        tr = parse_transform_chain(chain + ([attrs["transform"]]
                                           if attrs.get("transform") else []))
        x, y = nums(attrs.get("x")) or [0.0], nums(attrs.get("y")) or [0.0]
        fs = nums(attrs.get("font-size"))
        if tr is None or not fs:
            # No declared font-size or an unsupported transform: the box
            # cannot be modelled. Counted, never guessed.
            self.unresolved += 1
            return
        tx, ty, s = tr
        size = fs[0] * s
        lines = [ln for ln in content.split("\n") if ln.strip()]
        widest = max((len(ln.strip()) for ln in lines), default=0)
        w = widest * FONT_EM_RATIO * size
        anchor = (attrs.get("text-anchor") or "start").lower()
        x0 = tx + x[0] * s
        if anchor == "middle":
            x0 -= w / 2
        elif anchor in ("end", "right"):
            x0 -= w
        yb = ty + y[0] * s
        n = max(len(lines) - 1, 0)
        self.texts.append({
            "x0": x0, "x1": x0 + w,
            "y0": yb - BASELINE_ABOVE * size - n * size * 1.2,
            "y1": yb + BASELINE_BELOW * size,
            "font_size": round(size, 2),
            "preview": " ".join(content.split())[:48],
        })


# --------------------------------------------------------------------------
# Judging: SVG artboards
# --------------------------------------------------------------------------
def judge_artboards(entries, base: Path, margin_frac, rows, census, root_for):
    for e in entries:
        src = e.get("svg") if isinstance(e, dict) else e
        if not src:
            die(f"--svg-manifest row has no 'svg': {e!r}")
        label = root_for(str(src))
        path = next((p for p in (Path(src), base / src) if p.is_file()), None)
        census["svg_sources_judged"] += 1
        if path is None:
            rows.append({"law": "M1", "code": LAW_CODE["M1"], "severity": "finding",
                         "page": label,
                         "message": "declared card source is absent", "detail": {}})
            continue
        try:
            ab = Artboard(path.read_text(encoding="utf-8", errors="replace"))
        except OSError as exc:
            rows.append({"law": "M1", "code": LAW_CODE["M1"], "severity": "finding",
                         "page": label, "message": f"card source unreadable: {exc}",
                         "detail": {}})
            continue
        if ab.artboard is None:
            rows.append({"law": "S1", "code": LAW_CODE["S1"], "severity": "finding",
                         "page": label,
                         "message": ("artboard declares neither viewBox nor "
                                     "width/height — the crop cannot be "
                                     "judged; 1200x630 is the target"),
                         "detail": {}})
        else:
            W, H = ab.artboard
            if (W, H) != STANDARD_CANVAS:
                rows.append({"law": "S1", "code": LAW_CODE["S1"], "severity": "finding",
                             "page": label,
                             "message": (f"artboard is {W:g}\u00d7{H:g}, not the "
                                         f"recommended 1200\u00d7630 og:image"),
                             "detail": {"width": W, "height": H}})
            m = margin_frac * min(W, H)
            box = (m, m, W - m, H - m)
            for t in ab.texts:
                side = ("left" if t["x0"] < box[0] else
                        "right" if t["x1"] > box[2] else
                        "top" if t["y0"] < box[1] else
                        "bottom" if t["y1"] > box[3] else None)
                if side:
                    rows.append({
                        "law": "S2", "code": LAW_CODE["S2"], "severity": "finding",
                        "page": label,
                        "message": (f"\u201c{t['preview']}\u201d crosses the "
                                    f"{m:.0f}px {side} safe margin "
                                    f"(clear box {box[0]:.0f}\u2013{box[2]:.0f} "
                                    f"\u00d7 {box[1]:.0f}\u2013{box[3]:.0f}; text "
                                    f"box x {t['x0']:.0f}\u2013{t['x1']:.0f}, "
                                    f"y {t['y0']:.0f}\u2013{t['y1']:.0f}) — a "
                                    f"headline pinned where clients crop"),
                        "detail": {"text": t["preview"], "side": side,
                                   "x0": round(t["x0"], 1), "x1": round(t["x1"], 1),
                                   "margin": round(m, 1)},
                    })
            for pbox in ab.paints:
                if pbox["tag"] == "rect" and pbox["w"] >= W * 0.97 and pbox["h"] >= H * 0.97:
                    continue      # full-bleed background by design
                if (pbox["x"] <= 0 or pbox["y"] <= 0
                        or pbox["x"] + pbox["w"] >= W or pbox["y"] + pbox["h"] >= H):
                    rows.append({
                        "law": "S3", "code": LAW_CODE["S3"], "severity": "advisory",
                        "page": label,
                        "message": (f"a <{pbox['tag']}> "
                                    f"({pbox['x']:.0f},{pbox['y']:.0f} "
                                    f"{pbox['w']:.0f}\u00d7{pbox['h']:.0f}) bleeds "
                                    f"to the artboard edge — client crops cut it "
                                    f"mid-shape"),
                        "detail": {"tag": pbox["tag"]},
                    })
            census["shapes_unresolved"] += ab.unresolved
        target = e.get("target") if isinstance(e, dict) else None
        if target:
            tp = next((p for p in (Path(target), base / target) if p.is_file()), None)
            if tp is None:
                rows.append({"law": "A0", "code": LAW_CODE["A0"], "severity": "advisory",
                             "page": label,
                             "message": f"declared rendered target {target} is absent",
                             "detail": {}})


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------
def render_md(payload: dict) -> str:
    c = payload["census"]
    o = ["# OpenGraph card BOUNDS audit", "",
         f"Schema `{SCHEMA}` \u00b7 `{TOOL}` \u00b7 wave {payload['wave']} \u00b7 "
         f"{payload['lane']}", ""]
    if payload.get("generated_at"):
        o.append(f"_generated_at: {payload['generated_at']}_  ")
    o += [f"Pages **{c['pages_scanned']}** \u00b7 matrix cells **{c['cells']}** \u00b7 "
          f"artboards **{c['svg_sources_judged']}** \u00b7 unmodellable svg shapes "
          f"**{c['shapes_unresolved']}**", "",
          f"**Findings {len(payload['findings'])} \u00b7 advisories "
          f"{len(payload['advisories'])} \u00b7 exit {payload['exit_code']}**", ""]

    over = [r for r in payload["matrix"] if r["over"]]
    o += [f"## Budget matrix — only cells at or over budget "
          f"({len(over)} of {len(payload['matrix'])})", ""]
    if over:
        o += ["|page|surface|platform|unit|budget|measured|visible tail|mid-word|words lost|",
              "|---|---|---|---|---:|---:|---|:-:|---:|"]
        for r in over[:80]:
            shown = r["shown"]
            if len(shown) > 42:
                shown = shown[:42] + "\u2026"
            o.append(f"|{r['page']}|{r['surface']}|{r['platform']}|{r['unit']}|"
                     f"{r['limit']}|{r['measured']}|`{shown}`|"
                     f"{'YES' if r['mid_word'] else 'no'}|{r['tail_words']}|")
        if len(over) > 80:
            o.append(f"\u2026 {len(over) - 80} more (full matrix in --json)")
    else:
        o.append("every declared surface fits every budget")

    for label, key in (("Findings", "findings"), ("Advisories", "advisories")):
        o += ["", f"## {label} ({len(payload[key])})", ""]
        if not payload[key]:
            o.append("none")
            continue
        by: dict[str, list] = {}
        for f in payload[key]:
            by.setdefault(f"{f['law']} {f['code']}", []).append(f)
        for law in sorted(by):
            fs = by[law]
            o.append(f"- **{law}** \u00d7{len(fs)}")
            for f in fs[:14]:
                o.append(f"  - `{f['page']}` \u2014 {f['message']}")
            if len(fs) > 14:
                o.append(f"  - \u2026 {len(fs) - 14} more")

    o += ["", "## Declared budgets (cited)", ""]
    for b in payload["budgets"]:
        note = f" \u2014 {b['note']}" if b.get("note") else ""
        o.append(f"- {b['platform']} / {b['field']}: {b['limit']} {b['unit']} "
                 f"({b['consequence']}, {'finding' if b['finding'] else 'advisory'}) "
                 f"{b['source']}{note}")
    o += ["", "## Hard limits — over means the preview is DROPPED, not trimmed", ""]
    for k, (v, u, _law, why) in HARD_LIMITS.items():
        o.append(f"- `{k}` {v} {u} \u2014 {why}")
    o += ["", "## The cut model is declared, not measured", "",
          "No client renderer can be measured from this repo. ``cut_display`` "
          "implements: trim to budget (byte budgets cut at the last whole "
          "character, never a continuation byte), back off to the last space "
          "within 12 characters, else report a mid-word cut. The ellipsis "
          "consumes no budget. Line-based limits (Discord's \"3 lines\") and "
          "true per-client crop geometry are OUT OF SCOPE; unresolved SVG "
          "shapes are counted in the census, never guessed. SVG typography "
          "uses the declared model: advance 0.56em, ascent 0.80em, descent "
          "0.25em, line gap 1.2em, honouring text-anchor and g-level "
          "translate/scale.", "",
          "## Incumbents (three new axes; nothing duplicated)", "",
          "- W205 ``tools/check_og_card_lengths.py`` — chars only. Byte lens "
          "here is the gap it leaves for Discord.",
          "- W212/W326 — alt budgets incl. the ogp 420 cap; here only the "
          "4,096 preview-drop threshold.",
          "- W283/W308/W364/W434/W173 — declared dims, ratio, parity, page "
          "crop. None looks inside the art; ``--svg-manifest`` does.",
          "- W320 ``tools/og_preview_card_html.py`` renders a mockup; this "
          "judges the real declarations.", "",
          f"_Total: {len(payload['findings'])} finding(s), "
          f"{len(payload['advisories'])} advisory(ies)._", ""]
    return "\n".join(o)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog=TOOL, description=__doc__.splitlines()[0])
    ap.add_argument("--root", action="append", default=None,
                    help="directory to walk for *.html (repeatable; default: site)")
    ap.add_argument("--page", action="append", default=[],
                    help="only judge pages whose relative path contains SUBSTR")
    ap.add_argument("--out", help="write the report to FILE as well as stdout")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of Markdown")
    ap.add_argument("--budgets", help="JSON file replacing/extending budget rows")
    ap.add_argument("--head-chars", type=int, default=80)
    ap.add_argument("--safe-margin", type=float, default=0.05,
                    help="fraction of the artboard SHORT edge kept clear (default 0.05)")
    ap.add_argument("--svg-manifest", help="JSON list of card artboard sources")
    ap.add_argument("--generated-at", default=None)
    ap.add_argument("--strict", action="store_true",
                    help="advisories move the exit code too")
    args = ap.parse_args(argv)

    if args.head_chars <= 0:
        die("--head-chars must be positive")
    if not 0.0 <= args.safe_margin < 0.5:
        die("--safe-margin must be in [0, 0.5)")
    roots = [Path(r) for r in (args.root or ["site"])]
    for r in roots:
        if not r.is_dir():
            die(f"--root is not a directory: {r}")

    budgets = [dict(b) for b in DEFAULT_BUDGETS]
    if args.budgets:
        bp = Path(args.budgets)
        if not bp.is_file():
            die(f"--budgets file not found: {bp}")
        try:
            loaded = json.loads(bp.read_text(encoding="utf-8"))
        except ValueError as exc:
            die(f"--budgets is not valid JSON: {exc}")
        rows_in = loaded.get("budgets") if isinstance(loaded, dict) else loaded
        if not isinstance(rows_in, list):
            die('--budgets must be a list or {"budgets": [...]}')
        merged = {(b["platform"], b["field"], b["unit"]): b for b in budgets}
        for b in rows_in:
            if not isinstance(b, dict) or not all(
                    k in b for k in ("platform", "field", "limit", "unit")):
                die(f"--budgets row is incomplete: {b!r}")
            if b["unit"] not in ("chars", "bytes"):
                die(f"--budgets unit must be chars|bytes, got {b['unit']!r}")
            if not isinstance(b["limit"], int) or isinstance(b["limit"], bool) \
                    or b["limit"] <= 0:
                die(f"--budgets limit must be a positive int: {b['limit']!r}")
            if b["field"] not in FIELD_SURFACES and b["field"] not in HARD_LIMITS:
                die(f"--budgets field is unknown: {b['field']!r}")
            key = (b["platform"], b["field"], b["unit"])
            if key in merged:            # override keeps law/severity/source
                b = {**merged[key], **b}
            b.setdefault("consequence", "cut")
            b.setdefault("finding", True)
            b.setdefault("source", "")
            b.setdefault("note", "")
            if b["finding"] and "law" not in b:
                die(f"--budgets custom finding row must name a law: {b!r}")
            if not b["finding"]:
                b.setdefault("law", "T3" if "title" in b["field"] else "T9")
            merged[key] = b
        budgets = [merged[k] for k in sorted(merged)]

    rows: list[dict] = []
    matrix: list[dict] = []
    census = {"pages_scanned": 0, "cells": 0, "svg_sources_judged": 0,
              "shapes_unresolved": 0,
              "declared": {k: 0 for k in
                           list(FIELD_SURFACES["og:title"]) +
                           list(FIELD_SURFACES["og:description"]) + list(HARD_LIMITS)}}
    declared = census["declared"]
    files: list[Path] = []
    seen: set[str] = set()
    for r in roots:
        for p in sorted(r.rglob("*.html")):
            rel = p.as_posix()
            if rel in seen or (args.page and not any(s in rel for s in args.page)):
                continue
            seen.add(rel)
            files.append(p)
    for p in files:
        census["pages_scanned"] += 1
        before = len(matrix)
        judge_page(p.as_posix(), read_page(p), budgets, args.head_chars,
                   rows, matrix, declared)
        census["cells"] += len(matrix) - before

    if args.svg_manifest:
        mp = Path(args.svg_manifest)
        if not mp.is_file():
            die(f"--svg-manifest not found: {mp}")
        try:
            doc = json.loads(mp.read_text(encoding="utf-8"))
        except ValueError as exc:
            die(f"--svg-manifest is not valid JSON: {exc}")
        entries = doc.get("sources") if isinstance(doc, dict) else doc
        if not isinstance(entries, list):
            die('--svg-manifest must be a list or {"sources": [...]}')

        def root_for(src: str) -> str:
            for r in roots:
                try:
                    return str(Path(src).resolve().relative_to(r.resolve()))
                except (ValueError, OSError):
                    pass
            return src
        judge_artboards(entries, mp.parent, args.safe_margin, rows, census, root_for)

    findings = [r for r in rows if r["severity"] == "finding"]
    advisories = [r for r in rows if r["severity"] == "advisory"]
    rc = 1 if findings or (args.strict and advisories) else 0
    payload = {
        "schema": SCHEMA, "tool": TOOL, "wave": WAVE, "lane": "mm4_ci_portfolio",
        "generated_at": args.generated_at,
        "roots": sorted({r.as_posix() for r in roots}),
        "strict": args.strict, "safe_margin_fraction": args.safe_margin,
        "head_chars": args.head_chars,
        "standard_canvas": list(STANDARD_CANVAS),
        "sources": {"discord": SOURCE_DISCORD, "x": SOURCE_XDOC,
                    "advice_table": SOURCE_TECHCOMPARE, "facebook": SOURCE_FB},
        "budgets": budgets,
        "hard_limits": {k: {"limit": v[0], "unit": v[1], "law": v[2], "why": v[3]}
                        for k, v in HARD_LIMITS.items()},
        "census": census, "matrix": matrix,
        "findings": findings, "advisories": advisories, "exit_code": rc,
    }
    text = json.dumps(payload, indent=2, ensure_ascii=True) if args.json \
        else render_md(payload)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"wrote {args.out}", file=sys.stderr)
    print(text)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
