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


PHASE B (W460) closes the blind spot: pages WITHOUT any bare `tw` token scroll
their tables inside NAMED wrappers instead (the check_all_tables_scroll.py law
accepts `*-table-wrap` / `*-table-scroll` …) — exactly what
check_case_study_taxonomy.py enforces — yet Phase A never opened those files,
so a SILENT named scroller passed. Phase B flags a page that (a) can render a
table — a literal `<table`, an inline `<script`, or a linked script under root
building one — and (b) has an UNCued top-level `.foo-table-…` rule
whose own body sets overflow-x auto|scroll. On a bare-`.tw` page Phase B
stays quiet (Phase A owns it), and a rule merely SCOPED under `.tw` is skipped
(its cue lives on the ancestor). Known-unfixed pages go into the debt ledger
<root>/tw-affordance-debt.json rather than failing the gate: the debt stays on
record instead of back in the blind spot.

Stdlib only. Exit 0 = every .tw page cues and no uncued named wrapper outside
the ledger, 1 = drift (one line per page), 2 = bad --root.
"""
import argparse
import json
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
SCRIPT_SRC_RE = re.compile(r"<script\b[^>]*src=[\"']([^\"']+\.js)(?:\?[^\"']*)?[\"']", re.I)
TABLE_CONSTR_RE = re.compile(r"""(?:createElement\(\s*|el\(\s*|innerHTML[^=]*=\s*)["'`]<table\b|["'`]table["'`]""", re.I)
NAMED_WRAPPER_RE = re.compile(r"^\.[a-zA-Z][\w-]*table[\w-]*$", re.I)
OVERFLOW_X_RE = re.compile(r"overflow(?:-x)?\s*:\s*(?:auto|scroll)")
DEBT_FILENAME = "tw-affordance-debt.json"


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


def resolve_named(css_texts, cls):
    """(state, note) for one NAMED wrapper class; state None/False/True.

    Same top-level cascade walk as resolve(), keyed on exact `.cls` compounds;
    descendant-scoped selectors (`.tw .foo-table-wrap`) never match, so a
    scoped rule can neither set nor reset the wrapper's own state here.
    """
    key = re.compile(r"^%s$" % re.escape(cls), re.I)
    state, note = None, None
    for sheet, text in css_texts:
        for sel, body in split_rules(text):
            if not any(key.match(re.sub(r"\s+", "", p)) for p in sel.split(",")):
                continue
            if PAIR_RE.search(body) or INSET_RE.search(body):
                state, note = True, f"{sheet} cue on {cls}"
            elif OVERFLOW_X_RE.search(body):
                if state is not True:
                    state, note = False, f"{sheet} overflow-only {cls}"
            else:
                m = BG_DECL_RE.search(body)
                if m and "linear-gradient" not in m.group(2) and state is not True:
                    state, note = False, f"{sheet} bare background reset on {cls}"
    return state, note


def page_can_render_table(page_path, html_text):
    """Literal <table>, inline JS building one, or a linked root-local script
    that builds one. Bounded: linked scripts only under root, files < 400 KB."""
    if re.search(r"<table\b", html_text, re.I):
        return True
    if any(TABLE_CONSTR_RE.search(m.group(1)) for m in STYLE_RE.finditer(html_text)):
        return True
    for m in re.finditer(r"<script\b[^>]*>([\s\S]{0,400000}?)</script>", html_text, re.I):
        if TABLE_CONSTR_RE.search(m.group(1)):
            return True
    for m in SCRIPT_SRC_RE.finditer(html_text):
        src = m.group(1)
        if src.startswith(("http://", "https://", "//", "data:")):
            continue
        p = (page_path.parent / src.split("?")[0]).resolve()
        try:
            if p.is_file() and p.stat().st_size < 400_000 and TABLE_CONSTR_RE.search(
                    p.read_text(encoding="utf-8", errors="ignore")):
                return True
        except OSError:
            continue
    return False


def named_wrapper_classes(html_text):
    """Bare wrapper-ish class tokens actually used in the page markup."""
    used = set()
    for attrs in CLASS_ATTR_RE.findall(html_text):
        for tok in attrs.split():
            if re.search(r"table|scroll", tok, re.I):
                used.add("." + tok)
    return used


def silent_named_wrappers(page_path, html_text, css_texts):
    """Sorted wrapper classes that scroll a table on this page with NO cue.
    Empty on a bare-`.tw` page (Phase A owns those)."""
    if has_tw_class(html_text) or not page_can_render_table(page_path, html_text):
        return []
    suspects = sorted({cls for _, text in css_texts for sel, body in split_rules(text)
                       for cls in re.findall(r"\.[a-zA-Z][\w-]*", sel)
                       if NAMED_WRAPPER_RE.match(cls) and OVERFLOW_X_RE.search(body)})
    silent = []
    for cls in suspects:
        if cls not in named_wrapper_classes(html_text):
            continue
        state, _ = resolve_named(css_texts, cls)
        if state is not True:
            silent.append(cls)
    return silent


def load_debt(root):
    path = root / DEBT_FILENAME
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"unreadable debt ledger {path}: {exc}", file=sys.stderr)
        return None
    return {e["page"]: e for e in data.get("pages", []) if isinstance(e, dict) and "page" in e}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default="site")
    ap.add_argument("--strict-debt", action="store_true",
                    help="fail on ledger pages too (burn-down mode)")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 2
    debt = load_debt(root)
    if debt is None:
        return 2
    issues = []
    checked = 0
    named_checked = 0
    waived = []
    for p in sorted(root.rglob("*.html")):
        html = p.read_text(encoding="utf-8", errors="ignore")
        rel = str(p.relative_to(root))
        if has_tw_class(html):
            checked += 1
            state, note = resolve(css_sources(p))
            if state is None:
                issues.append(f"{rel}: no top-level .tw rule in any CSS source (never cues)")
            elif not state:
                issues.append(f"{rel}: scroll cue lost — reset by {note}")
            continue
        srcs = css_sources(p)
        silent = silent_named_wrappers(p, html, srcs)
        if silent:
            named_checked += 1
            entry = debt.get(rel)
            if entry is not None and not args.strict_debt:
                waived.append(rel)
                continue
            issues.append(f"{rel}: named table scroller(s) with NO cue — {', '.join(silent)}"
                          + (" (UNLEDGED debt)" if debt else ""))
    for x in issues:
        print(f"AFFORD {x}")
    if waived:
        print(f"{len(waived)} page(s) waived by {DEBT_FILENAME}: {', '.join(sorted(waived))}")
    print(f"{len(issues)} issue(s), {checked} .tw page(s) + {named_checked} named-wrapper page(s) checked")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
