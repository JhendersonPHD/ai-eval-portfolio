"""W393 — codec-capable default QA engine + relative link hygiene laws.

Two defects this wave closes, each with a targeted law:

1. H.264 codec compatibility (visual_qa).  Playwright's bundled Chromium
   ships without the proprietary H.264 codec (playwright#7942), so every
   H.264 mp4 on the site used to error in the DEFAULT audit and land in
   ``media_advisories``.  W393 makes ``audit()`` resolve a codec-capable
   vendor Chromium by default (``tool.vendor_chromium()``) and records
   ``report["engine"]`` = {requested, resolved, reason}.  Laws: the
   committed results.json carries that engine record, its engine_codecs
   matrix matches the resolved engine, and a codec-capable default
   engine yields ZERO media advisories on the live site.

2. Relative link hygiene (OSS hub + case-study/walkthrough pages).
   Two walkthrough pages pointed their favicon at ``media/favicon.svg``
   while the file lives at ``site/favicon.svg`` — the only BROKEN refs
   in the whole-site link audit.  Laws: every ``<link rel="icon">`` href
   on every site page resolves in-tree, every icon resolves to the ONE
   shared favicon file (depth-relative hrefs allowed), and
   ``scripts/check_internal_links.py`` exits 0.
"""
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "visual_qa_playwright.py"
SITE = HERE / "site"
RESULTS = HERE / "runs" / "visual-qa-playwright" / "results.json"

ICON_RE = re.compile(r'<link\s+rel="icon"\s+href="([^"]+)"', re.I)


def _load_tool():
    spec = importlib.util.spec_from_file_location("w393_vqa_tool", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _icon_hrefs():
    out = {}
    for page in sorted(SITE.rglob("*.html")):
        for href in ICON_RE.findall(page.read_text()):
            out.setdefault(page, []).append(href)
    return out


def test_vendor_chromium_resolution_is_host_deterministic():
    tool = _load_tool()
    vendor = tool.vendor_chromium()
    assert vendor is None or Path(vendor).exists()
    # candidates are ordered: snap build first on this fleet
    if vendor is not None:
        assert vendor in tool.VENDOR_CHROMIUM_CANDIDATES


def test_committed_results_carry_engine_record_and_decode_h264():
    payload = json.loads(RESULTS.read_text())
    tool = _load_tool()
    vendor = tool.vendor_chromium()
    engine = payload["report"].get("engine") or {}
    assert engine.get("resolved") == vendor, engine
    assert engine.get("requested") is None, engine
    assert engine.get("reason"), engine
    codecs = payload["summary"]["engine_codecs"]
    assert codecs["avc1"] == ("probably" if vendor else "")
    adv = payload["summary"]["totals"]["media_advisories"]
    if vendor:
        # codec-capable default engine: every H.264 clip decodes
        assert adv == 0, adv
    assert payload["summary"]["clean"] is True


def test_every_icon_href_resolves_in_tree():
    hrefs = _icon_hrefs()
    assert hrefs, "no page declares a favicon"
    broken = [(str(p), h)
              for p, hs in hrefs.items() for h in hs
              if not (p.parent / h).resolve().exists()]
    assert broken == [], broken


def test_all_icon_hrefs_target_one_favicon_file():
    # depth-relative hrefs are legitimate (case-studies/ use ../favicon.svg);
    # every page's icon resolves to the shared favicon.svg (and optional favicon.ico fallback)
    assert (SITE / "favicon.svg").exists()
    got = {(p.parent / h).resolve()
           for p, hs in _icon_hrefs().items() for h in hs}
    allowed = {(SITE / "favicon.svg").resolve(), (SITE / "favicon.ico").resolve()}
    assert (SITE / "favicon.svg").resolve() in got and got <= allowed, got


def test_internal_links_audit_is_clean():
    rc = subprocess.run(
        [sys.executable, "scripts/check_internal_links.py"],
        cwd=HERE, capture_output=True, text=True, timeout=120)
    assert rc.returncode == 0, rc.stdout + rc.stderr
