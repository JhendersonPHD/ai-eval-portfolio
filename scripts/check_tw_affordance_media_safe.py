#!/usr/bin/env python3
"""Wave 439: .tw scroll-affordance gate, @media-aware, reset-aware cascade.

check_all_tables_scroll.py proves every <table> sits in a focusable, labelled
.tw scroll region — but a scroll region the user cannot SEE is scrollable only
if they already know. NN/g (https://www.nngroup.com/articles/mobile-tables):
"Clearly Indicate if Horizontal Scrolling Is Needed". The canonical cue is the
W404 scrolling-shadows pair (style.css): two --panel covers pinned `local` to
the content edges + two --line shadows pinned `scroll` to the viewport edges,
so a cue shows only while more content exists on that side.

Two ways a page loses the cue that a "does style.css have it?" grep cannot see:

1. The page never gets a rule that sets the cue — the standalone lab/tool
   pages link their own sheet (or an inline <style>) whose `.tw` block is
   overflow-only: scrolls, never cues.
2. A LATER top-level `.tw` rule resets it (bare `background:` without a
   gradient, or a `box-shadow` drop over an inset cue) — the shorthand wipes
   layers, so the cue silently disappears.

Rules nested inside @media/@supports NEVER count either way: style.css's
print-block `.tw{box-shadow:none;break-inside:avoid}` is correct for paper
(no horizontal scrolling on paper) and must not read as a stripped cue.

So: parse each page's CSS sources in DOCUMENT ORDER (inline <style> blocks and
linked sheets interleaved exactly as the browser sees them), keep only
top-level rules whose selector list contains an exact `.tw` compound, walk the
cascade, and require the final state to carry a cue. Pages whose class
attributes never carry the bare `tw` token (e.g. only `tw-cap`) are skipped.

Stdlib only. Exit 0 = every .tw page resolves to a cue, 1 = drift (one line
per page), 2 = bad --root.
"""
import argparse
import re
import sys
from pathlib import Path

TW_COMPOUND_RE = re.compile(r"^\.tw(?![\w-])$")
PAIR_RE = re.compile(r"no-repeat\s+local\b(?=[\s\S]*no-repeat\s+scroll\b)")
INSET_RE = re.compile(r"box-shadow\s*:\s*[^;]*inset\s+-14px")
BG_DECL_RE = re.compile(r"(^|;)\s*background\s*:([^;]*)")
SHADOW_DECL_RE = re.compile(r"(^|;)\s*box-shadow\s*:([^;]*)")
CLASS_ATTR_RE = re.compile(r"\bclass\s*=\s*[\"']([^\"']*)[\"']")
LINK_RE = re.compile(r"<link\b[^>]*href=[\"']([^\"']+\.css)(?:\?[^\"']*)?[\"'][^>]*>", re.I)
STYLE_RE = re.compile(r"<style\b[^>]*>([\s\S]*?)</style>", re.I)


def has_tw_class(html_text):
    """True if any class attribute carries the bare token `tw`."""
    return any("tw" in attrs.split() for attrs in CLASS_ATTR_RE.findall(html_text))


def split_rules(css_text):
    """Yield (selector, body) for every TOP-LEVEL rule; brace-tracking.

    Comments stripped first. An at-rule block (@media, @supports, …) is
    skipped whole — nothing nested inside counts. A non-block at-statement
    (@import …;) resets the selector accumulator.
    """
    t = re.sub(r"/\*[\s\S]*?\*/", "", css_text)
    i, n = 0, len(t)
    sel_start = 0
    while i < n:
        ch = t[i]
        if ch == ";":
            sel_start = i + 1
        elif ch == "{":
            sel = t[sel_start:i].strip()
            j = i + 1
            inner = 0
            while j < n:
                if t[j] == "{":
                    inner += 1
                elif t[j] == "}":
                    if inner == 0:
                        break
                    inner -= 1
                j += 1
            if not sel.startswith("@"):
                yield sel, t[i + 1:j]
            sel_start = j + 1
            i = j + 1
        else:
            i += 1


def matches_tw(sel):
    # `.tw {`, `.tw`, `.tw,\n.tw[data-x]` — normalize, then exact compound test.
    return any(TW_COMPOUND_RE.match(re.sub(r"\s+", "", p)) for p in sel.split(","))


def resolve(css_texts):
    """(state, note) after the top-level cascade; state None/False/True."""
    state = None
    cue_kind = note = None
    for sheet, text in css_texts:
        for sel, body in split_rules(text):
            if not matches_tw(sel):
                continue
            if PAIR_RE.search(body):
                state, cue_kind, note = True, "pair", f"{sheet} background pair"
            elif INSET_RE.search(body):
                state, cue_kind, note = True, "inset", f"{sheet} inset shadow"
            else:
                m = BG_DECL_RE.search(body)
                if m and "linear-gradient" not in m.group(2):
                    state, cue_kind, note = False, None, f"{sheet} bare background"
                m = SHADOW_DECL_RE.search(body)
                if m and cue_kind == "inset" and "inset -14px" not in re.sub(r"\s+", " ", m.group(2)):
                    state, cue_kind, note = False, None, f"{sheet} box-shadow reset"
    return state, note


def css_sources(page_path):
    """CSS the browser applies, in document order: (name, text) items."""
    html = page_path.read_text(encoding="utf-8", errors="ignore")

    def link_items():
        for m in LINK_RE.finditer(html):
            href = m.group(1)
            if href.startswith(("http://", "https://", "//")):
                continue
            p = (page_path.parent / href).resolve()
            if p.exists():
                yield m.start(), (p.name, p.read_text(encoding="utf-8", errors="ignore"))

    def style_items():
        for m in STYLE_RE.finditer(html):
            yield m.start(), ("(inline style)", m.group(1))

    items = sorted(list(link_items()) + list(style_items()), key=lambda x: x[0])
    return [v for _, v in items]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default="site")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2
    issues = []
    checked = 0
    for p in sorted(root.rglob("*.html")):
        html = p.read_text(encoding="utf-8", errors="ignore")
        if not has_tw_class(html):
            continue
        checked += 1
        state, note = resolve(css_sources(p))
        if state is None:
            issues.append(f"{p.relative_to(root)}: no top-level .tw rule in any CSS source (never cues)")
        elif not state:
            issues.append(f"{p.relative_to(root)}: scroll cue lost — reset by {note}")
    for x in issues:
        print(f"AFFORD {x}")
    print(f"{len(issues)} issue(s), {checked} .tw page(s) checked")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
