#!/usr/bin/env python3
"""portfolio_font_swap_cli.py — W386 (2026-12-26) @font-face font-display
POLICY auditor: does every face actually get the swap behaviour its author
declared, or does the CSS parser eat the declaration silently?

Pure-stdlib (`re`, `argparse`, `pathlib`, `json`). Offline, read-only,
deterministic (no clock, no mtime; findings sorted by (law, file, line)).
Schema: ``l3-portfolio/font-swap-policy/v1``.

WHY THIS LAYER EXISTS — ownership map (measured 2026-12-26, grep-verified):
  * tools/check_webfont_hints.py (W358) owns W2 fontface_missing_font_display
    and W3 fontface_display_non_swap. It captures the FIRST
    `font-display:\\s*([A-Za-z-]+)` match in a face body and fires only when
    that value is in {block, auto}. Two fail-open holes: (a) an INVALID value
    ("swape", "swap !important") is captured, is not in {block, auto}, and
    PASSES — but the UA drops the whole declaration and the face behaves as
    `auto` (block period → FOIT), per CSS Fonts 4 / MDN. (b) a face declaring
    `font-display: swap; font-display: block;` reports the FIRST value, while
    the cascade takes the LAST VALID declaration — the tool calls a FOITing
    face clean. It also only walks @font-face bodies of HTML documents.
  * tools/check_preload_font_budget.py owns F1 missing / F2 block-on-body /
    A2 auto across pages: same first-match regex, same two holes.
  * scripts/check_font_preload_parity.py (W203) owns the face-internal PARITY
    axis (E1 src url vs disk, E2 format()/extension, A1 unicode-range overlap,
    A2 lone-face weight/style split) over *.css + inline styles — it never
    reads font-display at all.
  * scripts/font_preload_coverage_cli.py (W266) owns per-page preload joins;
    scripts/check_third_party_origins.py owns external-URL policy.
Nobody owned: values the parser REJECTS, descriptors OUTSIDE @font-face, the
shadowing (last-valid-wins) rule, or the family-level policy split. This CLI
fires exactly those four laws and COUNTS (never re-fires) the axes W358/F1-F2
already gate.

Laws (FINDINGS; exit code 1):
  D1 invalid_value         a font-display descriptor whose value is not one of
                           the five CSS Fonts 4 keywords (auto block swap
                           fallback optional), compared on the full trimmed
                           lowercased value. The declaration is dropped; the
                           face falls back to `auto` behaviour.
  D2 misplaced_declaration font-display declared OUTSIDE any @font-face block
                           (on :root, body, …). It is a descriptor, not a
                           property: browsers ignore it, so faces silently
                           rely on the UA default.
  D3 shadowed_declaration  >= 2 font-display descriptors inside ONE face: the
                           cascade takes the LAST VALID one as effective. The
                           earlier intent is dead — the exact bug that makes
                           W358's first-match regex fail open. One finding
                           per face.
  D4 family_policy_split   faces of the SAME font-family whose EFFECTIVE
                           policy differs; a face with no font-display counts
                           as `auto`. Regular=swap + Bold=block means bold
                           runs FOIT while body text does not. One finding
                           per family. A family whose FIRST token is a multi-
                           word name ("Inter Fallback, sans-serif") splits
                           too — first-token normalization deliberately
                           surfaces this as ONE family, and the detail line
                           names every face so the author sees the mismatch.

Effective policy of a face = last VALID descriptor value; none valid (missing
or all-invalid) -> "auto".

Counted, never fired (owner in parens): face missing font-display (W358 W2 /
budget F1), effective blocking value (W358 W3 / budget F2), external src URL
(W203 F1 / check_third_party_origins).

Why masking, not grep: url(...) args, quoted strings and /* comments */ are
blanked at IDENTICAL character offsets (newlines preserved) before scanning,
so braces, semicolons and the literal words "font-display"/"fallback" inside
a `url(data:font/woff2;base64,…)` URI, a comment or an HTML caption never
produce phantom findings — @font-face bodies legitimately contain those
braces and semicolons. Faces are then located by walking to the MATCHING
close brace with depth (a `[^{}]*` regex breaks on nested blocks), declaration
ORDER is kept (D3 needs it), and for HTML only <style> blocks are scanned so
prose and JS strings about font-display are not mistaken for CSS.

Exit codes: 0 clean, 1 findings, 2 InputLaw (no inputs, unreadable file,
extension not .css/.html).

CLI:
    portfolio_font_swap_cli.py FILE_OR_DIR... [--format md|json]
        [--json-out FILE]
Directories recurse over *.css + *.html (sorted, deduped, __pycache__/.git/
node_modules pruned).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/font-swap-policy/v1"

VALID_DISPLAY = ("auto", "block", "swap", "fallback", "optional")
BLOCKING = ("auto", "block")                 # FOIT / block-period policies
FALLBACKISH = ("swap", "fallback", "optional")

_FD_RE = re.compile(r"font-display[ \t]*:[ \t\r\n]*([^;{}]*)", re.I)
_FACE_RE = re.compile(r"@font-face[ \t\r\n]*\{", re.I)
_FF_RE = re.compile(r"font-family[ \t]*:[ \t\r\n]*([^;{}]*)", re.I)
_STYLE_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.I | re.S)
_EXT_SRC_RE = re.compile(r"url\([ \t]*['\"]?[ \t]*(?:https?:|//)", re.I)

_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
_URL_RE = re.compile(r"url[ \t]*\([ \t]*(?:'[^']*'|\"[^\"]*\"|[^)]*)\)", re.I | re.S)
_STR_RE = re.compile(r"'[^'\n]*'|\"[^\"\n]*\"")

LAW_NAMES = {
    "D1": "invalid_value",
    "D2": "misplaced_declaration",
    "D3": "shadowed_declaration",
    "D4": "family_policy_split",
}

SKIP_DIRS = {"__pycache__", ".git", "node_modules"}


class InputLaw(Exception):
    pass


def blank(seg: str, rx: re.Pattern) -> str:
    """Replace every match body with spaces, keeping newlines/length."""
    out = list(seg)
    for m in rx.finditer(seg):
        for i in range(m.start(), m.end()):
            if out[i] != "\n":
                out[i] = " "
    return "".join(out)


def mask_css(text: str) -> str:
    """Blank comments, url() args and quoted strings at fixed offsets.
    Order matters: comments first (they can hold url()/quotes), then url()."""
    seg = blank(text, _COMMENT_RE)
    seg = blank(seg, _URL_RE)
    seg = blank(seg, _STR_RE)
    return seg


def mask_kept_strings(text: str) -> str:
    """Comments blanked at fixed offsets; quoted strings AND url() args
    SURVIVE. mask_css erases both, which would hide `font-family:"Inter"`
    (D4 needs the name) and `src:url(https://…)` (external-src census needs
    the scheme). Only comment bodies are noise for these two lookups."""
    return blank(text, _COMMENT_RE)



def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def regions(masked: str, is_html: bool):
    """Scan windows: whole stylesheet for .css, <style> bodies for .html.
    Returned spans are absolute offsets into the original text."""
    if not is_html:
        return [(0, len(masked))]
    out = []
    for m in _STYLE_RE.finditer(masked):
        out.append((m.start(1), m.end(1)))
    return out


def face_blocks(masked: str, regs):
    """(open_brace_pos, body_start, body_end) for each @font-face in scope."""
    out = []
    for a, b in regs:
        for m in _FACE_RE.finditer(masked, a, b):
            depth = 0
            j = m.end() - 1
            n = len(masked)
            while j < n:
                c = masked[j]
                if c == "{":
                    depth += 1
                elif c == "}":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            out.append((m.start(), m.end(), min(j, b)))
    return out


def scan_text(text: str, is_html: bool):
    """-> (faces, misplaced, counts). faces carry ordered descriptors and the
    effective policy; all positions are offsets into `text`."""
    masked = mask_css(text)
    # second mask keeps quoted strings: font-family values live inside quotes,
    # so mask_css would erase them; url() args stay blanked in both.
    kept = mask_kept_strings(text)
    regs = regions(masked, is_html)
    faces = face_blocks(masked, regs)
    counts = dict(faces=len(faces), descriptors=0, invalid=0,
                  missing_display=0, blocking=0, fallbackish=0,
                  shadowed=0, misplaced=0, external_src=0)
    # every in-scope descriptor occurrence, attributed to its face index
    in_face = {}
    misplaced = []
    for m in _FD_RE.finditer(masked):
        pos = m.start()
        if not any(a <= pos < b for a, b in regs):
            continue                       # outside scanned windows
        counts["descriptors"] += 1
        owner = None
        for k, (_, a, b) in enumerate(faces):
            if a <= pos < b:
                owner = k
                break
        raw = m.group(1).strip()
        if owner is None:
            misplaced.append((raw, pos))
        else:
            in_face.setdefault(owner, []).append((raw, pos))
    counts["misplaced"] = len(misplaced)
    out_faces = []
    for k, (brace, a, b) in enumerate(faces):
        descs = in_face.get(k, [])
        valid = []
        for (raw, pos) in descs:
            v = raw.strip().lower()
            if v in VALID_DISPLAY:
                valid.append(v)
            else:
                counts["invalid"] += 1
        eff = valid[-1] if valid else "auto"      # last valid wins
        if eff in BLOCKING:
            counts["blocking"] += 1
        else:
            counts["fallbackish"] += 1
        if not descs:
            counts["missing_display"] += 1
        if len(descs) >= 2:
            counts["shadowed"] += 1
        fm = _FF_RE.search(kept, a, b)
        fam = None
        if fm:
            # unquote first, THEN take the first family token and lowercase:
            # 'Inter', "INTER Fallback", Inter Fallback, sans-serif all map
            # to a comparable key ("inter" / "inter fallback").
            first = fm.group(1).strip().split(",")[0].strip()
            quoted = re.match(r"""^(['"])(.*?)\1$""", first)
            if quoted:
                first = quoted.group(2)
            fam = " ".join(first.split()).lower() or None
        if _EXT_SRC_RE.search(kept, a, b):
            counts["external_src"] += 1
        out_faces.append({"brace": brace, "body": (a, b), "descs": descs,
                          "valid": valid, "eff": eff, "family": fam})
    return out_faces, misplaced, counts


def audit_files(files):
    findings = []
    fam_map = {}
    cen = {"files_scanned": 0, "css_files": 0, "html_files": 0,
           "faces_total": 0, "descriptors_total": 0, "descriptors_invalid": 0,
           "faces_missing_display": 0, "faces_effective_blocking": 0,
           "faces_effective_fallbackish": 0, "faces_shadowed": 0,
           "decls_misplaced": 0, "families_total": 0, "families_split": 0,
           "faces_no_family": 0, "external_src_faces": 0}

    def add(law, key, line, detail):
        findings.append({"law": law, "name": LAW_NAMES[law], "key": key,
                         "line": line, "detail": detail})

    for f in files:
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            raise InputLaw(f"unreadable {f}: {e}")
        is_html = f.suffix == ".html"
        rel = str(f)
        cen["files_scanned"] += 1
        cen["html_files" if is_html else "css_files"] += 1
        faces, misplaced, counts = scan_text(text, is_html)
        cen["faces_total"] += counts["faces"]
        cen["descriptors_total"] += counts["descriptors"]
        cen["descriptors_invalid"] += counts["invalid"]
        cen["faces_missing_display"] += counts["missing_display"]
        cen["faces_effective_blocking"] += counts["blocking"]
        cen["faces_effective_fallbackish"] += counts["fallbackish"]
        cen["faces_shadowed"] += counts["shadowed"]
        cen["decls_misplaced"] += counts["misplaced"]
        cen["external_src_faces"] += counts["external_src"]
        for fc in faces:
            line = line_of(text, fc["brace"])
            if len(fc["descs"]) >= 2:
                vals = ", ".join(repr(d[0]) for d in fc["descs"])
                add("D3", rel, line,
                    f"@font-face declares font-display x{len(fc['descs'])} "
                    f"({vals}); the cascade keeps the LAST VALID one "
                    f"(effective {fc['eff']!r}) — earlier intent is dead")
            for (raw, pos) in fc["descs"]:
                if raw.strip().lower() not in VALID_DISPLAY:
                    add("D1", rel, line_of(text, pos),
                        f"font-display: {raw!r} is not one of "
                        f"{'|'.join(VALID_DISPLAY)} — the UA drops the whole "
                        f"declaration, so the face behaves 'auto' (FOIT)")
            if fc["family"] is None:
                cen["faces_no_family"] += 1
            else:
                fam_map.setdefault(fc["family"], []).append(
                    (rel, line, fc["eff"]))
        for (raw, pos) in misplaced:
            add("D2", rel, line_of(text, pos),
                f"font-display: {raw!r} declared OUTSIDE @font-face — it is a "
                f"descriptor, not a property; browsers ignore it")
    cen["families_total"] = len(fam_map)
    for fam in sorted(fam_map):
        members = fam_map[fam]
        effs = sorted({e for (_, _, e) in members})
        if len(effs) > 1:
            cen["families_split"] += 1
            parts = ", ".join(f"{Path(k).name}:{l}={e}"
                              for (k, l, e) in members)
            add("D4", fam, 0,
                f"family {fam!r}: {len(members)} face(s) with mixed effective "
                f"policies {effs} ({parts}); a face without font-display "
                f"counts as auto")
    findings.sort(key=lambda x: (x["law"], x["key"], x["line"]))
    by_law = {law: 0 for law in LAW_NAMES}
    for x in findings:
        by_law[x["law"]] += 1
    return {"schema": SCHEMA, "findings": findings,
            "finding_count": len(findings), "by_law": by_law,
            "census": cen, "rc": 1 if findings else 0}


def collect_files(inputs):
    files, seen = [], set()
    for s in inputs:
        p = Path(s)
        if p.is_dir():
            cands = sorted(p.rglob("*.css")) + sorted(p.rglob("*.html"))
            for c in cands:
                if any(part in SKIP_DIRS for part in c.parts):
                    continue
                if c.is_file() and c.resolve() not in seen:
                    seen.add(c.resolve())
                    files.append(c)
        elif p.is_file():
            if p.suffix not in (".css", ".html"):
                raise InputLaw(f"unsupported extension: {p} (need .css/.html)")
            if p.resolve() not in seen:
                seen.add(p.resolve())
                files.append(p)
        else:
            raise InputLaw(f"unreadable input: {p}")
    if not files:
        raise InputLaw("no .css/.html inputs found")
    return files


def render_md(payload):
    c = payload["census"]
    out = ["# font-display policy audit (W386)", ""]
    out.append(f"- files scanned: {c['files_scanned']} ({c['css_files']} css / "
               f"{c['html_files']} html)")
    out.append(f"- faces: {c['faces_total']} — missing font-display "
               f"{c['faces_missing_display']} (W358 W2 / F1, counted), "
               f"shadowed {c['faces_shadowed']}, blocking-effective "
               f"{c['faces_effective_blocking']} (W358 W3 / F2, counted), "
               f"fallback-visible {c['faces_effective_fallbackish']}")
    out.append(f"- descriptors: {c['descriptors_total']} total, "
               f"{c['descriptors_invalid']} invalid, "
               f"{c['decls_misplaced']} outside any @font-face")
    out.append(f"- families: {c['families_total']} ({c['families_split']} split); "
               f"faces without font-family: {c['faces_no_family']} (excluded "
               f"from D4); external src faces: {c['external_src_faces']} (W203 "
               f"F1, counted)")
    out.append(f"- findings: **{payload['finding_count']}** "
               f"(`by_law` {payload['by_law']})")
    if payload["findings"]:
        out += ["", "| law | location | detail |", "|---|---|---|"]
        for f in payload["findings"]:
            loc = f["key"] if f["line"] == 0 else f"{f['key']}:{f['line']}"
            out.append(f"| `{f['law']}` {f['name']} | `{loc}` | {f['detail']} |")
    out.append("")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="portfolio_font_swap_cli.py")
    ap.add_argument("inputs", nargs="*")
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)
    if not args.inputs:
        print("error: no input files/dirs", file=sys.stderr)
        return 2
    try:
        files = collect_files(args.inputs)
        payload = audit_files(files)
    except InputLaw as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    blob = (json.dumps(payload, sort_keys=True, indent=1)
            if args.format == "json" else render_md(payload))
    if args.json_out:
        Path(args.json_out).write_text(blob + "\n", encoding="utf-8")
    print(blob)
    return payload["rc"]


if __name__ == "__main__":
    sys.exit(main())
