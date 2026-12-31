/* W1564 (mm2 wave 455) — keyboard scroll for `.tw` table wrappers.
   A focused scroll region does NOT arrow-scroll natively everywhere: the
   repo's own live pins (w575) rely on page JS, and headless Chromium moves
   nothing on ArrowRight/Home/End for a tabindex'd `.tw` (measured 2026-12-31:
   scrollWidth 526, scrollLeft stays 0). Same gap hits Safari on touch-Mac
   and non-Chromium engines; WCAG 2.1.1 / axe scrollable-region-focusable
   makes the region focusable, this file makes it actually scroll.

   Scope discipline: only fires when the FOCUSED element itself is an
   overflowing `.tw` region. Video shells keep their own keys (video-keys.js
   runs in capture and only claims events inside `.video-shell`; a `.tw` is
   never inside one). Never touches ctrl/meta/alt chords. */
(function () {
  "use strict";
  function stepFor(port) {
    return Math.max(80, Math.round(port.clientWidth * 0.6));
  }
  document.addEventListener("keydown", function (ev) {
    if (ev.ctrlKey || ev.metaKey || ev.altKey) { return; }
    var t = ev.target;
    if (!t || !t.classList || !t.classList.contains("tw")) { return; }
    if (ev.key !== "ArrowRight" && ev.key !== "ArrowLeft" &&
        ev.key !== "Home" && ev.key !== "End") { return; }
    var max = t.scrollWidth - t.clientWidth;
    if (max <= 0) { return; }
    var x = t.scrollLeft;
    if (ev.key === "ArrowRight") { x = Math.min(max, x + stepFor(t)); }
    else if (ev.key === "ArrowLeft") { x = Math.max(0, x - stepFor(t)); }
    else if (ev.key === "Home") { x = 0; }
    else { x = max; }
    if (x !== t.scrollLeft) {
      t.scrollLeft = x;
      ev.preventDefault();
    } else if (ev.key === "Home" || ev.key === "End" ||
               (ev.key === "ArrowLeft" && x === 0) ||
               (ev.key === "ArrowRight" && x === max)) {
      ev.preventDefault();
    }
  });
})();
