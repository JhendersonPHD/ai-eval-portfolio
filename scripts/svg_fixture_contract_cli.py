#!/usr/bin/env python3
"""svg_fixture_contract_cli.py — W362 (mm2): SVG chart-fixture CONTRACT auditor.

Which .svg fixtures does the site actually consume, does every reference
resolve, and does each fixture satisfy the contract of the EMBEDDING MODE
that consumes it? Read-only, pure stdlib, offline, byte-deterministic.

WHY THIS CLI EXISTS (collision disclosed, not implied)
------------------------------------------------------
Twelve sibling CLIs grade SVG in this lane; every one of them grades a FILE
in isolation and none models the BOUNDARY:

  * ``portfolio_svg_viewbox_audit_cli.py`` (W128) — E1/E2/E3 + A1-A4 fire for
    EVERY ``<svg>`` root in .html and .svg files regardless of who embeds
    them. Its A3 resolves ``aria-labelledby`` ids WITHIN one page — it never
    resolves a ``<use href="chart.svg#sym">`` to the referenced FILE.
  * ``check_svg_charts.py`` (w289) — walks ``root.rglob('*.svg')``: title/
    desc/viewBox existence for ALL fixtures, referenced or not.
  * ``svg_asset_fixture_gate_cli.py`` (W309) — pixel MAGNITUDE of standalone
    assets; never opens HTML, never reads a reference.
  * ``svg_role_title_conformance_cli.py`` (W195) — scans .html ONLY, and its
    R3/R6 ``<use>`` laws are INLINE shadow trees (same document).
  * ``svg_chart_a11y_binding_cli.py`` (W361) — name/desc BINDING grammar
    within one root; deliberately never crosses into another file.
  * ``svg_deferred_src_parity_cli.py`` (W259) — lazy-swap seams only.

Unowned, and owned here: the REFERENCE GRAPH from host pages/CSS to fixture
files, and the per-MODE contract. A fixture whose title/desc/role are perfect
is still invisible to a screen reader when the only consumer is
``<img src="chart.svg">`` (the alt attribute is the sole name channel across
that boundary); ``<use href="chart.svg#sym">`` silently renders nothing when
``chart.svg`` is renamed; ``href="Chart.svg"`` on a case-sensitive server is a
404 nobody's file-level linter can see; an asset used as ``background-image``
is decoration no AT will ever name. These are the bugs that survive every
existing green CI badge.

LAWS (schema ``l3-portfolio/svg-fixture-contract/v1``)
  V1 fixture_missing        [error]    a .svg reference resolves to no file on
       disk (host-relative, then root-relative; query/fragment stripped).
  V2 fixture_case_mismatch  [error]    the file exists ONLY under a different
       case — works on the dev laptop, 404 on Linux CI/servers.
  V3 fragment_unresolved    [error]    ``file.svg#frag``: no element with
       ``id="frag"`` (or ``view="frag"``) inside the asset, and the fragment
       is not a ``svgView(...)``/preserveAspectRatio parameter.
  V4 img_missing_alt        [error]    ``<img src="x.svg">`` with no alt
       attribute: the asset's <title> is NOT exposed across the img boundary,
       so the chart announces nothing (MDN svg a11y guidance; alt is the
       only name channel here).
  V5 img_symbol_fragment    [advisory] ``<img src="x.svg#sym">``: in an img
       context only ``#svgView(...)``-style parameters apply; a bare symbol
       id is ignored — the crop/selection the author intended won't happen.
  V6 img_unscalable_asset   [advisory] asset consumed via <img> declares no
       viewBox and no absolute width/height, and the host tag carries no
       width/height: SVG2 default object size (300x150) pins the chart.
  V7 use_shadow_name        [advisory] ``<use href="x.svg#sym">`` where the
       external asset carries a <title> — AT exposure of cross-document
       shadow names is inconsistent; host should name the <use>/<svg>.
  V8 asset_orphan           [advisory] a .svg under the asset corpus is
       referenced by no page or stylesheet under --root (dead weight, or a
       renamed-reference the graph missed).
  V9 dup_asset_content      [advisory] two assets whose normalised bytes
       (comments/decl/whitespace stripped, casefolded) are identical — the
       same chart shipped under different filenames.
  V10 decorative_at_document_boundary [advisory] asset marked
       ``aria-hidden="true"``/``role="presentation"``/``role="none"`` consumed
       via ``<object>``/``<embed>``/``<iframe>``: the boundary creates a
       document, so the author's decoration intent does not cross it.
  V11 asset_missing_viewbox [advisory] a CONTENT-referenced asset (img/object/
       embed/iframe/use/image) whose root <svg> declares no viewBox — the
       chart cannot scale to its container. Icon/css-only consumption is
       exempt (favicon 16x16 has no scaling contract).
  V12 asset_missing_role_img [advisory] content-referenced asset whose root
       <svg> has no ``role="img"``: browsers map inline SVG to the graphics
       roles inconsistently; role=img names the chart subtree reliably.
  V13 asset_missing_title     [advisory] content-referenced asset with no
       non-empty ``<title>`` child: the SVG accessible-name source is absent.
  V14 asset_missing_desc      [advisory] content-referenced asset with no
       non-empty ``<desc>`` child: chart data has no long description.

REFERENCE MODES parsed: ``<img src>``, ``<use href|xlink:href>``,
``<object data>``, ``<embed src>``, ``<iframe src>``, ``<link rel=icon|
apple-touch-icon|mask-icon href>``, inline ``style`` url(), ``<style>`` blocks,
and .css files under --root. External (http(s)://, //, data:) and same-document
``href="#id"`` fragments are out of scope (inline graph = W195/W361).

Usage:
    svg_fixture_contract_cli.py [--root DIR]... [--assets DIR]...
        [--exclude GLOB]... [--max-findings N] [--top N]
        [--strict-advisories] [--json] [--json-out F] [--md-out F]

Exit codes: 0 clean | 1 >=1 error (or advice under --strict) |
2 input law: bad path/knob, malformed file, VACUOUS run (zero references
AND zero assets — never a false green) | 3 boundary law: protected path,
private-LAN literal, banned explicit vocabulary (in args or file text).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

TOOL = "svg_fixture_contract_cli"
VERSION = "1.0.0"
SCHEMA = "l3-portfolio/svg-fixture-contract/v1"
SUMMARY = "SVG fixture reference-graph + embedding-mode contract auditor"
SOURCES = (
    "developer.mozilla.org/en-US/docs/Web/SVG/Reference/Element/title",
    "developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img",
    "w3.org/TR/SVG2/struct.html",
    "w3.org/TR/core-aam-1.2/",
)
PROTECTED = ("/home/jonathon/ZWork", "/home/jonathon/Probate", "/mnt/backup")
BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")
_COMMENT_RE = re.compile(r"<!--.*?-->|/[*][*]?(?:.*?)[*]/", re.S)


def blank_comments(text: str) -> str:
    """Neutralise comment bodies while keeping line positions intact."""
    return _COMMENT_RE.sub(
        lambda m: "".join("\n" if c == "\n" else " " for c in m.group(0)),
        text)


_LAN_RE = re.compile(
    r"(?<![\d.])(?:"
    r"10(?:\.\d{1,3}){3}"
    r"|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}"
    r")(?!\.?\d)")

LAWS: Dict[str, Tuple[str, str]] = {
    "V1": ("fixture_missing", "error"),
    "V2": ("fixture_case_mismatch", "error"),
    "V3": ("fragment_unresolved", "error"),
    "V4": ("img_missing_alt", "error"),
    "V5": ("img_symbol_fragment", "advisory"),
    "V6": ("img_unscalable_asset", "advisory"),
    "V7": ("use_shadow_name", "advisory"),
    "V8": ("asset_orphan", "advisory"),
    "V9": ("dup_asset_content", "advisory"),
    "V10": ("decorative_at_document_boundary", "advisory"),
    "V11": ("asset_missing_viewbox", "advisory"),
    "V12": ("asset_missing_role_img", "advisory"),
    "V13": ("asset_missing_title", "advisory"),
    "V14": ("asset_missing_desc", "advisory"),
}

_TAG_RE = re.compile(r"<([A-Za-z][^\s/>]*)\b((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>",
                     re.S)
_ATTR_RE = re.compile(
    r"""([^\s=/>]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))""")
_URL_RE = re.compile(r"url\(\s*['\"]?([^'\")]+?)['\"]?\s*\)", re.I)
_STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.S | re.I)
_DECOR_ROLES = frozenset({"presentation", "none"})
_CONTENT_MODES = frozenset({"img", "object", "embed", "iframe", "use",
                            "image"})

DOC_MODES = ("object", "embed", "iframe")


class InputLaw(Exception):
    pass


class BoundaryLaw(Exception):
    pass


def _attrs(raw: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for m in _ATTR_RE.finditer(raw):
        key = m.group(1).strip().lower()
        val = m.group(2)
        if val is None:
            val = m.group(3) if m.group(3) is not None else (m.group(4) or "")
        if key and key not in out:
            out[key] = val
    return out


def _line_of(src: str, pos: int) -> int:
    return src.count("\n", 0, pos) + 1


def is_svg_path(target: str) -> bool:
    path = target.split("#", 1)[0].split("?", 1)[0]
    return path.lower().endswith(".svg")


def is_external(target: str) -> bool:
    return (bool(re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target))
            or target.startswith("//"))


def split_ref(target: str) -> Tuple[str, str]:
    path, _, frag = target.partition("#")
    path = path.split("?", 1)[0]
    frag = frag.split("?", 1)[0]
    return path, frag


def collect_refs(host: Path, src: str) -> List[dict]:
    """Every .svg reference in one host document, with embedding mode."""
    refs: List[dict] = []
    visible = blank_comments(src)

    for m in _TAG_RE.finditer(visible):
        tag = m.group(1).lower()
        at = _attrs(m.group(2))
        line = _line_of(visible, m.start())
        if tag == "use":
            tgt = at.get("href") or at.get("xlink:href") or ""
            mode = "use"
        elif tag == "image":
            tgt = at.get("href") or at.get("xlink:href") or ""
            mode = "image"
        elif tag == "img":
            tgt = at.get("src") or ""
            mode = "img"
        elif tag == "object":
            tgt = at.get("data") or ""
            mode = "object"
        elif tag == "embed":
            tgt = at.get("src") or ""
            mode = "embed"
        elif tag == "iframe":
            tgt = at.get("src") or ""
            mode = "iframe"
        elif tag == "link":
            rel = at.get("rel", "").lower()
            if not any(k in rel for k in ("icon",)):
                continue
            tgt = at.get("href") or ""
            mode = "icon"
        else:
            continue
        if not tgt or tgt.startswith("#") or is_external(tgt) \
                or tgt.startswith("data:") or not is_svg_path(tgt):
            continue
        refs.append({"mode": mode, "target": tgt, "line": line,
                     "attrs": at, "host": host})

    # style url() in attributes and <style> blocks
    for m in re.finditer(r"style\s*=\s*\"([^\"]*)\"", visible, re.I):
        for u in _URL_RE.finditer(m.group(1)):
            _add_css(refs, host, u.group(1), _line_of(visible, m.start()))
    for blk in _STYLE_BLOCK_RE.finditer(visible):
        base = blk.start()
        for u in _URL_RE.finditer(blk.group(1)):
            _add_css(refs, host, u.group(1),
                     _line_of(visible, base + blk.group(1).find(u.group(0))))
    return refs


def _add_css(refs: List[dict], host: Path, target: str, line: int) -> None:
    target = (target.strip().replace("&quot;", "").replace("&#34;", "")
              .replace("&apos;", "").replace("&#39;", ""))
    if not target or target.startswith("data:") or is_external(target) \
            or not is_svg_path(target):
        return
    refs.append({"mode": "css", "target": target, "line": line,
                 "attrs": {}, "host": host})


def css_refs(path: Path) -> List[dict]:
    try:
        src = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise InputLaw(f"cannot read {path}: {exc}")
    check_boundary(src, path)
    visible = blank_comments(src)
    out: List[dict] = []
    for u in _URL_RE.finditer(visible):
        _add_css(out, path, u.group(1), _line_of(visible, u.start()))
    return out


def check_boundary(text: str, path: Path) -> None:
    visible = blank_comments(text)
    for w in _WORD_RE.findall(visible.lower()):
        if w in BANNED_SFW_TOKENS:
            raise BoundaryLaw(f"banned vocabulary in {path.as_posix()}")
    if _LAN_RE.search(visible):
        raise BoundaryLaw(f"private LAN literal in {path.as_posix()}")


def _case_exact(candidate: Path) -> bool:
    """True when every path component matches the on-disk entry's case.

    Case-insensitive dev laptops (APFS/NTFS defaults) happily open
    ``Chart.SVG`` for ``chart.svg``; Linux CI and servers 404.
    """
    parts = Path(os.path.normpath(os.path.abspath(candidate))).parts
    for k in range(1, len(parts)):
        parent, name = Path(*parts[:k]), parts[k]
        try:
            listing = {e.name for e in parent.iterdir()}
        except OSError:
            return False
        if name not in listing:
            return False
    return True


def resolve(target: str, host: Path, roots: List[Path],
            asset_index: Dict[str, List[Path]]
            ) -> Tuple[Optional[Path], bool]:
    """Return (path_or_None, case_only_match)."""
    raw = target.split("#", 1)[0].split("?", 1)[0]
    cands: List[Path] = []
    if raw.startswith("/"):
        for r in roots:
            cands.append(r / raw.lstrip("/"))
        cands.append(Path(raw))
    else:
        cands.append(host.parent / raw)
        for r in roots:
            if host == r or str(host).startswith(str(r) + "/"):
                cands.append(r / raw)
    for c in cands:
        if c.is_file():
            return Path(os.path.normpath(c)), not _case_exact(c)
    low = {os.path.abspath(p).lower(): p
           for ps in asset_index.values() for p in ps}
    for c in cands:
        hit = low.get(os.path.abspath(c).lower())
        if hit is not None:
            return hit, True
    return None, False


def asset_profile(path: Path) -> dict:
    try:
        src = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise InputLaw(f"cannot read {path}: {exc}")
    check_boundary(src, path)
    prof = {"viewbox": False, "width": False, "height": False,
            "title": False, "desc": False, "role": "", "aria_hidden": False,
            "ids": set(), "decorative": False, "norm": ""}
    root = re.search(r"<svg\b((?:[^>\"']|\"[^\"]*\"|'[^']*')*)>", src, re.S | re.I)
    if root:
        at = _attrs(root.group(1))
        prof["viewbox"] = bool(at.get("viewbox"))
        prof["width"] = bool(at.get("width"))
        prof["height"] = bool(at.get("height"))
        prof["role"] = at.get("role", "")
        prof["aria_hidden"] = at.get("aria-hidden", "") == "true"
    if re.search(r"<title\b[^>]*>[^<]*[^\s<]", src, re.I):
        prof["title"] = True
    if re.search(r"<desc\b[^>]*>[^<]*[^\s<]", src, re.I):
        prof["desc"] = True
    prof["ids"] = set(re.findall(r"\bid\s*=\s*[\"']([^\"']+)[\"']", src))
    prof["ids"] |= set(re.findall(r"\bview\s*=\s*[\"']([^\"']+)[\"']", src))
    prof["decorative"] = (prof["aria_hidden"]
                          or prof["role"].strip().lower() in _DECOR_ROLES)
    body = blank_comments(src)
    body = re.sub(r"<\?xml[^>]*>", "", body, flags=re.I)
    body = re.sub(r">\s+<", "><", body)
    body = re.sub(r"\s+", " ", body).strip().casefold()
    prof["norm"] = body
    return prof


def gather_files(roots: List[Path], excludes: List[str]
                 ) -> Tuple[List[Path], List[Path], List[Path]]:
    hosts, assets, sheets = [], [], []
    for r in roots:
        if not r.exists():
            raise InputLaw(f"no such file or directory: {r.as_posix()}")
        if r.is_file():
            items = [r]
        else:
            items = sorted(p for p in r.rglob("*") if p.is_file())
        for f in items:
            rel = f.as_posix()
            if any(f.match(e) or e in rel for e in excludes):
                continue
            ext = f.suffix.lower()
            if ext in (".html", ".htm"):
                hosts.append(f)
            elif ext == ".svg":
                assets.append(f)
            elif ext == ".css":
                sheets.append(f)
    return dedupe(hosts), dedupe(assets), dedupe(sheets)


def dedupe(paths: List[Path]) -> List[Path]:
    seen, out = set(), []
    for p in paths:
        k = p.as_posix()
        if k not in seen:
            seen.add(k)
            out.append(p)
    return out


def totals(findings: List[dict]) -> dict:
    return {"errors": sum(1 for f in findings if f["severity"] == "error"),
            "advisories": sum(1 for f in findings if f["severity"]
                              == "advisory")}


def add(findings: List[dict], law: str, where: str, detail: dict) -> None:
    name, sev = LAWS[law]
    findings.append({"law": law, "law_name": name, "severity": sev,
                     "where": where, "detail": detail})


def audit(roots: List[Path], asset_dirs: List[Path], excludes: List[str]
          ) -> Tuple[List[dict], dict, List[str]]:
    hosts, assets, sheets = gather_files(roots, excludes)
    extra_assets: List[Path] = []
    for d in asset_dirs:
        if not d.exists():
            raise InputLaw(f"no such asset dir: {d.as_posix()}")
        extra_assets.extend(sorted(p for p in d.rglob("*.svg") if p.is_file()))
    assets = dedupe(assets + extra_assets)

    asset_index: Dict[str, List[Path]] = {}
    profiles: Dict[str, dict] = {}
    for a in assets:
        key = a.resolve().as_posix()
        asset_index.setdefault(a.name.lower(), []).append(a)
        profiles[key] = asset_profile(a)

    cen = {"hosts": len(hosts), "stylesheets": len(sheets),
           "assets": len(assets), "refs": 0,
           "refs_by_mode": {}, "resolved": 0, "case_only": 0,
           "fragments_checked": 0, "assets_viewbox": 0, "assets_title": 0,
           "assets_desc": 0, "assets_role_img": 0, "assets_decorative": 0,
           "orphans": 0, "dup_groups": 0}
    for prof in profiles.values():
        cen["assets_viewbox"] += int(prof["viewbox"])
        cen["assets_title"] += int(prof["title"])
        cen["assets_desc"] += int(prof["desc"])
        cen["assets_role_img"] += int(prof["role"].strip().lower() == "img")
        cen["assets_decorative"] += int(prof["decorative"])

    findings: List[dict] = []
    referenced = set()
    used_modes: Dict[str, set] = {}
    for h in hosts:
        try:
            src = h.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw(f"cannot read {h.as_posix()}: {exc}")
        check_boundary(src, h)
        for ref in collect_refs(h, src):
            cen["refs"] += 1
            mode = ref["mode"]
            cen["refs_by_mode"][mode] = cen["refs_by_mode"].get(mode, 0) + 1
            where = f"{h.as_posix()}:{ref['line']}"
            _grade_ref(findings, cen, ref, where, roots, profiles,
                       asset_index, referenced, used_modes)

    for s in sheets:
        for ref in css_refs(s):
            cen["refs"] += 1
            cen["refs_by_mode"]["css"] = cen["refs_by_mode"].get("css", 0) + 1
            where = f"{s.as_posix()}:{ref['line']}"
            _grade_ref(findings, cen, ref, where, roots, profiles,
                       asset_index, referenced, used_modes)

    for a in assets:
        key = a.resolve().as_posix()
        if key not in referenced:
            cen["orphans"] += 1
            add(findings, "V8", f"{a.as_posix()}:1",
                {"asset": a.as_posix()})
            continue
        prof = profiles[key]
        if not (used_modes.get(key, set()) & _CONTENT_MODES):
            continue
        if not prof["decorative"]:
            if not prof["viewbox"]:
                add(findings, "V11", f"{a.as_posix()}:1",
                    {"asset": a.as_posix()})
            if prof["role"].strip().lower() != "img":
                add(findings, "V12", f"{a.as_posix()}:1",
                    {"asset": a.as_posix(), "role": prof["role"]})
            if not prof["title"]:
                add(findings, "V13", f"{a.as_posix()}:1",
                    {"asset": a.as_posix()})
            if not prof["desc"]:
                add(findings, "V14", f"{a.as_posix()}:1",
                    {"asset": a.as_posix()})
    groups: Dict[str, List[str]] = {}
    for a in assets:
        key = a.resolve().as_posix()
        h = hashlib.sha1(profiles[key]["norm"].encode("utf-8")).hexdigest()
        groups.setdefault(h, []).append(a.as_posix())
    for h, members in sorted(groups.items()):
        if len(members) > 1:
            cen["dup_groups"] += 1
            add(findings, "V9", f"{members[0]}:1",
                {"hash": h[:12], "files": sorted(members)})
    return findings, cen, [a.as_posix() for a in assets]


def _grade_ref(findings, cen, ref, where, roots, profiles, asset_index,
               referenced, used_modes) -> None:
    mode = ref["mode"]
    _, frag = split_ref(ref["target"])
    hit, case_only = resolve(ref["target"], ref["host"], roots, asset_index)
    if hit is None:
        add(findings, "V1", where, {"mode": mode, "target": ref["target"]})
        if mode == "img" and "alt" not in ref["attrs"]:
            add(findings, "V4", where, {"src": ref["target"]})
        return
    if case_only:
        cen["case_only"] += 1
        add(findings, "V2", where, {"target": ref["target"],
                                    "exists_as": hit.as_posix()})
    cen["resolved"] += 1
    referenced.add(hit.resolve().as_posix())
    key = hit.resolve().as_posix()
    prof = profiles.get(key) or asset_profile(hit)
    used_modes.setdefault(key, set()).add(mode)

    if frag:
        cen["fragments_checked"] += 1
        is_param = "(" in frag or "," in frag
        if not is_param and frag not in prof["ids"]:
            add(findings, "V3", where, {"target": ref["target"],
                                        "fragment": frag,
                                        "asset": hit.as_posix()})
    if mode == "img":
        if "alt" not in ref["attrs"]:
            add(findings, "V4", where, {"src": ref["target"]})
        if frag and "(" not in frag and "," not in frag:
            add(findings, "V5", where, {"target": ref["target"]})
        if not prof["viewbox"] and not prof["width"] and not prof["height"] \
                and "width" not in ref["attrs"] \
                and "height" not in ref["attrs"]:
            add(findings, "V6", where, {"asset": hit.as_posix(),
                                        "default": "300x150"})
    if mode == "use" and prof["title"]:
        add(findings, "V7", where, {"asset": hit.as_posix(),
                                    "fragment": frag})
    if mode in DOC_MODES and prof["decorative"]:
        add(findings, "V10", where, {"mode": mode, "asset": hit.as_posix(),
                                     "role": prof["role"],
                                     "aria_hidden": prof["aria_hidden"]})


def render_markdown(doc: dict, top: int) -> str:
    lines = [f"# {doc['tool']} {doc['version']} — SVG fixture contract audit",
             ""]
    c = doc["census"]
    modes = " · ".join(f"{k}:{v}" for k, v in
                       sorted(c["refs_by_mode"].items())) or "none"
    lines.append(f"- hosts: **{c['hosts']}** · stylesheets: {c['stylesheets']} "
                 f"· assets: **{c['assets']}** · refs: **{c['refs']}** "
                 f"({modes})")
    lines.append(f"- resolved: {c['resolved']} (case-only {c['case_only']}) · "
                 f"fragments checked: {c['fragments_checked']} · orphans: "
                 f"{c['orphans']} · dup groups: {c['dup_groups']}")
    lines.append(f"- asset coverage: viewBox {c['assets_viewbox']} · title "
                 f"{c['assets_title']} · desc {c['assets_desc']} · role=img "
                 f"{c['assets_role_img']} · decorative {c['assets_decorative']}"
                 f" (of {c['assets']})")
    t = doc["totals"]
    lines.append(f"- totals: **{t['errors']} errors / {t['advisories']} "
                 "advisories**")
    lines.append("")
    counts: Dict[str, int] = {}
    for f in doc["findings"]:
        counts[f["law"]] = counts.get(f["law"], 0) + 1
    if counts:
        lines.append("|law|name|severity|count|")
        lines.append("|---|---|---|---|")
        for law in sorted(counts):
            name, sev = LAWS[law]
            lines.append(f"|{law}|{name}|{sev}|{counts[law]}|")
        lines.append("")
    rows = doc["findings"] if top < 0 else doc["findings"][:top]
    for f in rows:
        lines.append(f"- **{f['law']}** {f['severity']} `{f['where']}` — "
                     f"{f['law_name']}: "
                     f"{json.dumps(f['detail'], sort_keys=True)[:170]}")
    if t.get("truncated"):
        lines.append(f"- … truncated ({t['shown']['errors']}/"
                     f"{t['shown']['advisories']} shown of "
                     f"{t['errors']}/{t['advisories']})")
    lines.append("")
    lines.append("Sources: " + " · ".join(doc["sources"]))
    return "\n".join(lines) + "\n"


def die(msg: str, rc: int = 2) -> int:
    print(f"{TOOL}: {msg}", file=sys.stderr)
    return rc


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog=TOOL, description=SUMMARY)
    ap.add_argument("--root", action="append", default=None)
    ap.add_argument("--assets", action="append", default=[])
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--max-findings", type=int, default=-1)
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    args = ap.parse_args(argv)
    roots = [Path(r) for r in (args.root or ["site"])]

    for arg in [str(r) for r in roots] + list(args.assets) + list(
            args.exclude):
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
    if args.max_findings == 0 or args.max_findings < -1:
        return die("--max-findings must be -1 (all) or >= 1")
    if args.top < -1:
        return die("--top must be -1 (all) or >= 0")

    try:
        findings, cen, asset_list = audit(roots, [Path(a) for a in
                                                  args.assets],
                                          args.exclude)
    except InputLaw as exc:
        return die(str(exc))
    except BoundaryLaw as exc:
        return die(str(exc), 3)

    if cen["refs"] == 0 and cen["assets"] == 0:
        return die(f"vacuous run: zero .svg references and zero .svg assets "
                   f"under {', '.join(str(r) for r in roots)} — nothing to "
                   "grade; not reporting green")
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
           "inputs": sorted({f["where"].rsplit(":", 1)[0] for f in findings}),
           "assets": sorted(set(asset_list)),
           "knobs": {"max_findings": args.max_findings,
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
