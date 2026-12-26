#!/usr/bin/env python3
"""W194 (mm2, 2026-12-25) — <picture> format-fallback ORDER verifier.

For every <picture> element in site/*.html, verify the modern source
formats are ordered before the fallback <img>, and that the fallback
carries explicit width/height:

  O1  modern_before_fallback — a format RANK ladder (avif > jxl > webp >
      jpeg-xl-others > heic > avif-less modern) must be non-increasing
      across successive <source> elements: the browser picks the FIRST
      matching source, so a better codec listed later is dead weight
      (MDN: "The browser will consider each of its child element's srcset
      attributes in turn and use the first match").
  O2  format_before_generic — a source whose type/media is the catch-all
      (no type= at all, or image/*) must not precede a narrower modern
      format source: the generic first wins every time and shadows the
      rest of the ladder.
  O3  img_fallback_last — the fallback <img> must be the LAST element
      child of <picture> (WHATWG places the img last; browsers honour
      source candidates before the img's own srcset, but img-first is a
      lint hazard for tools reading tree order).
  O4  img_explicit_dimensions — fallback <img> must carry explicit
      positive integer width= and height= (web.dev CLS: reserved box,
      or every format swap reflows the layout).
  O5  source_declares_resource — every <source> must carry a usable
      srcset= or src=; a resource-less source is dead markup that
      silently breaks the ladder when it matches.
  A1  img_has_alt — advisory: fallback img missing alt= entirely
      (sibling alt auditors own content; this only flags presence).
  A2  modern_type_valid — advisory: a source type= that looks like an
      image MIME but is not in the known modern/fallback registry, so
      the ladder cannot rank it (ranked unknown = treated as generic).

Ladder RANKS (lower = served first / more desirable):
  avif 0, jxl 1, webp 2, heic/heif 3, woff-style non-images ignored,
  everything else (png, jpeg, jpg, gif, svg+xml) = 9 (universal).

Exit codes: 0 clean (no errors), 1 findings with errors, 2 IO/usage,
3 SFW law violation (report not written). Same rc contract as the
sibling image_srcset_coverage_cli.py (W117).

Deterministic: sorted traversal, sorted findings, no clock, no network.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/picture-source-fallback/v1"
VERSION = "1.0.0"
DEFAULT_ROOT = "site"

LAWS: Dict[str, str] = {
    "O1": "modern_source_ladder_inverted",
    "O2": "generic_source_precedes_modern",
    "O3": "img_fallback_not_last",
    "O4": "img_missing_explicit_dimensions",
    "O5": "source_without_resource",
    "A1": "img_missing_alt",
    "A2": "source_type_unranked",
}

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")
_INT_RE = re.compile(r"^\s*(\d+)\s*$")

# subtype -> rank. Lower rank must appear earlier in the ladder.
FORMAT_RANK: Dict[str, int] = {
    "avif": 0,
    "jxl": 1,
    "webp": 2,
    "heic": 3,
    "heif": 3,
    "png": 9,
    "jpg": 9,
    "jpeg": 9,
    "gif": 9,
    "apng": 9,
    "svg+xml": 9,
    "bmp": 9,
    "tiff": 9,
}
GENERIC_TYPES = frozenset({"", "image/*"})
_IMAGE_TYPE_RE = re.compile(r"^image/([a-z0-9.+-]+)\s*$", re.I)


class SfwViolation(Exception):
    """Raised before any report is produced when a banned token is found."""


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def _short(url: str, n: int = 96) -> str:
    return url if len(url) <= n else url[:n] + f"...(+{len(url) - n} chars)"


def _positive_int(value: Optional[str]) -> bool:
    m = _INT_RE.match(value or "")
    return bool(m) and int(m.group(1)) > 0


def _md(text: str) -> str:
    """Escape a value for a Markdown table cell."""
    return text.replace("\\", "\\\\").replace("|", "\\|").replace(
        "\n", " ").replace("\r", " ")


def rank_of_type(type_attr: Optional[str]) -> Tuple[int, bool, bool]:
    """Return (rank, is_generic, is_unranked) for a source type=.

    No type at all is a catch-all candidate: generic (rank 9, unranked
    flag False). A well-formed image/* subtype we know gets its ladder
    rank. An image subtype outside the registry, or a non-image type,
    is generic + unranked (advisory A2), ranked 9 conservatively.
    """
    raw = (type_attr or "").strip()
    if raw.lower() in GENERIC_TYPES:
        return (9, True, False)
    m = _IMAGE_TYPE_RE.match(raw)
    if m:
        subtype = m.group(1).lower()
        if subtype in FORMAT_RANK:
            return (FORMAT_RANK[subtype], False, False)
        return (9, True, True)
    # media="all"/omitted with a type that is not an image MIME
    return (9, True, True)


# ------------------------------------------------------------------ collector

class Collector(HTMLParser):
    """Collect <picture> blocks: ordered source children + the img child."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.pictures: List[Dict[str, Any]] = []
        self._depth = 0                 # nesting depth inside a picture
        self._cur: Optional[Dict[str, Any]] = None
        self._stack: List[Optional[Dict[str, Any]]] = []
        self.has_html = False
        self._seq = 0                   # document order (minified-safe)

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        a = {k.lower(): v for k, v in attrs}
        low = tag.lower()
        if low == "html":
            self.has_html = True
        if low == "picture":
            blk: Dict[str, Any] = {"line": self.getpos()[0],
                                   "sources": [], "imgs": []}
            self._stack.append(self._cur)
            self._cur = blk
            self._depth += 1
            return
        if self._cur is not None:
            if low == "source":
                self._seq += 1
                self._cur["sources"].append(
                    {"line": self.getpos()[0], "ord": self._seq, "attrs": a})
            elif low == "img":
                self._seq += 1
                self._cur["imgs"].append(
                    {"line": self.getpos()[0], "ord": self._seq, "attrs": a})

    def handle_startendtag(self, tag: str,
                           attrs: List[Tuple[str, Optional[str]]]) -> None:
        a = {k.lower(): v for k, v in attrs}
        low = tag.lower()
        if low == "picture":
            # self-closed <picture/>: empty block, no fallback (O3 fires)
            self.pictures.append({"line": self.getpos()[0],
                                  "sources": [], "imgs": []})
            return
        if self._cur is not None and low in ("source", "img"):
            self._seq += 1
            self._cur["sources" if low == "source" else "imgs"].append(
                {"line": self.getpos()[0], "ord": self._seq, "attrs": a})

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "picture" and self._cur is not None and self._depth > 0:
            blk = self._cur
            self._cur = self._stack.pop() if self._stack else None
            self._depth = max(0, self._depth - 1)
            self.pictures.append(blk)


# --------------------------------------------------------------------- judge

def judge_picture(rel: str, idx: int, blk: Dict[str, Any]) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []

    def add(sev: str, code: str, line: int, detail: str) -> None:
        findings.append({
            "page": rel, "picture": idx, "severity": sev,
            "code": code, "law": LAWS[code.split("_")[0]],
            "line": line, "detail": detail,
        })

    sources = blk["sources"]
    imgs = blk["imgs"]
    pline = blk["line"]

    # O5: every source declares a resource
    for s in sources:
        has_resource = bool((s["attrs"].get("srcset") or "").strip()) or \
            bool((s["attrs"].get("src") or "").strip())
        if not has_resource:
            add("error", "O5", s["line"], "source declares no srcset=/src=")

    # ladder ranks for ordered sources (skip resource-less; already flagged)
    ranked: List[Tuple[int, str, bool, bool, int]] = []
    for s in sources:
        t = s["attrs"].get("type")
        rank, generic, unranked = rank_of_type(t)
        ranked.append((rank, (t or "").strip() or "(none)", generic,
                       unranked, s["line"]))
        if unranked:
            add("advisory", "A2", s["line"],
                f"type={_short(t or '')!r} outside the format ladder; "
                "ranked as universal fallback")

    # O1: successive ranks non-increasing (modern first)
    for (r1, t1, g1, _u1, _l1), (r2, t2, g2, _u2, l2) in zip(ranked, ranked[1:]):
        if r2 < r1 and not g1 and not g2:
            add("error", "O1", l2,
                f"{t2} (rank {r2}) listed after {t1} (rank {r1}); "
                "first-match browsers never reach it")

    # O2: generic (no type / image/*) must not precede a narrower source
    for i, (r1, t1, g1, u1, l1) in enumerate(ranked):
        if g1 and not u1 and i + 1 < len(ranked):
            r2, t2, g2, _u2, l2 = ranked[i + 1]
            if r2 < 9:
                add("error", "O2", l2,
                    f"generic {t1} source at line {l1} precedes modern "
                    f"{t2}; the generic candidate wins every match")
                break  # one representative finding per shadowing generic

    # O3/O4: fallback img
    if not imgs:
        add("error", "O3", pline, "picture has no fallback <img> child")
    else:
        for img in imgs[:-1]:
            add("error", "O3", img["line"],
                "picture has more than one <img>; extras are ignored by "
                "browsers — the last is treated as the fallback")
        img = imgs[-1]
        # O3 position: any source AFTER the fallback img line is a
        # misordered ladder tail (tree order, not source order).
        after = [s for s in sources if s["ord"] > img["ord"]]
        if after:
            add("error", "O3", after[0]["line"],
                f"{len(after)} source element(s) follow the fallback <img>; "
                "WHATWG places <img> last inside <picture>")
        w = img["attrs"].get("width")
        h = img["attrs"].get("height")
        if not (_positive_int(w) and _positive_int(h)):
            add("error", "O4", img["line"],
                f"fallback img needs explicit positive integer width/height "
                f"(width={w!r} height={h!r})")
        if "alt" not in img["attrs"]:
            add("advisory", "A1", img["line"],
                "fallback img has no alt attribute")
    return findings


def judge_page(rel: str, text: str) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    col = Collector()
    try:
        col.feed(text)
        col.close()
    except Exception:
        pass
    findings: List[Dict[str, Any]] = []
    for idx, blk in enumerate(col.pictures, start=1):
        findings.extend(judge_picture(rel, idx, blk))
    cen = {"pictures": len(col.pictures),
           "sources": sum(len(b["sources"]) for b in col.pictures),
           "fallback_imgs": sum(1 for b in col.pictures if b["imgs"])}
    return findings, cen


def _pct(part: int, whole: int) -> float:
    return round(100.0 * part / whole, 1) if whole else 0.0


def judge_root(root: Path, excludes: Tuple[str, ...] = ()) -> Dict[str, Any]:
    if not root.is_dir():
        raise FileNotFoundError(f"root is not a directory: {root}")
    pages = [p for p in sorted(root.rglob("*.html"))
             if p.is_file() and ".git" not in p.parts
             and not any(p.match(g) or str(p.relative_to(root)).startswith(
                 g.rstrip("/*") + "/") for g in excludes)]

    findings: List[Dict[str, Any]] = []
    per_page: List[Dict[str, Any]] = []
    totals: Dict[str, int] = {"pictures": 0, "sources": 0,
                              "fallback_imgs": 0, "html_files": 0}
    for page in pages:
        rel = page.relative_to(root).as_posix()
        hit = sfw_scan(rel)
        if hit:
            raise SfwViolation(f"{rel}: banned token {hit!r} in page path")
        text = page.read_text(encoding="utf-8", errors="replace")
        page_findings, cen = judge_page(rel, text)
        findings.extend(page_findings)
        totals["html_files"] += 1
        for k, v in cen.items():
            totals[k] += v
        if cen["pictures"]:
            per_page.append({"page": rel, **cen})

    findings.sort(key=lambda f: (f["page"], f["line"], f["code"],
                                 f["detail"]))
    per_page.sort(key=lambda r: r["page"])
    errors = sum(1 for f in findings if f["severity"] == "error")
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    bad = {f["page"] + "#" + str(f["picture"]) for f in findings
           if f["severity"] == "error"}
    census: Dict[str, Any] = dict(totals)
    census["ordered_picture_pct"] = (
        100.0 if not census["pictures"]
        else _pct(census["pictures"] - len(bad), census["pictures"]))
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "root": str(root),
        "ladder": {k: v for k, v in sorted(FORMAT_RANK.items(),
                                           key=lambda kv: (kv[1], kv[0]))},
        "html_files": len(pages),
        "census": census,
        "pages": per_page,
        "findings": findings,
        "summary": {"errors": errors,
                    "advisories": len(findings) - errors,
                    "by_law": dict(sorted(by_law.items()))},
        "clean": errors == 0,
        "clean_strict": not findings,
    }


# ------------------------------------------------------------------- render

def render_md(rep: Dict[str, Any]) -> str:
    c = rep["census"]
    out: List[str] = []
    out.append("# Picture source fallback-order report")
    out.append("")
    out.append(f"- schema: `{rep['schema']}` v{rep['version']}")
    out.append(f"- root: `{rep['root']}` · {rep['html_files']} HTML files")
    out.append(f"- <picture>: **{c['pictures']}** · <source>: "
               f"**{c['sources']}** · fallback <img>: **{c['fallback_imgs']}**")
    out.append(f"- ordered <picture> rate: **{c['ordered_picture_pct']}%**")
    out.append(f"- verdict: {'CLEAN' if rep['clean'] else 'FINDINGS'}"
               + (" (strict: 0 advisories)" if rep["clean_strict"] else ""))
    out.append("")
    out.append("## Format ladder (rank = served-first preference)")
    out.append("")
    out.append("| rank | subtype |")
    out.append("|---|---|")
    last = None
    for k, v in sorted(rep["ladder"].items(), key=lambda kv: (kv[1], kv[0])):
        out.append(f"| {v if v != last else '〃'} | `{k}` |")
        last = v
    out.append("")
    out.append("## Laws")
    out.append("")
    for code, law in sorted(LAWS.items()):
        n = rep["summary"]["by_law"].get(law, 0)
        out.append(f"- **{code}** `{law}` — {n}")
    out.append("")
    if rep["findings"]:
        out.append("## Findings")
        out.append("")
        out.append("| sev | law | page | line | detail |")
        out.append("|---|---|---|---|---|")
        for f in rep["findings"]:
            out.append(f"| {_md(f['severity'])} | {f['code']} "
                       f"`{_md(f['law'])}` | `{_md(f['page'])}` "
                       f"(pic {f['picture']}) | {f['line']} | "
                       f"{_md(f['detail'])} |")
        out.append("")
    else:
        out.append("No findings: every <picture> orders its formats "
                   "modern-first with a fully-declared fallback <img>.")
        out.append("")
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    a = ap.parse_args(argv)
    try:
        rep = judge_root(Path(a.root), tuple(a.exclude))
    except SfwViolation as exc:
        print(f"picture_source_fallback_cli: SFW LAW VIOLATION — report NOT "
              f"written: {exc}", file=sys.stderr)
        return 3
    except (FileNotFoundError, OSError) as exc:
        print(f"picture_source_fallback_cli: {exc}", file=sys.stderr)
        return 2
    if a.json_out:
        Path(a.json_out).write_text(
            json.dumps(rep, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if a.md_out:
        Path(a.md_out).write_text(render_md(rep), encoding="utf-8")
    if a.json:
        print(json.dumps(rep, indent=1, sort_keys=True))
    else:
        print(render_md(rep), end="")
    if not rep["clean"]:
        return 1
    if a.strict_advisories and not rep["clean_strict"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
