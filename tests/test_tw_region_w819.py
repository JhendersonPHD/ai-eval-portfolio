"""W819: every .tw scroll region is keyboard-focusable with role + label.

Extends W813 (which only caught bare <div class="tw">): 19 wrappers on
5 pages had tabindex + aria-label but no role="region", so screen
readers announced them as plain divs, not scrollable regions.
"""
import glob, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"

def test_every_tw_is_focusable_region_with_label():
    offenders = []
    for f in sorted(glob.glob(str(SITE / "*.html"))):
        t = open(f, encoding="utf-8", errors="ignore").read()
        for tag in re.findall(r'<div[^>]*class="[^"]*\btw\b[^"]*"[^>]*>', t):
            if 'tabindex="0"' not in tag or 'role="region"' not in tag or 'aria-label' not in tag:
                offenders.append((Path(f).name, tag[:120]))
    assert offenders == [], offenders

def test_tw_regions_carry_scroll_css():
    # style.css pages get rules from the stylesheet; other pages must carry
    # them locally — inline <style> or a linked lab CSS file (W828:
    # benchmark-promptdiff-telemetry-lab had only inline overflow-x on the
    # wrappers and no .tw rule anywhere).
    for f in sorted(glob.glob(str(SITE / "*.html"))):
        t = open(f, encoding="utf-8", errors="ignore").read()
        tags = re.findall(r'<div[^>]*class="[^"]*\btw\b[^"]*"[^>]*>', t)
        if not tags or 'style.css' in t:
            continue
        if re.search(r'\.tw\s*\{[^}]*overflow-x', t):
            continue
        css_files = re.findall(r'<link[^>]*href="([^"]+\.css)"', t)
        if any((Path(f).parent / href).is_file() and
               re.search(r'\.tw\s*\{[^}]*overflow-x',
                         open(Path(f).parent / href, encoding="utf-8",
                              errors="ignore").read())
               for href in css_files):
            continue
        # W218 pattern: every wrapper carries inline overflow-x:auto.
        assert all('overflow-x:auto' in tag or 'overflow-x: auto' in tag
                   for tag in tags), Path(f).name
