#!/usr/bin/env python3
"""picture_source_selection_cli.py — <picture> branch algebra (W360, mm2).

Schema ``l3-portfolio/picture-source-selection/v1``. Read-only, pure-stdlib,
offline, byte-deterministic. Walks HTML under ``--root`` (repeatable, default
``site``), parses every ``<picture>`` into its ORDERED ``<source media=…>``
branches plus the ``<img>`` fallback, and grades the SELECTION ALGEBRA ACROSS
branches — the one srcset axis no incumbent tool opens:

* W104 ``check_srcset_width_audit`` grades descriptor grammar and ascending
  widths PER ATTRIBUTE; it never looks at a sibling ``<source>``.
* W117 ``image_srcset_coverage`` grades PRESENCE and per-element attribute
  legality; ``sources_under_media`` counts video/audio parents, not picture
  media algebra.
* W197 ``responsive_srcset_sizes`` owns ``sizes="auto"``/lazy semantics.
* W211 ``check_img_srcset_descriptor`` applies first-match-wins INSIDE one
  ``sizes`` list and demand-vs-dpr against the GLOBAL peak; a branch that
  only ever serves 600–800 px is graded against the site's widest viewport.
* W487 ``img_intrinsic_dim_mismatch`` decodes pixels behind descriptors.

Unowned: the spec makes ``<img srcset>`` selection *the first matching
``<source>`` in tree order wins, and the ``<img>`` renders only when every
source fails to match* (html.spec.whatwg.org/multipage/images.html,
developer.mozilla.org picture). Therefore a branch whose media interval is
covered by earlier branches can NEVER win (P1); a fallback whose sources tile
the whole width range can NEVER render (P2); and per-branch demand must be
measured against THAT BRANCH's interval, not the global peak (P5).

Conservatism contract (the whole tool rests on this):

* intervals are half-open ``[lo, hi)``: ``max-width: 999`` becomes ``[0,
  1000)``, so ``999``/``1000`` pair-up authoring tiles cleanly;
* a media value we cannot fully parse (em/rem/%, ``orientation``,
  ``aspect-ratio``, ``not``, unmodelled features, disjoint query unions)
  yields an UNKNOWN interval — it never convicts and blocks any coverage
  conclusion spanning it;
* a ``<source type="…">`` only matches browsers that support that type, so a
  typed source never contributes coverage and never lets P1/P2 convict (the
  webp→avif→jpg fallback idiom is sacred; it stays census-only);
* descriptor grammar itself is DELEGATED to W104's ``parse_srcset`` — a hard
  import, no second parser.

Laws. Errors (rc 1):
  P1 source_branch_dead      a type-less, fully-parsed branch whose media
                             interval is covered by the union of earlier
                             type-less parsed branches — dead authoring
                             (ordering bug or stale leftover).
  P2 img_fallback_dead       every source is type-less and fully parsed and
                             their intervals tile [0,∞) — the ``<img>`` can
                             never render, so its src/alt/dims are a phantom.
Advisories (rc-neutral):
  P3 fallback_unprepared     a viewport region reaches the ``<img>`` (gap
                             under all parsed type-less branches) and the
                             fallback has no srcset candidates — that region
                             renders one un-laddered file at full width.
  P4 branch_single_candidate a live branch carries exactly one width
                             candidate: art-direction with no ladder.
  P5 branch_demand_mismatch  the branch's widest viewport × --dpr-cap exceeds
                             its largest w — the branch upscales inside its
                             own media interval (per-branch, unlike W211 F3).
Census only, NEVER fires: sources_under_picture, sources_typed,
sources_media_unknown, branches_dead, gap_regions.

rc law: 0 no errors · 1 errors (or --strict-advisories hits) · 2 bad
invocation / unreadable root / vacuous run (zero pictures — never reports
green) · 3 boundary law (protected path, LAN literal, banned vocabulary in
arguments or page text outside HTML comments).

Usage:
    picture_source_selection_cli.py [--root DIR]... [--exclude GLOB]...
        [--dpr-cap F] [--max-findings N] [--top N] [--strict-advisories]
        [--json] [--json-out FILE] [--md-out FILE]

Verification (W360):
    python3 scripts/picture_source_selection_cli.py --root site
    python3 -m pytest tests/test_wave360mm2_picture_source_selection_cli.py -q
"""
from __future__ import annotations

import argparse
import fnmatch
import importlib.util
import json
import math
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

TOOL = "picture_source_selection_cli"
VERSION = "1.0.0"
SUMMARY = "grade <picture> first-match branch algebra across sibling media sources"
SCHEMA = "l3-portfolio/picture-source-selection/v1"
W104_PATH = Path(__file__).with_name("check_srcset_width_audit.py")
SOURCES = (
    "html.spec.whatwg.org/multipage/images.html",
    "developer.mozilla.org/en-US/docs/Web/HTML/Element/picture",
    "developer.mozilla.org/en-US/docs/Web/CSS/CSS_media_queries/Using_media_queries",
)
PROTECTED = ("/home/jonathon/ZWork", "/home/jonathon/Probate", "/mnt/backup")
BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")
_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_LAN_RE = re.compile(
    r"(?<![\d.])(?:"
    r"10(?:\.\d{1,3}){3}"
    r"|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}"
    r")(?!\.?\d)")

LAWS: Dict[str, Tuple[str, str]] = {
    "P1": ("source_branch_dead", "error"),
    "P2": ("img_fallback_dead", "error"),
    "P3": ("fallback_unprepared", "advisory"),
    "P4": ("branch_single_candidate", "advisory"),
    "P5": ("branch_demand_mismatch", "advisory"),
}
INF = math.inf
VOID = frozenset({"img", "source", "br", "hr", "input", "meta", "link",
                  "area", "base", "col", "embed", "param", "track", "wbr"})


class InputLaw(Exception):
    pass


class BoundaryLaw(Exception):
    pass


# ------------------------------------------------------------- media algebra

_FEATURE_RE = re.compile(r"\(\s*([a-z-]+)\s*(<=|>=|:)\s*([^)]+?)\s*\)", re.I)
_LENGTH_RE = re.compile(r"^(\d+(?:\.\d+)?)(px|em|rem|%)?$", re.I)
_PREFIX_RE = re.compile(r"^(only\s+|not\s+)?([a-z]+\s+)?", re.I)
_OK_WORDS = frozenset({"and", "screen", "all", "print", "speech"})


def _len_px(raw: str) -> Optional[float]:
    m = _LENGTH_RE.match(raw)
    if not m or (m.group(2) and m.group(2).lower() != "px"):
        return None
    return float(m.group(1))

def parse_media(value: str) -> Optional[Tuple[float, float]]:
    """media attr -> half-open viewport interval [lo, hi), or None=UNKNOWN.

    ``max-width: 999`` -> [0, 1000). Empty/absent value -> [0, inf): a
    source with no media attribute matches every viewport (MDN <source>).
    None on any feature we cannot certify (em/rem/% lengths, orientation,
    aspect-ratio, not, unknown features) or a disjoint query union — never
    a conviction, never coverage.
    """
    text = value.strip()
    if not text:
        return (0.0, INF)
    parts: List[Tuple[float, float]] = []
    for query in _split_top(text, ","):
        iv = _parse_query(query)
        if iv is None:
            return None
        if iv[0] < iv[1]:
            parts.append(iv)
    if not parts:
        return None
    parts = _merge(parts)
    if len(parts) > 1:
        return None
    return parts[0]


def _split_top(text: str, sep: str) -> List[str]:
    out, buf, depth = [], [], 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == sep and depth == 0:
            out.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    out.append("".join(buf))
    return out


def _parse_query(query: str) -> Optional[Tuple[float, float]]:
    m = _PREFIX_RE.match(query.strip())
    assert m is not None
    if (m.group(1) or "").strip().lower() == "not":
        return None
    q = query.strip()[m.end():]
    lo, hi, saw = 0.0, INF, False
    if re.search(r"\(\s*[a-z-]+\s*\)", q):
        return None                        # colon-less feature: unmodelled
    rest = _FEATURE_RE.sub("", q)
    for w in re.split(r"[\s()]+", rest.lower()):
        if w and w not in _OK_WORDS:
            return None
    for m in _FEATURE_RE.finditer(q):
        name, op, raw = m.group(1).lower(), m.group(2), m.group(3).strip()
        n = _len_px(raw)
        if n is None:
            return None
        saw = True
        if name == "min-width" or (name == "width" and op == ">="):
            lo = max(lo, n)
        elif name == "width" and op == ":":
            lo = max(lo, n)
            hi = min(hi, n + 1.0)
        elif name == "max-width" or (name == "width" and op == "<="):
            hi = min(hi, n + 1.0)
        else:
            return None
    if not saw:
        return None
    return (lo, hi)


def _merge(pairs: Sequence[Tuple[float, float]]
           ) -> List[Tuple[float, float]]:
    out: List[Tuple[float, float]] = []
    for lo, hi in sorted(pairs):
        if out and lo <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], hi))
        else:
            out.append((lo, hi))
    return out


def _covers(pairs: Sequence[Tuple[float, float]],
            lo: float, hi: float) -> bool:
    """[lo,hi) ⊆ union of merged half-open pairs."""
    for plo, phi in pairs:
        if phi <= lo:
            continue
        if plo > lo:
            return False
        return phi >= hi
    return False


def _gaps(pairs: Sequence[Tuple[float, float]]
          ) -> List[Tuple[float, float]]:
    out, cursor = [], 0.0
    for plo, phi in sorted(pairs):
        if plo > cursor:
            out.append((cursor, plo))
        cursor = max(cursor, phi)
    if cursor < INF:
        out.append((cursor, INF))
    return out


def _fmt_iv(iv: Tuple[float, float]) -> str:
    lo, hi = iv
    if lo <= 0 and hi == INF:
        return "any width"
    if hi == INF:
        return f">={lo:g}px"
    if lo <= 0:
        return f"<={hi - 1:g}px"
    return f"{lo:g}-{hi - 1:g}px"


def _fmt_union(pairs: Sequence[Tuple[float, float]]) -> str:
    return " + ".join(_fmt_iv(p) for p in pairs) or "no earlier branch"


# ---------------------------------------------------------------- html parse

def _load_w104():
    if not W104_PATH.is_file():
        raise ImportError(f"W104 module not found at {W104_PATH}")
    spec = importlib.util.spec_from_file_location("_w104_pss", W104_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load W104 module from {W104_PATH}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_w104_pss"] = mod
    spec.loader.exec_module(mod)
    if not hasattr(mod, "parse_srcset"):
        raise ImportError("W104 module lacks parse_srcset()")
    return mod


class PictureCollector(HTMLParser):
    """Collect <picture> blocks: ordered sources + first fallback img."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.pictures: List[dict] = []
        self._stack: List[str] = []
        self._cur: Optional[dict] = None

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        line = self.getpos()[0]
        if tag == "picture":
            if self._cur is not None:
                raise InputLaw("nested <picture> — malformed input")
            self._cur = {"line": line, "sources": [], "img": None}
        elif self._cur is not None and self._stack \
                and self._stack[-1] == "picture":
            if tag == "source":
                self._cur["sources"].append({"line": line, "attrs": a})
            elif tag == "img" and self._cur["img"] is None:
                self._cur["img"] = {"line": line, "attrs": a}
        if tag not in VOID:
            self._stack.append(tag)

    def handle_endtag(self, tag):
        if tag == "picture" and self._cur is not None:
            self.pictures.append(self._cur)
            self._cur = None
        if tag in self._stack:
            while self._stack and self._stack[-1] != tag:
                self._stack.pop()
            self._stack.pop()


# --------------------------------------------------------------------- audit

def _widths(cands: List[Tuple[str, str]]) -> List[float]:
    out = []
    for desc in (d for _u, d in cands):
        m = re.fullmatch(r"(\d+(?:\.\d+)?)w", desc)
        if m:
            out.append(float(m.group(1)))
    return out


def _f(path: str, line: int, law: str, detail: dict, reason: str) -> dict:
    name, sev = LAWS[law]
    return {"law": law, "law_name": name, "severity": sev,
            "where": f"{path}:{line}", "detail": detail, "reason": reason}


def audit_picture(pic: dict, w104, path: str,
                  dpr_cap: float) -> Tuple[List[dict], dict]:
    findings: List[dict] = []
    cen = {"branches_dead": 0, "sources_typed": 0,
           "sources_media_unknown": 0, "gap_regions": 0}
    img = pic["img"]
    graded: List[dict] = []
    for s in pic["sources"]:
        media = s["attrs"].get("media", "")
        try:
            cands = w104.parse_srcset(s["attrs"].get("srcset", ""))
        except Exception:
            cands = []
        iv = parse_media(media)
        typed = bool(s["attrs"].get("type", "").strip())
        if iv is None:
            cen["sources_media_unknown"] += 1
        if typed:
            cen["sources_typed"] += 1
        graded.append({"line": s["line"], "media": media, "iv": iv,
                       "typed": typed, "cands": cands,
                       "ws": _widths(cands), "dead": False})

    # P1 / P2 coverage: type-less, fully-parsed branches in tree order only.
    cover: List[Tuple[float, float]] = []
    any_typed_or_unknown = any(g["typed"] or g["iv"] is None
                               for g in graded)
    for g in graded:
        if g["typed"] or g["iv"] is None:
            continue
        lo, hi = g["iv"]
        if _covers(cover, lo, hi):
            g["dead"] = True
            cen["branches_dead"] += 1
            findings.append(_f(
                path, g["line"], "P1",
                {"media": g["media"], "interval": _fmt_iv(g["iv"]),
                 "covered_by": _fmt_union(cover)},
                f"<source media={g['media']!r} spans {_fmt_iv(g['iv'])}, "
                "already served by earlier sibling branches — it can never "
                "win the first-match scan"))
        else:
            cover = _merge(cover + [(lo, hi)])

    if img is not None and graded and not any_typed_or_unknown:
        if _covers(cover, 0.0, INF):
            findings.append(_f(
                path, img["line"], "P2",
                {"branches": len(graded), "union": _fmt_union(cover)},
                "the sources' media intervals tile every viewport width and "
                "none carries a type — the <img> fallback can never render"))
        else:
            gap_ivs = _gaps(cover)
            cen["gap_regions"] += len(gap_ivs)
            try:
                img_cands = w104.parse_srcset(img["attrs"].get("srcset", ""))
            except Exception:
                img_cands = []
            if not img_cands:
                findings.append(_f(
                    path, img["line"], "P3",
                    {"gaps": [_fmt_iv(g) for g in gap_ivs[:6]]},
                    "viewports " + ", ".join(_fmt_iv(g) for g in gap_ivs[:4])
                    + " match no branch and the fallback <img> has no "
                    "srcset — one un-laddered file serves them"))

    # P4 / P5 per live branch.
    for g in graded:
        if g["dead"] or g["iv"] is None or g["typed"]:
            continue
        if len(g["ws"]) == 1:
            findings.append(_f(
                path, g["line"], "P4",
                {"media": g["media"], "interval": _fmt_iv(g["iv"]),
                 "max_w": max(g["ws"])},
                "live branch offers a single width candidate — no density "
                "ladder for this viewport slice"))
        if g["ws"] and math.isfinite(g["iv"][1]):
            need = (g["iv"][1] - 1) * dpr_cap
            if max(g["ws"]) < need:
                findings.append(_f(
                    path, g["line"], "P5",
                    {"media": g["media"], "interval": _fmt_iv(g["iv"]),
                     "max_w": max(g["ws"]), "need": round(need)},
                    f"branch serves viewports up to {g['iv'][1] - 1:g}px; "
                    f"at --dpr-cap {dpr_cap:g} that demands {need:g}px but "
                    f"its largest candidate is {max(g['ws']):g}w — this "
                    "branch upscales inside its own media interval"))
    return findings, cen


# -------------------------------------------------------------------- inputs

def html_files(roots: Sequence[str],
               excludes: Sequence[str]) -> List[Path]:
    out: List[Path] = []
    seen = set()
    for root in roots:
        rp = Path(root)
        if rp.is_file():
            cands = [rp]
        elif rp.is_dir():
            cands = sorted(rp.rglob("*.html"))
        else:
            raise InputLaw(f"cannot read root {root!r}: no such file or "
                           "directory")
        for c in cands:
            key = str(c.resolve())
            if key in seen:
                continue
            if any(fnmatch.fnmatch(str(c), pat) for pat in excludes):
                continue
            seen.add(key)
            out.append(c)
    return out


def collect(paths: Iterable[Path]) -> List[Tuple[str, int, dict]]:
    out: List[Tuple[str, int, dict]] = []
    for p in paths:
        try:
            raw = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw(f"cannot read {p}: {exc.strerror or exc}")
        visible = _COMMENT_RE.sub(" ", raw)
        for w in _WORD_RE.findall(visible.lower()):
            if w in BANNED_SFW_TOKENS:
                raise BoundaryLaw("banned vocabulary in scanned content: "
                                  + p.name)
        col = PictureCollector()
        try:
            col.feed(raw)
            col.close()
        except InputLaw:
            raise
        except Exception as exc:
            raise InputLaw(f"malformed HTML in {p}: {exc}")
        for pic in col.pictures:
            out.append((str(p), pic["line"], pic))
    return out


# ----------------------------------------------------------------- reporting

def totals(findings: List[dict]) -> dict:
    return {"errors": sum(1 for f in findings if f["severity"] == "error"),
            "advisories": sum(1 for f in findings
                              if f["severity"] == "advisory")}


def render_markdown(doc: dict, top: int) -> str:
    t, c = doc["totals"], doc["census"]
    out = [f"# {doc['tool']} {doc['version']} — <picture> branch algebra",
           "",
           f"inputs: {len(doc['inputs'])} file(s) · pictures: {c['pictures']}"
           f" · sources: {c['sources']} · fallbacks: {c['img_fallbacks']}"
           f" (missing fallback: {c['no_fallback']})",
           f"typed sources: {c['sources_typed']} · unknown media: "
           f"{c['sources_media_unknown']} · dead branches: "
           f"{c['branches_dead']} · gap regions: {c['gap_regions']}",
           f"totals: {t['errors']} error(s), {t['advisories']} advisor"
           f"{'ies' if t['advisories'] != 1 else 'y'}", ""]
    shown = doc["findings"] if top < 0 else doc["findings"][:top]
    if shown:
        out += ["| law | where | branch | reason |", "|---|---|---|---|"]
        for f in shown:
            d = f["detail"]
            branch = d.get("interval") or d.get("union") or \
                ",".join(d.get("gaps", [])) or f"{len(d.get('branches', []))}"
            out.append(f"| {f['law']} {f['law_name']} | {f['where']} | "
                       f"{branch} | {f['reason']} |")
        if len(shown) < len(doc["findings"]):
            out.append("")
            out.append(f"… {len(doc['findings']) - len(shown)} more "
                       "finding(s) in the JSON document.")
    else:
        out.append("No findings.")
    out += ["", "Sources: " + " · ".join(doc["sources"]), ""]
    return "\n".join(out)


# ---------------------------------------------------------------------- main

def die(msg: str, rc: int = 2) -> int:
    print(f"{TOOL}: {msg}", file=sys.stderr)
    return rc


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog=TOOL, description=SUMMARY)
    ap.add_argument("--root", action="append", default=None)
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--dpr-cap", type=float, default=2.0)
    ap.add_argument("--max-findings", type=int, default=-1)
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    args = ap.parse_args(argv)
    roots = args.root if args.root else ["site"]

    for arg in list(roots) + list(args.exclude):
        for bad in PROTECTED:
            if bad in arg:
                return die("refusing a protected path argument", 3)
        if _LAN_RE.search(arg):
            return die("refusing an argument carrying a private LAN "
                       "literal", 3)
        for w in _WORD_RE.findall(arg.lower()):
            if w in BANNED_SFW_TOKENS:
                return die("refusing an argument carrying banned "
                           "vocabulary", 3)
    if args.dpr_cap <= 0 or not math.isfinite(args.dpr_cap):
        return die(f"--dpr-cap must be a finite number > 0, got {args.dpr_cap}")
    if args.max_findings == 0 or args.max_findings < -1:
        return die("--max-findings must be -1 (all) or >= 1")
    if args.top < -1:
        return die("--top must be -1 (all) or >= 0")

    try:
        w104 = _load_w104()
    except ImportError as exc:
        return die(str(exc))
    try:
        paths = html_files(roots, args.exclude)
        pictures = collect(paths)
    except InputLaw as exc:
        return die(str(exc))
    except BoundaryLaw as exc:
        return die(str(exc), 3)
    if not pictures:
        return die(f"vacuous run: zero <picture> elements under "
                   f"{', '.join(map(str, roots))} — nothing to grade; not "
                   "reporting green")

    findings: List[dict] = []
    cen = {"files": len(paths), "pictures": 0, "sources": 0,
           "img_fallbacks": 0, "no_fallback": 0, "sources_typed": 0,
           "sources_media_unknown": 0, "branches_dead": 0,
           "gap_regions": 0, "dpr_cap": args.dpr_cap}
    for path, _pline, pic in sorted(pictures, key=lambda x: (x[0], x[1])):
        cen["pictures"] += 1
        cen["sources"] += len(pic["sources"])
        if pic["img"] is None:
            cen["no_fallback"] += 1
        else:
            cen["img_fallbacks"] += 1
        fs, sub = audit_picture(pic, w104, path, args.dpr_cap)
        findings.extend(fs)
        for k in ("branches_dead", "sources_typed", "sources_media_unknown",
                  "gap_regions"):
            cen[k] += sub[k]
    findings.sort(key=lambda f: (f["where"].rsplit(":", 1)[0],
                                 int(f["where"].rsplit(":", 1)[1]), f["law"]))

    t = totals(findings)
    limited = findings
    if 0 < args.max_findings < len(findings):
        limited = findings[:args.max_findings]
        all_t = totals(findings)
        t = {"errors": all_t["errors"], "advisories": all_t["advisories"],
             "shown": totals(limited), "truncated": True}
    doc = {"schema": SCHEMA, "tool": TOOL, "version": VERSION,
           "inputs": sorted({p for p, _l, _x in pictures}),
           "knobs": {"dpr_cap": args.dpr_cap,
                     "max_findings": args.max_findings,
                     "strict_advisories": args.strict_advisories,
                     "top": args.top},
           "census": cen, "totals": t, "findings": limited,
           "sources": list(SOURCES)}
    rc = 0
    if t["errors"] or (args.strict_advisories and t["advisories"]):
        rc = 1
    blob = json.dumps(doc, sort_keys=True, separators=(",", ":"))
    if args.json_out:
        Path(args.json_out).write_text(blob + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_markdown(doc, args.top),
                                     encoding="utf-8")
    if args.json:
        print(blob)
    elif not (args.json_out or args.md_out):
        sys.stdout.write(render_markdown(doc, args.top))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
