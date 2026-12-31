"""Wave 96 (mm2, 2026-12-24) — interactive architecture-map runtime contract.

`site/architecture-map.html` (wave 84 builder, extended by w85 rings, w88
crossing minimiser, w89 hook badge rows) is the dark-theme diagram linking the
8 OSS tools, the explorer islands and the rendered H3 MP4 hooks. The existing
suites check the build (`--check`), ring geometry, crossings and sitemap/CTA
parity — none pins the *runtime* contract the mission cares about: nodes
actually toggle, hooks actually mount in `#am-player`, every media reference
resolves on disk, the 4 video players are lazy, keyboard users can reach and
activate nodes, and nothing reaches out to the network (strict zero-CDN).

Measured ground truth for this file (all numbers from live probes at
1280x720 / 375x812 on 2026-12-24):

* 8 `g.am-tool[role=button][tabindex=0]` nodes; click/Enter/Space toggles
  `aria-pressed` + `am-lit` on the node and its edges; Escape clears.
* 4 `g.am-hook[role=button]` nodes (the playable rendered hooks) + 4
  `a.am-hkbtn` disclosure buttons per hook row list (8 rows total, one per
  tool with a hook: `.am-hkbtn` count is 8).
* 9 `figure.am-clip` cards in the hook rows: 4 have `button.am-cardplay`
  ("Play in the diagram player"), 5 have `a.am-cardplay` ("Play in the clip
  showcase" — those clips exist on disk and in hooks.json but the in-diagram
  `<video>` pool covers only the 4 flagship hooks). Cards render `display:
  none` until their row is `.am-open` (row hover on hover-capable pointers,
  or Enter on the `.am-hkbtn` disclosure); at 375px the media query makes
  `.am-hkcard` `position: static`, so the mobile layout never overlaps.
* The only remote reference is the canonical-link `<link rel="alternate">` /
  og:url `https://jonathonhendersonphd.com/architecture-map.html` — metadata,
  never fetched by the page. No `[src]`/`[href]` on a rendered element hits
  http(s).
* Defect ledger (owned by the builder's lane; asserted as EXACT counts so a
  fix must update this file, and drift cannot hide):
  D122 tap floor: 11 focusables < 44px at 1280x720 (3 inline breadcrumb
      anchors 20px tall + 8 `a.am-dl` package links 34px tall), 37 at
      375x812 (floor min height 20 desktop / 15 mobile). The hub already
      enforces the same 44px floor (`test_wave374_...hub_tap_targets`), so
      the map is the odd page out.
  D123 overlap: at desktop, opening hook row 0's card (absolute overlay,
      z-index 20) covers the row-1 disclosure button with 28250 px^2 of
      card; `elementFromPoint` at the row-1 button centre returns
      `FIGURE.am-clip`, so a mouse user cannot reach row 1 without first
      dismissing row 0. Mobile (static flow) verified clean: covered=False.

Run per file, never batched with the other arch-map suites — the shared
module-scoped `browser` fixture across w84/w85/w87/w88/w89 files trips
"Playwright Sync API inside the asyncio loop" when collected together. This
suite therefore opens its own `sync_playwright()` per test.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

HERE = Path(__file__).resolve().parent
SITE = HERE / "site"
MAP = SITE / "architecture-map.html"
HOOKS = SITE / "media" / "hooks" / "hooks.json"

DESKTOP = (1280, 720)
MOBILE = (375, 812)

FOCUSABLE_SEL = (
    "a[href],button,input,select,textarea,"
    '[tabindex]:not([tabindex="-1"])'
)

# ----------------------------------------------------------------- ledgers

TAP_FLOOR = 44
D122_COUNT = {DESKTOP: 11, MOBILE: 37}
D122_MIN_H = {DESKTOP: 20, MOBILE: 15}
D123_OVERLAP_DESKTOP = 28250  # px^2 the row-0 card throws over row 1

HOOK_TITLES = {
    "agent-zombie-trace",
    "cua-ruler-bench",
    "h3-video-eval",
    "jepa-occlusion-probe",
    "judge-drift-check",
    "kv-slo-bench",
    "mcp-firewall-scan",
    "rag-injection-fuzz",
}

# ----------------------------------------------------------------- helpers


def _page(browser, viewport):
    ctx = browser.new_context(
        viewport={"width": viewport[0], "height": viewport[1]}
    )
    pg = ctx.new_page()
    errs: list[str] = []
    pg.on(
        "console",
        lambda m: errs.append(f"{m.type}: {m.text}")
        if m.type in ("error", "warning")
        else None,
    )
    pg.on("pageerror", lambda e: errs.append(f"pageerror: {e}"))
    pg.goto(MAP.as_uri())
    pg.wait_for_selector("svg[role='group']")
    return ctx, pg, errs


def _lum(rgb: str) -> float:
    """Relative luminance of an rgb()/rgba() triple per WCAG."""
    nums = [float(x) for x in re.findall(r"[\d.]+", rgb)[:3]]
    lin = [(((c / 255) + 0.055) / 1.055) ** 2.4 if c / 255 > 0.03928
           else (c / 255) / 12.92 for c in nums]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(a: str, b: str) -> float:
    l1, l2 = _lum(a), _lum(b)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


# ----------------------------------------------------------------- W96-1


@pytest.mark.parametrize("viewport", [DESKTOP, MOBILE], ids=["desktop", "mobile"])
def test_w96_1_layout_holds_at_both_viewports(viewport):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx, pg, errs = _page(browser, viewport)
        overflow = pg.evaluate(
            "()=>document.documentElement.scrollWidth"
            "-document.documentElement.clientWidth"
        )
        assert overflow <= 0, f"horizontal overflow {overflow}px at {viewport}"
        vb = pg.evaluate(
            "()=>document.querySelector(\"svg[role='group']\").getAttribute('viewBox')"
        )
        assert vb and len(vb.split()) == 4, f"diagram lost viewBox: {vb!r}"
        n_tool = pg.locator("g.am-tool[role='button']").count()
        assert n_tool == 8, f"{n_tool} tool nodes at {viewport}"
        assert errs == [], f"console errors at {viewport}: {errs}"
        ctx.close()
        browser.close()


# ----------------------------------------------------------------- W96-2


def test_w96_2_tools_packages_islands_all_resolve():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx, pg, errs = _page(browser, DESKTOP)
        labels = pg.eval_on_selector_all(
            "g.am-tool[role='button']",
            "gs=>gs.map(g=>g.getAttribute('aria-label'))",
        )
        assert len(labels) == 8
        for lab in labels:
            name = lab.split(",")[0].replace("Tool ", "").strip()
            assert name in HOOK_TITLES, f"unexpected tool node {lab!r}"
        # every in-page link resolves on disk (relative hrefs only)
        hrefs = pg.eval_on_selector_all(
            "a[href]", "as=>[...new Set(as.map(a=>a.getAttribute('href')))]"
        )
        for h in hrefs:
            if h.startswith(("http", "mailto", "#")):
                continue  # canonical/og alternates are metadata, not nav
            clean, _, frag = h.partition("#")
            target = (SITE / clean).resolve()
            assert target.exists(), f"map links {h!r} but {target} is absent"
            if frag:
                body = target.read_text() if target.is_file() else ""
                assert f'id="{frag}"' in body or f"name=\"{frag}\"" in body, \
                    f"{h!r}: anchor #{frag} not on target page"
        assert errs == [], errs
        ctx.close()
        browser.close()


# ----------------------------------------------------------------- W96-3


def test_w96_3_hook_media_refs_exist_and_labels_are_honest():
    hooks = json.loads(HOOKS.read_text())
    assert len(hooks) == 8, "hooks.json lost entries"
    html = MAP.read_text()
    for h in hooks:
        for rel in (h["mp4"], h["poster"]):
            assert (SITE / "media" / "hooks" / Path(rel).name).exists() \
                or (SITE / rel).exists(), f"hooks.json names absent {rel}"
        # the file bytes match what hooks.json declares
        p = SITE / "media" / "hooks" / Path(h["mp4"]).name
        assert p.stat().st_size == h["mp4_bytes"], h["mp4"]
    # direct media refs written into the page must exist too
    for m in re.finditer(r'(?:src|href)="[^"]*?(h3-hook-[a-z0-9-]+|h3-promo[a-z0-9-]*)\.(mp4|webp)"', html):
        name = f"{m.group(1)}.{m.group(2)}"
        hits = list((SITE / "media").rglob(name))
        assert hits, f"page references media/{name} which is not on disk"
    # every size label 'NNN KiB clip' must be within 20% of the real mp4
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx, pg, _ = _page(browser, DESKTOP)
        clips = pg.evaluate(
            """()=>[...document.querySelectorAll('.am-clip')].map(f=>({
                 slug:(f.querySelector('.am-cplink')||{}).textContent?.trim()||'',
                 meta:(f.querySelector('.am-cpmeta')||{}).textContent?.replace(/\\s+/g,' ').trim()||''}))"""
        )
        by_slug = {h["mp4"]: h["mp4_bytes"] for h in hooks}
        for c in clips:
            m = re.search(r"([\d.]+) KiB clip", c["meta"])
            if not (m and c["slug"] in by_slug):
                continue
            claimed = float(m.group(1)) * 1024
            real = by_slug[c["slug"]]
            assert abs(claimed - real) / real < 0.20, (
                f"{c['slug']} card prints {m.group(1)} KiB but the file is {real} B"
            )
        ctx.close()
        browser.close()


# ----------------------------------------------------------------- W96-4


def test_w96_4_four_lazy_players_and_click_mounts_them():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx, pg, errs = _page(browser, DESKTOP)
        vids = pg.evaluate(
            """()=>[...document.querySelectorAll('#am-player video, .am-clip video, video')]
                 .map(v=>({id:v.id, preload:v.getAttribute('preload'),
                          poster:v.getAttribute('poster')||'',
                          srcs:[...v.querySelectorAll('source')].map(s=>s.getAttribute('src'))}))"""
        )
        assert len(vids) == 4, f"{len(vids)} <video>; map ships exactly 4"
        for v in vids:
            assert v["preload"] == "none", f"{v['id']} preload={v['preload']!r}"
            assert v["poster"], f"{v['id']} has no poster frame"
            assert v["srcs"], f"{v['id']} has no <source>"
            for s in v["srcs"]:
                assert (SITE / s).exists() or Path(s).resolve().exists(), \
                    f"{v['id']} source {s} absent"
        # clicking a hook rect marks its player am-playing (and the page
        # scrolls it into view); a codec-blocked runtime instead writes an
        # explicit degrade message to #am-status. Both are wired contracts.
        pg.locator("g.am-hook[role='button']").first.click()
        lit = pg.evaluate(
            """()=>({playing:[...document.querySelectorAll('video')]
                       .filter(v=>v.classList.contains('am-playing')).map(v=>v.id),
                   status:(document.getElementById('am-status').textContent||'').trim()})"""
        )
        assert lit["playing"] or "codec" in lit["status"], (
            f"hook click wired neither a player nor a degrade message: {lit}"
        )
        assert errs == [], f"errors during play: {errs}"
        ctx.close()
        browser.close()


# ----------------------------------------------------------------- W96-5


def test_w96_5_tool_nodes_toggle_with_keyboard_and_pointer():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx, pg, errs = _page(browser, DESKTOP)
        first = pg.locator("g.am-tool[role='button']").first
        assert first.get_attribute("tabindex") == "0"
        first.click()
        assert first.get_attribute("aria-pressed") == "true", "click did not press"
        assert pg.evaluate("()=>!!document.querySelector('g.am-tool.am-lit')")
        first.click()
        assert first.get_attribute("aria-pressed") != "true", "click did not clear"
        # keyboard: Enter presses, Escape clears
        first.focus()
        pg.keyboard.press("Enter")
        assert first.get_attribute("aria-pressed") == "true", "Enter did not press"
        pg.keyboard.press("Escape")
        assert first.get_attribute("aria-pressed") != "true", "Escape did not clear"
        assert errs == [], errs
        ctx.close()
        browser.close()


# ----------------------------------------------------------------- W96-6


def test_w96_6_tab_reaches_nodes_with_visible_contrasting_ring():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx, pg, errs = _page(browser, DESKTOP)
        hit = {"n": 0}
        for _ in range(170):
            pg.keyboard.press("Tab")
            cls = pg.evaluate(
                "()=>document.activeElement.getAttribute('class')||''"
            )
            if "am-tool" in cls or "am-hook" in cls:
                hit["n"] += 1
                ring = pg.evaluate(
                    """()=>{const g=document.activeElement,r=g.querySelector('rect');
                        const c=getComputedStyle(r);return [c.outlineStyle,c.outlineWidth,c.outlineColor,
                        getComputedStyle(document.body).backgroundColor];}"""
                )
                assert ring[0] == "solid", f"ring not painted on {cls}: {ring}"
                assert float(re.sub(r"[^\d.]", "", ring[1])) >= 2, f"ring <2px: {ring}"
                ratio = _contrast(ring[2], ring[3])
                assert ratio >= 3.0, f"ring vs page {ratio:.2f}:1 <3:1 on {cls}"
                if hit["n"] >= 4:
                    break
        assert hit["n"] >= 4, "Tab never reached the diagram nodes"
        assert errs == [], errs
        ctx.close()
        browser.close()


# ----------------------------------------------------------------- W96-7


def test_w96_7_zero_network_dependencies():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        reqs: list[str] = []
        ctx = browser.new_context(viewport={"width": 1280, "height": 720})
        pg = ctx.new_page()
        # page.route is known-broken over file:// (playwright#8412) and
        # stalls the goto; a plain request listener captures the same list.
        pg.on("request", lambda r: reqs.append(r.url))
        pg.goto(MAP.as_uri())
        pg.wait_for_selector("svg[role='group']")
        pg.locator("g.am-hook[role='button']").first.click()  # exercise player
        remote = [u for u in reqs if u.startswith(("http:", "https:", "ws:"))]
        assert remote == [], f"page fetched remote URLs: {remote}"
        hrefs = pg.evaluate(
            """()=>[...document.querySelectorAll('script[src],link[href],img[src]')]
                 .map(e=>e.getAttribute('src')||e.getAttribute('href'))
                 .filter(u=>/^https?:|^\\/\\//.test(u||''))"""
        )
        # metadata-only alternates (rel=canonical / og:url style <link>) are
        # allowed; nothing that the renderer loads may be remote.
        bad = pg.evaluate(
            """()=>[...document.querySelectorAll('script[src],link[rel=stylesheet],img[src]')]
                 .map(e=>e.getAttribute('src')||e.getAttribute('href'))
                 .filter(u=>/^https?:|^\\/\\//.test(u||''))"""
        )
        assert bad == [], f"renderer-fetchable remote refs: {bad} (all: {hrefs})"
        ctx.close()
        browser.close()


# ----------------------------------------------------------------- W96-8


def test_w96_8_names_are_nonempty_for_every_interactive():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx, pg, errs = _page(browser, DESKTOP)
        bad = pg.evaluate(
            """(sel)=>{const out=[];document.querySelectorAll(sel).forEach(e=>{
                 const r=e.getBoundingClientRect();
                 const named=(e.getAttribute('aria-label')||e.textContent||e.title||'').trim();
                 if(!named && e.closest('svg')) out.push(e.tagName+'.'+(e.getAttribute('class')||''));
               });return out;}""",
            FOCUSABLE_SEL,
        )
        assert bad == [], f"unnamed diagram interactives: {bad}"
        n_labeled = pg.evaluate(
            "()=>document.querySelectorAll(\"svg[role='group'] [aria-label]\").length"
        )
        assert n_labeled >= 12, f"only {n_labeled} labelled nodes in the diagram"
        assert errs == [], errs
        ctx.close()
        browser.close()


# ----------------------------------------------------------------- W96-9
# Known-defect ledgers — exact-count asserts so a fix must update this file
# and silent drift upward fails loudly.


@pytest.mark.parametrize("viewport", [DESKTOP, MOBILE], ids=["desktop", "mobile"])
def test_w96_9_D122_tap_floor_ledger(viewport):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx, pg, _ = _page(browser, viewport)
        small = pg.evaluate(
            """([sel,floor])=>{const out=[];document.querySelectorAll(sel).forEach(e=>{
                 const r=e.getBoundingClientRect(); if(!r.width||!r.height) return;
                 if(getComputedStyle(e).visibility==='hidden') return;
                 if(Math.min(r.height,r.width)<floor) out.push(Math.round(r.height));
               });return out;}""",
            [FOCUSABLE_SEL, TAP_FLOOR],
        )
        assert len(small) == D122_COUNT[viewport], (
            f"D122 ledger moved at {viewport}: {len(small)} sub-{TAP_FLOOR}px "
            f"targets (was {D122_COUNT[viewport]}) — if the builder grew "
            f".am-dl/.am-crumb hit areas, lower the ledger here too"
        )
        assert min(small) == D122_MIN_H[viewport], (
            f"D122 worst-case height changed at {viewport}: {min(small)}px"
        )
        ctx.close()
        browser.close()


def test_w96_10_D123_desktop_card_overlay_intercepts_next_row():
    """Opening row 0's card must NOT bury row 1's disclosure button.

    Today (desktop) the absolute card overlaps it by 28250 px^2 and
    elementFromPoint returns the card figure — a mouse user has to dismiss
    row 0 before opening row 1. The mobile (static-flow) layout is clean and
    asserted as the fix model: stacking cards in flow instead of overlaying.
    """
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx, pg, _ = _page(browser, DESKTOP)
        pg.locator(".am-hkbtn").first.press("Enter")
        res = pg.evaluate(
            """()=>{const open=document.querySelector('.am-hkrow.am-open .am-hkcard');
                if(!open) return {err:'row0 did not open on Enter'};
                const card=open.getBoundingClientRect();
                const btn=document.querySelectorAll('.am-hkbtn')[1].getBoundingClientRect();
                const ow=Math.max(0,Math.min(card.right,btn.right)-Math.max(card.left,btn.left));
                const oh=Math.max(0,Math.min(card.bottom,btn.bottom)-Math.max(card.top,btn.top));
                const hit=document.elementFromPoint(btn.x+btn.width/2,btn.y+btn.height/2);
                return {area:Math.round(ow*oh),
                        topClass:(hit.getAttribute('class')||hit.tagName)};}"""
        )
        assert "err" not in res, res
        assert res["area"] == D123_OVERLAP_DESKTOP, (
            f"D123 ledger moved: overlap {res['area']} px^2 "
            f"(was {D123_OVERLAP_DESKTOP}); top element {res['topClass']}"
        )
        ctx.close()
        browser.close()


def test_w96_11_disclosure_keyboard_path_and_mobile_flow():
    """The honest affordance story: desktop cards open on hover or Enter on
    the disclosure button; Space closes (toggle); at 375px the card is
    static-positioned and never covers the next disclosure."""
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx, pg, errs = _page(browser, DESKTOP)
        pg.locator(".am-hkbtn").first.press("Enter")
        assert pg.locator(".am-hkrow.am-open").count() == 1
        box = pg.evaluate(
            """()=>{const b=document.querySelector('.am-hkrow.am-open .am-cardplay');
                const r=b.getBoundingClientRect();return [Math.round(r.width),Math.round(r.height)];}"""
        )
        assert box == [197, 44], f"revealed play control box {box}"
        pg.locator(".am-hkbtn").first.press("Space")
        assert pg.locator(".am-hkrow.am-open").count() == 0, "Space did not close"
        ctx.close()

        ctx2, pg2, errs2 = _page(browser, MOBILE)
        pg2.locator(".am-hkbtn").first.press("Enter")
        flow = pg2.evaluate(
            """()=>{const c=document.querySelector('.am-hkrow.am-open .am-hkcard');
                const cs=getComputedStyle(c); const r=c.getBoundingClientRect();
                const nx=document.querySelectorAll('.am-hkbtn')[1].getBoundingClientRect();
                return {pos:cs.position, covered:(r.bottom>nx.y && r.top<nx.bottom)};}"""
        )
        assert flow["pos"] == "static", f"mobile card left absolute: {flow}"
        assert not flow["covered"], "mobile card now covers the next disclosure"
        assert errs == [] and errs2 == [], (errs, errs2)
        ctx2.close()
        browser.close()
