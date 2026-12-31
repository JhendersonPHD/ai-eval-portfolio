"""Regression test: center .po-disc play overlay is clickable and hides while playing."""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SITE = REPO / "site"

RECORD_WEBM = """async () => {
  const c = document.createElement('canvas'); c.width = 96; c.height = 54;
  const g = c.getContext('2d');
  const rec = new MediaRecorder(c.captureStream(10), {mimeType: 'video/webm;codecs=vp8'});
  const chunks = []; rec.ondataavailable = e => chunks.push(e.data);
  rec.start();
  for (let i = 0; i < 40; i++) {
    g.fillStyle = 'rgb(' + (i * 6) + ',40,90)'; g.fillRect(0, 0, 96, 54);
    await new Promise(r => setTimeout(r, 50));
  }
  rec.stop(); await new Promise(r => rec.onstop = r);
  const v = document.querySelector('#demo-reel video');
  v.removeAttribute('preload');
  v.src = URL.createObjectURL(new Blob(chunks, {type: 'video/webm'}));
  v.load();
  await new Promise(r => v.addEventListener('loadeddata', r, {once: true}));
  return v.duration;
}"""


def test_playwright_center_play_overlay_toggles_and_hides():
    from playwright.sync_api import sync_playwright

    errors: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            args=[
                "--allow-file-access-from-files",
                "--autoplay-policy=no-user-gesture-required",
            ]
        )
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto((SITE / "index.html").as_uri(), wait_until="load")
        dur = page.evaluate(RECORD_WEBM)
        assert dur > 1.0, dur

        shell = page.locator("#demo-reel .video-shell")
        disc = shell.locator(".po-disc")
        overlay = shell.locator(".play-overlay")
        video = shell.locator("video")

        # Initial paused state: disc clickable, overlay visible.
        assert video.evaluate("v => v.paused") is True
        assert disc.evaluate("el => getComputedStyle(el).pointerEvents") == "auto"
        assert overlay.evaluate("el => getComputedStyle(el).opacity") == "1"

        # Click center play disc -> starts playback, hides overlay, disables disc pointer-events.
        disc.click()
        page.wait_for_timeout(300)
        assert video.evaluate("v => v.paused") is False
        assert shell.get_attribute("data-playing") == "true"
        assert overlay.evaluate("el => getComputedStyle(el).opacity") == "0"
        assert disc.evaluate("el => getComputedStyle(el).pointerEvents") == "none"

        # Click upper center of playing video -> pauses, restores overlay & disc clickability.
        box = video.bounding_box()
        assert box is not None
        page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] * 0.4)
        page.wait_for_timeout(300)
        assert video.evaluate("v => v.paused") is True
        assert shell.get_attribute("data-playing") is None
        assert overlay.evaluate("el => getComputedStyle(el).opacity") == "1"
        assert disc.evaluate("el => getComputedStyle(el).pointerEvents") == "auto"

        browser.close()

    assert not errors, f"console errors: {errors}"
