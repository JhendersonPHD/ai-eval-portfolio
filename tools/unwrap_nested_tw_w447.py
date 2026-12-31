#!/usr/bin/env python3
"""Wave 447 — flatten doubled `.tw` scroll wrappers on site/*.html.

Commit d3c477ab set the single-wrapper law; scripts/check_tw_single_wrapper.py
(N1 = a table inside more than one `.tw`) and scripts/check_tw_wrappers.py
(every `.tw` needs role="region" + aria-label) are BOTH red on the live site.
Cause: waves 374/588 shipped a wrapper-detection bug (a scrollport written
`class="tw max-h"` read as unwrapped, so the wrapper pass fired twice) and an
earlier pass emitted bare `<div class="tw" tabindex="0">` wrappers with no
role or label. Consequences:

  * ~62 tables sit inside two scrollports, so the W446 phone column floor
    (`table:not(:has(.tw .tw table)):has(th:nth-of-type(4))`) had to skip
    every nested table — ~838 crushed cells at 375px stayed crushed BY LAW.
  * bare `.tw` wrappers fail the keyboard/AT law: no role, no label.

Two repairs, both byte-surgical (no reserialization; table, caption and
whitespace bytes are copied through untouched):

 1. UNWRAP the loser of every nested `.tw` pair. Loser = the outer when the
    inner strictly outranks it by (label class, role=region, extra class,
    inline style); on a tie, the outer when it holds content beside the inner
    (keep the tight scrollport around just the table), else the inner. A
    wrapper carrying an id/data-*/on* hook is never dropped; if both members
    carry hooks the pair is reported and left alone rather than guessed.
 2. LABEL the survivor when it is bare: add role="region" and an aria-label
    derived from its table's <caption> (specific, matching the W391
    specificity law), falling back to the table id, then to the W374 generic
    scroll label. Only missing attributes are inserted; existing ones stay.

GENERIC mirrors scripts/check_tw_aria_specificity_w391.py so the tool never
leaves a placeholder label on an audit-90s page when a caption exists.

Modes: --check reports decisions without writing; default rewrites in place,
then re-parses to prove zero nested pairs survive. rc 0 clean / 1 changes
found (check mode) or residual after rewrite / 2 usage error or unbalanced
markup (that file is left untouched).

CLI: tools/unwrap_nested_tw_w447.py [--site DIR] [--files a.html ...]
     [--check] [--no-label] [--json OUT]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "mm2.unwrap_nested_tw_w447/1"

TAG_RE = re.compile(r"<(/?)div\b((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>", re.S)
ATTR_RE = re.compile(r"([\w-]+)\s*=\s*([\"'])((?:(?!\2).)*)\2", re.S)
TW_CLASS = re.compile(r"(?:^|\s)tw(?:\s|$)")
CAPTION_RE = re.compile(r"<caption\b[^>]*>(.*?)</caption>", re.S | re.I)
TABLE_RE = re.compile(r"<table\b([^>]*)>", re.I)
ID_RE = re.compile(r"""\bid\s*=\s*("([^"]*)"|'([^']*)'|([^\s>]+))""", re.I)
TEXT_RE = re.compile(r"<[^>]+>")
GENERIC = {
    "scrollable table",
    "table",
    "table, scroll horizontally on small screens",
    "scrollable",
    "table, scrollable",
}
GENERIC_LABEL = "Table, scroll horizontally on small screens"
HOOK_RE = re.compile(r"^(id|data-|on)", re.I)
MAX_LABEL = 90


def attrs_of(blob: str) -> dict:
    return {m.group(1).lower(): m.group(3).strip() for m in ATTR_RE.finditer(blob)}


def is_tw(attrs: dict) -> bool:
    return bool(TW_CLASS.search(attrs.get("class", "")))


def label_kind(attrs: dict) -> int:
    lab = attrs.get("aria-label", "").strip().lower()
    if not lab:
        return 0
    return 1 if lab in GENERIC else 2


def rank(attrs: dict) -> tuple:
    """Higher tuple = better owner of the single scrollport."""
    cls = TW_CLASS.sub(" ", attrs.get("class", ""))
    return (label_kind(attrs),
            1 if attrs.get("role") == "region" else 0,
            1 if cls.split() else 0,
            1 if "style" in attrs else 0)


def has_hook(attrs: dict) -> bool:
    return any(HOOK_RE.match(k) for k in attrs)


def clean_text(html: str) -> str:
    return re.sub(r"\s+", " ", TEXT_RE.sub(" ", html)).strip()


OPAQUE_RE = re.compile(
    r"(?is)<(script|style|textarea)\b[^>]*>.*?</\1\s*>|<!--.*?-->")


def mask_opaque(text: str) -> str:
    """Same-length copy with script/style/textarea/comment INTERIORS blanked.

    These pages carry JS that assembles markup from strings (`'</div>' + row`),
    so a raw tag scan pairs a scripted close tag with a real open tag and
    reports the file unbalanced. Offsets are preserved: scan the mask, slice
    the original text.
    """
    out = list(text)
    for m in OPAQUE_RE.finditer(text):
        if text.startswith("<!--", m.start()):
            # A comment has no open tag, so the gt/close arithmetic below (built
            # for script/style) would stop at the first `>` inside the comment
            # and leave a quoted `</div>` visible to the scan — where it would
            # pop a real open div and mis-pair the spans.
            start = m.start() + 4
            close = text.rfind("-->", start, m.end())
            end = close if close > start else m.end()
        else:
            gt = text.find(">", m.start())
            start = gt + 1 if gt != -1 and gt < m.end() else m.start()
            close = text.rfind("<", start, m.end())
            end = close if close > start else m.end()
        for i in range(start, end):
            if text[i] != "\n":
                out[i] = " "
    return "".join(out)


def div_spans(text: str) -> list:
    """Div spans {os,oe,cs,ce,attrs,tw}; cs is None for a wrapper the
    document never closes.

    Tolerant the way html.parser and every browser are: a `</div>` with no
    open div on the stack is ignored (stray), and a `<div>` never closed ends
    implicitly at EOF. That is exactly the DOM the W416 gate builds — an
    unclosed `.tw` still wraps everything after it, so its nested `.tw`
    children have to be seen; 18 site pages carry these defects. Neither is
    guessed at: no close tag is invented, only its absence is tolerated.
    """
    scan = mask_opaque(text)
    stack, spans = [], []
    for m in TAG_RE.finditer(scan):
        if m.group(1) != "/":
            a = attrs_of(m.group(2))
            stack.append({"os": m.start(), "oe": m.end(), "attrs": a,
                          "tw": is_tw(a), "cs": None, "ce": None})
        else:
            if not stack:
                continue
            top = stack.pop()
            top["cs"] = m.start()
            top["ce"] = m.end()
            spans.append(top)
    while stack:
        top = stack.pop()
        top["cs"] = None
        top["ce"] = len(text)
        spans.append(top)
    return spans


def contains(a, b) -> bool:
    return a["os"] < b["os"] and b["ce"] <= a["ce"]


def nested_pairs(spans: list) -> list:
    """(outer, inner) pairs: the deepest `.tw` child of each nested `.tw`."""
    tw = [s for s in spans if s["tw"]]
    pairs = []
    for outer in tw:
        inners = [i for i in tw if i is not outer and contains(outer, i)]
        if inners:
            pairs.append((outer, max(inners, key=lambda x: x["os"])))
    return pairs


def derived_label(text: str, span) -> str:
    """A specific label for a bare survivor: caption > table id > generic."""
    body = text[span["oe"]:span["cs"]]
    cap = CAPTION_RE.search(body)
    if cap:
        t = clean_text(cap.group(1))
        if t:
            return (t[:MAX_LABEL].rstrip() + "…") if len(t) > MAX_LABEL else t
    tbl = TABLE_RE.search(body)
    if tbl:
        m = ID_RE.search(tbl.group(1))
        if m:
            ident = next(g for g in m.groups()[1:] if g)
            return "Table %s, scroll horizontally on small screens" % ident
    return GENERIC_LABEL


def insert_attrs(text: str, open_start: int, open_end: int, adds: list) -> str:
    tag = text[open_start:open_end]
    return text[:open_start] + tag[:-1].rstrip() + " " + " ".join(adds) + ">" + text[open_end:]


def plan(text: str, label_bare: bool = True) -> tuple:
    """(rewritten_text, decisions). Byte deletions/insertions only.

    Parsed once: dropping or re-labelling a tag never changes the nesting of
    the survivors, so the original byte coordinates stay valid for the whole
    pass. Each `.tw` is walked deepest-first against its nearest live `.tw`
    ancestor.
    """
    spans = div_spans(text)
    tw = [s for s in spans if s["tw"]]
    dropped = set()
    decisions = []

    def live_ancestors(s):
        return sorted((a for a in tw if a is not s and id(a) not in dropped
                       and contains(a, s)), key=lambda a: -a["os"])

    def depth(s):
        return sum(1 for a in tw if a is not s and contains(a, s))

    for s in sorted(tw, key=lambda x: -depth(x)):
        while id(s) not in dropped:
            anc = live_ancestors(s)
            if not anc:
                break
            outer = anc[0]
            ro, ri = rank(outer["attrs"]), rank(s["attrs"])
            if ri > ro:
                keep, loser = s, outer
            elif ro > ri:
                keep, loser = outer, s
            else:  # tie: keep the tight scrollport when the outer has siblings
                extras = text[outer["oe"]:s["os"]] + text[s["ce"]:outer["cs"]]
                if outer["cs"] is None and s["cs"] is not None:
                    # The outer never closes: dropping the inner's tags would
                    # delete the ONLY close tag in the pair and leave the
                    # survivor unclosed. Keep the wrapper that closes.
                    keep, loser = s, outer
                elif clean_text(extras) or (s["os"] - outer["oe"] > 0 and extras.strip()):
                    keep, loser = s, outer
                else:
                    keep, loser = outer, s
            if has_hook(loser["attrs"]):
                if has_hook(keep["attrs"]):
                    decisions.append({"action": "skipped-hooked-pair",
                                      "outer": outer["os"], "inner": s["os"]})
                    break
                keep, loser = loser, keep
            dropped.add(id(loser))
            edits = [[loser["os"], loser["oe"]]]
            if loser["cs"] is not None:  # unclosed wrapper has no close tag
                edits.append([loser["cs"], loser["ce"]])
            decisions.append({
                "action": "unwrap",
                "edits": edits,
                "reason": ("inner outranks outer" if ri > ro else
                           "outer carries the label/role/CSS" if ro > ri else
                           "tie: outer never closes" if keep is s and loser["cs"] is None else
                           "tie: outer holds sibling content" if keep is s else
                           "tie: wrappers identical"),
                "kept_rank": list(rank(keep["attrs"])),
                "dropped_rank": list(rank(loser["attrs"])),
                "kept_label": keep["attrs"].get("aria-label", ""),
                "dropped_label": loser["attrs"].get("aria-label", ""),
            })
            if loser is s:
                break

    if label_bare:
        removed = [(e[0], e[1]) for d in decisions
                   if d["action"] == "unwrap" for e in d["edits"]]
        for s in sorted(tw, key=lambda x: x["os"]):
            if id(s) in dropped:
                continue
            if "role" in s["attrs"] and "aria-label" in s["attrs"]:
                continue
            # never inject into a tag an unwrap decision deletes
            if any(a <= s["os"] < b or a < s["oe"] <= b for a, b in removed):
                continue
            adds = []
            if s["attrs"].get("role") != "region":
                adds.append('role="region"')
            if not s["attrs"].get("aria-label"):
                adds.append('aria-label="%s"'
                            % derived_label(text, s).replace('"', "'"))
            if not adds:
                continue
            decisions.append({"action": "label", "at": s["oe"] - 1,
                              "insert": adds,
                              "label": next((a for a in adds
                                             if a.startswith("aria-label")), "")})
            s["attrs"]["role"] = "region"
            s["attrs"]["aria-label"] = derived_label(text, s)

    edits = []
    for d in decisions:
        if d["action"] == "unwrap":
            for a, b in d["edits"]:
                edits.append((a, b, ""))
        elif d["action"] == "label":
            edits.append((d["at"], d["at"], " " + " ".join(d["insert"])))
    out, pos = [], 0
    for a, b, ins in sorted(edits, key=lambda e: (e[0], e[1])):
        if a < pos:
            raise ValueError("overlapping edits at %d" % a)
        out.append(text[pos:a])
        out.append(ins)
        pos = b
    out.append(text[pos:])
    return "".join(out), decisions


def count_nested(text: str) -> int:
    return len(nested_pairs(div_spans(text)))


def process(path: Path, check: bool, label_bare: bool) -> dict:
    text = path.read_text(encoding="utf-8")
    try:
        new, decisions = plan(text, label_bare)
    except ValueError as exc:
        return {"file": str(path), "error": str(exc), "unwrapped": 0,
                "labelled": 0, "skipped": 0}
    unwrapped = sum(1 for d in decisions if d["action"] == "unwrap")
    labelled = sum(1 for d in decisions if d["action"] == "label")
    skipped = sum(1 for d in decisions if d["action"] == "skipped-hooked-pair")
    out = {"file": str(path), "unwrapped": unwrapped, "labelled": labelled,
           "skipped": skipped, "decisions": decisions}
    if check:
        return out
    try:
        out["residual_nested"] = count_nested(new)
    except ValueError as exc:
        return {"file": str(path), "error": "post-edit unbalanced: %s" % exc,
                "unwrapped": 0, "labelled": 0, "skipped": 0}
    if decisions:
        path.write_text(new, encoding="utf-8")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog=Path(__file__).name)
    ap.add_argument("--site", default=None)
    ap.add_argument("--files", nargs="*", default=[])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--no-label", action="store_true",
                    help="only unwrap; leave bare survivors bare")
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)
    root = Path(args.site) if args.site else Path(__file__).resolve().parent.parent / "site"
    if not root.is_dir():
        print("usage error: site dir missing: %s" % root, file=sys.stderr)
        return 2
    if args.files:
        pages = []
        for f in args.files:
            p = Path(f) if Path(f).is_absolute() else root / f
            if not p.is_file():
                print("usage error: no such page: %s" % p, file=sys.stderr)
                return 2
            pages.append(p)
    else:
        pages = sorted(root.rglob("*.html"))
    results = [process(p, args.check, not args.no_label) for p in pages]
    unwrapped = sum(r["unwrapped"] for r in results)
    labelled = sum(r["labelled"] for r in results)
    skipped = sum(r["skipped"] for r in results)
    residual = sum(r.get("residual_nested", 0) for r in results)
    errs = [r for r in results if "error" in r]
    report = {"schema": SCHEMA, "check": args.check, "label_bare": not args.no_label,
              "pages": len(pages), "unwrapped": unwrapped, "labelled": labelled,
              "skipped_hooked_pairs": skipped, "residual_nested": residual,
              "errors": len(errs),
              "files": [r for r in results
                        if r["unwrapped"] or r["labelled"] or r["skipped"] or "error" in r]}
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(report, indent=1, sort_keys=True) + "\n",
                                   encoding="utf-8")
    print("UNWRAP %s pages=%d unwrapped=%d labelled=%d skipped=%d residual=%d errors=%d"
          % ("CHECK" if args.check else "FIX", len(pages), unwrapped, labelled,
             skipped, residual, len(errs)))
    for r in report["files"][:60]:
        print("  %s: -%d +%d%s%s" % (Path(r["file"]).name, r["unwrapped"], r["labelled"],
                                     " skip=%d" % r["skipped"] if r["skipped"] else "",
                                     " ERROR " + r["error"] if "error" in r else ""))
    if errs:
        return 2
    if not args.check and residual:
        return 1
    return 1 if (args.check and (unwrapped or labelled)) else 0


if __name__ == "__main__":
    sys.exit(main())
