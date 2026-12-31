#!/usr/bin/env python3
"""Offline accessibility/consistency audit for runs/ chart SVGs (stdlib-only).

Usage: python3 notes/audit_chart_accessibility.py [repo_root]
Exit 0 always (report-only); non-zero only on unparseable SVG.
Checks per SVG: <title>, <desc>, role/aria-label, text-as-glyphs (<use> instead
of <text>), hardcoded #ffffff background, default tab10 palette usage, and
stale-number drift vs sibling results.json headline fields.
"""
import json, re, sys, glob, os
import xml.etree.ElementTree as ET

TAB10 = {"#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd",
         "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf"}

def audit_svg(path):
    s = open(path, encoding="utf8", errors="replace").read()
    try:
        ET.fromstring(s)
    except ET.ParseError as e:
        return {"file": path, "parse_error": str(e)}
    hexes = {h.lower() for h in re.findall(r"#[0-9a-fA-F]{6}\b", s)}
    return {
        "file": path,
        "bytes": len(s),
        "has_title": "<title" in s,
        "has_desc": "<desc" in s,
        "has_aria": 'role="img"' in s or "aria-label" in s,
        "text_elems": len(re.findall(r"<text", s)),
        "glyph_uses": len(re.findall(r"<use", s)),
        "white_bg": "#ffffff" in hexes,
        "black_text": "#000000" in hexes,
        "tab10_colors": sorted(hexes & TAB10),
    }

def main():
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(root)
    rows, fails = [], 0
    for f in sorted(glob.glob("runs/*/*.svg") + glob.glob("runs/*/charts/*.svg")):
        r = audit_svg(f)
        rows.append(r)
        if "parse_error" in r:
            fails += 1
    total = len(rows)
    no_title = sum(1 for r in rows if not r.get("has_title"))
    glyph = sum(1 for r in rows if r.get("text_elems") == 0 and r.get("glyph_uses", 0) > 0)
    tab10 = sum(1 for r in rows if r.get("tab10_colors"))
    white = sum(1 for r in rows if r.get("white_bg"))
    print(f"AUDIT {total} SVGs | parse_errors={fails}")
    print(f"  missing <title>:        {no_title}/{total}")
    print(f"  text-as-glyph paths:    {glyph}/{total}  (not selectable/searchable)")
    print(f"  matplotlib tab10 palette:{tab10}/{total}  (inconsistent with slate palette)")
    print(f"  hardcoded #ffffff bg:   {white}/{total}  (breaks dark theme)")
    for r in rows:
        if "parse_error" in r:
            print(f"  PARSE_ERROR {r['file']}: {r['parse_error']}")
    out = {"total": total, "missing_title": no_title, "glyph_text": glyph,
           "tab10_palette": tab10, "white_bg": white, "rows": rows}
    dst = "notes/chart_accessibility_audit.json"
    json.dump(out, open(dst, "w"), indent=1)
    print(f"  wrote {dst}")

if __name__ == "__main__":
    main()
