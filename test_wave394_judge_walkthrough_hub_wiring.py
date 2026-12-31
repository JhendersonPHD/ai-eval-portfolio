"""W394 — judge-drift-check walkthrough wiring: hub matrix hook + zero-CDN laws.

The OSS hub (``site/oss-tools-hub.html``) renders matrix cards from the
``window.OSS_TOOLS`` array; ``tool.walk`` and ``tool.hook`` drive the
walkthrough link and the 12s player card (lines guarded by
``if (tool.walk)`` / ``if (tool.hook)``). W394 wires the
judge-drift-check entry (it carried only ``kappa``/``tiebreak``) and pins
the wiring with laws:

1. every hub JS ``walk:``/``hook:`` target resolves on disk (mp4+webp);
2. roster parity: every ``*-walkthrough.html`` on disk is exposed by some
   hub entry's ``walk`` key;
3. the judge walkthrough page is zero-CDN (no foreign ``src``/``href``),
   interactive (>=6 buttons) and ships SoftwareApplication + BreadcrumbList
   JSON-LD naming itself;
4. sitemap.xml lists the walkthrough and the hub page;
5. ``scripts/check_internal_links.py`` exits 0.
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE / "site"
HUB = SITE / "oss-tools-hub.html"
SITEMAP = SITE / "sitemap.xml"
JUDGE_WALK = SITE / "judge-drift-check-walkthrough.html"


def _hub_entries():
    """Parse the window.OSS_TOOLS array into per-entry key maps."""
    src = HUB.read_text(encoding="utf-8")
    body = src[src.index("window.OSS_TOOLS"):]
    chunks = body.split('\n {id:"')[1:]
    out = []
    for ch in chunks:
        entry = {"id": ch.split('"', 1)[0]}
        for key in ("walk", "hook", "kappa", "tiebreak", "study", "matrix"):
            m = re.search(key + r':"([^"]+)"', ch)
            if m:
                entry[key] = m.group(1)
        out.append(entry)
    return out


def test_judge_entry_carries_walk_and_hook():
    entries = {e["id"]: e for e in _hub_entries()}
    j = entries["judge-drift-check"]
    assert j.get("walk") == "judge-drift-check-walkthrough.html", j
    assert j.get("hook") == "judge-drift-check-hook-12s", j


def test_every_hub_walk_and_hook_target_resolves():
    for e in _hub_entries():
        if "walk" in e:
            assert (SITE / e["walk"]).exists(), (e["id"], e["walk"])
        if "hook" in e:
            assert (SITE / "media/hooks" / (e["hook"] + ".mp4")).exists(), e["id"]
            assert (SITE / "media/hooks" / (e["hook"] + ".webp")).exists(), e["id"]


def test_every_walkthrough_page_is_exposed_by_the_hub():
    on_disk = {p.name for p in SITE.glob("*-walkthrough.html")}
    exposed = {e["walk"] for e in _hub_entries() if "walk" in e}
    assert on_disk - exposed == set(), on_disk - exposed


def test_judge_walkthrough_is_zero_cdn_interactive_and_annotated():
    html = JUDGE_WALK.read_text(encoding="utf-8")
    refs = re.findall(r'(?:src|href)="(https?://[^"]+)"', html)
    allowed = ("https://jonathonhendersonphd.com", "https://github.com")
    foreign = [r for r in refs if not r.startswith(allowed)]
    assert foreign == [], foreign
    assert html.count("<button") >= 6, html.count("<button")
    assert '"@type": "SoftwareApplication"' in html
    assert '"@type": "BreadcrumbList"' in html
    assert ("https://jonathonhendersonphd.com/judge-drift-check-walkthrough.html"
            in html)


def test_sitemap_lists_walkthrough_and_hub():
    sm = SITEMAP.read_text(encoding="utf-8")
    for page in ("judge-drift-check-walkthrough.html", "oss-tools-hub.html"):
        assert f"<loc>https://jonathonhendersonphd.com/{page}</loc>" in sm, page


def test_internal_links_audit_is_clean():
    rc = subprocess.run(
        [sys.executable, "scripts/check_internal_links.py"],
        cwd=HERE, capture_output=True, text=True, timeout=120)
    assert rc.returncode == 0, rc.stdout + rc.stderr