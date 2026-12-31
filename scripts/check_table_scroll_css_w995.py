#!/usr/bin/env python3
"""Wave 995: every table-scroll wrapper class has an overflow-x CSS rule.

check_all_tables_scroll.py verifies a wrapper exists around each table;
this verifies the wrapper actually scrolls — the class is defined with
`overflow-x` in the page's inline <style>, a linked site/*.css, or a
linked CSS file. A wrapper with no rule (or a rule without overflow-x)
renders as a clipped table on mobile. Stdlib only. Exit 0 = clean.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WRAP_RE = re.compile(
    r'<(div|section)[^>]*class="([^"]*(?:table-scroll|scrollport|table-wrap)[^"]*)"[^>]*>',
    re.I)
LINK_RE = re.compile(r'<link[^>]*href="([^"]+\.css)"', re.I)
STYLE_RE = re.compile(r'<style[^>]*>(.*?)</style>', re.I | re.S)


def wrapper_classes(html_text: str) -> set[str]:
    out = set()
    for m in WRAP_RE.finditer(html_text):
        for c in m.group(2).split():
            if any(k in c for k in ("table-scroll", "scrollport", "table-wrap")):
                out.add(c)
    return out


def css_sources(page: Path, html_text: str) -> str:
    chunks = list(STYLE_RE.findall(html_text))
    for href in LINK_RE.findall(html_text):
        p = (page.parent / href).resolve()
        if p.is_file():
            chunks.append(p.read_text(encoding="utf-8", errors="ignore"))
    return "\n".join(chunks)


def check_page(page: Path) -> list[str]:
    html_text = page.read_text(encoding="utf-8", errors="ignore")
    css = css_sources(page, html_text)
    issues = []
    for cls in sorted(wrapper_classes(html_text)):
        rule = re.search(r"\." + re.escape(cls) + r"[^{]*\{([^}]*)\}", css)
        if not rule:
            issues.append(f"{page.name}: .{cls} has no CSS rule")
        elif "overflow-x" not in rule.group(1):
            issues.append(f"{page.name}: .{cls} rule lacks overflow-x")
    return issues


def main() -> int:
    pages = sorted(ROOT.glob("site/**/*.html"))
    all_issues = []
    for page in pages:
        all_issues.extend(check_page(page))
    if all_issues:
        print("\n".join(all_issues))
        return 1
    print(f"TABLE_SCROLL_CSS_OK {len(pages)} pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
