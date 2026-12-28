#!/usr/bin/env python3
"""critical_css_budget_cli.py — inline critical-CSS BYTE-BUDGET and
DUPLICATE-SELECTOR reporter. Wave 473 (mm4_ci_portfolio) · 2026-12-28 ·
schema ``l3-portfolio/critical-css-budget/v1``.

Pure stdlib (re + zlib + pathlib + json), read-only, offline, no clock,
no network, no browser, deterministic byte-for-byte across runs.

WHY THIS IS NOT A SECOND COPY OF AN EXISTING CHECKER (grep- and read-proven
live 2026-12-28 before writing):

* ``scripts/check_asset_budgets.py`` (W239) law I1/I2 budgets one inline
  ``<style>`` BODY at 24 KB and total inline text per page at 128 KB — page
  payloads, not the FIRST-ROUND-TRIP question. Those ceilings are 6-9x the
  TCP initial-window size, so a page can sit far inside I1/I2 and still blow
  the round-trip the inline CSS was supposed to save. It also never looks at
  WHERE a block sits (head vs body), never decomposes the inline style from
  the script budget on the critical path, and no law of it compares inline
  style bytes against the linked stylesheets on the same page.
* ``scripts/css_second_tier_weight_cli.py`` (W327) walks @import chains and
  url() targets FROM inside CSS — it reads a ``<style>`` block only to find
  its imports; it never measures the block's own bytes against anything.
* ``scripts/css_duplicate_selector_audit_cli.py`` (W458) owns the
  WITHIN-STYLESHEET selector-IDENTITY axis (nesting resolution, at-rule
  scope paths). It is deliberately single-stylesheet-keyed: an inline block
  and the linked sheet it supplements are two surfaces that never meet in its
  key space. Nothing in the repo compares an inline block's selectors with
  the page's linked stylesheets — the cross-surface drift hazard this CLI
  owns as D2.
* ``scripts/check_page_asset_weight.py`` (W249) counts a linked CSS file's
  eager bytes once; the inline half of the same page's critical path is
  folded into "its own HTML file" with no dedicated law.

Unowned, and taken here: *the bytes a navigation needs to paint — HTML +
head-``<style>`` + linked CSS — measured against the first-round-trip
window, and the same SELECTOR shipped twice across inline and linked
surfaces on one page.*

THE BUDGET, grounded 2026-12-28 (not memory):
  RFC 6928 (fetched live, rfc-editor.org/rfc/rfc6928.html): the current
  TCP initial window is 10 segments ("increase the permitted TCP initial
  window ... to 10 segments"). At a 1448-byte segment that is ~14 KB of
  wire bytes per round trip — the canonical reason web.dev tells you to
  inline critical CSS AT ALL ("the browser must download and parse CSS
  files before it can show the page, which makes CSS a render-blocking
  resource", https://web.dev/articles/extract-critical-css, fetched live
  2026-12-28) is defeated the moment the inlined payload needs a SECOND
  round trip to arrive. Default budgets here therefore key on 14 KiB
  (14336) for BOTH raw (uncompressed host worst case, W239's own framing)
  and gzip-9 estimate (the compressed number the wire actually carries).

Laws — findings move rc to 1:
  K1 critical_raw_over_budget    a page's CRITICAL inline style bytes (head
      ``<style>`` blocks without a print/media=none guard; ``equal`` passes,
      strict ``>``) over ``--budget-raw``.
  K2 critical_gz_over_budget     the same payload's zlib-9 (gzip-max proxy)
      over ``--budget-gz``. K1-without-K2 = a repetitive block the host
      compression saves; K2-without-K1 cannot exist (deflate of HTML/CSS is
      never larger than raw at level 9 — pinned in tests).
  D1 inline_selector_duplicated  one canonicalized selector member declared
      in 2+ inline ``<style>`` BLOCKS of the same page at the SAME at-rule
      scope — the second copy is a maintenance/divergence hazard, not a
      cascade layer (stylelint no-duplicate-selectors class, W458's own
      reference).
  D2 cross_surface_duplication   a selector member from a page's CRITICAL
      inline block is ALSO declared in one of the page's linked local
      stylesheets. Inline-critical + source-of-truth drift: whoever edits the
      .css file cannot see the inline copy shadowing it (same specificity →
      the LATER source wins, i.e. the inline copy silently overrides the
      edited stylesheet). Detail names the sheet, both line numbers, and
      whether bodies are identical (D3 fires instead) or divergent.

Advisories — rc-neutral unless ``--strict``:
  K3 block_over_half_budget      one critical block alone exceeds half of
      ``--budget-raw`` (default live-relevant: a single paste can eat the
      whole window).
  K4 body_positioned_style       a ``<style>`` block AFTER ``</head>`` with
      paint-relevant content — it cannot be critical path (first paint
      precedes it); census for whoever put it there.
  K5 import_inside_critical      an ``@import`` inside a critical inline
      block: the import's bytes arrive on a SECOND round trip after the
      document that already paid for inlining — self-defeating (chain depth
      itself is W327's law; the budget self-defeat is this CLI's).
  D3 identical_rule_duplication  a D1/D2 pair whose normalized DECLARATION
      BODIES match — provably dead bytes: the copy adds nothing.

Excluded by construction (never re-litigated here):
  media="print" / media="none" blocks (do not block first paint) are
  counted in census but billed against no budget; disabled blocks likewise.
  ``<script>`` payloads → W239 I1. @import chain depth/cycles → W327.
  Within-stylesheet identity/nesting → W458. Linked file size → W234/W249.

Selector model (declared, minimal, pinned by tests): comments stripped;
top-level comma split (paren/bracket/quote aware); whitespace runs
collapsed to one space around combinators; ASCII case-fold applied ONLY to
a leading type-selector token (HTML documents match type selectors
case-insensitively — CSS2.1 §5.1; classes/ids/pseudos stay exact).
At-rules: ``@media``/``@supports``/``@layer`` scope their members (scope
path in the key, W458 convention); ``@keyframes``/``@font-face`` bodies are
leaf and never produce selector members.

rc: 0 clean · 1 findings (advisories too under --strict) · 2 usage/input
error (missing root, non-positive budget, unwritable --out, --page that
matches nothing). Output sorted by (page, line, law). No site bytes written.

Usage::

    python3 scripts/critical_css_budget_cli.py --root site
    python3 scripts/critical_css_budget_cli.py --root site --json
    python3 scripts/critical_css_budget_cli.py --root site --json --out r.json
    python3 scripts/critical_css_budget_cli.py --root site --budget-raw 9000 \
        --budget-gz 4096 --strict
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import zlib
from pathlib import Path
from typing import Iterable

SCHEMA = "l3-portfolio/critical-css-budget/v1"
VERSION = "1.1.0"

# ---- grounding constants ----------------------------------------------------
RFC6928_IW_SEGMENTS = 10
SEG_BYTES = 1448
DEFAULT_BUDGET_RAW = 14336   # 14 KiB; ~IW(10) x segment; uncompressed host
DEFAULT_BUDGET_GZ = 14336    # compressed wire estimate against same window
DEFAULT_MAX_BLOCK_FRACTION = 0.5  # K3: one block > half the raw budget

LAW_KIND = {
    "K1": "finding", "K2": "finding", "D1": "finding", "D2": "finding",
    "K3": "advisory", "K4": "advisory", "K5": "advisory", "D3": "advisory",
}
LAW_TEXT = {
    "K1": "critical inline <style> raw bytes over first-round-trip budget",
    "K2": "critical inline <style> gzip-9 estimate over budget",
    "D1": "same selector declared in 2+ inline <style> blocks of one page",
    "D2": "inline critical selector also declared in a linked stylesheet",
    "K3": "one critical block alone exceeds half the raw budget",
    "K4": "<style> block positioned after </head> cannot be critical path",
    "K5": "@import inside critical inline CSS needs a second round trip",
    "D3": "duplicated selector pair carries identical bodies (dead bytes)",
}

# ---- extraction -------------------------------------------------------------
STYLE_RE = re.compile(r"<style\b([^>]*)>(.*?)</style>", re.S | re.I)
LINK_RE = re.compile(r"<link\b[^>]*>", re.I)
ATTR_RE = re.compile(r"""([a-zA-Z-]+)\s*=\s*("([^"]*)"|'([^']*)')""")
MEDIA_ATTR_RE = re.compile(r"""\bmedia\s*=\s*(["'])\s*(.*?)\s*\1""", re.I)
IMPORT_HEAD_RE = re.compile(r"""@import\b""", re.I)
COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)

EXCLUDED_MEDIA = re.compile(r"^\s*(print|none)\s*$", re.I)


def _attrs(tag: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for m in ATTR_RE.finditer(tag):
        out[m.group(1).lower()] = m.group(3) if m.group(3) is not None else m.group(4)
    return out


def media_excluded(attrs: str) -> bool:
    """media="print" / media="none" / disabled: never blocks first paint."""
    m = MEDIA_ATTR_RE.search(attrs)
    if m and EXCLUDED_MEDIA.match(m.group(2) or ""):
        return True
    return re.search(r"\bdisabled\b", attrs, re.I) is not None


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


# ---- minimal CSS rule scanner (per block) -----------------------------------
AT_RULE_RE = re.compile(r"^[ \t]*@([A-Za-z-]+)", re.M)
SCOPE_ATS = {"media", "supports", "layer", "container", "scope"}
LEAF_ATS = {"keyframes", "-webkit-keyframes", "-moz-keyframes",
            "font-face", "charset", "import", "namespace",
            "page", "counter-style", "property", "viewport"}


def strip_comments(css: str) -> str:
    return COMMENT_RE.sub(" ", css)


def _top_level_split(sel: str) -> list[str]:
    """Split selector list on top-level commas only (paren/bracket/quote)."""
    parts, depth, cur, quote = [], 0, [], ""
    for ch in sel:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = ""
            continue
        if ch in "\"'":
            quote = ch
            cur.append(ch)
        elif ch in "([":
            depth += 1
            cur.append(ch)
        elif ch in ")]":
            depth -= 1
            cur.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    if cur:
        parts.append("".join(cur))
    return [p for p in ("".join(x).strip() for x in parts) if p]




def canon_member(member: str) -> str:
    """Identity key: comment-free, whitespace canonicalized, combinator
    spacing single, ASCII case-fold on the leading TYPE token only (CSS2.1
    §5.1: HTML type selectors match case-insensitively; class/id/pseudo
    parts stay case-sensitive). The fold fires only at a compound boundary
    — start, combinator or list comma — and only when the token is followed
    by nothing or one of . # : [ *."""
    m = strip_comments(member)
    m = re.sub(r"\s*([>+~])\s*", r" \1 ", m)
    m = re.sub(r"\s*,\s*", ", ", m)
    m = re.sub(r"\s+", " ", m).strip()
    m = re.sub(r"\s*\{\s*$", "", m)
    m = re.sub(r"(?<![^\s>+~,])([A-Za-z][A-Za-z0-9\-]*)(?=$|[.#:\[*])",
               lambda mm: mm.group(1).lower(), m)
    return m


def walk_rules(css: str, base_line: int, rel_path: str) -> list[dict]:
    """Yield {members:[...], scope:tuple, body:str, line:int} per qualified
    rule + {kind:"import"} entries. The brace walk runs on a STRING-BLANKED
    skeleton (a ``{`` inside content:'' cannot desync it) but prelude/body
    are sliced from the comment-stripped ORIGINAL at the same indices —
    blanking preserves length, selectors preserve their quoted text."""
    orig = strip_comments(css)
    blank = re.sub(r"""("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')""",
                   lambda m: m.group(0)[0] + " " * (len(m.group(0)) - 2) + m.group(0)[0],
                   orig)
    out: list[dict] = []
    _walk(blank, orig, base_line, (), out)
    return out


def _find_open(text: str, i: int) -> int:
    """Index of next { or ; that terminates a prelude from i; -1 at EOF."""
    j = i
    while j < len(text):
        if text[j] in "{;":
            return j
        j += 1
    return -1


def _block_end(text: str, brace: int) -> int:
    depth = 0
    j = brace
    while j < len(text):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return j
        j += 1
    return len(text) - 1


def _walk(text: str, orig: str, base_line: int, scope: tuple, out: list[dict]) -> None:
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch in ";} \t\r\n":
            i += 1
            continue
        term = _find_open(text, i)
        if term == -1:
            return
        prelude = orig[i:term].strip()
        line = base_line + text.count("\n", 0, i)
        if text[term] == ";":
            if prelude.lower().startswith("@import"):
                out.append({"kind": "import", "scope": scope, "line": line})
            i = term + 1
            continue
        end = _block_end(text, term)
        if prelude.startswith("@"):
            name = AT_RULE_RE.match(prelude)
            low = (name.group(1) if name else "").lower()
            body_base = base_line + text.count("\n", 0, term + 1)
            if low in SCOPE_ATS:
                _walk(text[term + 1:end], orig[term + 1:end], body_base,
                      scope + (("@" + low),), out)
            elif low not in LEAF_ATS:
                # unknown at-rule with a block: descend as opaque scope
                _walk(text[term + 1:end], orig[term + 1:end], body_base,
                      scope + (("@" + (low or prelude[1:16])),), out)
        else:
            members = [canon_member(x) for x in _top_level_split(prelude)]
            if any(members):
                out.append({"kind": "rule", "members": members, "scope": scope,
                            "body": re.sub(r"\s+", " ", orig[term + 1:end]).strip(),
                            "line": line})
        i = end + 1


# ---- page model -------------------------------------------------------------
def page_records(rel: str, html: str, root: Path) -> dict:
    head_end = html.lower().rfind("</head>")
    blocks = []
    for m in STYLE_RE.finditer(html):
        attrs, body = m.group(1), m.group(2)
        raw = len(body.encode("utf-8"))
        gz = len(zlib.compress(body.encode("utf-8"), 9))
        pos = m.start()
        crit = (head_end < 0 or pos < head_end) and not media_excluded(attrs)
        blocks.append({
            "line": line_of(html, pos), "critical": crit,
            "attrs": attrs.strip()[:80], "raw": raw, "gz": gz,
            "imports": bool(IMPORT_HEAD_RE.search(strip_comments(body))),
            "rules": walk_rules(body, line_of(html, pos), rel),
        })
    sheets = []
    for tag in LINK_RE.findall(html):
        a = _attrs(tag)
        relv = (a.get("rel") or "").lower()
        href = a.get("href") or ""
        if "stylesheet" not in relv or not href:
            continue
        if href.startswith(("http://", "https://", "//", "data:")):
            continue
        if media_excluded(f'media="{a.get("media", "")}"'):
            continue
        target = (root / href).resolve() if not href.startswith("/") else None
        try:
            text = target.read_text(encoding="utf-8", errors="replace") if target else None
        except OSError:
            text = None
        if text is None:
            # try relative to root explicitly (Windows-style separators aside)
            cand = root / href.lstrip("/")
            if cand.is_file():
                text = cand.read_text(encoding="utf-8", errors="replace")
        sheets.append({"href": href, "missing": text is None,
                       "raw": len(text.encode("utf-8")) if text else 0,
                       "gz": len(zlib.compress(text.encode("utf-8"), 9)) if text else 0,
                       "rules": walk_rules(text or "", 1, href)})
    return {"rel": rel, "blocks": blocks, "sheets": sheets,
            "html_raw": len(html.encode("utf-8")),
            "html_gz": len(zlib.compress(html.encode("utf-8"), 9)),
            "head_end": head_end}


# ---- audit ------------------------------------------------------------------
def _flag(out: list[dict], law: str, page: str, line: int, detail: dict) -> None:
    out.append({"law": law, "kind": LAW_KIND[law], "page": page, "line": line,
                "detail": detail})


def audit_page(rec: dict, budgets: dict) -> tuple[list[dict], dict]:
    flags: list[dict] = []
    page = rec["rel"]
    crit_blocks = [b for b in rec["blocks"] if b["critical"]]
    raw = sum(b["raw"] for b in crit_blocks)
    gz = sum(b["gz"] for b in crit_blocks)
    if raw > budgets["budget_raw"]:
        _flag(flags, "K1", page, crit_blocks[0]["line"] if crit_blocks else 1,
              {"raw_bytes": raw, "budget": budgets["budget_raw"],
               "blocks": len(crit_blocks),
               "over_by": raw - budgets["budget_raw"]})
    if gz > budgets["budget_gz"]:
        _flag(flags, "K2", page, crit_blocks[0]["line"] if crit_blocks else 1,
              {"gz_bytes": gz, "raw_bytes": raw, "budget": budgets["budget_gz"],
               "ratio": round(gz / raw, 3) if raw else 0.0,
               "over_by": gz - budgets["budget_gz"]})
    half = budgets["budget_raw"] * budgets["max_block_fraction"]
    for b in crit_blocks:
        if b["raw"] > half:
            _flag(flags, "K3", page, b["line"],
                  {"raw_bytes": b["raw"], "half_budget": int(half)})
        if b["imports"]:
            _flag(flags, "K5", page, b["line"],
                  {"note": "@import inside critical inline CSS"})
    # K4: body-positioned, non-excluded, non-empty blocks
    for b in rec["blocks"]:
        if _body_positioned(rec, b) and b["raw"] > 0:
            _flag(flags, "K4", page, b["line"], {"raw_bytes": b["raw"]})

    # D1: same (scope, member) across 2+ inline blocks of the page
    seen: dict[tuple, list[dict]] = {}
    for bi, b in enumerate(rec["blocks"]):
        for r in b["rules"]:
            if r.get("kind") != "rule":
                continue
            for mm in r["members"]:
                seen.setdefault((r["scope"], mm), []).append(
                    {"line": r["line"], "body": r["body"], "block": bi})
    for (scope, member), hits in sorted(seen.items(), key=lambda kv: (str(kv[0][0]), kv[0][1])):
        blocks_involved = {h["block"] for h in hits}
        if len(blocks_involved) >= 2:
            bodies = {h["body"] for h in hits}
            _flag(flags, "D1", page, min(h["line"] for h in hits),
                  {"selector": member, "scope": list(scope),
                   "block_ordinal": sorted(blocks_involved), "declares": len(hits),
                   "identical_bodies": len(bodies) == 1})
            if len(bodies) == 1:
                _flag(flags, "D3", page, min(h["line"] for h in hits),
                      {"selector": member, "where": "inline-vs-inline",
                       "block_ordinal": sorted(blocks_involved)})

    # D2: critical-inline member also declared in a linked local sheet
    sheet_members: dict[str, dict[str, list[dict]]] = {}
    for s in rec["sheets"]:
        if s["missing"]:
            continue
        acc: dict[str, list[dict]] = {}
        for r in s["rules"]:
            if r.get("kind") != "rule":
                continue
            for mm in r["members"]:
                acc.setdefault(mm, []).append(
                    {"line": r["line"], "scope": r["scope"], "body": r["body"]})
        sheet_members[s["href"]] = acc
    for b in rec["blocks"]:
        if not b["critical"]:
            continue
        for r in b["rules"]:
            if r.get("kind") != "rule":
                continue
            for mm in r["members"]:
                for href, acc in sheet_members.items():
                    for hit in acc.get(mm, []):
                        if hit["scope"] != r["scope"]:
                            continue  # legal cascade across scopes, W458 S4 class
                        detail = {"selector": mm, "sheet": href,
                                  "inline_line": r["line"], "sheet_line": hit["line"],
                                  "identical_bodies": hit["body"] == r["body"]}
                        _flag(flags, "D2", page, r["line"], detail)
                        if hit["body"] == r["body"]:
                            _flag(flags, "D3", page, r["line"],
                                  {"selector": mm, "where": f"inline-vs-{href}",
                                   "lines": [r["line"], hit["line"]]})
    census = {"blocks": len(rec["blocks"]), "critical_blocks": len(crit_blocks),
              "critical_raw": raw, "critical_gz": gz,
              "sheets": len(rec["sheets"]),
              "sheets_missing": sum(1 for s in rec["sheets"] if s["missing"])}
    return flags, census


def _body_positioned(rec: dict, b: dict) -> bool:
    """True when the block starts after </head>. Encoded at extraction time
    via the critical flag + head_end: a non-critical block that is NOT
    media-excluded is body-positioned by construction."""
    excluded = media_excluded(b["attrs"])
    return (not b["critical"]) and (not excluded)


# ---- corpus -----------------------------------------------------------------
def iter_pages(root: Path, page_filter: str | None) -> Iterable[tuple[str, Path]]:
    files = sorted(root.rglob("*.html"))
    for f in files:
        rel = f.relative_to(root).as_posix()
        if page_filter and page_filter not in rel:
            continue
        yield rel, f


def build_payload(root: Path, budgets: dict, page_filter: str | None) -> dict:
    all_flags: list[dict] = []
    census = {"pages_scanned": 0, "style_blocks": 0, "critical_blocks": 0,
              "critical_raw_bytes": 0, "critical_gz_bytes": 0,
              "linked_sheets": 0, "linked_sheets_missing": 0,
              "pages_over_raw": 0, "pages_over_gz": 0}
    for rel, path in iter_pages(root, page_filter):
        try:
            html = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rec = page_records(rel, html, root)
        flags, pc = audit_page(rec, budgets)
        all_flags.extend(flags)
        census["pages_scanned"] += 1
        census["style_blocks"] += pc["blocks"]
        census["critical_blocks"] += pc["critical_blocks"]
        census["critical_raw_bytes"] += pc["critical_raw"]
        census["critical_gz_bytes"] += pc["critical_gz"]
        census["linked_sheets"] += pc["sheets"]
        census["linked_sheets_missing"] += pc["sheets_missing"]
        if any(f["law"] == "K1" and f["page"] == rel for f in flags):
            census["pages_over_raw"] += 1
        if any(f["law"] == "K2" and f["page"] == rel for f in flags):
            census["pages_over_gz"] += 1
    findings = [f for f in all_flags if f["kind"] == "finding"]
    advisories = [f for f in all_flags if f["kind"] == "advisory"]
    order = {"K1": 0, "K2": 1, "D1": 2, "D2": 3, "K3": 4, "K4": 5, "K5": 6, "D3": 7}
    key = lambda f: (order[f["law"]], f["page"], f["line"], json.dumps(f["detail"], sort_keys=True))
    findings.sort(key=key)
    advisories.sort(key=key)
    rc = 1 if (findings or (advisories and budgets["strict"])) else 0
    return {"schema": SCHEMA, "version": VERSION, "root": str(root),
            "budgets": {k: budgets[k] for k in
                        ("budget_raw", "budget_gz", "max_block_fraction", "strict")},
            "grounding": {"rfc": "RFC 6928 initial window 10 segments (fetched live 2026-12-28)",
                          "webdev": "web.dev/articles/extract-critical-css (fetched live 2026-12-28)"},
            "census": census, "findings": findings, "advisories": advisories,
            "exit_code": rc}


# ---- rendering ----------------------------------------------------------------
def render_md(p: dict) -> str:
    c = p["census"]
    L: list[str] = []
    L.append("# Critical CSS budget + duplicate-selector audit")
    L.append("")
    L.append(f"Schema `{p['schema']}` · `{p['version']}` · root `{p['root']}`")
    L.append("")
    L.append(f"Budgets: raw **{p['budgets']['budget_raw']} B** · "
             f"gzip-9 **{p['budgets']['budget_gz']} B** · "
             f"K3 at {int(p['budgets']['max_block_fraction']*100)}% of raw · "
             f"strict {p['budgets']['strict']}")
    L.append(f"Pages {c['pages_scanned']} · style blocks {c['style_blocks']} "
             f"({c['critical_blocks']} critical) · critical raw {c['critical_raw_bytes']} B · "
             f"critical gz {c['critical_gz_bytes']} B · sheets {c['linked_sheets']} "
             f"({c['linked_sheets_missing']} missing)")
    L.append("")
    L.append(f"**Findings {len(p['findings'])} · advisories {len(p['advisories'])} · "
             f"exit {p['exit_code']}**")
    L.append("")
    from collections import Counter
    for kind, items in (("Findings", p["findings"]), ("Advisories", p["advisories"])):
        if not items:
            L.append(f"## {kind}: none")
            L.append("")
            continue
        cnt = Counter(i["law"] for i in items)
        L.append(f"## {kind} — {', '.join(f'{l} {n}' for l, n in sorted(cnt.items()))}")
        L.append("")
        L.append("|law|page|line|detail|")
        L.append("|---|---|---:|---|")
        for i in items:
            d = " · ".join(f"{k}={v}" for k, v in sorted(i["detail"].items())
                           if not isinstance(v, list) or k in ("block_ordinal", "lines"))
            L.append(f"|{i['law']}|{i['page']}|{i['line']}|{d[:220]}|")
        L.append("")
    L.append("Grounding: RFC 6928 (IW=10 segments) + web.dev/articles/extract-critical-css, "
             "both fetched live 2026-12-28. Boundary rule: equal passes (strict >). "
             "media=print/none blocks never bill the critical path.")
    return "\n".join(L)


# ---- CLI ----------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="critical_css_budget_cli", description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=None, help="dir or single .html file to audit")
    ap.add_argument("--page", default=None, help="substring filter on page rel path")
    ap.add_argument("--budget-raw", type=int, default=DEFAULT_BUDGET_RAW)
    ap.add_argument("--budget-gz", type=int, default=DEFAULT_BUDGET_GZ)
    ap.add_argument("--max-block-fraction", type=float, default=DEFAULT_MAX_BLOCK_FRACTION)
    ap.add_argument("--strict", action="store_true",
                    help="advisories also move rc to 1")
    ap.add_argument("--json", action="store_true", help="machine payload to stdout")
    ap.add_argument("--out", default=None, help="also write payload to this path")
    args = ap.parse_args(argv)

    if args.root is None:
        print("error: --root is required", file=sys.stderr)
        return 2
    root = Path(args.root)
    if not root.exists():
        print(f"error: root not found: {root}", file=sys.stderr)
        return 2
    if args.budget_raw <= 0 or args.budget_gz <= 0:
        print("error: budgets must be positive", file=sys.stderr)
        return 2
    if not (0 < args.max_block_fraction <= 1.0):
        print("error: --max-block-fraction must be in (0,1]", file=sys.stderr)
        return 2

    if root.is_file():
        scan_root = root.parent
        page_filter = root.name
    else:
        scan_root, page_filter = root, args.page

    budgets = {"budget_raw": args.budget_raw, "budget_gz": args.budget_gz,
               "max_block_fraction": args.max_block_fraction, "strict": args.strict}
    payload = build_payload(scan_root, budgets, page_filter)
    if page_filter and payload["census"]["pages_scanned"] == 0:
        print(f"error: --page matched nothing under {scan_root}", file=sys.stderr)
        return 2

    text = (json.dumps(payload, indent=1, ensure_ascii=False, sort_keys=True)
            if args.json else render_md(payload))
    if args.out:
        try:
            Path(args.out).write_text(text + "\n", encoding="utf-8")
        except OSError as e:
            print(f"error: cannot write --out: {e}", file=sys.stderr)
            return 2
    print(text)
    return payload["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
