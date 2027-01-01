"""Critical WOFF2 weight picker for font preload hints (stdlib only).

Benchmark pages ship four weights of two families; the naive build
emits a ``<link rel="preload">`` for every one and the above-the-fold
budget dies before the hero image starts (each preload competes with
critical resources — preloading 5 weights is almost always worse than
preloading 1, https://web.dev/articles/codelab-preload-web-fonts,
https://fontcompressor.com/blog/preload-woff2-fonts). This module is
the selection law:

  * ONLY ``.woff2`` faces qualify (query strings tolerated:
    ``/f/x.woff2?v=2``); ``.woff``/``.ttf``/``.otf`` are filtered out,
    silently — format is a filter, not a caller bug.
  * URL SCHEME IS SECURITY: only relative, same-origin, and http(s)
    URLs pass; ``data:``/``javascript:``/any other scheme raises
    ``FontPreloadError`` (preload is an eager fetch, never a data
    smuggling channel).
  * ABOVE-THE-FOLD FIRST: candidates rank by their ``above_fold``
    usage count (int or bool; absent = 0), then ascending CSS weight,
    then family, then URL — a FULL sort key, so two runs over the
    same input emit byte-identical hint lists (deterministic builds).
  * CAPPED: at most ``max_hints`` hints (default 2, hard ceiling 5 —
    web.dev recommends 1-2 per page) and, when face sizes are known,
    at most ``max_bytes`` of them; a face that would overflow the
    budget is SKIPPED and the next candidate gets the slot (greedy in
    priority order, deterministic). Unknown size = 0 bytes.
  * DEDUPED: the same URL twice keeps the FIRST occurrence (input
    order wins over rank order, matching how a bundler emits tags).

Every emitted hint carries ``crossorigin="anonymous"``: fonts are
fetched in CORS mode even when self-hosted, so a preload WITHOUT the
attribute is a second, separate download — the classic preload-makes-
things-slower trap (https://www.htmhell.dev/adventcalendar/2024/25/,
https://stackoverflow.com/q/70183153). ``as="font"``,
``type="font/woff2"`` and ``fetchpriority="high"`` follow web.dev's
recommended markup.

Input: list of dicts ``{family, url, weight, style, above_fold?,
bytes?}``. ``weight``: CSS number 1-1000 (int, float, or digit
string; bool rejected). ``style``: ``"normal"``/``"italic"``.
Output: hint dicts + ``render_preload_links`` -> escaped HTML.
No I/O, no network, no ``tools/*_cli.py`` wrapper.
"""
from __future__ import annotations

import html
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/font-preload-pick/v1"

#: web.dev: preload 1-2 fonts per page; beyond ~3 the competition
#: cost outweighs the discovery gain.
MAX_HINTS_CEILING = 5
DEFAULT_MAX_HINTS = 2
_STYLES = ("normal", "italic")


class FontPreloadError(ValueError):
    """A candidate is malformed: bad scheme, type, weight, or style."""


def _check_url(url, index: int) -> str:
    """Return the URL if its scheme is safe for an eager preload."""
    if not isinstance(url, str) or not url.strip():
        raise FontPreloadError(f"candidate {index}: url must be a "
                               f"non-empty str, got {url!r}")
    url = url.strip()
    scheme = urlsplit(url).scheme.lower()
    if scheme not in ("", "http", "https"):
        raise FontPreloadError(
            f"candidate {index}: scheme {scheme!r} is not allowed for "
            f"preload hints (relative/http(s) only)")
    return url


def _check_weight(weight, index: int) -> int:
    """CSS font-weight: int 1..1000; digit strings accepted; bool no."""
    if isinstance(weight, bool):
        raise FontPreloadError(f"candidate {index}: weight must be a "
                               f"number 1-1000, got bool")
    if isinstance(weight, str):
        weight = weight.strip()
        if not weight.isdigit():
            raise FontPreloadError(f"candidate {index}: weight must be "
                                   f"a number 1-1000, got {weight!r}")
        weight = int(weight)
    if isinstance(weight, float):
        if not weight.is_integer():
            raise FontPreloadError(f"candidate {index}: weight must be "
                                   f"an integer 1-1000, got {weight!r}")
        weight = int(weight)
    if not isinstance(weight, int) or not 1 <= weight <= 1000:
        raise FontPreloadError(f"candidate {index}: weight must be an "
                               f"integer 1-1000, got {weight!r}")
    return weight


def _is_woff2(url: str) -> bool:
    return urlsplit(url).path.lower().endswith(".woff2")


def _coerce_above_fold(value, index: int) -> int:
    """above_fold: bool or non-negative int; None/absent = 0."""
    if value is None:
        return 0
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, int):
        if value < 0:
            raise FontPreloadError(f"candidate {index}: above_fold must "
                                   f"be >= 0, got {value!r}")
        return value
    raise FontPreloadError(f"candidate {index}: above_fold must be bool "
                           f"or int, got {type(value).__name__}")


def _coerce_bytes(value, index: int) -> int:
    """bytes: non-negative int or None (unknown -> treated as 0)."""
    if value is None:
        return 0
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise FontPreloadError(f"candidate {index}: bytes must be a "
                               f"non-negative int or None, got {value!r}")
    return value


def _validate_candidate(cand, index: int) -> dict:
    if not isinstance(cand, dict):
        raise FontPreloadError(f"candidate {index}: must be a dict, got "
                               f"{type(cand).__name__}")
    family = cand.get("family")
    if not isinstance(family, str) or not family.strip():
        raise FontPreloadError(f"candidate {index}: family must be a "
                               f"non-empty str, got {family!r}")
    style = cand.get("style", "normal")
    if not isinstance(style, str) or style.lower() not in _STYLES:
        raise FontPreloadError(f"candidate {index}: style must be one of "
                               f"{_STYLES}, got {style!r}")
    return {
        "family": family.strip(),
        "url": _check_url(cand.get("url"), index),
        "weight": _check_weight(cand.get("weight"), index),
        "style": style.lower(),
        "above_fold": _coerce_above_fold(cand.get("above_fold"), index),
        "bytes": _coerce_bytes(cand.get("bytes"), index),
        "order": index,
    }


def _dedupe(candidates: list[dict]) -> list[dict]:
    """Same URL twice: keep the FIRST occurrence (input order wins)."""
    seen: set[str] = set()
    out = []
    for cand in candidates:
        key = cand["url"].casefold()
        if key in seen:
            continue
        seen.add(key)
        out.append(cand)
    return out


def _rank_key(cand: dict):
    """Full sort key: above-fold count, then weight, family, URL.

    No field pair can tie (input order breaks residue), so sorted()
    output is a pure function of the input list — byte-identical
    across runs and Python versions.
    """
    return (-cand["above_fold"], cand["weight"], cand["family"].casefold(),
            cand["url"].casefold(), cand["order"])


def pick_font_preloads(fonts: list[dict], *, max_hints: int =
                       DEFAULT_MAX_HINTS,
                       max_bytes: int | None = None) -> list[dict]:
    """Return the preload-hint picks in emission order (best first).

    ``fonts``: ``{family, url, weight, style, above_fold?, bytes?}``
    dicts; non-woff2 faces are filtered silently. ``max_hints``:
    0..MAX_HINTS_CEILING. ``max_bytes``: optional total budget; a
    face that would overflow is skipped for the next candidate.
    Never mutates the input; the result is fresh dicts minus the
    internal ``order`` bookkeeping.
    """
    if isinstance(max_hints, bool) or not isinstance(max_hints, int):
        raise FontPreloadError(f"max_hints must be an int 0-"
                               f"{MAX_HINTS_CEILING}, got {max_hints!r}")
    if not 0 <= max_hints <= MAX_HINTS_CEILING:
        raise FontPreloadError(f"max_hints must be 0-{MAX_HINTS_CEILING}, "
                               f"got {max_hints!r}")
    if max_bytes is not None:
        if (isinstance(max_bytes, bool) or not isinstance(max_bytes, int)
                or max_bytes < 0):
            raise FontPreloadError("max_bytes must be a non-negative int "
                                   f"or None, got {max_bytes!r}")
    # Runtime re-gate: callers arrive from JSON, so the annotated type
    # is not a promise. `object` keeps the guard reachable under static
    # analysis.
    rows_in: object = fonts
    if not isinstance(rows_in, list):
        raise FontPreloadError("fonts must be a list of dicts")

    validated = [_validate_candidate(c, i) for i, c in enumerate(rows_in)]
    qualified = [c for c in validated if _is_woff2(c["url"])]
    picks: list[dict] = []
    used = 0
    for cand in sorted(_dedupe(qualified), key=_rank_key):
        if len(picks) >= max_hints:
            break
        if max_bytes is not None and used + cand["bytes"] > max_bytes:
            continue  # budget-bound: skip this face, try the next
        used += cand["bytes"]
        picks.append({
            "url": cand["url"],
            "family": cand["family"],
            "weight": cand["weight"],
            "style": cand["style"],
            "as": "font",
            "type": "font/woff2",
            "crossorigin": "anonymous",
            "fetchpriority": "high",
        })
    return picks


def render_preload_links(picks: list[dict]) -> str:
    """One ``<link rel="preload" ...>`` per pick, emission order.

    Attribute order is FIXED so output is byte-comparable, and href
    is HTML-escaped (quotes included) — URLs carry ``&subset=`` and
    the build diff cannot afford entity drift.
    """
    lines = []
    for pick in picks:
        href = html.escape(pick["url"], quote=True)
        lines.append(
            f'<link rel="preload" href="{href}" as="font" '
            f'type="font/woff2" crossorigin="anonymous" '
            f'fetchpriority="high">')
    return "\n".join(lines)
